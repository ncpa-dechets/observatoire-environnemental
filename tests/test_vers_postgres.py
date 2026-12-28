"""
Tests du chargement dans PostgreSQL (scripts/vers_postgres.py). La fabrication du fichier SQL demande ogr2ogr (QGIS ou
GDAL). Les tests marqués `postgres` ne se lancent qu'avec OBSERVATOIRE_TEST_PG=1, sur le serveur PostGIS désigné par
PGHOST, PGUSER, PGPASSWORD… : ils y créent chacun leur base, supprimée ensuite, et ne touchent à aucune autre.
"""
import os
import sqlite3
import uuid
from pathlib import Path

import pytest
from test_base import INDICATEURS, TEXTE_DIFFICILE, creer_depot, modifier

import base
import base_schema
import vers_postgres

pytestmark = pytest.mark.base
serveur = pytest.mark.skipif(os.environ.get("OBSERVATOIRE_TEST_PG") != "1",
                             reason="serveur PostgreSQL non demandé (OBSERVATOIRE_TEST_PG=1)")


@pytest.fixture(scope="module")
def gpkg(tmp_path_factory) -> Path:
    d = tmp_path_factory.mktemp("pg")
    c = creer_depot(d)

    def f(a):
        a.loc[0, "remarque"] = TEXTE_DIFFICILE
    modifier(c.config / "pcaet_actions.csv", f)
    return base.construire(d / "b.gpkg", c)


@pytest.fixture(scope="module")
def sql(gpkg) -> Path:
    try:
        vers_postgres.trouver_ogr2ogr()
    except SystemExit:
        pytest.skip("ogr2ogr absent")
    return vers_postgres.ecrire_sql(gpkg, gpkg.with_suffix(".sql"))


def test_sql_autonome(sql):
    t = sql.read_text(encoding="utf-8")
    assert t.startswith("SET client_encoding = 'UTF8';\n")            # psql suit sinon l'encodage de Windows
    assert t.count("\nBEGIN;") == 1 and t.count("\nCOMMIT;") == 1
    assert "CASCADE" not in t and "\nCOPY " not in t
    assert t.count("FOREIGN KEY") == len(base_schema.ETRANGERES)
    assert t.index("DROP TABLE") < t.index("CREATE TABLE") < t.index("FOREIGN KEY") < t.index("CREATE VIEW")


def test_sql_sans_detail(sql, tmp_path):
    c = creer_depot(tmp_path)
    for f in c.detail.iterdir():
        f.unlink()
    t = vers_postgres.ecrire_sql(base.construire(tmp_path / "b.gpkg", c), tmp_path / "b.sql").read_text(encoding="utf-8")
    assert "detail_dpe_cle" in sql.read_text(encoding="utf-8")
    assert "detail_dpe_" not in t and t.count("FOREIGN KEY") == len(base_schema.ETRANGERES) - 4


def test_qgis_le_plus_recent(tmp_path, monkeypatch):
    for v in ("QGIS 3.9.1", "QGIS 3.44.7", "QGIS 4.4.0", "QGIS 4.10.0"):
        (tmp_path / v / "bin").mkdir(parents=True)
        (tmp_path / v / "bin" / "ogr2ogr.exe").touch()
    monkeypatch.setattr(vers_postgres, "PROGRAMMES", tmp_path)
    monkeypatch.setattr(vers_postgres.shutil, "which", lambda n: None)
    programme, env = vers_postgres.trouver_ogr2ogr()
    assert programme.parent.parent.name == "QGIS 4.10.0"
    assert "QGIS 4.10.0" in env["PROJ_LIB"] and "QGIS 4.10.0" in env["GDAL_DATA"]


def test_ogr2ogr_absent(tmp_path, monkeypatch):
    monkeypatch.setattr(vers_postgres, "PROGRAMMES", tmp_path)
    monkeypatch.setattr(vers_postgres.shutil, "which", lambda n: None)
    with pytest.raises(SystemExit, match="QGIS"):
        vers_postgres.trouver_ogr2ogr()


# --------------------------------------------------------------------------- avec un serveur
@pytest.fixture
def pg(monkeypatch):
    """Connexion à une base neuve, propre au test ; `charger` y est dirigé par PGDATABASE."""
    psycopg = pytest.importorskip("psycopg")
    nom = f"essai_observatoire_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nom}"')
        try:
            monkeypatch.setenv("PGDATABASE", nom)
            with psycopg.connect(autocommit=True) as c:
                # un fichier de service (PGSERVICE) peut imposer une autre base que PGDATABASE
                assert c.execute("SELECT current_database()").fetchone() == (nom,)
                yield c
        finally:
            admin.execute(f'DROP DATABASE "{nom}" WITH (FORCE)')


@serveur
@pytest.mark.postgres
def test_chargement_deux_fois(gpkg, sql, pg):
    vers_postgres.charger(sql)
    vers_postgres.charger(sql)
    for table, n in base.compter(gpkg).items():
        assert pg.execute(f'SELECT count(*) FROM observatoire."{table}"').fetchone() == (n,), table
    with sqlite3.connect(gpkg) as db:
        requete = "SELECT code_territoire, indicateur, annee, valeur, statut FROM {}valeurs"
        assert set(pg.execute(requete.format("observatoire."))) == set(db.execute(requete.format("")))
    assert pg.execute("SELECT remarque FROM observatoire.pcaet_actions ORDER BY fid LIMIT 1").fetchone() \
        == (TEXTE_DIFFICILE,)
    assert pg.execute("SELECT DISTINCT ST_SRID(geom) FROM observatoire.communes").fetchall() == [(2154,)]
    assert pg.execute("SELECT territoire, valeur FROM observatoire.v_valeurs WHERE code_territoire = '14009' "
                      "AND indicateur = %s AND annee = 2006", (INDICATEURS[0],)).fetchone() == ("Amfreville", 1187)
    assert pg.execute("SELECT count(*), count(geom), count(surface_m2) FROM observatoire.detail_dpe").fetchone() == (4, 3, 3)
    assert pg.execute("SELECT sum(nb_logements) FILTER (WHERE bruit_lden55) FROM observatoire.detail_batiments_logements"
                      ).fetchone() == (12,)
    liens = pg.execute("SELECT count(*) FROM information_schema.table_constraints WHERE table_schema = 'observatoire' "
                       "AND constraint_type = 'FOREIGN KEY'").fetchone()
    assert liens == (len(base_schema.ETRANGERES),)


@serveur
@pytest.mark.postgres
def test_vue_exterieure_protegee(sql, pg):
    vers_postgres.charger(sql)
    pg.execute("CREATE VIEW public.ma_vue AS SELECT * FROM observatoire.valeurs")
    avant = pg.execute("SELECT count(*) FROM public.ma_vue").fetchone()
    with pytest.raises(SystemExit, match="ma_vue"):
        vers_postgres.charger(sql)
    assert avant[0] > 0 and pg.execute("SELECT count(*) FROM public.ma_vue").fetchone() == avant
