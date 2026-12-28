"""
Diagnostics de performance énergétique (DPE) des logements existants, ADEME (jeu dpe03existant, depuis juillet 2021).

Lecture des diagnostics un par un (API data-fair) : maisons et appartements seulement. Les DPE d'immeuble entier sont
écartés : ils recouvrent des appartements déjà diagnostiqués un par un. La commune est celle de la BAN (code INSEE).
Deux sorties : le nombre et la part de F ou G par commune (indicateurs), et chaque DPE dans la base consolidée
(detail_dpe), avec sa position mais sans adresse : aucun champ d'adresse n'est demandé.

Lecture : un échantillon des logements vendus, loués ou rénovés depuis juillet 2021, pas le parc entier ; un logement
diagnostiqué deux fois compte deux fois. Valeur datée de l'année de collecte (cumul jusqu'à la date de collecte).

Usage : python scripts/14_dpe_ademe.py
"""
import geopandas as gpd
import pandas as pd

from commun import AUJOURDHUI, LAMBERT93, SIREN_NCPA, codes, ecrire_indicateurs, get_json, journal, resume
from detail import ecrire_detail

API = "https://data.ademe.fr/data-fair/api/v1/datasets/dpe03existant"
PAGE = 10_000
ETIQUETTES = list("ABCDEFG")
X, Y = "coordonnee_cartographique_x_ban", "coordonnee_cartographique_y_ban"        # Lambert 93
# champ de l'ADEME → colonne de detail_dpe. La base est publique : ne pas ajouter de champ d'adresse.
CHAMPS = {
    "numero_dpe": "numero_dpe", "code_insee_ban": "code_insee", "date_etablissement_dpe": "date_etablissement",
    "etiquette_dpe": "etiquette_dpe", "etiquette_ges": "etiquette_ges", "type_batiment": "type_logement",
    "methode_application_dpe": "methode", "periode_construction": "periode_construction",
    "surface_habitable_logement": "surface_m2", "conso_5_usages_par_m2_ep": "conso_ep_m2",
    "conso_5_usages_par_m2_ef": "conso_ef_m2", "emission_ges_5_usages_par_m2": "ges_m2",
    "type_energie_principale_chauffage": "energie_chauffage", "type_energie_principale_ecs": "energie_ecs",
    "statut_geocodage": "statut_geocodage", "score_ban": "score_geocodage",
}


def lire_dpe() -> gpd.GeoDataFrame:
    """Tous les DPE de logements de NCPA, aux colonnes de detail_dpe ; un DPE sans coordonnées est gardé."""
    q = f"code_insee_ban:({' OR '.join(codes())}) AND type_batiment:(maison OR appartement)"
    r = get_json(f"{API}/lines", {"qs": q, "size": PAGE, "select": ",".join([*CHAMPS, X, Y])})
    lignes, total = r["results"], r["total"]
    while r.get("next"):
        r = get_json(r["next"])
        lignes = lignes + r["results"]
    if len(lignes) != total:
        raise SystemExit(f"DPE : {len(lignes)} reçus sur {total}")
    d = pd.DataFrame(lignes).reindex(columns=[*CHAMPS, X, Y])
    if d.numero_dpe.duplicated().any():
        raise SystemExit(f"DPE : {int(d.numero_dpe.duplicated().sum())} numéro(s) en double")
    hors, inconnues = set(d.code_insee_ban) - set(codes()), set(d.etiquette_dpe) - set(ETIQUETTES)
    if hors:
        raise SystemExit(f"DPE : codes inattendus {sorted(map(str, hors))}")
    if inconnues:
        raise SystemExit(f"DPE : étiquettes inconnues {sorted(map(str, inconnues))}")
    situes = d[X].notna() & d[Y].notna()
    points = gpd.GeoSeries(gpd.points_from_xy(d[X], d[Y]), index=d.index, crs=LAMBERT93).where(situes, None)
    return gpd.GeoDataFrame(d.drop(columns=[X, Y]).rename(columns=CHAMPS), geometry=points, crs=LAMBERT93)


def indicateurs(d: pd.DataFrame, annee: int) -> list[dict]:
    """Nombre de DPE et part de F ou G, par commune et pour NCPA. Commune sans aucun DPE : 0, pas une donnée absente."""
    fg = d.etiquette_dpe.isin(["F", "G"])
    lignes = []
    for c, ici in [(c, d.code_insee == c) for c in codes()] + [(SIREN_NCPA, d.code_insee.notna())]:
        n = int(ici.sum())
        lignes += [{"code_insee": c, "indicateur": "nb_dpe_logements", "annee": annee, "valeur": n},
                   {"code_insee": c, "indicateur": "part_dpe_fg", "annee": annee,
                    "valeur": int((ici & fg).sum()) / n * 100 if n else None}]
    return lignes


def main():
    d = lire_dpe()
    meta = get_json(API)
    lignes = indicateurs(d, int(AUJOURDHUI[:4]))
    out = ecrire_indicateurs(lignes, "ademe_dpe")
    ecrire_detail("detail_dpe", d)
    journal("ademe_dpe", f"DPE du 1er juillet 2021 au {AUJOURDHUI} (données du {str(meta.get('dataUpdatedAt', ''))[:10]})",
            len(lignes), API, f"{len(d)} DPE de logements, dont {int(d.etiquette_dpe.isin(['F', 'G']).sum())} classés F ou G")
    resume(out, "ademe_dpe")


if __name__ == "__main__":
    main()
