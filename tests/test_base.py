"""
Tests de la base consolidée (scripts/base.py), sans réseau, sur un jeu réduit : vrais référentiels, deux indicateurs.
Usage : python -m pytest tests/test_base.py
"""
import functools
import json
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path

import geopandas as gpd
import pyogrio
import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "scripts"))
import base  # noqa: E402
import base_schema  # noqa: E402
import commun  # noqa: E402
import detail  # noqa: E402
from test_detail import batiments_essai, dpe_essai  # noqa: E402

pytestmark = pytest.mark.base
INDICATEURS = ["population", "nitrates_rivieres_p90"]      # l'un complet, l'autre avec des valeurs absentes
# Valeurs publiées qui correspondent au détail d'essai (test_detail.py) ; autres communes : 0, ou part absente
RECALCULES = {
    "nb_dpe_logements": {"14009": "3", "14117": "1", commun.SIREN_NCPA: "4"},
    "part_dpe_fg": {"14009": "33.333", "14117": "100", commun.SIREN_NCPA: "50"},
    "logements_bruit_lden55": {"14009": "2", "14117": "10", commun.SIREN_NCPA: "12"},
    "logements_bruit_depassement": {"14117": "10", commun.SIREN_NCPA: "10"},
    "part_logements_bruit_lden55": {"14009": "66.667", "14117": "100", commun.SIREN_NCPA: "92.308"},
}
TEXTE_DIFFICILE = "L'été ; « 5 % »\nligne 2"


def ecrire(df, chemin: Path):
    df.to_csv(chemin, sep=commun.SEP, index=False, encoding="utf-8", lineterminator="\n")


def modifier(chemin: Path, fonction):
    """Relit un CSV du dépôt d'essai, le fait modifier par `fonction`, le réécrit."""
    df = commun.lire_csv(chemin)
    fonction(df)
    ecrire(df, chemin)


def ecrire_couche(c: base.Chemins, nom: str, entites: list[dict]):
    (c.processed / "couches" / f"{nom}.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": entites}, ensure_ascii=False), encoding="utf-8")


@functools.cache
def indicateurs_reduits():
    d = commun.lire_csv(RACINE / "data" / "processed" / "indicateurs.csv")
    d = d[d.indicateur.isin([*INDICATEURS, *RECALCULES])].copy()
    for i, valeurs in RECALCULES.items():
        ici = d.indicateur == i
        d.loc[ici, "valeur"] = d[ici].code_insee.map(valeurs).fillna("" if i.startswith("part_") else "0")
    return d


@functools.cache
def details_essai() -> dict[str, bytes]:
    """Fichiers du détail d'essai, écrits une seule fois."""
    with tempfile.TemporaryDirectory() as tmp:
        return {f.name: f.read_bytes() for f in (
            detail.ecrire_detail("detail_dpe", dpe_essai(), Path(tmp)),
            detail.ecrire_detail("detail_batiments_logements", batiments_essai(), Path(tmp)))}


