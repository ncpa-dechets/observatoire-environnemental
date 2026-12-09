"""
Pollution lumineuse et extinction de l'éclairage public : cartographie nationale des pratiques d'éclairage nocturne
du Cerema (projet Sérénos, mise à jour 2026 avec DarkSkyLab et l'OFB), d'après le satellite VIIRS (produit
VNP46A3, composite mensuel corrigé de la lumière parasite et des effets atmosphériques).

GeoPackage national de ≈ 114 Mo, couche `vecteur_extinction_communes`, lu à distance (`/vsicurl/`) sur l'emprise
de NCPA grâce à son index spatial (≈ 45 s) ; à défaut, téléchargé dans data/raw/eclairage/. Champs, d'après le
rapport technique (août 2026) :
- `2014-01` … `2025-12` : radiance moyenne du polygone communal pour le mois, en nW/cm²/sr ;
- `d_extinct`, `d_renov`, `d_abandon`, `d_extens` : mois (AAAA-MM, plusieurs séparés par des virgules) des
  extinctions totales, extinctions partielles ou rénovations, abandons d'extinction, extensions détectés ;
- `changes_EP` : lettres des changements (E extinction hautement probable, R rénovation et/ou extinction partielle,
  A extension et/ou abandon de l'extinction, D extension du parc, X aucun changement, HT commune non étudiée car
  hors tache lumineuse).

Le satellite passe vers 1 h 30 et ne voit pas la lumière sous 500 nm : le passage aux LED, au pic bleu vers 450 nm,
fait aussi baisser la radiance. Les ruptures sont détectées par segmentation statistique (BinSeg) : à confirmer.

Usage : python scripts/33_eclairage_nocturne.py
"""
import json

import geopandas as gpd
import pandas as pd
import pyogrio
import shapely

from commun import (RAW, SIREN_NCPA, SOURCES, contours_2154, ecrire_couche, ecrire_indicateurs, journal, resume,
                    telecharger)

URL = ("https://static.data.gouv.fr/resources/cartographie-nationale-des-pratiques-declairage-nocturne/"
       "20260615-080637/carte-extinction-maille-communale-2026.gpkg")
COUCHE = "vecteur_extinction_communes"
FICHIER = RAW / "eclairage" / "carte-extinction-maille-communale-2026.gpkg"
EVENEMENTS = {"d_extinct": "E", "d_renov": "R", "d_abandon": "A", "d_extens": "D"}
LIBELLES = {"E": "Extinction", "R": "Extinction partielle ou rénovation", "A": "Abandon de l'extinction ou extension",
            "D": "Extension du parc"}
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]


def lire(emprise) -> pd.DataFrame:
    try:
        return pyogrio.read_dataframe(f"/vsicurl/{URL}", layer=COUCHE, bbox=emprise, read_geometry=False)
    except Exception as e:  # lecture à distance impossible : on télécharge le fichier entier
        print(f"Lecture à distance impossible ({e}) : téléchargement…")
        if not FICHIER.exists():
            telecharger(URL, FICHIER)
        return pyogrio.read_dataframe(FICHIER, layer=COUCHE, bbox=emprise, read_geometry=False)


def evenements(ligne) -> list[tuple[str, str]]:
    """Changements détectés, (AAAA-MM, lettre), dans l'ordre chronologique."""
    ev = []
    for champ, lettre in EVENEMENTS.items():
        v = ligne[champ]
        if isinstance(v, str) and v.strip():
            ev += [(d.strip(), lettre) for d in v.split(",") if d.strip()]
    return sorted(ev)


def mois_texte(d: str) -> str:
    return f"{MOIS[int(d[5:7]) - 1]} {d[:4]}"


def main():
    com = contours_2154()
    emprise = tuple(com.to_crs("EPSG:4326").total_bounds)
    df = lire(emprise)
    df = df[df.code_insee.isin(set(com.code_insee))].set_index("code_insee")
    manquantes = set(com.code_insee) - set(df.index)
    if manquantes:
        raise SystemExit(f"Communes absentes du fichier du Cerema : {sorted(manquantes)}")
    inconnus = set("".join(df.changes_EP.fillna("").replace("HT", ""))) - set("ERADX")
    if inconnus:
        raise SystemExit(f"Codes de changement inconnus : {inconnus}")

    mois = [c for c in df.columns if len(c) == 7 and c[4] == "-" and c[:4].isdigit()]
    rad = df[mois].astype(float)
    annuel = rad.T.groupby(rad.columns.str[:4]).mean().T          # moyenne des douze mois
    surf = com.set_index("code_insee").geometry.area
    lignes = []
    for annee in annuel.columns:
        v = annuel[annee]
        for c in com.code_insee:
            lignes.append({"code_insee": c, "indicateur": "radiance_nocturne", "annee": int(annee),
                           "valeur": v.get(c)})
        ok = v.dropna()
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": "radiance_nocturne", "annee": int(annee),
                       "valeur": (ok * surf[ok.index]).sum() / surf[ok.index].sum()})

    # communes en extinction au 31 décembre : la dernière extinction ou le dernier abandon détecté est une extinction
    ev = {c: evenements(df.loc[c]) for c in com.code_insee}
    for annee in annuel.columns[1:]:                    # 2014 sert de référence à la détection
        n = sum(1 for e in ev.values()
                if [l for d, l in e if d[:4] <= annee and l in "EA"][-1:] == ["E"])
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": "nb_communes_extinction", "annee": int(annee),
                       "valeur": n})

    # couche : contours communaux simplifiés, catégorie = dernier changement détecté
    contours = gpd.read_file(SOURCES / "communes_simpl.geojson")
    contours["geometry"] = shapely.set_precision(contours.geometry.simplify(2e-4).values, 1e-4)   # ≈ 15 m : contours légers
    entites = []
    for f in json.loads(contours.to_json(drop_id=True))["features"]:
        c = f["properties"]["code_insee"]
        if c not in df.index:
            continue
        code, e = (df.loc[c, "changes_EP"] or ""), ev[c]
        cat = "HT" if code == "HT" else (e[-1][1] if e else "X")
        detail = " · ".join(f"{LIBELLES[l]} : {mois_texte(d)}" for d, l in e)
        f["properties"] = {"code_insee": c, "nom": f["properties"]["nom"], "cat": cat, "detail": detail,
                           "radiance": round(float(annuel.loc[c].iloc[-1]), 2),
                           "annee": int(annuel.columns[-1])}
        entites.append(f)
    n_couche = ecrire_couche("eclairage_nocturne", entites)

    df_ind = ecrire_indicateurs(lignes, "cerema_eclairage")
    journal("cerema_eclairage", f"VIIRS {annuel.columns[0]}–{annuel.columns[-1]} (mise à jour 2026)", len(lignes), URL,
            f"{n_couche} communes ; codes : {df.changes_EP.value_counts().to_dict()}")
    resume(df_ind, "cerema_eclairage")


if __name__ == "__main__":
    main()
