# Base consolidée, lot 1 — plan de mise en œuvre

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** après chaque collecte, assembler les données déjà consolidées (communes, référentiels, valeurs, couches,
PCAET) en un GeoPackage contrôlé, publié en version datée, et chargeable dans PostgreSQL en une commande.

**Architecture :** `scripts/base_schema.py` décrit les tables (seule source des clés et des liens).
`scripts/base.py` construit, vérifie et publie le fichier sans jamais modifier `data/`. `scripts/vers_postgres.py`
en tire un fichier SQL autonome, et l'exécute si on lui demande de se connecter. Le site n'est pas touché.

**Tech Stack :** Python 3.12, pandas, geopandas, pyogrio, `sqlite3` ; `ogr2ogr` (QGIS ou `gdal-bin`) ; `psycopg` pour la
seule connexion PostgreSQL ; `gh` sur GitHub Actions ; pytest.

**Spec :** `docs/superpowers/specs/2026-12-28-base-consolidee-design.md`. Ce plan couvre le lot 1 ; le détail source par
source (`data/detail/`, `ecrire_detail()`, `base.py reprendre`) fera l'objet d'un second plan.

## Global Constraints

- Fichier produit : `sorties/observatoire_ncpa.gpkg` (`sorties/` est ignoré par Git). Ne pas toucher à
  `sorties/observatoire.gpkg`, écrit par les scripts 02, 28 et 30.
- Le site ne change pas : ni `src/`, ni `build_site.py`, ni `data/processed`.
- Tables et colonnes en français, minuscules, sans accent ; géométries en EPSG:2154 ; valeur absente = `NULL`, jamais
  `''` ; codes INSEE en texte.
- `base.py` ne lit jamais `data/sources/internes/`.
- La base ne peut empêcher ni l'enregistrement des données, ni la publication du site.
- Aucun mot de passe dans une commande, un fichier du dépôt ou un journal.
- Licence : jamais de licence unique annoncée pour la base ; celles qui diffèrent de `Licence Ouverte 2.0` sont listées.
- Messages, noms et documentation en français. CSV : `;`, UTF-8, `\n`.
- Travail sur une branche `base-consolidee`, jamais directement sur `main`.
- La suite complète dure plus d'une minute : lancer les fichiers de tests en parallèle, un processus par fichier.

## Constats d'un essai jetable (28 décembre 2026)

