# Données internes — plan de mise en œuvre

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** un classeur Excel commun, généré depuis le projet, où les chargés de mission saisissent l'avancement des
97 actions et les chiffres internes ; un script de collecte qui n'en importe que les lignes validées ; le site qui les
affiche.

**Architecture :** `scripts/donnees_internes.py` porte le gabarit (colonnes, listes, lecture, génération, CLI
`generer`). `scripts/34_donnees_internes.py` est un script de collecte comme les autres (déclaré dans `collecte.csv`,
dépôt à la main comme ORECAN) : il lit le classeur déposé dans `data/sources/internes/` (non versionné), contrôle,
écrit les valeurs par `ecrire_indicateurs(…, "ncpa_interne")` et l'avancement dans `data/processed/avancement_actions.csv`.
`build_site.py` et `src/js/08-pcaet.js` affichent le tout.

**Tech Stack :** Python 3.12, pandas, openpyxl (déjà dans `requirements.txt`), pytest ; JS sans dépendance, tests
`node --test`.

**Spec :** `docs/superpowers/specs/2026-12-10-donnees-internes-design.md`

## Global Constraints

- Tout fichier versionné est public (GitHub Pages) : ni ligne non validée, ni colonne « Renseigné par » dans un fichier
  versionné ou sur le site.
- `data/sources/internes/` est ajouté au `.gitignore` ; le classeur généré va dans `sorties/` (déjà ignoré).
- Code source des indicateurs internes : `ncpa_interne`. Préfixe des identifiants : `int_`.
- Statuts d'avancement, dans cet ordre : `Pas commencée`, `En cours`, `Réalisée`, `Abandonnée`, `Reportée`.
- Libellé de la commune « tout le territoire » : `NCPA (tout le territoire)` → code `SIREN_NCPA` (`200065563`).
- Une ligne est validée si sa colonne « Validé » vaut `oui` (casse et espaces ignorés).
- Statut de valeur `estimée` si « Estimation ? » vaut `oui` ; `partiel` pour une somme NCPA calculée sur moins de 38
  communes.
- Tolérance NCPA ≠ somme des communes : 2 % (`check_data.TOLERANCE`).
- Séparateur `;`, UTF-8, fin de ligne `\n` pour tout CSV écrit (`SEP`, `lineterminator="\n"`).
- Classeur absent : `34_donnees_internes.py` sort avec le code 0 sans rien modifier (workflow GitHub).
- Version du gabarit : `GABARIT = "1"` ; l'import refuse un classeur dont la feuille « Méta » porte une autre version.
- Textes à l'écran, messages, noms de colonnes : en français, comme le reste du projet.

## Review Focus