def creer_depot(dossier: Path) -> base.Chemins:
    c = base.Chemins(dossier / "config", dossier / "processed", dossier / "sources", dossier / "detail")
    shutil.copytree(RACINE / "data" / "config", c.config)
    (c.processed / "couches").mkdir(parents=True)
    (c.sources / "internes").mkdir(parents=True)
    shutil.copy2(RACINE / "data" / "sources" / "communes.geojson", c.sources)
    for n in ("journal_sources.csv", "avancement_actions.csv"):
        shutil.copy2(RACINE / "data" / "processed" / n, c.processed)
    ecrire(indicateurs_reduits(), c.processed / "indicateurs.csv")
    c.detail.mkdir()
    for nom, contenu in details_essai().items():
        (c.detail / nom).write_bytes(contenu)

    def collecte_du_jour(j):
        j.loc[j.code_source.isin(["ademe_dpe", "cbs_bruit"]), "date_collecte"] = commun.AUJOURDHUI
    modifier(c.processed / "journal_sources.csv", collecte_du_jour)
    ecrire_couche(c, "points", [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0.05, 49.2]},
         "properties": {"nom": "Usine", "adresse": "", "polluants": [["Air", "Méthane", 12.5]]}},
        {"type": "Feature", "geometry": None, "properties": {"nom": "Sans lieu", "polluants": []}}])
    ecrire_couche(c, "surfaces", [                     # nœud papillon : contour qui se croise
        {"type": "Feature", "properties": {"nom": "Marais"}, "geometry": {"type": "Polygon", "coordinates": [
            [[0.0, 49.2], [0.02, 49.22], [0.02, 49.2], [0.0, 49.22], [0.0, 49.2]]]}}])
    with open(c.config / "dictionnaire_base.csv", "a", encoding="utf-8", newline="\n") as f:
        f.write("couche_points;;Points d'essai\ncouche_points;polluants;Essai\ncouche_points;adresse;Essai\n"
                "couche_surfaces;;Surfaces d'essai\n")
    (c.sources / "internes" / "classeur.csv").write_text("SENTINELLE_INTERNE", encoding="utf-8")
    return c


@pytest.fixture
def depot(tmp_path) -> base.Chemins:
    """Un dépôt d'essai propre au test, qui peut le modifier."""
    return creer_depot(tmp_path)


@pytest.fixture(scope="module")
def fichier(tmp_path_factory) -> Path:
    """Base construite une fois, sur un dépôt d'essai non modifié : à lire seulement."""
    d = tmp_path_factory.mktemp("base")
    return base.construire(d / "b.gpkg", creer_depot(d))


def lignes(fichier: Path, requete: str) -> list[tuple]:
    db = sqlite3.connect(fichier)
    try:
        return db.execute(requete).fetchall()
    finally:
        db.close()


