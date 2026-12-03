"""
Contrôles de cohérence, bloquants : une erreur empêche la construction et la publication.

Usage : python scripts/check_data.py
"""
import json
import sys

import pandas as pd

from commun import CONFIG, COUCHES, PROCESSED, SIREN_NCPA, codes, definitions, lire_csv

TOLERANCE = 0.02     # écart relatif admis entre la somme des communes et la ligne NCPA (arrondis)


def main() -> int:
    erreurs, alertes = [], []
    defs = definitions()
    d = lire_csv(PROCESSED / "indicateurs.csv")
    attendus = set(codes()) | {SIREN_NCPA}

    if set(d.code_insee) - attendus:
        erreurs.append(f"codes hors périmètre : {sorted(set(d.code_insee) - attendus)}")
    if d.duplicated(["code_insee", "indicateur", "annee"]).any():
        erreurs.append("doublons commune × indicateur × année")
    if set(d.indicateur) - set(defs.index):
        erreurs.append(f"indicateurs non déclarés : {sorted(set(d.indicateur) - set(defs.index))}")
    manquants = set(defs.index) - set(d.indicateur)
    if manquants:
        alertes.append(f"indicateurs déclarés sans valeur : {sorted(manquants)}")
    if (d.date_collecte == "").any():
        erreurs.append("date de collecte manquante")

    v = pd.to_numeric(d.valeur.replace("", None), errors="coerce")
    if v[d.valeur != ""].isna().any():
        erreurs.append("valeurs non numériques")
    d = d.assign(v=v)
    pct = d[d.unite == "%"]
    hors = pct[(pct.v < 0) | ((pct.v > 100.0001) & (pct.indicateur != "rythme_enaf_vs_ref"))]
    if len(hors):
        erreurs.append(f"parts hors de [0, 100] : {hors[['code_insee', 'indicateur', 'v']].values.tolist()[:5]}")
    if (d[d.unite.isin(["nb", "ha", "MWh", "kW", "hab"])].v < 0).any():
        erreurs.append("effectif ou volume négatif")

    for ind, groupe in d.groupby("indicateur"):
        regle = defs.loc[ind, "agregation"]
        for annee, g in groupe.groupby("annee"):
            n = g[g.code_insee == SIREN_NCPA]
            com = g[g.code_insee != SIREN_NCPA]
            if len(n) != 1:
                erreurs.append(f"{ind} {annee} : ligne NCPA absente")
                continue
            vn = n.v.iloc[0]
            if regle == "somme" and pd.notna(vn) and n.statut.iloc[0] == "":
                s = com.v.sum()
                if abs(s - vn) > max(1, abs(vn)) * TOLERANCE:
                    erreurs.append(f"{ind} {annee} : NCPA {vn} ≠ somme des communes {s}")
            if regle == "max" and pd.notna(vn) and com.v.max() != vn:
                erreurs.append(f"{ind} {annee} : NCPA {vn} ≠ maximum communal {com.v.max()}")
            if regle in ("union", "ratio") and pd.notna(vn) and com.v.notna().any():
                if not (com.v.min() - 1e-6 <= vn <= com.v.max() + 1e-6):
                    erreurs.append(f"{ind} {annee} : NCPA {vn} hors de l'intervalle des communes")
            if regle == "somme" and ind in ("population", "superficie_ha") and com.v.notna().sum() != 38:
                erreurs.append(f"{ind} {annee} : {com.v.notna().sum()} communes sur 38")

    j = lire_csv(PROCESSED / "journal_sources.csv")
    sources = set(lire_csv(CONFIG / "sources.csv").code_source)
    if set(defs.code_source) - set(j.code_source):
        erreurs.append(f"sources sans entrée au journal : {sorted(set(defs.code_source) - set(j.code_source))}")
    if set(j.code_source) - sources:
        erreurs.append(f"journal : sources inconnues {sorted(set(j.code_source) - sources)}")

    actions = lire_csv(CONFIG / "pcaet_actions.csv")
    if actions.code.duplicated().any():
        erreurs.append(f"codes d'action en double : {actions.code[actions.code.duplicated()].tolist()}")
    lies = {i for x in actions.indicateurs for i in x.split("|") if i}
    if lies - set(defs.index):
        erreurs.append(f"actions liées à des indicateurs inconnus : {sorted(lies - set(defs.index))}")
    p92 = lire_csv(CONFIG / "pcaet_indicateurs_p92.csv")
    if len(p92) != 25:
        erreurs.append(f"indicateurs p. 92 : {len(p92)} lignes au lieu de 25")

    for f in COUCHES.glob("*.geojson"):
        try:
            n = len(json.loads(f.read_text(encoding="utf-8"))["features"])
        except Exception as e:
            erreurs.append(f"couche {f.name} illisible : {e}")
            continue
        if n == 0:
            alertes.append(f"couche {f.name} vide")

    print(f"{len(d)} valeurs, {d.indicateur.nunique()} indicateurs, {len(actions)} actions PCAET")
    for a in alertes:
        print("ALERTE :", a)
    for e in erreurs:
        print("ERREUR :", e)
    print("Contrôles réussis." if not erreurs else f"{len(erreurs)} erreur(s) : publication bloquée.")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
