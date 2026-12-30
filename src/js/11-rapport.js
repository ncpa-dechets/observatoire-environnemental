/* ==========================================================================
   11. RAPPORT NCPA : rapport d'ensemble de l'EPCI, imprimable (PDF depuis le navigateur)
   Couverture, sommaire, puis un chapitre par thème retenu : chiffres clés, graphiques, tableau de tous les
   indicateurs (valeur NCPA, évolution, dispersion entre communes), et en fin de document les sources.
   Réglages dans l'adresse : #rapport?themes=sols,eau&sans=graphiques   (themes absent = tous)
   ========================================================================== */
let RAPPORT_PRET = false;
let RAPPORT_GRAPHES = [];   /* graphiques du document en cours, dessinés en place après insertion (infobulles) */
const RAPPORT_BLOCS = {cles: 'Chiffres clés', graphiques: 'Graphiques', tableaux: 'Tableau de tous les indicateurs',
  communes: 'Dispersion entre communes (plus faible, médiane, plus forte)', sources: 'Sources des données'};

const themesRapport = ()=>themesTableaux();

function etatRapport(params = {}){
  const permis = themesRapport();
  const themes = params.themes === undefined ? [...permis] : String(params.themes).split(',').filter(t=>permis.includes(t));
  const sans = new Set(String(params.sans || '').split(',').filter(Boolean));
  return {themes, blocs: Object.keys(RAPPORT_BLOCS).filter(b=>!sans.has(b))};
}
function adresseRapport(e){
  const permis = themesRapport();
  return {themes: e.themes.length === permis.length ? '' : e.themes.join(',') || 'aucun',
    sans: Object.keys(RAPPORT_BLOCS).filter(b=>!e.blocs.includes(b)).join(',')};
}
function lireReglagesRapport(){
  const coches = champ=>[...document.querySelectorAll(`#rapport-reglages input[data-champ="${champ}"]:checked`)].map(x=>x.value);
  return {themes: themesRapport().filter(t=>coches('theme').includes(t)),
    blocs: Object.keys(RAPPORT_BLOCS).filter(b=>coches('bloc').includes(b))};
}

/* indicateurs d'un thème ayant une valeur, chaque parent suivi de ses détails */
function idsRapport(t){
  return IDS.filter(i=>IND[i].t === t && !IND[i].parent && annees(i).length)
    .flatMap(i=>[i, ...enfants(i).filter(x=>annees(x).length)]);
}

function htmlReglagesRapport(e){
  const caseR = (champ, v, lib, on)=>`<label class="case"><input type="checkbox" data-champ="${champ}" value="${esc(v)}" ${on ? 'checked' : ''}>${esc(lib)}</label>`;
  const tous = themesRapport();
  return `<div class="atlas-groupe"><div class="atlas-groupe-tete"><h3>Thèmes <span class="muted petit">· ${e.themes.length} sur ${tous.length}</span></h3>
      <button type="button" class="btn" data-tout="theme">Tous</button><button type="button" class="btn" data-rien="theme">Aucun</button></div>
      <div class="atlas-cases">${tous.map(t=>caseR('theme', t, `${THEME[t].l} (${idsRapport(t).length})`, e.themes.includes(t))).join('')}</div></div>
    <div class="atlas-groupe"><div class="atlas-groupe-tete"><h3>Contenu de chaque thème</h3></div>
      <div class="atlas-cases">${Object.entries(RAPPORT_BLOCS).map(([b, l])=>caseR('bloc', b, l, e.blocs.includes(b))).join('')}</div></div>`;
}

/* ---------- graphiques d'un thème ----------
   séries décomposées sur plusieurs années (secteurs, destinations, usages), et quelques graphiques propres au thème */
const GRAPHES_THEME = {
  biodiversite: [{titre: 'Part du territoire inventoriée ou protégée', dessin: el=>barres100(el,
    CHIFFRES_CLES.find(x=>x[0] === 'biodiversite')[1].filter(i=>IND[i] && IND[i].u === '%').map(ind=>({lib: IND[ind].c, ind})))}],
  climat: [{titre: 'Écart de température à la normale 1961–1990', ind: 'ecart_temp_1961_1990'},
    {titre: 'Jours chauds (plus de 25 °C)', ind: 'jours_chauds_25'}],
  air: [{titre: 'Émissions d\'oxydes d\'azote (NOx)', ind: 'emissions_nox_t'}, {titre: 'Émissions de particules fines (PM2,5)', ind: 'emissions_pm25_t'}],
  agriculture: IND.specialisation_agricole ? [{titre: `Communes par spécialisation agricole, ${derniere('specialisation_agricole')}`,
    dessin: el=>{ el.innerHTML = htmlRepartition('specialisation_agricole') }}] : [],
};
if(ANNEES_FLUX.length) GRAPHES_THEME.energie = [{large: true, titre: `Consommation d'énergie finale, des énergies aux secteurs, ${ANNEES_FLUX.at(-1)}`,
  note: 'Inventaire ORECAN (Atmo Normandie), climat réel. Transport routier : trafic des routes du territoire, autoroute A13 comprise. '
    + 'L\'électricité n\'est pas comptée fossile : son contenu dépend du mix national.',
  dessin: el=>sankey(el, ANNEES_FLUX.at(-1))}];
