"""
Tests de la collecte des projections climatiques (scripts/36_climat_futur.py), sans réseau : fichiers imités.
Usage : python -m pytest tests/
"""
import importlib
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import commun  # noqa: E402

futur = importlib.import_module("36_climat_futur")


def fichier(saisons=(None,)):
    """Fichier par EPCI tel que publié : NCPA et un autre EPCI, les horizons dans le désordre."""
    lignes = [{"date_mesure": f"{a}-01-01", "geocode_epci": e, "saison": s, "scenario_bas": bas, "scenario_haut": haut,
               "valeur": v if s in (None, "été") else "99"}
              for e in (commun.SIREN_NCPA, "200000000") for s in saisons
              for a, v, bas, haut in (("2100", "9.0", "5.0", "14.0"), ("2005", "0.0", None, None),
                                      ("2030", "2.0", "1.0", "3.0"), ("2050", "3.0", "2.0", "6.0"))]
    t = pd.DataFrame(lignes)
    return t.drop(columns="saison") if saisons == (None,) else t


@pytest.mark.parametrize("saisons, saison", [((None,), None), (("été", "hiver"), "été")], ids=["annuel", "été"])
def test_projections(saisons, saison):
    r = futur.projections(fichier(saisons), "x", saison)
    assert list(r.horizon) == ["1976-2005", "2030", "2050", "2100"]
    assert list(r.valeur) == [0, 2, 3, 9]
    assert list(r.haut[1:]) == [3, 6, 14] and pd.isna(r.haut.iloc[0])


@pytest.mark.parametrize("modifier, saison", [
    (lambda t: t[t.date_mesure != "2050-01-01"], None),
    (lambda t: pd.concat([t, t.iloc[:1]]), None),
    (lambda t: t.assign(valeur="20"), None),
    (lambda t: t.assign(valeur=None), None),
    (lambda t: t[t.geocode_epci != commun.SIREN_NCPA], None),
    (lambda t: t, "été"),
    (lambda t: t.assign(saison="été"), None),
], ids=["horizon absent", "doublon", "hors fourchette", "valeur vide", "NCPA absente", "saison attendue", "saison inattendue"])
def test_fichier_inattendu_arrete(modifier, saison):
    with pytest.raises(SystemExit):
        futur.projections(modifier(fichier()), "x", saison)


def test_fichier_epci():
    r = lambda *t: {"title": "Jeu", "resources": [{"title": x, "url": x} for x in t]}
    assert futur.fichier_epci(r("Description des champs", "Jeu - epci", "Jeu - commune")) == "Jeu - epci"
    with pytest.raises(SystemExit):
        futur.fichier_epci(r("Jeu - commune"))
