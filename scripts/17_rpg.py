"""
Registre parcellaire graphique (RPG, IGN d'après les déclarations PAC de l'ASP), de 2015 à la dernière campagne.

Parcelles lues par WFS sur la Géoplateforme (couches RPG.<année> et LANDUSE.AGRICULTURE<année>), paginées, découpées
par les contours communaux en Lambert 93 : une parcelle compte pour la commune où elle se trouve, pas pour celle du
siège de l'exploitation (à la différence du recensement agricole). Les surfaces non déclarées à la PAC (une petite
part de la surface agricole) manquent.

Groupes de cultures du RPG :
- prairies permanentes : groupe 18 ; prairies temporaires : groupe 19 ;
- cultures (terres labourables) : groupes 1 à 16 (céréales, oléagineux, protéagineux, fourrages annuels dont le
  maïs ensilage, gels), 24 à 26 ;
- le reste (estives et landes, vergers, vignes, divers) n'entre dans aucune des trois parts.

Croisements :
- prairies retournées : prairie permanente l'année N-1, culture l'année N. Les contours des parcelles bougent d'une
  campagne à l'autre : les prairies sont rognées de 3 m et les morceaux de moins de 0,1 ha écartés ;
- prairies artificialisées : prairies (permanentes ou temporaires) du RPG 2020, rognées de 3 m, artificialisées
  entre 2020 et 2023 d'après le différentiel de l'OCS GE (même définition que 06_ocsge.py).

Usage : python scripts/17_rpg.py   (après 01_referentiel_communes.py ; l'OCS GE est téléchargée si absente)
"""
import importlib
import json
import re

import geopandas as gpd
import pandas as pd

from commun import (AUJOURDHUI, LAMBERT93, PROCESSED, RAW, SEP, SIREN_NCPA, session, contours_2154,
                    ecrire_indicateurs, journal, resume, wfs_pages)

WFS = "https://data.geopf.fr/wfs/ows"
PAGE = 5000
DOSSIER = RAW / "rpg"
PREMIERE = 2015                         # avant 2015, des îlots et non des parcelles : pas comparable
PRAIRIE_PERM, PRAIRIE_TEMP = {"18"}, {"19"}
CULTURES = {str(g) for g in [*range(1, 17), 24, 25, 26]}
ROGNAGE_M, MORCEAU_MIN_HA = 3, 0.1


def couches_disponibles() -> dict[int, str]:
    """Année → couche des parcelles graphiques, d'après les capacités du WFS."""
    r = session.get(WFS, params={"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetCapabilities"}, timeout=120)
    r.raise_for_status()
    couches = {}
    for nom in re.findall(r"<Name>([^<]+)</Name>", r.text):
        m = re.fullmatch(r"(?:RPG\.|LANDUSE\.AGRICULTURE)(\d{4}):parcelles_graphiques", nom)
        if m and int(m.group(1)) >= PREMIERE:
            couches[int(m.group(1))] = nom
    if not couches:
        raise SystemExit("RPG : aucune couche de parcelles dans les capacités du WFS")
    return dict(sorted(couches.items()))


def cle_de_tri(typename: str) -> str:
    """Attribut d'ordre stable des parcelles : id_parcel jusqu'en 2024, puis îlot et numéro de parcelle."""
    r = session.get(WFS, params={"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "DescribeFeatureType",
                                 "TYPENAMES": typename}, timeout=120)
    r.raise_for_status()
    champs = set(re.findall(r'name="(\w+)"', r.text))
    if "id_parcel" in champs:
        return "id_parcel"
    if {"num_ilot", "num_parcel"} <= champs:
        return "num_ilot,num_parcel"
    raise SystemExit(f"RPG {typename} : aucun identifiant de parcelle pour trier la lecture ({sorted(champs)})")


def parcelles(annee: int, typename: str, emprise, derniere: bool) -> gpd.GeoDataFrame:
    """Toutes les parcelles de l'emprise, page par page ; copie locale réutilisée sauf pour la dernière campagne."""
    f = DOSSIER / f"rpg_{annee}.geojson"
    if not f.exists() or derniere:
        bbox = f"{emprise[0]:.0f},{emprise[1]:.0f},{emprise[2]:.0f},{emprise[3]:.0f},urn:ogc:def:crs:EPSG::2154"
        params = {"TYPENAMES": typename, "SRSNAME": "EPSG:2154", "BBOX": bbox}
        entites = wfs_pages(WFS, params, page=PAGE, tri=cle_de_tri(typename))
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"type": "FeatureCollection", "features": entites}), encoding="utf-8")
    g = gpd.read_file(f)
    if g.crs is None or g.crs.to_epsg() != 2154:
        g = g.set_crs(LAMBERT93, allow_override=True)
    g["code_group"] = g.code_group.astype(str).str.strip()
    g["geometry"] = g.geometry.make_valid()
    return g[["code_group", "geometry"]]


def par_commune(g: gpd.GeoDataFrame, contours: gpd.GeoDataFrame) -> pd.DataFrame:
    d = gpd.overlay(g, contours, how="intersection", keep_geom_type=True)
    d["ha"] = d.geometry.area / 10_000
    return d


def surfaces(d: pd.DataFrame, groupes: set[str] | None, contours) -> pd.Series:
    s = d if groupes is None else d[d.code_group.isin(groupes)]
    s = s.groupby("code_insee").ha.sum().reindex(contours.code_insee, fill_value=0.0)
    s.loc[SIREN_NCPA] = s.sum()
    return s


