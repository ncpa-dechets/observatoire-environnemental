"""
Référentiel des 38 communes : contrôle des codes INSEE actuels, population et superficie.

- population municipale : geo.api.gouv.fr (populations légales en vigueur) ;
- superficie : contour IGN, calculée en Lambert 93.

Usage : python scripts/01_referentiel_communes.py
"""
from commun import (SIREN_NCPA, codes, contours_2154, ecrire_indicateurs, get_json, journal, resume)

URL = "https://geo.api.gouv.fr/communes"
MILLESIME_POP = 2023        # populations légales 2023, en vigueur au 1er janvier 2026


def main():
    api = get_json(URL, {"codeEpci": SIREN_NCPA, "fields": "code,nom,population"})
    a, r = {c["code"] for c in api}, set(codes())
    if a != r:
        raise SystemExit(f"Le référentiel diffère de geo.api : en trop {sorted(r - a)}, manquants {sorted(a - r)}")

    lignes = [{"code_insee": c["code"], "indicateur": "population", "annee": MILLESIME_POP,
               "valeur": c["population"]} for c in api]
    lignes.append({"code_insee": SIREN_NCPA, "indicateur": "population", "annee": MILLESIME_POP,
                   "valeur": sum(c["population"] for c in api)})
    ecrire_indicateurs(lignes, "geoapi")
    journal("geoapi", str(MILLESIME_POP), len(lignes), URL)

    g = contours_2154()
    g["ha"] = g.area / 10_000
    lignes = [{"code_insee": c, "indicateur": "superficie_ha", "annee": 2025, "valeur": v}
              for c, v in zip(g.code_insee, g.ha)]
    lignes.append({"code_insee": SIREN_NCPA, "indicateur": "superficie_ha", "annee": 2025,
                   "valeur": g.dissolve().area.iloc[0] / 10_000})
    df = ecrire_indicateurs(lignes, "ign")
    journal("ign", "2025", len(lignes), "data/sources/communes.geojson")
    resume(df, "geoapi"); resume(df, "ign")


if __name__ == "__main__":
    main()