if(CLIMAT_FUTUR.length) GRAPHES_THEME.climat.unshift({large: true, titre: titreFutur(), note: NOTE_FUTUR, dessin: climatFutur, source: 'climadiag'});
const DECOMPOSITION = {conso_enaf_ha: 'destination', ges_orecan_teqco2: 'secteur', ges_teqco2: 'secteur', prod_chaleur_enr_mwh: 'filière'};
function graphesTheme(t){
  const propres = (GRAPHES_THEME[t] || []).filter(g=>g.dessin || (IND[g.ind] && annees(g.ind).length > 1)).map(g=>g.dessin ? g
    : {titre: g.titre, dessin: el=>histogramme(el, g.ind, annees(g.ind).map(x=>({x, y: val(g.ind, NCPA, x), s: statut(g.ind, NCPA, x)})))});
  const decomposes = IDS.filter(i=>IND[i].t === t && !IND[i].parent && enfants(i).length && annees(enfants(i)[0]).length > 1)
    .map(i=>({titre: `${IND[i].l}, par ${DECOMPOSITION[i] || (i.startsWith('conso_') ? 'secteur' : 'usage')}`,
      dessin: el=>empileParent(el, i)}));
  /* pleine largeur d'abord : sinon il laisse un vide dans la grille à deux colonnes */
  return [...propres.filter(g=>g.large), ...decomposes, ...propres.filter(g=>!g.large)];
}
/* emplacement vide : le graphique y est dessiné une fois le document inséré (dessinerGraphesRapport),
   pour garder les infobulles de survol, que la seule copie du dessin en texte perdrait */
function htmlGraphe(g){
  RAPPORT_GRAPHES.push(g);
  return `<div class="rapport-graphe${g.large ? ' large' : ''}"><h3>${esc(g.titre)}</h3><div class="graph" data-graphe="${RAPPORT_GRAPHES.length - 1}"></div>`
    + `${g.note ? `<p class="petit muted">${esc(g.note)}</p>` : ''}</div>`;
}
function dessinerGraphesRapport(){
  document.querySelectorAll('#rapport-doc .graph[data-graphe]').forEach(el=>{
    const g = RAPPORT_GRAPHES[+el.dataset.graphe];
    if(g) g.dessin(el);
  });
}

/* ---------- tableau d'un thème ---------- */
/* commune de valeur extrême ; « (+ n) » quand d'autres communes partagent la même valeur */
function extremeCommunes(ind, a, sens){
  const vs = valeursCommunes(ind, a).filter(x=>x[1] != null);
  if(!vs.length) return null;
  const v = sens > 0 ? Math.max(...vs.map(x=>x[1])) : Math.min(...vs.map(x=>x[1]));
  const qui = vs.filter(x=>x[1] === v).map(x=>x[0]);
  return {v, code: qui[0], autres: qui.length - 1};
}
function celluleExtreme(ind, x){
  if(!x) return '<td class="n">n.d.</td>';
  return `<td class="n">${fmtInd(ind, x.v)}<span class="rapport-qui">${esc(D.communes[x.code])}${x.autres ? ` (+ ${x.autres})` : ''}</span></td>`;
}
function htmlTableauRapport(t, e){
  const disp = e.blocs.includes('communes');
  const lignes = idsRapport(t).map(i=>{
    const a = derniere(i), enf = !!IND[i].parent, u = unite(i);
    const lib = `<a href="${esc(adresse('indicateurs', '', {ind: i}))}">${esc(enf ? IND[i].c : IND[i].l)}</a>${u ? ` <span class="muted petit">(${esc(u)})</span>` : ''}`;
    let cellules = '';
    if(estCategoriel(i)) return `<tr><td>${lib}</td><td class="n muted">n.d.</td><td class="n">${a}</td><td class="evol-cell"></td>`
      + (disp ? `<td colspan="3" class="petit">${resumeCategories(i, a, 3)}</td>` : '') + '</tr>';
    if(disp) cellules = communal(i)
      ? celluleExtreme(i, extremeCommunes(i, a, -1)) + `<td class="n">${fmtInd(i, mediane(valeursCommunes(i, a).map(x=>x[1])))}</td>` + celluleExtreme(i, extremeCommunes(i, a, 1))
      : '<td colspan="3" class="petit muted">valeur de NCPA seulement</td>';
    return `<tr${enf ? ' class="enfant"' : ''}><td>${enf ? '<span class="muted">dont </span>' : ''}${lib}</td>
      <td class="n"><b>${fmtInd(i, val(i, NCPA, a))}</b>${badgeStatut(statut(i, NCPA, a))}</td><td class="n">${a}</td>
      <td class="evol-cell">${enf ? '' : evolution(i)}</td>${cellules}</tr>`;
  }).join('');
  return `<table><thead><tr><th>Indicateur</th><th class="n">NCPA</th><th class="n">Année</th><th>Évolution</th>
    ${disp ? '<th class="n">Plus faible</th><th class="n">Médiane des communes</th><th class="n">Plus forte</th>' : ''}</tr></thead><tbody>${lignes}</tbody></table>`;
}

