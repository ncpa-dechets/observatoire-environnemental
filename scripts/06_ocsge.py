"""
Occupation du sol à grande échelle (OCS GE, IGN) du Calvados : millésimes 2020 et 2023 et différentiel.

Archives 7z de la Géoplateforme (≈ 140 Mo par millésime), téléchargées dans data/raw/ocsge/ si absentes et
décompressées avec 7-Zip (`7z`, présent sur les exécuteurs GitHub ; sous Windows, C:/Program Files/7-Zip).
Seule l'emprise de NCPA est lue. Les polygones sont découpés par les contours communaux en Lambert 93.

Les indicateurs sont définis pour les millésimes 2020 et 2023 (artif_2020_2023_ha…). Le catalogue de la Géoplateforme
est lu à chaque collecte : le différentiel le plus récent publié pour 2020–2023 est pris (il peut être republié
corrigé, à une nouvelle date), et un millésime plus récent que 2023 est signalé dans la sortie et le journal, sans être
exploité : il faudra déclarer ses indicateurs.

Artificialisation au sens du décret n° 2023-1096 (nomenclature de l'annexe) :
- couvertures artificialisées : CS1.1.1.1 bâti, CS1.1.1.2 zones imperméables, CS1.1.2.1 matériaux minéraux,
  CS1.1.2.2 matériaux composites ;
- formations herbacées (CS2.2.1) à usage résidentiel, secondaire ou tertiaire, de transport, logistique ou
  de service (US2, US3, US5, US235, US4.x, US6.1, US6.2).
Imperméabilisé : CS1.1.1.1 et CS1.1.1.2.

Usage : python scripts/06_ocsge.py   (après 01_referentiel_communes.py)
"""
import re
import shutil
import subprocess
from pathlib import Path

import geopandas as gpd
import pandas as pd

import requests

from commun import (LAMBERT93, PROCESSED, RAW, SEP, SIREN_NCPA, contours_2154, ecrire_indicateurs, journal,
                    resume, session, telecharger)

BASE = "https://data.geopf.fr/telechargement/download/OCSGE"
MILLESIMES = {2020: "OCS-GE_2-0__GPKG_LAMB93_D014_2020-01-01",
              2023: "OCS-GE_2-0__GPKG_LAMB93_D014_2023-01-01"}
DIFF_REPLI = "OCS-GE_2-0_DIFF-2020-2023_GPKG_LAMB93_D014_2025-04-17"
CATALOGUE = "https://data.geopf.fr/telechargement/resource/OCSGE"
DOSSIER = RAW / "ocsge"

CS_ARTIF = {"CS1.1.1.1", "CS1.1.1.2", "CS1.1.2.1", "CS1.1.2.2"}
CS_IMPERMEABLE = {"CS1.1.1.1", "CS1.1.1.2"}
HERBACE = "CS2.2.1"
US_ARTIF_SI_HERBACE = ("US2", "US3", "US5", "US235", "US4", "US6.1", "US6.2")
US_AGRICOLE = "US1.1"


def catalogue() -> tuple[str, list[int]]:
    """(différentiel 2020–2023 le plus récent, millésimes du Calvados plus récents que 2023) d'après la Géoplateforme."""
    try:
        r = session.get(CATALOGUE, params={"zone": "D014"}, timeout=120)
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"  OCS GE : catalogue illisible ({e}), différentiel de repli {DIFF_REPLI}")
        return DIFF_REPLI, []
    noms = set(re.findall(r"OCS-GE_[\w-]+?_D014_\d{4}-\d{2}-\d{2}", r.text))
    diffs = sorted((n for n in noms if "_DIFF-2020-2023_GPKG_" in n), key=lambda n: n[-10:])
    recents = sorted({int(m.group(1)) for n in noms if (m := re.fullmatch(r"OCS-GE_[\d-]+__GPKG_LAMB93_D014_(\d{4})-01-01", n))
                      and int(m.group(1)) > max(MILLESIMES)})
    if not diffs:
        print(f"  OCS GE : différentiel 2020–2023 absent du catalogue, repli {DIFF_REPLI}")
    return (diffs[-1] if diffs else DIFF_REPLI), recents


def septzip() -> str:
    for c in (shutil.which("7z"), shutil.which("7za"), r"C:\Program Files\7-Zip\7z.exe"):
        if c and Path(c).exists():
            return c
    raise SystemExit("7-Zip introuvable : installer 7-Zip (Windows) ou p7zip-full (Linux)")


def gpkg(ressource: str, motif: str) -> Path:
    """Télécharge et décompresse une archive si besoin ; renvoie le GeoPackage voulu."""
    dossier = DOSSIER / ressource
    trouves = sorted(dossier.rglob(motif)) if dossier.exists() else []
    if not trouves:
        archive = DOSSIER / f"{ressource}.7z"
        if not archive.exists():
            print(f"Téléchargement de {ressource}…")
            telecharger(f"{BASE}/{ressource}/{ressource}.7z", archive)
        subprocess.run([septzip(), "x", "-y", f"-o{dossier}", str(archive)], check=True,
                       stdout=subprocess.DEVNULL)
        trouves = sorted(dossier.rglob(motif))
    if not trouves:
        raise SystemExit(f"OCS GE : aucun fichier {motif} dans {dossier}")
    return trouves[0]


