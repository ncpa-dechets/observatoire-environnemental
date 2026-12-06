"""
Zones humides et milieux prédisposés à la présence de zones humides (DREAL Normandie).

Deux archives Atom de geo-ide (le WFS ne sert que du GML), téléchargées dans data/raw/zones_humides/ si absentes
(≈ 120 Mo et 40 Mo) et lues directement dans le zip, sur l'emprise de NCPA :
- inventaire régional des zones humides (photo-interprétation, inventaires de terrain, zonages réglementaires) ;
- milieux prédisposés du Calvados (MPPZH). Codes `dn` d'après la notice de juillet 2026 et le recoupement avec
  l'inventaire : 1 = fortement prédisposé, 101 = fortement prédisposé et probabilité significative du modèle
  national Patrinat, 102 = faiblement prédisposé et probabilité significative, 100 = probabilité significative
  seule, 2 = faiblement prédisposé.

Comme pour les zonages INPN, les polygones sont fusionnés avant tout calcul de part.

Usage : python scripts/07_zones_humides.py   (après 01_referentiel_communes.py)
"""
import time
from datetime import date

import geopandas as gpd
import shapely

from commun import (COUCHES, LAMBERT93, RAW, SIREN_NCPA, contours_2154, ecrire_indicateurs, journal,
                    parts_surface, resume, telecharger)

ATOM = "https://atom.geo-ide.developpement-durable.gouv.fr/atomArchive/GetResource?id={}&dataType=dataset"
JEUX = {"zh": ("be433f7d-cb7a-426a-92c5-491a6a155a62", "drealnorm_zh_s_r28"),
        "mppzh": ("a4b9578f-b364-44bb-9587-f4ff51558c20", "drealnorm_mppzh_s_014")}
DN_FORT = {1, 101}
DEGRADEES = "Zones humides dégradées"
MARGE_COUCHE_M = 1_000
SIMPLIFICATION_M = 15
PRECISION_DEG = 1e-5            # ≈ 1 m : la couche web reste légère
DOSSIER = RAW / "zones_humides"
AGE_MAX_JOURS = 180             # au-delà, l'archive est retéléchargée (l'inventaire est mis à jour sans calendrier)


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


def parts(union, com, ncpa, indicateur, lignes, annee):
    lignes += parts_surface(union, com, ncpa, indicateur, annee)


def surfaces(union, com, indicateur, lignes, annee):
    total = 0.0
    for c, geom in zip(com.code_insee, com.geometry):
        ha = union.intersection(geom).area / 10_000
        total += ha
        lignes.append({"code_insee": c, "indicateur": indicateur, "annee": annee, "valeur": ha})
    lignes.append({"code_insee": SIREN_NCPA, "indicateur": indicateur, "annee": annee, "valeur": total})


def main():
    com = contours_2154()
    ncpa = com.union_all()
    emprise = ncpa.buffer(2_000).bounds
    # date de l'archive lue, et non du jour de calcul : l'archive n'est retéléchargée que si elle a vieilli
    lignes = []

    zh = lire("zh", emprise)
    du = date.fromtimestamp((DOSSIER / f"{JEUX['zh'][0]}.zip").stat().st_mtime).isoformat()
    annee = du[:4]
    zh = zh[zh.intersects(ncpa.buffer(MARGE_COUCHE_M))]
    u_zh = zh.union_all()
    u_deg = zh[zh.leg_simpl == DEGRADEES].union_all()
    parts(u_zh, com, ncpa, "part_zones_humides", lignes, annee)
    surfaces(u_zh, com, "surf_zones_humides_ha", lignes, annee)
    surfaces(u_deg, com, "surf_zh_degradees_ha", lignes, annee)

    mp = lire("mppzh", emprise)
    parts(mp[mp.dn.astype(int).isin(DN_FORT)].union_all(), com, ncpa, "part_mppzh_fort", lignes, annee)

    # couche web : zones humides fusionnées par type, découpées sur NCPA + 1 km
    web = zh.assign(geometry=zh.geometry.intersection(ncpa.buffer(MARGE_COUCHE_M)))
    web = web.dissolve(by="typo", as_index=False)[["typo", "geometry"]]
    web["geometry"] = web.geometry.simplify(SIMPLIFICATION_M)
    web = web[~web.is_empty].to_crs("EPSG:4326")
    web["geometry"] = shapely.set_precision(web.geometry.values, PRECISION_DEG)
    web = web.assign(id_mnhn=web.typo, nom_site=web.typo, type="Zone humide (inventaire DREAL)")
    COUCHES.mkdir(parents=True, exist_ok=True)
    (COUCHES / "zones_humides.geojson").write_text(
        web[["id_mnhn", "nom_site", "type", "geometry"]].to_json(drop_id=True)
        .replace("NaN", "null"), encoding="utf-8")

    df = ecrire_indicateurs(lignes, "dreal_zh")
    journal("dreal_zh", f"inventaire téléchargé le {du}", len(lignes), ATOM.format(JEUX["zh"][0]),
            f"{len(zh)} polygones de zones humides dans l'emprise")
    resume(df, "dreal_zh")


if __name__ == "__main__":
    main()
