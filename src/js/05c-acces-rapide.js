/* ==========================================================================
   05c. ACCÈS RAPIDE : champ en tête de la synthèse, vers une commune (sa fiche) ou un indicateur (la carte, ou son
   évolution s'il n'est connu que pour NCPA). Moteur et synonymes : 05b-recherche.js.
   ========================================================================== */
const MAX_ACCES = 6, MAX_ACCES_COMMUNES = 3;      /* suggestions en tout ; communes quand il y a aussi des indicateurs */

/* communes dont le nom contient un mot commençant par chaque mot tapé, ou dont le code INSEE commence ainsi */
function communesTrouvees(q){
  const n = normRecherche(q), mots = motsUtiles(q);
  if(!mots.length) return [];
  const rang = c=>{
    const nom = normRecherche(D.communes[c]);
    if(nom === n || c === n) return 0;
    if(nom.startsWith(n)) return 1;
    return mots.every(m=>` ${nom}`.includes(' ' + m)) || (/^\d{3,}$/.test(n) && c.startsWith(n)) ? 2 : 9;
  };
  return CODES.map(c=>({c, r: rang(c)})).filter(x=>x.r < 9).sort((a, b)=>a.r - b.r);
}

/* {items: [{groupe, lib, info, vers: [page, arg, réglages]}], defaut: rang suivi par Entrée sans choix} */
function suggestionsAcces(q){
  const rien = {items: [], defaut: -1};
  if(normRecherche(q).length < 2) return rien;
  const trouves = rechercherIndicateurs(q);
  if(!trouves) return rien;
  const communes = communesTrouvees(q);
  /* un détail est représenté par son parent ; la description seule ne compte que si rien de mieux ne sort */
  const tous = [...trouves].filter(([i])=>!trouves.has(IND[i].parent)).sort((a, b)=>a[1] - b[1]);
  const bons = tous.filter(x=>x[1] < 2), ind = bons.length || communes.length ? bons : tous;
  const itemsCom = communes.slice(0, ind.length ? MAX_ACCES_COMMUNES : MAX_ACCES)
    .map(({c})=>({groupe: 'Communes', lib: D.communes[c], info: 'Fiche commune', vers: ['commune', c, {}]}));
  const itemsInd = ind.slice(0, MAX_ACCES - itemsCom.length).map(([i])=>({groupe: 'Indicateurs', lib: IND[i].l,
    info: `${THEME[IND[i].t].l} · ${communal(i) ? 'Carte' : 'Évolution'}`, vers: [communal(i) ? 'carte' : 'indicateurs', '', {ind: i}]}));
  const items = [...itemsCom, ...itemsInd];
  if(ind.length && trouves.size > 1) items.push({groupe: 'Indicateurs', suite: true, info: '',
    lib: `Voir les ${trouves.size} indicateurs trouvés`, vers: ['indicateurs', '', {q: q.trim()}]});
  const versCommune = communes.length && (communes[0].r === 0 || !ind.length);
  return {items, defaut: !items.length ? -1 : versCommune ? 0 : items.at(-1).suite ? items.length - 1 : itemsCom.length};
}

/* contenu du panneau (chaîne HTML : testable hors navigateur) ; vide : rien à chercher encore */
function panneauAcces({items}, q){
  if(!items.length) return normRecherche(q).length < 2 || !motsUtiles(q).length ? ''
    : `<p class="acces-note" role="status">Aucun résultat pour « ${esc(q.trim())} ». Essayez un mot plus général, ou parcourez les thèmes.</p>`;
  const groupes = [...new Set(items.map(x=>x.groupe))];
  const option = (x, k)=>`<div role="option" id="acces-${k}" data-rang="${k}" aria-selected="false" class="acces-option${x.suite ? ' suite' : ''}">
      <span>${esc(x.lib)}</span>${x.info ? `<span class="acces-info">${esc(x.info)}</span>` : ''}</div>`;
  const autres = items.some(x=>x.groupe === 'Indicateurs') ? synonymesUtilises(q) : [];
  return `<div role="listbox" id="acces-liste" aria-label="Suggestions">${groupes.map(g=>`<div role="group" aria-label="${g}">
      <div class="acces-groupe" aria-hidden="true">${g}</div>${items.map((x, k)=>x.groupe === g ? option(x, k) : '').join('')}</div>`).join('')}</div>`
    + (autres.length ? `<p class="acces-note">Recherche étendue à : ${esc(autres.join(', '))}.</p>` : '');
}

const ACCES = {items: [], defaut: -1, actif: -1};
function fermerAcces(){
  const champ = $('acces-champ');
  $('acces-panneau').hidden = true;
  ACCES.actif = -1;
  champ.setAttribute('aria-expanded', 'false');
  champ.removeAttribute('aria-activedescendant');
}
function ouvrirAcces(){
  const champ = $('acces-champ'), h = panneauAcces(Object.assign(ACCES, suggestionsAcces(champ.value)), champ.value);
  fermerAcces();
  $('acces-panneau').innerHTML = h;
  $('acces-panneau').hidden = !h;
  champ.setAttribute('aria-expanded', String(ACCES.items.length > 0));
}
/* suggestion choisie aux flèches ; le focus reste dans le champ */
function activerAcces(k){
  ACCES.actif = k;
  $('acces-panneau').querySelectorAll('[data-rang]').forEach(e=>e.setAttribute('aria-selected', String(+e.dataset.rang === k)));
  $('acces-champ').setAttribute('aria-activedescendant', 'acces-' + k);
}
function suivreAcces(k){
  const x = ACCES.items[k];
  if(x) aller(...x.vers);
}
/* appelé à chaque affichage de la synthèse : champ vide, panneau fermé */
function preparerAcces(){
  const champ = $('acces-champ'), panneau = $('acces-panneau');
  champ.value = '';
  fermerAcces();
  if(champ.dataset.pret) return;
  champ.dataset.pret = 1;
  champ.addEventListener('input', ouvrirAcces);
  champ.addEventListener('focus', ()=>{ if(champ.value) ouvrirAcces() });
  champ.addEventListener('blur', fermerAcces);
  champ.addEventListener('keydown', e=>{
    if(e.isComposing) return;
    const ferme = panneau.hidden, n = ACCES.items.length;
    if(e.key === 'Escape' && !ferme){ e.preventDefault(); fermerAcces() }      /* premier Échap : ferme, garde le texte */
    else if((e.key === 'ArrowDown' || e.key === 'ArrowUp') && champ.value){
      e.preventDefault();
      if(ferme) ouvrirAcces();
      else if(n) activerAcces(e.key === 'ArrowDown' ? (ACCES.actif + 1) % n : (ACCES.actif <= 0 ? n : ACCES.actif) - 1);
    }
    else if(e.key === 'Enter'){
      e.preventDefault();
      if(ferme) ouvrirAcces();
      suivreAcces(ACCES.actif >= 0 ? ACCES.actif : ACCES.defaut);
    }
  });
  panneau.addEventListener('mousedown', e=>e.preventDefault());                /* le champ garde le focus pendant le clic */
  panneau.addEventListener('click', e=>{
    const o = e.target.closest('[data-rang]');
    if(o) suivreAcces(+o.dataset.rang);
  });
}