1. **Classeur retouché à la main** (colonne déplacée, ligne d'en-tête renommée, feuille renommée par Excel en ligne) :
   l'import lit les colonnes par leur en-tête, pas par leur position, et dit laquelle manque. → test
   `test_import_colonnes_deplacees` (tâche 3).
2. **Valeurs saisies « à la française »** : `1 250,5`, `12 %`, cellule texte au lieu de nombre, date saisie en texte
   `15/03/2026` : lues correctement ou refusées avec le numéro de ligne, jamais converties en silence en autre chose.
   → test `test_import_nombres_francais` (tâche 3).
3. **Ligne recopiée** pour une autre année avec l'année non changée → doublon validé : bloquant, avec les deux numéros
   de ligne. → test `test_import_doublon_bloquant` (tâche 3).
4. **Lignes vides en fin de feuille, filtres actifs, lignes masquées** laissés par le partage : les lignes vides sont
   ignorées sans bruit, les lignes masquées sont lues. → test `test_import_lignes_vides_et_masquees` (tâche 3).
5. **Ré-import du même classeur** : aucune modification (`maj.py` rapporte « inchangé »). → test
   `test_import_idempotent` (tâche 3).

---

### Tâche 1 : Tri des indicateurs internes et déclaration de la source

Livrable : les indicateurs internes déclarés dans `indicateurs_def.csv`, la source déclarée, les contrôles passent.
**Point d'arrêt : la liste triée est montrée au responsable et validée avant l'étape 4.**

**Files:**
- Create : `docs/superpowers/specs/2026-12-10-tri-indicateurs-internes.md` (liste retenus / écartés / renvoyés vers
  « Avancement », avec la raison)
- Modify : `data/config/indicateurs_def.csv` (lignes `int_*`), `data/config/sources.csv` (ligne `ncpa_interne`),
  `data/config/pcaet_indicateurs_p92.csv` (colonne `indicateur_lie` des 17 lignes `I`),
  `data/processed/journal_sources.csv` (ligne `ncpa_interne`), `scripts/check_data.py`
- Test : `tests/test_check_data.py`, `tests/test_donnees_internes.py` (création)

**Interfaces:**
- Produces : indicateurs `int_*` avec `code_source = ncpa_interne`, `agregation` ∈ {`territoire`, `somme`},
  `representation` cohérente avec `representation_attendue()` (`territoire` → `cercles` comme les indicateurs ORECAN ;
  `somme` → `cercles`), `id_action_pcaet` renseigné quand l'indicateur vient d'une fiche.

- [ ] **Étape 1 : Établir la liste.** Partir des `indicateurs_suivi` de `pcaet_fiches.csv` pour les actions dont
  `dispo` ≠ `O` dans `pcaet_actions.csv`, et des 17 lignes `I` de `pcaet_indicateurs_p92.csv`. Pour chacune : retenue
  (id `int_…`, libellé, unité, agrégation, action, thème), écartée (doublon, déjà couverte par un indicateur existant
  — citer son id), ou renvoyée vers « Avancement » (pas un nombre : réalisation, oui/non). Écrire le fichier de tri.
- [ ] **Étape 2 : Montrer la liste au responsable** (nombre de retenus par axe, écartés et pourquoi) et attendre son
  accord. Reporter ses corrections dans le fichier de tri.
- [ ] **Étape 3 : Écrire les tests qui échouent.**

```python
# tests/test_donnees_internes.py
def test_p92_internes_relies():
    p92 = lire_csv(CONFIG / "pcaet_indicateurs_p92.csv")
    defs = definitions()
    for r in p92[p92.dispo == "I"].itertuples():
        ids = [i for i in r.indicateur_lie.split("|") if i]
        assert ids, r.libelle
        assert all(defs.loc[i, "code_source"] == "ncpa_interne" for i in ids)

def test_indicateurs_internes_declares():
    defs = definitions()
    internes = defs[defs.code_source == "ncpa_interne"]
    assert len(internes) >= 17
    assert internes.index.str.startswith("int_").all()
    assert set(internes.agregation) <= {"territoire", "somme"}
```

```python
# tests/test_check_data.py
def test_internes_sans_valeur_sans_alerte(controle):
    code, texte = controle()
    assert code == 0
    assert not re.search(r"déclarés sans valeur : \[[^\]]*'int_", texte)
    assert re.search(r"indicateurs internes sans valeur validée : \d+", texte)
```

- [ ] **Étape 4 : Lancer** `python -m pytest tests/test_donnees_internes.py tests/test_check_data.py -q` → échecs
  attendus (ids absents).
- [ ] **Étape 5 : Déclarer.** Lignes `int_*` dans `indicateurs_def.csv` ; `sources.csv` :
  `ncpa_interne;NCPA, données internes déclaratives;Classeur de suivi du PCAET rempli par les services de NCPA, lignes validées;Classeur déposé à la main (data/sources/internes, non versionné);;Données internes NCPA;annuel` ;
  `indicateur_lie` des 17 lignes `I` ; dans `journal_sources.csv` :
  `ncpa_interne;2026-12-10;aucune saisie validée;0;;classeur non encore déposé`. Dans `check_data.py` : unités
  nouvelles ajoutées à `UNITES` (`L`, `dB`, et celles du tri) ; l'alerte « indicateurs déclarés sans valeur »
  ignore les `ncpa_interne` et affiche à la place une ligne `indicateurs internes sans valeur validée : <n>`.
- [ ] **Étape 6 : Lancer** les tests de l'étape 4, puis `python scripts/check_data.py` → 0 erreur ;
  `python scripts/build_site.py` et `node --test tests/site.test.cjs` → verts (aucun `int_*` n'a de valeur, donc rien
  ne change sur le site).
- [ ] **Étape 7 : Commit** `Données internes : tri et déclaration des indicateurs`.

### Tâche 2 : Génération du classeur

**Files:**
- Create : `scripts/donnees_internes.py`
- Test : `tests/test_donnees_internes.py`

**Interfaces:**
- Consumes : indicateurs `ncpa_interne` (tâche 1), `pcaet_actions.csv`, `pcaet_fiches.csv`, `communes()`.
- Produces :
  - constantes `GABARIT = "1"`, `AVANCEMENTS: list[str]`, `COMMUNE_NCPA = "NCPA (tout le territoire)"`,
    `COLS_AVANCEMENT: list[str]`, `COLS_CHIFFRES: list[str]` (en-têtes exacts de la spec, sections « Avancement » et
    « Chiffres »), `FEUILLES = {"mode": "Mode d'emploi", "av": "Avancement", "ch": "Chiffres", "listes": "Listes", "meta": "Méta"}` ;
  - `lignes_actions() -> pd.DataFrame` colonnes `Code, Axe, Action, Porteur (cahier 4)` (97 lignes, ordre du cahier 4) ;
  - `indicateurs_internes() -> pd.DataFrame` index id, colonnes `libelle, unite, id_action_pcaet, agregation` ;
  - `generer(destination: Path, annee: int, avancement: pd.DataFrame | None = None, chiffres: pd.DataFrame | None = None) -> Path`
    — `avancement` / `chiffres` : lignes déjà saisies à recopier (mêmes colonnes que les feuilles), utilisées par la
    tâche 4 ;
  - CLI : `python scripts/donnees_internes.py generer [--annee N]` → `sorties/donnees_internes_<AAAA-MM-JJ>.xlsx`,
    `--annee` par défaut année en cours − 1.

- [ ] **Étape 1 : Tests qui échouent.**

```python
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
    ids = [r[3] for r in wb["Chiffres"].iter_rows(min_row=2, values_only=True)]
    assert sorted(ids) == sorted(donnees_internes.indicateurs_internes().index)
    assert {r[5] for r in wb["Chiffres"].iter_rows(min_row=2, values_only=True)} == {2025}

def test_generer_listes_deroulantes(tmp_path):
    ws = openpyxl.load_workbook(donnees_internes.generer(tmp_path / "c.xlsx", 2025))["Avancement"]
    formules = {dv.formula1 for dv in ws.data_validations.dataValidation}
    assert any("Listes" in f for f in formules)          # Avancement, Service, Validé

def test_generer_meta(tmp_path):
    ws = openpyxl.load_workbook(donnees_internes.generer(tmp_path / "c.xlsx", 2025))["Méta"]
    meta = {r[0]: r[1] for r in ws.iter_rows(values_only=True)}
    assert meta["gabarit"] == "1" and meta["annee_campagne"] == 2025 and meta["genere_le"]
```

- [ ] **Étape 2 : Lancer** `python -m pytest tests/test_donnees_internes.py -q -k generer` → échec (module absent).
- [ ] **Étape 3 : Implémenter** avec openpyxl. Mise en forme (spec § 1) : colonnes générées en gris `#EEEEEE`,
  colonnes du valideur en `#FFF2CC`, en-tête gras, volets figés (`B2` dans « Avancement », `E2` dans « Chiffres »),
  retour à la ligne sur libellés et commentaires, filtre automatique sur l'en-tête. Listes déroulantes : avancement,
  validé (`oui`, `non`), estimation (`oui`, `non`), service (liste ouverte : `showErrorMessage=False`), commune
  (`NCPA (tout le territoire)` seule pour une ligne `territoire`, + les 38 noms pour une ligne `somme`). Année : entier
  2005–année en cours ; valeur : décimal. « Mode d'emploi » : une feuille de texte (à quoi ça sert, filtrer son service,
  cellules blanches à remplir, grises à ne pas toucher, dupliquer une ligne pour une autre année ou commune, qui
  contacter). Pas de protection de feuille.