/* ---------- document ---------- */
function htmlCouvertureRapport(e){
  const pop = val('population', NCPA), sup = val('superficie_ha', NCPA);
  const nInd = e.themes.reduce((s, t)=>s + idsRapport(t).length, 0);
  return `<section class="atlas-page atlas-couv rapport-couv">
    <div class="eyebrow">Observatoire environnemental</div>
    <h1>Rapport d'ensemble</h1>
    <p class="atlas-sous-titre">Normandie-Cabourg-Pays d'Auge</p>
    <div class="mini-carte atlas-couv-carte">${miniCarte('')}</div>
    <p>${CODES.length} communes · <b>${fmt(pop)}</b> habitants (${derniere('population') ?? ''})
      ${phraseDGF(NCPA) ? '· ' + phraseDGF(NCPA) : ''}
      · ${fmtU('superficie_ha', sup)} · ${pop && sup ? fmt(pop / sup * 100) + ' hab/km²' : ''}</p>
    <p>${e.themes.length === themesRapport().length ? 'Tous les thèmes' : `${e.themes.length} thème${e.themes.length > 1 ? 's' : ''} sur ${themesRapport().length}`}
      · ${nInd} indicateur${nInd > 1 ? 's' : ''} · valeurs de NCPA, évolution et écarts entre communes.</p>
    <p class="petit muted">Données ouvertes.
      Chaque valeur porte son millésime ; méthode : page « Sources et méthode » de l'observatoire.</p>
  </section>
  <section class="atlas-page atlas-sommaire">
    <h2>Sommaire</h2>
    <ol>${e.themes.map(t=>`<li><a href="#rapport-t-${t}" data-ancre="rapport-t-${t}">${esc(THEME[t].l)}</a> <span class="muted petit">${idsRapport(t).length} indicateurs</span></li>`).join('')}
      ${e.blocs.includes('sources') ? '<li><a href="#rapport-sources" data-ancre="rapport-sources">Sources des données</a></li>' : ''}</ol>
    <h3>Lecture</h3>
    <ul class="serre petit">
      <li><b>NCPA</b> : valeur de l'ensemble du territoire à la dernière année disponible. Pour les parts, elle est recalculée sur
        l'ensemble du territoire : ce n'est pas une moyenne des communes.</li>
      <li><b>Évolution</b> : de la première à la dernière année disponible (en points pour les parts).</li>
      ${e.blocs.includes('communes') ? `<li><b>Plus faible, plus forte</b> : commune de valeur extrême parmi les communes renseignées ; « (+ n) » : n autres communes ont
        la même valeur. Une valeur élevée n'est pas forcément favorable.</li>` : ''}
      <li><b>dont</b> : détail d'un indicateur (secteurs, destinations, usages).</li>
    </ul>
  </section>`;
}

function htmlThemeRapport(t, e){
  const th = THEME[t];
  const cles = e.blocs.includes('cles') ? ((CHIFFRES_CLES.find(x=>x[0] === t) || [])[1] || []).filter(i=>IND[i] && annees(i).length) : [];
  const graphes = e.blocs.includes('graphiques') ? graphesTheme(t) : [];
  return `<section class="atlas-page rapport-theme" id="rapport-t-${t}">
    <header class="rapport-tete"><div class="eyebrow">Rapport d'ensemble · NCPA</div><h2>${esc(th.l)}</h2>
      ${(th.comp || []).map(c=>`<span class="puce-comp">${esc(c)}</span>`).join('')}</header>
    ${cles.length ? `<div class="atlas-bloc"><h3>Chiffres clés</h3><div class="grille g4">${cles.map(tuile).join('')}</div></div>` : ''}
    ${graphes.length ? `<div class="atlas-bloc rapport-graphes">${graphes.map(htmlGraphe).join('')}</div>` : ''}
    ${e.blocs.includes('tableaux') ? `<div class="atlas-bloc atlas-tableaux rapport-tableau"><h3>Tous les indicateurs</h3>${htmlTableauRapport(t, e)}</div>` : ''}
  </section>`;
}

function htmlSourcesRapport(e){
  const ids = new Set(e.themes.flatMap(idsRapport).map(i=>IND[i].src));
  /* source d'un graphique sans indicateur (climat futur) */
  if(e.blocs.includes('graphiques')) e.themes.flatMap(graphesTheme).forEach(g=>{ if(g.source) ids.add(g.source) });
  const sources = D.sources.filter(s=>ids.has(s.id));
  return `<section class="atlas-page" id="rapport-sources"><h2>Sources des données</h2>
    <p class="petit muted">Sources des indicateurs des thèmes retenus. Licence Ouverte 2.0 sauf mention contraire.</p>
    <table class="rapport-sources"><thead><tr><th>Producteur</th><th>Jeu de données</th><th>Millésime</th><th>Collecte</th></tr></thead><tbody>`
    + sources.map(s=>`<tr><td><b>${esc(s.p)}</b></td><td>${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.jeu)}</a>` : esc(s.jeu)}</td>
      <td class="petit">${esc(s.millesime)}</td><td class="petit">${esc(s.collecte) || 'n.d.'}</td></tr>`).join('')
    + '</tbody></table></section>';
}

