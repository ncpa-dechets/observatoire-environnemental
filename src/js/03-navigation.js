/* ==========================================================================
   03. NAVIGATION : une adresse par page, réglages compris
   #carte?ind=part_znieff1&annee=2026 · #commune/14117 · #indicateurs?theme=sols
   ========================================================================== */
const PAGES = ['synthese','carte','indicateurs','commune','atlas','rapport','pcaet','sources','donnees'];
const ACCUEIL = 'synthese';                               /* adresse vide ou inconnue */
const ANCIENNES_PAGES = {essentiel: 'synthese'};          /* liens déjà partagés : « L'essentiel » a rejoint la synthèse */
const RENDU = {};           /* page → fonction(arg, params), déclarée par chaque module */
/* un onglet peut réunir plusieurs pages (data-groupe) : « Fiches et rapports » = fiche commune, atlas, rapport NCPA,
   choisies en haut de page (.choix-doc) */
const ongletDe = (b, page)=>b.dataset.p === page || (b.dataset.groupe || '').split(' ').includes(page);

/* le chemin est découpé avant d'être décodé : une valeur qui contient « & », « ? » ou « / » reste entière, et un
   « % » mal formé (lien recopié à la main) ne bloque pas la page ; URLSearchParams décode les réglages */
const decoder = s=>{ try { return decodeURIComponent(s) } catch(e){ return s } };
function lireAdresse(){
  const h = (typeof location !== 'undefined' ? location.hash : '').slice(1);
  const i = h.indexOf('?'), chemin = i < 0 ? h : h.slice(0, i), q = i < 0 ? '' : h.slice(i + 1);
  const [lu, ...reste] = chemin.split('/').map(decoder);
  const p = Object.hasOwn(ANCIENNES_PAGES, lu) ? ANCIENNES_PAGES[lu] : lu;
  let params = {};
  try { params = Object.fromEntries(new URLSearchParams(q)) } catch(e){ /* réglages illisibles : valeurs par défaut */ }
  return {page: PAGES.includes(p) ? p : ACCUEIL, arg: reste.join('/'), params};
}
function adresse(page, arg = '', params = {}){
  const q = new URLSearchParams(Object.entries(params).filter(([,v])=>v!=='' && v!=null)).toString();
  return '#' + page + (arg ? '/' + arg : '') + (q ? '?' + q : '');
}
/* navigation vers une autre page */
function aller(page, arg = '', params = {}){
  const h = adresse(page, arg, params);
  if(location.hash === h) afficher(); else location.hash = h;
}
/* mise à jour des réglages de la page courante, sans redessiner */
function memoriser(page, arg = '', params = {}){
  if(typeof history !== 'undefined' && history.replaceState) history.replaceState(null, '', adresse(page, arg, params));
}
function afficher(){
  const {page, arg, params} = lireAdresse();
  document.querySelectorAll('.page').forEach(s=>s.classList.toggle('on', s.id === 'p-' + page));
  document.querySelectorAll('#onglets button').forEach(b=>{
    b.classList.toggle('on', ongletDe(b, page));
    if(ongletDe(b, page)) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  });
  /* la page carte occupe tout l'écran sous l'en-tête */
  document.body.classList.toggle('plein-ecran', page === 'carte');
  hauteurEntete();
  if(page !== 'synthese') fermerPresentation(false);
  if(RENDU[page]) RENDU[page](arg, params);
  glossairePage(page);
  titrePage(page);
  window.scrollTo(0, 0);
  /* #sources?ancre=source-orecan : lien « Voir la source et la méthode » du glossaire */
  if(params.ancre) ciblerAncre(params.ancre);
}
/* sigles du glossaire soulignés sur la page affichée (pas sur la carte plein écran) */
function glossairePage(page){
  if(page === 'synthese' && MODE === 'simple') applyGlossary($('synthese-essentiel'), GLOSSAIRE);
  else if(page !== 'carte') applyGlossary($('p-' + page));
}
/* défile jusqu'à un élément, lui donne le focus et le surligne un instant */
function ciblerAncre(id){
  const e = document.getElementById(id);
  if(!e || !e.scrollIntoView) return;
  if(!e.hasAttribute('tabindex')) e.setAttribute('tabindex', '-1');
  e.scrollIntoView({block: 'center'});
  e.focus({preventScroll: true});
  e.classList.remove('cible-glossaire');
  void e.offsetWidth;                          /* relance l'animation si la même ligne est visée deux fois */
  e.classList.add('cible-glossaire');
  setTimeout(()=>e.classList.remove('cible-glossaire'), 2400);
}
/* rendus internes à une page (filtres, réglages de l'atlas…) : le glossaire repasse, une fois par image ;
   ses propres modifications sont faites observateur débranché */
