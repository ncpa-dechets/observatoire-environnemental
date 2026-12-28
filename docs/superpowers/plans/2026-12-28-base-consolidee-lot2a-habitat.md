# Base consolidée, lot 2a (habitat) — plan de mise en œuvre

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** ajouter à `observatoire_ncpa.gpkg` les DPE un par un et les bâtiments de logements, avec le mécanisme commun
(écriture, reprise, retard, recalcul) que les étapes b à e du lot 2 réutiliseront.

**Architecture :** les scripts 14 et 25 écrivent leur détail dans `data/detail/` (ignoré par Git) par
`detail.ecrire_detail()`. `base.py construire` l'ajoute à la base, `verifier` en recalcule les indicateurs publiés.
Sur GitHub, `base.py reprendre` remet au départ le détail de la dernière version publiée.

**Tech Stack :** celui du lot 1, sans dépendance nouvelle.

**Spec :** `docs/superpowers/specs/2026-12-28-base-consolidee-design.md`, sections 3, 4 et 6.

## Global Constraints

- Celles du lot 1 : site inchangé, noms en français sans accent, EPSG:2154, absence = `NULL`, base publique,
  `data/sources/internes/` jamais lu, aucun mot de passe, aucune version GitHub créée depuis le poste.
- DPE : position conservée, **aucun champ d'adresse demandé à l'ADEME ni écrit** (ni rue, ni numéro, ni identifiant BAN).
- Un défaut de la base ne bloque ni la collecte ni la publication du site : les nouveaux tests sont écartés de ces deux
  workflows, comme `test_base.py`.
- `data/processed` n'est pas modifié dans les commits : la première collecte sur GitHub remplira le détail.

## Mesures (28 décembre 2026, données réelles)

- **DPE** : 10 166 (10 135 publiés le 4 décembre), numéro unique, 17 s de lecture. Regroupés par commune et étiquette, ils
  redonnent exactement l'agrégat de l'ADEME utilisé aujourd'hui.
- **Position des DPE** : toutes renseignées, mais 2 636 (26 %) sont approchées (« adresse non géocodée ») ; 4 tombent hors de
  leur commune. Le rattachement reste donc le code INSEE de la source, et la qualité du géocodage est conservée.