def croisement(avant: gpd.GeoDataFrame, apres: gpd.GeoDataFrame, contours, min_ha: float) -> pd.Series:
    """Surface de `avant` ∩ `apres` par commune, en hectares. `avant` est rogné de quelques mètres et les morceaux
    plus petits que `min_ha` sont écartés : ce sont des franges dues au redécoupage des parcelles."""
    a = avant.geometry.union_all().buffer(-ROGNAGE_M)
    x = gpd.GeoDataFrame(geometry=[a.intersection(apres.geometry.union_all())], crs=LAMBERT93).explode()
    x = x[~x.geometry.is_empty & (x.geometry.area >= min_ha * 10_000)]
    s = pd.Series(dtype=float)
    if len(x):
        d = gpd.overlay(x, contours, how="intersection", keep_geom_type=True)
        s = (d.geometry.area / 10_000).groupby(d.code_insee).sum()
    s = s.reindex(contours.code_insee, fill_value=0.0)
    s.loc[SIREN_NCPA] = s.sum()
    return s


def artificialisation_ocsge(contours) -> gpd.GeoDataFrame:
    """Surfaces devenues artificialisées entre 2020 et 2023 (différentiel OCS GE, règles de 06_ocsge.py)."""
    oc = importlib.import_module("06_ocsge")
    f = oc.gpkg(oc.catalogue()[0], "DIFF_*.gpkg")      # différentiel le plus récent, comme 06_ocsge.py
    g = gpd.read_file(f, bbox=tuple(contours.total_bounds))
    cols = {oc.colonne(g, "cs_2020"): "cs20", oc.colonne(g, "us_2020"): "us20",
            oc.colonne(g, "cs_2023"): "cs23", oc.colonne(g, "us_2023"): "us23"}
    g = g[list(cols) + ["geometry"]].rename(columns=cols).to_crs(LAMBERT93)
    g = g[~oc.artificialise(g.cs20, g.us20) & oc.artificialise(g.cs23, g.us23)]
    g["geometry"] = g.geometry.make_valid()
    return g


def main():
    contours = contours_2154()
    emprise = contours.total_bounds
    sup = pd.read_csv(PROCESSED / "indicateurs.csv", sep=SEP, dtype={"code_insee": str})
    sup = sup[sup.indicateur == "superficie_ha"].set_index("code_insee").valeur.astype(float)
    couches = couches_disponibles()
    derniere = max(couches)
    lignes, annuelles = [], {}

    def ajouter(ind, annee, serie):
        for c, v in serie.items():
            lignes.append({"code_insee": c, "indicateur": ind, "annee": annee, "valeur": v})

    for annee, typename in couches.items():
        g = parcelles(annee, typename, emprise, annee == derniere)
        inconnus = set(g.code_group) - PRAIRIE_PERM - PRAIRIE_TEMP - CULTURES - {str(i) for i in range(17, 29)}
        if inconnus:
            raise SystemExit(f"RPG {annee} : groupes de cultures inattendus {sorted(inconnus)}")
        d = par_commune(g, contours)
        tot = surfaces(d, None, contours)
        pp = surfaces(d, PRAIRIE_PERM, contours)
        ajouter("surf_rpg_ha", annee, tot)
        ajouter("part_rpg_territoire", annee, tot / sup.reindex(tot.index) * 100)
        ajouter("surf_prairies_perm_ha", annee, pp)
        for ind, groupes in (("part_prairies_perm", PRAIRIE_PERM), ("part_prairies_temp", PRAIRIE_TEMP),
                             ("part_cultures", CULTURES)):
            s = pp if groupes is PRAIRIE_PERM else surfaces(d, groupes, contours)
            ajouter(ind, annee, (s / tot * 100).where(tot > 0))
        annuelles[annee] = g
        print(f"  {annee} : {len(g)} parcelles, NCPA {tot[SIREN_NCPA]:,.0f} ha déclarés, "
              f"{pp[SIREN_NCPA] / tot[SIREN_NCPA] * 100:.1f} % de prairies permanentes")

    for annee in list(annuelles)[1:]:
        avant, apres = annuelles[annee - 1] if annee - 1 in annuelles else None, annuelles[annee]
        if avant is None:
            continue
        r = croisement(avant[avant.code_group.isin(PRAIRIE_PERM)], apres[apres.code_group.isin(CULTURES)], contours,
                       MORCEAU_MIN_HA)
        ajouter("prairies_retournees_ha", annee, r)
        print(f"  prairies permanentes {annee - 1} cultivées en {annee} : {r[SIREN_NCPA]:.0f} ha")

    if 2020 in annuelles:
        rpg20 = annuelles[2020]
        art = artificialisation_ocsge(contours)
        s = croisement(rpg20[rpg20.code_group.isin(PRAIRIE_PERM | PRAIRIE_TEMP)], art, contours, 0)
        ajouter("prairies_artif_2020_2023_ha", 2023, s)
        print(f"  prairies du RPG 2020 artificialisées entre 2020 et 2023 : {s[SIREN_NCPA]:.1f} ha")

    out = ecrire_indicateurs(lignes, "ign_rpg")
    journal("ign_rpg", f"campagnes {min(couches)}–{derniere}, collecte du {AUJOURDHUI}", len(lignes), WFS,
            f"{len(couches)} campagnes ; prairies artificialisées : différentiel OCS GE 2020–2023 × RPG 2020")
    resume(out, "ign_rpg")


if __name__ == "__main__":
    main()
