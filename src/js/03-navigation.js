/* ==========================================================================
   03. NAVIGATION — une adresse par page, réglages compris
   #carte?ind=part_znieff1&annee=2026 · #commune/14117 · #indicateurs?theme=sols
   ========================================================================== */
const PAGES = ['synthese','carte','indicateurs','commune','atlas','rapport','pcaet','sources'];
const RENDU = {};           /* page → fonction(arg, params), déclarée par chaque module */
/* un onglet peut réunir plusieurs pages (data-groupe) : « Fiches et rapports » = fiche commune, atlas, rapport NCPA,
   choisies en haut de page (.choix-doc) */
const ongletDe = (b, page)=>b.dataset.p === page || (b.dataset.groupe || '').split(' ').includes(page);

function lireAdresse(){
  const h = decodeURIComponent((typeof location !== 'undefined' ? location.hash : '').slice(1));
  const [chemin, q = ''] = h.split('?');
  const [p, arg = ''] = chemin.split('/');
  return {page: PAGES.includes(p) ? p : 'synthese', arg, params: Object.fromEntries(new URLSearchParams(q))};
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
  document.querySelectorAll('#onglets button').forEach(b=>b.classList.toggle('on', ongletDe(b, page)));
  /* la page carte occupe tout l'écran sous l'en-tête */
  document.body.classList.toggle('plein-ecran', page === 'carte');
  hauteurEntete();
  if(RENDU[page]) RENDU[page](arg, params);
  window.scrollTo(0, 0);
}
function hauteurEntete(){
  const e = document.querySelector('.entete'), r = document.documentElement;
  if(e && r && r.style && e.offsetHeight) r.style.setProperty('--h-entete', e.offsetHeight + 'px');
}
function demarrer(){
  window.addEventListener('resize', hauteurEntete);
  /* la fiche rouvre la dernière commune consultée */
  const allerDoc = p=>aller(p, p === 'commune' ? FICHE_CODE : '');
  document.querySelectorAll('#onglets button').forEach(b=>b.addEventListener('click', ()=>allerDoc(b.dataset.p)));
  document.querySelectorAll('.choix-doc button').forEach(b=>b.addEventListener('click', ()=>{
    if(b.getAttribute('aria-pressed') !== 'true') allerDoc(b.dataset.doc);
  }));
  window.addEventListener('hashchange', afficher);
  $('copier-lien').addEventListener('click', ()=>{
    const b = $('copier-lien');
    (navigator.clipboard ? navigator.clipboard.writeText(location.href) : Promise.reject())
      .then(()=>{ b.textContent = 'Lien copié'; setTimeout(()=>b.textContent = 'Copier le lien', 1600) })
      .catch(()=>prompt('Adresse de cette page :', location.href));
  });
  $('build-info').textContent = `Version ${BUILD.version} · construite le ${BUILD.date}`;
  afficher();
}
