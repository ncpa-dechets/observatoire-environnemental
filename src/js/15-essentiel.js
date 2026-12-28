/* ==========================================================================
   15. L'ESSENTIEL : sept messages pour les élus (#essentiel)
   Les phrases et leurs chiffres arrivent prêts (DATA.essentiel, scripts/essentiel.py) ; un message que les données
   contredisent n'y est pas. Ce module affiche la page et la présentation, un message par écran :
   #essentiel?message=ges ouvre la présentation sur ce message. Graphiques : ceux du site (02-graphiques.js, 08-pcaet.js).
   Tant que la page est hors du menu (ESSENTIEL_AU_MENU, build_site.py), un bandeau la dit non validée.
   ========================================================================== */
const ESSENTIEL = D.essentiel || {menu: false, messages: []};
const ETATS_ESSENTIEL = {retard: ['ecart', 'Objectif en retard'], ok: ['ok', 'Sur la trajectoire'], surveiller: ['surveiller', 'À surveiller']};
const NOMBRES = ['zéro', 'un', 'deux', 'trois', 'quatre', 'cinq', 'six', 'sept', 'huit', 'neuf', 'dix'];
const BANDEAU_ESSENTIEL = 'Version de travail, non validée';

/* graphique d'un message, dessiné dans un conteneur déjà inséré */
const serieNcpa = ind=>annees(ind).map(a=>({x: a, y: val(ind, NCPA, a), s: statut(ind, NCPA, a)}));
const GRAPHES_ESSENTIEL = {
  sols: (el, m)=>histogramme(el, m.ind, serieNcpa(m.ind),
    m.refs.map((r, i)=>({v: r.v, l: r.l, couleur: i ? '#1B211F' : '#5F6B6D', tiret: i > 0}))),
  eau: (el, m)=>histogramme(el, m.ind, serieNcpa(m.ind)),
  deplacements: el=>barres100(el, [['Voiture', 'part_navettes_voiture'], ['À pied', 'part_navettes_marche'], ['Vélo', 'part_navettes_velo'],
    ['Transports en commun', 'part_navettes_tc']].filter(([, ind])=>IND[ind]).map(([lib, ind])=>({lib, ind})), 'Part des actifs (barre pleine = 100 %).'),
  mer: el=>barres100(el, [['Mer', 'part_eaip_sm'], ['Cours d\'eau', 'part_eaip_ce']].filter(([, ind])=>IND[ind]).map(([lib, ind])=>({lib, ind})),
    'Part du territoire exposée (barre pleine = 100 %). Les deux peuvent se recouvrir.'),
};
const LEGENDES_ESSENTIEL = {eau: 'Jours de restriction par an.', sols: 'Hectares consommés par an.'};
/* espace insécable avant « ? », « : » et « % », et entre un nombre et son unité : jamais de signe seul en début de ligne */
const typo = s=>esc(String(s).replace(/ ([?!:%])/g, '\u00a0$1').replace(/(\d) (?=GWh|ha\b|jours)/g, '$1\u00a0'));
const LEGENDE_TRAJ = 'Trait plein : constaté. Tirets : trajectoire visée.';

function dessinerEssentiel(el, m){
  if(!el) return;
  if(GRAPHES_ESSENTIEL[m.id]) return GRAPHES_ESSENTIEL[m.id](el, m);
  const t = trajectoire(m.ind);
  if(t){ el.classList.add('traj-graph'); graphiqueTrajectoire(el, m.ind, t) }
}
const etatEssentiel = m=>`<span class="etat-traj etat-${ETATS_ESSENTIEL[m.etat][0]}">${ETATS_ESSENTIEL[m.etat][1]}</span>`;
const legendeEssentiel = m=>GRAPHES_ESSENTIEL[m.id] ? LEGENDES_ESSENTIEL[m.id] || '' : LEGENDE_TRAJ;

function htmlMessage(m, i){
  return `<article class="carte-bloc ess-message" id="ess-${esc(m.id)}">
    <div class="ess-texte">${etatEssentiel(m)}
      <h2>${i + 1}. ${typo(m.titre)}</h2>
      <p class="ess-constat"><b class="ess-chiffre">${typo(m.chiffre)}</b> ${typo(m.texte)}</p>
      <p class="ess-question"><b>À débattre :</b> ${typo(m.question)}</p>
      <p class="petit muted">${typo(m.note)} <a class="no-print" href="${esc(adresse('indicateurs', '', {ind: m.ind}))}">Voir le détail et la source</a></p></div>
    <div class="ess-graphe"><div class="graph" data-ess="${esc(m.id)}"></div>
      ${legendeEssentiel(m) ? `<p class="petit muted">${typo(legendeEssentiel(m))}</p>` : ''}</div></article>`;
}

