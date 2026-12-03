"""
Zonages du patrimoine naturel (PatriNat / INPN) via le WFS de la Géoplateforme.

Pour chaque famille (ZNIEFF I, ZNIEFF II, Natura 2000, protection forte), les sites sont
fusionnés AVANT le calcul des parts : un recouvrement n'est jamais compté deux fois.
La part NCPA est recalculée sur l'union, jamais moyennée à partir des communes.

Sorties : indicateurs.csv (format long), couches/<famille>.geojson (découpées, simplifiées,
WGS84) et sorties/observatoire.gpkg pour QGIS.

Usage : python scripts/02_zonages_inpn.py
"""
import json

import geopandas as gpd
import pandas as pd

from commun import (AUJOURDHUI, COUCHES, LAMBERT93, RAW, SIREN_NCPA, SORTIES, contours_2154,
                    ecrire_indicateurs, get_json, journal, reparer_texte, resume)

WFS = "https://data.geopf.fr/wfs/ows"
FAMILLES = {
    "znieff1": {"l": "ZNIEFF de type I", "couches": {"patrinat_znieff1:znieff1": "ZNIEFF I"}},
    "znieff2": {"l": "ZNIEFF de type II", "couches": {"patrinat_znieff2:znieff2": "ZNIEFF II"}},
    "natura2000": {"l": "Natura 2000", "couches": {"patrinat_sic:sic": "ZSC / SIC (directive Habitats)",
                                                   "patrinat_zps:zps": "ZPS (directive Oiseaux)"}},
    "protection_forte": {"l": "Protection forte ou foncière", "couches": {
        "patrinat_apb:apb": "Arrêté de protection de biotope",
        "patrinat_rnn:rnn": "Réserve naturelle nationale",
        "patrinat_rnr:rnr": "Réserve naturelle régionale",
        "patrinat_cdl2:cdl": "Conservatoire du littoral"}},
}
SEUIL_PRESENCE_M2 = 10_000      # un site « présent » dans une commune y a au moins 1 ha
MARGE_COUCHE_M = 1_000           # couches web : découpées sur NCPA + 1 km
SIMPLIFICATION_M = 12


def telecharger_couche(typename: str, bbox) -> gpd.GeoDataFrame:
    """Toutes les entités de la couche dans l'emprise (pagination par lots de 1 000)."""
    entites, debut = [], 0
    while True:
        p = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": typename,
             "OUTPUTFORMAT": "application/json", "COUNT": 1000, "STARTINDEX": debut,
             "SRSNAME": "EPSG:2154",       # sans cela, le service renvoie du Web Mercator
             "BBOX": f"{bbox[0]:.0f},{bbox[1]:.0f},{bbox[2]:.0f},{bbox[3]:.0f},EPSG:2154"}
        lot = get_json(WFS, p)["features"]
        entites += lot
        if len(lot) < 1000:
            break
        debut += 1000
    dossier = RAW / "inpn" / AUJOURDHUI
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / f"{typename.split(':')[1]}.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": entites}, ensure_ascii=False), encoding="utf-8")
    if not entites:
        return gpd.GeoDataFrame(columns=["id_mnhn", "nom_site", "url_fiche", "geometry"], crs=LAMBERT93)
    g = gpd.GeoDataFrame.from_features(entites, crs=LAMBERT93)
    g["nom_site"] = g.nom_site.map(reparer_texte)
    return g


def main():
    com = contours_2154()
    ncpa = com.dissolve().geometry.iloc[0]
    emprise = ncpa.buffer(2_000).bounds
    zone_couche = ncpa.buffer(MARGE_COUCHE_M)
    lignes, gpkg = [], {}
    nb_sites = 0

    for fam, conf in FAMILLES.items():
        parts = []
        for typename, type_l in conf["couches"].items():
            g = telecharger_couche(typename, emprise)
            if len(g):
                g = g[["id_mnhn", "nom_site", "url_fiche", "geometry"]].assign(type=type_l)
                parts.append(g)
            print(f"  {typename:<28} {len(g)} entités dans l'emprise")
        sites = (gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=LAMBERT93)
                 if parts else gpd.GeoDataFrame(columns=["id_mnhn", "nom_site", "url_fiche", "type", "geometry"],
                                                geometry="geometry", crs=LAMBERT93))
        sites["geometry"] = sites.geometry.make_valid()
        sites = sites[sites.intersects(zone_couche)].reset_index(drop=True)
        union = sites.union_all() if len(sites) else None

        # parts de surface sur l'union de la famille
        for c, geom in zip(com.code_insee, com.geometry):
            part = (union.intersection(geom).area / geom.area * 100) if union is not None else 0.0
            if fam in ("znieff1", "znieff2", "natura2000", "protection_forte"):
                lignes.append({"code_insee": c, "indicateur": f"part_{fam}", "annee": AUJOURDHUI[:4], "valeur": part})
        part_ncpa = (union.intersection(ncpa).area / ncpa.area * 100) if union is not None else 0.0
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": f"part_{fam}", "annee": AUJOURDHUI[:4],
                       "valeur": part_ncpa})

        # couche web : découpée et simplifiée, une entité par site
        if len(sites):
            web = sites.copy()
            web["geometry"] = web.geometry.intersection(zone_couche).simplify(SIMPLIFICATION_M)
            web = web[~web.is_empty]
            web["famille"] = fam
            gpkg[fam] = web
            sortie = web.to_crs("EPSG:4326")[["id_mnhn", "nom_site", "type", "url_fiche", "geometry"]]
            (COUCHES / f"{fam}.geojson").parent.mkdir(parents=True, exist_ok=True)
            (COUCHES / f"{fam}.geojson").write_text(sortie.to_json(drop_id=True, to_wgs84=True)
                                                    .replace("NaN", "null"), encoding="utf-8")
            nb_sites += len(web)
        print(f"{conf['l']:<30} {len(sites)} sites, {part_ncpa:.1f} % de NCPA")

        # nombre de sites présents (≥ 1 ha dans la commune), comptés une fois pour NCPA
        if fam in ("znieff1", "znieff2", "natura2000"):
            gpkg.setdefault("_presence", []).append(sites.assign(famille=fam))

    presence = pd.concat(gpkg.pop("_presence"), ignore_index=True)
    for ind, fams in {"nb_znieff": ("znieff1", "znieff2"), "nb_natura2000": ("natura2000",)}.items():
        s = presence[presence.famille.isin(fams)]
        tous = set()
        for c, geom in zip(com.code_insee, com.geometry):
            ids = {i for i, g in zip(s.id_mnhn, s.geometry) if g.intersection(geom).area >= SEUIL_PRESENCE_M2}
            tous |= ids
            lignes.append({"code_insee": c, "indicateur": ind, "annee": AUJOURDHUI[:4], "valeur": len(ids)})
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": AUJOURDHUI[:4], "valeur": len(tous)})

    df = ecrire_indicateurs(lignes, "inpn")
    journal("inpn", f"situation au {AUJOURDHUI}", len(lignes), WFS,
            f"{nb_sites} sites découpés sur NCPA + 1 km")
    resume(df, "inpn")

    SORTIES.mkdir(exist_ok=True)
    f = SORTIES / "observatoire.gpkg"
    com.to_file(f, layer="communes", driver="GPKG")
    for fam, g in gpkg.items():
        g.to_file(f, layer=f"inpn_{fam}", driver="GPKG")


if __name__ == "__main__":
    main()
