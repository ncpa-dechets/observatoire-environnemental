"""
Surfaces en agriculture biologique (certifiées ou en conversion) déclarées à la PAC.

- 2019 à 2023 : « Parcelles en agriculture biologique (AB) déclarées à la PAC » de l'Agence Bio, fichiers de la région
  Normandie sur data.gouv.fr (≈ 15 Mo par campagne, gardés dans data/raw/agriculture_bio/) ;
- à partir de 2025 : attribut `bio` du RPG diffusé par l'IGN (couche IGNF_RPG_PARCELLES-BIO_<année>), même champ
  (parcelles déclarées en bio à la PAC). La campagne 2024 n'est publiée ni par l'un ni par l'autre.

Les parcelles sont découpées par les contours communaux : une parcelle compte pour la commune où elle se trouve.
Lecture : 80 à 85 % des surfaces bio seulement, toutes ne faisant pas l'objet d'une demande d'aide PAC.
La part bio rapporte la surface bio à la surface déclarée au RPG la même année (17_rpg.py, à lancer avant).

Usage : python scripts/18_agriculture_bio.py
"""
import re

import geopandas as gpd
import pandas as pd

from commun import (AUJOURDHUI, LAMBERT93, PROCESSED, RAW, SEP, SIREN_NCPA, _session, contours_2154,
                    ecrire_indicateurs, get_json, journal, resume, telecharger)

JEU = "616d6531c2951bbe8bd97771"           # data.gouv.fr, Agence Bio
WFS = "https://data.geopf.fr/wfs/ows"
DOSSIER = RAW / "agriculture_bio"


def fichiers_agence_bio() -> dict[int, str]:
    """Année → URL du fichier Normandie (GeoPackage de préférence, sinon shapefile)."""
    d = get_json(f"https://www.data.gouv.fr/api/1/datasets/{JEU}/")
    urls = {}
    for r in d["resources"]:
        m = re.search(r"(\d{4})", r["title"])
        if "Normandie" in r["title"] and m and r["format"] in ("gpkg.zip", "shp.zip"):
            a = int(m.group(1))
            if a not in urls or r["format"] == "gpkg.zip":
                urls[a] = r["url"]
    if not urls:
        raise SystemExit("Agence Bio : aucun fichier Normandie dans le jeu data.gouv.fr")
    return dict(sorted(urls.items()))


def lire_agence_bio(annee: int, url: str, emprise) -> gpd.GeoDataFrame:
    f = DOSSIER / url.rsplit("/", 1)[1]
    if not f.exists():
        telecharger(url, f)
    interne = f.name.removesuffix(".zip")
    g = gpd.read_file(f"zip://{f}!{interne}", bbox=tuple(emprise))
    if g.crs is None or g.crs.to_epsg() != 2154:
        raise SystemExit(f"Agence Bio {annee} : projection inattendue {g.crs}")
    return g[["geometry"]]


def couches_ign() -> dict[int, str]:
    r = _session.get(WFS, params={"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetCapabilities"}, timeout=120)
    r.raise_for_status()
    couches = {}
    for nom in re.findall(r"<Name>([^<]+)</Name>", r.text):
        m = re.fullmatch(r"IGNF_RPG_PARCELLES-BIO_(\d{4}):parcelles_bio", nom)
        if m:
            couches[int(m.group(1))] = nom
    return couches


def lire_ign(typename: str, emprise) -> gpd.GeoDataFrame:
    bbox = f"{emprise[0]:.0f},{emprise[1]:.0f},{emprise[2]:.0f},{emprise[3]:.0f},urn:ogc:def:crs:EPSG::2154"
    p = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": typename, "COUNT": 5000,
         "SRSNAME": "EPSG:2154", "BBOX": bbox, "OUTPUTFORMAT": "application/json"}
    entites = get_json(WFS, p)["features"]
    if len(entites) >= 5000:
        raise SystemExit(f"{typename} : 5000 parcelles, réponse peut-être tronquée")
    g = gpd.GeoDataFrame.from_features(entites, crs=LAMBERT93)
    if len(g) and not g["bio"].all():
        raise SystemExit(f"{typename} : parcelles non bio dans la couche bio")
    return g[["geometry"]]


def main():
    contours = contours_2154()
    emprise = contours.total_bounds
    ind = pd.read_csv(PROCESSED / "indicateurs.csv", sep=SEP, dtype={"code_insee": str})
    rpg = ind[ind.indicateur == "surf_rpg_ha"].pivot(index="code_insee", columns="annee", values="valeur")
    if rpg.empty:
        raise SystemExit("Surface déclarée au RPG absente : lancer 17_rpg.py avant")

    sources = {a: ("Agence Bio", lambda a=a, u=u: lire_agence_bio(a, u, emprise))
               for a, u in fichiers_agence_bio().items()}
    sources |= {a: ("IGN", lambda t=t: lire_ign(t, emprise)) for a, t in couches_ign().items() if a not in sources}

    lignes = []
    for annee, (prod, lire) in sorted(sources.items()):
        g = lire()
        g["geometry"] = g.geometry.make_valid()
        d = gpd.overlay(g, contours, how="intersection", keep_geom_type=True)
        s = (d.geometry.area / 10_000).groupby(d.code_insee).sum().reindex(contours.code_insee, fill_value=0.0)
        s.loc[SIREN_NCPA] = s.sum()
        den = rpg[annee] if annee in rpg.columns else None
        for c, v in s.items():
            lignes.append({"code_insee": c, "indicateur": "surf_bio_ha", "annee": annee, "valeur": v})
            if den is not None:
                part = v / den[c] * 100 if den[c] > 0 else None
                lignes.append({"code_insee": c, "indicateur": "part_bio", "annee": annee, "valeur": part})
        if den is not None and s[SIREN_NCPA] > den[SIREN_NCPA]:
            raise SystemExit(f"Bio {annee} : {s[SIREN_NCPA]:.0f} ha bio > {den[SIREN_NCPA]:.0f} ha déclarés")
        print(f"  {annee} ({prod}) : {len(g)} parcelles, NCPA {s[SIREN_NCPA]:.0f} ha"
              + (f", {s[SIREN_NCPA] / den[SIREN_NCPA] * 100:.1f} % de la surface déclarée" if den is not None else ""))

    out = ecrire_indicateurs(lignes, "agence_bio")
    annees = sorted(sources)
    journal("agence_bio", f"campagnes {', '.join(map(str, annees))}", len(lignes),
            f"https://www.data.gouv.fr/datasets/{JEU} ; {WFS}",
            "Agence Bio jusqu'en 2023, attribut bio du RPG de l'IGN ensuite ; 2024 non publiée")
    resume(out, "agence_bio")


if __name__ == "__main__":
    main()
