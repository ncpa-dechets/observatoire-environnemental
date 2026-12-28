"""
Tests du détail des sources : écriture (scripts/detail.py), DPE et bâtiments (scripts 14 et 25), retard et panne
(scripts/maj.py). Sans réseau. Usage : python -m pytest tests/test_detail.py
"""
import sqlite3
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
import shapely

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "scripts"))
import commun  # noqa: E402
import detail  # noqa: E402

pytestmark = pytest.mark.base
POINT = shapely.Point(473000, 6913000)


def dpe_essai() -> gpd.GeoDataFrame:
    """Quatre DPE : A, D et G (sans position) à Amfreville, F à Cabourg. Le premier a des champs absents."""
    n = 4
    return gpd.GeoDataFrame({
        "code_insee": ["14009", "14009", "14009", "14117"], "numero_dpe": [f"2414E000000{i}X" for i in range(n)],
        "date_etablissement": "2024-05-28", "etiquette_dpe": list("ADGF"), "etiquette_ges": list("ABGE"),
        "type_logement": "maison", "methode": "dpe maison individuelle", "periode_construction": "avant 1948",
        "surface_m2": [None, 67.5, 120.0, 45.0], "conso_ep_m2": 171.8, "conso_ef_m2": 159.9, "ges_m2": 34.0,
        "energie_chauffage": ["Gaz naturel", None, "Fioul domestique", "Électricité"], "energie_ecs": "Électricité",
        "statut_geocodage": "adresse géocodée ban à l'adresse", "score_geocodage": 0.81,
    }, geometry=[POINT, POINT, None, POINT], crs=commun.LAMBERT93)


def batiments_essai() -> gpd.GeoDataFrame:
    """Amfreville : 2 logements exposés sur 3 ; Cabourg : 10 sur 10, au-delà des valeurs limites."""
    return gpd.GeoDataFrame({
        "code_insee": ["14009", "14009", "14117"], "cleabs": ["BATIMENT1", "BATIMENT2", "BATIMENT3"],
        "nb_logements": [2, 1, 10], "bruit_lden55": [True, False, True], "bruit_depassement": [False, False, True],
    }, geometry=[POINT] * 3, crs=commun.LAMBERT93)


# --------------------------------------------------------------------------- écriture et lecture
def test_aller_retour(tmp_path):
    f = detail.ecrire_detail("detail_dpe", dpe_essai(), tmp_path)
    assert f == tmp_path / "detail_dpe.gpkg"
    lu = detail.lire_detail("detail_dpe", tmp_path)
    assert list(lu.numero_dpe) == list(dpe_essai().numero_dpe)
    assert lu.surface_m2.isna().tolist() == [True, False, False, False] and lu.surface_m2[1] == 67.5
    assert lu.energie_chauffage[1] is None and lu.geometry[2] is None and lu.geometry[0] == POINT
    assert set(lu.code_source) == {"ademe_dpe"} and set(lu.date_collecte) == {commun.AUJOURDHUI}
    assert lu.crs.to_epsg() == 2154
    detail.enregistrer("detail_dpe", lu, tmp_path / "copie")             # relu puis réécrit : rien ne change
    pd.testing.assert_frame_equal(pd.DataFrame(detail.lire_detail("detail_dpe", tmp_path / "copie")), pd.DataFrame(lu))


def test_types(tmp_path):
    b = batiments_essai()
    b["nb_logements"] = b.nb_logements.astype(float)                     # une lecture JSON peut rendre 2.0
    f = detail.ecrire_detail("detail_batiments_logements", b, tmp_path)
    with sqlite3.connect(f) as db:
        types = {r[1]: r[2] for r in db.execute("PRAGMA table_info(detail_batiments_logements)")}
    assert (types["nb_logements"], types["bruit_lden55"], types["cleabs"]) == ("INTEGER", "BOOLEAN", "TEXT")


@pytest.mark.parametrize("table, changer, mot", [
    ("detail_inconnu", lambda d: d, "non déclarée"),
    ("detail_dpe", lambda d: d.assign(numero_dpe="2414E0000000X"), "en double"),
    ("detail_dpe", lambda d: d.assign(numero_dpe=[None, "a", "b", "c"]), "sans numero_dpe"),
    ("detail_dpe", lambda d: d.assign(code_insee="75056"), "75056"),
    ("detail_dpe", lambda d: d.drop(columns="surface_m2"), "surface_m2"),
    ("detail_dpe", lambda d: d.assign(adresse_ban="1 rue de l'Église"), "adresse_ban"),
    ("detail_dpe", lambda d: d.to_crs("EPSG:4326"), "projection"),
    ("detail_dpe", lambda d: d.assign(geometry=POINT.buffer(1)), "Polygon"),
])
def test_refus(tmp_path, table, changer, mot):
    with pytest.raises(SystemExit, match=mot):
        detail.ecrire_detail(table, changer(dpe_essai()), tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_ecriture_interrompue(tmp_path, monkeypatch):
    f = detail.ecrire_detail("detail_dpe", dpe_essai(), tmp_path)
    avant = f.read_bytes()

    def coupe(self, fichier, **k):
        Path(fichier).write_bytes(b"debut")
        raise OSError("disque plein")
    monkeypatch.setattr(gpd.GeoDataFrame, "to_file", coupe)
    with pytest.raises(OSError):
        detail.ecrire_detail("detail_dpe", dpe_essai(), tmp_path)
    assert f.read_bytes() == avant and [p.name for p in tmp_path.iterdir()] == ["detail_dpe.gpkg"]


def test_date_detail(tmp_path, monkeypatch):
    assert detail.date_detail("detail_dpe", tmp_path) is None
    monkeypatch.setattr(detail, "AUJOURDHUI", "2026-12-04")
    f = detail.ecrire_detail("detail_dpe", dpe_essai(), tmp_path)
    assert detail.date_detail("detail_dpe", tmp_path) == "2026-12-04"
    with sqlite3.connect(f) as db:                                       # écrite avant l'ajout d'une colonne
        db.execute("ALTER TABLE detail_dpe DROP COLUMN ges_m2")
    assert detail.date_detail("detail_dpe", tmp_path) is None and detail.lire_detail("detail_dpe", tmp_path) is None
    db.close()
    f.write_bytes(b"fichier tronque")
    assert detail.date_detail("detail_dpe", tmp_path) is None and detail.lire_detail("detail_dpe", tmp_path) is None


def test_tables_de():
    assert detail.tables_de(["cbs_bruit", "classement_sonore"]) == ["detail_batiments_logements"]
    assert detail.tables_de(["inpn"]) == []
