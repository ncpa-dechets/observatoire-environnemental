"""
Tests du détail des sources : écriture (scripts/detail.py), DPE et bâtiments (scripts 14 et 25), retard et panne
(scripts/maj.py). Sans réseau. Usage : python -m pytest tests/test_detail.py
"""
import importlib.util
import shutil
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
import maj  # noqa: E402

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


# --------------------------------------------------------------------------- scripts de collecte
def script(nom: str):
    spec = importlib.util.spec_from_file_location(nom, RACINE / "scripts" / nom)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def ademe(monkeypatch):
    """Script 14 avec l'API ADEME simulée : installer(pages, total) ; `appels` garde les paramètres demandés."""
    mod = script("14_dpe_ademe.py")
    mod.appels = []

    def installer(pages: list[list[dict]], total: int):
        def get_json(url, params=None, **k):
            mod.appels.append(params)
            i = 0 if params else int(url.rsplit("=", 1)[1])
            suite = {"next": f"https://exemple/lines?page={i + 1}"} if i + 1 < len(pages) else {}
            return {"total": total, "results": pages[i], **suite}
        monkeypatch.setattr(mod, "get_json", get_json)
        return mod
    return installer


def ligne_ademe(numero: str, code="14009", etiquette="D", **autres) -> dict:
    return {"numero_dpe": numero, "code_insee_ban": code, "etiquette_dpe": etiquette, "etiquette_ges": "B",
            "type_batiment": "maison", "date_etablissement_dpe": "2024-05-28", "score_ban": 0.8,
            "conso_5_usages_par_m2_ep": 200.5, "coordonnee_cartographique_x_ban": 473000.0,
            "coordonnee_cartographique_y_ban": 6913000.0, **autres}


def test_dpe_toutes_les_pages(ademe, tmp_path):
    sans_position = {k: v for k, v in ligne_ademe("C", "14117", "G").items() if "coordonnee" not in k}
    mod = ademe([[ligne_ademe("A"), ligne_ademe("B")], [sans_position]], 3)
    d = mod.lire_dpe()
    assert list(d.numero_dpe) == ["A", "B", "C"] and list(d.code_insee) == ["14009", "14009", "14117"]
    assert d.geometry.isna().tolist() == [False, False, True] and d.geometry[0] == POINT
    assert d.conso_ep_m2[0] == 200.5 and d.type_logement[0] == "maison"
    detail.ecrire_detail("detail_dpe", d, tmp_path)                      # toutes les colonnes de la table, rien d'autre


def test_dpe_aucune_adresse(ademe):
    mod = ademe([[ligne_ademe("A")]], 1)
    mod.lire_dpe()
    demandes = mod.appels[0]["select"].split(",")
    assert "numero_dpe" in demandes
    assert not [c for c in demandes if any(m in c for m in ("adresse", "voie", "rue", "identifiant_ban", "complement"))]


@pytest.mark.parametrize("pages, total, mot", [
    ([[ligne_ademe("A")]], 2, "1 reçus sur 2"),
    ([[ligne_ademe("A")], [ligne_ademe("A")]], 2, "en double"),
    ([[ligne_ademe("A", etiquette="H")]], 1, "étiquettes inconnues.*H"),
    ([[ligne_ademe("A", code="75056")]], 1, "75056"),
])
def test_dpe_lecture_douteuse_arretee(ademe, pages, total, mot):
    with pytest.raises(SystemExit, match=mot):
        ademe(pages, total).lire_dpe()


def test_dpe_indicateurs(ademe):
    d = pd.DataFrame({"code_insee": ["14009"] * 3 + ["14117"], "etiquette_dpe": list("ADGF")})
    v = {(x["code_insee"], x["indicateur"]): x["valeur"] for x in script("14_dpe_ademe.py").indicateurs(d, 2026)}
    assert v["14009", "nb_dpe_logements"] == 3 and v["14009", "part_dpe_fg"] == pytest.approx(33.3333, abs=1e-4)
    assert v["14012", "nb_dpe_logements"] == 0 and v["14012", "part_dpe_fg"] is None     # aucun DPE : part absente
    assert v[commun.SIREN_NCPA, "nb_dpe_logements"] == 4 and v[commun.SIREN_NCPA, "part_dpe_fg"] == 50
    assert len(v) == 2 * 39


