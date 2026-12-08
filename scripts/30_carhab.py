"""
Habitats naturels et semi-naturels : cartographie nationale CarHab (PatriNat, OFB-MNHN), WFS de la Géoplateforme.

CarHab croise une physionomie de végétation (prairie fauchée, forêt mature…) issue d'images Sentinel, du RPG, de la
BD Forêt et de la BD TOPO, et un biotope modélisé (sol acide ou basique, sec à humide), au 1/25 000. C'est une carte
modélisée, pas un inventaire de terrain : chaque département y porte une note de conformité aux connaissances locales.
Les zones bâties et l'estran ne sont pas cartographiés (un tiers seulement de Cabourg est couvert).

Les polygones forment une partition (aucun recouvrement) : les surfaces se somment sans fusion préalable. Toutes les
parts se rapportent à la superficie communale, comme les zonages ; NCPA est recalculée sur ses totaux.
Les habitats semi-naturels se décomposent en quatre détails dont la somme fait le total (contrôlé par check_data).
Sur la carte, CarHab s'affiche en images (WMS Carhab_habitat) : 10 000 polygones alourdiraient trop la page.

Sorties : indicateurs.csv (format long), couche « carhab_habitats » de sorties/observatoire.gpkg pour QGIS.

Usage : python scripts/30_carhab.py   (après 01_referentiel_communes.py ; ≈ 115 Mo téléchargés)
"""
import json

import geopandas as gpd

from commun import (AUJOURDHUI, LAMBERT93, RAW, SIREN_NCPA, SORTIES, contours_2154, ecrire_indicateurs, journal,
                    reparer_texte, resume, wfs_pages)

WFS = "https://data.geopf.fr/wfs/ows"
COUCHE = "Carhab_habitat:habitats_carhab"
LOT = 5000

# physionomies CarHab (code_physio) → détail des habitats semi-naturels ; None : hors semi-naturel
DETAILS = {
    "3100": "prairies", "3301": "prairies", "3302": "prairies",         # pelouse, prairies fauchée et pâturée
    "3200": "fourres", "4100": "fourres", "4200": "fourres", "4300": "fourres",   # herbacée haute, fourrés
    "5100": "forets", "5212": "forets",                                 # forêts pionnière et mature de feuillus
    "6000": "eau_mineral", "2100": "eau_mineral",                       # surface en eau, minéral végétalisé
    "5220": None,                                                       # plantation forestière
    "2200": None,                                                       # minéral non ou peu végétalisé
    "7100": None, "7200": None, "8001": None, "8002": None,             # cultures permanentes, vergers, cultures
}
# biotope sur sol humide ou aquatique (le service abîme parfois le « à » : on ne lit que le début du libellé)
HUMIDE = ("humide", "légèrement humide", "aquatique")


def telecharger(emprise) -> gpd.GeoDataFrame:
    entites = wfs_pages(WFS, {"TYPENAMES": COUCHE, "SRSNAME": "EPSG:2154",
                              "BBOX": ",".join(f"{v:.0f}" for v in emprise) + ",EPSG:2154"},
                        page=LOT, tri="id_polygone_carhab")
    dossier = RAW / "carhab" / AUJOURDHUI
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "habitats_carhab.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": entites}, ensure_ascii=False), encoding="utf-8")
    print(f"  {len(entites)} polygones dans l'emprise")
    g = gpd.GeoDataFrame.from_features(entites, crs=LAMBERT93)
    for c in ("nom_physio", "nom_simplifie_hab", "humidite_edaphique"):
        g[c] = g[c].map(reparer_texte)
    return g


def classer(g: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    inconnus = set(g.code_physio) - set(DETAILS)
    if inconnus:
        raise SystemExit(f"CarHab : physionomies non classées {sorted(inconnus)} : compléter DETAILS")
    detail = g.code_physio.map(DETAILS)
    humide = g.humidite_edaphique.fillna("").str.startswith(HUMIDE)
    return g.assign(detail=detail, humide=detail.notna() & humide)


def main():
    com = contours_2154()
    ncpa = com.union_all()
    g = classer(telecharger(ncpa.buffer(100).bounds))
    g = g[g.intersects(ncpa)].reset_index(drop=True)
    g["geometry"] = g.geometry.make_valid()
    d = gpd.overlay(g[["id_polygone_carhab", "detail", "humide", "geometry"]], com, how="intersection",
                    keep_geom_type=True)
    d["ha"] = d.area / 10_000

    ha_com = com.set_index("code_insee").area / 10_000
    codes = list(ha_com.index)
    surf = {"carto": d.groupby("code_insee").ha.sum(),
            "semi_naturels": d[d.detail.notna()].groupby("code_insee").ha.sum(),
            "humides": d[d.humide].groupby("code_insee").ha.sum(),
            **{k: d[d.detail == k].groupby("code_insee").ha.sum() for k in ("prairies", "fourres", "forets",
                                                                             "eau_mineral")}}
    surf = {k: s.reindex(codes, fill_value=0.0) for k, s in surf.items()}
    for s in surf.values():
        s.loc[SIREN_NCPA] = s.sum()
    ha_com.loc[SIREN_NCPA] = ncpa.area / 10_000

    annee = AUJOURDHUI[:4]
    lignes = []
    for c in ha_com.index:
        lignes.append({"code_insee": c, "indicateur": "surf_carhab_semi_naturels_ha", "annee": annee,
                       "valeur": surf["semi_naturels"][c]})
        for k in ("semi_naturels", "prairies", "fourres", "forets", "eau_mineral", "humides"):
            lignes.append({"code_insee": c, "indicateur": f"part_carhab_{k}", "annee": annee,
                           "valeur": surf[k][c] / ha_com[c] * 100})
    df = ecrire_indicateurs(lignes, "carhab")

    couverture = surf["carto"][SIREN_NCPA] / ha_com[SIREN_NCPA] * 100
    conformite = (g.assign(ha=g.area / 10_000).groupby("conformite_physio_departementale").ha.sum()
                  / (g.area.sum() / 10_000) * 100)
    conforme = conformite.get("Conforme aux connaissances", 0)
    journal("carhab", f"cartographie nationale au {AUJOURDHUI}", len(lignes), WFS,
            f"{len(g)} polygones dans NCPA, {couverture:.0f} % du territoire cartographié (zones bâties et estran "
            f"exclus), physionomie conforme aux connaissances départementales sur {conforme:.0f} % de la surface")
    resume(df, "carhab")
    print(f"  territoire cartographié : {couverture:.1f} %")

    SORTIES.mkdir(exist_ok=True)
    g[["id_polygone_carhab", "code_physio", "nom_physio", "nom_simplifie_hab", "humidite_edaphique",
       "acidite_edaphique", "detail", "humide", "conformite_physio_departementale", "geometry"]].to_file(
        SORTIES / "observatoire.gpkg", layer="carhab_habitats", driver="GPKG")


if __name__ == "__main__":
    main()