- Assemblage complet en 3 s ; 7,1 Mo, 2,1 Mo compressé ; lisible directement en `.gpkg.zip` par `pyogrio`.
- `amenagements_cyclables` a 2 entités sans géométrie, `zones_humides` 1 géométrie invalide.
- Les renvois entre référentiels sont tous bons (thèmes, sources, parents, actions, indicateurs).
- `ogr2ogr -f PGDUMP` répète `CREATE SCHEMA` à chaque table (d'où `CREATE_SCHEMA=NO`) et n'écrit pas les clés étrangères.

## Review Focus

1. **Base ouverte dans QGIS pendant une reconstruction** (fichier verrouillé sous Windows) : message clair, ancienne base
   intacte, pas de fichier à moitié écrit. → `test_base_verrouillee` (tâche 1).
2. **Nouvelle colonne ou nouvelle couche ajoutée plus tard au projet** : la base la signale comme non décrite, sans
   bloquer les données ni le site. → `test_colonne_non_decrite` (tâche 3).
3. **Collecte sans vrai changement** (seules les dates bougent) : pas de nouvelle version. →
   `test_empreinte_ignore_les_dates` (tâche 3).
4. **Rechargement dans PostgreSQL alors qu'une vue personnelle s'appuie sur la base** : arrêt sans rien perdre. →
   `test_vue_exterieure_protegee` (tâche 5).
5. **Apostrophes, points-virgules, retours à la ligne et accents dans les textes** (fiches PCAET, remarques) : identiques
   du CSV à PostgreSQL. → `test_textes_difficiles` (tâche 1) et `test_chargement_deux_fois` (tâche 5).

---

### Tâche 1 : Communes, référentiels et valeurs

**Files:**
- Create : `scripts/base_schema.py`, `scripts/base.py`, `tests/test_base.py`, `pytest.ini`
- Modify : `.github/workflows/maj-donnees.yml`, `.github/workflows/publication.yml` (sélection des tests)

**Interfaces:**
- Produces, `base_schema.py` : `VERSION_SCHEMA = 1` ; `TABLES: dict[str, str]` (nom → `CREATE TABLE`, dans l'ordre de
  création) ; `CLES: dict[str, tuple[str, ...]]` (clé naturelle) ; `ETRANGERES: list[tuple[str, str, str, str]]` (table,
  colonne, table visée, colonne visée) ; `VUE_VALEURS: str` (`SELECT` valable en SQLite et en PostgreSQL).
- Produces, `base.py` : `@dataclass(frozen=True) Chemins(config: Path, processed: Path, sources: Path)` et
  `CHEMINS` (ceux de `commun`) ; `FICHIER = SORTIES / "observatoire_ncpa.gpkg"` ;
  `construire(fichier: Path = FICHIER, chemins: Chemins = CHEMINS) -> Path` ; `class ErreurBase(SystemExit)`.

Chaque table a `fid INTEGER PRIMARY KEY` (exigé par GeoPackage), une contrainte `UNIQUE` sur sa clé naturelle et ses
`FOREIGN KEY`. Exception : `communes`, écrite par `geopandas`, reçoit un index unique sur `code_insee`, et son lien vers
`territoires` n'est posé que dans PostgreSQL. Les tables sans géométrie sont inscrites dans `gpkg_contents` avec le type `attributes`.

| Table | Origine | Colonnes (hors `fid`) | Clé naturelle |
|---|---|---|---|
| `communes` | `communes_ncpa.csv` + `communes.geojson` | `code_insee`, `nom`, `code_epci`, `superficie_km2` REAL (CSV) ; `code_siren`, `code_postal`, `code_canton`, `code_arrondissement` (GeoJSON) ; `geom` MULTIPOLYGON | `code_insee` |
| `territoires` | les 38 communes et NCPA | `code_territoire`, `nom`, `type` (`commune` ou `epci`) | `code_territoire` |
| `themes` | `themes.csv` | celles du CSV | `id` |
| `sources` | `sources.csv` | celles du CSV | `code_source` |
| `indicateurs` | `indicateurs_def.csv` | celles du CSV, `decimales` INTEGER | `id` |
| `valeurs` | `indicateurs.csv` | `code_territoire`, `indicateur`, `annee` INTEGER, `valeur` REAL, `statut`, `date_collecte` | territoire, indicateur, année |
| `collectes` | `journal_sources.csv` | celles du CSV, `nb_lignes` INTEGER | `code_source` |
| `pcaet_actions` | `pcaet_actions.csv` | celles du CSV sauf `indicateurs` | `code` |
| `pcaet_actions_indicateurs` | colonne `indicateurs` éclatée sur la barre verticale | `code_action`, `indicateur` | les deux |
| `pcaet_fiches` | `pcaet_fiches.csv` | celles du CSV, `page` INTEGER | `code` |
| `pcaet_avancement` | `avancement_actions.csv` | celles du CSV | `code` |
| `pcaet_cibles` | `pcaet_cibles.csv` | celles du CSV, `annee_ref` et `annee` INTEGER, `valeur_ref`, `valeur`, `evolution` REAL | — |
| `pcaet_etat_initial` | `pcaet_etat_initial.csv` | celles du CSV, `annee` et `page_ees` INTEGER, `valeur` REAL | — |
| `pcaet_indicateurs_p92` | `pcaet_indicateurs_p92.csv` | celles du CSV | — |

Liens : `communes.code_insee`, `valeurs.code_territoire` → `territoires` ; `valeurs.indicateur`, `indicateurs.parent`,
`pcaet_actions_indicateurs.indicateur`, `pcaet_cibles.indicateur`, `pcaet_etat_initial.indicateur_lie` → `indicateurs` ;
`indicateurs.theme_id` → `themes` ; `indicateurs.code_source`, `collectes.code_source` → `sources` ;
`indicateurs.id_action_pcaet`, `pcaet_actions_indicateurs.code_action`, `pcaet_fiches.code`, `pcaet_avancement.code` →
`pcaet_actions`.

`v_valeurs` : `fid`, `code_territoire`, `territoire`, `type`, `indicateur`, `libelle`, `theme`, `annee`, `valeur`, `unite`,
`statut`, `producteur`, `licence`, `date_collecte`.

- [ ] **Étape 1 : Isoler les tests de la base.** `pytest.ini` avec `testpaths = tests` et les marqueurs `base` et
  `postgres`. Dans `maj-donnees.yml` et `publication.yml`, la commande devient
  `python -m pytest -q -m "not base and not postgres" tests/` ; `tests.yml` garde tous les tests. Un défaut de la base
  est ainsi arrêté à la pull request, jamais le jour d'une collecte.
- [ ] **Étape 2 : Jeu d'essai.** Dans `tests/test_base.py` (`pytestmark = pytest.mark.base`), fixture `depot(tmp_path) ->
  Chemins` : copie de `data/config/*.csv`, `communes.geojson`, `journal_sources.csv`, `avancement_actions.csv` ;
  `indicateurs.csv` réduit à `population` et `nitrates_rivieres_p90` ; un fichier `sources/internes/classeur.csv`
  contenant `SENTINELLE_INTERNE`.
- [ ] **Étape 3 : Écrire les tests**

```python
def test_valeurs_identiques_au_csv(depot, tmp_path):
    f = base.construire(tmp_path / "b.gpkg", depot)
    csv = commun.lire_csv(depot.processed / "indicateurs.csv")
    db = sqlite3.connect(f)
    lu = {(c, i, str(a)): v for c, i, a, v in db.execute(
        "SELECT code_territoire, indicateur, annee, valeur FROM valeurs")}
    assert lu == {(r.code_insee, r.indicateur, r.annee): (float(r.valeur) if r.valeur else None)
                  for r in csv.itertuples()}
    assert None in lu.values()                      # absence ≠ zéro
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []

def test_communes_et_territoires(depot, tmp_path):
    f = base.construire(tmp_path / "b.gpkg", depot)
    com = gpd.read_file(f, layer="communes")
    assert len(com) == 38 and com.crs.to_epsg() == 2154 and com.is_valid.all()
    n = sqlite3.connect(f).execute("SELECT type, count(*) FROM territoires GROUP BY type").fetchall()
    assert dict(n) == {"commune": 38, "epci": 1}

def test_vue_lisible(depot, tmp_path):
    v = pyogrio.read_dataframe(base.construire(tmp_path / "b.gpkg", depot), layer="v_valeurs")
    r = v[(v.code_territoire == "14009") & (v.indicateur == "population") & (v.annee == 2006)].iloc[0]
    assert (r.territoire, r.valeur, r.unite, r.licence) == ("Amfreville", 1187, "hab", "Licence Ouverte 2.0")

def test_actions_indicateurs_eclates(depot, tmp_path): ...
    # même ensemble de couples (code, indicateur) que la colonne éclatée du CSV ; aucun indicateur vide

def test_textes_difficiles(depot, tmp_path): ...
    # remarque d'une action remplacée par "L'été ; « 5 % »\nligne 2" : relue à l'identique

def test_aucune_chaine_vide(depot, tmp_path): ...
    # aucune colonne TEXT d'aucune table de TABLES ne contient ''

def test_rien_d_interne(depot, tmp_path):
    assert b"SENTINELLE_INTERNE" not in base.construire(tmp_path / "b.gpkg", depot).read_bytes()

def test_renvoi_inconnu_refuse(depot, tmp_path): ...
    # une valeur sur l'indicateur « inconnu » : ErreurBase citant valeurs et « inconnu » ; aucun fichier produit

def test_base_verrouillee(depot, tmp_path, monkeypatch): ...
    # base existante, os.replace lève PermissionError : ErreurBase contenant « ouverte dans un autre logiciel »,
    # ancien contenu intact, aucun fichier temporaire restant
```

- [ ] **Étape 4 : Vérifier l'échec.** `python -m pytest -q tests/test_base.py` → échec d'import de `base`.
- [ ] **Étape 5 : Écrire `base_schema.py`**, puis `construire()`. Construction dans un fichier temporaire du même dossier,
  `os.replace` à la fin, temporaire supprimé dans tous les cas. Les couches géographiques sont écrites d'abord par
  `geopandas`, les autres tables ensuite par `sqlite3`, suivies de `PRAGMA foreign_key_check` et `VACUUM`.
- [ ] **Étape 6 : Ligne de commande** `python scripts/base.py construire`, qui affiche tables, nombre de lignes et poids.
- [ ] **Étape 7 : Vérifier.** Tests verts ; sur les données réelles, 58 133 lignes dans `valeurs`.
- [ ] **Étape 8 : Commit** `Base consolidée : communes, référentiels et valeurs`.

### Tâche 2 : Couches cartographiques

**Files:** Modify : `scripts/base.py`, `tests/test_base.py`

**Interfaces:**
- Consumes : `construire()`, `Chemins`.
- Produces : `lire_couche(fichier: Path) -> tuple[gpd.GeoDataFrame, int]` (couche en EPSG:2154, nombre d'entités sans
  géométrie écartées). Une table `couche_<nom>` par fichier de `processed/couches/`, sans liste à tenir à jour.

- [ ] **Étape 1 : Écrire les tests**, avec deux couches ajoutées à `depot` : `points.geojson` (une propriété liste, une
  entité sans géométrie) et `surfaces.geojson` (un polygone en nœud papillon, propriété `nom`).

```python
def test_couche_liste_en_json(depot, tmp_path):
    g = gpd.read_file(base.construire(tmp_path / "b.gpkg", depot), layer="couche_points")
    assert json.loads(g.polluants.iloc[0]) == [["Air", "Méthane", 12.5]]

def test_couche_sans_geometrie_ecartee(depot, capsys): ...
    # lire_couche rend (1 entité, 1 écartée) ; construire affiche « points : 1 entité sans géométrie écartée »

def test_couche_invalide_reparee(depot): ...
    # géométrie valide, de type Polygon ou MultiPolygon, aire non nulle, EPSG:2154

def test_toutes_les_couches_presentes(depot, tmp_path): ...
    # tables couche_* == noms des fichiers *.geojson
```

- [ ] **Étape 2 : Vérifier l'échec**, puis écrire `lire_couche()`. Après `make_valid`, ne garder que les morceaux de la
  dimension d'origine : une surface réparée ne devient pas une collection avec des lignes.
- [ ] **Étape 3 : Vérifier** : tests verts ; sur les données réelles, 27 tables `couche_*` et 2 entités écartées dans
  `amenagements_cyclables`.
- [ ] **Étape 4 : Commit** `Base consolidée : couches cartographiques`.

### Tâche 3 : Dictionnaire, empreinte et contrôles

**Files:**
- Create : `data/config/dictionnaire_base.csv` (`table;colonne;description`)
- Modify : `scripts/base_schema.py`, `scripts/base.py`, `tests/test_base.py`, `.github/workflows/tests.yml`

**Interfaces:**
- Produces : table `dictionnaire` (`nom_table`, `colonne`, `type`, `description` ; colonne `NULL` pour décrire la table) ;
  table `version` (`date_construction`, `commit_git`, `version_schema` INTEGER, `empreinte`) ;
  `empreinte(fichier: Path) -> str` (SHA-256 hexadécimal) ;
  `verifier(fichier: Path = FICHIER, chemins: Chemins = CHEMINS) -> list[str]` (erreurs ; liste vide = bonne base).

Empreinte : contenu des tables trié par clé, sans `fid`, sans les colonnes `date_collecte`, sans les tables `collectes`
(ses remarques contiennent la date du jour), `version` et `dictionnaire`.

- [ ] **Étape 1 : Écrire les tests.** `depot` ajoute à sa copie du dictionnaire la description des couches d'essai
  `couche_points` et `couche_surfaces` et de leurs colonnes.

```python
def test_base_saine(depot, tmp_path):
    assert base.verifier(base.construire(tmp_path / "b.gpkg", depot), depot) == []

@pytest.mark.parametrize("sql, mot", [
    ("UPDATE valeurs SET valeur = valeur + 1 WHERE fid = 1", "valeurs"),
    ("UPDATE valeurs SET valeur = 0 WHERE valeur IS NULL", "valeurs"),
    ("DELETE FROM valeurs WHERE fid = 1", "valeurs"),
    ("DELETE FROM territoires WHERE type = 'epci'", "territoires"),
])
def test_base_alteree_refusee(depot, tmp_path, sql, mot): ...
    # au moins une erreur contenant `mot`

def test_colonne_non_decrite(depot, tmp_path): ...
    # propriété « nouveau_champ » ajoutée à points.geojson : construire réussit,
    # verifier rend une erreur citant couche_points.nouveau_champ

def test_empreinte_stable(depot, tmp_path): ...            # deux constructions → même empreinte
def test_empreinte_ignore_les_dates(depot, tmp_path): ...  # date_collecte et remarque du journal changées → identique
def test_empreinte_suit_les_valeurs(depot, tmp_path): ...  # une valeur changée → différente
```

- [ ] **Étape 2 : Vérifier l'échec**, puis écrire `empreinte()`, les deux tables et `verifier()`. Contrôles : égalité
  complète avec `indicateurs.csv` ; 38 communes et 39 territoires ; `PRAGMA integrity_check` et `foreign_key_check` ;
  géométries présentes, valides et en EPSG:2154 ; toute table et toute colonne décrite. `type` vient de
  `PRAGMA table_info`.
- [ ] **Étape 3 : Remplir le dictionnaire.** Une ligne par table et par colonne. Sources des descriptions : section
  « Organisation du dépôt » et tableau des représentations du README, `DEF_COUCHES` (`src/js/01-outils.js`), script
  d'origine de chaque couche. La table `couche_*` décrit une colonne commune à plusieurs couches ; une ligne au nom
  exact l'emporte. La description de chaque couche `couche_<nom>` dit « simplifiée et découpée à NCPA + 1 km : ne pas
  y calculer de surface ». Ne pas deviner le sens d'un champ : le lire dans le script.
- [ ] **Étape 4 : Commande `verifier`** : affiche les erreurs, code de sortie 1 s'il y en a. Dans `tests.yml`, après les
  contrôles de cohérence : `python scripts/base.py construire && python scripts/base.py verifier`.
- [ ] **Étape 5 : Vérifier** : tests verts, `verifier` sans erreur sur les données réelles.
- [ ] **Étape 6 : Commit** `Base consolidée : dictionnaire, empreinte et contrôles`.

### Tâche 4 : Versions datées sur GitHub

**Files:** Modify : `scripts/base.py`, `tests/test_base.py`, `.github/workflows/maj-donnees.yml`

**Interfaces:**
- Consumes : `verifier()`, `empreinte()`.
- Produces : `prochaine_version(jour: str, etiquettes: list[str]) -> str` ; `description(fichier: Path) -> str`
  (Markdown) ; `lire_empreinte(description: str) -> str | None` ;
  `publier(fichier: Path = FICHIER, chemins: Chemins = CHEMINS) -> str | None` (étiquette créée, `None` si inchangé).

- [ ] **Étape 1 : Écrire les tests** (`gh` simulé par `monkeypatch` de `base.gh(*args) -> str`)

```python
def test_prochaine_version():
    assert base.prochaine_version("2027-01-03", []) == "base-2027-01-03"
    assert base.prochaine_version("2027-01-03", ["base-2027-01-03"]) == "base-2027-01-03-2"
    assert base.prochaine_version("2027-01-03", ["base-2027-01-03", "base-2027-01-03-2"]) == "base-2027-01-03-3"

def test_description(depot, tmp_path): ...
    # lire_empreinte(description(f)) == empreinte(f) ; cite « ODbL », Geovelo et Atmo Normandie, et ORECAN
    # « à préciser » ; donne le nombre de lignes par table ; n'annonce aucune licence pour l'ensemble

def test_publier_inchange(depot, tmp_path, monkeypatch): ...  # même empreinte que la dernière : None, aucun « create »
def test_publier_change(depot, tmp_path, monkeypatch): ...    # « release create base-… » avec observatoire_ncpa.gpkg.zip
def test_publier_refuse_base_fausse(depot, tmp_path, monkeypatch): ...  # ErreurBase, aucun appel à gh
```

- [ ] **Étape 2 : Vérifier l'échec**, puis écrire les fonctions. Archive `observatoire_ncpa.gpkg.zip` contenant
  `observatoire_ncpa.gpkg` à sa racine. La dernière version est la plus récente dont l'étiquette commence par `base-`.
  Un échec de `gh` autre que « aucune version » arrête la publication.
- [ ] **Étape 3 : Workflow.** Après « Enregistrer si changement », une étape « Base consolidée » : `construire`, `verifier`,
  `publier`, avec `GH_TOKEN: ${{ github.token }}` et le commit courant comme cible. « Signaler les sources en échec »
  passe à `if: ${{ !cancelled() && steps.maj.outputs.echecs != '' && steps.maj.outputs.echecs != '0' }}`, pour que
  l'échec de la base ne masque pas celui d'une source.
- [ ] **Étape 4 : Vérifier** : tests verts, syntaxe YAML relue par `yaml.safe_load`. Ne pas créer de version depuis le
  poste.
- [ ] **Étape 5 : Commit** `Base consolidée : versions datées`.

### Tâche 5 : PostgreSQL

**Files:**
- Create : `scripts/vers_postgres.py`, `scripts/requirements-postgres.txt` (`psycopg[binary]>=3.2,<4`),
  `tests/test_vers_postgres.py`
- Modify : `.github/workflows/tests.yml`

**Interfaces:**
- Consumes : `CLES`, `ETRANGERES`, `VUE_VALEURS` ; un GeoPackage produit par `construire()`.
- Produces : `trouver_ogr2ogr() -> tuple[Path, dict[str, str]]` (programme et variables d'environnement) ;
  `ecrire_sql(gpkg: Path, sortie: Path) -> Path` ; `charger(sql: Path) -> None`.
- Commandes : `python scripts/vers_postgres.py --sql observatoire.sql` ; sans `--sql`, connexion par les variables `PG…`
  ou `PGSERVICE`.

Un seul mécanisme : le fichier SQL est complet et tient dans **une transaction** ; `charger()` ne fait que l'exécuter.
Ordre du fichier : extension `postgis` et schéma `observatoire` s'ils manquent ; suppression de `v_valeurs` puis de toutes
les tables du schéma en **une** commande `DROP TABLE a, b, …` **sans `CASCADE`** ; tables et lignes ; clés, liens et index
sur les clés étrangères ; vue. `ogr2ogr` : format `PGDUMP`, options `SCHEMA=observatoire`, `CREATE_SCHEMA=NO`,
`DROP_TABLE=NO`, `LAUNDER=NO`, `GEOMETRY_NAME=geom`, `--config PG_USE_COPY NO` (des `INSERT`, exécutables par tout outil).
Ses propres lignes `BEGIN;` et `COMMIT;` sont retirées.

- [ ] **Étape 1 : Écrire les tests**

```python
def test_sql_autonome(sql):          # sans serveur ; ignoré si ogr2ogr est absent
    t = sql.read_text(encoding="utf-8")
    assert t.count("\nBEGIN;") == 1 and t.count("\nCOMMIT;") == 1
    assert "CASCADE" not in t and "COPY " not in t
    assert t.count("FOREIGN KEY") == len(base_schema.ETRANGERES)

@pytest.mark.postgres                # ignorés si PGHOST n'est pas défini
def test_chargement_deux_fois(sql, pg): ...
    # charger() deux fois : mêmes nombres de lignes que le GeoPackage, NULL conservés, texte difficile de la tâche 1
    # identique, ST_SRID(geom) = 2154, v_valeurs lisible

@pytest.mark.postgres
def test_vue_exterieure_protegee(sql, pg): ...
    # vue public.ma_vue sur observatoire.valeurs : charger() lève SystemExit citant ma_vue ;
    # la vue et les données d'avant sont toujours là
```

- [ ] **Étape 2 : Vérifier l'échec**, puis écrire le script. `trouver_ogr2ogr` cherche dans le PATH, puis dans
  `C:/Program Files/QGIS */bin` (version la plus récente, comparée en nombres) en fixant `PROJ_LIB` et `GDAL_DATA` ;
  sinon, message disant d'installer QGIS ou GDAL. Une erreur de connexion n'affiche jamais la chaîne de connexion.
- [ ] **Étape 3 : `tests.yml`**, second job `postgres` : service `postgis/postgis:16-3.4`, paquet `gdal-bin`,
  `requirements-postgres.txt`, mot de passe jetable propre au job, `pytest -q tests/test_vers_postgres.py`.
- [ ] **Étape 4 : Vérifier** `test_sql_autonome` sur le poste. Les tests `postgres` demandent Docker Desktop, arrêté le
  28 décembre : proposer au responsable de le démarrer ; à défaut, ils sont vérifiés par la pull request, et le compte
  rendu le dit.
- [ ] **Étape 5 : Commit** `Base consolidée : chargement dans PostgreSQL`.

### Tâche 6 : Documentation et essai réel

**Files:** Modify : `README.md`, `ROADMAP.md`

- [ ] **Étape 1 : README**, section « Base de données consolidée » : contenu, lien
  `https://github.com/ncpa-dechets/observatoire-environnemental/releases/latest/download/observatoire_ncpa.gpkg.zip`,
  ouverture dans QGIS, un exemple de requête sur `v_valeurs`, construction sur un poste, chargement PostgreSQL, licences,
  schéma `observatoire` réservé (toute table ajoutée à la main y est supprimée au rechargement). Compléter « Organisation
  du dépôt » et « Publication ». Dire que le lien fonctionne à partir de la première version publiée.
- [ ] **Étape 2 : ROADMAP** : ajouter « Base consolidée » avec le lot 1 coché et les étapes a à e du lot 2 à faire.
- [ ] **Étape 3 : Essai réel** : construire, vérifier, ouvrir dans QGIS `communes`, `couche_zones_humides` et `v_valeurs`,
  joindre `communes` à `v_valeurs` (`population`, dernière année) et contrôler trois communes avec le site.
- [ ] **Étape 4 : Contrôle d'ensemble** : tous les fichiers de tests en parallèle, `check_data.py`, `build_site.py`,
  `node --test tests/site.test.cjs` ; `git diff main --stat` ne montre ni `src/`, ni `data/processed`.
- [ ] **Étape 5 : Commit** `Base consolidée : documentation`.

Après fusion dans `main`, avec l'accord du responsable : lancer « Mise à jour des données » à la main pour publier la
première version, puis vérifier le lien de téléchargement.
