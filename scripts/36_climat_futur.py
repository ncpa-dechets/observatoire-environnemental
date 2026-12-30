"""
Climat futur de NCPA : projections de Météo-France (Climadiag Commune), diffusées par Ecolab sur data.gouv.fr.

Cinq indicateurs, publiés pour chaque EPCI : une valeur de référence (climat récent, 1976-2005, ligne datée de 2005
dans les fichiers) et trois horizons (2030, 2050, 2100) de la trajectoire de réchauffement de référence (TRACC : France
à +2 °C, +2,7 °C et +4 °C). À chaque horizon, la médiane des projections et leur fourchette basse et haute.

Écrit data/processed/climat_futur.csv (indicateur;horizon;valeur;bas;haut), à part d'indicateurs.csv : ce ne sont pas
des observations, et 2100 y passerait pour la dernière année connue. Le climat observé vient de 24_climat_air_ges.py ;
les deux ne se prolongent pas (station de Caen-Carpiquet et normale 1961-1990 d'un côté, NCPA et 1976-2005 de l'autre).

L'adresse des fichiers change à chaque publication : elle est lue dans la fiche du jeu. Un fichier inattendu (horizon
manquant, valeur hors de sa fourchette) arrête le script, les valeurs déjà publiées restent en place.

Usage : python scripts/36_climat_futur.py
"""
import io

import pandas as pd

from commun import PROCESSED, SEP, SIREN_NCPA, get_json, journal, session

API = "https://www.data.gouv.fr/api/1/datasets/{}/"
REFERENCE = "1976-2005"
HORIZONS = {"2005": REFERENCE, "2030": "2030", "2050": "2050", "2100": "2100"}
# indicateur → (jeu data.gouv.fr, saison retenue ou None pour une valeur annuelle)
JEUX = {
    "temperature_ete": ("6afcb1da4685974d3ec75ebf", "été"),
    "nuits_chaudes": ("6afcb1e88283f213d6b965a6", None),
    "jours_tres_chauds": ("6afcb1ed4f0a7574ec95ca49", None),
    "jours_gel_projetes": ("6afcb1df7caa33541016d2c6", None),
    "jours_sol_sec_ete": ("6afbad4359d89b932b5cf83a", "été"),
}


def fichier_epci(jeu: dict) -> str:
    """Adresse du fichier par EPCI d'un jeu."""
    urls = [r["url"] for r in jeu["resources"] if r["title"].strip().lower().endswith("- epci")]
    if len(urls) != 1:
        raise SystemExit(f"Climat futur : fichier par EPCI introuvable dans « {jeu['title']} »")
    return urls[0]


def projections(t: pd.DataFrame, ind: str, saison: str | None) -> pd.DataFrame:
    """Les quatre lignes de NCPA (référence et horizons) d'un indicateur, vérifiées."""
    n = t[t.geocode_epci == SIREN_NCPA]
    if (saison is None) == ("saison" in t.columns):
        raise SystemExit(f"Climat futur, {ind} : découpage par saison inattendu")
    if saison:
        n = n[n.saison == saison]
    n = n.assign(horizon=n.date_mesure.str[:4].map(HORIZONS))
    if sorted(n.horizon.fillna("?")) != sorted(HORIZONS.values()):
        raise SystemExit(f"Climat futur, {ind} : horizons inattendus {sorted(n.date_mesure)}")
    r = pd.DataFrame({"indicateur": ind, "horizon": n.horizon, "valeur": pd.to_numeric(n.valeur),
                      "bas": pd.to_numeric(n.scenario_bas), "haut": pd.to_numeric(n.scenario_haut)}).sort_values("horizon")
    futur = r[r.horizon != REFERENCE]
    if r.valeur.isna().any() or not ((futur.bas <= futur.valeur) & (futur.valeur <= futur.haut)).all():
        raise SystemExit(f"Climat futur, {ind} : valeur absente ou hors de sa fourchette")
    return r


def main():
    lots, majs = [], []
    for ind, (jeu, saison) in JEUX.items():
        d = get_json(API.format(jeu))
        r = session.get(fichier_epci(d), timeout=120)
        r.raise_for_status()
        t = pd.read_csv(io.BytesIO(r.content), dtype=str, encoding="utf-8")
        lots.append(projections(t, ind, saison))
        majs.append(d["last_update"][:10])
        print(f"  {ind} : " + ", ".join(f"{x.horizon} {x.valeur:g}" for x in lots[-1].itertuples()))
    futur = pd.concat(lots, ignore_index=True)
    futur.to_csv(PROCESSED / "climat_futur.csv", sep=SEP, index=False, encoding="utf-8", lineterminator="\n")
    journal("climadiag", f"horizons 2030, 2050 et 2100, référence {REFERENCE} ; jeux du {max(majs)}", len(futur),
            "https://www.data.gouv.fr/datasets/" + JEUX["temperature_ete"][0],
            "projections, pas des observations ; jeux « en cours de revue » par leur diffuseur (Ecolab)")


if __name__ == "__main__":
    main()
