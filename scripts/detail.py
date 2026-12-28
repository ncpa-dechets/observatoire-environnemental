"""
Détail des sources : les objets un par un (DPE, bâtiments…) derrière les indicateurs, pour la base consolidée.

Un script de collecte écrit son détail par `ecrire_detail()`, dans data/detail/<table>.gpkg (ignoré par Git) ; base.py
l'ajoute à la base, et l'y reprend d'une version à l'autre. Colonnes, clé et source de chaque table :
base_schema.DETAIL. Le site n'en dépend pas.
"""
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

import base_schema as schema
from commun import AUJOURDHUI, LAMBERT93, RACINE, codes

DOSSIER = RACINE / "data" / "detail"


def tables_de(sources: list[str]) -> list[str]:
    """Tables de détail tirées de ces sources."""
    return [t for t, d in schema.DETAIL.items() if d.source in sources]


def typer(table: str, g):
    """Colonnes dans l'ordre et les types du schéma ; un texte vide ou un point vide devient une absence."""
    types = {schema.E: "Int64", schema.R: "float64", schema.B: "boolean"}
    propre = {c: pd.Series([None if pd.isna(v) or v == "" else str(v) for v in g[c]], index=g.index, dtype=object)
              if t == schema.T else g[c].astype(types[t]) for c, t in schema.DETAIL[table].colonnes.items()}
    import geopandas as gpd
    geom = [None if x is None or x.is_empty else x for x in g.geometry]
    return gpd.GeoDataFrame(propre, geometry=gpd.GeoSeries(geom, index=g.index, crs=g.crs)).reset_index(drop=True)


def enregistrer(table: str, g, dossier: Path) -> Path:
    """Contrôle la table entière, puis l'écrit à côté et la met en place d'un coup."""
    if table not in schema.DETAIL:
        raise SystemExit(f"{table} : table de détail non déclarée dans base_schema.py")
    prevu, cle = schema.DETAIL[table], list(schema.CLES[table])
    recues = set(g.columns) - {g.geometry.name}
    if recues != set(prevu.colonnes):
        raise SystemExit(f"{table} : colonnes manquantes {sorted(set(prevu.colonnes) - recues)}, "
                         f"non déclarées {sorted(recues - set(prevu.colonnes))}")
    if g.crs is None or g.crs.to_epsg() != 2154:
        raise SystemExit(f"{table} : projection {g.crs} au lieu de {LAMBERT93}")
    g = typer(table, g)
    autres = set(g.geom_type.dropna()) - {prevu.geometrie}
    if autres:
        raise SystemExit(f"{table} : géométries {sorted(autres)} au lieu de {prevu.geometrie}")
    if g[cle].isna().any(axis=None):
        raise SystemExit(f"{table} : lignes sans {' ou '.join(cle)}")
    if g.duplicated(cle).any():
        raise SystemExit(f"{table} : {int(g.duplicated(cle).sum())} clé(s) en double ({', '.join(cle)})")
    hors = set(g.code_insee) - set(codes())
    if hors:
        raise SystemExit(f"{table} : codes hors périmètre {sorted(map(str, hors))[:5]}")

    dossier.mkdir(parents=True, exist_ok=True)
    fichier, provisoire = dossier / f"{table}.gpkg", dossier / f"{table}.provisoire.gpkg"
    try:
        provisoire.unlink(missing_ok=True)
        g.sort_values(cle).to_file(provisoire, layer=table, driver="GPKG", geometry_type=prevu.geometrie)
        os.replace(provisoire, fichier)
    finally:
        for reste in dossier.glob(f"{provisoire.name}*"):
            reste.unlink(missing_ok=True)
    return fichier


def ecrire_detail(table: str, lignes, dossier: Path = DOSSIER) -> Path:
    """Remplace le détail d'une source. `lignes` : colonnes de la table, sans code_source ni date_collecte."""
    source = schema.DETAIL[table].source if table in schema.DETAIL else ""
    f = enregistrer(table, lignes.assign(code_source=source, date_collecte=AUJOURDHUI), dossier)
    print(f"{table} : {len(lignes)} lignes de détail")
    return f


def date_table(fichier: Path, table: str) -> str | None:
    """Date de collecte de la table de détail d'un GeoPackage ; None si elle est absente, illisible ou écrite avec
    d'autres colonnes que le schéma."""
    if not fichier.exists():
        return None
    try:
        with closing(sqlite3.connect(fichier)) as db:
            if {r[1] for r in db.execute(f'PRAGMA table_info("{table}")')} - {"fid", "geom"} \
                    != set(schema.DETAIL[table].colonnes):
                return None
            return db.execute(f'SELECT min(date_collecte) FROM "{table}"').fetchone()[0]
    except sqlite3.Error:
        return None


def lire_table(fichier: Path, table: str):
    """Table de détail d'un GeoPackage, aux types du schéma ; None quand `date_table` n'en donne pas la date."""
    if date_table(fichier, table) is None:
        return None
    import geopandas as gpd
    return typer(table, gpd.read_file(fichier, layer=table))


def date_detail(table: str, dossier: Path = DOSSIER) -> str | None:
    return date_table(dossier / f"{table}.gpkg", table)


def lire_detail(table: str, dossier: Path = DOSSIER):
    return lire_table(dossier / f"{table}.gpkg", table)
