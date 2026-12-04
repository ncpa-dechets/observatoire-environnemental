"""
Mobilité : bornes de recharge (IRVE) et lieux de covoiturage (BNLC), fichiers nationaux de data.gouv.fr.

- IRVE : consolidation Etalab du schéma statique (≈ 120 Mo). Un point de charge (`id_pdc_itinerance`) peut figurer
  dans plusieurs jeux sources : on n'en garde qu'un. Les points sont rattachés à la commune par leurs coordonnées
  (le code INSEE déclaré est faux dans environ 1 cas sur 5). `date_mise_en_service` est trop lacunaire pour une
  série : on publie un état à la date de collecte.
- BNLC : base nationale des lieux de covoiturage. Un nombre de places absent rend le total `partiel`.

Fichiers téléchargés dans data/raw/mobilite/ à chaque exécution (les deux sont mis à jour en continu).

Usage : python scripts/08_mobilite.py   (après 01_referentiel_communes.py)
"""
import geopandas as gpd
import pandas as pd

from commun import (AUJOURDHUI, PROCESSED, RAW, SEP, SIREN_NCPA, contours_2154, ecrire_indicateurs, journal,
                    resume, telecharger)

URL_IRVE = "https://www.data.gouv.fr/fr/datasets/r/eb76d20a-8501-400e-b336-d85724de5435"
URL_BNLC = "https://www.data.gouv.fr/fr/datasets/r/4fd78dee-e122-4c0d-8bf6-ff55d79f3af1"
DOSSIER = RAW / "mobilite"


def points(df: pd.DataFrame, x: pd.Series, y: pd.Series, communes: gpd.GeoDataFrame) -> pd.DataFrame:
    g = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(x, y), crs="EPSG:4326")
    return gpd.sjoin(g, communes, predicate="within").drop(columns=["geometry", "index_right"])


def par_commune(serie: pd.Series, codes: list[str]) -> pd.Series:
    s = serie.reindex(codes, fill_value=0).astype(float)
    s.loc[SIREN_NCPA] = s.sum()
    return s


def main():
    com = contours_2154().to_crs("EPSG:4326")
    codes = list(com.code_insee)
    annee = AUJOURDHUI[:4]
    pop = pd.read_csv(PROCESSED / "indicateurs.csv", sep=SEP, dtype={"code_insee": str})
    pop = pop[pop.indicateur == "population"].sort_values("annee").groupby("code_insee").valeur.last().astype(float)

    # bornes de recharge
    f = telecharger(URL_IRVE, DOSSIER / "irve.csv")
    i = pd.read_csv(f, dtype=str, usecols=["id_station_itinerance", "id_pdc_itinerance", "coordonneesXY",
                                           "puissance_nominale", "last_modified"])
    xy = i.coordonneesXY.str.strip("[] ").str.split(",", expand=True)
    i = points(i, pd.to_numeric(xy[0], errors="coerce"), pd.to_numeric(xy[1], errors="coerce"), com)
    i = i.sort_values("last_modified").drop_duplicates("id_pdc_itinerance", keep="last")
    i["kw"] = pd.to_numeric(i.puissance_nominale, errors="coerce")
    pdc = par_commune(i.groupby("code_insee").size(), codes)
    stations = par_commune(i.groupby("code_insee").id_station_itinerance.nunique(), codes)
    kw = par_commune(i.groupby("code_insee").kw.sum(), codes)
    lignes = []
    for c in codes + [SIREN_NCPA]:
        lignes += [{"code_insee": c, "indicateur": "nb_pdc_irve", "annee": annee, "valeur": pdc[c]},
                   {"code_insee": c, "indicateur": "nb_stations_irve", "annee": annee, "valeur": stations[c]},
                   {"code_insee": c, "indicateur": "puissance_irve_kw", "annee": annee, "valeur": kw[c]},
                   {"code_insee": c, "indicateur": "pdc_irve_1000hab", "annee": annee,
                    "valeur": pdc[c] / pop[c] * 1000 if pop.get(c) else None}]
    df = ecrire_indicateurs(lignes, "irve")
    journal("irve", f"consolidation au {AUJOURDHUI}", len(lignes), URL_IRVE,
            f"{len(i)} points de charge, {i.id_station_itinerance.nunique()} stations dans NCPA")
    resume(df, "irve")

    # lieux de covoiturage
    f = telecharger(URL_BNLC, DOSSIER / "bnlc.csv")
    b = pd.read_csv(f, dtype=str)
    b = b[b.ouvert.str.lower().ne("false")]
    b = points(b, pd.to_numeric(b.Xlong, errors="coerce"), pd.to_numeric(b.Ylat, errors="coerce"), com)
    b["pl"] = pd.to_numeric(b.nbre_pl, errors="coerce")
    nb = par_commune(b.groupby("code_insee").size(), codes)
    pl = par_commune(b.groupby("code_insee").pl.sum(), codes)
    incomplet = set(b.code_insee[b.pl.isna()])
    lignes = []
    for c in codes + [SIREN_NCPA]:
        partiel = c in incomplet or (c == SIREN_NCPA and incomplet)
        lignes += [{"code_insee": c, "indicateur": "nb_lieux_covoiturage", "annee": annee, "valeur": nb[c]},
                   {"code_insee": c, "indicateur": "places_covoiturage", "annee": annee, "valeur": pl[c],
                    "statut": "partiel" if partiel else ""}]
    df = ecrire_indicateurs(lignes, "bnlc")
    journal("bnlc", f"base au {AUJOURDHUI}", len(lignes), URL_BNLC, f"{len(b)} lieux dans NCPA")
    resume(df, "bnlc")


if __name__ == "__main__":
    main()