def alterer(fichier: Path, dossier: Path, sql: str) -> Path:
    """Copie de la base, modifiée par `sql`."""
    f = dossier / "alteree.gpkg"
    shutil.copy2(fichier, f)
    db = sqlite3.connect(f)
    for (declencheur,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'").fetchall():
        db.execute(f'DROP TRIGGER "{declencheur}"')          # index spatial : fonctions absentes de sqlite3
    db.execute(sql)
    db.commit()
    db.close()
    return f


# --------------------------------------------------------------------------- communes, référentiels, valeurs
def test_valeurs_identiques_au_csv(depot, fichier):
    csv = commun.lire_csv(depot.processed / "indicateurs.csv")
    lu = {(c, i, str(a)): v for c, i, a, v in
          lignes(fichier, "SELECT code_territoire, indicateur, annee, valeur FROM valeurs")}
    assert lu == {(r.code_insee, r.indicateur, r.annee): (float(r.valeur) if r.valeur else None)
                  for r in csv.itertuples()}
    assert None in lu.values()                      # absence ≠ zéro
    assert lignes(fichier, "PRAGMA foreign_key_check") == []


def test_communes_et_territoires(fichier):
    com = gpd.read_file(fichier, layer="communes")
    assert len(com) == 38 and com.crs.to_epsg() == 2154 and com.is_valid.all()
    a = com.set_index("code_insee").loc["14009"]
    assert (a.nom, a.code_epci) == ("Amfreville", commun.SIREN_NCPA)
    # la superficie publiée sur le site (contour IGN), pas celle de communes_ncpa.csv, qui s'en écarte jusqu'à 10 %
    site = commun.lire_csv(RACINE / "data" / "processed" / "indicateurs.csv")
    site = site[(site.indicateur == "superficie_ha") & (site.code_insee == "14009")].valeur.astype(float).iloc[0]
    assert a.superficie_km2 == pytest.approx(site / 100, abs=1e-3)
    assert dict(lignes(fichier, "SELECT type, count(*) FROM territoires GROUP BY type")) == {"commune": 38, "epci": 1}


def test_vue_lisible(fichier):
    v = pyogrio.read_dataframe(fichier, layer="v_valeurs")
    r = v[(v.code_territoire == "14009") & (v.indicateur == "population") & (v.annee == 2006)].iloc[0]
    assert (r.territoire, r.valeur, r.unite, r.licence) == ("Amfreville", 1187, "hab", "Licence Ouverte 2.0")


def test_actions_indicateurs_eclates(depot, fichier):
    a = commun.lire_csv(depot.config / "pcaet_actions.csv")
    attendu = {(r.code, i) for r in a.itertuples() for i in r.indicateurs.split("|") if i}
    lu = lignes(fichier, "SELECT code_action, indicateur FROM pcaet_actions_indicateurs")
    assert attendu and len(lu) == len(attendu) and set(lu) == attendu


def test_textes_difficiles(depot, tmp_path):
    def f(a):
        a.loc[0, "remarque"] = TEXTE_DIFFICILE
    modifier(depot.config / "pcaet_actions.csv", f)
    lu = lignes(base.construire(tmp_path / "b.gpkg", depot), "SELECT remarque FROM pcaet_actions ORDER BY fid LIMIT 1")
    assert lu == [(TEXTE_DIFFICILE,)]


def test_aucune_chaine_vide(fichier):
    for t in ["communes", *base_schema.TABLES]:
        for c in [r[1] for r in lignes(fichier, f'PRAGMA table_info("{t}")')]:
            assert lignes(fichier, f"SELECT count(*) FROM \"{t}\" WHERE \"{c}\" = ''") == [(0,)], f"{t}.{c}"


def test_rien_d_interne(fichier):
    assert b"SENTINELLE_INTERNE" not in fichier.read_bytes()


def test_renvoi_inconnu_refuse(depot, tmp_path):
    def f(d):
        d.loc[0, "indicateur"] = "inconnu"
    modifier(depot.processed / "indicateurs.csv", f)
    with pytest.raises(base.ErreurBase, match="valeurs.*inconnu"):
        base.construire(tmp_path / "b.gpkg", depot)
    assert list(tmp_path.glob("*.gpkg*")) == []


def test_base_verrouillee(depot, tmp_path, monkeypatch):
    f = tmp_path / "b.gpkg"
    f.write_bytes(b"ancienne base")

    def refuse(*a):
        raise PermissionError("fichier utilisé")
    monkeypatch.setattr(base.os, "replace", refuse)
    with pytest.raises(base.ErreurBase, match="ouverte dans un autre logiciel"):
        base.construire(f, depot)
    assert f.read_bytes() == b"ancienne base"
    assert [p.name for p in tmp_path.glob("*.gpkg*")] == ["b.gpkg"]


# --------------------------------------------------------------------------- couches
def test_couche_liste_en_json(fichier):
    g = gpd.read_file(fichier, layer="couche_points")
    assert json.loads(g.polluants.iloc[0]) == [["Air", "Méthane", 12.5]]


def test_couche_texte_vide_absent(fichier):
    assert lignes(fichier, "SELECT adresse FROM couche_points") == [(None,)]


def test_couche_sans_geometrie_ecartee(depot, tmp_path, capsys):
    g, ecartees = base.lire_couche(depot.processed / "couches" / "points.geojson")
    assert (list(g.nom), ecartees) == (["Usine"], 1)
    base.construire(tmp_path / "b.gpkg", depot)
    assert "points : 1 entité(s) sans géométrie écartée(s)" in capsys.readouterr().out


def test_couche_invalide_reparee(fichier):
    g = gpd.read_file(fichier, layer="couche_surfaces")
    assert g.crs.to_epsg() == 2154 and g.is_valid.all()
    assert set(g.geom_type) <= {"Polygon", "MultiPolygon"} and g.area.iloc[0] > 1e6


def test_reparation_garde_la_dimension(depot):
    # surface avec une antenne sans épaisseur : la réparation en ferait une collection surface + ligne
    ecrire_couche(depot, "antenne", [{"type": "Feature", "properties": {"nom": "a"}, "geometry": {
        "type": "Polygon", "coordinates": [[[0.0, 49.2], [0.01, 49.2], [0.02, 49.2], [0.01, 49.2], [0.01, 49.21],
                                            [0.0, 49.21], [0.0, 49.2]]]}}])
    g, _ = base.lire_couche(depot.processed / "couches" / "antenne.geojson")
    assert g.is_valid.all() and set(g.geom_type) <= {"Polygon", "MultiPolygon"}


def test_toutes_les_couches_presentes(depot, fichier):
    tables = {n for n, _ in pyogrio.list_layers(fichier) if n.startswith("couche_")}
    assert tables == {f"couche_{p.stem}" for p in (depot.processed / "couches").glob("*.geojson")}


def test_couche_vide(depot, tmp_path):
    ecrire_couche(depot, "vide", [])
    f = base.construire(tmp_path / "b.gpkg", depot)
    assert lignes(f, "SELECT count(*) FROM couche_vide") == [(0,)]


# --------------------------------------------------------------------------- dictionnaire, empreinte, contrôles
def test_base_saine(fichier, tmp_path):
    assert base.verifier(fichier, creer_depot(tmp_path)) == []


@pytest.mark.parametrize("sql, mot", [
    ("UPDATE valeurs SET valeur = valeur + 1 WHERE fid = 1", "valeurs"),
    ("UPDATE valeurs SET valeur = 0 WHERE valeur IS NULL", "valeurs"),
    ("UPDATE valeurs SET statut = 'estimée' WHERE fid = 1", "valeurs"),
    ("DELETE FROM valeurs WHERE fid = 1", "valeurs"),
    ("DELETE FROM territoires WHERE type = 'epci'", "territoires"),
    ("DELETE FROM communes WHERE fid = 1", "communes"),
    ("DROP TABLE couche_surfaces", "couche_surfaces"),
])
def test_base_alteree_refusee(fichier, tmp_path, sql, mot):
    erreurs = base.verifier(alterer(fichier, tmp_path, sql), creer_depot(tmp_path))
    assert any(mot in e for e in erreurs), erreurs


# --------------------------------------------------------------------------- détail des sources
def test_detail_dans_la_base(fichier):
    g = gpd.read_file(fichier, layer="detail_dpe").set_index("numero_dpe")
    assert len(g) == 4 and g.crs.to_epsg() == 2154 and g.geometry.isna().sum() == 1       # DPE sans position gardé
    b = lignes(fichier, "SELECT code_insee, sum(nb_logements * bruit_lden55) FROM detail_batiments_logements GROUP BY 1")
    assert b == [("14009", 2), ("14117", 10)]
    assert lignes(fichier, "SELECT tables_en_attente FROM version") == [(None,)]


@pytest.mark.parametrize("table, sql, mots", [
    ("detail_dpe", "DELETE FROM detail_dpe WHERE etiquette_dpe = 'A'", ["nb_dpe_logements", "14009"]),
    ("detail_dpe", "UPDATE detail_dpe SET etiquette_dpe = 'G' WHERE etiquette_dpe = 'A'", ["part_dpe_fg", "14009"]),
    ("detail_dpe", "UPDATE detail_dpe SET code_insee = '75056' WHERE etiquette_dpe = 'A'", ["code_insee", "75056"]),
    ("detail_dpe", "UPDATE detail_dpe SET date_collecte = '2020-01-01'", ["2020-01-01", commun.AUJOURDHUI]),
    ("detail_batiments_logements", "UPDATE detail_batiments_logements SET bruit_lden55 = 1", ["logements_bruit_lden55"]),
    ("detail_batiments_logements", "UPDATE detail_batiments_logements SET bruit_depassement = 0",
     ["logements_bruit_depassement"]),
    ("detail_batiments_logements", "UPDATE detail_batiments_logements SET nb_logements = 5 WHERE bruit_lden55 = 0",
     ["part_logements_bruit_lden55"]),
])
def test_detail_altere_refuse(fichier, tmp_path, table, sql, mots):
    erreurs = [e for e in base.verifier(alterer(fichier, tmp_path, sql), creer_depot(tmp_path)) if table in e]
    assert any(all(m in e for m in mots) for e in erreurs), erreurs


def test_detail_absent(depot, tmp_path):
    (depot.detail / "detail_dpe.gpkg").unlink()
    f = base.construire(tmp_path / "b.gpkg", depot)
    assert base.verifier(f, depot) == []                             # signalé, sans bloquer
    avis = base.avertissements(f)
    assert len(avis) == 1 and "detail_dpe" in avis[0]
    assert lignes(f, "SELECT tables_en_attente FROM version") == [("detail_dpe",)]


def test_detail_arrive_apres_la_base(depot, tmp_path):
    f = depot.detail / "detail_dpe.gpkg"
    f.rename(tmp_path / "ailleurs.gpkg")
    b = base.construire(tmp_path / "b.gpkg", depot)
    (tmp_path / "ailleurs.gpkg").rename(f)
    assert any("detail_dpe" in e for e in base.verifier(b, depot))


def test_empreinte_et_detail(fichier, depot, tmp_path, monkeypatch):
    monkeypatch.setattr(detail, "AUJOURDHUI", "2027-01-03")
    detail.ecrire_detail("detail_dpe", dpe_essai(), depot.detail)
    assert base.empreinte(base.construire(tmp_path / "b.gpkg", depot)) == base.empreinte(fichier)
    detail.ecrire_detail("detail_dpe", dpe_essai().assign(etiquette_ges="C"), depot.detail)
    assert base.empreinte(base.construire(tmp_path / "b.gpkg", depot)) != base.empreinte(fichier)


def test_colonne_non_decrite(depot, tmp_path):
    ecrire_couche(depot, "points", [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [0.05, 49.2]},
                                     "properties": {"nom": "Usine", "nouveau_champ": 1}}])
    f = base.construire(tmp_path / "b.gpkg", depot)
    erreurs = base.verifier(f, depot)
    assert len(erreurs) == 1 and "couche_points.nouveau_champ" in erreurs[0]