def colonne(df: pd.DataFrame, *noms: str) -> str:
    bas = {c.lower(): c for c in df.columns}
    for n in noms:
        if n.lower() in bas:
            return bas[n.lower()]
    raise SystemExit(f"OCS GE : aucune des colonnes {noms} parmi {list(df.columns)}")


def artificialise(cs: pd.Series, us: pd.Series) -> pd.Series:
    return cs.isin(CS_ARTIF) | ((cs == HERBACE) & us.str.startswith(US_ARTIF_SI_HERBACE))


def par_commune(g: gpd.GeoDataFrame, contours: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Découpe les polygones par les communes et calcule leur surface en hectares."""
    g = g.to_crs(LAMBERT93)
    g["geometry"] = g.geometry.make_valid()
    d = gpd.overlay(g, contours, how="intersection", keep_geom_type=True)
    d["ha"] = d.geometry.area / 10_000
    return d


def lire_emprise(fichier: Path, emprise, couche: str | None = None) -> gpd.GeoDataFrame:
    return gpd.read_file(fichier, layer=couche, bbox=tuple(emprise))


def couche_occupation(fichier: Path) -> str:
    import pyogrio
    couches = [c for c, _ in pyogrio.list_layers(fichier)]
    for c in couches:
        if "occupation" in c.lower():
            return c
    if len(couches) == 1:
        return couches[0]
    raise SystemExit(f"OCS GE : couche d'occupation du sol introuvable parmi {couches}")


def main():
    contours = contours_2154()
    emprise = contours.total_bounds
    sup = pd.read_csv(PROCESSED / "indicateurs.csv", sep=SEP, dtype={"code_insee": str})
    sup = sup[sup.indicateur == "superficie_ha"].set_index("code_insee").valeur.astype(float)
    tous = list(contours.code_insee) + [SIREN_NCPA]
    lignes = []

    def ajouter(indicateur, annee, serie):
        serie = serie.reindex(contours.code_insee, fill_value=0.0)
        serie.loc[SIREN_NCPA] = serie.sum()
        for c in tous:
            lignes.append({"code_insee": c, "indicateur": indicateur, "annee": annee, "valeur": serie[c]})
        return serie

    for annee, ressource in MILLESIMES.items():
        f = gpkg(ressource, "OCCUPATION_SOL.gpkg")
        couche = couche_occupation(f)
        g = lire_emprise(f, emprise, couche)
        cs, us = colonne(g, "code_cs", "cs"), colonne(g, "code_us", "us")
        g = g[[cs, us, "geometry"]].rename(columns={cs: "cs", us: "us"})
        d = par_commune(g, contours)
        print(f"  {annee} : {len(g)} polygones dans l'emprise, {d.ha.sum():,.0f} ha découpés")
        art = d[artificialise(d.cs, d.us)].groupby("code_insee").ha.sum()
        imp = d[d.cs.isin(CS_IMPERMEABLE)].groupby("code_insee").ha.sum()
        for surf, part, s in (("surf_artif_ha", "part_artif", art), ("surf_impermeable_ha", "part_impermeable", imp)):
            s = ajouter(surf, annee, s)                 # inclut le total NCPA
            # part recalculée sur le territoire, NCPA compris (une part ne se somme pas)
            for c in tous:
                lignes.append({"code_insee": c, "indicateur": part, "annee": annee,
                               "valeur": s[c] / sup[c] * 100})

    diff, recents = catalogue()
    if recents:
        print(f"  OCS GE : millésime(s) {recents} publié(s) pour le Calvados, non exploité(s) : déclarer leurs indicateurs")
    f = gpkg(diff, "DIFF_*.gpkg")
    g = lire_emprise(f, emprise)
    cols = {colonne(g, "cs_2020"): "cs20", colonne(g, "us_2020"): "us20",
            colonne(g, "cs_2023"): "cs23", colonne(g, "us_2023"): "us23"}
    g = g[list(cols) + ["geometry"]].rename(columns=cols)
    d = par_commune(g, contours)
    a20, a23 = artificialise(d.cs20, d.us20), artificialise(d.cs23, d.us23)
    nouv = ~a20 & a23
    ajouter("artif_2020_2023_ha", 2023, d[nouv].groupby("code_insee").ha.sum())
    ajouter("desartif_2020_2023_ha", 2023, d[a20 & ~a23].groupby("code_insee").ha.sum())
    ajouter("herbace_artif_2020_2023_ha", 2023, d[nouv & (d.cs20 == HERBACE)].groupby("code_insee").ha.sum())
    ajouter("agri_artif_2020_2023_ha", 2023, d[nouv & (d.us20 == US_AGRICOLE)].groupby("code_insee").ha.sum())

    df = ecrire_indicateurs(lignes, "ocsge")
    journal("ocsge", "Calvados, millésimes 2020 et 2023, différentiel 2020–2023", len(lignes), CATALOGUE,
            f"différentiel {diff[-10:]}" + (f" ; millésime(s) {', '.join(map(str, recents))} publié(s), non exploité(s)"
                                            if recents else ""))
    resume(df, "ocsge")


if __name__ == "__main__":
    main()
