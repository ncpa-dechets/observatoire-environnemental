"""
Tests du bloc « Base de données » de la console (scripts/console.py), sans réseau ni construction réelle.
Usage : python -m pytest tests/test_console.py
"""
import os
import re
import sys
from datetime import date
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "scripts"))
import console  # noqa: E402


@pytest.fixture
def poste(tmp_path, monkeypatch):
    """Un poste d'essai : données, dossier de sorties, tâches enregistrées au lieu d'être lancées."""
    for nom in ("processed", "sorties", "detail"):
        (tmp_path / nom).mkdir()
    (tmp_path / "processed" / "indicateurs.csv").write_text("a", encoding="utf-8")
    os.utime(tmp_path / "processed" / "indicateurs.csv", (1000, 1000))
    monkeypatch.setattr(console, "PROCESSED", tmp_path / "processed")
    monkeypatch.setattr(console.detail, "DOSSIER", tmp_path / "detail")
    monkeypatch.setattr(console, "BASE", tmp_path / "sorties" / "base.gpkg")
    monkeypatch.setattr(console, "EXPORTS_BASE", [tmp_path / "sorties" / "a.xlsx"])
    monkeypatch.setattr(console, "REGLAGES", tmp_path / "sorties" / "console.json")
    lancees = []

    def lancer(nom, commandes, apres=None):
        lancees.append([c[1:] for c in commandes])
        console.TACHE.lignes = ["Base conforme"]
        apres(0)
        return True
    monkeypatch.setattr(console.TACHE, "lancer", lancer)
    monkeypatch.setattr(console.TACHE, "lignes", [])
    return lancees


def creer(f: Path, instant: int):
    f.write_text("x", encoding="utf-8")
    os.utime(f, (instant, instant))


def test_etats_de_la_base(poste):
    assert console.etat_base()["etat"] == "absente" and console.etat_base()["sans_detail"]
    creer(console.detail.DOSSIER / "detail_dpe.gpkg", 1000)
    assert not console.etat_base()["sans_detail"]
    creer(console.BASE, 2000)
    assert console.etat_base()["etat"] == "a_verifier"
    console.lancer_base("construire")
    assert console.etat_base()["etat"] == "conforme"
    creer(console.PROCESSED / "indicateurs.csv", 3000)
    assert console.etat_base()["etat"] == "perimee"
    creer(console.BASE, 4000)                          # refaite hors de la console
    assert console.etat_base()["etat"] == "a_verifier"


def test_ecarts_signales(poste, monkeypatch):
    creer(console.BASE, 2000)
    console.ecrire_reglages({"auto": True, "base_controle": {"mtime": console.BASE.stat().st_mtime, "ok": False}})
    assert console.etat_base()["etat"] == "ecarts"
    console.lancer_base("construire")
    assert console.etat_base()["etat"] == "conforme" and console.lire_reglages()["auto"] is True


def test_export_depuis_une_base_verifiee(poste):
    creer(console.BASE, 2000)
    console.lancer_base("excel")                       # pas encore vérifiée : refaite avant
    console.lancer_base("excel")                       # conforme : export seul
    assert poste == [[["base.py", "construire"], ["base.py", "verifier"], ["base.py", "excel"]], [["base.py", "excel"]]]


def test_actions_connues(poste, monkeypatch):
    ouverts = []
    monkeypatch.setattr(console, "ouvrir_dossier", ouverts.append)
    page = (RACINE / "scripts" / "console.html").read_text(encoding="utf-8")
    boutons = re.findall(r'data-base="(\w+)"', page)
    assert sorted(boutons) == ["construire", "dossier", "excel", "reprendre", "sql"]
    for b in boutons:
        assert console.action(f"/api/base/{b}", {})[0] in (200, 202)
    assert ouverts == [console.SORTIES]
    assert console.action("/api/base/publier", {})[0] == 404          # jamais de publication depuis le poste


def test_noms_de_fichiers():
    import base
    import excel
    assert console.BASE == base.FICHIER
    assert [f.name for f in console.EXPORTS_BASE[:3]] == [base.projet_qgis.PROJET, excel.INDICATEURS, excel.HABITAT]


def test_prochaine_collecte():
    assert console.prochaine_collecte(date(2026, 12, 28)) == date(2027, 1, 3)
    assert console.prochaine_collecte(date(2027, 1, 2)) == date(2027, 1, 3)
    assert console.prochaine_collecte(date(2027, 1, 3)) == date(2027, 2, 3)
    assert f'cron: "0 5 {console.JOUR_COLLECTE} * *"' in \
        (RACINE / ".github" / "workflows" / "maj-donnees.yml").read_text(encoding="utf-8")


def test_version_publiee(monkeypatch):
    class R:
        def __init__(self, code):
            self.status_code, self.ok = code, code == 200

        def json(self):
            return {"published_at": "2027-01-03T05:20:00Z"}
    monkeypatch.setattr(console, "VERSION_PUBLIEE", {"etat": "inconnue", "date": None})
    for code, attendu in ((404, ("aucune", None)), (200, ("ok", "2027-01-03")), (403, ("ok", "2027-01-03"))):
        monkeypatch.setattr(console.session, "get", lambda *a, **k: R(code))
        console.lire_version_publiee()
        assert tuple(console.VERSION_PUBLIEE.values()) == attendu
