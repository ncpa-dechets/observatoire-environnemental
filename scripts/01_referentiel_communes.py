"""
Référentiel des communes de NCPA : contrôle des codes INSEE actuels, populations et superficie.

- population municipale : geo.api.gouv.fr (populations légales en vigueur). L'API ne dit pas leur millésime : les
  populations légales de l'année N-3 entrent en vigueur le 1er janvier de l'année N. Si l'API renvoie encore les
  valeurs déjà enregistrées, leur millésime est gardé (l'API peut être mise à jour quelques semaines après le
  1er janvier) ; si les valeurs changent sans qu'un nouveau millésime soit attendu, le script s'arrête ;
- séries historiques de la population municipale (2006 et suivantes, géographie communale en vigueur) et population
  DGF (OFGL, d'après la DGCL, exercices 2018 et suivants) : fichier déposé à la main dans data/sources/populations/
  (celui qui porte sur les années les plus récentes est lu). Format long : code_insee_actuel ; annee ; indicateur
  (population_municipale ou population_dgf) ; population ; methode_perimetre. Le millésime donné par geo.api doit y
  avoir la même valeur, s'il y figure ;
- population DGF face à la population municipale : la DGF de l'exercice N retient la population totale du
  millésime N-3, plus un habitant par résidence secondaire et par place de caravane d'une aire d'accueil. L'écart et
  le rapport à la population municipale N-3 donnent un premier repère de l'influence touristique ;
- superficie : contour IGN, calculée en Lambert 93 (millésime du fichier data/sources/communes.geojson).

Usage : python scripts/01_referentiel_communes.py
"""
import pandas as pd

from commun import (AUJOURDHUI, PROCESSED, SIREN_NCPA, SOURCES, codes, contours_2154, ecrire_indicateurs, get_json,
                    journal, lire_csv, resume)

URL = "https://geo.api.gouv.fr/communes"
URL_DGF = "https://data.ofgl.fr/explore/dataset/dotations-communes/"
DOSSIER_POP = SOURCES / "populations"
DECALAGE_POP = 3            # populations légales N-3, en vigueur au 1er janvier N (et retenues par la DGF de N)
MILLESIME_CONTOURS = 2025   # contours IGN de data/sources/communes.geojson


def millesime_population(api: list[dict]) -> int:
    """Millésime des populations renvoyées par l'API, d'après celles déjà enregistrées et l'année en cours."""
    attendu = int(AUJOURDHUI[:4]) - DECALAGE_POP
    f = PROCESSED / "indicateurs.csv"
    ancien = lire_csv(f) if f.exists() else None
    ancien = ancien[ancien.indicateur == "population"] if ancien is not None else None
    if ancien is None or ancien.empty:
        return attendu
    an = int(ancien.annee.astype(int).max())
    avant = ancien[ancien.annee == str(an)].set_index("code_insee").valeur.astype(float)
    identiques = all(avant.get(c["code"]) == float(c["population"]) for c in api)
    if identiques:
        return an
    if attendu <= an:
        raise SystemExit(f"Populations de geo.api changées alors que le millésime {an} est déjà enregistré "
                         f"(attendu : {attendu}) : vérifier le millésime avant d'écrire")
    return attendu


def fichier_populations() -> tuple[pd.DataFrame, str]:
    """Séries déposées : la plus récente par son contenu (dernière année DGF, puis INSEE)."""
    lus = []
    for f in sorted(DOSSIER_POP.glob("*.csv")):
        d = pd.read_csv(f, sep=";", dtype={"code_insee_actuel": str}, encoding="utf-8-sig")
        manque = {"code_insee_actuel", "annee", "indicateur", "population"} - set(d.columns)
        if manque:
            raise SystemExit(f"{f.name} : colonnes manquantes {sorted(manque)}")
        d = d.rename(columns={"code_insee_actuel": "code_insee"})
        d["annee"] = d.annee.astype(int)
        cle = tuple(int(d[d.indicateur == i].annee.max()) if (d.indicateur == i).any() else 0
                    for i in ("population_dgf", "population_municipale"))
        lus.append((cle, f.name, d))
    if not lus:
        raise SystemExit(f"Aucun fichier de populations dans {DOSSIER_POP}")
    _, nom, d = max(lus, key=lambda x: x[0])
    inconnus = set(d.indicateur) - {"population_municipale", "population_dgf"}
    if inconnus:
        raise SystemExit(f"{nom} : indicateurs inconnus {sorted(inconnus)}")
    if d.duplicated(["code_insee", "indicateur", "annee"]).any() or d.population.isna().any():
        raise SystemExit(f"{nom} : doublons ou populations manquantes")
    for (ind, an), g in d.groupby(["indicateur", "annee"]):
        if set(g.code_insee) != set(codes()):
            raise SystemExit(f"{nom} : {ind} {an} ne couvre pas exactement les {len(codes())} communes de NCPA")
    return d, nom


