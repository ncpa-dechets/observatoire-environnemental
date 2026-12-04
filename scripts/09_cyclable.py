"""
Aménagements cyclables (Geovelo, d'après OpenStreetMap, au schéma de la Base nationale des aménagements cyclables).

Fichier national GeoParquet (≈ 70 Mo, mensuel) : la ressource la plus récente est cherchée par l'API data.gouv.fr
et téléchargée dans data/raw/cyclable/. Chaque tronçon décrit le côté droit (`ame_d`) et le côté gauche (`ame_g`) ;
un tronçon compte une fois, dans la catégorie la plus protectrice de ses deux côtés. Les longueurs sont mesurées en
Lambert 93 après découpage par les communes.

Couche web : couches/amenagements_cyclables.geojson (NCPA + 1 km).

Usage : python scripts/09_cyclable.py   (après 01_referentiel_communes.py)
"""
import geopandas as gpd
import pandas as pd
import shapely

from commun import (AUJOURDHUI, COUCHES, LAMBERT93, PROCESSED, RAW, SEP, SIREN_NCPA, contours_2154,
                    ecrire_indicateurs, get_json, journal, resume, telecharger)

JEU = "https://www.data.gouv.fr/api/1/datasets/60a37b7f303fdf4f2654b73d/"
FICHIER = RAW / "cyclable" / "france.parquet"
# catégorie → types d'aménagement ; l'ordre est celui de la protection décroissante
CATEGORIES = {
    "voie_verte": {"VOIE VERTE"},
    "piste": {"PISTE CYCLABLE", "DOUBLE SENS CYCLABLE PISTE", "AMENAGEMENT MIXTE PIETON VELO HORS VOIE VERTE"},
    "bande": {"BANDE CYCLABLE", "DOUBLE SENS CYCLABLE BANDE", "DOUBLE SENS CYCLABLE NON MATERIALISE",
              "COULOIR BUS+VELO", "GOULOTTE"},
    "autre": {"AUTRE", "CHAUSSEE A VOIE CENTRALE BANALISEE", "VELO RUE", "ACCOTEMENT REVETU HORS CVCB"},
}
LIBELLES = {"voie_verte": "Voie verte", "piste": "Piste cyclable", "bande": "Bande ou double sens cyclable",
            "autre": "Autre aménagement"}
MARGE_COUCHE_M = 1_000


def categorie(d, g) -> str | None:
    for cat, types in CATEGORIES.items():
        if d in types or g in types:
            return cat
    # type inconnu (nouvelle valeur du schéma) mais non nul : « autre » plutôt que perdu
    return "autre" if any(x not in (None, "AUCUN") and not pd.isna(x) for x in (d, g)) else None


def main():
    meta = get_json(JEU)
    res = max((r for r in meta["resources"] if r["format"] == "parquet"), key=lambda r: r["last_modified"])
    print(f"Téléchargement de {res['title']}…")
    telecharger(res["url"], FICHIER)
    millesime = res["title"].replace("france-", "").replace(".parquet", "")

    com = contours_2154()
    ncpa = com.union_all()
    g = gpd.read_parquet(FICHIER, columns=["id_local", "ame_d", "ame_g", "statut_d", "nom_loc", "geometry"])
    g = g.to_crs(LAMBERT93)
    g = g[g.intersects(ncpa.buffer(MARGE_COUCHE_M))].copy()
    g = g[g.statut_d.fillna("EN SERVICE") == "EN SERVICE"]
    g["cat"] = [categorie(d, gg) for d, gg in zip(g.ame_d, g.ame_g)]
    g = g[g.cat.notna()]

    d = gpd.overlay(g[["id_local", "cat", "geometry"]], com, how="intersection", keep_geom_type=True)
    d["km"] = d.length / 1000
    km = d.pivot_table(index="code_insee", columns="cat", values="km", aggfunc="sum").reindex(com.code_insee)
    km = km.reindex(columns=list(CATEGORIES)).fillna(0.0)
    km.loc[SIREN_NCPA] = km.sum()
    total = km.sum(axis=1)

    pop = pd.read_csv(PROCESSED / "indicateurs.csv", sep=SEP, dtype={"code_insee": str})
    pop = pop[pop.indicateur == "population"].sort_values("annee").groupby("code_insee").valeur.last().astype(float)
    annee = AUJOURDHUI[:4]
    lignes = []
    for c in km.index:
        lignes.append({"code_insee": c, "indicateur": "km_cyclable", "annee": annee, "valeur": total[c]})
        for cat in CATEGORIES:
            lignes.append({"code_insee": c, "indicateur": f"km_cyclable_{cat}", "annee": annee, "valeur": km.loc[c, cat]})
        lignes.append({"code_insee": c, "indicateur": "km_cyclable_1000hab", "annee": annee,
                       "valeur": total[c] / pop[c] * 1000 if pop.get(c) else None})
    df = ecrire_indicateurs(lignes, "geovelo")

    # couche web : tronçons simplifiés, coordonnées à 1 m près
    web = g.copy()
    web["geometry"] = web.geometry.intersection(ncpa.buffer(MARGE_COUCHE_M)).simplify(3)
    web = web[~web.is_empty].to_crs("EPSG:4326")
    web["geometry"] = shapely.set_precision(web.geometry.values, 1e-5)
    web = web.assign(id=web.id_local, cat=web.cat, type=web.cat.map(LIBELLES),
                     nom=web.nom_loc.where(web.nom_loc.notna(), None))
    COUCHES.mkdir(parents=True, exist_ok=True)
    (COUCHES / "amenagements_cyclables.geojson").write_text(
        web[["id", "cat", "type", "nom", "geometry"]].to_json(drop_id=True).replace("NaN", "null"), encoding="utf-8")

    journal("geovelo", f"extraction du {millesime}", len(lignes), res["url"],
            f"{len(g)} tronçons aménagés sur NCPA + 1 km, {total[SIREN_NCPA]:.1f} km dans NCPA")
    resume(df, "geovelo")


if __name__ == "__main__":
    main()
