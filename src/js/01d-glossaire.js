/* ==========================================================================
   01d. GLOSSAIRE : sigles et notions techniques expliqués en place
   GLOSSAIRE : le dictionnaire, une entrée par notion. applyGlossary(racine) souligne la première occurrence de chaque
   terme par section ; glossaireInteractif(…) gère l'infobulle unique (survol, focus, tap). Ajouter un terme : une
   entrée ici, rien d'autre.
     term          forme exacte cherchée dans le texte, reprise dans data-term
     fullName      développement du sigle (en gras dans l'infobulle)
     definition    une à deux phrases, 160 à 180 caractères environ
     sourceAnchor  (facultatif) ligne du journal des sources : #source-<code_source de data/config/sources.csv>
     variants      (facultatif) autres graphies rattachées au même terme (Cerema pour CEREMA)
     caseSensitive (facultatif, vrai par défaut) faux : la casse est ignorée
     toutPublic    (facultatif) souligné seulement dans la synthèse « Tout public » : trop courant ailleurs
   ========================================================================== */
const GLOSSAIRE = [
  {term: 'ORECAN', fullName: 'Observatoire régional énergie climat air de Normandie',
    definition: 'Observatoire régional animé par Atmo Normandie et Biomasse Normandie : il inventorie les consommations d\'énergie, les émissions de gaz à effet de serre et les énergies renouvelables.',
    sourceAnchor: '#source-orecan'},
  {term: 'IREP', fullName: 'Registre français des émissions polluantes',
    definition: 'Registre national où les industries soumises à déclaration indiquent chaque année leurs rejets à l\'air et à l\'eau et leurs déchets, au-delà d\'un seuil par polluant.',
    sourceAnchor: '#source-irep'},
  {term: 'ZAN', fullName: 'Zéro artificialisation nette',
    definition: 'Objectif de la loi Climat et résilience (2021) : diviser par deux la consommation d\'espaces naturels, agricoles et forestiers d\'ici 2031, puis compenser toute artificialisation en 2050.',
    sourceAnchor: '#source-cerema'},
  {term: 'ALDO', fullName: 'Outil ALDO de l\'ADEME',
    definition: 'Outil de l\'ADEME qui estime le carbone stocké dans les sols, les forêts et les produits bois d\'un territoire, et ce qu\'ils absorbent chaque année, d\'après des valeurs de référence.',
    sourceAnchor: '#source-ademe_aldo'},
  {term: 'EES', fullName: 'Évaluation environnementale stratégique',
    definition: 'Analyse obligatoire des effets du plan climat sur l\'eau, les sols, la biodiversité ou les paysages, avec des mesures pour éviter, réduire ou compenser ses impacts et un suivi.'},
  {term: 'CITEPA', fullName: 'Centre interprofessionnel technique d\'études de la pollution atmosphérique',
    definition: 'Organisme qui établit pour l\'État l\'inventaire officiel des émissions de gaz à effet de serre et de polluants ; sa version territorialisée donne ici un ordre de grandeur par commune.',
    sourceAnchor: '#source-citepa_igt'},
  {term: 'Agence ORE', fullName: 'Agence des opérateurs de réseaux d\'énergie',
    definition: 'Association des gestionnaires de réseaux d\'électricité et de gaz (Enedis, GRDF…) ; elle publie les consommations annuelles d\'énergie par commune et par secteur d\'activité.',
    sourceAnchor: '#source-ore'},
  {term: 'ODRÉ', fullName: 'Open Data Réseaux Énergies', variants: ['ODRE'],
    definition: 'Plateforme de données ouvertes des gestionnaires de réseaux d\'énergie ; elle diffuse notamment le registre national des installations de production d\'électricité.',
    sourceAnchor: '#source-odre'},
  {term: 'CEREMA', fullName: 'Centre d\'études et d\'expertise sur les risques, l\'environnement, la mobilité et l\'aménagement',
    variants: ['Cerema'],
    definition: 'Établissement public d\'expertise de l\'État ; il mesure notamment la consommation d\'espaces à partir des fichiers fonciers et suit le recul du trait de côte.',
    sourceAnchor: '#source-cerema'},
  {term: 'PCAET', fullName: 'Plan climat-air-énergie territorial',
    definition: 'Feuille de route d\'une intercommunalité pour réduire ses émissions et ses consommations d\'énergie, développer les renouvelables, améliorer l\'air et s\'adapter au climat.'},
  {term: 'EPCI', fullName: 'Établissement public de coopération intercommunale',
    definition: 'Regroupement de communes qui exercent ensemble certaines compétences. Normandie-Cabourg-Pays d\'Auge (NCPA) est une communauté de communes, l\'une des formes d\'EPCI.'},
  {term: 'GWh', fullName: 'Gigawattheure',
    definition: 'Unité d\'énergie qui vaut un million de kilowattheures (kWh), l\'unité des factures d\'électricité et de gaz. Elle sert à additionner toutes les énergies d\'un territoire.'},
  {term: 'ha', fullName: 'Hectare', toutPublic: true,
    definition: 'Unité de surface qui vaut 10 000 m², soit un carré de 100 mètres de côté. Un kilomètre carré compte 100 hectares, un terrain de football un peu moins d\'un.'},
  {term: 'NCPA', fullName: 'Normandie-Cabourg-Pays d\'Auge', toutPublic: true,
    definition: 'Communauté de communes du Calvados. Sauf mention contraire, les chiffres de cette page portent sur l\'ensemble de son territoire.'},
];
const GLOSSAIRE_COURANT = GLOSSAIRE.filter(e=>!e.toutPublic);