def lignes_somme(serie: pd.DataFrame, indicateur: str) -> list[dict]:
    """Lignes communales (code_insee, annee, valeur) et total NCPA de chaque année."""
    lignes = [{"code_insee": r.code_insee, "indicateur": indicateur, "annee": int(r.annee), "valeur": float(r.valeur)}
              for r in serie.itertuples()]
    lignes += [{"code_insee": SIREN_NCPA, "indicateur": indicateur, "annee": int(a), "valeur": float(v)}
               for a, v in serie.groupby("annee").valeur.sum().items()]
    return lignes


def main():
    api = get_json(URL, {"codeEpci": SIREN_NCPA, "fields": "code,nom,population"})
    a, r = {c["code"] for c in api}, set(codes())
    if a != r:
        raise SystemExit(f"Le référentiel diffère de geo.api : en trop {sorted(r - a)}, manquants {sorted(a - r)}")
    pop_fichier, nom = fichier_populations()

    # ---------- population municipale : séries historiques + millésime en vigueur ----------
    millesime = millesime_population(api)
    insee = pop_fichier[pop_fichier.indicateur == "population_municipale"][["code_insee", "annee", "population"]]
    insee = insee.rename(columns={"population": "valeur"})
    deja = insee[insee.annee == millesime].set_index("code_insee").valeur
    if len(deja):
        ecarts = [c["code"] for c in api if deja.get(c["code"]) != c["population"]]
        if ecarts:
            raise SystemExit(f"Population {millesime} : {nom} et geo.api diffèrent pour {ecarts}")
    insee = pd.concat([insee[insee.annee != millesime],
                       pd.DataFrame({"code_insee": [c["code"] for c in api], "annee": millesime,
                                     "valeur": [c["population"] for c in api]})], ignore_index=True)
    lignes = lignes_somme(insee, "population")
    ecrire_indicateurs(lignes, "geoapi")
    journal("geoapi", f"{insee.annee.min()}–{millesime}", len(lignes), URL,
            f"{millesime} : geo.api ; séries historiques : {nom}")

    # ---------- population DGF et rapport à la population municipale du millésime N-3 ----------
    dgf = pop_fichier[pop_fichier.indicateur == "population_dgf"][["code_insee", "annee", "population"]]
    dgf = dgf.rename(columns={"population": "valeur"})
    lignes = lignes_somme(dgf, "population_dgf")
    mun = insee.assign(annee=insee.annee + DECALAGE_POP).rename(columns={"valeur": "mun"})
    x = dgf.merge(mun, on=["code_insee", "annee"])
    sans = sorted(set(dgf.annee) - set(x.annee))
    t = x.groupby("annee")[["valeur", "mun"]].sum()
    for c, an, v, m in list(zip(x.code_insee, x.annee, x.valeur, x.mun)) + \
            [(SIREN_NCPA, an, s.valeur, s.mun) for an, s in t.iterrows()]:
        lignes.append({"code_insee": c, "indicateur": "ecart_pop_dgf_municipale", "annee": int(an), "valeur": v - m})
        lignes.append({"code_insee": c, "indicateur": "rapport_pop_dgf_municipale", "annee": int(an), "valeur": v / m})
    ecrire_indicateurs(lignes, "ofgl_dgf")
    journal("ofgl_dgf", f"exercices {dgf.annee.min()}–{dgf.annee.max()}", len(lignes), URL_DGF,
            f"{nom}" + (f" ; sans population municipale N-3 pour {sans}" if sans else ""))

    # ---------- superficie ----------
    g = contours_2154()
    g["ha"] = g.area / 10_000
    lignes = [{"code_insee": c, "indicateur": "superficie_ha", "annee": MILLESIME_CONTOURS, "valeur": v}
              for c, v in zip(g.code_insee, g.ha)]
    lignes.append({"code_insee": SIREN_NCPA, "indicateur": "superficie_ha", "annee": MILLESIME_CONTOURS,
                   "valeur": g.dissolve().area.iloc[0] / 10_000})
    df = ecrire_indicateurs(lignes, "ign")
    journal("ign", str(MILLESIME_CONTOURS), len(lignes), "data/sources/communes.geojson")
    for s in ("geoapi", "ofgl_dgf", "ign"):
        resume(df, s)


if __name__ == "__main__":
    main()
