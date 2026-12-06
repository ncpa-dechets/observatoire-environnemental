"""
Tests des fonctions communes de la collecte (scripts/commun.py), sans réseau : les réponses des services sont
simulées. Usage : python -m pytest tests/
"""
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import commun  # noqa: E402


# --------------------------------------------------------------------------- outils de simulation
class Reponse:
    """Réponse HTTP simulée : statut, en-têtes, JSON ou contenu découpé en blocs."""

    def __init__(self, statut=200, json=None, blocs=(), entetes=None):
        self.status_code, self._json, self._blocs = statut, json, list(blocs)
        self.headers = entetes or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._json

    def iter_content(self, taille):
        for b in self._blocs:
            if isinstance(b, Exception):
                raise b
            yield b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    """Aucun test ne doit atteindre le réseau, ni attendre entre deux essais."""
    def interdit(*a, **k):
        raise AssertionError(f"appel réseau non simulé : {a} {k}")
    monkeypatch.setattr(commun.session, "get", interdit)
    monkeypatch.setattr(commun.time, "sleep", lambda s: None)


# --------------------------------------------------------------------------- ecrire_indicateurs
def un_indicateur():
    defs = commun.definitions()
    ind = defs.index[0]
    return ind, defs.loc[ind, "code_source"]


@pytest.fixture
def processed(tmp_path, monkeypatch):
    monkeypatch.setattr(commun, "PROCESSED", tmp_path)
    return tmp_path


def test_ecrire_refuse_indicateur_non_declare(processed):
    _, source = un_indicateur()
    with pytest.raises(SystemExit, match="non déclarés"):
        commun.ecrire_indicateurs([{"code_insee": commun.SIREN_NCPA, "indicateur": "inexistant", "annee": 2020,
                                    "valeur": 1}], source)
    assert not (processed / "indicateurs.csv").exists()


def test_ecrire_refuse_indicateur_d_une_autre_source(processed):
    defs = commun.definitions()
    ind, source = un_indicateur()
    autre = next(s for s in defs.code_source.unique() if s != source)
    with pytest.raises(SystemExit, match="non déclarés"):
        commun.ecrire_indicateurs([{"code_insee": commun.SIREN_NCPA, "indicateur": ind, "annee": 2020,
                                    "valeur": 1}], autre)


def test_ecrire_refuse_code_hors_perimetre(processed):
    ind, source = un_indicateur()
    with pytest.raises(SystemExit, match="hors périmètre"):
        commun.ecrire_indicateurs([{"code_insee": "75056", "indicateur": ind, "annee": 2020, "valeur": 1}], source)


def test_ecrire_refuse_doublon(processed):
    ind, source = un_indicateur()
    ligne = {"code_insee": commun.SIREN_NCPA, "indicateur": ind, "annee": 2020, "valeur": 1}
    with pytest.raises(SystemExit, match="Doublon"):
        commun.ecrire_indicateurs([ligne, dict(ligne)], source)


def test_ecrire_remplace_les_lignes_de_la_source(processed):
    ind, source = un_indicateur()
    c = commun.codes()[0]
    commun.ecrire_indicateurs([{"code_insee": c, "indicateur": ind, "annee": 2019, "valeur": 1.23456789},
                               {"code_insee": c, "indicateur": ind, "annee": 2020, "valeur": None}], source)
    df = commun.ecrire_indicateurs([{"code_insee": c, "indicateur": ind, "annee": 2021, "valeur": 2}], source)
    lu = commun.lire_csv(processed / "indicateurs.csv")
    assert list(lu.annee) == ["2021"] and len(df) == 1
    assert lu.unite.iloc[0] == commun.definitions().loc[ind, "unite"]


# --------------------------------------------------------------------------- code_actuel
def test_code_actuel_suit_les_successions(monkeypatch):
    actuel = commun.codes()[0]
    appels = []

    def get(url, params=None, **k):
        appels.append((url, params["date"]))
        if url.endswith("/14999/suivants") and params["date"] == "2016-01-01":
            return Reponse(json=[{"code": "14998"}])           # étape intermédiaire
        if url.endswith("/14998/suivants") and params["date"] == "2019-01-01":
            return Reponse(json=[{"code": actuel}])
        return Reponse(404)
    monkeypatch.setattr(commun.session, "get", get)
    monkeypatch.setattr(commun, "_passage", {})
    assert commun.code_actuel("14999") == actuel
    n = len(appels)
    assert commun.code_actuel("14999") == actuel               # mémorisé : pas de nouvel appel
    assert len(appels) == n
    assert commun.code_actuel(actuel) == actuel                # code actuel : aucun appel


def test_code_actuel_hors_ncpa(monkeypatch):
    monkeypatch.setattr(commun.session, "get", lambda *a, **k: Reponse(404))
    monkeypatch.setattr(commun, "_passage", {})
    assert commun.code_actuel("75056") is None


def test_code_actuel_erreur_serveur(monkeypatch):
    monkeypatch.setattr(commun.session, "get", lambda *a, **k: Reponse(503))
    monkeypatch.setattr(commun, "_passage", {})
    with pytest.raises(requests.HTTPError):
        commun.code_actuel("14999")


