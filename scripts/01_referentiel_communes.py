"""
Référentiel des communes de NCPA : contrôle des codes INSEE actuels, population et superficie.

- population municipale : geo.api.gouv.fr (populations légales en vigueur). L'API ne dit pas leur millésime : les
  populations légales de l'année N-3 entrent en vigueur le 1er janvier de l'année N. Si l'API renvoie encore les
  valeurs déjà enregistrées, leur millésime est gardé (l'API peut être mise à jour quelques semaines après le
  1er janvier) ; si les valeurs changent sans qu'un nouveau millésime soit attendu, le script s'arrête ;
- superficie : contour IGN, calculée en Lambert 93 (millésime du fichier data/sources/communes.geojson).

Usage : python scripts/01_referentiel_communes.py
"""
from commun import (AUJOURDHUI, PROCESSED, SIREN_NCPA, codes, contours_2154, ecrire_indicateurs, get_json, journal,
                    lire_csv, resume)

URL = "https://geo.api.gouv.fr/communes"
DECALAGE_POP = 3            # populations légales N-3, en vigueur au 1er janvier N
MILLESIME_CONTOURS = 2025   # contours IGN de data/sources/communes.geojson


def millesime_population(api: list[dict]) -> int:
    """Millésime des populations renvoyées par l'API, d'après celles déjà enregistrées et l'année en cours."""
    attendu = int(AUJOURDHUI[:4]) - DECALAGE_POP
    f = PROCESSED / "indicateurs.csv"
    ancien = lire_csv(f) if f.exists() else None
    ancien = ancien[ancien.indicateur == "population"] if ancien is not None else None
    if ancien is None or ancien.empty:
        return attendu
    an = int(ancien.annee.max())
    avant = ancien[ancien.annee == str(an)].set_index("code_insee").valeur.astype(float)
    identiques = all(avant.get(c["code"]) == float(c["population"]) for c in api)
    if identiques:
        return an
    if attendu <= an:
        raise SystemExit(f"Populations de geo.api changées alors que le millésime {an} est déjà enregistré "
                         f"(attendu : {attendu}) : vérifier le millésime avant d'écrire")
    return attendu


def main():
    api = get_json(URL, {"codeEpci": SIREN_NCPA, "fields": "code,nom,population"})
    a, r = {c["code"] for c in api}, set(codes())
    if a != r:
        raise SystemExit(f"Le référentiel diffère de geo.api : en trop {sorted(r - a)}, manquants {sorted(a - r)}")

    millesime = millesime_population(api)
    lignes = [{"code_insee": c["code"], "indicateur": "population", "annee": millesime,
               "valeur": c["population"]} for c in api]
    lignes.append({"code_insee": SIREN_NCPA, "indicateur": "population", "annee": millesime,
                   "valeur": sum(c["population"] for c in api)})
    ecrire_indicateurs(lignes, "geoapi")
    journal("geoapi", str(millesime), len(lignes), URL)

    g = contours_2154()
    g["ha"] = g.area / 10_000
    lignes = [{"code_insee": c, "indicateur": "superficie_ha", "annee": MILLESIME_CONTOURS, "valeur": v}
              for c, v in zip(g.code_insee, g.ha)]
    lignes.append({"code_insee": SIREN_NCPA, "indicateur": "superficie_ha", "annee": MILLESIME_CONTOURS,
                   "valeur": g.dissolve().area.iloc[0] / 10_000})
    df = ecrire_indicateurs(lignes, "ign")
    journal("ign", str(MILLESIME_CONTOURS), len(lignes), "data/sources/communes.geojson")
    resume(df, "geoapi"); resume(df, "ign")


if __name__ == "__main__":
    main()
