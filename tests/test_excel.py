"""
Tests des classeurs Excel tirés de la base (scripts/excel.py), sans réseau, sur le jeu réduit de test_base.py.
Usage : python -m pytest tests/test_excel.py
"""
import sqlite3
import sys
from pathlib import Path

import openpyxl
import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "scripts"))
import commun  # noqa: E402
import excel  # noqa: E402
from test_base import alterer, creer_depot, depot, fichier, lignes  # noqa: E402, F401

pytestmark = pytest.mark.base
NOMS = [n for _, n in commun.communes().values]


@pytest.fixture(scope="module")
def classeurs(fichier, tmp_path_factory):  # noqa: F811
    d = tmp_path_factory.mktemp("excel")
    return {f.name: openpyxl.load_workbook(f) for f in excel.ecrire(fichier, d)}


def feuille(classeur, nom) -> list[dict]:
    """Lignes d'une feuille, d'après ses en-têtes en première ligne."""
    entetes, *corps = classeur[nom].iter_rows(values_only=True)
    return [dict(zip(entetes, r)) for r in corps]


def test_fichiers_et_feuilles(classeurs, fichier):  # noqa: F811
    assert list(classeurs) == [excel.INDICATEURS, excel.HABITAT] == excel.attendus(fichier)
    assert classeurs[excel.INDICATEURS].sheetnames == ["Lisez-moi", "Dernières valeurs", "Toutes les années",
                                                       "Indicateurs", "Sources"]
    assert classeurs[excel.HABITAT].sheetnames == ["Lisez-moi", "DPE", "Bâtiments de logements"]


def test_dernieres_valeurs(classeurs, fichier):  # noqa: F811
    f = feuille(classeurs[excel.INDICATEURS], "Dernières valeurs")
    pop = next(r for r in f if r["Identifiant"] == "population")
    (annee, cabourg), = lignes(fichier, "SELECT annee, valeur FROM valeurs WHERE indicateur = 'population' AND "
                                        "code_territoire = '14117' ORDER BY annee DESC LIMIT 1")
    assert (pop["Année"], pop["Cabourg"]) == (annee, cabourg)
    assert len([c for c in f[0] if c in NOMS]) == 38
    # une donnée absente reste vide : jamais un zéro
    part = next(r for r in f if r["Identifiant"] == "part_dpe_fg")
    assert sum(v is not None for k, v in part.items() if k in NOMS) == 2


def test_toutes_les_annees(classeurs, fichier):  # noqa: F811
    f = feuille(classeurs[excel.INDICATEURS], "Toutes les années")
    (n, somme), = lignes(fichier, "SELECT count(*), total(valeur) FROM valeurs")
    assert len(f) == n
    assert sum(r["Valeur"] or 0 for r in f) == pytest.approx(somme)


def test_codes_en_texte(classeurs):
    r = feuille(classeurs[excel.INDICATEURS], "Toutes les années")[0]
    assert isinstance(r["Code"], str) and len(r["Code"]) in (5, 9)


def test_habitat(classeurs):
    dpe = feuille(classeurs[excel.HABITAT], "DPE")
    assert len(dpe) == 4 and {"Commune", "Étiquette DPE", "Surface (m²)"} <= set(dpe[0])
    assert not any("adresse" in c.lower() for c in dpe[0])
    assert {r["Bruit : 55 dB(A) ou plus"] for r in feuille(classeurs[excel.HABITAT], "Bâtiments de logements")} \
        <= {"oui", "non", None}


def test_categorie_en_toutes_lettres(fichier, tmp_path):  # noqa: F811
    f = alterer(fichier, tmp_path, "UPDATE indicateurs SET representation = 'categories', seuils = '0|3', "
                                   "libelles_seuils = 'Aucun|Trois' WHERE id = 'nb_dpe_logements'")
    c = openpyxl.load_workbook(excel.ecrire(f, tmp_path)[0])
    r = next(r for r in feuille(c, "Dernières valeurs") if r["Identifiant"] == "nb_dpe_logements")
    assert "Trois" in r.values() and 3 not in r.values()


def test_texte_jamais_lu_comme_formule(fichier, tmp_path):  # noqa: F811
    f = alterer(fichier, tmp_path, "UPDATE sources SET jeu = '=1+1' || char(7)")
    c = openpyxl.load_workbook(excel.ecrire(f, tmp_path)[0])
    cellules = [x for ligne in c["Sources"].iter_rows(min_row=2) for x in ligne if x.value == "=1+1"]
    assert cellules and all(x.data_type == "s" for x in cellules)


def test_sans_detail(fichier, tmp_path):  # noqa: F811
    f = alterer(fichier, tmp_path, "DROP TABLE detail_dpe")
    assert excel.attendus(f) == [excel.INDICATEURS, excel.HABITAT]
    assert openpyxl.load_workbook(excel.ecrire(f, tmp_path)[1]).sheetnames == ["Lisez-moi", "Bâtiments de logements"]
    db = sqlite3.connect(f)
    db.execute("DROP TABLE detail_batiments_logements")
    db.commit()
    db.close()
    assert excel.attendus(f) == [excel.INDICATEURS] == [x.name for x in excel.ecrire(f, tmp_path)]
