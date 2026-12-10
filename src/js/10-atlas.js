/* ==========================================================================
   10. ATLAS : les fiches de plusieurs communes en un document imprimable (PDF depuis le navigateur)
   Couverture, sommaire, puis une fiche par commune : situation, chiffres clés, distinctions, profil,
   tableaux des thèmes retenus. Réglages dans l'adresse :
   #atlas?com=14117,14225&themes=sols,eau&sans=profil   (com et themes absents = tout)
   ========================================================================== */
let ATLAS_PRET = false;
const ATLAS_BLOCS = {distinct: 'Ce qui distingue la commune', profil: `Profil parmi les ${CODES.length} communes`, tableaux: 'Tableaux des indicateurs'};

/* thèmes des tableaux de la fiche (indicateurs communaux, ou de NCPA seulement dans l'encadré) */
const themesAtlas = ()=>themesTableaux();

function etatAtlas(params = {}){
  const liste = (txt, permis)=>txt === undefined ? [...permis] : String(txt).split(',').filter(x=>permis.includes(x));
  const sans = new Set(String(params.sans || '').split(',').filter(Boolean));
  return {communes: liste(params.com, CODES), themes: liste(params.themes, themesAtlas()),
    blocs: Object.keys(ATLAS_BLOCS).filter(b=>!sans.has(b))};
}
function adresseAtlas(e){
  const tout = (xs, permis)=>xs.length === permis.length ? '' : xs.join(',') || 'aucune';
  return {com: tout(e.communes, CODES), themes: tout(e.themes, themesAtlas()),
    sans: Object.keys(ATLAS_BLOCS).filter(b=>!e.blocs.includes(b)).join(',')};
}
/* réglages lus dans les cases cochées */
function lireReglagesAtlas(){
  const coches = champ=>[...document.querySelectorAll(`#atlas-reglages input[data-champ="${champ}"]:checked`)].map(x=>x.value);
  return {communes: CODES.filter(c=>coches('com').includes(c)), themes: themesAtlas().filter(t=>coches('theme').includes(t)),
    blocs: Object.keys(ATLAS_BLOCS).filter(b=>coches('bloc').includes(b))};
}

function htmlReglagesAtlas(e){
  const caseA = (champ, v, lib, on)=>`<label class="case"><input type="checkbox" data-champ="${champ}" value="${esc(v)}" ${on ? 'checked' : ''}>${esc(lib)}</label>`;
  return `<div class="atlas-groupe"><div class="atlas-groupe-tete"><h3>Communes <span class="muted petit">· ${e.communes.length} sur ${CODES.length}</span></h3>
      <button type="button" class="btn" data-tout="com">Toutes</button><button type="button" class="btn" data-rien="com">Aucune</button></div>
      <div class="atlas-cases">${CODES.map(c=>caseA('com', c, D.communes[c], e.communes.includes(c))).join('')}</div></div>
    <div class="atlas-groupe"><div class="atlas-groupe-tete"><h3>Thèmes des tableaux <span class="muted petit">· ${e.themes.length} sur ${themesAtlas().length}</span></h3>
      <button type="button" class="btn" data-tout="theme">Tous</button><button type="button" class="btn" data-rien="theme">Aucun</button></div>
      <div class="atlas-cases">${themesAtlas().map(t=>caseA('theme', t, THEME[t].l, e.themes.includes(t))).join('')}</div></div>
    <div class="atlas-groupe"><div class="atlas-groupe-tete"><h3>Contenu de chaque fiche</h3></div>
      <div class="atlas-cases">${caseA('bloc-fixe', '', 'Situation et chiffres clés', true).replace('<input', '<input disabled')}${
        Object.entries(ATLAS_BLOCS).map(([b, l])=>caseA('bloc', b, l, e.blocs.includes(b))).join('')}</div></div>`;
}

/* thèmes retenus qui ont des indicateurs connus pour NCPA seulement : réunis sur une page en tête d'atlas */
const themesNcpaAtlas = e=>e.blocs.includes('tableaux') ? e.themes.filter(t=>idsEchelleNcpa(t).length) : [];
function htmlPageNcpa(themes){
  return `<section class="atlas-page" id="atlas-ncpa">
    <div class="eyebrow">Atlas des communes · NCPA</div><h2>À l'échelle de NCPA</h2>
    <p class="petit">Indicateurs connus pour l'ensemble de NCPA seulement (station de mesure, inventaire ou service
      intercommunal) : ils n'ont pas de valeur par commune et valent pour chacune des fiches qui suivent.</p>
    <div class="atlas-bloc atlas-tableaux">${themes.map(t=>`<h3 class="atlas-theme">${esc(THEME[t].l)}</h3>${htmlEchelleNcpa(t, false)}`).join('')}</div>
  </section>`;
}

function htmlCouverture(e){
  const sources = (D.sources || []).length;
  return `<section class="atlas-page atlas-couv">
    <div class="eyebrow">Observatoire environnemental</div>
    <h1>Atlas des communes</h1>
    <p class="atlas-sous-titre">Normandie-Cabourg-Pays d'Auge</p>
    <div class="mini-carte atlas-couv-carte">${miniCarteLegere(e.communes.length === 1 ? e.communes[0] : '')}</div>
    <p>${e.communes.length === CODES.length ? `Les ${CODES.length} communes` : `${e.communes.length} commune${e.communes.length > 1 ? 's' : ''} sur ${CODES.length}`}
      · ${e.themes.length} thème${e.themes.length > 1 ? 's' : ''} · indicateurs comparés à NCPA et à la médiane des communes.</p>
    <p class="petit muted">Données ouvertes${sources ? ` (${sources} sources)` : ''}.
      Méthode et millésimes : page « Sources et méthode » de l'observatoire.</p>
  </section>
  <section class="atlas-page atlas-sommaire">
    <h2>Sommaire</h2>
    ${themesNcpaAtlas(e).length ? `<p><a href="#atlas-ncpa" data-ancre="atlas-ncpa">À l'échelle de NCPA</a>
      <span class="muted petit">· indicateurs sans valeur par commune, communs à toutes les fiches</span></p>` : ''}
    <ol>${e.communes.map(c=>`<li><a href="#atlas-c-${c}" data-ancre="atlas-c-${c}">${esc(D.communes[c])}</a> <span class="muted petit">${c}</span></li>`).join('')}</ol>
    ${e.themes.length && e.blocs.includes('tableaux') ? `<h3>Thèmes des tableaux</h3><p class="petit">${e.themes.map(t=>esc(THEME[t].l)).join(' · ')}</p>` : ''}
  </section>`;
}

