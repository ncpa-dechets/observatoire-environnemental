# Refonte cartographique et graphique — plan de mise en œuvre

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** appliquer la sémiologie « absolu → cercles, relatif → aplats », passer la carte en plein écran avec deux
indicateurs superposables et un tiroir d'analyse, ajouter cinq graphiques et stocker les séries par secteur (énergie)
et par destination (ENAF).

**Architecture :** la nature de chaque indicateur et sa méthode de découpage sont déclarées dans
`data/config/indicateurs_def.csv`, contrôlées par `check_data.py`, transmises au JavaScript par `build_site.py`.
Les fonctions pures (classes, rayons, état de la carte, gabarits HTML/SVG) vivent dans des modules testés sous Node ;
MapLibre ne fait qu'afficher ce qu'elles calculent.

**Tech Stack :** Python 3.13 (pandas, geopandas, shapely 2), JavaScript sans dépendance (SVG maison), MapLibre GL 5.6,
tests `node --test` (Node 22+).

**Spec :** `docs/superpowers/specs/2026-12-03-refonte-cartographique-design.md` (à lire avant toute tâche).

## Global Constraints

- Un seul fichier `dist/index.html` autonome ; **aucune bibliothèque JS ajoutée** (MapLibre seule).
- Format long sans exception ; une ligne = commune (ou NCPA `200065563`) × indicateur × année.
- Absence ≠ zéro : `null` reste `null`, jamais 0 ; le statut `partiel` est conservé et affiché.
- `agregation` `somme` ou `distinct` ⇒ `representation` = `cercles` ; `union`, `ratio` ⇒ `aplats` ;
  `radon` ⇒ `aplats`, `nb_risques` ⇒ `cercles`.
- Cercles : `r = R_MAX · √(v / vmax)`, `vmax` = maximum communal toutes années, taille fixe à l'écran, couleur
  `#2A6F7F`, opacité 0,55, contour blanc, grands dessous.
- Aplats : 5 classes au plus ; classe « 0 » à part ; absence = hachures grises ; `jenks` par défaut ;
  `rythme_enaf_vs_ref` = seuils `25|50|100|200`, palette divergente `['#3F5F2C','#9FB27F','#F2C9A0','#D9774A','#B91E27']`.
- Les adresses existantes restent valides (`#carte?ind=…&annee=…&couches=…&fond=…`).
- Interface en français, charte existante (variables CSS du gabarit).
- Après chaque tâche : `python scripts/check_data.py`, `python scripts/build_site.py`, `node --test tests/site.test.cjs`
  passent (sous Windows, préfixer au besoin `PYTHONIOENCODING=utf-8`).

## Review Focus

1. **Indicateur sans dispersion** (toutes communes à 0, ex. `taux_couverture_enr` très creux, ou une seule valeur
   distincte) : la légende montre la classe 0 et au plus une classe, aucun cercle si `vmax` = 0, pas de division par 0. → Tâches 4 et 5.
2. **Année absente pour l'indicateur** (`an_a=2011` sur un indicateur à un seul millésime, ou lien ancien) : repli sur
   la dernière année, sans erreur. → Tâche 6.
3. **Anciens liens** `#carte?ind=part_znieff1&couches=natura2000,icpe` et `#carte?ind=nb_icpe&annee=2026` : chaque
   indicateur arrive dans le bon emplacement, l'autre à « aucun », couches conservées. → Tâche 6.
4. **Commune sans valeur cliquée** : le tiroir affiche « — » pour la valeur et le rang, sans exception. → Tâche 7.
5. **Valeur `partiel` dans une barre empilée ou un cercle** : signalée (astérisque + note), jamais présentée comme
   complète. → Tâches 7 et 9.

---

### Task 1 : Déclarer représentation, découpage et parenté des indicateurs

**Files :**
- Modify : `data/config/indicateurs_def.csv` (6 colonnes ajoutées en fin de ligne)
- Modify : `scripts/check_data.py` (nouveaux contrôles, dans `main()`)
- Modify : `scripts/build_site.py` (`donnees()` : champs transmis)
- Test : `tests/site.test.cjs`

**Interfaces :**
- Produces : colonnes `representation;decoupage;seuils;libelles_seuils;palette;parent` ;
  dans `DATA.indicateurs[id]` : `rep` (`'cercles'|'aplats'`), `dec` (`'jenks'|'quantiles'|'seuils'`),
  `seuils` (nombres), `libSeuils` (chaînes, même longueur que `seuils` + 1, ou `[]`), `pal`
  (`'sequentielle'|'divergente'`), `parent` (id ou `''`).

- [ ] **Step 1 : Écrire les tests qui échouent** dans `tests/site.test.cjs`

