// Tests de régression sur le fichier construit (dist/index.html) : node --test tests/site.test.cjs
// Les modules sont exécutés dans un DOM simulé : ces tests vérifient les valeurs et le rendu sans erreur,
// pas la mise en page dans un navigateur.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'dist/index.html'), 'utf8').replace(/\r\n/g, '\n');
const extrait = nom => JSON.parse(html.match(new RegExp(`const ${nom} = (.*);\\n`))[1]);
const DATA = extrait('DATA'), GEO = extrait('GEO_COMMUNES'), COUCHES = extrait('COUCHES'), BUILD = extrait('BUILD');
const CENTRES = extrait('GEO_CENTRES');
/* dernière année publiée d'un indicateur pour NCPA : les tests suivent les données au lieu d'écrire un millésime qui
   deviendrait faux à la mise à jour suivante (les premières années des séries, elles, ne bougent pas) */
const DERNIERE = ind => Math.max(...Object.keys(DATA.valeurs[ind][DATA.ncpa]).map(Number));
const modules = fs.readdirSync(path.join(root, 'src/js')).filter(f => f.endsWith('.js')).sort()
  .map(f => fs.readFileSync(path.join(root, 'src/js', f), 'utf8'));

class Element {
  constructor(){ this.style = {}; this.dataset = {}; this.options = []; this.children = []; this.value = ''; this.textContent = '';
    this.classList = {toggle(){}, add(){}, remove(){}}; this.markup = '' }
  set innerHTML(v){ this.markup = v } get innerHTML(){ return this.markup }
  appendChild(e){ this.children.push(e); return e } remove(){}
  addEventListener(){} setAttribute(){} removeAttribute(){} querySelector(){ return null } querySelectorAll(){ return [] } click(){}
}
function app(){
  const nodes = new Map();
  const node = id => { if(!nodes.has(id)) nodes.set(id, new Element()); return nodes.get(id) };
  const document = {getElementById: node, querySelector: node, querySelectorAll: () => [],
    createElement: () => new Element(), body: new Element(), addEventListener(){}};
  const ctx = vm.createContext({console, document, Intl, URL, Blob, URLSearchParams, setTimeout, clearTimeout});
  vm.runInContext(`const DATA=${JSON.stringify(DATA)};const GEO_COMMUNES=${JSON.stringify(GEO)};` +
    `const COUCHES=${JSON.stringify(COUCHES)};const BUILD=${JSON.stringify(BUILD)};const GEO_CENTRES=${JSON.stringify(CENTRES)};`, ctx);
  vm.runInContext(modules.join('\n'), ctx);
  /* json : ramène une valeur du contexte isolé dans le contexte des tests (comparaisons deepEqual) */
  return {run: code => vm.runInContext(code, ctx), json: code => JSON.parse(vm.runInContext(`JSON.stringify(${code})`, ctx)), node};
}

test('référentiel : 38 communes, contours rattachés', () => {
  assert.equal(Object.keys(DATA.communes).length, 38);
  const codes = new Set(GEO.features.map(f => f.properties.code_insee));
  Object.keys(DATA.communes).forEach(c => assert.ok(codes.has(c), `contour absent : ${c}`));
});

test('chaque indicateur a une valeur NCPA à sa dernière année', () => {
  const a = app();
  for(const id of Object.keys(DATA.indicateurs)){
    if(DATA.indicateurs[id].rep === 'categories') continue;     // une catégorie n'a pas de valeur NCPA
    const v = a.run(`val(${JSON.stringify(id)}, NCPA)`);
    assert.ok(v !== null && !Number.isNaN(v), `NCPA sans valeur : ${id}`);
  }
});

test('agrégats NCPA : somme pour les effectifs, intervalle des communes pour les parts', () => {
  const a = app();
  const somme = a.run(`valeursCommunes('population').reduce((s, x) => s + x[1], 0)`);
  assert.equal(somme, a.run(`val('population', NCPA)`));
  for(const id of ['part_znieff1','part_znieff2','part_natura2000','part_protection_forte']){
    const [min, max, n] = a.run(`(() => { const v = valeursCommunes('${id}').map(x => x[1]); return [Math.min(...v), Math.max(...v), val('${id}', NCPA)] })()`);
    assert.ok(n >= min && n <= max, `${id} : NCPA ${n} hors [${min}, ${max}]`);
  }
  // une part NCPA recalculée sur l'union n'est pas la moyenne simple des parts communales
  const [moy, ncpa] = a.run(`(() => { const v = valeursCommunes('part_znieff2').map(x => x[1]); return [v.reduce((s, x) => s + x, 0) / v.length, val('part_znieff2', NCPA)] })()`);
  assert.notEqual(Math.round(moy * 10), Math.round(ncpa * 10));
});

test('classes de couleur : bornes croissantes, absence en gris', () => {
  const a = app();
  const cl = a.run(`classes(valeursCommunes('part_znieff1').map(x => x[1]))`);
  assert.ok(cl.length >= 2 && cl.length <= 6);   // 5 classes + la classe 0
  for(let i = 1; i < cl.length; i++) assert.ok(cl[i].min >= cl[i-1].max - 1e-9);
  assert.equal(a.run(`couleurDe(null, classes([1,2,3,4,5,6]))`), a.run('ABSENT'));
  assert.equal(a.run(`couleurDe(1, classes([1,2,3,4,5,6]))`), a.run('SEQ[0]'));
});

test('export CSV au format long : colonnes du plan, virgule décimale', () => {
  const a = app();
  const lignes = JSON.parse(a.run(`JSON.stringify(lignesLongues(['part_znieff1']))`));
  assert.deepEqual(lignes[0], ['code_insee','commune','theme','composante','id_action_pcaet','indicateur','annee','valeur','unite','statut','source','date_collecte']);
  assert.equal(lignes.length, 1 + 39);
  assert.ok(lignes.slice(1).every(l => !String(l[7]).includes('.')));
  assert.ok(a.run(`csv([['a','b;c']])`).startsWith('﻿a;"b;c"'));
});

test('chaque page se rend sans erreur', () => {
  const a = app();
  for(const p of ['synthese','carte','indicateurs','commune','atlas','rapport','pcaet','sources','donnees'])
    assert.doesNotThrow(() => a.run(`RENDU.${p}('', {})`), `page ${p}`);
  assert.doesNotThrow(() => a.run(`RENDU.commune('14117', {})`));
  assert.match(a.node('fiche-titre').textContent, /Cabourg/);
  assert.match(a.node('pcaet-p92').innerHTML, /Surfaces totales artificialisées/);
});

test('données à télécharger : hors du menu, liens stables, version lue sur GitHub', () => {
  assert.doesNotMatch(html.match(/<nav class="onglets"[\s\S]*?<\/nav>/)[0], /donnees/);
  assert.match(html.match(/<footer>[\s\S]*?<\/footer>/)[0], /href="#donnees"/);
  const a = app();
  const liens = () => [...a.node('donnees-fichiers').innerHTML.matchAll(/href="([^"]+)"/g)].map(m => m[1].split('/').pop());
  const version = {published_at: '2027-01-03T05:20:00Z', body: '| Table | Lignes |\r\n|---|--:|\r\n| valeurs | 58133 |\r\n| detail_dpe | 10166 |\r\n',
    assets: [{name: 'observatoire_ncpa.gpkg.zip', size: 3500000}, {name: 'observatoire_ncpa_indicateurs.xlsx', size: 2680000}]};
  a.run(`rendreDonnees(lireVersion(${JSON.stringify(version)}))`);
  assert.match(a.node('donnees-etat').innerHTML, /03\/01\/2027/);
  assert.deepEqual(liens(), ['observatoire_ncpa_indicateurs.xlsx', 'observatoire_ncpa.gpkg.zip']);   // un fichier absent n'est pas proposé
  assert.match(a.node('donnees-fichiers').innerHTML, /2,7 Mo/);
  assert.match(a.node('donnees-contenu').innerHTML, /Diagnostics[^<]*<\/td><td class="n">10\s166/);
  // GitHub muet : les trois liens restent ; aucune version : aucun lien mort
  a.run(`rendreDonnees({etat: 'inconnue'})`);
  assert.equal(liens().length, 3);
  a.run(`rendreDonnees({etat: 'aucune'})`);
  assert.equal(liens().length, 0);
  assert.match(a.node('donnees-etat').innerHTML, /Pas encore de version/);
});

test('données à télécharger : noms de fichiers identiques à ceux que publie base.py', () => {
  const py = ['base.py', 'excel.py'].map(f => fs.readFileSync(path.join(root, 'scripts', f), 'utf8')).join('\n');
  const noms = app().json('FICHIERS_DONNEES.map(x => x.f)');
  for(const n of noms) assert.ok(py.includes(n.replace('.zip', '')), `fichier jamais publié : ${n}`);
});

test('projet QGIS : mêmes noms et mêmes couleurs que la carte du site', () => {
  const py = fs.readFileSync(path.join(root, 'scripts/projet_qgis.py'), 'utf8').replace(/\r\n/g, '\n');
  const defs = app().json('Object.fromEntries(Object.entries(DEF_COUCHES).filter(([k]) => COUCHES[k]).map(([k, d]) => [k, {l: d.l, c: d.c, couleurs: d.couleurs || {}, libelles: d.libelles || {}}]))');
  for(const [k, d] of Object.entries(defs)){
    const bloc = py.match(new RegExp(`"couche_${k}": Couche\\(([\\s\\S]*?)\\),\\n    (?=    "|\\})`));
    assert.ok(bloc, `couche absente du projet QGIS : ${k}`);
    assert.ok(bloc[1].startsWith(`"${d.l}", "${d.c}"`), `nom ou couleur différents : ${k}`);
    for(const c of Object.keys(d.couleurs)) assert.ok(bloc[1].includes(`"${c}": ("${d.libelles[c]}", "${d.couleurs[c]}")`), `catégorie différente : ${k}, ${c}`);
  }
});

test('un seul onglet « Fiches et rapports » et un choix du type de document sur ses trois pages', () => {
  assert.equal((html.match(/<nav class="onglets"[\s\S]*?<\/nav>/)[0].match(/<button /g) || []).length, 6);
  assert.match(html, /data-p="commune" data-groupe="commune atlas rapport">Fiches et rapports</);
  assert.doesNotMatch(html, /data-p="(atlas|rapport)"/);
  for(const p of ['commune','atlas','rapport']){
    const sec = html.match(new RegExp(`<section class="page" id="p-${p}">\\s*<div class="choix-doc"[\\s\\S]*?</div>`));
    assert.ok(sec, `choix absent en haut de ${p}`);
    assert.match(sec[0], new RegExp(`data-doc="${p}" aria-pressed="true"`));
    assert.equal((sec[0].match(/aria-pressed="true"/g) || []).length, 1);
  }
  // impression : une case de marge remplie par la page supprime l'en-tête (date, titre) et le pied du navigateur ;
  // aucune date de construction dans les documents imprimés
  assert.match(html, /@page\{@top-left\{content:""\}@bottom-right\{content:counter\(page\)/);
  assert.doesNotMatch(html, /conseil-pdf|impression-date|atlas-pied/);
  const a = app();
  assert.ok(a.run(`ongletDe({dataset: {p: 'commune', groupe: 'commune atlas rapport'}}, 'rapport')`));
  assert.ok(!a.run(`ongletDe({dataset: {p: 'carte'}}, 'rapport')`));
});

test('PCAET : codes uniques, indicateurs liés connus, 25 indicateurs p. 92', () => {
  const codes = DATA.actions.map(x => x.code);
  assert.equal(new Set(codes).size, codes.length);
  DATA.actions.forEach(x => x.ind.forEach(i => assert.ok(DATA.indicateurs[i], `${x.code} → ${i}`)));
  assert.equal(DATA.p92.length, 25);
});

test('PCAET : avancement des actions affiché (données internes validées)', () => {
  const a = app();
  a.run(`RENDU.pcaet('', {}); D.actions[0].av = {s:'En cours', c:'Deux permanences par mois', d:'2026-11-30', srv:'Habitat'}; listeActions()`);
  const h = a.node('pcaet-axes').innerHTML;
  assert.match(h, /av-en-cours/);
  assert.match(h, /Deux permanences par mois/);
  assert.match(h, /30\/11\/2026/);
  assert.match(h, /à renseigner/);                       // les autres actions
  assert.ok(DATA.actions.every(x => 'av' in x), 'chaque action porte son avancement (ou null)');
});

test('PCAET : répartition et filtre par avancement', () => {
  const a = app();
  a.run(`RENDU.pcaet('', {}); D.actions[0].av = {s:'En cours', c:'', d:'', srv:''}; D.actions[1].av = {s:'Réalisée', c:'', d:'', srv:''}`);
  const b = a.run('barreAvancement(D.actions)');
  assert.match(b, /En cours : 1/);
  assert.match(b, /Réalisée : 1/);
  assert.match(b, new RegExp(`à renseigner : ${DATA.actions.filter(x => !x.av).length - 2}`));
  a.run(`FPC.av = 'En cours'; listeActions()`);
  assert.equal(a.node('pc-compte').textContent, '1 action');
  a.run(`FPC.av = ''; listeActions()`);
  assert.equal(a.node('pc-compte').textContent, '97 actions');
  assert.match(html, /<select id="pc-av">/);
});

test('PCAET : fiches du cahier 4 et objectifs chiffrés reliés à des séries', () => {
  assert.equal(DATA.actions.length, 97);
  DATA.actions.forEach(x => assert.ok(x.titre && x.mo !== undefined, `${x.code} sans fiche`));
  assert.equal(DATA.actions.filter(x => x.phare).length, 20);
  const inds = [...new Set(DATA.cibles.map(c => c.ind))];
  DATA.cibles.forEach(c => {
    assert.ok(DATA.indicateurs[c.ind], c.ind);
    assert.ok(DATA.valeurs[c.ind][DATA.ncpa][c.a0] != null, `${c.ind} : pas de valeur en ${c.a0}`);
  });
  const a = app();
  a.run(`RENDU.pcaet('', {})`);
  const cartes = a.node('pcaet-cibles').innerHTML;
  assert.equal((cartes.match(/class="carte-bloc trajectoire"/g) || []).length, inds.length);
  assert.match(cartes, /révisé en 2023, provisoire/);
  assert.doesNotMatch(cartes + a.node('pcaet-axes').innerHTML, /—|NaN|undefined/);
});

test('sémiologie : représentation cohérente avec la règle d\'agrégation', () => {
  for(const [id, i] of Object.entries(DATA.indicateurs)){
    assert.ok(['cercles','aplats','categories'].includes(i.rep), `${id} : rep ${i.rep}`);
    assert.equal(i.agr === 'categorie', i.rep === 'categories', id);
    if(['somme','distinct'].includes(i.agr)) assert.equal(i.rep, 'cercles', id);
    if(['union','ratio'].includes(i.agr)) assert.equal(i.rep, 'aplats', id);
  }
  assert.equal(DATA.indicateurs.radon.rep, 'aplats');
  assert.equal(DATA.indicateurs.nb_risques.rep, 'cercles');
  const r = DATA.indicateurs.rythme_enaf_vs_ref;
  assert.deepEqual([r.dec, r.seuils, r.pal], ['seuils', [25,50,100,200], 'divergente']);
  assert.equal(r.libSeuils.length, 5);
});

test('énergie : 5 secteurs depuis 2011, somme = électricité + gaz', () => {
  const a = app();
  const sect = ['residentiel','tertiaire','industrie','agriculture','non_affecte'].map(s => `conso_${s}_mwh`);
  sect.forEach(i => assert.equal(DATA.indicateurs[i]?.parent, 'conso_elec_gaz_mwh', i));
  assert.ok(DERNIERE('conso_elec_mwh') >= 2025);
  assert.deepEqual(a.json(`[annees('conso_elec_gaz_mwh')[0], derniere('conso_elec_gaz_mwh')]`), [2011, DERNIERE('conso_elec_mwh')]);
  const [s, t, e, g] = a.run(`[${sect.map(i => `val('${i}', NCPA, 2020)`).join('+')}, val('conso_elec_gaz_mwh', NCPA, 2020),
    val('conso_elec_mwh', NCPA, 2020), val('conso_gaz_mwh', NCPA, 2020)]`);
  assert.ok(Math.abs(s - t) <= t * 0.02 && Math.abs(e + g - t) <= t * 0.02);
});

test('ENAF : 5 destinations annuelles depuis 2011, somme = flux total', () => {
  const a = app();
  const dest = ['habitat','activite','mixte','infra','inconnu'].map(s => `conso_enaf_an_${s}_ha`);
  dest.forEach(i => assert.equal(DATA.indicateurs[i]?.parent, 'conso_enaf_ha', i));
  const fin = DERNIERE('conso_enaf_ha');
  assert.ok(fin >= 2024);
  assert.deepEqual(a.json(`[annees('${dest[0]}')[0], derniere('${dest[0]}')]`), [2011, fin]);
  for(const y of [2011, fin]){
    const [s, t] = a.run(`[${dest.map(i => `(val('${i}', NCPA, ${y}) ?? 0)`).join('+')}, val('conso_enaf_ha', NCPA, ${y})]`);
    assert.ok(Math.abs(s - t) <= 0.01, `${y} : ${s} ≠ ${t}`);
  }
});

test('découpage : jenks, classe 0 isolée, seuils de référence', () => {
  const a = app();
  const cl = a.json(`classes([0,0,0,1,2,3,10,11,12,50,52,200])`);
  assert.ok(cl[0].zero && cl[0].min === 0 && cl[0].max === 0);
  assert.ok(cl.length <= 6 && cl.slice(1).every((c, i, t) => i === 0 || c.min >= t[i-1].max));
  assert.equal(a.run(`couleurDe(0, classes([0,0,1,2,3,4,5,6]))`), a.run('ZERO'));
  assert.equal(a.run(`couleurDe(null, classes([1,2,3]))`), a.run('ABSENT'));
  const s = a.json(`classes([10,30,60,150,2165], {methode:'seuils', seuils:[25,50,100,200], palette:'divergente'})`);
  assert.deepEqual(s.map(c => c.couleur), a.json('DIV'));
  assert.equal(a.run(`couleurDe(50, classes([10,60], {methode:'seuils', seuils:[25,50,100,200], palette:'divergente'}))`), a.run('DIV[2]'));
  assert.equal(a.run(`classesInd('rythme_enaf_vs_ref', 2024)[1].lib`), '25 – 50 % : dans la trajectoire ZAN');
});

test('découpage : sans dispersion', () => {
  const a = app();
  const z = a.json(`classes([0,0,0,null])`);
  assert.equal(z.length, 1); assert.ok(z[0].zero);
  assert.equal(a.run(`classes([7,7,7]).length`), 1);
  assert.equal(a.run(`classes([null,null]).length`), 0);
});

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
  assert.deepEqual(a.json(`valeursLegende(5122)`), [5000, 2000, 500]);
  assert.deepEqual(a.json(`valeursLegende(0)`), []);
  // comptages : pas de fraction d'ICPE ; le maximum reste proche de la valeur réelle
  assert.deepEqual(a.json(`valeursLegende(4, true)`), [4, 2]);
  assert.deepEqual(a.json(`valeursLegende(31, true)`), [30, 10, 2]);
});