/* ---------- détection (fonctions pures, testées en Node) ---------- */
/* toutes les formes cherchées, les plus longues d'abord : « Agence ORE » passe avant un terme plus court */
function glossaireFormes(dico = GLOSSAIRE){
  return dico.flatMap(e=>[e.term, ...(e.variants || [])].map(forme=>({forme, term: e.term, ci: e.caseSensitive === false})))
    .sort((a, b)=>b.forme.length - a.forme.length);
}
/* une seule expression. Limites de mot Unicode plutôt que \b : \b ne connaît que [A-Za-z0-9_], il échouerait sur
   « ODRÉ » (É n'est pas un caractère de mot pour lui) et couperait « ZANé ». Espaces : simple ou insécable. */
const GLOSSAIRE_LETTRE = '[\\p{L}\\p{N}_]';
function glossaireRegex(dico = GLOSSAIRE){
  const echap = c=>c.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const motif = ({forme, ci})=>[...forme].map(c=>{
    if(/\s/.test(c)) return '[\\s\\u00a0]+';
    if(ci && c.toLowerCase() !== c.toUpperCase()) return `[${c.toLowerCase()}${c.toUpperCase()}]`;
    return echap(c);
  }).join('');
  return new RegExp(`(?<!${GLOSSAIRE_LETTRE})(?:${glossaireFormes(dico).map(motif).join('|')})(?!${GLOSSAIRE_LETTRE})`, 'gu');
}
/* forme trouvée dans le texte → terme du dictionnaire */
function glossaireTermeDe(texte, dico = GLOSSAIRE){
  const t = texte.replace(/[\s ]+/g, ' ');
  for(const f of glossaireFormes(dico)){
    if(f.forme === t || (f.ci && f.forme.toLowerCase() === t.toLowerCase())) return f.term;
  }
  return null;
}
/* occurrences d'un texte : [{index, texte, term}] */
function termesDans(texte, dico = GLOSSAIRE, re = glossaireRegex(dico)){
  return [...String(texte).matchAll(re)].map(m=>({index: m.index, texte: m[0], term: glossaireTermeDe(m[0], dico)}))
    .filter(m=>m.term);
}

/* ---------- marquage du DOM ---------- */
/* jamais dans un contrôle (un bouton dans un lien ou une tuile cliquable serait un contrôle imbriqué), du code, un
   graphique SVG, un titre de page ou un terme déjà marqué */
const GLOSSAIRE_EXCLUS = 'svg, script, style, code, pre, button, a, input, textarea, select, option, summary, label, '
  + 'title, h1, .eyebrow, .code, [role="button"], [role="link"], [contenteditable], .glossary-term, .infobulle, '
  + '.glossary-popover, [data-no-glossary]';
