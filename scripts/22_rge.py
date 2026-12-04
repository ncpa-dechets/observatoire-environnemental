"""
Entreprises « Reconnu garant de l'environnement » (RGE), ADEME (action HAB3.2 du PCAET).

- Série : historique des qualifications RGE depuis 2014 (jeu `historique-rge`). Chaque ligne est une version d'une
  qualification d'entreprise, valable du `date_debut` au `date_fin` de la ligne, la qualification courant du
  `lien_date_debut` au `lien_date_fin`. Une entreprise compte au 1er janvier d'une année si au moins une de ses
  qualifications est en cours à cette date. Entreprises distinctes par SIRET (établissement qualifié). Série depuis
  2016 : l'historique, ouvert en août 2014, ne se remplit qu'au fil de 2015 (6 entreprises au 1er janvier 2015).
- Par domaine : travaux d'efficacité énergétique, installations d'énergies renouvelables. La nomenclature actuelle
  date de 2021 : les années où des qualifications « anciens domaines avant 2021 » sont encore en cours n'ont pas de
  valeur par domaine. Une entreprise qualifiée dans les deux domaines compte dans chacun.
- Rattachement à la commune par les coordonnées de l'établissement (pas de code INSEE dans le jeu), interrogation
  du jeu dans un rectangle englobant NCPA.

Lecture : là où les entreprises sont établies, pas là où elles travaillent ; une entreprise de Caen ou de Lisieux
rénove aussi dans NCPA.

Couche web : couches/rge.geojson (entreprises RGE à la date de collecte, liste courante de l'ADEME).

Usage : python scripts/22_rge.py
"""
import geopandas as gpd
import pandas as pd

from commun import (AUJOURDHUI, SIREN_NCPA, codes, communes, contours_2154, ecrire_couche, ecrire_indicateurs,
                    get_json, journal, point, resume)

API = "https://data.ademe.fr/data-fair/api/v1/datasets"
HISTORIQUE = f"{API}/historique-rge/lines"
COURANTE = f"{API}/eo1n335dwa-ul7glxa7lm1ho/lines"
PREMIERE = 2016                 # les organismes ont versé leurs listes au fil de 2014–2015 : 1er janvier 2015 incomplet
DOMAINES = {"nb_rge_efficacite": "Travaux d'efficacité énergétique",
            "nb_rge_enr": "Installations d'énergies renouvelables"}
ANCIENS = "anciens domaines avant 2021"


def lignes_api(url: str, champs: str, bbox: str) -> pd.DataFrame:
    rows, params = [], {"bbox": bbox, "size": 10000, "select": champs}
    d = get_json(url, params)
    total = d["total"]
    rows += d["results"]
    while d.get("next") and d["results"]:
        d = get_json(d["next"])
        rows += d["results"]
    if len(rows) != total:
        raise SystemExit(f"RGE : {len(rows)} lignes lues sur {total} annoncées ({url})")
    return pd.DataFrame(rows)


def rattacher(df: pd.DataFrame, com: gpd.GeoDataFrame) -> pd.DataFrame:
    df = df.dropna(subset=["latitude", "longitude"])
    g = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.longitude, df.latitude), crs="EPSG:4326")
    return pd.DataFrame(gpd.sjoin(g, com, predicate="within").drop(columns=["index_right"]))


def main():
    com = contours_2154().to_crs("EPSG:4326")
    x0, y0, x1, y1 = com.total_bounds
    bbox = f"{x0:.4f},{y0:.4f},{x1:.4f},{y1:.4f}"
    annee_courante = int(AUJOURDHUI[:4])

    h = lignes_api(HISTORIQUE, "siret,date_debut,date_fin,lien_date_debut,lien_date_fin,meta_domaine,"
                               "latitude,longitude", bbox)
    h = rattacher(h, com)
    for c in ("date_debut", "date_fin", "lien_date_debut", "lien_date_fin"):
        h[c] = h[c].fillna("9999-12-31")
    lignes = []
    for a in range(PREMIERE, annee_courante + 1):
        d = f"{a}-01-01"
        act = h[(h.date_debut <= d) & (h.date_fin >= d) & (h.lien_date_debut <= d) & (h.lien_date_fin >= d)]
        n = act.groupby("code_insee").siret.nunique()
        lignes += [{"code_insee": c, "indicateur": "nb_entreprises_rge", "annee": a, "valeur": n.get(c, 0)}
                   for c in codes()]
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": "nb_entreprises_rge", "annee": a,
                       "valeur": act.groupby("code_insee").siret.nunique().sum()})
        if (act.meta_domaine == ANCIENS).any():
            continue
        for ind, dom in DOMAINES.items():
            n = act[act.meta_domaine == dom].groupby("code_insee").siret.nunique()
            lignes += [{"code_insee": c, "indicateur": ind, "annee": a, "valeur": n.get(c, 0)} for c in codes()]
            lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": a, "valeur": n.sum()})
    df = ecrire_indicateurs(lignes, "ademe_rge")

    # couche : la liste courante (une entité par établissement)
    k = rattacher(lignes_api(COURANTE, "siret,nom_entreprise,commune,domaine,meta_domaine,latitude,longitude", bbox),
                  com)
    nom = dict(communes().values)
    entites = [point(g.longitude.iloc[0], g.latitude.iloc[0], {
        "id": s, "nom": g.nom_entreprise.iloc[0], "commune": nom[g.code_insee.iloc[0]],
        "domaines": sorted(set(g.domaine.dropna())), "metas": sorted(set(g.meta_domaine.dropna()))})
        for s, g in k.groupby("siret")]
    ecrire_couche("rge", entites)
    journal("ademe_rge", f"au 1er janvier, {PREMIERE}–{annee_courante} (historique au {AUJOURDHUI})", len(lignes),
            HISTORIQUE, f"{len(entites)} établissements RGE dans NCPA à la date de collecte")
    resume(df, "ademe_rge")


if __name__ == "__main__":
    main()
