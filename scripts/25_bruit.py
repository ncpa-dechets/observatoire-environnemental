"""
Bruit des infrastructures de transport (DDTM du Calvados) et logements exposés (BD TOPO).

Deux archives Atom de geo-ide, téléchargées dans data/raw/bruit/ si absentes (≈ 20 Mo et 2 Mo) :
- cartes de bruit stratégiques de 4e échéance (CBS 2022, approuvées le 23 février 2023), couches « INFRA » qui
  réunissent routes et voies ferrées : zones de type A (courbes isophones, Lden dès 55 dB, Ln dès 50 dB) et de type C
  (dépassement des valeurs limites : Lden 68 dB et Ln 62 dB pour les routes, Lden 73 dB et Ln 65 dB pour le fer) ;
- classement sonore des infrastructures (arrêté révisé le 11 septembre 2024) : tronçons routiers et ferroviaires
  de catégorie 1 (les plus bruyants) à 5, et secteurs affectés par le bruit (bandes de 10 à 300 m de part et d'autre).

Les zones sont fusionnées avant tout calcul de part (une maison au carrefour de deux routes n'est comptée qu'une fois).
Les logements exposés sont ceux des bâtiments de la BD TOPO (WFS Géoplateforme, `nombre_de_logements` > 0) dont le
point intérieur tombe dans la zone : une approche, les CBS ne publiant la population exposée que par infrastructure.

Usage : python scripts/25_bruit.py   (après 01_referentiel_communes.py)
"""
import re
import zipfile

import geopandas as gpd
import pandas as pd
import shapely

from commun import (COUCHES, LAMBERT93, RAW, SIREN_NCPA, _session, contours_2154, ecrire_couche, ecrire_indicateurs,
                    get_json, journal, resume, telecharger)

ATOM = ("https://atom.geo-ide.developpement-durable.gouv.fr/atomArchive/GetResource"
        "?id=fr-120066022-orphan-{}&dataType=datasetAggregate")
CBS = "b04e1cc2-89ac-4c1b-ae06-6595f80d1874"
CLASSEMENT = "623ebbce-94b4-4f71-bd6e-effa6dbc834d"
ANNEE_CBS, ANNEE_CLASSEMENT = 2022, 2024
WFS = "https://data.geopf.fr/wfs/ows"
PAGE = 5000
MARGE_COUCHE_M = 1_000
SIMPLIFICATION_M = 15
PRECISION_DEG = 1e-5
DOSSIER = RAW / "bruit"
CATEGORIES = {"1": "cat12", "2": "cat12", "3": "cat3", "4": "cat45", "5": "cat45"}


def couche(ident: str, motif: str, emprise) -> gpd.GeoDataFrame:
    """Couche de l'archive dont le nom de fichier se termine par `motif`, lue sur l'emprise."""
    archive = DOSSIER / f"{ident}.zip"
    if not archive.exists():
        print(f"Téléchargement de l'archive {ident}…")
        telecharger(ATOM.format(ident), archive)
    noms = [n for n in zipfile.ZipFile(archive).namelist() if n.endswith(motif + ".shp")]
    if len(noms) != 1:
        raise SystemExit(f"{motif} : {len(noms)} fichiers trouvés dans {archive.name}")
    g = gpd.read_file(f"/vsizip/{archive.as_posix()}/{noms[0]}", bbox=tuple(emprise))
    if g.crs is None or g.crs.to_epsg() != 2154:
        g = g.to_crs(LAMBERT93)
    g["geometry"] = g.geometry.make_valid()
    return g