def test_detail_batiments(tmp_path):
    bat = gpd.GeoDataFrame({"cleabs": ["B1", "B2"], "nombre_de_logements": [2, 1], "logements": [2.0, 1.0],
                            "index_right": [0, 0], "code_insee": "14009", "lden55": [True, False],
                            "depassement": [False, False]},
                           geometry=[shapely.Point(473000.123456, 6913000.987654), POINT], crs=commun.LAMBERT93)
    d = script("25_bruit.py").detail_batiments(bat)
    assert d.geometry[0] == shapely.Point(473000.12, 6913000.99)
    detail.ecrire_detail("detail_batiments_logements", d, tmp_path)
    lu = detail.lire_detail("detail_batiments_logements", tmp_path)
    assert (lu.nb_logements * lu.bruit_lden55).sum() == 2 and not lu.bruit_depassement.any()


# --------------------------------------------------------------------------- maj.py : retard et panne
@pytest.fixture
def poste(tmp_path, monkeypatch):
    """Dossiers de travail d'essai ; journal du projet, où dpe et bruit viennent d'être collectés."""
    processed = tmp_path / "processed"
    processed.mkdir()
    shutil.copy2(RACINE / "data" / "processed" / "indicateurs.csv", processed)
    j = commun.lire_csv(RACINE / "data" / "processed" / "journal_sources.csv").assign(date_collecte=commun.AUJOURDHUI)
    j.to_csv(processed / "journal_sources.csv", sep=commun.SEP, index=False, encoding="utf-8")
    monkeypatch.setattr(maj, "PROCESSED", processed)
    monkeypatch.setattr(maj, "RAPPORT", tmp_path / "rapport.md")
    monkeypatch.setattr(maj, "RESULTAT", tmp_path / "derniere.json")
    monkeypatch.setattr(maj, "JOURNAUX", tmp_path / "journaux")
    monkeypatch.setattr(detail, "DOSSIER", tmp_path / "detail")
    for v in ("CI", "GITHUB_STEP_SUMMARY", "GITHUB_OUTPUT"):
        monkeypatch.delenv(v, raising=False)
    return tmp_path


def a_faire() -> set[str]:
    e = maj.etats(maj.collecte())
    return set(e[e.echu & ~e.depot_nouveau].nom)                         # hors fichiers déposés, datés du clonage


def test_detail_en_retard(poste, monkeypatch):
    assert a_faire() == set()                                            # sur un poste, le détail absent n'oblige à rien
    monkeypatch.setenv("CI", "true")
    assert a_faire() == {"dpe", "bruit"}
    detail.ecrire_detail("detail_batiments_logements", batiments_essai(), poste / "detail")
    monkeypatch.setattr(detail, "AUJOURDHUI", "2020-01-01")              # valeurs envoyées depuis un poste, sans le détail
    detail.ecrire_detail("detail_dpe", dpe_essai(), poste / "detail")
    assert a_faire() == {"dpe"}


@pytest.mark.parametrize("avant", [True, False])
def test_panne_remet_le_detail(poste, monkeypatch, avant):
    dpe, bat = poste / "detail" / "detail_dpe.gpkg", poste / "detail" / "detail_batiments_logements.gpkg"
    if avant:
        detail.ecrire_detail("detail_dpe", dpe_essai(), poste / "detail")
    detail.ecrire_detail("detail_batiments_logements", batiments_essai(), poste / "detail")
    attendu, autre = dpe.read_bytes() if avant else None, bat.read_bytes()

    def lancer(commande, journal, delai=0):
        if commande[-1] != "14_dpe_ademe.py":
            return 0, ""
        dpe.write_bytes(b"nouveau detail")                               # écrit, puis le script s'arrête
        return 1, "panne"
    monkeypatch.setattr(maj, "lancer", lancer)
    monkeypatch.setattr(sys, "argv", ["maj.py", "--sources", "dpe", "--sans-site"])
    assert maj.main() == 0
    assert (dpe.read_bytes() if dpe.exists() else None) == attendu and bat.read_bytes() == autre
    assert "échec" in (poste / "rapport.md").read_text(encoding="utf-8")