def test_dictionnaire(fichier):
    d = {(t, c): (ty, de) for t, c, ty, de in
         lignes(fichier, "SELECT nom_table, colonne, type, description FROM dictionnaire")}
    assert d["valeurs", "annee"][0] == "INTEGER" and d["valeurs", None][1]
    assert d["couche_points", "polluants"][1] == "Essai"             # ligne au nom exact
    assert d["couche_points", "nom"][1]                              # ligne commune à toutes les couches
    assert ("v_valeurs", "producteur") in d and ("communes", "geom") in d


def test_version(fichier):
    v = lignes(fichier, "SELECT version_schema, empreinte, length(date_construction) FROM version")
    assert v == [(base_schema.VERSION_SCHEMA, base.empreinte(fichier), 19)]


def test_empreinte_stable(fichier, depot, tmp_path):
    assert base.empreinte(base.construire(tmp_path / "b.gpkg", depot)) == base.empreinte(fichier)


def test_empreinte_ignore_les_dates(fichier, depot, tmp_path):
    def f(d):
        d["date_collecte"] = "2027-01-03"

    def g(j):
        f(j)
        j["remarque"] = "situation au 2027-01-03"
    modifier(depot.processed / "indicateurs.csv", f)
    modifier(depot.processed / "journal_sources.csv", g)
    assert base.empreinte(base.construire(tmp_path / "b.gpkg", depot)) == base.empreinte(fichier)