def logements_bdtopo(emprise) -> gpd.GeoDataFrame:
    """Bâtiments de la BD TOPO qui comptent au moins un logement, en points intérieurs (Lambert 93)."""
    b = emprise
    filtre = f"nombre_de_logements>0 AND BBOX(geometrie,{b[0]:.0f},{b[1]:.0f},{b[2]:.0f},{b[3]:.0f},'EPSG:2154')"
    base = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": "BDTOPO_V3:batiment",
            "SRSNAME": "EPSG:2154", "CQL_FILTER": filtre}
    r = _session.get(WFS, params=base | {"RESULTTYPE": "hits"}, timeout=120)
    r.raise_for_status()
    annonce = int(re.search(r'numberMatched="(\d+)"', r.text).group(1))
    entites, debut = [], 0
    while debut < annonce:
        lot = get_json(WFS, base | {"OUTPUTFORMAT": "application/json", "COUNT": PAGE, "STARTINDEX": debut,
                                    "SORTBY": "cleabs", "PROPERTYNAME": "cleabs,nombre_de_logements,geometrie"})
        entites += lot["features"]
        debut += PAGE
        print(f"  BD TOPO : {len(entites)} / {annonce} bâtiments")
    if len(entites) != annonce:
        raise SystemExit(f"BD TOPO : {len(entites)} bâtiments reçus sur {annonce} annoncés")
    g = gpd.GeoDataFrame.from_features(entites, crs=LAMBERT93).drop_duplicates("cleabs")
    g["geometry"] = g.geometry.representative_point()
    g["logements"] = pd.to_numeric(g.nombre_de_logements).fillna(0)
    return g


def ajouter(lignes, code, ind, annee, v):
    lignes.append({"code_insee": code, "indicateur": ind, "annee": annee, "valeur": v})


def parts(union, com, ncpa, ind, annee, lignes):
    for c, geom in zip(com.code_insee, com.geometry):
        ajouter(lignes, c, ind, annee, union.intersection(geom).area / geom.area * 100)
    ajouter(lignes, SIREN_NCPA, ind, annee, union.intersection(ncpa).area / ncpa.area * 100)


def web_surfaces(g: gpd.GeoDataFrame, ncpa) -> gpd.GeoDataFrame:
    g = g.assign(geometry=g.geometry.intersection(ncpa.buffer(MARGE_COUCHE_M)).simplify(SIMPLIFICATION_M))
    g = g[~g.is_empty].to_crs("EPSG:4326")
    g["geometry"] = shapely.set_precision(g.geometry.values, PRECISION_DEG)
    return g


