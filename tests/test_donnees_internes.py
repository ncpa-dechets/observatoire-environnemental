"""
Tests des données internes : indicateurs déclarés, classeur de saisie (scripts/donnees_internes.py) et import des lignes
validées (scripts/34_donnees_internes.py). Sans réseau. Usage : python -m pytest tests/
"""
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from commun import CONFIG, definitions, lire_csv  # noqa: E402
import donnees_internes  # noqa: E402


# --------------------------------------------------------------------------- indicateurs déclarés
def test_p92_internes_relies():
    p92 = lire_csv(CONFIG / "pcaet_indicateurs_p92.csv")
    defs = definitions()
    for r in p92[p92.dispo == "I"].itertuples():
        ids = [i for i in r.indicateur_lie.split("|") if i]
        assert ids, r.libelle
        assert all(defs.loc[i, "code_source"] == "ncpa_interne" for i in ids), r.libelle


def test_indicateurs_internes_declares():
    defs = definitions()
    internes = defs[defs.code_source == "ncpa_interne"]
    assert len(internes) >= 17
    assert internes.index.str.startswith("int_").all()
    assert set(internes.agregation) <= {"territoire", "somme"}


# --------------------------------------------------------------------------- génération du classeur
def test_generer_feuilles_et_colonnes(tmp_path):
    f = donnees_internes.generer(tmp_path / "c.xlsx", 2025)
    wb = openpyxl.load_workbook(f)
    assert wb.sheetnames == ["Mode d'emploi", "Avancement", "Chiffres", "Listes", "Méta"]
    assert wb["Listes"].sheet_state == wb["Méta"].sheet_state == "hidden"
    assert [c.value for c in wb["Avancement"][1]] == donnees_internes.COLS_AVANCEMENT
    assert [c.value for c in wb["Chiffres"][1]] == donnees_internes.COLS_CHIFFRES
    assert wb["Avancement"].max_row == 1 + 97


def test_generer_une_ligne_par_indicateur(tmp_path):
    wb = openpyxl.load_workbook(donnees_internes.generer(tmp_path / "c.xlsx", 2025))
    lignes = list(wb["Chiffres"].iter_rows(min_row=2, values_only=True))
    assert sorted(r[3] for r in lignes) == sorted(donnees_internes.indicateurs_internes().index)
    assert {r[5] for r in lignes} == {2025}
    assert {r[6] for r in lignes} == {donnees_internes.COMMUNE_NCPA}


def test_generer_listes_deroulantes(tmp_path):
    ws = openpyxl.load_workbook(donnees_internes.generer(tmp_path / "c.xlsx", 2025))["Avancement"]
    formules = [dv.formula1 for dv in ws.data_validations.dataValidation]
    assert sum("Listes" in f for f in formules) >= 3          # Service, Avancement, Validé


def test_generer_communes_selon_agregation(tmp_path):
    """Indicateur connu pour NCPA seulement : la liste des communes ne propose que NCPA."""
    ws = openpyxl.load_workbook(donnees_internes.generer(tmp_path / "c.xlsx", 2025))["Chiffres"]
    defs = donnees_internes.indicateurs_internes()
    ligne = {r[3]: i for i, r in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2)}
    col = openpyxl.utils.get_column_letter(donnees_internes.COLS_CHIFFRES.index("Commune") + 1)
    def formule(i):
        return next(dv.formula1 for dv in ws.data_validations.dataValidation if f"{col}{ligne[i]}" in dv.sqref)
    territoire = defs.index[defs.agregation == "territoire"][0]
    somme = defs.index[defs.agregation == "somme"][0]
    assert formule(territoire) != formule(somme)
    assert "NCPA" in formule(territoire)


def test_generer_meta(tmp_path):
    ws = openpyxl.load_workbook(donnees_internes.generer(tmp_path / "c.xlsx", 2025))["Méta"]
    meta = {r[0]: r[1] for r in ws.iter_rows(values_only=True)}
    assert meta["gabarit"] == "1" and meta["annee_campagne"] == 2025 and meta["genere_le"]