function htmlFicheAtlas(code, e){
  const pop = val('population', code), sup = val('superficie_ha', code), r = rangDe('population', code);
  let profilHtml = '';
  if(e.blocs.includes('profil')){
    const p = document.createElement('div');
    profil(p, code, idsPour('aplats'), {fond: 'profil-fond'});     /* fond défini une fois en tête d'atlas (defsProfil) */
    profilHtml = `<div class="atlas-bloc"><h3>Profil parmi les ${CODES.length} communes</h3><div class="graph">${p.innerHTML}</div></div>`;
  }
  /* indentation des gabarits retirée : 38 fiches, autant de fois les mêmes blancs */
  return `<article class="atlas-page atlas-fiche" id="atlas-c-${code}">
    <header class="atlas-tete">
      <div><div class="eyebrow">Atlas des communes · NCPA</div><h2>${esc(D.communes[code])}</h2>
        <p class="petit">Code INSEE ${code} · population <b>${fmtU('population', pop)}</b> (${derniere('population') ?? ''}${r ? `, ${r.rang}<sup>e</sup> sur ${r.sur}` : ''})
          ${phraseDGF(code) ? '· ' + phraseDGF(code) : ''}
          · superficie <b>${fmtU('superficie_ha', sup)}</b> · densité <b>${pop && sup ? fmt(pop / sup * 100) + ' hab/km²' : 'n.d.'}</b></p></div>
      <div class="mini-carte atlas-situation">${miniCarteLegere(code)}</div>
    </header>
    <div class="grille g4 fiche-cles">${FICHE_CLES.map(i=>tuileCommune(i, code).replace(' role="link" tabindex="0"', '')).join('')}</div>
    ${e.blocs.includes('distinct') ? `<div class="atlas-bloc">${htmlDistinctions(code).replace(/<h2>/, '<h3>').replace(/<\/h2>/, '</h3>')}</div>` : ''}
    ${profilHtml}
    ${e.blocs.includes('tableaux') && e.themes.length ? `<div class="atlas-bloc atlas-tableaux">${htmlTableaux(code, {themes: e.themes, ancres: false, echelle: false})}${
      themesNcpaAtlas(e).length ? `<p class="petit muted" style="margin:6px 0 0">Indicateurs connus pour NCPA seulement : page
        <a href="#atlas-ncpa" data-ancre="atlas-ncpa">« À l'échelle de NCPA »</a> en tête d'atlas.</p>` : ''}</div>` : ''}
  </article>`.replace(/\n\s+/g, "\n");
}

function rendreAtlas(e){
  const ncpa = themesNcpaAtlas(e);
  $('atlas-reglages').innerHTML = htmlReglagesAtlas(e);
  $('atlas-resume').textContent = e.communes.length
    ? `${e.communes.length} fiche${e.communes.length > 1 ? 's' : ''} · environ ${e.communes.length * (e.blocs.includes('tableaux') ? 3 : 1) + 2 + (ncpa.length ? 1 : 0)} pages A4`
    : 'Aucune commune retenue';
  $('atlas-doc').innerHTML = e.communes.length
    ? defsMiniCarte() + (e.blocs.includes('profil') ? defsProfil(idsPour('aplats')) : '') + htmlCouverture(e) + (ncpa.length ? htmlPageNcpa(ncpa) : '') + e.communes.map(c=>htmlFicheAtlas(c, e)).join('')
    : '<p class="muted">Cocher au moins une commune pour composer l\'atlas.</p>';
}

function preparerAtlas(){
  if(ATLAS_PRET) return;
  ATLAS_PRET = true;
  const appliquer = e=>{ memoriser('atlas', '', adresseAtlas(e)); rendreAtlas(e) };
  $('atlas-reglages').addEventListener('change', ()=>appliquer(lireReglagesAtlas()));
  $('atlas-reglages').addEventListener('click', ev=>{
    const b = ev.target.closest && ev.target.closest('button[data-tout], button[data-rien]');
    if(!b) return;
    const champ = b.dataset.tout || b.dataset.rien;
    document.querySelectorAll(`#atlas-reglages input[data-champ="${champ}"]`).forEach(x=>{ x.checked = !!b.dataset.tout });
    appliquer(lireReglagesAtlas());
  });
  /* sommaire : défilement vers la fiche, sans changer l'adresse de la page */
  $('atlas-doc').addEventListener('click', ev=>{
    const a = ev.target.closest && ev.target.closest('a[data-ancre]'), cible = a && $(a.dataset.ancre);
    if(!cible) return;
    ev.preventDefault();
    if(cible.scrollIntoView) cible.scrollIntoView({behavior: 'smooth', block: 'start'});
  });
  $('atlas-imprimer').addEventListener('click', ()=>window.print());
}

RENDU.atlas = function(arg, params = {}){
  preparerAtlas();
  rendreAtlas(etatAtlas(params));
};