def test_empreinte_suit_les_valeurs(fichier, depot, tmp_path):
    def f(d):
        d.loc[0, "valeur"] = "1188"
    modifier(depot.processed / "indicateurs.csv", f)
    assert base.empreinte(base.construire(tmp_path / "b.gpkg", depot)) != base.empreinte(fichier)


# --------------------------------------------------------------------------- versions publiées
def test_prochaine_version():
    assert base.prochaine_version("2027-01-03", []) == "base-2027-01-03"
    assert base.prochaine_version("2027-01-03", ["base-2027-01-03"]) == "base-2027-01-03-2"
    assert base.prochaine_version("2027-01-03", ["base-2027-01-03", "base-2027-01-03-2"]) == "base-2027-01-03-3"


def test_derniere_version():
    # ni l'ordre de la liste, ni l'ordre alphabétique (-10 < -2), ni une étiquette étrangère ne trompent
    assert base.derniere_version(["v9", "base-2027-01-03-2", "base-2027-01-03-10", "base-2026-12-31"]) \
        == "base-2027-01-03-10"
    assert base.derniere_version(["v9"]) is None


def test_description(fichier):
    d = base.description(fichier)
    assert base.lire_empreinte(d) == base.empreinte(fichier)
    assert "Geovelo" in d and "Atmo Normandie" in d and "ODbL" in d
    assert "ORECAN" in d and "à préciser" in d
    assert "| valeurs | " in d and "| communes | 38 |" in d
    assert "Données internes NCPA" not in d                          # aucune ligne interne publiée à ce jour
    assert base.lire_empreinte("autre texte") is None