/* bloc logique : un terme n'y est souligné qu'une fois ; c'est le plus large de ces éléments sous la racine */
const GLOSSAIRE_BLOC = '[data-glossary-block], section, article, .grille, .carte-bloc, .theme-bloc, .titre-page, table, details';
const glossaireReCache = new Map();

/* souligne la première occurrence de chaque terme par bloc ; idempotent (un terme déjà marqué dans un bloc ne l'est
   pas une seconde fois), on peut donc le rappeler après chaque rendu. Rend le nombre de termes marqués. */
function applyGlossary(rootElement, dico = GLOSSAIRE_COURANT){
  if(!rootElement || typeof document === 'undefined' || !document.createTreeWalker || typeof NodeFilter === 'undefined') return 0;
  if(!glossaireReCache.has(dico)) glossaireReCache.set(dico, glossaireRegex(dico));
  const re = glossaireReCache.get(dico);
  const walker = document.createTreeWalker(rootElement, NodeFilter.SHOW_TEXT, {acceptNode(n){
    const p = n.parentElement;
    re.lastIndex = 0;
    if(!p || !n.nodeValue || n.nodeValue.length < 3 || !re.test(n.nodeValue)) return NodeFilter.FILTER_REJECT;
    return p.closest(GLOSSAIRE_EXCLUS) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
  }});
  /* nœuds relevés d'abord, modifiés ensuite : on ne touche pas l'arbre pendant le parcours */
  const noeuds = [];
  while(walker.nextNode()) noeuds.push(walker.currentNode);
  const vus = new Map();          /* bloc → termes déjà soulignés */
  const dejaVus = bloc=>{
    if(!vus.has(bloc)) vus.set(bloc, new Set([...bloc.querySelectorAll('.glossary-term')].map(e=>e.dataset.term)));
    return vus.get(bloc);
  };
  let n = 0;
  for(const noeud of noeuds){
    /* bloc englobant le plus large sous la racine : les petites cartes ou fiches repliées d'une même section
       comptent ensemble (sinon « PCAET » serait souligné dans chaque carte de la page du plan) */
    let bloc = rootElement;
    for(let e = noeud.parentElement; e && e !== rootElement; e = e.parentElement) if(e.matches(GLOSSAIRE_BLOC)) bloc = e;
    const marques = dejaVus(bloc);
    const texte = noeud.nodeValue, frag = document.createDocumentFragment();
    let pos = 0;
    for(const m of termesDans(texte, dico, re)){
      if(marques.has(m.term)) continue;
      marques.add(m.term);
      if(m.index > pos) frag.appendChild(document.createTextNode(texte.slice(pos, m.index)));
      const s = document.createElement('span');
      s.className = 'glossary-term';
      s.setAttribute('tabindex', '0');
      s.setAttribute('role', 'button');
      s.setAttribute('aria-expanded', 'false');
      s.setAttribute('aria-haspopup', 'dialog');
      s.dataset.term = m.term;
      s.textContent = m.texte;
      frag.appendChild(s);
      pos = m.index + m.texte.length;
      n++;
    }
    if(!pos) continue;
    if(pos < texte.length) frag.appendChild(document.createTextNode(texte.slice(pos)));
    noeud.parentNode.replaceChild(frag, noeud);
  }
  return n;
}

/* ---------- infobulle unique ----------
   Fonction autonome (ni fonction ni donnée du site) : recopiée telle quelle par Function.toString dans les documents
   HTML exportés, comme infobullesSvg. base : '' sur le site (lien interne #sources?ancre=…), adresse de
   l'observatoire en ligne dans un export (nouvel onglet), null hors ligne (lien masqué). */
