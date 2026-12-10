"""
Tests des données internes : indicateurs déclarés, classeur de saisie (scripts/donnees_internes.py) et import des lignes
validées (scripts/34_donnees_internes.py). Sans réseau. Usage : python -m pytest tests/
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from commun import CONFIG, definitions, lire_csv  # noqa: E402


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