def archiver(fichier: Path, dossier: Path) -> Path:
    archive = dossier / "observatoire_ncpa.gpkg.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.write(fichier, "observatoire_ncpa.gpkg")
    return archive


class FauxGitHub:
    """Remplace `gh` : garde les appels, répond avec les versions données {étiquette: description}."""

    def __init__(self, versions: dict[str, str], base_publiee: Path | None = None):
        self.versions, self.base_publiee, self.appels, self.contenu = versions, base_publiee, [], None
        self.fichiers = ["observatoire_ncpa.gpkg.zip", "observatoire_ncpa_indicateurs.xlsx",
                         "observatoire_ncpa_habitat.xlsx"]
        self.envoyes = []

    def __call__(self, *args: str) -> str:
        self.appels.append(args)
        if args[:2] == ("release", "list"):
            return json.dumps([{"tagName": t} for t in self.versions])
        if args[:2] == ("release", "view"):
            return json.dumps({"body": self.versions[args[2]], "assets": [{"name": n} for n in self.fichiers]})
        if args[:2] == ("release", "download"):
            if not self.base_publiee:
                raise base.ErreurBase("GitHub (release download) : HTTP 502")
            archiver(self.base_publiee, Path(args[args.index("--dir") + 1]))
            return ""
        if args[:2] == ("release", "create"):
            archive = Path(args[3])
            assert archive.name == "observatoire_ncpa.gpkg.zip"
            self.contenu = zipfile.ZipFile(archive).namelist()
            self.envoyes = [Path(a).name for a in args[3:args.index("--title")] if Path(a).stat().st_size]
            return ""
        raise AssertionError(args)

    @property
    def creees(self) -> list[str]:
        return [a[2] for a in self.appels if a[:2] == ("release", "create")]


@pytest.fixture
def github(monkeypatch):
    def installer(versions, base_publiee=None):
        g = FauxGitHub(versions, base_publiee)
        monkeypatch.setattr(base, "gh", g)
        return g
    return installer


def test_publier_inchange(fichier, depot, github):
    g = github({"base-2026-12-01": "Empreinte : `" + "0" * 64 + "`", "base-2026-12-03": base.description(fichier)})
    assert base.publier(fichier, depot) is None
    assert g.creees == []


def test_publier_change(fichier, depot, github):
    g = github({"base-2026-12-03": "Empreinte : `" + "0" * 64 + "`"})
    etiquette = base.publier(fichier, depot)
    assert g.creees == [etiquette] and etiquette.startswith("base-20")
    assert g.contenu == ["observatoire_ncpa.gpkg", "observatoire_ncpa.qgz", "LISEZ-MOI.txt"]
    assert g.envoyes == g.fichiers


def test_publier_fichiers_incomplets(fichier, depot, github):
    # version publiée avant les classeurs Excel : même contenu, mais rien à télécharger pour les agents
    g = github({"base-2026-12-03": base.description(fichier)})
    g.fichiers = g.fichiers[:1]
    assert [base.publier(fichier, depot)] == g.creees