test('carte : adresse et compatibilité des anciens liens', () => {
  const a = app();
  // un seul indicateur, dessiné selon sa nature
  const icpe = DERNIERE('nb_icpe');
  const e1 = a.json(`(() => { const e = etatCarte({ind:'nb_icpe', annee:'${icpe}'}); return [e.ind, e.rep, e.aplats, e.cercles, e.an_c] })()`);
  assert.deepEqual(e1, ['nb_icpe', 'cercles', '', 'nb_icpe', icpe]);
  const e2 = a.json(`(() => { const e = etatCarte({ind:'part_znieff1', couches:'natura2000,icpe'}); return [e.rep, e.aplats, e.cercles, [...e.couches].sort()] })()`);
  assert.deepEqual(e2, ['aplats', 'part_znieff1', '', ['icpe','natura2000']]);
  // arrivée : population en cercles, aucune couche
  const d = a.json(`(() => { const e = etatCarte({}); return [e.ind, e.rep, [...e.couches]] })()`);
  assert.deepEqual(d, ['population', 'cercles', []]);
  assert.deepEqual(a.json(`paramsCarte(etatCarte({}))`), {});
  // liens à deux emplacements : le premier indicateur valide l'emporte
  assert.equal(a.run(`etatCarte({aplats:'rythme_enaf_vs_ref', cercles:'population'}).ind`), 'rythme_enaf_vs_ref');
  assert.equal(a.run(`etatCarte({aplats:'aucun', cercles:'nb_icpe'}).ind`), 'nb_icpe');
  assert.equal(a.run(`etatCarte({cercles:'conso_elec_mwh', an_c:'1990'}).annee`), DERNIERE('conso_elec_mwh'));
  assert.equal(a.run(`etatCarte({ind:'part_znieff1', decoupage:'seuils'}).decoupage`), 'defaut');
  assert.equal(a.run(`etatCarte({ind:'population', decoupage:'jenks'}).decoupage`), 'defaut');   // pas de classes en cercles
  const p = a.json(`paramsCarte(etatCarte({ind:'rythme_enaf_vs_ref', com:'14117', panneau:'replie'}))`);
  assert.deepEqual(p, {ind:'rythme_enaf_vs_ref', com:'14117', panneau:'replie'});
  assert.ok(a.run(`idsCarte().includes('population') && idsCarte().includes('part_znieff1')`));
  assert.ok(a.run(`idsPour('aplats').every(i => IND[i].rep === 'aplats')`));
  assert.ok(a.run(`idsPour('cercles').indexOf('conso_residentiel_mwh') === idsPour('cercles').indexOf('conso_elec_gaz_mwh') + 1`));
  assert.deepEqual(a.json(`enfants('conso_enaf_ha')`), ['habitat','activite','mixte','infra','inconnu'].map(s => `conso_enaf_an_${s}_ha`));
});

