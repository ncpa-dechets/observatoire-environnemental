"""
Base de données consolidée : assemble les données déjà collectées en un seul fichier GeoPackage (une base SQLite avec
géométries), sorties/observatoire_ncpa.gpkg.

La base est refaite en entier à chaque fois à partir de data/config, data/processed et des contours communaux ; elle ne
modifie rien dans data/, et le site n'en dépend pas. Tables et liens : base_schema.py.

Usage :
  python scripts/base.py construire     assemble la base
"""
import argparse
import json
import os
import sqlite3
import sys
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import pandas as pd
import shapely

import base_schema as schema
from commun import CONFIG, LAMBERT93, NB_COMMUNES, NOM_NCPA, PROCESSED, SIREN_NCPA, SORTIES, SOURCES, lire_csv

FICHIER = SORTIES / "observatoire_ncpa.gpkg"


class ErreurBase(SystemExit):
    """Base impossible à construire ou à publier : message pour l'utilisateur, code de sortie 1."""


@dataclass(frozen=True)
class Chemins:
    config: Path
    processed: Path
    sources: Path


CHEMINS = Chemins(CONFIG, PROCESSED, SOURCES)


# --------------------------------------------------------------------------- lecture des fichiers du projet
def lire_communes(c: Chemins) -> gpd.GeoDataFrame:
    """Les 38 communes : référentiel (CSV) et contour plein IGN, en Lambert 93."""
    ref = pd.read_csv(c.config / "communes_ncpa.csv", dtype=str)
    g = gpd.read_file(c.sources / "communes.geojson").rename(columns={
        "code_insee_du_canton": "code_canton", "code_insee_de_l_arrondissement": "code_arrondissement"})
    g = g[["code_insee", "code_siren", "code_postal", "code_canton", "code_arrondissement", "geometry"]]
    g = g[g.code_insee.isin(ref.code_insee)].to_crs(LAMBERT93)
    if len(ref) != NB_COMMUNES or len(g) != NB_COMMUNES:
        raise ErreurBase(f"communes : {len(ref)} au référentiel et {len(g)} contours, {NB_COMMUNES} attendus")
    g["geometry"] = g.geometry.make_valid()
    # superficie du contour, comme l'indicateur superficie_ha ; celle de communes_ncpa.csv s'en écarte jusqu'à 10 %
    g["superficie_km2"] = (g.area / 1e6).round(4)
    ref = ref.rename(columns={"nom_commune": "nom"})[["code_insee", "nom", "code_epci"]]
    return gpd.GeoDataFrame(ref.merge(g, on="code_insee", validate="1:1"), crs=LAMBERT93)