def test_publier_projet_qgis_change(fichier, depot, github, monkeypatch):
    texte = base.description(fichier)
    github({"base-2026-12-03": texte})
    assert base.publier(fichier, depot) is None
    g = github({"base-2026-12-03": texte.replace("Projet QGIS : `", "Autre : `")})        # version d'avant le projet
    assert [base.publier(fichier, depot)] == g.creees
    monkeypatch.setattr(base.projet_qgis, "VERSION_PROJET", 99)
    g = github({"base-2026-12-03": texte})
    assert [base.publier(fichier, depot)] == g.creees


def test_publier_premiere_version(fichier, depot, github):
    g = github({})
    assert g.creees == [] and base.publier(fichier, depot) == g.creees[0]


def test_publier_refuse_base_fausse(fichier, depot, github):
    g = github({})

    def f(d):
        d.loc[0, "valeur"] = "1"
    modifier(depot.processed / "indicateurs.csv", f)
    with pytest.raises(base.ErreurBase, match="valeurs"):
        base.publier(fichier, depot)
    assert g.appels == []


def test_publier_refuse_detail_perdu(fichier, depot, tmp_path, github):
    g = github({"base-2026-12-03": base.description(fichier)})
    assert {"detail_dpe", "valeurs"} <= base.tables_publiees(base.description(fichier))
    (depot.detail / "detail_dpe.gpkg").unlink()
    with pytest.raises(base.ErreurBase, match="detail_dpe.*base-2026-12-03"):
        base.publier(base.construire(tmp_path / "b.gpkg", depot), depot)
    assert g.creees == []


def test_publier_table_nouvelle_en_attente(depot, tmp_path, github):
    g = github({"base-2026-12-03": "| valeurs | 12 |\n\nEmpreinte : `" + "0" * 64 + "`"})
    (depot.detail / "detail_dpe.gpkg").unlink()
    assert base.publier(base.construire(tmp_path / "b.gpkg", depot), depot) == g.creees[0]


# --------------------------------------------------------------------------- reprise du détail
def vider(c: base.Chemins):
    for f in c.detail.iterdir():
        f.unlink()


def test_reprendre(fichier, depot, tmp_path, github):
    github({"base-2026-12-01": "", "base-2026-12-03": ""}, fichier)
    shutil.rmtree(depot.detail)                                      # machine neuve de GitHub
    assert base.reprendre(chemins=depot) == "base-2026-12-03"
    f = base.construire(tmp_path / "b.gpkg", depot)
    assert base.verifier(f, depot) == [] and base.empreinte(f) == base.empreinte(fichier)


def test_reprendre_garde_le_plus_recent(fichier, depot, tmp_path, github, capsys):
    ancienne = alterer(fichier, tmp_path, "UPDATE detail_dpe SET date_collecte = '2020-01-01'")
    github({"base-2026-12-03": ""}, ancienne)
    avant = (depot.detail / "detail_dpe.gpkg").read_bytes()
    base.reprendre(chemins=depot)
    assert (depot.detail / "detail_dpe.gpkg").read_bytes() == avant
    assert "detail_dpe" in capsys.readouterr().out


def test_reprendre_sans_version(depot, github):
    github({"v9": ""})
    assert base.reprendre(chemins=depot) is None


def test_reprendre_en_echec(depot, github):
    github({"base-2026-12-03": ""})
    with pytest.raises(base.ErreurBase, match="502"):
        base.reprendre(chemins=depot)


@pytest.mark.parametrize("sql", [
    "DROP TABLE detail_dpe",                                         # version du lot 1
    "ALTER TABLE detail_dpe DROP COLUMN ges_m2",                     # version d'avant l'ajout d'une colonne
    "UPDATE detail_dpe SET code_insee = '14999' WHERE fid = 1",      # commune fusionnée depuis
])
def test_reprendre_table_inutilisable(fichier, depot, tmp_path, github, capsys, sql):
    github({"base-2026-12-03": ""}, alterer(fichier, tmp_path, sql))
    vider(depot)
    assert base.reprendre(chemins=depot) == "base-2026-12-03"
    assert [f.name for f in depot.detail.iterdir()] == ["detail_batiments_logements.gpkg"]
    assert "detail_dpe" in capsys.readouterr().out


