"""
Espèces observées par commune, d'après les occurrences publiées sur le GBIF (réseaux naturalistes, INPN, sciences
participatives).

Pour chaque commune, l'API `occurrence/search` est interrogée sur son contour (WKT simplifié à 50 m, anneaux
extérieurs dans le sens inverse des aiguilles d'une montre, comme le demande le GBIF), sans rien télécharger
d'autre que les facettes :
- une requête par année (2006 à l'année précédente), facette `speciesKey` : espèces vues cette année-là et nombre
  d'observations ;
- une requête par groupe (oiseaux, plantes vasculaires, insectes) sur toute la période, facette `speciesKey` :
  la taxonomie ne dépend pas de l'année, l'intersection avec les espèces de l'année donne le groupe.
Les indicateurs portent sur dix ans glissants terminés l'année indiquée (2015 et suivantes). Pour NCPA, les espèces
sont réunies (chaque espèce comptée une fois), les observations additionnées. La dernière fenêtre est provisoire :
les observations d'une année continuent d'arriver pendant plusieurs années.

Filtres : présences seulement, sans problème géospatial signalé, observations (ni fossiles ni spécimens de
collection). Aucun filtre sur l'incertitude de position : la moitié des observations n'en déclarent pas. Une
observation rattachée à une maille ou au centre d'une commune compte donc dans la commune où tombe son point.
Les observations en mer, hors des contours communaux, ne sont pas comptées.

Usage : python scripts/32_especes_gbif.py   (≈ 900 requêtes, une dizaine de minutes)
"""
import time

import geopandas as gpd
import shapely
from shapely.geometry.polygon import orient

from commun import AUJOURDHUI, SIREN_NCPA, contours_2154, ecrire_indicateurs, get_json, journal, resume

API = "https://api.gbif.org/v1/occurrence/search"
FILTRES = {"occurrenceStatus": "PRESENT", "hasGeospatialIssue": "false",
           "basisOfRecord": ["HUMAN_OBSERVATION", "OBSERVATION", "MACHINE_OBSERVATION", "OCCURRENCE"]}
GROUPES = {"nb_especes_oiseaux": 212, "nb_especes_plantes": 7707728, "nb_especes_insectes": 216}  # Aves, Tracheophyta, Insecta
FENETRE = 10
PREMIERE_FIN = 2015
SIMPLIFICATION_M = 50
PAGE = 10_000
PAUSE_S = 0.2


def wkt(geom) -> str:
    """Contour en WGS 84, simplifié, orienté pour le GBIF (anneau extérieur dans le sens trigonométrique)."""
    g = gpd.GeoSeries([geom.simplify(SIMPLIFICATION_M).buffer(0)], crs="EPSG:2154").to_crs("EPSG:4326").iloc[0]
    g = shapely.set_precision(g, 1e-5)
    parts = [orient(p, 1.0) for p in (g.geoms if g.geom_type == "MultiPolygon" else [g])]
    return (shapely.MultiPolygon(parts) if len(parts) > 1 else parts[0]).wkt


def especes(geometrie: str, **filtres) -> tuple[set[int], int]:
    """Espèces distinctes (speciesKey) et nombre d'observations, facette parcourue page par page."""
    cles, decalage, total = set(), 0, None
    while True:
        d = get_json(API, {"geometry": geometrie, "limit": 0, "facet": "speciesKey", "facetLimit": PAGE,
                           "facetOffset": decalage, **FILTRES, **filtres}, pause=PAUSE_S)
        total = d["count"] if total is None else total
        comptes = d["facets"][0]["counts"] if d.get("facets") else []
        cles |= {int(c["name"]) for c in comptes}
        if len(comptes) < PAGE:
            return cles, total
        decalage += PAGE


def main():
    com = contours_2154()
    derniere = int(AUJOURDHUI[:4]) - 1
    annees = range(PREMIERE_FIN - FENETRE + 1, derniere + 1)
    fins = range(PREMIERE_FIN, derniere + 1)
    lignes, union = [], {(ind, fin): set() for ind in ["nb_especes_observees", *GROUPES] for fin in fins}
    obs_ncpa = {fin: 0 for fin in fins}

    for i, (code, geom) in enumerate(zip(com.code_insee, com.geometry), 1):
        g = wkt(geom)
        par_annee = {a: especes(g, year=a) for a in annees}
        groupes = {ind: especes(g, taxonKey=cle, year=f"{annees[0]},{derniere}")[0] for ind, cle in GROUPES.items()}
        for fin in fins:
            fenetre = range(fin - FENETRE + 1, fin + 1)
            vues = set().union(*(par_annee[a][0] for a in fenetre))
            nb_obs = sum(par_annee[a][1] for a in fenetre)
            statut = "provisoire" if fin == derniere else ""
            for ind, ens in [("nb_especes_observees", vues), *[(k, vues & v) for k, v in groupes.items()]]:
                lignes.append({"code_insee": code, "indicateur": ind, "annee": fin, "valeur": len(ens),
                               "statut": statut})
                union[ind, fin] |= ens
            lignes.append({"code_insee": code, "indicateur": "nb_observations_especes", "annee": fin,
                           "valeur": nb_obs, "statut": statut})
            obs_ncpa[fin] += nb_obs
        print(f"  {i:2}/{len(com)} {code} : {len(groupes) + len(par_annee)} requêtes, "
              f"{lignes[-5]['valeur']} espèces sur {FENETRE} ans")

    for (ind, fin), ens in union.items():
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": fin, "valeur": len(ens),
                       "statut": "provisoire" if fin == derniere else ""})
    for fin, n in obs_ncpa.items():
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": "nb_observations_especes", "annee": fin, "valeur": n,
                       "statut": "provisoire" if fin == derniere else ""})

    df = ecrire_indicateurs(lignes, "gbif")
    journal("gbif", f"occurrences {annees[0]}–{derniere}, état du {AUJOURDHUI}", len(lignes), API,
            f"fenêtres de {FENETRE} ans terminées de {PREMIERE_FIN} à {derniere} ; la dernière est provisoire")
    resume(df, "gbif")


if __name__ == "__main__":
    t = time.time()
    main()
    print(f"{time.time() - t:.0f} s")