function rendreRapport(e){
  $('rapport-reglages').innerHTML = htmlReglagesRapport(e);
  RAPPORT_GRAPHES = [];
  const blocsTheme = ['cles', 'graphiques', 'tableaux'].some(b=>e.blocs.includes(b));
  $('rapport-resume').textContent = e.themes.length
    ? `${e.themes.length} thème${e.themes.length > 1 ? 's' : ''} · environ ${2 + e.themes.length * (e.blocs.includes('graphiques') ? 2 : 1) + (e.blocs.includes('sources') ? 1 : 0)} pages A4`
    : 'Aucun thème retenu';
  $('rapport-doc').innerHTML = !e.themes.length ? '<p class="muted">Cocher au moins un thème pour composer le rapport.</p>'
    : !blocsTheme ? '<p class="muted">Cocher au moins un contenu (chiffres clés, graphiques ou tableau).</p>'
    : htmlCouvertureRapport(e) + e.themes.map(t=>htmlThemeRapport(t, e)).join('') + (e.blocs.includes('sources') ? htmlSourcesRapport(e) : '');
  dessinerGraphesRapport();
}

function preparerRapport(){
  if(RAPPORT_PRET) return;
  RAPPORT_PRET = true;
  const appliquer = e=>{ memoriser('rapport', '', adresseRapport(e)); rendreRapport(e) };
  $('rapport-reglages').addEventListener('change', ()=>appliquer(lireReglagesRapport()));
  $('rapport-reglages').addEventListener('click', ev=>{
    const b = ev.target.closest && ev.target.closest('button[data-tout], button[data-rien]');
    if(!b) return;
    const champ = b.dataset.tout || b.dataset.rien;
    document.querySelectorAll(`#rapport-reglages input[data-champ="${champ}"]`).forEach(x=>{ x.checked = !!b.dataset.tout });
    appliquer(lireReglagesRapport());
  });
  $('rapport-doc').addEventListener('click', ev=>{
    /* sommaire : défilement vers le chapitre, sans changer l'adresse */
    const a = ev.target.closest && ev.target.closest('a[data-ancre]'), cible = a && $(a.dataset.ancre);
    if(cible){ ev.preventDefault(); if(cible.scrollIntoView) cible.scrollIntoView({behavior: 'smooth', block: 'start'}); return }
    /* tuile : la carte de l'indicateur, ou son évolution s'il n'existe que pour NCPA */
    const tl = ev.target.closest && ev.target.closest('.tuile[data-ind]');
    if(tl) communal(tl.dataset.ind) ? aller('carte', '', {ind: tl.dataset.ind}) : aller('indicateurs', '', {ind: tl.dataset.ind});
  });
  $('rapport-doc').addEventListener('keydown', ev=>{
    const tl = ev.key === 'Enter' && ev.target.closest && ev.target.closest('.tuile[data-ind]');
    if(tl) communal(tl.dataset.ind) ? aller('carte', '', {ind: tl.dataset.ind}) : aller('indicateurs', '', {ind: tl.dataset.ind});
  });
  $('rapport-imprimer').addEventListener('click', ()=>window.print());
}

RENDU.rapport = function(arg, params = {}){
  preparerRapport();
  rendreRapport(etatRapport(params));
};