test('carte : légende et tiroir', () => {
  const a = app();
  const L = a.run(`htmlLegende(etatCarte({ind:'part_natura2000'}))`);
  assert.match(L, /Natura 2000/); assert.match(L, /<span class="classe-zero">0<\/span>/);
  assert.doesNotMatch(L, /Population/);
  assert.doesNotMatch(a.run(`htmlLegende(etatCarte({ind:'nb_icpe'}))`), /ZNIEFF|Donnée absente/);  // pas de bloc aplats
  const T = a.run(`htmlTiroir('14117', etatCarte({ind:'part_znieff2'}), [])`);
  assert.match(T, /Cabourg/); assert.match(T, /#commune\/14117/); assert.match(T, /<b>\d+<\/b> \/ 38/);
  assert.match(T, /Médiane des communes/);
  assert.match(a.run(`htmlTiroir('14117', etatCarte({ind:'conso_elec_mwh'}), [])`), new RegExp(`Évolution 2011–${DERNIERE('conso_elec_mwh')}[^]*<polyline`));
  // commune sans valeur : aucune exception, « n.d. »
  const code = a.run(`CODES.find(c => val('conso_gaz_mwh', c) == null) || ''`);
  if(code) assert.match(a.run(`htmlTiroir('${code}', etatCarte({ind:'conso_gaz_mwh'}), [])`), /n\.d\./);
  // partiel signalé
  const p = a.run(`CODES.find(c => statut('conso_elec_mwh', c)) || ''`);
  if(p) assert.match(a.run(`htmlTiroir('${p}', etatCarte({ind:'conso_elec_mwh'}), [])`), /partiel/);
  assert.doesNotThrow(() => a.run(`RENDU.carte('', {ind:'rythme_enaf_vs_ref', com:'14117'})`));
});

test('carte : infobulle de survol', () => {
  const a = app();
  const S = a.run(`htmlSurvol('14117', etatCarte({ind:'part_znieff2'}))`);
  assert.match(S, /<b>Cabourg<\/b>/); assert.match(S, /hab\./); assert.match(S, /rang \d+ sur 38 communes/);
  assert.ok(S.includes(a.run(`fmtU('part_znieff2', val('part_znieff2', '14117'))`)));
  const code = a.run(`CODES.find(c => val('conso_gaz_mwh', c) == null) || ''`);
  if(code) assert.match(a.run(`htmlSurvol('${code}', etatCarte({ind:'conso_gaz_mwh'}))`), /donnée absente/);
});

test('carte : propriétés exportées', () => {
  const a = app();
  const p = a.json(`proprietesExport('14117', etatCarte({ind:'part_znieff2'}))`);
  assert.equal(p.valeur, a.run(`val('part_znieff2', '14117')`));
  assert.equal(p.commune, 'Cabourg'); assert.equal(p.unite, '%'); assert.equal(p.indicateur, 'part_znieff2');
  const icpe = DERNIERE('nb_icpe');
  assert.equal(a.run(`nomExport(etatCarte({ind:'nb_icpe', annee:'${icpe}'}), 'png')`), `carte_nb_icpe_${icpe}.png`);
});

test('graphiques : composants SVG', () => {
  const a = app();
  a.run(`var g = document.createElement('div'); barresEmpilees(g, {annees: annees('conso_enaf_ha'), code: NCPA, unite: 'ha',
    series: ['habitat','activite','mixte','infra','inconnu'].map((s, i) => ({id: 'conso_enaf_an_' + s + '_ha', lib: s, couleur: PAL_DESTINATIONS[i]}))})`);
  assert.ok((a.run('g.innerHTML').match(/<rect class="seg"/g) || []).length >= 14 * 2);
  a.run(`var e = document.createElement('div'); barresEmpilees(e, {annees: annees('conso_elec_gaz_mwh'), code: NCPA, unite: 'MWh',
    series: enfants('conso_elec_gaz_mwh').map((id, i) => ({id, lib: id, couleur: PAL_SECTEURS[i]}))})`);
  if(a.run(`enfants('conso_elec_gaz_mwh').some(i => annees(i).some(y => statut(i, NCPA, y)))`)) assert.match(a.run('e.innerHTML'), /valeur partielle/);
  assert.match(a.run(`courbe('conso_elec_mwh')`), /<polyline/);
  assert.equal(a.run(`courbe('superficie_ha')`), '');
  assert.match(a.run(`courbe('population')`), /<polyline/);
  assert.deepEqual(a.json(`[annees('population')[0], annees('population_dgf')[0], annees('rapport_pop_dgf_municipale')[0]]`), [2006, 2018, 2018]);
  assert.ok(a.json(`val('rapport_pop_dgf_municipale', NCPA)`) > 1);
  assert.match(a.run(`phraseDGF(NCPA)`), /population DGF \d{4} <b>/);
  const v = a.json(`variation('conso_elec_mwh')`);
  assert.equal(v.debut, 2011); assert.equal(v.fin, DERNIERE('conso_elec_mwh'));
  assert.equal(a.run(`variation('superficie_ha')`), null);
  a.run(`var b = document.createElement('div'); barres100(b, [{lib:'ZNIEFF I', ind:'part_znieff1'}, {lib:'Natura 2000', ind:'part_natura2000'}])`);
  assert.match(a.run('b.innerHTML'), /ZNIEFF I/);
  a.run(`var p = document.createElement('div'); profil(p, '14117', idsPour('aplats'))`);
  assert.equal((a.run('p.innerHTML').match(new RegExp(`fill="${a.run('COUL_SEL')}"`, 'g')) || []).length, a.run(`idsPour('aplats').filter(i => val(i, '14117') != null).length`));
  a.run(`var c = document.createElement('div'); classement(c, 'conso_elec_gaz_mwh_hab', ${DERNIERE('conso_elec_gaz_mwh_hab')}, '14117', {limite: 12})`);
  assert.match(a.run('c.innerHTML'), /tout afficher/i);
  assert.equal((a.run('c.innerHTML').match(/<circle/g) || []).length, 12);
  a.run(`var t = document.createElement('div'); classement(t, 'conso_elec_gaz_mwh_hab', ${DERNIERE('conso_elec_gaz_mwh_hab')}, '14117', {centre: true})`);
  assert.equal((a.run('t.innerHTML').match(/<circle/g) || []).length, 7);
  a.run(`var k = document.createElement('div'); classement(k, 'population', derniere('population'), '14117', {centre: true, compact: true})`);
  assert.match(a.run('k.innerHTML'), /viewBox="0 0 348 /);   /* taille réelle du tiroir : texte non réduit */
  assert.equal(a.run(`PAL_SECTEURS.length + PAL_DESTINATIONS.length`), 10);
});

test('pages : graphiques de la synthèse, de la fiche commune et des indicateurs', () => {
  const a = app();
  a.run(`RENDU.synthese('', {mode: 'complet'})`);
  ['graph-energie', 'graph-enaf', 'graph-biodiv'].forEach(id => assert.match(a.node(id).innerHTML, /<svg|class="barre100"/, id));
  assert.match(a.node('graph-energie').innerHTML, /<svg/);
  assert.match(a.node('graph-enaf').innerHTML, /<svg/);
  const tuile = a.node('synthese-tuiles').innerHTML.split('<div class="tuile"').find(t => t.includes('data-ind="conso_elec_mwh"'));
  assert.match(tuile, /<polyline/);
  assert.match(tuile, /depuis 2011/);
  a.run(`RENDU.commune('14117', {})`);
  assert.match(a.node('fiche-profil').innerHTML, /<svg/);
  assert.match(a.node('fiche-energie').innerHTML, /<svg/);
  assert.match(a.node('fiche-enaf').innerHTML, /<svg/);
  assert.doesNotMatch(a.node('fiche-contenu').innerHTML, /class="position"/);
  a.run(`RENDU.indicateurs('', {ind: 'conso_enaf_ha'})`);
  const corps = a.node('t-ind-corps').innerHTML;
  assert.match(corps, /data-ind="conso_enaf_ha"[^]*?▸/);
  assert.doesNotMatch(corps, /conso_enaf_an_habitat_ha/);
  assert.match(a.node('detail-ind').innerHTML, /id="det-serie"/);
  assert.match(a.node('det-serie').innerHTML, /Habitat/);   /* nœud distinct dans le DOM simulé */
});

test('habitat, parc de véhicules et aléas : présents, bornés, agrégés', () => {
  const a = app();
  assert.ok(a.run(`THEME.habitat.v0`), 'thème habitat amorcé');
  for(const id of ['part_res_secondaires','part_rp_fioul','part_rp_avant_1971','part_dpe_fg','part_menages_sans_voiture',
                   'part_vp_rechargeables','part_vp_critair_3plus','part_rga_moyen_fort','part_eaip_ce','part_eaip_sm']){
    const v = a.json(`valeursCommunes('${id}').map(x => x[1]).filter(x => x != null)`);
    assert.ok(v.length >= 30, `${id} : ${v.length} communes renseignées`);
    assert.ok(v.every(x => x >= 0 && x <= 100), `${id} hors [0, 100]`);
  }
  // séries : logements aux trois recensements, voitures depuis 2011, dernière année provisoire et expliquée
  assert.deepEqual(a.json(`annees('nb_logements')`), [2012, 2017, 2023]);
  assert.equal(a.json(`annees('part_rp_avant_1971')`)[0], 2017);
  assert.equal(a.json(`annees('nb_vp')`)[0], 2011);
  assert.equal(a.run(`statut('nb_vp', NCPA)`), 'provisoire');
  assert.match(a.run(`badgeStatut('provisoire')`), /révise/);
  assert.equal(a.run(`val('nb_vp', NCPA)`), a.run(`valeursCommunes('nb_vp').reduce((s, x) => s + x[1], 0)`));
  // la fiche commune affiche le nouveau thème
  a.run(`RENDU.commune('14117', {})`);
  assert.match(a.node('fiche-contenu').innerHTML, /id="fiche-t-habitat"[^]*Passoires|résidences secondaires/i);
});

test('agriculture : RPG, bio, recensement agricole, croisements de la p. 92', () => {
  const a = app();
  assert.ok(a.run(`THEME.agriculture.v0`), 'thème agriculture amorcé');
  for(const id of ['part_rpg_territoire','part_prairies_perm','part_prairies_temp','part_cultures','part_bio']){
    const v = a.json(`valeursCommunes('${id}').map(x => x[1]).filter(x => x != null)`);
    assert.ok(v.length >= 30, `${id} : ${v.length} communes renseignées`);
    assert.ok(v.every(x => x >= 0 && x <= 100), `${id} hors [0, 100]`);
  }
  // les trois parts du RPG ne dépassent pas la surface déclarée
  for(const c of a.json('CODES')){
    const s = ['part_prairies_perm','part_prairies_temp','part_cultures'].map(i => a.run(`val('${i}', '${c}')`) || 0);
    assert.ok(s.reduce((x, y) => x + y, 0) <= 100.01, `${c} : parts du RPG > 100 %`);
  }
  // séries : RPG depuis 2015, retournements depuis 2016, bio sans 2024, SAU aux deux recensements
  assert.equal(a.json(`annees('surf_rpg_ha')`)[0], 2015);
  assert.equal(a.json(`annees('prairies_retournees_ha')`)[0], 2016);
  assert.ok(!a.json(`annees('part_bio')`).includes(2024), 'pas de campagne bio 2024');
  assert.deepEqual(a.json(`annees('sau_exploitations_ha')`), [2010, 2020]);
  for(const id of ['surf_rpg_ha','surf_bio_ha','prairies_retournees_ha','nb_exploitations'])
    assert.ok(Math.abs(a.run(`val('${id}', NCPA)`) - a.run(`valeursCommunes('${id}').reduce((s, x) => s + x[1], 0)`)) < 1, `${id} : NCPA ≠ somme`);
  // deux indicateurs de la p. 92 désormais suivis
  const p92 = a.json(`D.p92.filter(p => p.ind.includes('prairies_retournees_ha') || p.ind.includes('prairies_artif_2020_2023_ha')).length`);
  assert.equal(p92, 2);
  a.run(`RENDU.commune('14117', {})`);
  assert.match(a.node('fiche-contenu').innerHTML, /id="fiche-t-agriculture"[^]*Prairies permanentes/);
});

test('fiche commune : bandeau, distinctions, tableaux, navigation', () => {
  const a = app();
  a.run(`RENDU.commune('14117', {})`);
  const cles = a.node('fiche-cles').innerHTML;
  assert.match(cles, /Densité de population/);
  assert.match(cles, /data-ind="part_artif"/);
  assert.match(cles, /NCPA : <b>/);
  assert.match(cles, /médiane des communes : <b>/);     /* la population se compare à la médiane, pas au total */
  // distinctions : au plus 3 de chaque côté, et chacune vraiment parmi les 3 extrêmes
  const d = a.json(`distinctions('14117')`);
  assert.ok(d.hautes.length <= 3 && d.basses.length <= 3);
  for(const x of d.hautes) assert.ok(a.run(`valeursCommunes('${x.ind}').filter(y => y[1] != null && y[1] >= ${x.v}).length`) <= 3, x.ind);
  for(const x of d.basses) assert.ok(a.run(`valeursCommunes('${x.ind}').filter(y => y[1] != null && y[1] <= ${x.v}).length`) <= 3, x.ind);
  assert.match(a.node('fiche-distinct').innerHTML, /Ce qui distingue Cabourg/);
  // tableaux : évolution de la commune, liens vers la carte avec le tiroir ouvert, ancres du sommaire
  const t = a.node('fiche-contenu').innerHTML;
  assert.match(t, /<polyline/);
  assert.match(t, /href="#carte\?ind=part_artif&amp;com=14117"/);
  assert.match(t, /id="fiche-t-sols"/);
  assert.match(a.node('fiche-sommaire').innerHTML, /data-cible="fiche-t-sols"/);
  assert.match(a.node('fiche-profil').innerHTML, /<a href="#carte\?ind=/);
  assert.match(a.node('fiche-carte').innerHTML, /data-code="14117" class="sel"/);
  // navigation : voisines en boucle, recherche sans accents ni casse
  assert.equal(a.run(`voisine(CODES[0], -1)`), a.run(`CODES[CODES.length - 1]`));
  assert.equal(a.run(`voisine(CODES[0], 1)`), a.run(`CODES[1]`));
  assert.equal(a.run(`chercheCommune('cabourg')`), '14117');
  assert.equal(a.run(`chercheCommune('14117')`), '14117');
  assert.equal(a.run(`chercheCommune('zzz')`), null);
  // toutes les communes s'affichent sans erreur
  for(const c of a.json('CODES')) assert.doesNotThrow(() => a.run(`RENDU.commune('${c}', {})`), c);
});

test('profil : une valeur nulle sans dispersion reste au bord gauche', () => {
  const a = app();
  a.run(`var p = document.createElement('div'); profil(p, '14117', ['part_natura2000'])`);
  assert.equal(a.run(`val('part_natura2000', '14117')`), 0);
  const point = a.run('p.innerHTML').match(new RegExp(`<circle cx="([\\d.]+)"[^>]*fill="${a.run('COUL_SEL')}"`));
  assert.ok(point, 'marque de la commune');
  assert.equal(+point[1], 170);
});

test('revue : le tiroir suit les réglages de la carte', () => {
  const a = app();
  a.run(`RENDU.carte('', {ind: 'part_znieff1', com: '14117'})`);
  assert.match(a.node('carte-tiroir').innerHTML, /ZNIEFF de type I</);
  a.run(`reglerCarte({ind: 'part_znieff2'})`);
  assert.match(a.node('carte-tiroir').innerHTML, /ZNIEFF de type II/);
});

test('revue : Échap hors de la page carte ne touche pas au tiroir', () => {
  const a = app();
  a.run(`RENDU.carte('', {ind: 'part_znieff1', com: '14117'})`);
  a.run(`echapCarte({key: 'Escape'})`);           /* le contexte de test est sur la synthèse */
  assert.equal(a.run('ETAT.com'), '14117');
});

test('revue : la classe 0 garde une teinte à elle', () => {
  const a = app();
  const cl = a.json(`classes([0,0,0,1,2,3,10,11,12,50,52,200,300,400])`);
  assert.ok(cl[0].zero);
  assert.ok(cl.length <= 5, 'au plus 4 classes non nulles avec la classe 0');
  assert.ok(cl.slice(1).every(c => c.couleur !== a.run('SEQ[0]')));
  const z = a.json(`classesInd('part_znieff1')`);
  assert.ok(z[0].zero && z.slice(1).every(c => c.couleur !== a.run('SEQ[0]')));
});

test('revue : légende exportée, valeur partielle et communes sans donnée', () => {
  const a = app();
  a.run(`RENDU.carte('', {ind: 'conso_gaz_mwh'})`);
  const t = a.json(`lignesLegende(ETAT).map(l => l.s || '').join(' | ')`);
  assert.match(t, /communes? sans donnée/);
  assert.match(t, /partiel/);
});

test('export PNG : légende des couches affichées, catégories et couche hors échelle', () => {
  const a = app();
  a.run(`RENDU.carte('', {ind: 'aucun', couches: 'icpe,amenagements_cyclables,haies'})`);
  const l = a.json(`lignesCouches(ETAT, 10)`);
  const t = l.map(x => x.s).join(' | ');
  assert.equal(l[0].s, 'Couches');
  assert.match(t, /Installations classées/);
  assert.match(t, /Voie verte/);
  assert.match(t, /Haies \(bocage\) \(non visible à cette échelle\)/);
  assert.equal(l.find(x => x.s === 'Voie verte').f, 'ligne');
  assert.equal(a.json(`lignesCouches(etatCarte({}))`).length, 0);
});

test('revue : variation des tuiles signalée quand une borne est partielle', () => {
  const a = app();
  assert.match(a.run(`evolution('conso_gaz_mwh')`), /depuis 2011–13\*/);
  assert.match(a.run(`evolution('conso_gaz_mwh')`), /partielle/);
});

test('revue : variation lissée, écart absolu pour les petits effectifs et un départ négatif', () => {
  const a = app();
  // série longue (climat, depuis 1950) : moyennes de dix années
  const t = a.json(`variation('jours_chauds_25')`);
  assert.equal(t.k, 10); assert.match(t.periode, /^1950–59$/);
  // six années ou plus : moyennes de trois
  assert.equal(a.json(`variation('taux_charge_step')`).k, 3);
  // petits effectifs : écart en nombre, pas en pourcentage
  const n = a.json(`variation('nb_step_non_conformes')`);
  assert.equal(n.unite, ''); assert.doesNotMatch(a.run(`evolution('nb_step_non_conformes')`), /% depuis/);
  // départ négatif : écart dans l'unité, signe juste
  a.run(`D.valeurs.flux_carbone_tco2e[NCPA] = {2020: -100, 2023: -50}; ANNEES.flux_carbone_tco2e = [2020, 2023]`);
  const f = a.json(`variation('flux_carbone_tco2e')`);
  assert.equal(f.ecart, 50); assert.equal(f.unite, a.run(`IND.flux_carbone_tco2e.u`));
});

test('revue : adresse mal formée ou code de commune hérité', () => {
  const a = app();
  for(const [h, page] of [['#indicateurs?q=%E9', 'indicateurs'], ['#commune/%E9', 'commune'], ['#%', a.run('ACCUEIL')]]){
    a.run(`globalThis.location = {hash: ${JSON.stringify(h)}}`);
    assert.equal(a.json(`lireAdresse()`).page, page);
  }
  a.run(`globalThis.location = {hash: '#indicateurs?q=' + encodeURIComponent('a&ind=x')}`);
  assert.deepEqual(a.json(`lireAdresse()`).params, {q: 'a&ind=x'});
  assert.equal(a.run(`estCommune('constructor')`), false);
  assert.equal(a.run(`chercheCommune('constructor')`) === 'constructor', false);
  assert.equal(a.run(`estCommune('14117')`), true);
});

test('couches embarquées : zonages, zones humides, ICPE, recharge et covoiturage présents', () => {
  for(const k of ['zones_humides','znieff1','znieff2','natura2000','protection_forte','icpe','irve','covoiturage','amenagements_cyclables','baignade'])
    assert.ok(COUCHES[k] && COUCHES[k].features.length > 0, `couche vide : ${k}`);
  const a = app();
  // chaque couche est décrite (libellé, couleur, thème connu)
  for(const k of Object.keys(COUCHES))
    assert.ok(a.run(`!!(DEF_COUCHES['${k}'] && THEME[DEF_COUCHES['${k}'].t])`), `couche non décrite : ${k}`);
  assert.equal(a.run(`idCouche('irve')`), 'z-irve-points');
  assert.equal(a.run(`idCouche('znieff1')`), 'z-znieff1-aplat');
  assert.match(a.run(`DEF_COUCHES.irve.infobulle(COUCHES.irve.features[0].properties)`), /point.? de charge/);
  // lignes colorées par catégorie, images en ligne (haies) proposées sans être embarquées
  assert.equal(a.run(`idCouche('amenagements_cyclables')`), 'z-amenagements_cyclables-trait');
  assert.equal(a.run(`idCouche('haies')`), 'z-haies-tuiles');
  assert.ok(!COUCHES.haies && a.run(`clesCouches().includes('haies') && coucheConnue('haies')`));
  assert.deepEqual(a.json(`[...etatCarte({couches:'haies,inconnue'}).couches]`), ['haies']);
  assert.match(a.run(`htmlCouches(etatCarte({}))`), /Haies \(bocage\) <span class="muted petit">\(en ligne\)/);
});

test('carte : thème puis indicateur, couches regroupées par thème', () => {
  const a = app();
  // la liste des indicateurs ne montre que ceux du thème de l'indicateur choisi
  const opts = a.run(`optionsInd('nb_pdc_irve')`);
  assert.match(opts, /value="pdc_irve_1000hab"/);
  assert.doesNotMatch(opts, /value="part_znieff1"/);
  assert.match(a.run(`optionsTheme('nb_pdc_irve')`), /value="mobilite" selected/);
  assert.equal(a.run(`IND[premierInd('biodiversite')].t`), 'biodiversite');
  // couches : un groupe par thème, dans l'ordre des thèmes, compteur des couches affichées
  const h = a.run(`htmlCouches(etatCarte({couches:'irve,icpe'}))`);
  const groupes = [...h.matchAll(/data-groupe="([^"]+)"/g)].map(m => m[1]);
  assert.deepEqual(groupes, ['biodiversite', 'eau', 'littoral', 'risques', 'mobilite', 'nuisances', 'habitat', 'services', 'patrimoine']);
  assert.match(h, /Mobilité <span class="muted petit">· 1 affichée/);
  // le panneau rend les deux listes
  a.run(`ETAT = etatCarte({ind:'nb_pdc_irve'}); panneauCarte()`);
  const p = a.node('carte-panneau-corps').innerHTML;
  assert.match(p, /data-champ="theme"/);
  assert.match(p, /data-champ="ind"/);
});

test('eau, littoral, RGE, transports : indicateurs communaux et couches par catégorie', () => {
  const a = app();
  const com = id => a.json(`valeursCommunes('${id}').filter(x => x[1] != null).length`);
  // qualité de l'eau : seules les communes avec une station ont une valeur, NCPA = la plus dégradée
  for(const id of ['nitrates_rivieres_p90', 'phosphore_rivieres_p90', 'nitrates_nappes_moy']){
    const n = com(id);
    assert.ok(n > 0 && n < 38, `${id} : ${n} communes renseignées`);
    assert.equal(a.run(`Math.max(...valeursCommunes('${id}').map(x => x[1]).filter(x => x != null))`), a.run(`val('${id}', NCPA)`));
  }
  // érosion : la côte va de Merville-Franceville à Auberville, linéaire = profils × 50 m
  assert.ok(com('part_cote_recul_2000_2020') >= 4 && com('part_cote_recul_2000_2020') <= 8);
  assert.equal(a.run(`Math.round(val('km_cote_inec', NCPA) * 20)`), COUCHES.erosion_cotiere.features.length);
  assert.ok(a.run(`val('part_cote_recul_2000_2020', NCPA) > val('part_cote_recul_1950_2020', NCPA)`));
  // RGE au 1er janvier depuis 2016, domaines depuis la nomenclature de 2021
  assert.equal(a.json(`annees('nb_entreprises_rge')[0]`), 2016);
  assert.ok(a.json(`annees('nb_rge_enr')[0]`) >= 2021);
  // transports : lignes distinctes (NCPA ≤ somme des communes)
  assert.ok(a.run(`val('lignes_tc', NCPA) <= valeursCommunes('lignes_tc').reduce((s, x) => s + (x[1] || 0), 0)`));
  // couches : une catégorie connue par entité, infobulle rendue
  for(const k of ['stations_eau', 'erosion_cotiere', 'arrets_tc']){
    assert.ok(COUCHES[k]?.features.length > 0, `couche vide : ${k}`);
    const cats = a.json(`Object.keys(DEF_COUCHES.${k}.couleurs)`);
    COUCHES[k].features.forEach(f => assert.ok(cats.includes(f.properties.cat), `${k} : catégorie ${f.properties.cat}`));
    assert.ok(a.run(`DEF_COUCHES.${k}.infobulle(COUCHES.${k}.features[0].properties)`).length > 20);
  }
  assert.ok(COUCHES.rge?.features.length > 0);
  assert.match(a.run(`DEF_COUCHES.rge.infobulle(COUCHES.rge.features[0].properties)`), /<b>/);
  assert.match(a.run(`DEF_COUCHES.erosion_cotiere.infobulle({commune:'Cabourg', milieu:'Plages', taux_1950_2020:0.4, taux_2000_2020:-0.25, taux_2010_2020:null})`),
    /\+0,40 m\/an.*−0,25 m\/an.*n\.d\./);
  // pastille d'une couche de points à catégories : un disque partagé entre ses couleurs
  assert.match(a.run(`pictoCouche('arrets_tc')`), /conic-gradient/);
});

test('climat, air, GES : valeurs de NCPA seulement, hors carte et hors fiche commune', () => {
  const a = app();
  const territoriaux = Object.keys(DATA.indicateurs).filter(i => DATA.indicateurs[i].agr === 'territoire');
  assert.ok(territoriaux.includes('temp_moyenne_c') && territoriaux.includes('emissions_nox_t'));
  for(const i of territoriaux){
    assert.equal(a.json(`valeursCommunes('${i}').filter(x => x[1] != null).length`), 0, `${i} : valeur communale`);
    assert.ok(!a.run(`communal('${i}')`));
  }
  assert.ok(!a.json(`idsCarte()`).some(i => territoriaux.includes(i)));
  assert.equal(a.run(`etatCarte({ind:'temp_moyenne_c'}).ind`), 'population');
  // fiche commune : jamais dans les tableaux de la commune, seulement dans l'encadré « À l'échelle de NCPA »
  const fiche = a.run(`htmlTableaux('14117')`);
  const horsEncadre = fiche.replace(/<div class="echelle-ncpa">[\s\S]*?<\/div>/g, '');
  // (les NOx déclarés par l'industrie, IREP, sont connus par commune : seul l'inventaire d'Atmo est visé)
  assert.doesNotMatch(horsEncadre, /Température moyenne|data-ind="emissions_nox_t"/i);
  assert.match(fiche, /id="fiche-t-climat"[\s\S]*?<div class="echelle-ncpa">[\s\S]*?Température moyenne annuelle/);
  assert.match(fiche, /id="fiche-t-air"[\s\S]*?<div class="echelle-ncpa">[\s\S]*?oxydes d(&#39;|')azote/i);
  assert.doesNotMatch(fiche, /<tr class="cliquable" data-ind="temp_moyenne_c"/);
  // l'atlas propose aussi ces thèmes
  assert.ok(a.json(`themesAtlas()`).includes('climat'));
  // détail : courbe NCPA, pas de bouton carte ni de classement des communes
  a.run(`detailIndicateur('ecart_temp_1961_1990')`);
  const d = a.node('detail-ind').innerHTML;
  assert.doesNotMatch(d, /det-carte|det-rang/);
  assert.match(d, /NCPA seulement/);
  // climat : série longue, écart nul en moyenne sur 1961–1990
  assert.ok(a.json(`annees('temp_moyenne_c')[0]`) <= 1951);
  const ecart = a.run(`(() => { let s = 0; for(let y = 1961; y <= 1990; y++) s += val('ecart_temp_1961_1990', NCPA, y); return s / 30 })()`);
  assert.ok(Math.abs(ecart) < 0.01);
  // GES 2016 : par commune, somme des secteurs = total
  const s = a.run(`enfants('ges_teqco2').reduce((t, i) => t + val(i, NCPA), 0)`);
  assert.ok(Math.abs(s - a.run(`val('ges_teqco2', NCPA)`)) < 1);
  assert.equal(a.json(`valeursCommunes('ges_teqco2').filter(x => x[1] != null).length`), 38);
});

test('bruit : parts, logements exposés, voies classées par catégorie, couches', () => {
  const a = app();
  for(const i of ['part_bruit_lden55','part_bruit_ln50','part_bruit_depassement','part_secteurs_affectes_bruit']){
    assert.equal(DATA.indicateurs[i].rep, 'aplats', i);
    const [min, max, n] = a.run(`(() => { const v = valeursCommunes('${i}').map(x => x[1]); return [Math.min(...v), Math.max(...v), val('${i}', NCPA)] })()`);
    assert.ok(n >= min && n <= max && max <= 100, `${i} : NCPA ${n} hors [${min}, ${max}]`);
  }
  // le dépassement des valeurs limites est inclus dans la zone Lden ≥ 55 dB
  assert.ok(a.run(`val('part_bruit_depassement', NCPA)`) < a.run(`val('part_bruit_lden55', NCPA)`));
  assert.ok(a.run(`val('logements_bruit_depassement', NCPA)`) <= a.run(`val('logements_bruit_lden55', NCPA)`));
  const s = a.run(`valeursCommunes('logements_bruit_lden55').reduce((t, x) => t + x[1], 0)`);
  assert.equal(s, a.run(`val('logements_bruit_lden55', NCPA)`));
  const cat = a.run(`enfants('lineaire_voies_classees_km').reduce((t, i) => t + val(i, NCPA), 0)`);
  assert.ok(Math.abs(cat - a.run(`val('lineaire_voies_classees_km', NCPA)`)) < 0.1);
  assert.ok(COUCHES.bruit_lden.features.every(f => ['55','60','65','70','75'].includes(f.properties.cat)));
  assert.ok(COUCHES.classement_sonore.features.every(f => /^[1-5]$/.test(f.properties.cat)));
  assert.match(a.run(`pictoCouche('bruit_lden')`), /linear-gradient/);
  assert.match(a.run(`htmlTableaux('14225')`), /Nuisances et cadre de vie/);
});

test('atlas : couverture, sommaire, une fiche par commune, réglages dans l’adresse', () => {
  const a = app();
  a.run(`RENDU.atlas('', {})`);
  const doc = a.node('atlas-doc').innerHTML;
  assert.equal((doc.match(/<article class="atlas-page atlas-fiche"/g) || []).length, 38);
  assert.match(doc, /Atlas des communes/);
  assert.equal((doc.match(/data-ancre="atlas-c-/g) || []).length, 38);
  assert.doesNotMatch(doc, /id="fiche-t-/);              /* pas d'identifiants répétés 38 fois */
  assert.match(a.node('atlas-reglages').innerHTML, /data-champ="com" value="14117" checked/);
  // document allégé : fond du profil et contours définis une fois, lignes sans navigation, sans indentation
  assert.equal((doc.match(/id="profil-fond"/g) || []).length, 1);
  assert.equal((doc.match(/<use href="#profil-fond"\/>/g) || []).length, 38);
  assert.equal((doc.match(/<use href="#mini-fond"\/>/g) || []).length, 39);   /* couverture et 38 situations */
  assert.doesNotMatch(doc, /class="cliquable"|data-code=/);
  assert.doesNotMatch(doc.slice(doc.indexOf('<article')), /\n {2,}</);
  assert.ok(doc.length < 6e6, `atlas de ${Math.round(doc.length / 1024)} Ko`);
  // indicateurs de NCPA seulement : une page en tête d'atlas, pas d'encadré répété dans les fiches
  const ncpa = a.run(`themesNcpaAtlas(etatAtlas({})).length`);
  assert.ok(ncpa > 0);
  assert.equal((doc.match(/id="atlas-ncpa"/g) || []).length, 1);
  assert.equal((doc.match(/class="echelle-ncpa"/g) || []).length, ncpa);
  assert.ok(doc.indexOf('id="atlas-ncpa"') < doc.indexOf('<article'));
  assert.equal((doc.match(/data-ancre="atlas-ncpa"/g) || []).length, 1 + 38);   /* sommaire et chaque fiche */
  assert.doesNotMatch(doc.slice(doc.indexOf('<article')), /echelle-ncpa|À l'échelle de NCPA<\/b>/);
  a.run(`RENDU.atlas('', {com: '14117', themes: 'climat'})`);
  const climat = a.node('atlas-doc').innerHTML;
  assert.match(climat, /id="atlas-ncpa"/); assert.doesNotMatch(climat.slice(climat.indexOf('<article')), /<table>|Rang : 1/);
  a.run(`RENDU.atlas('', {com: '14117', themes: 'climat', sans: 'tableaux'})`);
  assert.doesNotMatch(a.node('atlas-doc').innerHTML, /atlas-ncpa/);
  // la fiche commune garde ses encadrés sous chaque thème
  assert.equal((a.run(`htmlTableaux('14117')`).match(/class="echelle-ncpa"/g) || []).length, ncpa);
  // fond partagé : toutes les communes dans le tapis ; chaque fiche ne trace que sa commune
  const fiche = a.run(`(() => { const p = document.createElement('div'); profil(p, '14117', idsPour('aplats'), {fond: 'profil-fond'}); return p.innerHTML })()`);
  const n = a.run(`idsPour('aplats').filter(communal).filter(i => val(i, '14117') != null && valeursCommunes(i, derniere(i)).some(x => x[1] != null)).length`);
  assert.equal((fiche.match(/<circle|<polygon/g) || []).length, n);
  assert.doesNotMatch(fiche, /stroke="#7E8A6A"/);
  const tapis = (a.run(`defsProfil(idsPour('aplats'))`).match(/M[\d.]+ [\d.]+v10/g) || []).length;
  assert.equal(tapis, a.run(`lignesProfil(idsPour('aplats')).lignes.reduce((s, l) => s + l.cv.filter(([, v]) => v <= l.hi).length, 0)`));
  // fiche commune : infobulle par commune, lien par ligne, sa commune hors du tapis
  const complet = a.run(`(() => { const p = document.createElement('div'); profil(p, '14117', idsPour('aplats'), {lien: ind => lienCarte(ind, '14117')}); return p.innerHTML })()`);
  assert.match(complet, /class="profil-lien"/);
  assert.doesNotMatch(complet, new RegExp(`<line[^>]*><title>${a.run(`esc(D.communes['14117'])`)} :`));
  // courbes : coordonnées entières, style dans la feuille de style
  assert.match(a.run(`courbe('population')`), /^<svg class="courbe" viewBox="0 0 180 40" preserveAspectRatio="none" aria-hidden="true"><polyline points="\d+,\d+( \d+,\d+)+"\/><circle cx="\d+" cy="\d+" r="3"\/><\/svg>$/);
  // sélection de communes et de thèmes, blocs retirés
  a.run(`RENDU.atlas('', {com: '14117,14225,99999', themes: 'nuisances', sans: 'profil'})`);
  const d2 = a.node('atlas-doc').innerHTML;
  assert.equal((d2.match(/atlas-fiche"/g) || []).length, 2);
  assert.match(d2, /Nuisances et cadre de vie/);
  assert.doesNotMatch(d2, /Occupation du sol et artificialisation<\/h3>/);
  assert.doesNotMatch(d2, /Profil parmi les 38 communes/);
  assert.match(d2, /Ce qui distingue Cabourg/);
  assert.deepEqual(a.json(`adresseAtlas(etatAtlas({com: '14117', sans: 'profil'}))`), {com: '14117', themes: '', sans: 'profil'});
  assert.deepEqual(a.json(`adresseAtlas(etatAtlas({}))`), {com: '', themes: '', sans: ''});
  a.run(`RENDU.atlas('', {com: 'aucune'})`);
  assert.match(a.node('atlas-doc').innerHTML, /Cocher au moins une commune/);
});

test('carbone (ALDO) : stock détaillé, flux signé, cercles signés', () => {
  const a = app();
  const stock = a.run(`val('stock_carbone_tc', NCPA)`);
  const detail = a.run(`enfants('stock_carbone_tc').reduce((t, i) => t + val(i, NCPA), 0)`);
  assert.ok(Math.abs(detail - stock) / stock < 0.001, `détail ${detail} ≠ stock ${stock}`);
  assert.equal(a.json(`valeursCommunes('stock_carbone_tc').filter(x => x[1] != null).length`), 38);
  // flux = forêts + changements d'occupation + produits bois ; au moins une commune déstocke
  const f = id => a.run(`val('${id}', NCPA)`);
  assert.ok(Math.abs(f('flux_carbone_forets_tco2e') + f('flux_carbone_changements_tco2e') + f('flux_carbone_produits_bois_tco2e') - f('flux_carbone_tco2e')) < 1);
  const neg = a.json(`valeursCommunes('flux_carbone_tco2e').filter(x => x[1] < 0).map(x => x[0])`);
  assert.ok(neg.length > 0);
  // cercles signés : un flux négatif garde un cercle, de la couleur « émission », légende à deux entrées
  assert.ok(a.run(`signe('flux_carbone_tco2e')`) && !a.run(`signe('stock_carbone_tc')`));
  assert.ok(a.run(`rayon('flux_carbone_tco2e', val('flux_carbone_tco2e', '${neg[0]}'))`) > 0);
  const leg = a.run(`htmlLegende(etatCarte({ind:'flux_carbone_tco2e'}))`);
  assert.match(leg, /Émission nette/);
  assert.match(leg, /Séquestration nette/);
  // par hectare : palette divergente inversée, les verts pour la séquestration
  const cl = a.json(`classesInd('flux_carbone_tco2e_ha')`);
  assert.equal(cl[cl.length - 1].couleur, '#3F5F2C');
});

test('assainissement : stations comptées dans leur commune, couche et raccordements', () => {
  const a = app();
  const somme = id => a.run(`valeursCommunes('${id}').reduce((t, x) => t + (x[1] || 0), 0)`);
  for(const id of ['nb_step', 'capacite_step_eh', 'charge_max_step_eh', 'nb_step_non_conformes'])
    assert.equal(somme(id), a.run(`val('${id}', NCPA)`), id);
  const taux = a.run(`val('taux_charge_step', NCPA)`);
  assert.ok(Math.abs(taux - a.run(`val('charge_max_step_eh', NCPA) / val('capacite_step_eh', NCPA) * 100`)) < 0.1);
  // communes sans station : capacité 0, taux absent (absence ≠ zéro)
  const sans = a.json(`valeursCommunes('capacite_step_eh').filter(x => x[1] === 0).map(x => x[0])`);
  assert.ok(sans.length > 0 && a.run(`val('taux_charge_step', '${sans[0]}')`) === null);
  assert.equal(a.run(`IND.nb_communes_raccordees.agr`), 'territoire');
  const st = COUCHES.step.features;
  assert.ok(st.length >= a.run(`val('nb_step', NCPA)`));
  assert.ok(st.every(x => ['conforme', 'non_conforme', 'inconnue'].includes(x.properties.cat)));
  assert.match(a.run(`DEF_COUCHES.step.infobulle(${JSON.stringify(st[0].properties)})`), /Communes de NCPA raccordées/);
});

test('patrimoine : monuments, espaces protégés en union, couches', () => {
  const a = app();
  const somme = id => a.run(`valeursCommunes('${id}').reduce((t, x) => t + (x[1] || 0), 0)`);
  for(const id of ['nb_monuments_historiques', 'nb_lieux_culturels', 'logements_espaces_patrimoniaux', 'nb_dpe_espaces_patrimoniaux'])
    assert.equal(somme(id), a.run(`val('${id}', NCPA)`), id);
  assert.equal(a.run(`val('nb_mh_classes', NCPA) + val('nb_mh_inscrits', NCPA)`), a.run(`val('nb_monuments_historiques', NCPA)`));
  // l'union des espaces protégés couvre au moins chacune de ses familles, sans dépasser leur somme
  const u = a.run(`val('part_espaces_patrimoniaux', NCPA)`);
  const fam = ['part_abords_mh', 'part_sites_classes', 'part_sites_inscrits', 'part_spr'].map(i => a.run(`val('${i}', NCPA)`));
  assert.ok(fam.every(x => x <= u + 0.01) && u <= fam.reduce((t, x) => t + x, 0) + 0.01);
  const mh = COUCHES.monuments_historiques.features;
  assert.equal(mh.length, a.run(`val('nb_monuments_historiques', NCPA)`));
  assert.ok(mh.every(x => ['classe', 'inscrit'].includes(x.properties.cat)));
  assert.match(a.run(`DEF_COUCHES.monuments_historiques.infobulle(${JSON.stringify(mh[0].properties)})`), /notice Mérimée/);
  for(const k of ['abords_mh', 'sites_proteges', 'spr', 'unites_paysageres', 'lieux_culture'])
    assert.ok(COUCHES[k]?.features.length > 0, k);
  const cats = new Set(COUCHES.unites_paysageres.features.map(x => x.properties.cat));
  assert.ok([...cats].every(c => c in a.json('DEF_COUCHES.unites_paysageres.couleurs')));
});

test('spécialisation agricole : catégories en aplats, répartition au lieu du rang', () => {
  const a = app();
  const I = 'specialisation_agricole', d = DATA.indicateurs[I];
  assert.equal(d.rep, 'categories');
  assert.equal(d.seuils.length, d.libSeuils.length); assert.equal(d.seuils.length, d.pal.length);
  // toutes les communes ont une catégorie déclarée, NCPA n'en a pas
  const vals = a.json(`valeursCommunes('${I}').map(x => x[1])`);
  assert.equal(vals.filter(v => v != null).length, 38);
  vals.forEach(v => assert.ok(d.seuils.includes(v), `code inconnu ${v}`));
  assert.equal(a.run(`val('${I}', NCPA)`), null);
  // classes : une par catégorie présente, 38 communes en tout, « sans exploitation » en dernier
  const cl = a.json(`classesInd('${I}')`);
  assert.equal(cl.reduce((s, c) => s + c.n, 0), 38);
  cl.forEach(c => assert.equal(c.min, c.max));
  for(let k = 1; k < cl.length; k++) if(cl[k].min !== 0) assert.ok(cl[k - 1].n >= cl[k].n || cl[k - 1].min === 0);
  if(cl.some(c => c.min === 0)) assert.equal(cl[cl.length - 1].min, 0);
  // couleur exacte de chaque commune, libellé en guise de valeur, pas de rang
  const code = Object.keys(DATA.communes).find(c => DATA.valeurs[I][c][2020] === 4700);
  assert.equal(a.run(`couleurDe(4700, classesInd('${I}'))`), d.pal[d.seuils.indexOf(4700)]);
  assert.equal(a.run(`fmtInd('${I}', 4700)`), 'Bovin mixte');
  assert.equal(a.run(`fmtU('${I}', 4700)`), 'Bovin mixte');
  assert.equal(a.run(`rangDe('${I}', '${code}')`), null);
  // carte : aplats sans découpage, légende avec le nombre de communes, sans ligne NCPA
  const e = a.json(`etatCarte({ind:'${I}', decoupage:'quantiles'})`);
  assert.equal(e.aplats, I); assert.equal(e.cercles, ''); assert.equal(e.decoupage, 'defaut');
  const L = a.run(`htmlLegende(etatCarte({ind:'${I}'}))`);
  assert.match(L, /Bovin mixte <span class="muted">\(\d+\)<\/span>/); assert.doesNotMatch(L, /NCPA :/);
  assert.match(a.run(`htmlSurvol('${code}', etatCarte({ind:'${I}'}))`), /Bovin mixte/);
  const T = a.run(`htmlTiroir('${code}', etatCarte({ind:'${I}'}))`);
  assert.match(T, /class="repartition compacte"/); assert.match(T, /<tr class="sel">/); assert.match(T, /Exploitations/);
  assert.doesNotMatch(T, /Rang parmi|Médiane/);
  assert.equal(a.json(`proprietesExport('${code}', etatCarte({ind:'${I}'}))`).categorie, 'Bovin mixte');
  assert.doesNotThrow(() => a.run(`RENDU.carte('', {ind:'${I}', com:'${code}'})`));
  assert.doesNotMatch(a.node('carte-panneau-corps').innerHTML, /data-champ="decoupage"/);
  // ailleurs : catalogue, fiche commune, rapport
  assert.match(a.run(`ligneIndicateur('${I}', 0, false)`), /communes\)/);
  assert.match(a.run(`htmlTableaux('${code}', {themes:['agriculture']})`), /Bovin mixte<\/b>/);
  const R = a.run(`htmlTableauRapport('agriculture', {blocs:['communes']})`);
  assert.match(R, /Spécialisation agricole/); assert.doesNotMatch(R, /4[ \u202f]700/);
  // répartition : les exploitations des catégories font le total NCPA
  const rep = a.run(`htmlRepartition('${I}')`);
  const exploit = [...rep.matchAll(/<td class="n">(\d+)<\/td><td class="n">([\d\s\u202f]+)<\/td>/g)].map(m => Number(m[2].replace(/\D/g, '')));
  assert.equal(exploit.reduce((s, x) => s + x, 0), a.run(`val('nb_exploitations', NCPA, 2020)`));
});

test('carte : aucune analyse, limites communales seules', () => {
  const a = app();
  const e = a.json(`(() => { const e = etatCarte({ind:'aucun', couches:'icpe', com:'14117'}); return [e.ind, e.aplats, e.cercles, [...e.couches], e.com] })()`);
  assert.deepEqual(e, ['', '', '', ['icpe'], '14117']);
  assert.deepEqual(a.json(`paramsCarte(etatCarte({ind:'aucun', couches:'icpe'}))`), {ind:'aucun', couches:'icpe'});
  // ancien lien à deux emplacements vides
  assert.equal(a.run(`etatCarte({aplats:'aucun', cercles:'aucun'}).ind`), '');
  assert.match(a.run(`optionsTheme('')`), /<option value="" selected>Aucune analyse/);
  assert.match(a.run(`optionsTheme('part_znieff1')`), /<option value="" >Aucune analyse/);
  assert.match(a.run(`htmlLegende(etatCarte({ind:'aucun'}))`), /limites communales seules/);
  assert.match(a.run(`htmlSurvol('14117', etatCarte({ind:'aucun'}))`), /<b>Cabourg<\/b>/);
  const T = a.run(`htmlTiroir('14117', etatCarte({ind:'aucun'}), ['<b>ICPE</b>'])`);
  assert.match(T, /Cabourg/); assert.match(T, /Sous le point cliqué/); assert.match(T, /#commune\/14117/);
  assert.doesNotMatch(T, /Rang parmi/);
  assert.equal(a.run(`nomExport(etatCarte({ind:'aucun'}), 'png')`), 'carte_communes.png');
  assert.deepEqual(a.json(`proprietesExport('14117', etatCarte({ind:'aucun'}))`), {code_insee:'14117', commune:'Cabourg'});
  assert.doesNotThrow(() => a.run(`RENDU.carte('', {ind:'aucun', com:'14117'})`));
  assert.match(a.node('carte-panneau-corps').innerHTML, /Aucune analyse/);
  assert.doesNotMatch(a.node('carte-panneau-corps').innerHTML, /data-champ="ind"/);
});

test('rapport NCPA : thèmes au choix, contenu, réglages dans l’adresse', () => {
  const a = app();
  a.run(`RENDU.rapport('', {})`);
  const doc = a.node('rapport-doc').innerHTML;
  const n = a.run(`themesRapport().length`);
  assert.equal((doc.match(/class="atlas-page rapport-theme"/g) || []).length, n);
  assert.match(doc, /Rapport d'ensemble/); assert.match(doc, /id="rapport-sources"/);
  assert.match(doc, /Plus forte/); assert.match(doc, /class="rapport-qui"/);
  // graphiques : énergie par secteur, ENAF par destination
  assert.match(doc, /Électricité et gaz[^<]*, par secteur|par secteur/);
  // chaque graphique a son emplacement, dessiné en place après insertion (infobulles de survol conservées)
  const places = (doc.match(/<div class="graph" data-graphe="\d+"><\/div>/g) || []).length;
  assert.ok(places > 0); assert.equal(places, a.run(`RAPPORT_GRAPHES.length`));
  for(let i = 0; i < places; i++){
    const svg = a.run(`(() => { const el = document.createElement('div'); RAPPORT_GRAPHES[${i}].dessin(el); return el.innerHTML })()`);
    assert.match(svg, /<svg|class="barre100"|class="repartition"/, `graphique ${i} vide`);
  }
  assert.match(a.node('rapport-reglages').innerHTML, /data-champ="theme" value="sols" checked/);
  // tous les indicateurs d'un thème, détails compris
  a.run(`RENDU.rapport('', {themes: 'energie,inconnu', sans: 'communes,sources'})`);
  const d2 = a.node('rapport-doc').innerHTML;
  assert.equal((d2.match(/rapport-theme"/g) || []).length, 1);
  assert.equal((d2.match(/<tr( class="enfant")?><td>/g) || []).length, a.run(`idsRapport('energie').length`));
  assert.doesNotMatch(d2, /Plus forte/); assert.doesNotMatch(d2, /id="rapport-sources"/);
  assert.match(d2, /<span class="muted">dont <\/span>/);
  // climat : valeur de NCPA seulement, pas de dispersion
  a.run(`RENDU.rapport('', {themes: 'climat'})`);
  assert.match(a.node('rapport-doc').innerHTML, /valeur de NCPA seulement/);
  assert.match(a.node('rapport-doc').innerHTML, /Écart de température/);
  assert.deepEqual(a.json(`adresseRapport(etatRapport({themes: 'sols', sans: 'graphiques'}))`), {themes: 'sols', sans: 'graphiques'});
  assert.deepEqual(a.json(`adresseRapport(etatRapport({}))`), {themes: '', sans: ''});
  a.run(`RENDU.rapport('', {themes: 'aucun'})`);
  assert.match(a.node('rapport-doc').innerHTML, /Cocher au moins un thème/);
  a.run(`RENDU.rapport('', {sans: 'cles,graphiques,tableaux'})`);
  assert.match(a.node('rapport-doc').innerHTML, /Cocher au moins un contenu/);
});

test('export HTML : infobulles portables, page autonome, boutons des trois documents', () => {
  const a = app();
  // le texte de l'infobulle est écrit dans le graphique : il survit à la copie du document
  a.run(`var h = document.createElement('div'); histogramme(h, 'population', annees('population').map(x => ({x, y: val('population', NCPA, x)})))`);
  assert.equal((a.run('h.innerHTML').match(/ data-info="/g) || []).length, a.run(`annees('population').length`));
  assert.match(a.run('h.innerHTML'), /data-info="&lt;b&gt;\d{4}&lt;\/b&gt; · [^"]+" data-y="\d+(\.\d)?"/);
  a.run(`var e = document.createElement('div'); empileParent(e, 'conso_enaf_ha')`);
  assert.match(a.run('e.innerHTML'), /data-info="&lt;b&gt;\d{4}&lt;\/b&gt; · total [^"]*&lt;br&gt;/);
  // page complète, styles qui ne peuvent pas refermer leur balise
  const page = a.run(`pageHtmlAutonome({titre: "Rapport d'ensemble NCPA", corps: '<section class="page on" id="p-rapport">doc</section>',
    styles: 'body{color:red}</style></script>', logo: 'data:image/png;base64,AA', lien: 'https://exemple.org/#rapport',
    extrait: '10/12/2026', construit: {date: '2026-12-09', version: 'abc1234'}})`);
  assert.match(page, /^<!DOCTYPE html>\n<html lang="fr">/);
  assert.match(page, /<title>Rapport d&#39;ensemble NCPA · Observatoire environnemental NCPA<\/title>/);
  assert.equal((page.match(/<\/style>/g) || []).length, 2);
  assert.equal((page.match(/<\/script>/g) || []).length, 1);
  assert.match(page, /Extrait le 10\/12\/2026 · données du 09\/12\/2026/);
  assert.match(page, /<a href="https:\/\/exemple.org\/#rapport" target="_blank"/);
  assert.match(page, /<section class="page on" id="p-rapport">doc<\/section>/);
  assert.doesNotMatch(page, /—/);
  // le script recopié fonctionne seul, sans aucune fonction ni donnée du site
  const script = page.match(/<script>\n([\s\S]*?)\n<\/script>/)[1];
  assert.match(script, /^\(function infobullesSvg\(racine\)/);
  const ecouteurs = {}, boite = {children: [], appendChild(x){ this.children.push(x) }, getBoundingClientRect: () => ({left: 0, width: 320})};
  const cible = {ownerSVGElement: {parentNode: boite, viewBox: {baseVal: {width: 640}}},
    getAttribute: n => ({'data-info': '<b>2020</b> · 12 ha', 'data-y': '100'})[n], getBoundingClientRect: () => ({left: 100, width: 20})};
  vm.runInContext(script, vm.createContext({document: {addEventListener: (t, f) => { ecouteurs[t] = f },
    createElement: () => ({style: {}, classList: {contains: () => true}})}}));
  ecouteurs.mousemove({target: {closest: () => cible}});
  const tip = boite.children[0];
  assert.equal(tip.innerHTML, '<b>2020</b> · 12 ha');
  assert.equal(tip.style.left, '110px'); assert.equal(tip.style.top, '50px'); assert.equal(tip.style.opacity, 1);
  tip.offsetWidth = 260;                                  // infobulle large : elle reste dans le cadre (320 px)
  ecouteurs.mousemove({target: {closest: () => cible}});
  assert.equal(tip.style.left, '130px');
  ecouteurs.mousemove({target: {closest: () => null}});
  assert.equal(tip.style.opacity, 0);
  // aucun module n'écrit la balise fermante en clair : elle fermerait le script du site
  modules.forEach(m => assert.doesNotMatch(m, /<\/script/i));
  // un bouton par document, nom de fichier sans accent ni espace
  for(const p of ['commune', 'atlas', 'rapport'])
    assert.match(html, new RegExp(`<section class="page" id="p-${p}">[\\s\\S]*?data-export-html="${p}"[\\s\\S]*?</section>`), p);
  assert.equal(a.run(`nomFichier("Saint-Vaast-en-Auge l'Été")`), 'saint-vaast-en-auge-l-ete');
  a.run(`RENDU.commune('14117')`);
  assert.equal(a.run(`EXPORT_HTML.commune.nom()`), 'fiche-' + a.run(`nomFichier(D.communes['14117'])`));
});

test('ORECAN : énergies hors ORE, chaleur renouvelable, historiques GES et photovoltaïque, NCPA seulement', () => {
  const a = app();
  const ids = Object.keys(DATA.indicateurs).filter(i => /^(conso_petrole|conso_bois|conso_autres|prod_chaleur|chaleur_|nb_foyers_bois|nb_pac|nb_chaufferies|surface_solaire|prod_pv_orecan|puissance_pv_orecan|nb_installations_pv_orecan|ges_orecan)/.test(i));
  assert.equal(ids.length, 35);
  ids.forEach(i => assert.equal(a.run(`communal('${i}')`), false, i));
  // les détails se somment au total, chaque année
  for(const p of ['ges_orecan_teqco2', 'prod_chaleur_enr_mwh', 'conso_petrole_mwh']){
    for(const y of a.json(`annees('${p}')`)){
      const s = a.run(`enfants('${p}').reduce((t, i) => t + (val(i, NCPA, ${y}) || 0), 0)`);
      assert.ok(Math.abs(s - a.run(`val('${p}', NCPA, ${y})`)) <= 1, `${p} ${y}`);
    }
  }
  assert.equal(a.json(`annees('ges_orecan_teqco2')[0]`), 2005);
  assert.equal(a.json(`annees('prod_chaleur_enr_mwh')[0]`), 2004);
  // les sources déjà en place ne bougent pas : CITEPA 2016 par commune, ODRÉ par commune
  assert.deepEqual(a.json(`annees('ges_teqco2')`), [2016]);
  assert.equal(a.run(`communal('puissance_pv_kw')`), true);
  // synthèse : deux graphiques, axe des GES en kilotonnes
  a.run(`RENDU.synthese('', {mode: 'complet'})`);
  assert.match(a.node('graph-ges').innerHTML, /<svg[\s\S]*kt éq\. CO₂/);
  assert.match(a.node('graph-chaleur').innerHTML, /<svg[\s\S]*GWh/);
  assert.match(a.node('synthese-tuiles').innerHTML, /data-ind="conso_petrole_mwh"/);
});

test('flux d’énergie : totaux des indicateurs, dessin complet, réglages, rapport', () => {
  const a = app();
  const ans = a.json('ANNEES_FLUX');
  assert.deepEqual(ans, a.json(`annees('conso_energie_orecan_mwh')`));
  // énergies et secteurs tous connus du dessin : aucun flux perdu en route
  for(const [, e, s] of DATA.fluxEnergie){
    assert.ok(a.run(`FLUX_ENERGIES.some(x => x.id === ${JSON.stringify(e)})`), e);
    assert.ok(a.run(`FLUX_SECTEURS.some(x => x.id === ${JSON.stringify(s)})`), s);
  }
  for(const y of ans){
    assert.equal(a.run(`totalFlux(fluxDe(${y})) * 1000`), a.run(`val('conso_energie_orecan_mwh', NCPA, ${y})`), `total ${y}`);
    const part = a.run(`totalFamille(fluxDe(${y}), 'fossile') / totalFlux(fluxDe(${y})) * 100`);
    assert.ok(Math.abs(part - a.run(`val('part_conso_fossile', NCPA, ${y})`)) < 0.01, `part fossile ${y}`);
    for(const hors of [false, true]) for(const W of [300, 900]){
      const svg = a.run(`svgFlux(${y}, {hors: ${hors}, W: ${W}})`);
      assert.equal((svg.match(/<path class="flux /g) || []).length, a.run(`fluxDe(${y}, ${hors}).length`));
      assert.doesNotMatch(svg, /NaN|undefined|Infinity/);
      assert.equal(/Industrie/.test(svg), !hors);
    }
  }
  // synthèse : dernière année par défaut, constat en titre, tableau ; puis une autre année hors industrie
  a.run(`RENDU.synthese('', {mode: 'complet'})`);
  assert.match(a.node('flux-titre').textContent, /^\d+ % de l'énergie consommée est fossile$/);
  assert.match(a.node('flux-sous-titre').textContent, new RegExp(`, ${ans.at(-1)} : `));
  assert.match(a.node('graph-flux').innerHTML, /class="legende"[^]*<svg class="sankey"/);
  assert.match(a.node('flux-table').innerHTML, /Produits pétroliers[^]*Total/);
  a.node('flux-annee').value = String(ans[0]); a.node('flux-hors-industrie').checked = true;
  a.run('grapheFlux()');
  assert.match(a.node('flux-titre').textContent, /hors industrie est fossile$/);
  assert.match(a.node('flux-sous-titre').textContent, new RegExp(`, ${ans[0]} : `));
  assert.equal(a.node('flux-note-industrie').hidden, true);
  assert.doesNotMatch(a.node('flux-table').innerHTML, /Industrie/);
  // rapport : en tête des graphiques du thème, pleine largeur
  a.run(`RENDU.rapport('', {themes: 'energie'})`);
  assert.match(a.node('rapport-doc').innerHTML, /rapport-graphes"><div class="rapport-graphe large"><h3>Consommation d&#39;énergie finale/);
});

test('climat futur : projections de NCPA, à part des indicateurs observés', () => {
  const a = app();
  // tout ce qui est publié est dessiné, sans se mêler aux indicateurs (2100 y serait la dernière année connue)
  assert.deepEqual(a.json('CLIMAT_FUTUR.map(i => i.id)').sort(), Object.keys(DATA.climatFutur).sort());
  assert.equal(Object.keys(DATA.climatFutur).length, 5);
  for(const [id, P] of Object.entries(DATA.climatFutur)){
    assert.ok(!DATA.indicateurs[id], id);
    assert.deepEqual(P.map(p => p[0]), ['1976-2005', '2030', '2050', '2100']);
    const i = `CLIMAT_FUTUR.find(x => x.id === '${id}')`, svg = a.run(`svgFutur(${i})`);
    assert.doesNotMatch(svg, /NaN|undefined|Infinity|null/);
    assert.equal((svg.match(/<circle /g) || []).length, 4);
    assert.equal((svg.match(/data-info=/g) || []).length, 4);
    const [min, max] = a.json(`echelleFutur(${i}, futurDe('${id}'))`);
    P.flatMap(p => p.slice(1)).filter(v => v != null).forEach(v => assert.ok(v >= min && v <= max, `${id} ${v}`));
  }
  a.run(`RENDU.synthese('', {mode: 'complet'})`);
  assert.match(a.node('futur-titre').textContent, /^Climat futur : des étés plus chauds de \d,\d °C vers 2100$/);
  assert.equal((a.node('graph-futur').innerHTML.match(/<svg class="futur"/g) || []).length, 5);
  assert.match(a.node('futur-table').innerHTML, /Nuits chaudes par an[^]*\(\d+ à \d+\)/);
  assert.match(a.node('synthese-tuiles').innerHTML, /data-cible="bloc-futur"/);
  // rapport : graphique en tête du thème, source citée ; ni l'un ni l'autre dans un autre thème
  a.run(`RENDU.rapport('', {themes: 'climat'})`);
  assert.match(a.node('rapport-doc').innerHTML, /rapport-graphe large"><h3>Climat futur[^]*Climadiag Commune\), diffusion Ecolab/);
  a.run(`RENDU.rapport('', {themes: 'energie'})`);
  assert.doesNotMatch(a.node('rapport-doc').innerHTML, /Climadiag/);
  a.run(`RENDU.sources()`);
  assert.match(a.node('sources-table').innerHTML, /source-climadiag[^]*?<td class="n">5<\/td>/);
});

test('dépendance énergétique et bilan carbone : ORECAN et ALDO, NCPA seulement', () => {
  const a = app();
  const ids = ['part_conso_fossile', 'conso_fossile_gwh', 'taux_couverture_orecan', 'ges_energie_orecan_teqco2',
    'intensite_carbone_energie', 'taux_compensation_carbone', 'bilan_net_ges_teqco2'];
  ids.forEach(i => { assert.ok(DATA.indicateurs[i], i); assert.equal(a.run(`communal('${i}')`), false, i) });
  for(const y of a.json(`annees('conso_fossile_gwh')`)){
    const s = a.run(`enfants('conso_fossile_gwh').reduce((t, i) => t + (val(i, NCPA, ${y}) || 0), 0)`);
    assert.ok(Math.abs(s - a.run(`val('conso_fossile_gwh', NCPA, ${y})`)) < 0.5, `fossile ${y}`);
    // part fossile = consommation fossile ÷ consommation totale (MWh)
    const part = a.run(`val('conso_fossile_gwh', NCPA, ${y}) * 1000 / val('conso_energie_orecan_mwh', NCPA, ${y}) * 100`);
    assert.ok(Math.abs(part - a.run(`val('part_conso_fossile', NCPA, ${y})`)) < 0.1, `part ${y}`);
  }
  // bilan net = émissions − séquestration ALDO, seulement sur la période du flux (2014–2023)
  const y = a.run(`derniere('bilan_net_ges_teqco2')`);
  assert.ok(Math.abs(a.run(`val('ges_orecan_teqco2', NCPA, ${y}) - val('flux_carbone_tco2e', NCPA) - val('bilan_net_ges_teqco2', NCPA, ${y})`)) < 1);
  assert.ok(a.json(`annees('taux_compensation_carbone')`).every(x => x >= 2014));
  a.run(`RENDU.synthese('', {mode: 'complet'})`);
  assert.match(a.node('synthese-tuiles').innerHTML, /data-ind="part_conso_fossile"/);
});

test('salinité des nappes : chlorures, conductivité, sodium, marais de la Dives, fiche des qualitomètres', () => {
  const a = app();
  for(const i of ['chlorures_nappes_moy', 'chlorures_nappes_max', 'conductivite_nappes_moy', 'sodium_nappes_moy'])
    assert.equal(a.run(`IND.${i}.agr`), 'max', i);
  // la moyenne annuelle ne dépasse jamais le maximum de la même année
  for(const y of a.json(`annees('chlorures_nappes_moy')`))
    assert.ok(a.run(`val('chlorures_nappes_moy', NCPA, ${y})`) <= a.run(`val('chlorures_nappes_max', NCPA, ${y})`) + 1e-6, `${y}`);
  assert.ok(a.json(`annees('chlorures_nappes_moy')[0]`) <= 1995);
  assert.equal(a.run(`communal('chlorures_nappes_marais_moy')`), false);
  const somme = a.run(`valeursCommunes('nb_qualitometres_salinite').reduce((t, x) => t + (x[1] || 0), 0)`);
  assert.equal(somme, a.run(`val('nb_qualitometres_salinite', NCPA)`));
  const nappes = COUCHES.stations_eau.features.filter(f => f.properties.cat === 'nappe' && f.properties.hist_chlorures);
  assert.ok(nappes.length >= 10 && nappes.some(f => f.properties.marais));
  const fiche = a.run(`DEF_COUCHES.stations_eau.fiche(${JSON.stringify(nappes[0].properties)})`);
  assert.match(fiche, /<svg[\s\S]*référence 250 mg\/L/);
  assert.match(fiche, /intrusion marine/);
});

test('IREP : établissements déclarants, sommes communales, parts du territoire, fiche', () => {
  const a = app();
  const somme = id => a.run(`valeursCommunes('${id}').reduce((t, x) => t + (x[1] || 0), 0)`);
  for(const id of ['nb_etablissements_irep', 'co2_irep_t', 'nox_irep_t', 'so2_irep_t', 'dechets_dangereux_irep_t'])
    assert.ok(Math.abs(somme(id) - a.run(`val('${id}', NCPA)`)) < 0.5, id);
  assert.equal(a.run(`IND.part_so2_irep_territoire.agr`), 'territoire');
  assert.ok(a.json(`annees('co2_irep_t')[0]`) === 2003);
  // la cimenterie de Ranville porte l'essentiel du CO₂ industriel
  assert.ok(a.run(`val('co2_irep_t', '14530')`) > 0.9 * a.run(`val('co2_irep_t', NCPA)`));
  const et = COUCHES.irep.features;
  assert.ok(et.length >= 3 && et.every(f => ['actif', 'ancien'].includes(f.properties.cat)));
  const cim = et.find(f => f.properties.commune === 'Ranville' && f.properties.cat === 'actif').properties;
  const fiche = a.run(`DEF_COUCHES.irep.fiche(${JSON.stringify(cim)})`);
  assert.match(fiche, /Quantités déclarées en \d{4}/);
  assert.match(fiche, /CO₂ fossile/);
  assert.ok(cim.hist_co2.every(h => h[0] >= 2006), 'CO₂ fossile sans les totaux de 2003–2005');
  assert.doesNotMatch(fiche, /—/);
});

test('glossaire : dictionnaire complet, détection aux limites de mot Unicode, recopié dans les exports', () => {
  const a = app();
  const dico = a.json('GLOSSAIRE');
  const sources = new Set(DATA.sources.map(s => s.id));
  const formes = new Set();
  for(const e of dico){
    for(const k of ['term', 'fullName', 'definition']) assert.ok(e[k] && typeof e[k] === 'string', `${e.term} : ${k}`);
    assert.ok(e.definition.length >= 120 && e.definition.length <= 200, `${e.term} : définition de ${e.definition.length} caractères`);
    if(e.sourceAnchor){
      const m = e.sourceAnchor.match(/^#source-(.+)$/);
      assert.ok(m && sources.has(m[1]), `${e.term} : ancre ${e.sourceAnchor} sans source`);
    }
    for(const f of [e.term, ...(e.variants || [])]){ assert.ok(!formes.has(f), `forme en double : ${f}`); formes.add(f) }
  }
  for(const t of ['ORECAN', 'ZAN', 'ALDO', 'EES', 'CITEPA', 'Agence ORE', 'ODRÉ', 'CEREMA', 'PCAET', 'EPCI'])
    assert.ok(dico.some(e => e.term === t), `terme absent : ${t}`);
  const trouve = s => a.json(`termesDans(${JSON.stringify(s)}).map(m => m.term + ':' + m.texte)`);
  assert.deepEqual(trouve('Registre ODRÉ (RTE, Enedis, Agence ORE)'), ['ODRÉ:ODRÉ', 'Agence ORE:Agence ORE']);
  assert.deepEqual(trouve('Agence\u00a0ORE et ODRE'), ['Agence ORE:Agence\u00a0ORE', 'ODRÉ:ODRE']);
  assert.deepEqual(trouve('Données du Cerema, trajectoire ZAN.'), ['CEREMA:Cerema', 'ZAN:ZAN']);
  assert.deepEqual(trouve('ZANé, EESA, PCAETs, xEPCI, zan, Pcaet'), []);          // pas dans un autre mot, casse respectée
  assert.deepEqual(trouve("l'EPCI (PCAET) : ALDO/CITEPA"), ['EPCI:EPCI', 'PCAET:PCAET', 'ALDO:ALDO', 'CITEPA:CITEPA']);
  // casse ignorée sur demande
  assert.deepEqual(a.json(`termesDans('Le zan, le Zan', [{term: 'ZAN', fullName: 'x', definition: 'y', caseSensitive: false}]).map(m => m.term)`), ['ZAN', 'ZAN']);
  // DOM simulé sans TreeWalker : sans effet ni erreur
  assert.equal(a.run(`applyGlossary(document.createElement('div'))`), 0);
  // export : infobulle autonome et dictionnaire recopiés, lien vers l'observatoire en ligne
  const page = a.run(`pageHtmlAutonome({titre: 'Fiche', corps: '<section>doc</section>', styles: '', extrait: '10/12/2026',
    construit: {date: '2026-12-09', version: 'abc1234'}, baseSite: 'https://exemple.org/'})`);
  const script = page.match(/<script>\n([\s\S]*?)\n<\/script>/)[1];
  assert.match(script, /\n\(function glossaireInteractif\(racine, dico, base\)/);
  assert.match(script, /"term":"ORECAN"/);
  assert.match(script, /, "https:\/\/exemple.org\/"\);$/);
  // la ligne de chaque source porte l'ancre visée par le glossaire
  a.run(`RENDU.sources()`);
  assert.match(a.node('sources-table').innerHTML, /<tr id="source-orecan">/);
});

test('guide de visite : une carte par page, accès direct aux communes, sans tiret cadratin', () => {
  const a = app();
  const h = a.run('contenuGuide()');
  const pages = [...h.matchAll(/data-guide-p="([a-z]+)"/g)].map(m => m[1]);
  assert.deepEqual(pages, ['synthese', 'carte', 'indicateurs', 'commune', 'pcaet', 'sources']);
  pages.forEach(p => assert.ok(a.run(`PAGES.includes(${JSON.stringify(p)})`), `page inconnue : ${p}`));
  assert.equal((h.match(/<option value="\d/g) || []).length, Object.keys(DATA.communes).length);
  assert.ok(h.includes(`${Object.keys(DATA.indicateurs).length} indicateurs`));
  assert.ok(!h.includes('—'), 'tiret cadratin dans le guide');
  assert.ok(h.includes('type="checkbox" id="guide-masquer"'), 'case « Ne plus afficher » absente');
  assert.ok(html.includes('id="guide"') && html.includes('id="ouvrir-guide"'));
});

/* ---------- L'essentiel : messages en tête de la synthèse. Les données peuvent retirer un message : aucun nombre de messages écrit ici ---------- */
const ESSENTIEL = DATA.essentiel;

test('essentiel : en tête de la synthèse, sans onglet à part, un article par message', () => {
  const nav = html.match(/<nav class="onglets"[\s\S]*?<\/nav>/)[0];
  assert.doesNotMatch(nav, /essentiel/);
  const page = html.match(/<section class="page on" id="p-synthese">[\s\S]*?<\/section>/)[0];
  assert.ok(page.indexOf('id="ess-liste"') > 0 && page.indexOf('id="ess-liste"') < page.indexOf('id="synthese-tuiles"'));
  assert.doesNotMatch(html, /<!-- @@/);
  const a = app();
  a.run('graphiqueTrajectoire = () => {}');                     // demande un vrai DOM : vu dans le navigateur
  a.run(`RENDU.synthese('', {})`);
  const h = a.node('ess-liste').innerHTML;
  assert.equal((h.match(/<article /g) || []).length, ESSENTIEL.messages.length);
  assert.doesNotMatch(h, /[{}]|—|NaN|undefined|null/);
  ESSENTIEL.messages.forEach(m => {
    assert.ok(DATA.indicateurs[m.ind], `${m.id} : indicateur ${m.ind} inconnu`);
    assert.ok(h.includes(`href="#indicateurs?ind=${m.ind}"`), `${m.id} : pas de lien vers la source`);
  });
});

test('essentiel : chiffre, millésime, état, lien et évolution de chaque message, tirés des données', () => {
  const a = app();
  a.run('graphiqueTrajectoire = () => {}');
  a.run(`RENDU.synthese('', {})`);
  const articles = a.node('ess-liste').innerHTML.split('<article ').slice(1);
  assert.equal(articles.length, ESSENTIEL.messages.length);
  const texte = s => s.replace(/<[^>]*>/g, '').replace(/\s/g, ' ');
  ESSENTIEL.messages.forEach((m, i) => {
    const h = articles[i], v = a.json(`variation(${JSON.stringify(m.ind)})`), serie = DATA.valeurs[m.ind][DATA.ncpa];
    assert.ok(texte(h.match(/class="ess-chiffre">(.*?)<\/b>/)[1]).includes(m.chiffre.replace(/\s/g, ' ')), m.id);
    assert.match(h, /class="etat-traj etat-(ecart|ok|surveiller)"/, m.id);
    const annee = h.match(/Données <b>(\d{4})<\/b>/)[1];
    assert.ok(annee in serie && +annee >= DERNIERE(m.ind) - 1, `${m.id} : millésime ${annee}`);
    const dit = /^[+−-]/.test(m.chiffre) || m.refs.length > 0;
    const incomplet = v && v.annees.some(x => DATA.statuts[m.ind]?.[DATA.ncpa]?.[x]);
    assert.equal(/class="evol"/.test(h), !!v && !dit && !incomplet, `${m.id} : évolution`);
    if(/class="evol"/.test(h)) assert.ok(h.includes(`depuis ${v.periode}<`), `${m.id} : période de variation()`);
  });
  // année en cours encore à zéro : le millésime reste celui de la dernière année pleine
  a.run(`D.valeurs.essai_eau = {[NCPA]: {2025: 3, 2026: 0}}; D.statuts.essai_eau = {[NCPA]: {2026: EN_COURS}}`);
  assert.equal(a.run(`millesimeMessage({ind: 'essai_eau'})`), 2025);
  assert.ok(Object.values(DATA.statuts).some(x => Object.values(x).some(y => Object.values(y).includes(a.run('EN_COURS')))), 'libellé du statut');
});

/* navigateur minimal : adresse, historique et stockage, pour suivre le mode de lecture */
function avecNavigateur(a, memoire = {}){
  a.memoire = memoire;
  a.run(`globalThis.location = {hash: ''}; globalThis.history = {replaceState(x, y, h){ location.hash = h }};`);
  a.run('globalThis').localStorage = {getItem: k => memoire[k] ?? null, setItem: (k, v) => { memoire[k] = String(v) }};
  a.run('graphiqueTrajectoire = () => {}');
  a.ouvrir = h => { a.run(`location.hash = ${JSON.stringify(h)}; { const x = lireAdresse(); RENDU.synthese(x.arg, x.params) }`); return a.run('MODE') };
  return a;
}
const CLE_MODE = 'observatoire-ncpa.mode-lecture';

test('mode de lecture : l\'adresse, puis le choix mémorisé, puis « Tout public »', () => {
  if(!ESSENTIEL.messages.length) return;
  assert.equal(avecNavigateur(app()).ouvrir('#synthese'), 'simple');
  const a = avecNavigateur(app(), {[CLE_MODE]: 'complet'});
  assert.equal(a.ouvrir('#synthese'), 'complet');
  assert.equal(a.ouvrir('#synthese?mode=simple'), 'simple');
  assert.equal(a.memoire[CLE_MODE], 'complet');                 // un lien reçu ne change pas la préférence
  assert.equal(a.ouvrir('#synthese?mode=inconnu'), 'complet');
  assert.equal(a.ouvrir('#essentiel'), 'complet');              // ancienne adresse
  a.run(`choisirMode('simple')`);
  assert.equal(a.memoire[CLE_MODE], 'simple');
  assert.equal(a.run('location.hash'), '#synthese?mode=simple');
  assert.equal(avecNavigateur(app(), {[CLE_MODE]: 'autre'}).ouvrir('#synthese'), 'simple');
  // stockage refusé : ni erreur, ni perte du mode choisi (il est dans l'adresse)
  const b = avecNavigateur(app());
  b.run('globalThis').localStorage = {getItem(){ throw new Error('refusé') }, setItem(){ throw new Error('refusé') }};
  assert.equal(b.ouvrir('#synthese'), 'simple');
  b.run(`choisirMode('complet')`);
  assert.equal(b.run('MODE + location.hash'), 'complet#synthese?mode=complet');
});

test('mode de lecture : il survit à l\'ouverture et à la fermeture de la présentation', () => {
  if(!ESSENTIEL.messages.length) return;
  const id = ESSENTIEL.messages[0].id;
  for(const mode of ['simple', 'complet']){
    const a = avecNavigateur(app(), {[CLE_MODE]: mode === 'simple' ? 'complet' : 'simple'});   // mémoire contraire
    assert.equal(a.ouvrir(`#synthese?message=${id}&mode=${mode}`), mode);
    assert.equal(a.run('SCENE'), 0);
    a.run('allerMessage(1)');
    assert.match(a.run('location.hash'), new RegExp(`mode=${mode}`));
    a.run('fermerPresentation()');
    assert.equal(a.run('location.hash'), `#synthese?mode=${mode}`);
    assert.equal(a.run('MODE'), mode);
  }
  // sans mode dans l'adresse, les liens déjà partagés gardent leur forme
  const a = avecNavigateur(app(), {[CLE_MODE]: 'complet'});
  a.ouvrir(`#essentiel?message=${id}`);
  assert.equal(a.run('location.hash'), `#synthese?message=${id}`);
  a.run('fermerPresentation()');
  assert.equal(a.run('location.hash + MODE'), '#synthesecomplet');
});

test('mode « Tout public » : chiffres et liens seuls, ni tableau, ni tuile, ni graphique, ni débat', () => {
  if(!ESSENTIEL.messages.length) return;
  const a = avecNavigateur(app());
  a.ouvrir('#synthese?mode=complet');                           // la page complète d'abord : rien ne doit en rester
  assert.match(a.node('ess-liste').innerHTML, /À débattre/);
  assert.match(a.node('flux-table').innerHTML + a.node('synthese-couverture').innerHTML, /<table/);
  assert.equal(a.node('synthese-chiffres').hidden, false);
  a.run(`choisirMode('simple')`);
  const h = a.node('ess-liste').innerHTML;
  assert.equal((h.match(/<article /g) || []).length, ESSENTIEL.messages.length);
  assert.equal((h.match(/class="ess-chiffre"/g) || []).length, ESSENTIEL.messages.length);
  assert.equal((h.match(/href="#indicateurs\?ind=/g) || []).length, ESSENTIEL.messages.length);
  assert.doesNotMatch(h, /<table|<svg|class="graph"|À débattre|class="tuile"/);
  assert.equal(a.node('synthese-chiffres').hidden, true);
  for(const id of ['synthese-tuiles', 'flux-table', 'futur-table', 'synthese-couverture']) assert.equal(a.node(id).innerHTML, '', id);
  // hors du bloc masqué, le gabarit de la synthèse n'a pas de tableau
  const page = html.match(/<section class="page on" id="p-synthese">[^]*?<\/section>/)[0];
  assert.doesNotMatch(page.slice(0, page.indexOf('id="synthese-chiffres"')), /<table|<details/);
});

test('mode de lecture : sélecteur expliqué sous l\'intention, lien vers « Complet » en bas de « Tout public »', () => {
  const page = html.match(/<section class="page on" id="p-synthese">[^]*?<\/section>/)[0];
  const choix = page.match(/<div class="mode-lecture no-print"[^]*?<\/div>\s*<\/div>/)[0];
  const boutons = [...choix.matchAll(/<button[^]*?<\/button>/g)].map(m => m[0]);
  assert.deepEqual(boutons.map(b => b.match(/data-mode="(\w+)"/)[1]), ['simple', 'complet']);
  for(const b of boutons) assert.match(b, /<b>[^<]+<\/b>\s*<small>[^<]{15,}<\/small>/);   // description lisible sans survol
  assert.ok(page.indexOf('class="intention"') < page.indexOf('id="mode-lecture"'));
  assert.ok(page.indexOf('id="mode-lecture"') < page.indexOf('id="synthese-essentiel"'));
  assert.ok(page.indexOf('id="ess-liste"') < page.indexOf('id="ess-suite"'));
  if(!ESSENTIEL.messages.length) return;
  const a = avecNavigateur(app());
  a.ouvrir('#synthese');
  assert.equal(a.node('ess-suite').hidden, false);
  a.node('ess-complet').onclick();
  assert.equal(a.run('MODE + location.hash'), 'complet#synthese?mode=complet');
  assert.equal(a.memoire[CLE_MODE], 'complet');
  assert.equal(a.node('ess-suite').hidden, true);
});

test('mode « Tout public » : les sigles des messages sont au glossaire', () => {
  const a = app(), connus = a.json('glossaireFormes().map(f => f.forme)');
  const sigles = new Set(ESSENTIEL.messages.flatMap(m => [m.titre, m.chiffre, m.texte, m.note]).join(' ').match(/(?<![\p{L}])(?:\p{Lu}[\p{Lu}\d]{1,}|[kMGT]Wh|ha)(?![\p{L}])/gu) || []);
  assert.deepEqual([...sigles].filter(s => !connus.includes(s)), []);
  // NCPA et ha, trop courants, ne sont soulignés que là
  assert.deepEqual(a.json(`termesDans('NCPA : 12 ha, PCAET', GLOSSAIRE_COURANT).map(m => m.term)`), ['PCAET']);
});

test('synthèse : phrase d\'intention, huit blocs repliables, le premier ouvert', () => {
  const page = html.match(/<section class="page on" id="p-synthese">[^]*?<\/section>/)[0];
  const rang = s => { const i = page.indexOf(s); assert.ok(i > 0, s); return i };
  assert.ok(rang('id="acces-champ"') < rang('class="intention"') && rang('class="intention"') < rang('id="synthese-essentiel"'));
  const blocs = [...page.matchAll(/<details class="carte-bloc repliable[^"]*"[^>]*>/g)].map(m => m[0]);
  assert.equal(blocs.length, 8);
  assert.deepEqual(blocs.map(b => / open>/.test(b)), [true, ...Array(7).fill(false)]);
  for(const id of ['graph-flux', 'graph-futur', 'graph-energie', 'graph-enaf', 'graph-ges', 'graph-chaleur', 'graph-biodiv', 'synthese-couverture']) rang(`id="${id}"`);
  // aucun contrôle dans un titre cliquable
  for(const [s] of page.matchAll(/<summary>[^]*?<\/summary>/g)) assert.doesNotMatch(s, /<(button|select|input|a) /);
});

test('plus aucune mention « esquisse » sur le site ni dans le README', () => {
  assert.doesNotMatch(html.replace(/const (DATA|COUCHES|GEO_\w+) = .*;\n/g, ''), /esquisse|badge-v0/i);
  assert.doesNotMatch(fs.readFileSync(path.join(root, 'README.md'), 'utf8'), /esquisse/i);
  // les réserves de méthode restent
  const a = app();
  a.run('RENDU.sources()');
  assert.match(a.node('vigilance').innerHTML, /objectifs chiffrés sont provisoires/);
});

test('essentiel : chaque message a un graphique', () => {
  const a = app();
  ESSENTIEL.messages.forEach(m => {
    const g = a.run(`(()=>{ const m = ESSENTIEL.messages.find(m=>m.id === ${JSON.stringify(m.id)});
      return GRAPHES_ESSENTIEL[m.id] ? 'propre' : trajectoire(m.ind) ? 'trajectoire' : 'aucun' })()`);
    assert.notEqual(g, 'aucun', m.id);
    if(g === 'propre'){
      a.run(`GRAPHES_ESSENTIEL[${JSON.stringify(m.id)}]($('essai'), ESSENTIEL.messages.find(m=>m.id === ${JSON.stringify(m.id)}))`);
      assert.match(a.node('essai').innerHTML, /<svg|barre100/, m.id);
      assert.doesNotMatch(a.node('essai').innerHTML, /NaN|undefined/, m.id);
    }
  });
});

test('essentiel : l\'état annoncé et les chiffres suivent la même trajectoire que l\'onglet PCAET', () => {
  const a = app();
  ESSENTIEL.messages.filter(m => m.etat !== 'surveiller').forEach(m => {
    const t = a.json(`trajectoire(${JSON.stringify(m.ind)})`);
    assert.equal(m.etat === 'ok', t.ok, m.id);
    const attendu = t.plancher ? Math.round(t.attendu / 1000) : Math.abs((t.attendu / t.ref - 1) * 100);
    const s = t.plancher || attendu >= 10 ? String(Math.round(attendu)) : attendu.toFixed(1).replace('.', ',');
    assert.ok(m.texte.replace(/\u202f/g, '').includes(s), `${m.id} : ${s} absent de « ${m.texte} »`);
  });
});

test('essentiel : présentation au clavier, bornée, et message inconnu ignoré', () => {
  const a = app(), n = ESSENTIEL.messages.length;
  a.run(`RENDU.synthese('', {message: 'inconnu'})`);
  assert.equal(a.run('SCENE'), -1);
  if(n < 2) return;
  const touche = (key, plus = '') => a.run(`toucheScene({key: ${JSON.stringify(key)}, preventDefault(){}, ${plus}})`);
  a.run('graphiqueTrajectoire = () => {}');                     // demande un vrai DOM : vu dans le navigateur
  a.run(`RENDU.synthese('', {message: ESSENTIEL.messages[1].id})`);
  assert.equal(a.run('SCENE'), 1);
  assert.equal(a.node('ess-rang').textContent, `2 / ${n}`);
  touche('PageUp'); touche('ArrowLeft');
  assert.equal(a.run('SCENE'), 0);
  touche('ArrowRight', 'defaultPrevented: true');               // un graphique a pris la flèche
  touche(' ', 'target: {closest: () => true}');                 // Espace sur un bouton
  assert.equal(a.run('SCENE'), 0);
  touche('End'); touche(' ');
  assert.equal(a.run('SCENE'), n - 1);
  touche('Escape');
  assert.equal(a.run('SCENE'), -1);
  assert.equal(a.node('ess-scene').hidden, true);
  touche('ArrowRight');
  assert.equal(a.run('SCENE'), -1);
});

test('essentiel : sans message, la synthèse commence par ses chiffres', () => {
  const a = app();
  a.run(`ESSENTIEL.messages = []; RENDU.synthese('', {})`);
  assert.equal(a.node('synthese-essentiel').hidden, true);
  assert.match(a.node('synthese-tuiles').innerHTML, /class="tuile"/);
  assert.doesNotMatch(a.run('contenuGuide()'), /messages pour les élus/);
});

test('accueil : la synthèse ; les anciens liens #essentiel y mènent, message compris', () => {
  const a = app(), lire = h => { a.run(`globalThis.location = {hash: ${JSON.stringify(h)}}`); return a.json('lireAdresse()') };
  for(const h of ['', '#synthese', '#essentiel', '#inconnue', '#constructor']) assert.equal(lire(h).page, 'synthese', h);
  assert.deepEqual(lire('#essentiel?message=ges'), {page: 'synthese', arg: '', params: {message: 'ges'}});
  assert.match(html, /<a class="logo" href="#"/);
});

test('synthèse : deux ou trois chiffres par thème, les autres repliés, aucun perdu', () => {
  const a = app();
  const cles = a.json('CHIFFRES_CLES'), phares = a.json('CHIFFRES_PHARES');
  assert.deepEqual(Object.keys(phares).sort(), cles.map(x => x[0]).sort());
  for(const [t, ids] of cles){
    assert.ok(phares[t].length >= 2 && phares[t].length <= 3, t);
    phares[t].forEach(i => { assert.ok(ids.includes(i), `${t} : ${i}`); assert.ok(DATA.indicateurs[i], i) });
  }
  a.run(`RENDU.synthese('', {mode: 'complet'})`);
  const h = a.node('synthese-tuiles').innerHTML, compte = s => (s.match(/class="tuile"/g) || []).length;
  assert.equal(compte(h), cles.flatMap(x => x[1]).filter(i => DATA.indicateurs[i]).length);
  assert.equal(compte(h.replace(/<details[^]*?<\/details>/g, '')), Object.values(phares).flat().length);
});

test('PCAET : trois volets, une adresse chacun, avancement tu tant que rien n\'est saisi', () => {
  const a = app(), ouverts = () => a.json(`VOLETS_PCAET.filter(v => !$('pcaet-v-' + v).hidden)`);
  for(const [arg, v] of [['', 'trajectoires'], ['actions', 'actions'], ['indicateurs', 'indicateurs'], ['inconnu', 'trajectoires']]){
    a.run(`RENDU.pcaet('${arg}', {})`);
    assert.deepEqual(ouverts(), [v]);
  }
  a.run(`D.actions.forEach(x => { x.av = null }); RENDU.pcaet('actions', {})`);
  assert.doesNotMatch(a.node('pcaet-axes').innerHTML + a.node('pcaet-dispo').innerHTML, /à renseigner|avancement/);
  assert.equal(a.node('pc-av-champ').hidden, true);
  a.run(`D.actions[0].av = {s:'En cours', c:'', d:'', srv:''}; RENDU.pcaet('actions', {})`);
  assert.match(a.node('pcaet-axes').innerHTML, /En cours[^]*à renseigner/);
  assert.equal(a.node('pc-av-champ').hidden, false);
});

test('carte : les pressions en brun, quel que soit le découpage, et les mêmes teintes dans QGIS', () => {
  const a = app(), P = a.json('PRESSION');
  for(const m of ['defaut', 'jenks', 'quantiles'])
    a.json(`classesInd('part_artif', undefined, '${m}')`).forEach(c => assert.ok(c.zero || P.includes(c.couleur), m));
  a.json(`classesInd('part_znieff1')`).forEach(c => assert.ok(c.zero || a.json('SEQ').includes(c.couleur)));
  const py = fs.readFileSync(path.join(root, 'scripts/projet_qgis.py'), 'utf8').replace(/\r\n/g, '\n');
  assert.deepEqual(JSON.parse(py.match(/^PRESSION = (\[.*\])/m)[1]), P);
});

/* ---------- recherche d'indicateurs (05b-recherche.js) ---------- */
test('recherche : accents, pluriels, sigles et questions, titres d\'abord', () => {
  const a = app(), trouve = q => a.json(`[...(rechercherIndicateurs(${JSON.stringify(q)}) || [])]`);
  const titres = q => trouve(q).filter(x => x[1] === 0).map(x => x[0]);
  for(const [x, y] of [['érosion', 'erosion'], ['Vélos', 'velo'], ['CO₂', 'co2'], ['logements vacants', 'quelle est la part de logements vacants ?']])
    assert.deepEqual(titres(x), titres(y), `${x} / ${y}`);
  for(const [q, ind] of [['erosion', 'part_cote_recul_2000_2020'], ['canicule', 'jours_chauds_25'], ['canicu', 'jours_chauds_25'],
    ['bornes de recharge', 'nb_pdc_irve'], ['logements vides', 'part_logements_vacants'], ['qualité de l\'air', 'emissions_pm25_t'],
    ['eau nitrates', 'nitrates_nappes_moy'], ['passoires thermiques', 'part_dpe_fg'], ['pollution de l\'eau', 'nitrates_rivieres_p90']])
    assert.ok(titres(q).includes(ind), `${q} : ${ind} absent`);
  assert.ok(!trouve('bio').some(x => x[0] === 'conso_bois_mwh'), 'bio trouve le bois ou la biomasse');
  assert.ok(titres('zni').length, 'mot de trois lettres en cours de frappe');
  assert.equal(trouve('hydrogène').length, 0);
  assert.equal(a.run(`rechercherIndicateurs('de la')`), null);
});

test('recherche : chaque synonyme mène à au moins un titre d\'indicateur, aucun terme en double', () => {
  const a = app();
  assert.deepEqual(a.json(`SYNONYMES.flatMap(x => x[1]).filter(s => !textesRecherche().some(x => motsUtiles(s).every(m => x.titre.includes(' ' + m))))`), []);
  const cles = a.json('CLES_SYNONYMES.map(c => c.mots.join(" "))');
  assert.deepEqual(cles.filter((c, i) => !c || cles.indexOf(c) !== i), []);
});

test('recherche : tableau par paliers, synonymes annoncés, issue quand rien ne sort', () => {
  const a = app(), corps = () => a.node('t-ind-corps').innerHTML;
  a.run(`RENDU.indicateurs('', {q: 'canicule'})`);
  assert.equal(a.run('FILTRE.sel'), 'jours_chauds_25');
  assert.match(a.node('f-note').textContent, /jours chauds/);
  a.run(`RENDU.indicateurs('', {q: 'climat'})`);
  assert.match(corps(), /class="palier"[^]*Dans le thème[^]*dans la description/);
  a.run(`RENDU.indicateurs('', {q: 'erosion', theme: 'air'})`);
  assert.match(corps(), /écartés par les listes[^]*data-effacer="listes"/);
  a.run(`RENDU.indicateurs('', {q: '<b>xyz'})`);
  assert.match(corps(), /&lt;b&gt;xyz[^]*data-effacer="tout"/);
  a.run(`RENDU.indicateurs('', {})`);
  assert.equal(a.node('f-note').hidden, true);
  assert.doesNotMatch(corps(), /class="palier"/);
});

/* ---------- page Indicateurs : un accordéon par thème (06-indicateurs.js) ---------- */
const accordeons = a => a.node('t-ind-corps').innerHTML.split('<details ').slice(1).map(h => ({theme: h.match(/data-theme="(\w+)"/)[1],
  ouvert: / open>/.test(h), compte: +h.match(/class="acc-compte">(\d+) indicateur/)[1], icone: /<summary><svg [^]*?<(path|circle|rect)/.test(h),
  ids: [...h.matchAll(/<tr class="cliquable[^"]*" data-ind="(\w+)"/g)].map(m => m[1])}));

test('accordéons : tous les indicateurs répartis par thème, sans perte, fermés, thèmes phares en tête', () => {
  const a = app(), tous = Object.keys(DATA.indicateurs);
  a.run(`RENDU.indicateurs('', {})`);
  const blocs = accordeons(a);
  assert.ok(blocs.every(b => !b.ouvert && b.icone), 'fermés, avec une icône');
  assert.deepEqual(blocs.map(b => b.theme).slice(0, 7), ['climat', 'energie', 'eau', 'biodiversite', 'mobilite', 'sols', 'littoral']);
  assert.deepEqual(blocs.map(b => b.theme).sort(), [...new Set(tous.map(i => DATA.indicateurs[i].t))].sort());
  assert.equal(blocs.reduce((s, b) => s + b.compte, 0), tous.length);
  // sous-indicateurs dépliés : chaque indicateur figure une fois, dans son thème
  a.run(`IDS.forEach(i => FILTRE.ouverts.add(i)); tableIndicateurs()`);
  const deplies = accordeons(a);
  assert.deepEqual(deplies.flatMap(b => b.ids).sort(), [...tous].sort());
  deplies.forEach(b => { assert.equal(b.ids.length, b.compte, b.theme); b.ids.forEach(i => assert.equal(DATA.indicateurs[i].t, b.theme, i)) });
  assert.match(a.node('detail-ind').innerHTML, /Choisir un indicateur/);
  assert.equal(a.node('ind-deplier').textContent, 'Tout déplier');
});

test('accordéons : un lien ouvre le bon thème et affiche l\'indicateur', () => {
  for(const ind of ['jours_chauds_25', 'conso_enaf_an_habitat_ha', 'part_natura2000']){           // le deuxième est un détail
    const a = app(), t = DATA.indicateurs[ind].t;
    a.run(`RENDU.indicateurs('', {ind: '${ind}'})`);
    const blocs = accordeons(a);
    assert.deepEqual(blocs.filter(b => b.ouvert).map(b => b.theme), [t], ind);
    assert.ok(blocs.find(b => b.theme === t).ids.includes(ind), ind);
    assert.ok(a.node('detail-ind').innerHTML.includes(a.run(`esc(IND['${ind}'].l)`)), ind);
  }
  const a = app();
  a.run(`RENDU.indicateurs('', {theme: 'eau'})`);
  assert.deepEqual(accordeons(a).map(b => [b.theme, b.ouvert]), [['eau', true]]);
  // second lien sur la page déjà ouverte : son thème s'ouvre aussi
  a.run(`RENDU.indicateurs('', {ind: 'jours_chauds_25'}); RENDU.indicateurs('', {ind: 'part_natura2000'})`);
  assert.ok(accordeons(a).find(b => b.theme === 'biodiversite').ouvert);
  a.run(`RENDU.indicateurs('', {ind: 'inconnu"]'})`);                                              // identifiant inconnu : ni erreur ni choix
  assert.equal(a.run('FILTRE.sel'), '');
});

test('accordéons : une recherche ouvre les thèmes trouvés, masque les autres et garde la pertinence', () => {
  const a = app();
  for(const q of ['eau', 'climat', 'logements', 'carbone']){
    a.run(`RENDU.indicateurs('', {q: '${q}'}); IDS.forEach(i => FILTRE.ouverts.add(i)); tableIndicateurs()`);
    const blocs = accordeons(a), ordre = a.json('indicateursFiltres()');
    assert.ok(blocs.length && blocs.every(b => b.ouvert), q);
    assert.deepEqual(blocs.flatMap(b => b.ids).sort(), [...ordre].sort(), q);
    assert.ok(blocs.length < 16, q);
    // thèmes selon leur meilleur résultat, indicateurs par pertinence dans chaque thème
    const palier = a.json(`Object.fromEntries(rechercherIndicateurs('${q}'))`), parents = b => b.ids.filter(i => !b.ids.includes(DATA.indicateurs[i].parent));
    const croissant = xs => xs.every((x, k) => !k || xs[k - 1] <= x);
    assert.ok(croissant(blocs.map(b => Math.min(...parents(b).map(i => palier[i])))), q);
    blocs.forEach(b => {
      assert.ok(croissant(parents(b).map(i => palier[i])), `${q} ${b.theme}`);
      assert.deepEqual(parents(b), ordre.filter(i => parents(b).includes(i)), `${q} ${b.theme}`);
    });
  }
  a.run(`RENDU.indicateurs('', {comp: D.composantes[0]})`);
  assert.ok(accordeons(a).every(b => b.ouvert));
  assert.equal(a.node('ind-deplier').textContent, 'Tout replier');
  a.run(`FILTRE.sel = ''; RENDU.indicateurs('', {})`);
  assert.ok(accordeons(a).every(b => !b.ouvert), 'filtre retiré : tout se referme');
  a.run(`RENDU.indicateurs('', {q: 'xyzxyz'})`);
  assert.equal(accordeons(a).length, 0);
  assert.equal(a.node('ind-deplier').hidden, true);
});

/* ---------- accès rapide de la synthèse (05c-acces-rapide.js) ---------- */
test('accès rapide : communes et indicateurs, chacun vers la bonne page', () => {
  const a = app(), s = q => a.json(`suggestionsAcces(${JSON.stringify(q)})`);
  const vers = q => s(q).items.map(x => x.vers), defaut = q => { const r = s(q); return r.items[r.defaut]?.vers };
  for(const q of ['cabourg', 'CABOURG', '14117', 'cab']) assert.deepEqual(vers(q)[0], ['commune', '14117', {}], q);
  assert.deepEqual(defaut('cabourg'), ['commune', '14117', {}]);
  assert.ok(vers('canicule').some(v => v[2].ind === 'jours_chauds_25'));
  assert.equal(defaut('canicule')[2].ind, 'jours_chauds_25');                    // un seul résultat : droit au but
  assert.deepEqual(defaut('eau'), ['indicateurs', '', {q: 'eau'}]);              // plusieurs : la liste complète
  // même règle que les tuiles : carte si la valeur existe par commune, sinon évolution
  for(const q of ['eau', 'climat', 'logements vacants']) for(const [page, , p] of vers(q)) if(p.ind)
    assert.equal(page, a.run(`communal('${p.ind}')`) ? 'carte' : 'indicateurs', p.ind);
  assert.ok(vers('eau').filter(v => !v[2].q).length <= 6);
  assert.match(s('eau').items.at(-1).lib, new RegExp(`Voir les ${a.run(`rechercherIndicateurs('eau').size`)} indicateurs`));
  for(const q of ['', ' ', 'c', 'de la', 'xyzxyz']) assert.deepEqual(s(q).items, [], q);
});

test('accès rapide : chaque commune se retrouve par son nom et par son code', () => {
  const a = app();
  assert.deepEqual(a.json(`CODES.filter(c => [D.communes[c], c].some(q => { const r = suggestionsAcces(q); return r.items[r.defaut]?.vers[1] !== c }))`), []);
});

test('accès rapide : panneau sûr et accessible, champ en tête de la synthèse', () => {
  const a = app(), h = q => a.run(`panneauAcces(suggestionsAcces(${JSON.stringify(q)}), ${JSON.stringify(q)})`);
  assert.match(h('canicule'), /role="option"[^]*Recherche étendue à/);
  assert.match(h('<b>xyzxyz'), /Aucun résultat[^]*&lt;b&gt;xyzxyz/);
  assert.equal(h('c'), '');
  const page = html.match(/<section class="page on" id="p-synthese">[^]*?<h1>/)[0];
  assert.match(page, /id="acces-champ"[^>]*role="combobox"/);
});