function observerGlossaire(){
  const main = document.querySelector('main'), opts = {childList: true, subtree: true};
  if(!main || typeof MutationObserver === 'undefined') return;
  let prevu = 0;
  const obs = new MutationObserver(()=>{
    if(prevu) return;
    prevu = requestAnimationFrame(()=>{
      prevu = 0;
      obs.disconnect();
      glossairePage(lireAdresse().page);
      obs.observe(main, opts);
    });
  });
  obs.observe(main, opts);
}
/* titre de l'onglet du navigateur, repris comme nom de fichier à l'enregistrement en PDF */
const TITRES = {synthese: 'Synthèse', carte: 'Carte', indicateurs: 'Indicateurs', atlas: 'Atlas des communes',
  rapport: 'Rapport NCPA', pcaet: 'Suivi du PCAET', sources: 'Sources et méthode', donnees: 'Télécharger les données'};
function titrePage(page){
  const t = page === 'commune' && typeof FICHE_CODE !== 'undefined' && FICHE_CODE ? `Fiche ${D.communes[FICHE_CODE]}` : TITRES[page];
  document.title = `${t ? t + ' · ' : ''}Observatoire environnemental · NCPA`;
}
function hauteurEntete(){
  const e = document.querySelector('.entete'), r = document.documentElement;
  if(e && r && r.style && e.offsetHeight) r.style.setProperty('--h-entete', e.offsetHeight + 'px');
}
/* impression : les blocs repliés de la page affichée s'impriment ouverts, puis retrouvent leur état */
const REPLIABLES = '.page.on details.repliable:not([open]), .page.on details.theme-suite:not([open])';
let OUVERTS_IMPRESSION = [];
function deplierImpression(){
  document.body.classList.toggle('impression', true);
  const d = [...document.querySelectorAll(REPLIABLES)];
  d.forEach(e=>{ e.open = true });
  OUVERTS_IMPRESSION.push(...d);
  if(d.some(e=>e.id === 'bloc-flux')) grapheFlux();
}
function replierImpression(){
  OUVERTS_IMPRESSION.forEach(e=>{ e.open = false });
  OUVERTS_IMPRESSION = [];
  document.body.classList.toggle('impression', false);
}
function demarrer(){
  window.addEventListener('resize', hauteurEntete);
  window.addEventListener('beforeprint', deplierImpression);
  window.addEventListener('afterprint', replierImpression);
  infobullesSvg(document);
  glossaireInteractif(document, GLOSSAIRE, '');
  observerGlossaire();
  brancherExportHtml();
  /* la fiche rouvre la dernière commune consultée */
  const allerDoc = p=>aller(p, p === 'commune' ? FICHE_CODE : '');
  document.querySelectorAll('#onglets button').forEach(b=>b.addEventListener('click', ()=>allerDoc(b.dataset.p)));
  document.querySelectorAll('.choix-doc button[data-doc]').forEach(b=>b.addEventListener('click', ()=>{
    if(b.getAttribute('aria-pressed') !== 'true') allerDoc(b.dataset.doc);
  }));
  document.querySelectorAll('#pcaet-choix button').forEach(b=>b.addEventListener('click', ()=>{
    if(b.getAttribute('aria-pressed') !== 'true') aller('pcaet', b.dataset.volet === VOLETS_PCAET[0] ? '' : b.dataset.volet);
  }));
  window.addEventListener('hashchange', afficher);
  $('copier-lien').addEventListener('click', ()=>{
    const b = $('copier-lien');
    (navigator.clipboard ? navigator.clipboard.writeText(location.href) : Promise.reject())
      .then(()=>{ b.textContent = 'Lien copié'; setTimeout(()=>b.textContent = 'Copier le lien', 1600) })
      .catch(()=>prompt('Adresse de cette page :', location.href));
  });
  $('build-info').textContent = `Version ${BUILD.version} · construite le ${BUILD.date}`;
  /* nombres écrits dans le gabarit, recalculés d'après les données */
  const COMPTES = {communes: CODES.length, sources: D.sources.length};
  document.querySelectorAll('[data-compte]').forEach(e=>{ if(COMPTES[e.dataset.compte] != null) e.textContent = COMPTES[e.dataset.compte] });
  brancherPresentation();
  afficher();
  brancherGuide();
}
