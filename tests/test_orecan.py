"""
Tests du croisement énergie × secteur tiré de l'export ORECAN (scripts/29_orecan.py).
Usage : python -m pytest tests/
"""
import importlib
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import commun  # noqa: E402

orecan = importlib.import_module("29_orecan")


@pytest.fixture(scope="module")
def conso():
    return orecan.onglet(orecan.export()[0], orecan.ONGLETS["conso"])


def test_fichier_publie_a_jour(conso):
    """flux_energie.csv est ce que donne l'export déposé, zéros compris."""
    publie = commun.lire_csv(commun.PROCESSED / "flux_energie.csv")
    publie = publie.astype({"annee": int, "valeur_gwh": float})
    pd.testing.assert_frame_equal(orecan.flux_energie(conso).astype({"annee": int, "valeur_gwh": float}), publie,
                                  check_dtype=False)


@pytest.mark.parametrize("modifier", [
    lambda t: t.replace({"Activite": {"Tertiaire": "Secteur nouveau"}}),
    lambda t: pd.concat([t, t.iloc[:1]]),
    lambda t: t.assign(**{t.columns[-1]: t.iloc[:, -1].where(t.index != 0)}),
], ids=["secteur inconnu", "doublon", "valeur absente"])
def test_export_inattendu_arrete(conso, modifier):
    with pytest.raises(SystemExit):
        orecan.flux_energie(modifier(conso))