```js
test('sémiologie : représentation cohérente avec la règle d\'agrégation', () => {
  for(const [id, i] of Object.entries(DATA.indicateurs)){
    assert.ok(['cercles','aplats'].includes(i.rep), `${id} : rep ${i.rep}`);
    if(['somme','distinct'].includes(i.agr)) assert.equal(i.rep, 'cercles', id);
    if(['union','ratio'].includes(i.agr)) assert.equal(i.rep, 'aplats', id);
  }
  assert.equal(DATA.indicateurs.radon.rep, 'aplats');
  assert.equal(DATA.indicateurs.nb_risques.rep, 'cercles');
  const r = DATA.indicateurs.rythme_enaf_vs_ref;
  assert.deepEqual([r.dec, r.seuils, r.pal], ['seuils', [25,50,100,200], 'divergente']);
  assert.equal(r.libSeuils.length, 5);
});
```

- [ ] **Step 2 : Lancer** `node --test tests/site.test.cjs` → FAIL (`rep undefined`).

- [ ] **Step 3 : Remplir les colonnes** : `representation` selon les Global Constraints ; `decoupage` = `jenks` partout
  sauf `rythme_enaf_vs_ref` (`seuils`, `25|50|100|200`, `divergente`, libellés
  `moins de 25 %|25 – 50 % : dans la trajectoire ZAN|50 – 100 % : ralentit, insuffisant|100 – 200 % : accélère|plus de 200 %`) ;
  colonnes vides pour les indicateurs `cercles` ; `palette` = `sequentielle` pour les autres aplats ; `parent` vide.

