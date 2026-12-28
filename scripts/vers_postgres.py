"""
Charge la base consolidée (GeoPackage de base.py) dans PostgreSQL/PostGIS, schéma `observatoire`, avec ses clés, ses
liens et la vue v_valeurs.

Le schéma est réservé à la base : ses tables sont toutes remplacées à chaque chargement, en une seule transaction (une
erreur laisse l'ancien contenu). Une vue créée ailleurs sur ces tables arrête le chargement au lieu d'être supprimée.

Usage :
  python scripts/vers_postgres.py --sql observatoire.sql    écrit un fichier SQL autonome, à exécuter où l'on veut
  python scripts/vers_postgres.py                           charge directement (pip install -r
                                                            scripts/requirements-postgres.txt)
La connexion suit les réglages habituels de PostgreSQL : PGHOST, PGPORT, PGDATABASE, PGUSER, ou PGSERVICE ; mot de passe
dans le fichier pgpass, jamais dans la commande. Il faut l'extension PostGIS, et ogr2ogr (fourni avec QGIS).
"""
import argparse
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

import base
import base_schema as schema

PROGRAMMES = Path(os.environ.get("PROGRAMFILES", "C:/Program Files"))
SCHEMA = "observatoire"

ENTETE = f"""
BEGIN;
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE SCHEMA IF NOT EXISTS {SCHEMA};
DROP VIEW IF EXISTS {SCHEMA}.v_valeurs;
-- toutes les tables d'un coup : leurs liens mutuels ne gênent pas, un objet extérieur qui en dépend arrête tout
DO $$
DECLARE anciennes text;
BEGIN
  SELECT string_agg(format('%I.%I', schemaname, tablename), ', ') INTO anciennes
  FROM pg_tables WHERE schemaname = '{SCHEMA}';
  IF anciennes IS NOT NULL THEN
    EXECUTE 'DROP TABLE ' || anciennes;
  END IF;
END $$;
"""


def trouver_ogr2ogr() -> tuple[Path, dict[str, str]]:
    """ogr2ogr du PATH, sinon celui du QGIS le plus récent (avec les variables qu'il lui faut)."""
    trouve = shutil.which("ogr2ogr")
    if trouve:
        return Path(trouve), {}
    version = lambda p: [int(n) for n in re.findall(r"\d+", p.parent.parent.name)]
    candidats = sorted(PROGRAMMES.glob("QGIS */bin/ogr2ogr.exe"), key=version)
    if not candidats:
        raise SystemExit("ogr2ogr introuvable : installer QGIS (Windows) ou le paquet gdal-bin (Linux)")
    qgis = candidats[-1].parent.parent
    return candidats[-1], {"PROJ_LIB": str(qgis / "share" / "proj"),
                           "GDAL_DATA": str(qgis / "apps" / "gdal" / "share" / "gdal")}


def liste(colonnes) -> str:
    return ", ".join(f'"{c}"' for c in colonnes)


def cles_et_liens(tables: list[str], couches: list[str]) -> list[str]:
    """Clés naturelles, index géographiques, puis liens entre tables et leurs index. Une table de détail peut manquer."""
    ordres = [f'ALTER TABLE {SCHEMA}."{t}" ADD CONSTRAINT "{t}_cle" UNIQUE ({liste(c)});'
              for t, c in schema.CLES.items() if t in tables]
    ordres += [f'CREATE INDEX "{t}_geom_idx" ON {SCHEMA}."{t}" USING gist (geom);' for t in couches]
    for t, c, visee, vc in schema.ETRANGERES:
        if t not in tables:
            continue
        ordres.append(f'ALTER TABLE {SCHEMA}."{t}" ADD CONSTRAINT "{t}_{c}_lien" FOREIGN KEY ("{c}") '
                      f'REFERENCES {SCHEMA}."{visee}" ("{vc}");')
        if schema.CLES.get(t, ("",))[0] != c:              # sinon l'index de la clé suffit
            ordres.append(f'CREATE INDEX "{t}_{c}_idx" ON {SCHEMA}."{t}" ("{c}");')
    return ordres


def ecrire_sql(gpkg: Path, sortie: Path) -> Path:
    """Fichier SQL autonome : remplace le contenu du schéma en une transaction."""
    programme, env = trouver_ogr2ogr()
    with closing(sqlite3.connect(gpkg)) as db:
        tables = base.tables(db)
        geo = [r[0] for r in db.execute("SELECT table_name FROM gpkg_geometry_columns ORDER BY 1")]
    with tempfile.TemporaryDirectory() as tmp:
        brut = Path(tmp) / "tables.sql"
        r = subprocess.run([str(programme), "-f", "PGDUMP", str(brut), str(gpkg), *tables,
                            "-lco", f"SCHEMA={SCHEMA}", "-lco", "CREATE_SCHEMA=NO", "-lco", "DROP_TABLE=NO",
                            "-lco", "LAUNDER=NO", "-lco", "GEOMETRY_NAME=geom", "-lco", "SPATIAL_INDEX=NONE",
                            "--config", "PG_USE_COPY", "NO"],
                           env=os.environ | env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode or not brut.exists():
            raise SystemExit(f"ogr2ogr en échec : {r.stderr.strip()[-1500:]}")
        # ogr2ogr ouvre une transaction par table ; ici une seule pour l'ensemble
        corps = [x for x in brut.read_text(encoding="utf-8").split("\n") if x not in ("BEGIN;", "COMMIT;")]
    vue = [f"SET LOCAL search_path TO {SCHEMA}, public;", f"CREATE VIEW {SCHEMA}.v_valeurs AS", f"{schema.VUE_VALEURS};"]
    texte = "\n".join(["SET client_encoding = 'UTF8';", f"-- Base consolidée de l'observatoire environnemental de NCPA, schéma « {SCHEMA} »", ENTETE,
                       *corps, *cles_et_liens(tables, geo), *vue, "COMMIT;", ""])
    sortie.write_text(texte, encoding="utf-8", newline="\n")
    return sortie


def charger(sql: Path) -> None:
    """Exécute le fichier sur le serveur désigné par les réglages de PostgreSQL."""
    try:
        import psycopg
    except ImportError:
        raise SystemExit("psycopg absent : pip install -r scripts/requirements-postgres.txt (ou utiliser --sql)")
    try:
        with psycopg.connect(autocommit=True, client_encoding="utf8") as c:     # la transaction est dans le fichier
            c.execute(sql.read_text(encoding="utf-8"))
    except psycopg.errors.DependentObjectsStillExist as e:
        raise SystemExit(f"Chargement arrêté, rien n'a changé : un objet extérieur au schéma « {SCHEMA} » dépend de ses "
                         f"tables. Le supprimer avant de recharger, puis le recréer.\n{e.diag.message_detail}")
    except psycopg.Error as e:
        raise SystemExit(f"PostgreSQL : {e}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Charge la base consolidée dans PostgreSQL")
    ap.add_argument("--base", type=Path, default=base.FICHIER, help="GeoPackage à charger")
    ap.add_argument("--sql", type=Path, help="écrit ce fichier SQL au lieu de se connecter")
    args = ap.parse_args()
    if not args.base.exists():
        raise SystemExit(f"{args.base} absente : lancer d'abord « python scripts/base.py construire »")
    if args.sql:
        print(f"{ecrire_sql(args.base, args.sql)} : {args.sql.stat().st_size / 1e6:.1f} Mo")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        charger(ecrire_sql(args.base, Path(tmp) / "observatoire.sql"))
    print(f"Base chargée dans le schéma « {SCHEMA} »")
    return 0


if __name__ == "__main__":
    sys.exit(main())