def main():
    com = contours_2154()
    ncpa = com.union_all()
    emprise = ncpa.buffer(2_000).bounds
    lignes = []

    # --- cartes de bruit stratégiques : zones fusionnées, routes et fer réunis
    a_ld = couche(CBS, "INFRA_A_LD_4EME_ECH_S_014", emprise)
    a_ln = couche(CBS, "INFRA_A_LN_4EME_ECH_S_014", emprise)
    c_ld = couche(CBS, "INFRA_C_LD_4EME_ECH_S_014", emprise)
    c_ln = couche(CBS, "INFRA_C_LN_4EME_ECH_S_014", emprise)
    u_ld, u_ln = a_ld.union_all(), a_ln.union_all()
    u_dep = pd.concat([c_ld, c_ln]).union_all()
    parts(u_ld, com, ncpa, "part_bruit_lden55", ANNEE_CBS, lignes)
    parts(u_ln, com, ncpa, "part_bruit_ln50", ANNEE_CBS, lignes)
    parts(u_dep, com, ncpa, "part_bruit_depassement", ANNEE_CBS, lignes)

    # --- logements exposés (BD TOPO, millésime courant) : point intérieur du bâtiment dans la zone
    bat = gpd.sjoin(logements_bdtopo(ncpa.bounds), com[["code_insee", "geometry"]], predicate="within")
    bat["lden55"] = bat.within(u_ld)
    bat["depassement"] = bat.within(u_dep)
    t = bat.groupby("code_insee").apply(lambda x: pd.Series({
        "total": x.logements.sum(), "lden55": x.logements[x.lden55].sum(),
        "depassement": x.logements[x.depassement].sum()}), include_groups=False)
    t = t.reindex(com.code_insee, fill_value=0)
    t.loc[SIREN_NCPA] = t.sum()
    for c, r in t.iterrows():
        ajouter(lignes, c, "logements_bruit_lden55", ANNEE_CBS, r.lden55)
        ajouter(lignes, c, "logements_bruit_depassement", ANNEE_CBS, r.depassement)
        ajouter(lignes, c, "part_logements_bruit_lden55", ANNEE_CBS,
                r.lden55 / r.total * 100 if r.total else None)

    # --- classement sonore : linéaire par catégorie, secteurs affectés
    routes = couche(CLASSEMENT, "CLASST_SONORE_ROUTE_L_014", emprise)
    fer = couche(CLASSEMENT, "CLASST_SONORE_FER_L_014", emprise)
    voies = pd.concat([
        gpd.GeoDataFrame({"cat": routes.CATEGORIE.astype(int).astype(str), "nom": routes.NOMTRONCON.str.strip(),
                          "type": "Route", "largeur": routes.LARGEUR}, geometry=routes.geometry, crs=LAMBERT93),
        gpd.GeoDataFrame({"cat": fer.CLASS_PROP.astype(int).astype(str), "nom": "Ligne " + fer.LIGNE.astype(str),
                          "type": "Voie ferrée", "largeur": fer.SECT_AFFEC}, geometry=fer.geometry, crs=LAMBERT93),
    ], ignore_index=True)
    inconnues = set(voies.cat) - set(CATEGORIES)
    if inconnues:
        raise SystemExit(f"Catégories de classement sonore inattendues : {sorted(inconnues)}")
    cumul = {k: 0.0 for k in ("total", "cat12", "cat3", "cat45")}
    for c, geom in zip(com.code_insee, com.geometry):
        km = voies.geometry.intersection(geom).length / 1000
        par = km.groupby(voies.cat.map(CATEGORIES)).sum()
        ajouter(lignes, c, "lineaire_voies_classees_km", ANNEE_CLASSEMENT, km.sum())
        cumul["total"] += km.sum()
        for k in ("cat12", "cat3", "cat45"):
            ajouter(lignes, c, f"lineaire_voies_{k}_km", ANNEE_CLASSEMENT, par.get(k, 0.0))
            cumul[k] += par.get(k, 0.0)
    ajouter(lignes, SIREN_NCPA, "lineaire_voies_classees_km", ANNEE_CLASSEMENT, cumul["total"])
    for k in ("cat12", "cat3", "cat45"):
        ajouter(lignes, SIREN_NCPA, f"lineaire_voies_{k}_km", ANNEE_CLASSEMENT, cumul[k])
    secteurs = couche(CLASSEMENT, "CLASST_SONORE_ZONE_BRUIT_ZSUP_014", emprise)
    parts(secteurs.union_all(), com, ncpa, "part_secteurs_affectes_bruit", ANNEE_CLASSEMENT, lignes)

    # --- couches web
    niveaux = a_ld[["LEGENDE", "geometry"]].dissolve(by="LEGENDE", as_index=False)
    niveaux = web_surfaces(niveaux, ncpa)
    ecrire_couche("bruit_lden", [
        {"type": "Feature", "geometry": shapely.geometry.mapping(g),
         "properties": {"id": f"lden{n}", "cat": str(n), "nom_site": f"Lden {n} dB(A) et plus" if n == "75" else
                        f"Lden {n} à {int(n) + 5} dB(A)", "type": "Carte de bruit stratégique 2022 (routes et fer)"}}
        for n, g in zip(niveaux.LEGENDE.astype(str), niveaux.geometry)])
    v = voies.assign(geometry=voies.geometry.intersection(ncpa.buffer(MARGE_COUCHE_M)).simplify(3))
    v = v[~v.is_empty].to_crs("EPSG:4326")
    v["geometry"] = shapely.set_precision(v.geometry.values, PRECISION_DEG)
    ecrire_couche("classement_sonore", [
        {"type": "Feature", "geometry": shapely.geometry.mapping(g),
         "properties": {"id": f"cs{i}", "cat": r.cat, "nom": r.nom, "type": r.type, "largeur": int(r.largeur)}}
        for i, (r, g) in enumerate(zip(v.itertuples(), v.geometry))])

    cbs = [l for l in lignes if l["annee"] == ANNEE_CBS]
    cls = [l for l in lignes if l["annee"] == ANNEE_CLASSEMENT]
    ecrire_indicateurs(cbs, "cbs_bruit")
    df = ecrire_indicateurs(cls, "classement_sonore")
    journal("cbs_bruit", "CBS 4e échéance (2022), BD TOPO courante", len(cbs), ATOM.format(CBS),
            f"{len(a_ld)} zones Lden, {len(bat)} bâtiments avec logements")
    journal("classement_sonore", "arrêté du 11 septembre 2024", len(cls), ATOM.format(CLASSEMENT),
            f"{len(voies)} tronçons classés dans l'emprise")
    resume(df, "cbs_bruit")
    resume(df, "classement_sonore")


if __name__ == "__main__":
    main()