- [ ] **Step 4 : Contrôles bloquants dans `check_data.py`** : (a) `representation` ∈ {cercles, aplats} et cohérente avec
  `agregation` (règle ci-dessus) ; (b) si `decoupage` = `seuils` : `seuils` non vide, nombres strictement croissants,
  `libelles_seuils` vide ou de longueur `len(seuils)+1` ; (c) `parent` vide ou id déclaré, de même `representation` ;
  (d) pour chaque parent ayant des détails : pour chaque (code, année) où le parent a une valeur, |Σ détails − parent| ≤
  `max(1, |parent|) × TOLERANCE` (détails absents comptés 0, contrôle sauté si l'un des termes est `partiel`).

- [ ] **Step 5 : Transmettre** dans `build_site.py/donnees()` les champs `rep, dec, seuils (float), libSeuils, pal, parent`
  (listes vides si colonne vide).

- [ ] **Step 6 : Vérifier** : `python scripts/check_data.py` → « Contrôles réussis. » ; `python scripts/build_site.py` ;
  `node --test tests/site.test.cjs` → PASS. Vérifier qu'une ligne volontairement fausse (`population` en `aplats`)
  fait échouer `check_data.py`, puis la remettre.

- [ ] **Step 7 : Commit** `feat(donnees): déclarer représentation, découpage et parenté des indicateurs`

### Task 2 : Séries d'énergie par secteur (Agence ORE)

**Files :**
- Modify : `scripts/04_energie_ore.py` (`main()`, bloc consommations)
- Modify : `data/config/indicateurs_def.csv` (6 lignes)
- Test : `tests/site.test.cjs`

**Interfaces :**
- Produces : indicateurs `conso_elec_gaz_mwh` (parent) et `conso_residentiel_mwh`, `conso_tertiaire_mwh`,
  `conso_industrie_mwh`, `conso_agriculture_mwh`, `conso_non_affecte_mwh` (`parent` = `conso_elec_gaz_mwh`),
  2011–2025, communes + NCPA ; thème `energie`, composante `Climat`, unité `MWh`, 0 décimale, `somme`, source `ore`,
  `cercles`. Libellés courts : « Élec. + gaz », « Résidentiel », « Tertiaire », « Industrie », « Agriculture », « Non affecté ».
- Correspondance `code_grand_secteur` → suffixe : `RESIDENTIEL`→residentiel, `TERTIAIRE`→tertiaire,
  `INDUSTRIE`→industrie, `AGRICULTURE`→agriculture, `INCONNU`→non_affecte.

- [ ] **Step 1 : Test qui échoue**

```js
test('énergie : 5 secteurs, 2011–2025, somme = électricité + gaz', () => {
  const a = app();
  const sect = ['residentiel','tertiaire','industrie','agriculture','non_affecte'].map(s => `conso_${s}_mwh`);
  sect.forEach(i => assert.equal(DATA.indicateurs[i].parent, 'conso_elec_gaz_mwh'));
  assert.deepEqual(a.run(`[annees('conso_elec_gaz_mwh')[0], derniere('conso_elec_gaz_mwh')]`), [2011, 2025]);
  const [s, t, e, g] = a.run(`[${sect.map(i => `val('${i}', NCPA, 2020)`).join('+')}, val('conso_elec_gaz_mwh', NCPA, 2020),
    val('conso_elec_mwh', NCPA, 2020), val('conso_gaz_mwh', NCPA, 2020)]`);
  assert.ok(Math.abs(s - t) <= t * 0.02 && Math.abs(e + g - t) <= t * 0.02);
});
```

- [ ] **Step 2 : Lancer** → FAIL.
- [ ] **Step 3 : Implémenter** : même `groupby` que les lignes existantes, sur (commune, année) puis (commune, année,
  secteur), électricité + gaz confondus ; `partiel` dès qu'une maille est secrétisée ; ligne NCPA = somme des communes,
  `partiel` selon la règle existante (secret ou commune manquante en électricité). Déclarer les 6 lignes.
- [ ] **Step 4 : Exécuter** `python scripts/04_energie_ore.py` (réseau), puis check / build / tests → PASS.
- [ ] **Step 5 : Commit** `feat(energie): consommations d'électricité et de gaz par secteur`

### Task 3 : Séries d'ENAF par destination (Cerema)

**Files :**
- Modify : `scripts/05_conso_espaces_cerema.py`
- Modify : `data/config/indicateurs_def.csv` (5 lignes)
- Test : `tests/site.test.cjs`

**Interfaces :**
- Produces : `conso_enaf_an_habitat_ha` (`hab`), `conso_enaf_an_activite_ha` (`act`), `conso_enaf_an_mixte_ha` (`mix`),
  `conso_enaf_an_infra_ha` (`fer` + `rou`), `conso_enaf_an_inconnu_ha` (`inc`), colonnes `art{AA}{dest}{AA+1}`,
  2011–2024, `parent` = `conso_enaf_ha` ; thème `sols`, composante `Sols`, `ha`, 2 décimales, `somme`, `cerema`, `cercles`.
  Libellés courts : « Habitat », « Activité », « Mixte », « Infrastructures », « Destination inconnue ».

- [ ] **Step 1 : Test qui échoue** : pour 2011 et 2024, la somme NCPA des 5 détails = `val('conso_enaf_ha', NCPA, a)`
  à 0,01 ha près ; chacun a `parent` = `conso_enaf_ha` ; `annees()` va de 2011 à 2024.
- [ ] **Step 2 : Lancer** → FAIL.
- [ ] **Step 3 : Implémenter** dans la boucle annuelle existante (m² → ha, `ha(col)`).
- [ ] **Step 4 : Exécuter** `python scripts/05_conso_espaces_cerema.py`, puis check / build / tests → PASS.
- [ ] **Step 5 : Commit** `feat(sols): consommation d'ENAF annuelle par destination`

### Task 4 : Découpage des aplats (seuils naturels, quantiles, seuils, classe 0)

**Files :**
- Create : `src/js/01b-classes.js` (chargé après `01-outils.js`)
- Modify : `src/js/01-outils.js` (retirer `classes`, `couleurDe` ; ajouter `ZERO`, `DIV`)
- Test : `tests/site.test.cjs` (adapter le test « classes de couleur » existant)

**Interfaces :**
- Produces :
  - `classes(valeurs: (number|null)[], opts?: {methode?: 'jenks'|'quantiles'|'seuils', seuils?: number[], libelles?: string[], palette?: 'sequentielle'|'divergente', k?: number}) → Classe[]`,
    `Classe = {min, max, couleur, zero?: true, lib?: string}` ; défaut `methode:'jenks'`, `k:5`.
  - `classesInd(ind, annee, methode?: 'defaut'|'jenks'|'quantiles'|'seuils') → Classe[]` (lit `IND[ind].dec/seuils/libSeuils/pal`).
  - `couleurDe(v, cl) → string` (`ABSENT` si `null`).
  - `jenks(tries: number[], k: number) → number[]` (bornes supérieures des k−1 premières classes, incluses).
  - Constantes `ZERO = '#FBFAF7'`, `DIV` (Global Constraints), `SEQ`, `ABSENT` inchangés.

- [ ] **Step 1 : Tests qui échouent**

```js
test('découpage : jenks, classe 0 isolée, seuils de référence', () => {
  const a = app();
  const cl = a.run(`classes([0,0,0,1,2,3,10,11,12,50,52,200])`);
  assert.ok(cl[0].zero && cl[0].min === 0 && cl[0].max === 0);
  assert.ok(cl.length <= 6 && cl.slice(1).every((c, i, t) => i === 0 || c.min >= t[i-1].max));
  assert.equal(a.run(`couleurDe(0, classes([0,0,1,2,3,4,5,6]))`), a.run('ZERO'));
  assert.equal(a.run(`couleurDe(null, classes([1,2,3]))`), a.run('ABSENT'));
  const s = a.run(`classes([10,30,60,150,2165], {methode:'seuils', seuils:[25,50,100,200], palette:'divergente'})`);
  assert.deepEqual(s.map(c => c.couleur), a.run('DIV'));
  assert.equal(a.run(`couleurDe(50, classes([10,60], {methode:'seuils', seuils:[25,50,100,200], palette:'divergente'}))`), a.run('DIV[2]'));
  assert.equal(a.run(`classesInd('rythme_enaf_vs_ref', 2024)[1].lib`), '25 – 50 % : dans la trajectoire ZAN');
});
test('découpage : sans dispersion', () => {
  const a = app();
  const z = a.run(`classes([0,0,0,null])`);
  assert.equal(z.length, 1); assert.ok(z[0].zero);
  assert.equal(a.run(`classes([7,7,7]).length`), 1);
  assert.equal(a.run(`classes([null,null]).length`), 0);
});
```

- [ ] **Step 2 : Lancer** → FAIL.
- [ ] **Step 3 : Implémenter.** Seuils : borne `b` fermée à gauche (`v ≥ b` passe dans la classe suivante), une classe
  par intervalle même vide (la légende garde les 5 libellés) ; la classe 0 ne s'ajoute pas en mode `seuils` (0 tombe
  dans la première classe). Jenks : algorithme classique de Fisher-Jenks (matrices de variance), sur les valeurs non
  nulles ; si ≤ k valeurs distinctes non nulles, une classe par valeur (règle actuelle). Quantiles : règle actuelle sur
  les valeurs non nulles. Couleurs : `SEQ` réparties comme aujourd'hui ; `DIV` dans l'ordre en mode divergent.