- [ ] **Étape 4 : Lancer** les tests → verts. Ouvrir le fichier produit par la CLI dans Excel et vérifier listes,
  volets, couleurs (vérification manuelle, signaler le résultat).
- [ ] **Étape 5 : Commit** `Données internes : génération du classeur`.

### Tâche 3 : Import des lignes validées

**Files:**
- Create : `scripts/34_donnees_internes.py`, `data/processed/avancement_actions.csv` (en-tête seul)
- Modify : `scripts/donnees_internes.py` (lecture), `.gitignore`, `data/config/collecte.csv`, `scripts/maj.py:52`
- Test : `tests/test_donnees_internes.py`

**Interfaces:**
- Consumes : tâche 2 (`COLS_*`, `FEUILLES`, `GABARIT`, `generer`), `ecrire_indicateurs`, `journal`, `lignes_conservees`.
- Produces :
  - `donnees_internes.lire_classeur(chemin: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict]` — (avancement,
    chiffres, méta) ; colonnes repérées par leur en-tête ; colonne `ligne` = numéro de ligne Excel ; lignes vides
    écartées ; `SystemExit` si une feuille ou une colonne manque, ou si le gabarit diffère ;
  - `AVANCEMENT_CSV = PROCESSED / "avancement_actions.csv"`, colonnes
    `code;avancement;commentaire;mis_a_jour;service;date_validation` (`mis_a_jour` en `AAAA-MM-JJ`,
    `date_validation` = date de l'import) ;
  - dans `34_donnees_internes.py` : `DOSSIER = SOURCES / "internes"` ; `choisir_classeur() -> Path | None` ;
    `@dataclass Rapport(bloquants: list[str], ignorees: list[str], alertes: list[str], en_attente: int)` ;
    `controler(av, ch) -> Rapport` ; `lignes_valeurs(ch) -> list[dict]` (format `ecrire_indicateurs`) ;
    `lignes_avancement(av) -> pd.DataFrame` ; `main() -> int`.

- [ ] **Étape 1 : Tests qui échouent.** Fixture `classeur(tmp_path, monkeypatch)` : génère un classeur, permet de
  remplir des cellules par (feuille, ligne, en-tête), redirige `PROCESSED` et `SOURCES` vers `tmp_path` avec une copie
  de `indicateurs.csv` et `journal_sources.csv`. Tests :
  - `test_import_seulement_valide` : 2 lignes Chiffres saisies dont 1 `Validé = oui` → 1 ligne `ncpa_interne` dans
    `indicateurs.csv`, `Rapport.en_attente == 1` ;
  - `test_import_avancement_sans_nom` : une action validée → `avancement_actions.csv` a 1 ligne, aucune colonne
    « Renseigné par », aucun nom saisi présent dans le fichier ;
  - `test_import_estimation` : « Estimation ? » = `oui` → statut `estimée` ;
  - `test_import_somme_partielle` : indicateur `somme`, 2 communes saisies (3 et 4), pas de NCPA → ligne NCPA 7 au
    statut `partiel` ;
  - `test_import_somme_incoherente_bloquante` : NCPA 10, communes 3 et 4 → `bloquants` non vide, `indicateurs.csv`
    inchangé, code de sortie ≠ 0 ;
  - `test_import_commune_sur_territoire_bloquante` ;
  - `test_import_identifiant_inconnu_bloquant`, `test_import_code_action_inconnu_bloquant` ;
  - `test_import_sans_identifiant_par_libelle` : identifiant vide, libellé exact → importée ; libellé inconnu →
    `ignorees` ;
  - `test_import_facteur_10_alerte` : 2024 = 10, 2025 = 200 → importée, `alertes` non vide ;
  - `test_import_classeur_absent` : dossier vide → code 0, `indicateurs.csv` et journal identiques octet pour octet ;
  - `test_import_gabarit_inconnu` : `Méta.gabarit = "0"` → `SystemExit` ;
  - `test_import_deux_classeurs_meme_generation` : deux fichiers différents, même `genere_le` → `SystemExit` qui cite
    les deux noms ;
  - Review Focus : `test_import_colonnes_deplacees` (colonne « Valeur » déplacée en fin de feuille → même résultat ;
    colonne « Validé » supprimée → `SystemExit` qui la nomme), `test_import_nombres_francais` (`"1 250,5"` → 1250.5,
    `"12 %"` → 12, `"beaucoup"` → bloquant avec numéro de ligne, `"15/03/2026"` dans « Mis à jour le » →
    `2026-03-15`), `test_import_doublon_bloquant` (message avec les deux numéros de ligne),
    `test_import_lignes_vides_et_masquees`, `test_import_idempotent` (deux imports → fichiers identiques).
- [ ] **Étape 2 : Lancer** `python -m pytest tests/test_donnees_internes.py -q -k import` → échecs.
- [ ] **Étape 3 : Implémenter** `lire_classeur` dans `donnees_internes.py` et `34_donnees_internes.py`. Choix du
  classeur : comme `export()` de `29_orecan.py`, mais par `Méta.genere_le` (le plus récent ; deux fichiers de même
  génération et d'empreintes différentes → arrêt). Ordre : lire → contrôler → si `bloquants`, les afficher et
  `return 1` sans rien écrire → sinon `ecrire_indicateurs(lignes, "ncpa_interne")`, écrire `AVANCEMENT_CSV` (trié par
  code), `journal("ncpa_interne", <genere_le>, <nb lignes>, "", "<n> en attente de validation")`, afficher le rapport.
  Facteur 10 : comparé à l'année précédente du même indicateur et de la même commune, dans le classeur.
- [ ] **Étape 4 : Brancher.** `.gitignore` : `data/sources/internes/` ; `collecte.csv` :
  `internes;34_donnees_internes.py;ncpa_interne;365;;non;Données internes de NCPA : avancement des actions et chiffres validés (classeur déposé à la main)` ;
  `maj.py` : `DEPOTS["internes"] = "data/sources/internes"`.
- [ ] **Étape 5 : Lancer** `python -m pytest tests/ -q` → vert ; `python scripts/maj.py --liste` montre `internes`.
- [ ] **Étape 6 : Commit** `Données internes : import des lignes validées`.

### Tâche 4 : Reprise d'une campagne

**Files:**
- Modify : `scripts/donnees_internes.py`
- Test : `tests/test_donnees_internes.py`

**Interfaces:**
- Consumes : `generer(…, avancement, chiffres)` (tâche 2), `lire_classeur`, `AVANCEMENT_CSV` (tâche 3).
- Produces : `etat_publie() -> tuple[pd.DataFrame, pd.DataFrame]` (avancement et chiffres publiés, au format des
  feuilles, `Validé = oui`) ; CLI `generer --depuis <classeur>`.

- [ ] **Étape 1 : Tests qui échouent.**
  - `test_reprise_depuis_classeur` : classeur 2025 avec 1 action et 1 valeur saisies (non validées) →
    `generer --depuis` pour 2026 : la saisie est recopiée telle quelle (y compris « Validé » vide) et chaque indicateur
    a en plus une ligne vide 2026 ;
  - `test_reprise_etat_publie` : `avancement_actions.csv` et une valeur `int_*` publiées → nouveau classeur sans
    `--depuis` : lignes présentes avec `Validé = oui` ;
  - `test_reprise_aller_retour` : importer le classeur repris sans modification → `indicateurs.csv` et
    `avancement_actions.csv` inchangés.
- [ ] **Étape 2 : Lancer** → échecs.
- [ ] **Étape 3 : Implémenter** `etat_publie` et l'option `--depuis` (fusion : les lignes saisies d'abord, puis une
  ligne vide par indicateur pour la nouvelle année si elle n'existe pas déjà).
- [ ] **Étape 4 : Lancer** `python -m pytest tests/ -q` → vert.
- [ ] **Étape 5 : Commit** `Données internes : reprise d'une campagne`.

### Tâche 5 : Affichage sur le site

**Files:**
- Modify : `scripts/build_site.py:91-95`, `src/js/08-pcaet.js`, `src/js/01-outils.js` (libellés et couleurs
  d'avancement), `src/index.template.html` (CSS `.av-*`, filtre `pc-av` à côté de `pc-dispo`)
- Test : `tests/site.test.cjs`

**Interfaces:**
- Consumes : `AVANCEMENT_CSV` (tâche 3), indicateurs `ncpa_interne`.
- Produces : dans `DATA.actions[i]` : `av: {s, c, d, srv} | null` (avancement, commentaire, date, service) ; `ind`
  augmenté des `int_*` ayant au moins une valeur et dont `id_action_pcaet` est l'action. JS : `LIB_AV` (les 5 statuts
  → classe CSS), `barreAvancement(liste)`, `FPC.av`.

- [ ] **Étape 1 : Tests qui échouent** (dans `site.test.cjs`, en injectant les données dans le contexte : le site
  publié n'a pas encore de saisie).
  - `PCAET : avancement affiché` : `D.actions[0].av = {s:'En cours', c:'Deux permanences', d:'2026-11-30', srv:'Habitat'}; listeActions()`
    → le HTML de `pcaet-axes` contient `av-en-cours`, `Deux permanences`, `30/11/2026` ; une action sans `av`
    affiche `à renseigner` ;
  - `PCAET : répartition par avancement` : `barreAvancement(D.actions)` compte 97 actions dont les « à renseigner » ;
  - `PCAET : filtre par avancement` : `FPC.av = 'En cours'` → seules les actions en cours ;
  - `PCAET : actions liées à des indicateurs existants` reste vrai (test existant ligne 118).
- [ ] **Étape 2 : Lancer** `python scripts/build_site.py && node --test tests/site.test.cjs` → échecs.
- [ ] **Étape 3 : Implémenter.** `build_site.py` : lire `AVANCEMENT_CSV` s'il existe. JS : badge d'avancement à la
  place de `esc(a.statut)` dans `listeActions()`, commentaire et « mis à jour le … » sous l'action ; dans
  `pcaet-dispo`, un `<h3>Avancement</h3>` et `barreAvancement(A)` ; une mini-barre par axe dans l'en-tête de
  `axe-bloc` ; filtre `pc-av`. Couleurs : 5 teintes distinctes de celles de `--d-O/P/D/I`, « à renseigner » en gris.
- [ ] **Étape 4 : Lancer** les tests → verts. Ouvrir l'onglet PCAET dans le navigateur avec un
  `avancement_actions.csv` d'essai (non commité), faire une capture.
- [ ] **Étape 5 : Commit** `Données internes : avancement des actions sur le site`.

### Tâche 6 : Documentation

**Files:**
- Modify : `README.md` (section « Données internes » : le circuit en 5 étapes de la spec § 5, dont la protection des
  colonnes du valideur à poser dans OneDrive/SharePoint ou Google Sheets), `ROADMAP.md` (cocher « Gabarit Excel
  d'import des données internes » et « Statuts d'avancement des actions avec les services »)

- [ ] **Étape 1 : Écrire**, relire contre la spec § 5.
- [ ] **Étape 2 : Commit** `Données internes : documentation`.
