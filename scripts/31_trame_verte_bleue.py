"""
Trame verte et bleue : réservoirs de biodiversité et corridors des schémas régionaux de cohérence écologique (SRCE)
approuvés en 2014, repris par le SRADDET de Normandie (DREAL Normandie).

Deux archives Atom de geo-ide (le WFS ne sert que du GML), téléchargées dans data/raw/srce/ si absentes ou vieilles
(≈ 27 Mo et 20 Mo), lues dans le zip sur l'emprise de NCPA :
- réservoirs de biodiversité des SRCE bas et haut normands (`MILMAJ_REG` : milieu humide, littoral, boisé, ouvert) ;
- corridors de Basse-Normandie : vectorisation des matrices verte (`CD_SYM` V1 à V3) et bleue (B1, B2) ; le chiffre
  dit la robustesse face à la fragmentation (1 fragile, 2 robuste, 3 très robuste). Ces matrices couvrent l'essentiel
  du territoire : la part en corridor fragile est plus parlante que la part en corridor.

La Région met à jour la cartographie de la trame (étude de 2026, non publiée) : basculer sur elle quand elle paraîtra.

Usage : python scripts/31_trame_verte_bleue.py   (après 01_referentiel_communes.py)
"""
import time

import geopandas as gpd
import shapely

from commun import (COUCHES, LAMBERT93, RAW, SIREN_NCPA, contours_2154, ecrire_indicateurs, journal,
                    parts_surface, resume, telecharger)

ATOM = "https://atom.geo-ide.developpement-durable.gouv.fr/atomArchive/GetResource?id={}&dataType=dataset"
JEUX = {"reservoirs": ("79a57dcb-2c51-451b-92f3-e9a74bb07549", "drealnorm_srce_reservoir_s_r28"),
        "corridors": ("6da6efe7-60c5-4fd6-a095-52ece95578db", "drealnorm_srce_corridor_s_r25")}
ANNEE = 2014                    # approbation des SRCE (arrêtés de 2014), millésime des couches
MARGE_COUCHE_M = 1_000
SIMPLIFICATION_M = 15
SIMPLIFICATION_CORRIDORS_M = 30   # matrices dessinées au 1/100 000 : plus de détail n'a pas de sens
PRECISION_DEG = 1e-5            # ≈ 1 m
DOSSIER = RAW / "srce"
AGE_MAX_JOURS = 365
MILIEUX = {"Milieu humide": "humide", "Milieu littoral": "littoral", "Milieu boisé": "boise", "Milieu ouvert": "ouvert"}


def lire(jeu: str, emprise) -> gpd.GeoDataFrame:
    ident, nom = JEUX[jeu]
    archive = DOSSIER / f"{ident}.zip"
    if not archive.exists() or time.time() - archive.stat().st_mtime > AGE_MAX_JOURS * 86_400:
        print(f"Téléchargement de {nom}…")
        telecharger(ATOM.format(ident), archive)
    g = gpd.read_file(f"/vsizip/{archive.as_posix()}/dataset/{nom}.shp", bbox=tuple(emprise))
    if g.crs is None or g.crs.to_epsg() != 2154:
        g = g.to_crs(LAMBERT93)
    g["geometry"] = g.geometry.make_valid()
    return g


def surfaces(union, com, indicateur, lignes):
    total = 0.0
    for c, geom in zip(com.code_insee, com.geometry):
        ha = union.intersection(geom).area / 10_000
        total += ha
        lignes.append({"code_insee": c, "indicateur": indicateur, "annee": ANNEE, "valeur": ha})
    lignes.append({"code_insee": SIREN_NCPA, "indicateur": indicateur, "annee": ANNEE, "valeur": total})


def couche_web(g, ncpa, cat, nom_site, type_, nom, simplification=SIMPLIFICATION_M):
    """Polygones fusionnés par catégorie, découpés sur NCPA + 1 km, simplifiés : couche légère."""
    web = g.assign(geometry=g.geometry.intersection(ncpa.buffer(MARGE_COUCHE_M)), cat=cat)
    web = web.dissolve(by="cat", as_index=False)[["cat", "geometry"]]
    web["geometry"] = web.geometry.simplify(simplification)
    web = web[~web.is_empty].to_crs("EPSG:4326")
    web["geometry"] = shapely.set_precision(web.geometry.values, PRECISION_DEG)
    web = web.assign(nom_site=web.cat.map(nom_site), type=type_)
    COUCHES.mkdir(parents=True, exist_ok=True)
    (COUCHES / f"{nom}.geojson").write_text(
        web[["cat", "nom_site", "type", "geometry"]].to_json(drop_id=True).replace("NaN", "null"), encoding="utf-8")
    return len(web)


def main():
    com = contours_2154()
    ncpa = com.union_all()
    emprise = ncpa.buffer(2_000).bounds
    lignes = []

    res = lire("reservoirs", emprise)
    res = res[res.intersects(ncpa.buffer(MARGE_COUCHE_M))]
    inconnus = set(res.MILMAJ_REG) - set(MILIEUX)
    if inconnus:
        raise SystemExit(f"Milieux de réservoirs inconnus : {inconnus}")
    u_res = res.union_all()
    lignes += parts_surface(u_res, com, ncpa, "part_tvb_reservoirs", ANNEE)
    surfaces(u_res, com, "surf_tvb_reservoirs_ha", lignes)

    cor = lire("corridors", emprise)
    cor = cor[cor.intersects(ncpa.buffer(MARGE_COUCHE_M))]
    inconnus = set(cor.CD_SYM) - {"B1", "B2", "V1", "V2", "V3"}
    if inconnus:
        raise SystemExit(f"Classes de corridors inconnues : {inconnus}")
    lignes += parts_surface(cor[cor.CD_SYM.str[0] == "B"].union_all(), com, ncpa, "part_tvb_corridors_bleus", ANNEE)
    lignes += parts_surface(cor[cor.CD_SYM.str[0] == "V"].union_all(), com, ncpa, "part_tvb_corridors_verts", ANNEE)
    lignes += parts_surface(cor[cor.CD_SYM.isin({"B1", "V1"})].union_all(), com, ncpa,
                            "part_tvb_corridors_fragiles", ANNEE)

    n_res = couche_web(res, ncpa, res.MILMAJ_REG.map(MILIEUX),
                       {"humide": "Réservoir de milieux humides", "littoral": "Réservoir de milieux littoraux",
                        "boise": "Réservoir de milieux boisés", "ouvert": "Réservoir de milieux ouverts"},
                       "Trame verte et bleue, SRCE 2014", "tvb_reservoirs")
    n_cor = couche_web(cor, ncpa, cor.CD_SYM,
                       {"B1": "Corridor bleu fragile", "B2": "Corridor bleu robuste",
                        "V1": "Corridor vert fragile", "V2": "Corridor vert robuste", "V3": "Corridor vert très robuste"},
                       "Trame verte et bleue, SRCE 2014", "tvb_corridors", SIMPLIFICATION_CORRIDORS_M)

    df = ecrire_indicateurs(lignes, "dreal_srce")
    journal("dreal_srce", f"SRCE {ANNEE}", len(lignes), ATOM.format(JEUX["reservoirs"][0]),
            f"{len(res)} réservoirs et {len(cor)} corridors autour de NCPA ; couches de {n_res} et {n_cor} entités")
    resume(df, "dreal_srce")


if __name__ == "__main__":
    main()