RENDU.essentiel = function(arg, params = {}){
  const M = ESSENTIEL.messages, n = M.length;
  $('ess-compte').textContent = n ? `Normandie-Cabourg-Pays d'Auge en ${NOMBRES[n] || n} message${n > 1 ? 's' : ''}` : 'Normandie-Cabourg-Pays d\'Auge';
  $('ess-bandeau').hidden = ESSENTIEL.menu;
  $('ess-bandeau').textContent = BANDEAU_ESSENTIEL;
  $('ess-presenter').hidden = !n;
  $('ess-presenter').onclick = ()=>{ ouvrirPresentation(M[0].id); pleinEcran() };
  $('ess-imprimer').onclick = ()=>window.print();
  $('ess-liste').innerHTML = n ? M.map(htmlMessage).join('')
    : `<div class="carte-bloc"><p style="margin:0">Aucun message à afficher : ils sont en cours de relecture. Les chiffres clés sont dans la <a href="#synthese">synthèse</a>.</p></div>`;
  document.querySelectorAll('#ess-liste [data-ess]').forEach(el=>dessinerEssentiel(el, M.find(m=>m.id === el.dataset.ess)));
  $('ess-pied').textContent = `Données ouvertes, version du ${dateFr(BUILD.date)}`
    + (typeof location !== 'undefined' && /^http/.test(location.protocol || '') ? ` · ${location.origin}${location.pathname}#essentiel` : '');
  if(M.some(m=>m.id === params.message)) ouvrirPresentation(params.message);
  else fermerPresentation(false);
};

/* ---------- présentation : un message par écran ---------- */
let SCENE = -1;                       /* rang du message présenté, -1 : fermée */
const HORS_SCENE = ['.entete', 'main', 'footer'];

function rendreScene(){
  const M = ESSENTIEL.messages, m = M[SCENE];
  $('ess-scene-corps').innerHTML = `<div class="ess-texte">${etatEssentiel(m)}
      <h2 id="ess-scene-titre" tabindex="-1">${typo(m.titre)}</h2>
      <p class="ess-constat"><b class="ess-chiffre">${typo(m.chiffre)}</b> ${typo(m.texte)}</p>
      <p class="ess-question"><b>À débattre :</b> ${typo(m.question)}</p></div>
    <div class="ess-graphe"><div class="graph" id="ess-scene-graphe"></div>
      <p class="muted">${typo([legendeEssentiel(m), m.note].filter(Boolean).join(' '))}</p></div>`;
  dessinerEssentiel($('ess-scene-graphe'), m);
  $('ess-rang').textContent = `${SCENE + 1} / ${M.length}`;
  $('ess-scene-bandeau').textContent = ESSENTIEL.menu ? '' : BANDEAU_ESSENTIEL;
  $('ess-prec').disabled = SCENE === 0;
  $('ess-suiv').disabled = SCENE === M.length - 1;
  memoriser('essentiel', '', {message: m.id});
  const titre = $('ess-scene-titre');
  if(titre?.focus) titre.focus({preventScroll: true});
}
function ouvrirPresentation(id){
  SCENE = Math.max(0, ESSENTIEL.messages.findIndex(m=>m.id === id));
  $('ess-scene').hidden = false;
  document.body.classList.toggle('presentation', true);
  HORS_SCENE.forEach(s=>{ const e = document.querySelector(s); if(e) e.inert = true });
  rendreScene();
}
/* pas : +1 suivant, -1 précédent ; sans effet au premier et au dernier message */
function allerMessage(pas){
  const i = Math.max(0, Math.min(ESSENTIEL.messages.length - 1, SCENE + pas));
  if(SCENE >= 0 && i !== SCENE){ SCENE = i; rendreScene() }
}
/* revenir : garde la page et remontre le message qui était présenté */
function fermerPresentation(revenir = true){
  if(SCENE < 0) return;
  const m = ESSENTIEL.messages[SCENE];
  SCENE = -1;
  $('ess-scene').hidden = true;
  document.body.classList.toggle('presentation', false);
  $('ess-scene-corps').innerHTML = '';
  HORS_SCENE.forEach(s=>{ const e = document.querySelector(s); if(e) e.inert = false });
  if(document.fullscreenElement && document.exitFullscreen) document.exitFullscreen().catch(()=>{});
  if(!revenir) return;
  memoriser('essentiel');
  const e = $('ess-' + m.id);
  if(e?.scrollIntoView) e.scrollIntoView({block: 'center'});
  if($('ess-presenter').focus) $('ess-presenter').focus({preventScroll: true});
}
function pleinEcran(){
  const r = document.documentElement;
  if(r?.requestFullscreen) r.requestFullscreen().catch(()=>{});      /* refusé : la présentation occupe la fenêtre */
}
/* clavier et télécommande (Page suivante, Page précédente). Un graphique qui a le focus garde ses flèches (il annule
   l'événement) et un bouton garde Espace et Entrée. */
function toucheScene(ev){
  if(SCENE < 0 || ev.defaultPrevented || ev.ctrlKey || ev.altKey || ev.metaKey) return;
  if(ev.key === ' ' && ev.target?.closest?.('button')) return;
  const pas = {ArrowRight: 1, ArrowDown: 1, PageDown: 1, ' ': 1, ArrowLeft: -1, ArrowUp: -1, PageUp: -1, Home: -99, End: 99}[ev.key];
  if(ev.key === 'Escape'){ ev.preventDefault(); fermerPresentation() }
  else if(pas){ ev.preventDefault(); allerMessage(pas) }
}
function brancherPresentation(){
  $('ess-prec').addEventListener('click', ()=>allerMessage(-1));
  $('ess-suiv').addEventListener('click', ()=>allerMessage(1));
  $('ess-fermer').addEventListener('click', ()=>fermerPresentation());
  document.addEventListener('keydown', toucheScene);
  /* Échap en plein écran : le navigateur quitte le plein écran sans transmettre la touche */
  document.addEventListener('fullscreenchange', ()=>{ if(!document.fullscreenElement) fermerPresentation() });
}