- [ ] **Step 4 : Lancer** → PASS (y compris l'ancien test adapté : `couleurDe(1, classes([1..6]))` = `SEQ[0]`).
- [ ] **Step 5 : Commit** `feat(carte): découpage jenks, quantiles et seuils, classe 0 à part`

### Task 5 : Cercles proportionnels et points intérieurs

**Files :**
- Modify : `scripts/build_site.py` (nouvelle fonction `centres()`, constante `GEO_CENTRES` émise)
- Create : `src/js/01c-cercles.js`
- Test : `tests/site.test.cjs` (ajouter `const CENTRES = extrait('GEO_CENTRES')` et le déclarer dans le contexte de `app()`)

**Interfaces :**
- Produces :
  - `GEO_CENTRES` : FeatureCollection de 38 points `{properties:{code_insee}}`, lon/lat à 5 décimales, calculés par
    `shapely.ops.polylabel` sur les contours pleins en Lambert 93 (`contours_2154()`, plus grand polygone de chaque
    commune, tolérance 10 m), reprojetés en EPSG:4326.
  - `R_MAX = 30` ; `vmaxInd(ind) → number` (max communal toutes années, 0 si aucune valeur) ;
    `rayon(ind, v) → number` (0 si `v` nul, absent ou `vmaxInd` = 0) ;
    `valeursLegende(vmax) → number[]` (3 valeurs décroissantes « jolies » : plus grand {1, 2, 5}×10ⁿ ≤ vmax, puis ≈ vmax/2 et
    ≈ vmax/10 arrondis de même ; valeurs distinctes, au moins une).

- [ ] **Step 1 : Tests qui échouent**

```js
test('cercles : points intérieurs dans leur commune', () => {
  assert.equal(CENTRES.features.length, 38);
  const dedans = (pt, poly) => { let c = false; for(const r of poly) for(let i = 0, j = r.length-1; i < r.length; j = i++){
    const [xi, yi] = r[i], [xj, yj] = r[j]; if((yi > pt[1]) !== (yj > pt[1]) && pt[0] < (xj-xi)*(pt[1]-yi)/(yj-yi)+xi) c = !c } return c };
  for(const f of CENTRES.features){
    const g = GEO.features.find(x => x.properties.code_insee === f.properties.code_insee).geometry;
    const polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
    assert.ok(polys.some(p => dedans(f.geometry.coordinates, p)), f.properties.code_insee);
  }
});
test('cercles : surface proportionnelle, échelle toutes années', () => {
  const a = app();
  const vmax = a.run(`vmaxInd('conso_enaf_ha')`);
  assert.equal(vmax, a.run(`Math.max(...annees('conso_enaf_ha').flatMap(y => valeursCommunes('conso_enaf_ha', y).map(x => x[1] ?? 0)))`));
  assert.ok(Math.abs(a.run(`rayon('conso_enaf_ha', ${vmax} / 4)`) - 15) < 1e-9);
  assert.equal(a.run(`rayon('conso_enaf_ha', 0)`), 0);
  assert.equal(a.run(`rayon('conso_enaf_ha', null)`), 0);
  assert.deepEqual(a.run(`valeursLegende(5122)`), [5000, 2000, 500]);
  assert.deepEqual(a.run(`valeursLegende(0)`), []);
});
```

- [ ] **Step 2 : Lancer** → FAIL.
- [ ] **Step 3 : Implémenter** (`centres()` vérifie 38 points et que chacun est dans son contour, sinon `SystemExit`).
- [ ] **Step 4 : Lancer** build + tests → PASS.
- [ ] **Step 5 : Commit** `feat(carte): cercles proportionnels sur points intérieurs`

### Task 6 : État de la page carte et adresse

**Files :**
- Modify : `src/js/05-carte.js` (remplacer l'objet `CARTE` et `regler`/`RENDU.carte` par les fonctions ci-dessous)
- Test : `tests/site.test.cjs`

**Interfaces :**
- Produces :
  - `etatCarte(params) → Etat`, `Etat = {aplats: id|'', an_a: number|null, cercles: id|'', an_c: number|null,
    decoupage: 'defaut'|'jenks'|'quantiles'|'seuils', fond: 'plan'|'ortho', couches: Set, com: code|'', replie: boolean}` ;
    défauts : `aplats:'part_znieff1'`, `cercles:''`, `couches:{'znieff1'}`, `fond:'plan'`, `decoupage:'defaut'`.
    Un id inconnu ou de mauvaise représentation est ignoré ; une année absente de `annees(id)` → `derniere(id)` ;
    `ind=X` (+ `annee=`) range X selon `IND[X].rep` et met l'autre emplacement à `''` ;
    `decoupage=seuils` sans seuils déclarés → `'defaut'`.
  - `paramsCarte(etat) → object` (clés `aplats, an_a, cercles, an_c, decoupage, fond, couches, com, panneau` ;
    valeurs par défaut omises ; `couches` vide → `'aucune'` comme aujourd'hui ; `panneau:'replie'` si replié).
  - `enfants(ind) → id[]` (dans `01-outils.js`) : détails déclarant `parent` = `ind`, dans l'ordre du fichier de définition.
  - `idsPour(rep) → id[]` : indicateurs de cette représentation, chaque parent suivi de ses `enfants`.

- [ ] **Step 1 : Tests qui échouent**

```js
test('carte : adresse et compatibilité des anciens liens', () => {
  const a = app();
  const e1 = a.run(`(() => { const e = etatCarte({ind:'nb_icpe', annee:'2026'}); return [e.aplats, e.cercles, e.an_c] })()`);
  assert.deepEqual(e1, ['', 'nb_icpe', 2026]);
  const e2 = a.run(`(() => { const e = etatCarte({ind:'part_znieff1', couches:'natura2000,icpe'}); return [e.aplats, e.cercles, [...e.couches].sort()] })()`);
  assert.deepEqual(e2, ['part_znieff1', '', ['icpe','natura2000']]);
  assert.equal(a.run(`etatCarte({aplats:'population'}).aplats`), 'part_znieff1');   // stock refusé en aplats
  assert.equal(a.run(`etatCarte({cercles:'conso_elec_mwh', an_c:'1990'}).an_c`), 2025);
  assert.equal(a.run(`etatCarte({aplats:'part_znieff1', decoupage:'seuils'}).decoupage`), 'defaut');
  const p = a.run(`JSON.stringify(paramsCarte(etatCarte({aplats:'rythme_enaf_vs_ref', cercles:'population', com:'14117', panneau:'replie'})))`);
  assert.deepEqual(JSON.parse(p), {aplats:'rythme_enaf_vs_ref', cercles:'population', com:'14117', panneau:'replie'});
  assert.ok(a.run(`idsPour('aplats').every(i => IND[i].rep === 'aplats')`));
  assert.ok(a.run(`idsPour('cercles').indexOf('conso_residentiel_mwh') === idsPour('cercles').indexOf('conso_elec_gaz_mwh') + 1`));
});
```

- [ ] **Step 2 : Lancer** → FAIL.
- [ ] **Step 3 : Implémenter** (fonctions pures, sans DOM).
- [ ] **Step 4 : Lancer** → PASS.
- [ ] **Step 5 : Commit** `feat(carte): état à deux indicateurs et compatibilité des adresses`

### Task 7 : Page carte plein écran, panneau, légende et tiroir

**Files :**
- Modify : `src/index.template.html` (section `#p-carte`, CSS « carte »)
- Modify : `src/js/03-navigation.js` (`afficher()` : classe `plein-ecran` sur `body` pour la page carte, variable
  `--h-entete` = hauteur de `.entete`, recalculée au redimensionnement)
- Modify : `src/js/05-carte.js` (panneau, couches MapLibre, légende, tiroir)
- Test : `tests/site.test.cjs`

**Interfaces :**
- Consumes : `etatCarte`, `paramsCarte`, `idsPour` (Task 6) ; `classesInd`, `couleurDe`, `ZERO` (Task 4) ;
  `GEO_CENTRES`, `rayon`, `vmaxInd`, `valeursLegende` (Task 5) ; `classement` (Task 9, version sucettes —
  en attendant, l'actuelle).
- Produces :
  - DOM : `#map` occupe `calc(100vh - var(--h-entete))`, pleine largeur ; `#carte-panneau` (flottant haut-gauche,
    bouton « replier ») ; `#carte-legende` (flottante bas, à droite du panneau) ; `#carte-tiroir` (droite, ✕, Échap).
    Sur la page carte : `.titre-page` et `footer` masqués, `main` sans marge ni largeur maximale.
    Moins de 1000 px de large : panneau replié par défaut, tiroir en volet bas (hauteur 45 vh).
  - `htmlLegende(etat) → string` : bloc cercles (titre « libellé court (unité), année », 3 cercles emboîtés de
    `valeursLegende`, total NCPA, « n communes sans donnée » si n > 0) au-dessus du bloc aplats (classes avec
    `lib` ou intervalle, `<span class="classe-zero">0</span>` si classe zéro, « Donnée absente (n) » en hachures, NCPA). Bloc omis si emplacement vide.
  - `htmlTiroir(code, etat, zones) → string` : nom ; pour chaque indicateur affiché : valeur (`fmtU`), rang « r / n »
    ou « — », `badgeStatut` ; classement centré sur la commune ; courbe d'évolution si `annees(id).length > 1` ;
    liste des zonages / ICPE de `zones` ; lien `#commune/<code>`.
  - Couches MapLibre : `communes-aplat` (couleur `_fill`), `communes-absent` (`fill-pattern` « hachures », image
    8 × 8 px créée par `addImage`, filtre `_absent`), `communes-trait`, `communes-survol`, `communes-sel`,
    zonages et ICPE (inchangés), `cercles` (source `GEO_CENTRES`, `circle-radius` = `_r`, `circle-sort-key` = `-_r`,
    filtre `_r > 0`, au-dessus des zonages, sous les ICPE).
    Sans aplats : communes en `ZERO` uni.

- [ ] **Step 1 : Tests qui échouent**

```js
test('carte : légende et tiroir', () => {
  const a = app();
  const L = a.run(`htmlLegende(etatCarte({aplats:'part_natura2000', cercles:'population'}))`);
  assert.match(L, /Population/); assert.match(L, /Natura 2000/); assert.match(L, /<span class="classe-zero">0<\/span>/);
  assert.ok(L.indexOf('Population') < L.indexOf('Natura 2000'));
  assert.doesNotMatch(a.run(`htmlLegende(etatCarte({ind:'nb_icpe'}))`), /ZNIEFF|Donnée absente/);  // pas de bloc aplats
  const T = a.run(`htmlTiroir('14117', etatCarte({aplats:'part_znieff2', cercles:'population'}), [])`);
  assert.match(T, /Cabourg/); assert.match(T, /#commune\/14117/); assert.match(T, /\d+ \/ 38/);
  // commune sans valeur : aucune exception, tiret
  const code = a.run(`CODES.find(c => val('conso_gaz_mwh', c) == null) || ''`);
  if(code) assert.match(a.run(`htmlTiroir('${code}', etatCarte({cercles:'conso_gaz_mwh'}), [])`), /—/);
  // partiel signalé
  const p = a.run(`CODES.find(c => statut('conso_elec_mwh', c))`);
  if(p) assert.match(a.run(`htmlTiroir('${p}', etatCarte({cercles:'conso_elec_mwh'}), [])`), /partiel/);
  assert.doesNotThrow(() => a.run(`RENDU.carte('', {aplats:'rythme_enaf_vs_ref', cercles:'population', com:'14117'})`));
});
```

- [ ] **Step 2 : Lancer** → FAIL.
- [ ] **Step 3 : Implémenter** le gabarit, le CSS et `05-carte.js` (le panneau reprend les sélecteurs actuels, en deux
  groupes « Aplats (valeur relative) » et « Cercles (valeur absolue) », chacun : thème, indicateur depuis `idsPour`,
  année ; « Découpage » sous les aplats, option « seuils de référence » seulement si `IND[id].dec === 'seuils'` ;
  fond, couches, note de lecture repliable `<details>`, exports). Chaque changement : `memoriser('carte', '', paramsCarte(etat))`.
- [ ] **Step 4 : Lancer** build + tests → PASS.
- [ ] **Step 5 : Vérifier dans le navigateur** (aperçu `observatoire-env` après `build_site.py`) : carte à pleine hauteur
  sans barre de défilement de page ; `#carte?ind=nb_icpe` → cercles seuls ; aplats `part_natura2000` → classe 0 et
  hachures distinctes ; clic sur Cabourg → tiroir, Échap le ferme ; panneau replié/déplié ; largeur 768 px (préréglage
  tablette) → volet bas ; console sans erreur. Capture d'écran.
- [ ] **Step 6 : Commit** `feat(carte): carte plein écran, deux indicateurs, tiroir d'analyse`

### Task 8 : Exports de la carte

**Files :**
- Modify : `src/js/05-carte.js` (`exporterPng`, `exporterGeojson`)
- Test : `tests/site.test.cjs`

**Interfaces :**
- Produces : `proprietesExport(code, etat) → object` (`code_insee, commune, aplats, aplats_libelle, aplats_annee,
  aplats_valeur, aplats_unite, aplats_statut, cercles, cercles_libelle, cercles_annee, cercles_valeur, cercles_unite,
  cercles_statut, source`) ; nom de fichier `carte_<aplats|aucun>_<cercles|aucun>.png` / `.geojson`.
  PNG : canevas = carte + bandeau haut (titre : libellés des indicateurs et années) + légende dessinée en 2D
  (mêmes contenus que `htmlLegende`) + pied (sources, « Observatoire environnemental NCPA », date).

- [ ] **Step 1 : Test qui échoue** : `proprietesExport('14117', etatCarte({aplats:'part_znieff2', cercles:'population'}))`
  a `aplats_valeur` = `val('part_znieff2','14117')`, `cercles_valeur` = `val('population','14117')`, et ses
  `cercles_*` valent `null`/`''` quand l'emplacement est vide.
- [ ] **Step 2 : Lancer** → FAIL. **Step 3 : Implémenter.** **Step 4 : Lancer** → PASS.
- [ ] **Step 5 : Vérifier dans le navigateur** : PNG téléchargé avec titre, deux légendes et source ; GeoJSON ouvert
  dans QGIS ou relu en JSON.
- [ ] **Step 6 : Commit** `feat(carte): exports PNG légendé et GeoJSON à deux indicateurs`

### Task 9 : Composants graphiques SVG

**Files :**
- Modify : `src/js/02-graphiques.js`
- Modify : `src/js/01-outils.js` (constantes de palettes)
- Test : `tests/site.test.cjs`

**Interfaces :**
- Produces (toutes écrivent dans `conteneur.innerHTML`, infobulle au survol comme `histogramme`) :
  - `barresEmpilees(conteneur, {annees: number[], series: [{id, lib, couleur}], code: string, refs?: Ref[], unite: string})` :
    un `<rect class="seg">` par segment non nul ; valeurs lues par `val(s.id, code, a)` ; segment `partiel` en couleur pleine mais marqué `*` dans l'infobulle et note
    « * valeur partielle (secret statistique) » sous le graphique ; légende des séries sous le graphique ; `refs` comme `histogramme`.
  - `courbe(ind, code = NCPA) → string` : SVG 180 × 40, polyligne + point final ; `''` si moins de 2 années.
  - `variation(ind, code = NCPA) → {debut, fin, pct} | null`.
  - `barres100(conteneur, items: [{lib, ind}])` : barre de fond 100 %, part NCPA dernière année, valeur au bout.
  - `profil(conteneur, code, ids)` : une ligne par id ; 37 points `#9FB27F` opacité 0,55, commune en rouge `#B91E27`
    (r 6), NCPA en trait vertical ; domaine = [min, plus grande valeur ≤ Q3 + 3 × écart interquartile] ; valeurs
    au-delà posées au bord en triangle ▸ ; valeur de la commune à droite.
  - `classement(conteneur, ind, annee, selection, opts?: {limite?: number, centre?: boolean})` : **remplacé** par des
    sucettes (trait `#CFD8B8`, point `#6B8A4E`, commune sélectionnée en rouge, valeur au bout, repère : médiane pour
    `somme`/`distinct`, NCPA sinon, en tirets) ; `limite` (défaut 38) + bouton « tout afficher » ;
    `centre` : 3 communes de part et d'autre de la sélection (usage : tiroir).
  - `PAL_SECTEURS` (5 couleurs : résidentiel, tertiaire, industrie, agriculture, non affecté),
    `PAL_DESTINATIONS` (5 : habitat, activité, mixte, infrastructures, inconnue), `PAL_ENERGIE` (`['#2A6F7F','#9CC3CC']`).

- [ ] **Step 1 : Charger le skill `dataviz`** et construire `PAL_SECTEURS` et `PAL_DESTINATIONS` avec son validateur
  (lisibles côte à côte, contraste suffisant sur blanc, cohérentes avec la charte ; « non affecté » et « inconnue » en gris).
- [ ] **Step 2 : Tests qui échouent**

```js
test('graphiques : composants SVG', () => {
  const a = app();
  a.run(`var g = document.createElement('div'); barresEmpilees(g, {annees: annees('conso_enaf_ha'), code: NCPA, unite: 'ha',
    series: ['habitat','activite','mixte','infra','inconnu'].map((s, i) => ({id: 'conso_enaf_an_' + s + '_ha', lib: s, couleur: PAL_DESTINATIONS[i]}))})`);
  assert.ok((a.run('g.innerHTML').match(/<rect class="seg"/g) || []).length >= 14 * 2);
  a.run(`var e = document.createElement('div'); barresEmpilees(e, {annees: annees('conso_elec_gaz_mwh'), code: NCPA, unite: 'MWh',
    series: enfants('conso_elec_gaz_mwh').map((id, i) => ({id, lib: id, couleur: PAL_SECTEURS[i]}))})`);
  if(a.run(`enfants('conso_elec_gaz_mwh').some(i => annees(i).some(y => statut(i, NCPA, y)))`)) assert.match(a.run('e.innerHTML'), /valeur partielle/);
  assert.match(a.run(`courbe('conso_elec_mwh')`), /<polyline/);
  assert.equal(a.run(`courbe('population')`), '');
  const v = a.run(`variation('conso_elec_mwh')`);
  assert.equal(v.debut, 2011); assert.equal(v.fin, 2025);
  a.run(`var p = document.createElement('div'); profil(p, '14117', idsPour('aplats'))`);
  assert.equal((a.run('p.innerHTML').match(/fill="#B91E27"/g) || []).length, a.run(`idsPour('aplats').filter(i => val(i, '14117') != null).length`));
  a.run(`var c = document.createElement('div'); classement(c, 'conso_elec_gaz_mwh_hab', 2025, '14117', {limite: 12})`);
  assert.match(a.run('c.innerHTML'), /tout afficher/i);
  assert.equal(a.run(`PAL_SECTEURS.length + PAL_DESTINATIONS.length`), 10);
});
```

- [ ] **Step 3 : Lancer** → FAIL. **Step 4 : Implémenter.** **Step 5 : Lancer** → PASS.
- [ ] **Step 6 : Commit** `feat(graphiques): barres empilées, courbes, barres 100 %, profil, sucettes`

### Task 10 : Graphiques des pages Synthèse, Fiche commune et Indicateurs

**Files :**
- Modify : `src/index.template.html` (blocs de la synthèse et de la fiche)
- Modify : `src/js/04-synthese.js`, `src/js/07-commune.js`, `src/js/06-indicateurs.js`
- Test : `tests/site.test.cjs`

**Interfaces :**
- Consumes : tout ce que produit la Task 9 ; `idsPour`, `enfants` (Task 6).
- Produces :
  - Synthèse : `#graph-energie` (barres empilées NCPA par secteur, boutons « par secteur | par énergie » →
    `PAL_ENERGIE` sur `conso_elec_mwh`/`conso_gaz_mwh`), `#graph-enaf` (barres empilées par destination, repères ZAN
    actuels conservés), `#graph-biodiv` (`barres100` des 4 parts) ; tuiles : `courbe` + « +x % depuis AAAA » si série.
  - Fiche commune : `#fiche-profil` (`profil` sur `idsPour('aplats')`), `#fiche-energie` et `#fiche-enaf` (barres
    empilées de la commune) ; colonne « Position » retirée des tableaux.
  - Indicateurs : les détails sont rangés sous leur parent, repliés (ligne parent avec ▸ / ▾, `FILTRE.ouverts: Set`) ;
    détail : barres empilées de `enfants(i)` si non vide, sinon `histogramme` ; classement = sucettes `limite: 12`.

- [ ] **Step 1 : Tests qui échouent** : après `RENDU.synthese('', {})`, `#graph-energie`, `#graph-enaf`, `#graph-biodiv`
  contiennent `<svg` ; la tuile `conso_elec_mwh` contient `<polyline` et « depuis 2011 » ; après `RENDU.commune('14117')`,
  `#fiche-profil` contient `<svg` et `#fiche-contenu` ne contient plus `class="position"` ; après
  `RENDU.indicateurs('', {ind:'conso_enaf_ha'})`, `#t-ind-corps` contient la ligne parent avec `▸` et pas
  `conso_enaf_an_habitat_ha` (replié), `#detail-ind` contient la légende « Habitat ».
- [ ] **Step 2 : Lancer** → FAIL. **Step 3 : Implémenter.** **Step 4 : Lancer** → PASS.
- [ ] **Step 5 : Vérifier dans le navigateur** les trois pages (capture de chacune), impression de la fiche commune
  (aperçu avant impression : graphiques visibles, pas de coupure).
- [ ] **Step 6 : Commit** `feat(pages): graphiques de la synthèse, de la fiche commune et des indicateurs`

### Task 11 : Documentation et vérification finale

**Files :**
- Modify : `README.md` (sections « Couverture », « Ajouter un indicateur » : colonnes `representation`, `decoupage`,
  `seuils`, `libelles_seuils`, `palette`, `parent` ; principes de sémiologie ; description de la page carte)
- Modify : `ROADMAP.md` (cocher la refonte, noter les chantiers 2 et 3)

- [ ] **Step 1 : Rédiger** la documentation.
- [ ] **Step 2 : Chaîne complète** : `python scripts/check_data.py` → « Contrôles réussis. » ;
  `python scripts/build_site.py` (noter la taille, attendue ≈ 1,5–1,7 Mo) ; `node --test tests/site.test.cjs` → tous PASS.
- [ ] **Step 3 : Parcours navigateur** des six pages et des cinq cas de la Review Focus ; console sans erreur.
- [ ] **Step 4 : Commit** `docs: sémiologie, nouvelles colonnes et page carte`