- **Bâtiments** : 15 694, 27 245 logements, soit les chiffres déjà publiés. Lecture en 75 s, déjà faite par le script 25.
- **Poids ajouté** : 5,6 Mo, 1,2 Mo compressé (base du lot 1 : 2,1 Mo compressé ; seuil d'alerte : 200 Mo).
- `gh` n'est pas installé sur le poste.

## Écarts proposés par rapport à la conception

1. **Zones de bruit dans les bâtiments.** Avec le seul nombre de logements, aucun indicateur publié ne peut être
   recalculé par commune. Deux colonnes oui/non (`bruit_lden55`, `bruit_depassement`) permettent d'en recalculer trois.
2. **Déclaration dans `base_schema.py`**, avec les autres tables, au lieu d'un `tables_detail.csv` : colonnes, clé, source
   et géométrie restent décrites une seule fois. Les descriptions vont dans `dictionnaire_base.csv`.
3. **Module `scripts/detail.py`** au lieu de `commun.py`, que tous les scripts de collecte importent.
4. **`reprendre --fichier <archive>`** pour un poste sans `gh` : lit la version téléchargée par le lien du README.

À savoir : le numéro de DPE, prévu par la conception et utile comme clé, permet de retrouver la fiche complète, adresse
comprise, sur le site de l'ADEME, où elle est déjà publique.

## Tables

Toutes : `code_insee`, `code_source`, `date_collecte` (texte ISO), géométrie `POINT`. Liens vers `communes` et `sources`,
posés dans PostgreSQL seulement (comme `communes` au lot 1).

| `detail_dpe` (clé `numero_dpe`, source `ademe_dpe`) | Champ ADEME |
|---|---|
| `numero_dpe`, `date_etablissement` | `numero_dpe`, `date_etablissement_dpe` |
| `etiquette_dpe`, `etiquette_ges` | mêmes noms |
| `type_logement`, `methode`, `periode_construction` | `type_batiment`, `methode_application_dpe`, `periode_construction` |
| `surface_m2` | `surface_habitable_logement` |
| `conso_ep_m2`, `conso_ef_m2`, `ges_m2` | `conso_5_usages_par_m2_ep`, `conso_5_usages_par_m2_ef`, `emission_ges_5_usages_par_m2` |
| `energie_chauffage`, `energie_ecs` | `type_energie_principale_chauffage`, `type_energie_principale_ecs` |
| `statut_geocodage`, `score_geocodage` | `statut_geocodage`, `score_ban` |

`detail_batiments_logements` (clé `cleabs`, source `cbs_bruit`) : `cleabs`, `nb_logements` entier, `bruit_lden55` et
`bruit_depassement` booléens, point intérieur arrondi au centimètre.

## Review Focus

1. **DPE sans position** (vu le 6 décembre) : gardé et compté, géométrie `NULL`, base conforme. → tâches 1 et 3.
2. **`reprendre` sur un poste dont le détail est plus récent** : il n'est pas écrasé. → tâche 4.
3. **Version publiée avant l'ajout d'une colonne** : table laissée de côté avec un message, puis recollectée. → tâche 4.
4. **Lecture ADEME incomplète, numéro en double ou étiquette inconnue** : le script s'arrête, valeurs et détail
   précédents restent. → tâches 2 et 5.
5. **DPE collectés depuis la console d'un poste** (valeurs envoyées, pas le détail) : jamais de base publiée où les deux
   se contredisent ; rattrapage à la collecte suivante. → tâches 3 et 5.

---

### Task 1: Écrire et relire une table de détail

**Files:** Create `scripts/detail.py`, `tests/test_detail.py` (marqueur `base`). Modify `scripts/base_schema.py`,
`.gitignore` (`data/detail/`), `maj-donnees.yml` et `publication.yml` (`--ignore=tests/test_detail.py`).

**Interfaces — Produces:**
- `base_schema.py` : `B = "BOOLEAN"` ; `class TableDetail(NamedTuple): source: str; geometrie: str; colonnes: dict[str, str]` ;
  `DETAIL: dict[str, TableDetail]` ; entrées correspondantes dans `CLES` et `ETRANGERES`.
- `detail.py` : `DOSSIER = RACINE / "data" / "detail"` ;
  `ecrire_detail(table: str, lignes: GeoDataFrame, dossier: Path = DOSSIER) -> Path` (ajoute `code_source` et
  `date_collecte`, écrit `<table>.gpkg` à côté puis renomme) ;
  `lire_detail(table: str, dossier: Path = DOSSIER) -> GeoDataFrame | None` (types du schéma ; `None` si absente ou d'un
  autre schéma) ; `date_detail(table: str, dossier: Path = DOSSIER) -> str | None` ;
  `tables_de(sources: list[str]) -> list[str]`.

- [ ] **Étape 1 : Tests.** `test_aller_retour` (types, `NULL` et point absent identiques après relecture) ;
  `test_refus` paramétré, `SystemExit` dont le message contient le mot : table non déclarée, clé en double, clé vide, code hors
  des 38 communes, colonne absente, colonne en trop (`adresse_ban`), projection autre que 2154 ;
  `test_ecriture_interrompue` (`to_file` en erreur : ancien fichier intact, aucun reste) ; `test_date_detail`.
- [ ] **Étape 2 : Échec constaté**, puis écriture. `geopandas` importé dans les fonctions, pour ne pas ralentir `maj.py`.
- [ ] **Étape 3 : Tests verts, commit** `Détail habitat : écriture des tables de détail`.

### Task 2: Scripts 14 et 25

**Files:** Modify `scripts/14_dpe_ademe.py`, `scripts/25_bruit.py` ; Test `tests/test_detail.py`.

**Interfaces — Produces:** script 14 : `lire_dpe() -> GeoDataFrame` (colonnes du tableau ci-dessus) et
`indicateurs(d: DataFrame, annee: int) -> list[dict]` ; script 25 : `detail_batiments(bat: GeoDataFrame) -> GeoDataFrame`.
`logements_bdtopo()` garde sa signature, le script 28 l'utilise.

- [ ] **Étape 1 : Tests**, `get_json` simulé en deux pages : toutes les lignes lues ; `test_aucune_adresse` (aucun des champs
  demandés dans `select` ne contient `adresse`, `voie`, `rue` ni `identifiant_ban`) ; total différent de celui annoncé →
  arrêt ; étiquette `H` → arrêt ; coordonnées absentes → géométrie `None`. `indicateurs()` : commune sans DPE → nombre 0,
  part `None` ; 3 DPE dont 1 G → part 33,333.
- [ ] **Étape 2 : Échec constaté**, puis écriture. Ordre dans `main()` : indicateurs, détail, puis journal.
- [ ] **Étape 3 : Essai réel** des deux scripts en parallèle : `logements_bruit_*` inchangés, `nb_dpe_logements` égal à
  l'agrégat ADEME du jour. Remettre ensuite `data/processed` dans l'état du dépôt, garder `data/detail/` pour la tâche 3.
- [ ] **Étape 4 : Commit** `Détail habitat : DPE et bâtiments`.

### Task 3: Base, dictionnaire, contrôles et PostgreSQL

**Files:** Modify `scripts/base.py`, `scripts/base_schema.py`, `scripts/vers_postgres.py`, `data/config/dictionnaire_base.csv`,
`tests/test_base.py`, `tests/test_vers_postgres.py`.

**Interfaces — Produces:** `Chemins.detail: Path` ; colonne `version.tables_en_attente` (noms séparés par `|`) ;
`RECALCULS: list[tuple[str, str, str, float | None]]` = table, indicateur, expression SQL d'agrégat, valeur d'une commune
sans ligne ; `ecarts_recalcul(db) -> list[str]` ; `avertissements(db) -> list[str]`.

| Indicateur | Expression | Sans ligne |
|---|---|---|
| `nb_dpe_logements` | `count(*)` | 0 |
| `part_dpe_fg` | `100.0 * sum(etiquette_dpe IN ('F', 'G')) / count(*)` | `None` |
| `logements_bruit_lden55` | `sum(nb_logements * bruit_lden55)` | 0 |
| `logements_bruit_depassement` | `sum(nb_logements * bruit_depassement)` | 0 |
| `part_logements_bruit_lden55` | `100.0 * sum(nb_logements * bruit_lden55) / sum(nb_logements)` | `None` |

Comparaison sur la dernière année publiée, 38 communes et NCPA (agrégat sans regroupement), à la moitié du dernier chiffre
écrit près (`decimales` + 2).

- [ ] **Étape 1 : Tests.** `creer_depot` reçoit un petit détail cohérent avec ses indicateurs. Base saine, DPE sans position
  compris ; un DPE supprimé, une étiquette changée ou une zone de bruit inversée → erreur qui nomme l'indicateur ; détail d'une
  autre date que le journal → erreur qui donne les deux dates ; code commune inconnu → erreur ; détail absent → base
  conforme, avertissement, table notée dans `tables_en_attente` ; empreinte insensible à `date_collecte`, sensible à une
  étiquette. PostgreSQL : clés, liens et index des tables présentes ; fichier SQL valable sans détail ; booléens et points
  `NULL` relus à l'identique.
- [ ] **Étape 2 : Échec constaté**, puis écriture. Dictionnaire : une ligne par colonne, `detail_*` pour les trois
  communes à toutes. La description de `detail_dpe` dit : échantillon, un logement peut y figurer deux fois, 26 % de positions
  approchées.
- [ ] **Étape 3 : Vérifier** sur les données réelles de la tâche 2, puis les tests `postgres` sur un serveur jetable (autre
  port que 5432), deux chargements de suite.
- [ ] **Étape 4 : Commit** `Détail habitat : tables, contrôles et PostgreSQL`.

### Task 4: Reprise et publication

**Files:** Modify `scripts/base.py`, `.github/workflows/maj-donnees.yml` ; Test `tests/test_base.py`.

**Interfaces — Produces:** `reprendre(archive: Path | None = None, chemins: Chemins = CHEMINS) -> str | None` (étiquette
reprise, `None` si aucune version n'existe) ; `tables_publiees(texte: str) -> set[str]`, lue dans le tableau « Contenu »
de la description.

- [ ] **Étape 1 : Tests** (`gh` simulé) : détail remis à l'identique, même empreinte après reconstruction ; détail local plus
  récent gardé ; aucune version → `None`, sans erreur ; téléchargement en échec → `ErreurBase` ; version sans la table, ou
  avec une colonne en moins → table laissée de côté, message ; `--fichier` sans appel à `gh`. `publier` : table de détail
  présente dans la version précédente et absente ici → refus qui la nomme ; table nouvelle en attente → publication.
- [ ] **Étape 2 : Échec constaté**, puis écriture.
- [ ] **Étape 3 : Workflow.** Avant la collecte, étape `reprise` (`continue-on-error: true`, 5 minutes au plus). La base n'est
  construite et publiée que si `steps.reprise.outcome == 'success'`. Dernière étape : si la reprise a échoué, le job finit
  en échec avec un message. Relire le YAML par `yaml.safe_load`.
- [ ] **Étape 4 : Commit** `Détail habitat : reprise de la version précédente`.

### Task 5: Retard et panne dans `maj.py`

**Files:** Modify `scripts/maj.py` ; Test `tests/test_detail.py`.

- [ ] **Étape 1 : Tests.** Avec `CI`, `dpe` et `bruit` sont « à faire » si leur détail manque ou est plus ancien que leur
  ligne du journal, et à jour sinon ; sans `CI`, le détail ne change rien. Script en échec après avoir écrit son détail :
  l'ancien fichier revient, ou disparaît s'il n'existait pas ; le détail des autres scripts n'est pas touché.
- [ ] **Étape 2 : Échec constaté**, puis écriture dans `etats()`, `sauvegarder()` et `restaurer()`.
- [ ] **Étape 3 : Tests verts, commit** `Détail habitat : retard et panne d'une source`.

### Task 6: Documentation et contrôle d'ensemble

**Files:** Modify `README.md`, `ROADMAP.md`, la conception (les quatre écarts retenus).

- [ ] **Étape 1 : README** : les deux tables et leurs limites, un exemple SQL (part de F et G par énergie de chauffage),
  `reprendre` et `--fichier`, `data/detail/`. **ROADMAP** : lot 2, étape a cochée, b à e à faire.
- [ ] **Étape 2 : Contrôle** : tous les fichiers de tests en parallèle, `check_data.py`, `build_site.py`, tests du site,
  `construire` et `verifier` avec puis sans détail, poids mesuré, `git status` sans fichier inattendu.
- [ ] **Étape 3 : Commit** `Détail habitat : documentation`. Ni envoi ni fusion sans accord.
