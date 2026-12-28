"""
Tests du projet QGIS livré avec la base (scripts/projet_qgis.py), sans QGIS, sur le jeu réduit de test_base.py.
L'ouverture dans QGIS se vérifie à la main, avec python-qgis.bat ou en ouvrant le projet.
Usage : python -m pytest tests/test_projet_qgis.py
"""
import re
import sqlite3
import sys
import zipfile
from contextlib import closing
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "scripts"))
import commun  # noqa: E402
import projet_qgis as q  # noqa: E402
from test_base import alterer, creer_depot, depot, fichier, lignes  # noqa: E402, F401

pytestmark = pytest.mark.base


def lire(chemin: Path) -> ET.Element:
    with zipfile.ZipFile(chemin) as z:
        assert z.namelist() == ["observatoire_ncpa.qgs"]
        return ET.fromstring(z.read("observatoire_ncpa.qgs"))


@pytest.fixture(scope="module")
def projet(fichier, tmp_path_factory):  # noqa: F811
    return lire(q.ecrire(fichier, tmp_path_factory.mktemp("qgis") / q.PROJET))


def sources(projet) -> dict[str, str]:
    return {c.findtext("id"): c.findtext("datasource") for c in projet.iter("maplayer")}


def test_couches_lisibles(projet, fichier):  # noqa: F811
    presentes = {t for t, in lignes(fichier, "SELECT table_name FROM gpkg_contents")}
    for ident, s in sources(projet).items():
        if ident == "observatoire_plan_ign":
            continue
        assert s.startswith(f"./{fichier.name}|layername=") and re.search(r"layername=(\w+)", s)[1] in presentes
        if "|subset=" in s:                                              # requête acceptée, une ligne par commune
            assert len(lignes(fichier, s.split("|subset=")[1])) == commun.NB_COMMUNES
    geometries = {t for t, in lignes(fichier, "SELECT table_name FROM gpkg_geometry_columns")}
    assert geometries <= {i.removeprefix("observatoire_") for i in sources(projet)}


def test_identifiants(projet):
    # QGIS renomme les identifiants courts, et l'arbre ne retrouve plus ses couches
    arbre = [c.get("id") for c in projet.iter("layer-tree-layer")]
    assert sorted(arbre) == sorted(sources(projet)) and len(set(arbre)) == len(arbre)
    assert all(len(i) > 15 for i in arbre)


def test_couche_nouvelle(projet):
    autres = next(g for g in projet.iter("layer-tree-group") if g.get("name") == "Autres couches")
    assert [c.get("name") for c in autres] == ["Points", "Surfaces"]     # les deux couches d'essai


def test_cercles_pour_l_absolu(projet):
    rendus = {c.findtext("id"): c.find("renderer-v2").get("type") for c in projet.iter("maplayer") if c.find("renderer-v2") is not None}
    assert rendus["observatoire_ind_population"] == "singleSymbol"
    assert rendus["observatoire_ind_part_dpe_fg"] == "graduatedSymbol"
    d = commun.definitions()
    for ind in (i for liste in q.INDICATEURS.values() for i in liste):
        assert (d.loc[ind, "agregation"] in ("somme", "distinct")) == (d.loc[ind, "representation"] == "cercles"), ind


def test_derniere_annee(projet, fichier):  # noqa: F811
    (annee,), = lignes(fichier, "SELECT max(annee) FROM valeurs WHERE indicateur = 'population' AND valeur IS NOT NULL")
    assert f"v.annee = {annee}" in sources(projet)["observatoire_ind_population"]


def test_nom_de_la_base(fichier, tmp_path):  # noqa: F811
    p = lire(q.ecrire(fichier, tmp_path / q.PROJET, "autre.gpkg"))
    assert sources(p)["observatoire_communes"] == "./autre.gpkg|layername=communes"


def test_classes_couvrent_les_valeurs():
    for valeurs, seuils in (([0, 0, 1.5, 2, 8, 30, 31, 90], []), ([5.0], []), ([0.0, 0.0], []), ([1, 1, 2], []),
                            ([3, 40, 260], [25, 50, 100]), ([60, 70], [25, 50, 100])):
        cl = q.classes(valeurs, 1, seuils, [], "sequentielle")
        assert all(any(a <= v <= b for a, b, *_ in cl) for v in valeurs), valeurs
        assert len({c for *_, c in cl}) == len(cl)
    assert q.classes([], 0, [], [], "") == []
    assert q.classes([0, 4], 0, [], [], "")[0][2:] == ("0", q.ZERO)


def test_jenks():
    assert q.jenks([1, 2, 3, 50, 51, 52, 100, 101], 3) == [3, 52]


def test_indicateurs_connus(projet):
    connus = set(commun.lire_csv(RACINE / "data" / "processed" / "indicateurs.csv").indicateur)
    assert {i for liste in q.INDICATEURS.values() for i in liste} <= connus


def test_absence_reste_vide(projet, fichier):  # noqa: F811
    # une commune sans donnée n'est ni un zéro ni une ligne perdue
    r = sources(projet)["observatoire_ind_part_dpe_fg"].split("|subset=")[1]
    with closing(sqlite3.connect(fichier)) as db:
        assert sum(v is None for v, in db.execute(f"SELECT valeur FROM ({r})")) == commun.NB_COMMUNES - 2