function glossaireInteractif(racine, dico, base){
  const doc = racine.ownerDocument || racine;
  /* une seule infobulle par page ; rien sans vrai document (DOM simulé des tests) */
  if(!doc.body || !doc.getElementById || doc.getElementById('glossary-popover')) return;
  const win = doc.defaultView || window;
  const parTerme = {};
  dico.forEach(e=>{ parTerme[e.term] = e });

  const bulle = doc.createElement('div');
  bulle.id = 'glossary-popover';
  bulle.className = 'glossary-popover';
  bulle.setAttribute('role', 'dialog');
  bulle.setAttribute('aria-modal', 'false');
  bulle.setAttribute('aria-labelledby', 'glossary-popover-titre');
  bulle.hidden = true;
  const titre = doc.createElement('strong'); titre.id = 'glossary-popover-titre';
  const def = doc.createElement('p'); def.id = 'glossary-popover-def';
  const lien = doc.createElement('a'); lien.className = 'glossary-source';
  lien.textContent = 'Voir la source et la méthode →';
  const fleche = doc.createElement('span'); fleche.className = 'glossary-arrow'; fleche.setAttribute('aria-hidden', 'true');
  bulle.append(titre, def, lien, fleche);
  doc.body.appendChild(bulle);

  let terme = null, epingle = false, ouvertA = 0, tOuvre = 0, tFerme = 0, parPointeur = false, sansReouvrir = false;
  const termeDe = x=>x && x.closest ? x.closest('.glossary-term') : null;
  const annuler = ()=>{ clearTimeout(tOuvre); clearTimeout(tFerme) };

  function placer(){
    if(!terme) return;
    const rs = terme.getClientRects(), r = rs.length ? rs[0] : terme.getBoundingClientRect();
    const vw = doc.documentElement.clientWidth || win.innerWidth, vh = win.innerHeight, marge = 8, ecart = 10;
    bulle.style.left = '0px'; bulle.style.top = '0px';
    const w = bulle.offsetWidth, h = bulle.offsetHeight;
    /* au-dessus si la place suffit, sinon dessous ; dessus quand même si dessous manque davantage */
    const dessus = r.top - h - ecart >= marge || (r.bottom + ecart + h > vh - marge && r.top > vh - r.bottom);
    const centre = r.left + r.width / 2;
    const gauche = Math.max(marge, Math.min(centre - w / 2, vw - w - marge));
    bulle.style.left = gauche + 'px';
    bulle.style.top = Math.max(marge, dessus ? r.top - h - ecart : r.bottom + ecart) + 'px';
    bulle.dataset.placement = dessus ? 'top' : 'bottom';
    bulle.style.setProperty('--fleche-x', Math.max(14, Math.min(centre - gauche, w - 14)) + 'px');
  }
  function ouvrir(t, epingler){
    annuler();
    const e = parTerme[t.dataset.term];
    if(!e) return;
    if(terme && terme !== t) fermer(false);
    terme = t; epingle = !!epingler; ouvertA = Date.now();
    titre.textContent = e.fullName;
    def.textContent = e.definition;
    if(e.sourceAnchor && base !== null && base !== undefined){
      lien.hidden = false;
      lien.href = base + '#sources?ancre=' + encodeURIComponent(e.sourceAnchor.replace(/^#/, ''));
      if(base){ lien.target = '_blank'; lien.rel = 'noopener' } else { lien.removeAttribute('target'); lien.removeAttribute('rel') }
    } else lien.hidden = true;
    bulle.hidden = false;
    t.setAttribute('aria-expanded', 'true');
    t.setAttribute('aria-controls', 'glossary-popover');
    t.setAttribute('aria-describedby', 'glossary-popover-def');
    placer();
  }
  function fermer(rendreFocus){
    annuler();
    if(!terme) return;
    const t = terme;
    /* focus dans la bulle qui se ferme : rendu au terme plutôt que perdu */
    if(bulle.contains(doc.activeElement)) rendreFocus = true;
    terme = null; epingle = false;
    bulle.hidden = true;
    t.setAttribute('aria-expanded', 'false');
    t.removeAttribute('aria-controls');
    t.removeAttribute('aria-describedby');
    if(rendreFocus){ sansReouvrir = true; t.focus({preventScroll: true}); sansReouvrir = false }
  }
  /* survol quitté : délai de grâce pour gagner la bulle sans qu'elle se ferme */
  const fermerBientot = ()=>{ clearTimeout(tFerme); if(!epingle) tFerme = setTimeout(()=>fermer(false), 150) };
  const lienVisible = ()=>!lien.hidden;

  /* souris */
  racine.addEventListener('mouseover', ev=>{
    const t = termeDe(ev.target);
    if(!t) return;
    clearTimeout(tFerme);
    if(t !== terme){ clearTimeout(tOuvre); tOuvre = setTimeout(()=>ouvrir(t, false), 80) }
  });
  racine.addEventListener('mouseout', ev=>{
    const t = termeDe(ev.target);
    if(!t || t.contains(ev.relatedTarget)) return;
    clearTimeout(tOuvre);
    if(t === terme && !bulle.contains(ev.relatedTarget)) fermerBientot();
  });
  bulle.addEventListener('mouseenter', ()=>clearTimeout(tFerme));
  bulle.addEventListener('mouseleave', ev=>{ if(!(terme && terme.contains(ev.relatedTarget))) fermerBientot() });

  /* clic ou tap : ouvre et épingle ; un second clic ferme */
  racine.addEventListener('pointerdown', ev=>{
    if(termeDe(ev.target)){ parPointeur = true; return }
    if(terme && !bulle.contains(ev.target)) fermer(false);          /* clic en dehors */
  }, true);
  racine.addEventListener('click', ev=>{
    const t = termeDe(ev.target);
    parPointeur = false;
    if(!t) return;
    ev.preventDefault();
    if(t === terme && epingle) fermer(false); else ouvrir(t, true);
  });

  /* clavier */
  racine.addEventListener('focusin', ev=>{
    const t = termeDe(ev.target), pointeur = parPointeur;
    parPointeur = false;                       /* le clic qui suit ouvre ; un focus clavier ouvre tout de suite */
    if(t && !pointeur && !sansReouvrir && t !== terme) ouvrir(t, false);
  });
  racine.addEventListener('focusout', ev=>{
    if(!terme || ev.target !== terme) return;
    const vers = ev.relatedTarget;
    if(vers && (bulle.contains(vers) || vers === terme)) return;
    if(!epingle || vers) fermer(false);
  });
  racine.addEventListener('keydown', ev=>{
    const t = termeDe(ev.target);
    if(t && (ev.key === 'Enter' || ev.key === ' ')){
      ev.preventDefault();
      if(t === terme) fermer(false); else ouvrir(t, true);
    } else if(t && t === terme && ev.key === 'Tab' && !ev.shiftKey && lienVisible()){
      ev.preventDefault(); lien.focus();
    } else if(ev.key === 'Escape' && terme){
      ev.stopPropagation();                                          /* le tiroir de la carte, lui, reste ouvert */
      fermer(t === terme || bulle.contains(ev.target));
    }
  }, true);
  /* depuis le lien : Maj+Tab revient au terme ; Tab ferme et passe au contrôle qui suit le terme */
  lien.addEventListener('keydown', ev=>{
    if(ev.key !== 'Tab' || !terme) return;
    ev.preventDefault();
    const t = terme;
    if(ev.shiftKey){ sansReouvrir = true; t.focus({preventScroll: true}); sansReouvrir = false; return }
    fermer(false);
    const focusables = [...doc.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])')]
      .filter(x=>!bulle.contains(x) && (x.offsetWidth || x.offsetHeight || x.getClientRects().length));
    const suivant = focusables[focusables.indexOf(t) + 1];
    (suivant || t).focus();
  });
  lien.addEventListener('click', ()=>{
    const h = lien.getAttribute('href');
    fermer(false);
    /* même adresse que la page affichée : pas de hashchange, on le déclenche pour reprendre le défilement */
    if(!base && win.location.hash === h) win.dispatchEvent(new win.HashChangeEvent('hashchange'));
  });

  /* défilement et changement de page : fermeture. Le défilement que provoque le focus clavier (terme hors de
     l'écran) recale la bulle au lieu de la fermer, comme un redimensionnement (clavier virtuel, rotation). */
  win.addEventListener('scroll', ()=>{ if(terme){ if(Date.now() - ouvertA < 300) placer(); else fermer(false) } }, true);
  win.addEventListener('resize', ()=>placer());
  win.addEventListener('hashchange', ()=>fermer(false));
}
