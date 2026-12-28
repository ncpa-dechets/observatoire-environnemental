# Page « L'essentiel » — plan de mise en œuvre

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** une page `#essentiel` de sept messages pour les élus, aux phrases relues et aux chiffres calculés.

**Architecture :** `scripts/essentiel.py` lit les phrases (`messages_elus.csv`), calcule les mesures, teste la condition de
chaque message et rend les textes prêts à afficher. `build_site.py` les embarque dans `DATA.essentiel`, `check_data.py`
signale les phrases à relire. `15-essentiel.js` affiche la page et la présentation avec les graphiques existants.

**Tech Stack :** celui du projet (pandas, JavaScript et SVG maison), sans dépendance nouvelle.

**Spec :** `docs/superpowers/specs/2026-12-28-page-essentiel-elus-design.md`

## Global Constraints

- Page hors menu, bandeau « Version de travail, non validée » tant que `ESSENTIEL_AU_MENU = False`.
- Une phrase contredite est retirée et signalée, sans bloquer les données ni le site.
- Aucun chiffre tiré des données écrit en dur ; pas de sigle dans les titres, textes et questions, sauf PCAET.
- Synthèse et onglet PCAET inchangés ; `data/processed` non modifié.
- Aucun commit sans demande du responsable.

## Précisions par rapport à la conception

- Les repères donnent le nombre seul ; l'unité s'écrit dans la phrase : `{production} GWh`.
- La part des procédés industriels de la note 2 devient un repère (`{part_procedes} %`) au lieu de « un tiers ».
- Le résumé du job GitHub est écrit par `python scripts/essentiel.py`, qui sert aussi à relire les phrases sur le poste.

## Review Focus

1. **Série absente ou vide** (source retirée) : message retiré avec une alerte, pas de plantage. → tâche 1.
2. **1er janvier** : l'année d'eau à zéro n'entre pas dans les dix ans. → tâche 1.
3. **Alerte affichée dans une console Windows (cp1252)** : pas d'erreur d'encodage. → tâche 1.
4. **`#essentiel?message=` inconnu ou retiré** : la page s'ouvre normalement, sans présentation. → tâche 3.
5. **Flèches dans un graphique pendant la présentation** : elles déplacent le curseur du graphique, pas le message. → tâche 3.

---

### Task 1: Phrases, mesures et conditions

**Files:** Create `data/config/messages_elus.csv`, `scripts/essentiel.py`, `tests/test_essentiel.py`.

**Interfaces — Produces:**
- `trajectoire(serie: dict[int, float], cibles: list[tuple[int, int, float]]) -> dict` : `annee`, `valeur`, `reference`,
  `annee_reference`, `attendu`, `evolution`, `evolution_attendue` ; cibles = (année de référence, année, évolution en %).
- `messages(d, defs, cibles, phrases, annee=None) -> tuple[list[dict], list[str], list[str]]` : affichés, alertes, erreurs.
  Un message : `id`, `titre`, `chiffre`, `texte`, `question`, `note`, `etat` (`retard`, `ok`, `surveiller`), `ind`, `refs`.
- `charger(annee=None)` : même résultat à partir des fichiers du projet.

- [x] Tests : sept messages affichés sur les vraies données, sans accolade restante ; chaque condition fausse retire son
  seul message avec une alerte ; série absente ; eau au 1er janvier ; alertes encodables en cp1252 ; erreurs pour `id`
  inconnu ou en double, repère inconnu, texte vide, `publie` invalide ; `publie = non` retire sans alerte.
- [x] `python -m pytest -q tests/test_essentiel.py` échoue, puis passe après écriture du module.

### Task 2: Contrôles et assemblage

**Files:** Modify `scripts/check_data.py`, `scripts/build_site.py`, `.github/workflows/publication.yml`,
`tests/test_check_data.py`.

**Interfaces — Consumes:** `messages()`, `charger()`. **Produces:** `DATA.essentiel = {menu: bool, messages: [...]}` et le
marqueur `<!-- @@ONGLET_ESSENTIEL@@ -->` du gabarit, remplacé par l'onglet ou par rien.

- [x] Test : une phrase contredite donne `ALERTE : message élus « energie » à relire` et le code de sortie 0.
- [x] Brancher les contrôles, l'assemblage et l'étape de résumé dans le workflow.

### Task 3: Page, présentation, impression

**Files:** Create `src/js/15-essentiel.js`. Modify `src/index.template.html`, `src/js/02-graphiques.js`
(`barres100(conteneur, items, note)`), `src/js/03-navigation.js`, `src/js/08-pcaet.js` (identifiant de dégradé unique),
`src/js/13-guide.js`, `tests/site.test.cjs`.

**Interfaces — Produces:** `RENDU.essentiel(arg, params)`, `ouvrirPresentation(id)`, `fermerPresentation()`,
`allerMessage(pas)`.

- [x] Tests : rendu, hors menu, bandeau, aucun `{…}`, liens connus, trajectoires identiques à `trajectoire()`, page sans
  message, `message` inconnu, carte du guide selon `menu`.
- [x] Écrire la page, puis lancer `python scripts/build_site.py` et `node --test tests/site.test.cjs`.

### Task 4: Vérification et documentation

**Files:** Modify `README.md`, `ROADMAP.md`.

- [x] Navigateur : ordinateur, téléphone, présentation au clavier, `Échap`, console sans erreur.
- [x] PDF par navigateur sans interface : deux pages A4, aucun message coupé.
- [x] README : la page, changer une phrase, passer au menu. ROADMAP : cocher la version élus.
- [x] Toutes les suites de tests.