def lire_tables(c: Chemins, communes: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Les tables sans géométrie, telles que dans les CSV (tout en texte)."""
    territoires = [(r.code_insee, r.nom, "commune") for r in communes.itertuples()] + [(SIREN_NCPA, NOM_NCPA, "epci")]
    actions = lire_csv(c.config / "pcaet_actions.csv")
    liens = [(r.code, i.strip()) for r in actions.itertuples() for i in r.indicateurs.split("|") if i.strip()]
    valeurs = lire_csv(c.processed / "indicateurs.csv").rename(columns={"code_insee": "code_territoire"})
    return {
        "territoires": pd.DataFrame(territoires, columns=["code_territoire", "nom", "type"]),
        "themes": lire_csv(c.config / "themes.csv"),
        "sources": lire_csv(c.config / "sources.csv"),
        "pcaet_actions": actions.drop(columns="indicateurs"),
        "indicateurs": lire_csv(c.config / "indicateurs_def.csv"),
        # libellés, unité, thème et source se lisent dans `indicateurs` (vue v_valeurs)
        "valeurs": valeurs.drop(columns=["commune", "theme", "composante", "id_action_pcaet", "unite", "source"]),
        "collectes": lire_csv(c.processed / "journal_sources.csv"),
        "pcaet_actions_indicateurs": pd.DataFrame(liens, columns=["code_action", "indicateur"]),
        "pcaet_fiches": lire_csv(c.config / "pcaet_fiches.csv"),
        "pcaet_avancement": lire_csv(c.processed / "avancement_actions.csv"),
        "pcaet_cibles": lire_csv(c.config / "pcaet_cibles.csv"),
        "pcaet_etat_initial": lire_csv(c.config / "pcaet_etat_initial.csv"),
        "pcaet_indicateurs_p92": lire_csv(c.config / "pcaet_indicateurs_p92.csv"),
    }


def reparer(geom):
    """Géométrie valide de même dimension : une surface réparée ne garde pas les lignes ou points que
    la réparation en détache."""
    if geom.is_valid:
        return geom
    valide = shapely.make_valid(geom)
    dimension = shapely.get_dimensions(geom)
    parts = [p for p in shapely.get_parts(shapely.get_parts(valide)) if shapely.get_dimensions(p) == dimension]
    return shapely.union_all(parts) if parts else None


def lire_couche(fichier: Path) -> tuple[gpd.GeoDataFrame, int]:
    """Couche web en Lambert 93, et nombre d'entités écartées faute de géométrie. Listes en texte JSON."""
    entites = json.loads(fichier.read_text(encoding="utf-8"))["features"]
    for e in entites:
        e["properties"] = {k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
                           for k, v in e["properties"].items()}
    if not entites:
        return gpd.GeoDataFrame({"geometry": []}, geometry="geometry", crs=LAMBERT93), 0
    g = gpd.GeoDataFrame.from_features(entites, crs="EPSG:4326")
    g = g[g.geometry.notna() & ~g.geometry.is_empty].to_crs(LAMBERT93)
    g["geometry"] = [reparer(x) for x in g.geometry]
    g = g[g.geometry.notna()].reset_index(drop=True)
    return g, len(entites) - len(g)


# --------------------------------------------------------------------------- écriture
CONVERSIONS = {schema.T: str, schema.E: int, schema.R: float}


def convertir(table: str, colonne: str, type_sql: str, valeurs: pd.Series) -> list:
    """Texte → type de la colonne ; une chaîne vide devient NULL."""
    f = CONVERSIONS[type_sql]
    try:
        return [None if v == "" else f(v) for v in valeurs]
    except ValueError as e:
        raise ErreurBase(f"{table}.{colonne} : valeur illisible ({e})")


def ecrire_table(db: sqlite3.Connection, table: str, df: pd.DataFrame):
    prevues = schema.COLONNES[table]
    manquantes = [c for c in prevues if c not in df]
    if manquantes:
        raise ErreurBase(f"{table} : colonnes absentes {manquantes}")
    # une colonne ajoutée depuis au CSV n'est pas perdue : elle entre en texte, et `verifier` demande de la décrire
    en_plus = tuple(c for c in df if c not in prevues)
    types = prevues | {c: schema.T for c in en_plus}
    db.execute(schema.ddl(table, en_plus))
    noms = ", ".join(f'"{c}"' for c in types)
    try:
        db.executemany(f'INSERT INTO "{table}" ({noms}) VALUES ({", ".join("?" * len(types))})',
                       zip(*(convertir(table, c, t, df[c]) for c, t in types.items())))
    except sqlite3.IntegrityError as e:
        raise ErreurBase(f"{table} : {e}")
    inscrire(db, table)


def inscrire(db: sqlite3.Connection, nom: str):
    """Déclare une table ou une vue sans géométrie dans le GeoPackage, pour que QGIS la propose."""
    db.execute("INSERT INTO gpkg_contents (table_name, data_type, identifier) VALUES (?, 'attributes', ?)", (nom, nom))


def renvois_inconnus(db: sqlite3.Connection) -> list[str]:
    """Liens rompus : « table.colonne : valeur » absente de la table visée."""
    trouves = set()
    for table, rowid, visee, numero in db.execute("PRAGMA foreign_key_check").fetchall():
        colonne = next(r[3] for r in db.execute(f'PRAGMA foreign_key_list("{table}")') if r[0] == numero)
        valeur = db.execute(f'SELECT "{colonne}" FROM "{table}" WHERE rowid = ?', (rowid,)).fetchone()[0]
        trouves.add(f"{table}.{colonne} : « {valeur} » absent de {visee}")
    return sorted(trouves)


def assembler(fichier: Path, c: Chemins):
    communes = lire_communes(c)
    communes.to_file(fichier, layer="communes", driver="GPKG", promote_to_multi=True)
    for f in sorted((c.processed / "couches").glob("*.geojson")):
        couche, ecartees = lire_couche(f)
        if ecartees:
            print(f"  {f.stem} : {ecartees} entité(s) sans géométrie écartée(s)")
        couche.to_file(fichier, layer=f"couche_{f.stem}", driver="GPKG")
    with closing(sqlite3.connect(fichier)) as db:
        db.execute('CREATE UNIQUE INDEX communes_cle ON communes (code_insee)')
        for table, df in lire_tables(c, communes).items():
            ecrire_table(db, table, df)
        rompus = renvois_inconnus(db)
        if rompus:
            raise ErreurBase("Renvois inconnus : " + " ; ".join(rompus[:10]))
        db.execute(f"CREATE VIEW v_valeurs AS {schema.VUE_VALEURS}")
        inscrire(db, "v_valeurs")
        db.commit()
        db.execute("VACUUM")


def construire(fichier: Path = FICHIER, chemins: Chemins = CHEMINS) -> Path:
    """Assemble la base à côté, puis la met en place d'un coup : une erreur laisse la base précédente intacte."""
    fichier.parent.mkdir(parents=True, exist_ok=True)
    provisoire = fichier.with_name(f"{fichier.stem}.provisoire.gpkg")
    provisoire.unlink(missing_ok=True)
    try:
        assembler(provisoire, chemins)
        try:
            os.replace(provisoire, fichier)
        except PermissionError:
            raise ErreurBase(f"{fichier} est ouverte dans un autre logiciel (QGIS ?) : fermez-la, puis relancez. "
                             f"L'ancienne base est intacte.")
    finally:
        for reste in fichier.parent.glob(f"{provisoire.name}*"):
            reste.unlink(missing_ok=True)
    return fichier


# --------------------------------------------------------------------------- programme
def compter(fichier: Path) -> dict[str, int]:
    """Nombre de lignes de chaque table de données."""
    with closing(sqlite3.connect(fichier)) as db:
        noms = [r[0] for r in db.execute("SELECT c.table_name FROM gpkg_contents c JOIN sqlite_master m "
                                         "ON m.name = c.table_name WHERE m.type = 'table' ORDER BY 1")]
        return {n: db.execute(f'SELECT count(*) FROM "{n}"').fetchone()[0] for n in noms}


def main() -> int:
    ap = argparse.ArgumentParser(description="Base de données consolidée de l'observatoire")
    ap.add_argument("commande", choices=["construire"])
    ap.parse_args()
    f = construire()
    for nom, n in compter(f).items():
        print(f"  {nom:<32} {n:>7}")
    print(f"{f} : {f.stat().st_size / 1e6:.1f} Mo")
    return 0


if __name__ == "__main__":
    sys.exit(main())