# --------------------------------------------------------------------------- wfs_pages
def serveur_wfs(entites, total=None, doublons=False):
    """get_json simulé : pages de `COUNT` entités à partir de STARTINDEX ; `doublons` rejoue une entité."""
    requetes = []

    def get_json(url, params):
        requetes.append(params)
        i, n = params["STARTINDEX"], params["COUNT"]
        lot = entites[i:i + n]
        if doublons and i:
            lot = [entites[i - 1]] + lot[:-1]
        return {"type": "FeatureCollection", "features": lot,
                "numberMatched": len(entites) if total is None else total}
    return get_json, requetes


def entites(n):
    return [{"type": "Feature", "id": f"c.{i}", "properties": {"n": i}, "geometry": None} for i in range(n)]


def test_wfs_toutes_les_pages_triees(monkeypatch):
    get_json, requetes = serveur_wfs(entites(25))
    monkeypatch.setattr(commun, "get_json", get_json)
    r = commun.wfs_pages("https://wfs", {"TYPENAMES": "c"}, page=10, tri="id")
    assert [e["properties"]["n"] for e in r] == list(range(25))
    assert [q["STARTINDEX"] for q in requetes] == [0, 10, 20]
    assert all(q["SORTBY"] == "id" and q["TYPENAMES"] == "c" and q["VERSION"] == "2.0.0" for q in requetes)


def test_wfs_page_pleine_a_la_fin(monkeypatch):
    get_json, requetes = serveur_wfs(entites(20))
    monkeypatch.setattr(commun, "get_json", get_json)
    assert len(commun.wfs_pages("https://wfs", {"TYPENAMES": "c"}, page=10)) == 20
    assert len(requetes) == 2                                   # numberMatched atteint : pas de page vide


def test_wfs_pagination_instable_arrete(monkeypatch):
    get_json, _ = serveur_wfs(entites(25), doublons=True)
    monkeypatch.setattr(commun, "get_json", get_json)
    with pytest.raises(SystemExit, match="entités distinctes"):
        commun.wfs_pages("https://wfs", {"TYPENAMES": "c"}, page=10)


def test_wfs_reponse_sans_entites(monkeypatch):
    monkeypatch.setattr(commun, "get_json", lambda url, params: {"exceptions": ["erreur"]})
    with pytest.raises(SystemExit, match="sans entités"):
        commun.wfs_pages("https://wfs", {"TYPENAMES": "c"})


# --------------------------------------------------------------------------- telecharger
def test_telecharger_complet(monkeypatch, tmp_path):
    monkeypatch.setattr(commun.session, "get", lambda *a, **k: Reponse(
        blocs=[b"abc", b"def"], entetes={"Content-Type": "text/csv", "Content-Length": "6"}))
    f = commun.telecharger("https://x/f.csv", tmp_path / "sous" / "f.csv")
    assert f.read_bytes() == b"abcdef"
    assert [p.name for p in f.parent.iterdir()] == ["f.csv"]


def test_telecharger_tronque_ne_laisse_rien(monkeypatch, tmp_path):
    essais = []

    def get(*a, **k):
        essais.append(1)
        return Reponse(blocs=[b"abc"], entetes={"Content-Length": "6"})
    monkeypatch.setattr(commun.session, "get", get)
    with pytest.raises(SystemExit, match="Téléchargement impossible"):
        commun.telecharger("https://x/f.csv", tmp_path / "f.csv", essais=2)
    assert len(essais) == 2 and not list(tmp_path.iterdir())


def test_telecharger_coupure_puis_reprise(monkeypatch, tmp_path):
    reponses = [Reponse(blocs=[b"ab", requests.ConnectionError("coupure")]), Reponse(blocs=[b"abcd"])]
    monkeypatch.setattr(commun.session, "get", lambda *a, **k: reponses.pop(0))
    (tmp_path / "f.zip").write_bytes(b"ancien")
    f = commun.telecharger("https://x/f.zip", tmp_path / "f.zip")
    assert f.read_bytes() == b"abcd" and not (tmp_path / "f.zip.part").exists()


def test_telecharger_refuse_une_page_html(monkeypatch, tmp_path):
    monkeypatch.setattr(commun.session, "get", lambda *a, **k: Reponse(
        blocs=[b"<html>"], entetes={"Content-Type": "text/html; charset=utf-8"}))
    with pytest.raises(SystemExit, match="page HTML"):
        commun.telecharger("https://x/f.zip", tmp_path / "f.zip")
    assert not list(tmp_path.iterdir())


# --------------------------------------------------------------------------- parts_surface
def test_parts_surface():
    from shapely.geometry import box
    import geopandas as gpd
    com = gpd.GeoDataFrame({"code_insee": ["a", "b"]}, geometry=[box(0, 0, 10, 10), box(10, 0, 20, 10)])
    ncpa = com.union_all()
    r = commun.parts_surface(box(5, 0, 15, 10), com, ncpa, "part_x", 2026)
    assert [(x["code_insee"], round(x["valeur"], 6)) for x in r] == [("a", 50), ("b", 50), (commun.SIREN_NCPA, 50)]
    vide = commun.parts_surface(None, com, ncpa, "part_x", 2026)
    assert [x["valeur"] for x in vide] == [0.0, 0.0, 0.0]