def test_reprendre_un_fichier(fichier, depot, tmp_path, github):
    g = github({})
    vider(depot)
    base.reprendre(archiver(fichier, tmp_path), depot)
    assert len(list(depot.detail.iterdir())) == 2 and g.appels == []
    mauvais = tmp_path / "page.zip"
    mauvais.write_text("<html>", encoding="utf-8")
    for f in (mauvais, tmp_path / "absent.zip"):
        with pytest.raises(base.ErreurBase, match=f.name):
            base.reprendre(f, depot)


def test_reprendre_sans_gh(fichier, depot, tmp_path, monkeypatch):
    def absent(*args):
        raise base.OutilAbsent("gh")

    class Reponse:
        status_code = 404
    monkeypatch.setattr(base, "gh", absent)
    monkeypatch.setattr(base.session, "head", lambda *a, **k: Reponse)
    monkeypatch.setattr(base, "telecharger", lambda url, destination: archiver(fichier, destination.parent))
    (depot.detail / "detail_dpe.gpkg").unlink()
    assert base.reprendre(chemins=depot) is None                      # aucune version : rien à reprendre
    Reponse.status_code = 200
    assert base.reprendre(chemins=depot) == "la dernière version publiée"
    assert detail.date_detail("detail_dpe", depot.detail) == commun.AUJOURDHUI


def test_gh_en_echec(monkeypatch):
    def echec(*a, **k):
        raise base.subprocess.CalledProcessError(1, "gh", stderr="HTTP 403")
    monkeypatch.setattr(base.subprocess, "run", echec)
    with pytest.raises(base.ErreurBase, match="HTTP 403"):
        base.gh("release", "list")


# --------------------------------------------------------------------------- relecture finale
def test_couche_types_stables(depot, tmp_path):
    # une valeur manquante ne doit pas changer un entier en décimal, ni un booléen en texte
    point = {"type": "Point", "coordinates": [-0.1, 49.28]}
    ecrire_couche(depot, "types", [
        {"type": "Feature", "geometry": point, "properties": {"places": 12, "marais": True, "taux": 1.0}},
        {"type": "Feature", "geometry": point, "properties": {"places": None, "marais": False, "taux": 2.0}},
        {"type": "Feature", "geometry": point, "properties": {}}])
    f = base.construire(tmp_path / "b.gpkg", depot)
    types = {r[1]: r[2] for r in lignes(f, "PRAGMA table_info(couche_types)")}
    assert (types["places"], types["marais"], types["taux"]) == ("INTEGER", "BOOLEAN", "REAL")
    assert lignes(f, "SELECT places, marais, taux FROM couche_types ORDER BY fid") \
        == [(12, 1, 1.0), (None, 0, 2.0), (None, None, None)]


def test_journal_abandonne(fichier, depot, tmp_path):
    # un logiciel interrompu pendant une écriture laisse un « -wal », que SQLite appliquerait à la nouvelle base
    f, wal = tmp_path / "b.gpkg", tmp_path / "b.gpkg-wal"
    shutil.copy(fichier, f)
    db = sqlite3.connect(f)
    db.execute("PRAGMA journal_mode = WAL")
    db.execute("UPDATE valeurs SET valeur = -1")
    db.commit()
    reste = wal.read_bytes()
    db.close()
    wal.write_bytes(reste)
    base.construire(f, depot)
    assert not wal.exists()
    assert base.verifier(f, depot) == []


def test_gh_sans_reponse(monkeypatch):
    def bloque(*a, timeout=None, **k):
        assert timeout
        raise base.subprocess.TimeoutExpired("gh", timeout)
    monkeypatch.setattr(base.subprocess, "run", bloque)
    with pytest.raises(base.ErreurBase, match="sans réponse"):
        base.gh("release", "list")
