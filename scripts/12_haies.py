"""
Haies : couche nationale des haies du Dispositif de suivi des bocages (IGN, OFB), WFS de la Géoplateforme.

Linéaire découpé par commune en Lambert 93 ; densité en mètres de haie par hectare. La couche décrit un état
(photo-interprétation d'orthophotos récentes) : l'évolution du linéaire demandera un second millésime.
Sur la carte, les haies s'affichent en images (WMS HAIES.BOCAGES) : 35 000 tronçons alourdiraient trop la page.

Usage : python scripts/12_haies.py   (après 01_referentiel_communes.py)
"""
import geopandas as gpd

from commun import (AUJOURDHUI, LAMBERT93, SIREN_NCPA, contours_2154, ecrire_indicateurs, get_json, journal,
                    resume)

WFS = "https://data.geopf.fr/wfs/ows"
COUCHE = "HAIES.BOCAGES:haie"
LOT = 5000


def telecharger(emprise) -> gpd.GeoDataFrame:
    entites, debut = [], 0
    while True:
        p = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": COUCHE,
             "OUTPUTFORMAT": "application/json", "COUNT": LOT, "STARTINDEX": debut, "SRSNAME": "EPSG:2154",
             "SORTBY": "cleabs",                    # ordre stable : la pagination ne saute ni ne double rien
             "BBOX": ",".join(f"{v:.0f}" for v in emprise) + ",EPSG:2154"}
        lot = get_json(WFS, p)["features"]
        entites += lot
        print(f"  {len(entites)} tronçons…")
        if len(lot) < LOT:
            break
        debut += LOT
    g = gpd.GeoDataFrame.from_features(entites, crs=LAMBERT93)
    return g.drop_duplicates("cleabs")


def main():
    com = contours_2154()
    ncpa = com.union_all()
    g = telecharger(ncpa.buffer(100).bounds)
    g = g[g.intersects(ncpa)]
    d = gpd.overlay(g[["cleabs", "geometry"]], com, how="intersection", keep_geom_type=True)
    km = d.assign(km=d.length / 1000).groupby("code_insee").km.sum().reindex(com.code_insee, fill_value=0.0)
    ha = com.set_index("code_insee").area / 10_000
    km.loc[SIREN_NCPA], ha.loc[SIREN_NCPA] = km.sum(), ncpa.area / 10_000
    annee = AUJOURDHUI[:4]
    lignes = []
    for c in km.index:
        lignes += [{"code_insee": c, "indicateur": "lineaire_haies_km", "annee": annee, "valeur": km[c]},
                   {"code_insee": c, "indicateur": "densite_haies_ml_ha", "annee": annee,
                    "valeur": km[c] * 1000 / ha[c]}]
    df = ecrire_indicateurs(lignes, "haies")
    maj = str(g.date_modification.max())[:10] if "date_modification" in g else ""
    journal("haies", f"couche nationale au {AUJOURDHUI} (dernière modification {maj})", len(lignes), WFS,
            f"{len(g)} tronçons dans NCPA")
    resume(df, "haies")


if __name__ == "__main__":
    main()
