/* ==========================================================================
   15. L'ESSENTIEL : les messages pour les élus, en tête de la synthèse (#synthese)
   Le mode de lecture (MODE, 04-synthese.js) choisit la forme : « Tout public », le chiffre et son lien ; « Complet », avec le
   graphique et la question à débattre. C'est la même liste.
   Les phrases et leurs chiffres arrivent prêts (DATA.essentiel, scripts/essentiel.py) ; un message que les données
   contredisent n'y est pas. Ce module affiche les messages et la présentation, un message par écran :
   #synthese?message=ges ouvre la présentation sur ce message. Graphiques : ceux du site (02-graphiques.js, 08-pcaet.js).
   Sans aucun message, la synthèse commence par ses chiffres.
   ========================================================================== */
const ESSENTIEL = D.essentiel || {messages: []};
const ETATS_ESSENTIEL = {retard: ['ecart', 'Objectif en retard'], ok: ['ok', 'Sur la trajectoire'], surveiller: ['surveiller', 'À surveiller']};
const NOMBRES = ['zéro', 'un', 'deux', 'trois', 'quatre', 'cinq', 'six', 'sept', 'huit', 'neuf', 'dix'];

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

/* millésime d'un message : dernière année publiée. L'année en cours ne compte qu'une fois touchée (restrictions d'eau),
   comme dans essentiel.py : un mois de janvier sans arrêté n'est pas une année calme */
const EN_COURS = 'année en cours';
const millesimeMessage = m=>annees(m.ind).filter(a=>val(m.ind, NCPA, a) != null
  && !(statut(m.ind, NCPA, a) === EN_COURS && !val(m.ind, NCPA, a))).at(-1);
/* évolution depuis le début de la série, seulement si elle complète le message : pas quand il en donne déjà une (chiffre
   signé, moyennes comparées), pour ne pas opposer deux calculs ; pas quand une des années comparées est incomplète */
function evolutionMessage(m){
  const v = variation(m.ind);
  if(!v || m.refs.length || /^[+−-]/.test(m.chiffre) || v.annees.some(a=>statut(m.ind, NCPA, a))) return '';
  return texteEvolution(m.ind).replace(/ pt (?=depuis)/, ' points ');
}
function repereMessage(m){
  const a = millesimeMessage(m), e = evolutionMessage(m);
  return `<p class="ess-repere">Données <b>${a}</b>${badgeStatut(statut(m.ind, NCPA, a))}${e ? ` · Évolution : ${e}` : ''}</p>`;
}

function htmlMessage(m, i){
  const constat = `<p class="ess-constat"><b class="ess-chiffre">${typo(m.chiffre)}</b> ${typo(m.texte)}</p>
      ${repereMessage(m)}`, lien = adresse('indicateurs', '', {ind: m.ind});
  if(MODE === 'simple') return `<article class="carte-bloc ess-message" id="ess-${esc(m.id)}">
    <div class="ess-texte">${etatEssentiel(m)}
      <h2>${typo(m.titre)}</h2>
      ${constat}
      <p class="petit muted">${typo(m.note)}</p>
      <p class="ess-lien no-print"><a href="${esc(lien)}">Voir le détail<span class="lecteur-ecran"> : ${typo(m.titre)}</span></a></p></div></article>`;
  return `<article class="carte-bloc ess-message" id="ess-${esc(m.id)}">
    <div class="ess-texte">${etatEssentiel(m)}
      <h2>${i + 1}. ${typo(m.titre)}</h2>
      ${constat}
      <p class="ess-question"><b>À débattre :</b> ${typo(m.question)}</p>
      <p class="petit muted">${typo(m.note)} <a class="no-print" href="${esc(lien)}">Voir le détail et la source</a></p></div>
    <div class="ess-graphe"><div class="graph" data-ess="${esc(m.id)}"></div>
      ${legendeEssentiel(m) ? `<p class="petit muted">${typo(legendeEssentiel(m))}</p>` : ''}</div></article>`;
}

/* appelée par RENDU.synthese */
function rendreEssentiel(params = {}){
  const M = ESSENTIEL.messages, n = M.length, simple = MODE === 'simple';
  $('synthese-essentiel').hidden = !n;
  $('ess-outils').hidden = simple;
  $('ess-suite').hidden = !simple;
  $('ess-complet').onclick = lireComplet;
  $('ess-liste').className = simple ? 'ess-liste simple' : 'ess-liste';
  $('ess-compte').textContent = `Normandie-Cabourg-Pays d'Auge en ${NOMBRES[n] || n} ${simple ? 'chiffre' : 'message'}${n > 1 ? 's' : ''}`;
  $('ess-presenter').onclick = ()=>{ ouvrirPresentation(M[0].id); pleinEcran() };
  $('ess-imprimer').onclick = imprimerMessages;
  $('ess-chiffres').onclick = ()=>$('synthese-chiffres').scrollIntoView({behavior: 'smooth', block: 'start'});
  $('ess-liste').innerHTML = M.map(htmlMessage).join('');
  document.querySelectorAll('#ess-liste [data-ess]').forEach(el=>dessinerEssentiel(el, M.find(m=>m.id === el.dataset.ess)));
  $('ess-pied').textContent = `Données ouvertes, version du ${dateFr(BUILD.date)}`
    + (typeof location !== 'undefined' && /^http/.test(location.protocol || '') ? ` · ${location.origin}${location.pathname}#synthese` : '');
  if(M.some(m=>m.id === params.message)) ouvrirPresentation(params.message);
  else fermerPresentation(false);
}
/* les messages seuls, sur deux pages A4 ; le titre sert de nom au PDF */
function imprimerMessages(){
  document.body.classList.toggle('messages-seuls', true);
  document.title = 'L\'essentiel · Observatoire environnemental · NCPA';
  window.addEventListener('afterprint', ()=>{ document.body.classList.toggle('messages-seuls', false); titrePage('synthese') }, {once: true});
  window.print();
}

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
  $('ess-prec').disabled = SCENE === 0;
  $('ess-suiv').disabled = SCENE === M.length - 1;
  memoriser('synthese', '', {message: m.id, mode: MODE_ADRESSE});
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
  memoriser('synthese', '', {mode: MODE_ADRESSE});
  const e = $('ess-' + m.id);
  if(e?.scrollIntoView) e.scrollIntoView({block: 'center'});
  /* « Présenter » n'est affiché qu'en mode Complet : sinon, le lien du message */
  const cible = MODE === 'complet' ? $('ess-presenter') : e?.querySelector?.('.ess-lien a');
  if(cible?.focus) cible.focus({preventScroll: true});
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
