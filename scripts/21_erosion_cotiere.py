"""
Érosion côtière : indicateur national de l'érosion côtière (INEC), Cerema, version 2026 (Géolittoral).

Le Cerema calcule un taux d'évolution du trait de côte (m/an) le long de profils perpendiculaires à la côte, espacés de
50 m, pour huit périodes. On retient 1950–2020 (tendance longue), 2000–2020 (récente) et 2010–2020 (pour la couche).
Chaque profil porte le code INSEE de sa commune et une légende : recul, avancée, non perceptible, zone avec ouvrages
(digues, perrés : pas de taux) ou traits de côte manquants.

- Linéaire suivi = nombre de profils × 50 m.
- Part en recul = profils en recul ÷ profils dont le taux est calculé (hors ouvrages et traits manquants).
- Recul le plus rapide 2000–2020 = taux le plus négatif (régression pondérée WLS, à défaut méthode des extrémités EPR).

Les indicateurs sont datés de 2020 (trait de côte le plus récent). Les communes sans façade maritime n'ont pas de
valeur pour les parts. Archive nationale de 280 Mo, téléchargée une seule fois dans data/raw/littoral/.

Couche web : couches/erosion_cotiere.geojson (un point par profil, coloré selon l'évolution 2000–2020).

Usage : python scripts/21_erosion_cotiere.py
"""
import zipfile

import geopandas as gpd
import pandas as pd

from commun import RAW, SIREN_NCPA, codes, communes, ecrire_couche, ecrire_indicateurs, journal, point, resume, telecharger

URL = ("https://geolittoral.din.developpement-durable.gouv.fr/telechargement/couches_sig/"
       "N_evol-INEC-2026_8periodes_metropole_espg2154_S.zip")
DOSSIER = RAW / "littoral"
PERIODES = {"P0": "1950_2020", "P2": "2000_2020", "P7": "2010_2020"}
ESPACEMENT_M = 50
ANNEE = 2020
CATEGORIES = {"Recul": "recul", "Avancée": "avancee", "Non perceptible": "stable", "Zone avec ouvrages": "ouvrage",
              "Traits de côte manquants": "manquant"}


def periode(p: str) -> gpd.GeoDataFrame:
    archive = DOSSIER / "inec2026.zip"
    if not archive.exists():
        telecharger(URL, archive)
    nom = f"N_evol-INEC-2026_{p}_metropole_espg2154_S.zip"
    if not (DOSSIER / nom).exists():
        with zipfile.ZipFile(archive) as z:
            z.extract(nom, DOSSIER)
    g = gpd.read_file(f"zip://{DOSSIER / nom}", where="code_insee LIKE '14%'")
    g = g[g.code_insee.isin(codes())].copy()
    inconnues = set(g.diagramme) - set(CATEGORIES)
    if inconnues:
        raise SystemExit(f"INEC {p} : légendes inconnues {inconnues}")
    g["cat"] = g.diagramme.map(CATEGORIES)
    g["taux"] = g.WLS.fillna(g.EPR)
    return g.set_index("ID_TRACE")


def main():
    p = {k: periode(k) for k in PERIODES}
    ref = p["P2"]
    if not (set(p["P0"].index) == set(ref.index) == set(p["P7"].index)):
        raise SystemExit("INEC : profils différents d'une période à l'autre")
    if ref.index.duplicated().any():
        raise SystemExit("INEC : profil en double")

    lignes = []

    def ajoute(ind, valeurs: dict, ncpa):
        lignes.extend({"code_insee": c, "indicateur": ind, "annee": ANNEE, "valeur": valeurs.get(c)} for c in codes())
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": ANNEE, "valeur": ncpa})

    nb = ref.groupby("code_insee").size()
    ajoute("km_cote_inec", {c: nb.get(c, 0) * ESPACEMENT_M / 1000 for c in codes()}, len(ref) * ESPACEMENT_M / 1000)
    ouv = ref[ref.cat == "ouvrage"].groupby("code_insee").size()
    ajoute("part_cote_ouvrages", {c: ouv.get(c, 0) / nb[c] * 100 for c in nb.index},
           (ref.cat == "ouvrage").sum() / len(ref) * 100)
    for k, suffixe in (("P0", "1950_2020"), ("P2", "2000_2020")):
        g = p[k]
        calc = g[g.cat.isin(["recul", "avancee", "stable"])]
        n = calc.groupby("code_insee").size()
        r = calc[calc.cat == "recul"].groupby("code_insee").size()
        ajoute(f"part_cote_recul_{suffixe}", {c: r.get(c, 0) / n[c] * 100 for c in n.index},
               (calc.cat == "recul").sum() / len(calc) * 100 if len(calc) else None)
    calc = ref[ref.cat.isin(["recul", "avancee", "stable"])]
    recul = calc[calc.cat == "recul"]
    km = recul.groupby("code_insee").size() * ESPACEMENT_M / 1000
    ajoute("km_cote_recul_2000_2020", {c: km.get(c, 0) for c in codes()}, len(recul) * ESPACEMENT_M / 1000)
    vmax = (-recul.taux).groupby(recul.code_insee).max()
    n = calc.groupby("code_insee").size()
    ajoute("recul_max_2000_2020", {c: vmax.get(c, 0) for c in n.index}, vmax.max() if len(vmax) else 0)

    df = ecrire_indicateurs(lignes, "inec")
    nom = dict(communes().values)
    entites = []
    centres = ref.geometry.centroid.to_crs("EPSG:4326")
    for i, r in ref.iterrows():
        taux = {s: (None if pd.isna(p[k].loc[i, "taux"]) else round(float(p[k].loc[i, "taux"]), 2))
                for k, s in PERIODES.items()}
        entites.append(point(centres[i].x, centres[i].y, {
            "id": i, "cat": r["cat"], "commune": nom[r.code_insee], "milieu": r.geom,
            **{f"taux_{s}": v for s, v in taux.items()}}))
    ecrire_couche("erosion_cotiere", entites)
    journal("inec", "INEC version 2026 (taux 1950–2020, 2000–2020, 2010–2020)", len(lignes), URL,
            f"{len(ref)} profils sur {ref.code_insee.nunique()} communes, {len(recul)} en recul sur 2000–2020")
    resume(df, "inec")


if __name__ == "__main__":
    main()
