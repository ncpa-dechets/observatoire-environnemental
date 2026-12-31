/* ==========================================================================
   13. GUIDE DE VISITE : fenêtre d'accueil qui présente les pages de l'observatoire
   Ouverte d'elle-même à chaque arrivée sur l'accueil (un lien partagé vers une autre page va droit au but),
   sauf si le visiteur a coché « Ne plus afficher ce guide à l'arrivée » ; rouverte à tout moment par le bouton
   « Guide de visite » de l'en-tête. Le choix est noté dans le navigateur (localStorage) ; sans stockage possible,
   le guide s'ouvre à chaque arrivée.
   ========================================================================== */
const CLE_GUIDE = 'observatoire-ncpa.guide-masque';

/* pictogrammes au trait (24 × 24), couleur du texte */
const PICTO = {
  synthese: '<rect x="3" y="12" width="4" height="9" rx="1"/><rect x="10" y="7" width="4" height="14" rx="1"/><rect x="17" y="3" width="4" height="18" rx="1"/>',
  carte: '<path d="M9 4 3 6.5v13L9 17l6 2.5 6-2.5V4l-6 2.5L9 4Z"/><path d="M9 4v13M15 6.5v13"/>',
  indicateurs: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M3 14.5h18M9 9v11"/>',
  commune: '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4M10 12h5M10 16h5"/><path d="M4 7v14h11" opacity=".55"/>',
  pcaet: '<path d="M4 20c0-8 5-14 16-16-1 9-6 15-13 15"/><path d="M4 20c3-5 6-8 10-10"/>',
  sources: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 5 5"/>',
  /* thèmes (accordéons de la page Indicateurs) */
  climat: '<path d="M10 14V5a2 2 0 0 1 4 0v9a4 4 0 1 1-4 0Z"/><path d="M12 9v8M18 5h3M18 9h2"/>',
  energie: '<path d="M13 2 5 14h6l-1 8 9-13h-6l0-7Z"/>',
  eau: '<path d="M12 3c4 5 6 8 6 11a6 6 0 0 1-12 0c0-3 2-6 6-11Z"/><path d="M9 14a3 3 0 0 0 3 3"/>',
  biodiversite: '<path d="M5 19C4 10 9 4 20 4c0 11-6 16-14 14"/><path d="M4 21c2-5 5-8 10-11"/>',
  mobilite: '<circle cx="6" cy="16" r="4"/><circle cx="18" cy="16" r="4"/><path d="m6 16 4-8h5l3 8M10 8l4 8H6M8 8h3"/>',
  sols: '<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 12 9 5 9-5M3 16l9 5 9-5"/>',
  littoral: '<path d="M2 9c2-2 4-2 6 0s4 2 6 0 4-2 6 0M2 14c2-2 4-2 6 0s4 2 6 0 4-2 6 0M2 19c2-2 4-2 6 0s4 2 6 0 4-2 6 0"/>',
  risques: '<path d="M12 4 2.5 20h19L12 4Z"/><path d="M12 10v5M12 17.5v.1"/>',
  air: '<path d="M3 9h11a3 3 0 1 0-3-3M3 13h15a3 3 0 1 1-3 3M3 17h7"/>',
  dechets: '<path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6"/>',
  agriculture: '<path d="M12 21V9M12 13c-4 0-6-2-6-5 4 0 6 2 6 5ZM12 13c4 0 6-2 6-5-4 0-6 2-6 5ZM12 9c-2-2-2-4 0-6 2 2 2 4 0 6ZM5 21h14"/>',
  nuisances: '<path d="M4 9v6h4l5 4V5L8 9H4Z"/><path d="M16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11"/>',
  habitat: '<path d="m3 11 9-7 9 7M5 10v10h14V10M10 20v-6h4v6"/>',
  services: '<path d="M4 21V9l8-5 8 5v12M2 21h20M8 21v-8M12 21v-8M16 21v-8"/>',
  tourisme: '<path d="M4 8h16v12H4zM9 8V4h6v4M9 12v4M15 12v4"/>',
  patrimoine: '<path d="M5 21V9h3V6h2v3h4V6h2v3h3v12M3 21h18M10 21v-4a2 2 0 0 1 4 0v4"/>',
  socle: '<circle cx="9" cy="8" r="3.5"/><path d="M3 20c0-4 2.5-6 6-6s6 2 6 6M16 5a3.5 3.5 0 0 1 0 6.5M17.5 14.5c2.5.8 3.5 2.7 3.5 5.5"/>',
};
const picto = id=>`<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7"
  stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${PICTO[id]}</svg>`;

/* une carte par page : identifiant de la page, couleur, titre, accroche, texte, libellé du lien */
function voletsGuide(){
  const n = {communes: CODES.length, indicateurs: IDS.length, sources: D.sources.length, actions: D.actions.length};
  return [
    {p: 'synthese', c: '#5E6B45', titre: 'Synthèse', accroche: 'Ce qu\'il faut retenir',
      texte: ESSENTIEL.messages.length
        ? 'L\'essentiel en quelques chiffres. En lecture « Complet » : les messages à projeter ou à imprimer, les chiffres clés par thème et les grands graphiques.'
        : 'Les chiffres clés de NCPA thème par thème et les grands graphiques.',
      lien: 'Voir la synthèse'},
    {p: 'carte', c: '#2A6F7F', titre: 'Carte', accroche: 'Comparer les communes',
      texte: `Un indicateur dessiné sur les ${n.communes} communes, et des couches à superposer : zones naturelles, pistes cyclables, bornes de recharge… Un clic sur une commune ouvre son analyse.`,
      lien: 'Explorer la carte'},
    {p: 'indicateurs', c: '#5F6B6D', titre: 'Indicateurs', accroche: 'Tous les chiffres, filtrables',
      texte: `${n.indicateurs} indicateurs à trier par thème ou par action du plan climat, avec l'évolution et le classement des communes. Export en tableur (CSV).`,
      lien: 'Parcourir les indicateurs'},
    {p: 'commune', c: '#44618A', titre: 'Fiches et rapports', accroche: 'Des documents prêts à imprimer',
      texte: 'La fiche d\'une commune, l\'atlas de plusieurs communes ou le rapport d\'ensemble de NCPA, à imprimer en PDF ou à télécharger.',
      lien: 'Ouvrir une fiche'},
    {p: 'pcaet', c: '#C27A2C', titre: 'Suivi du PCAET', accroche: 'Où en est le plan climat',
      texte: `Les objectifs chiffrés du plan climat face aux données observées, et les ${n.actions} fiches actions${avancementSaisi() ? ' avec leur avancement' : ''}.`,
      lien: 'Suivre le plan climat'},
    {p: 'sources', c: '#7A5A86', titre: 'Sources et méthode', accroche: 'D\'où viennent les chiffres',
      texte: `Les ${n.sources} sources de données ouvertes, leur millésime et leur date de collecte, les règles de calcul et les points de vigilance.`,
      lien: 'Voir les sources'},
  ];
}

/* contenu de la fenêtre (chaîne HTML : testable hors navigateur) */
function contenuGuide(){
  const cartes = voletsGuide().map(v=>`
    <a class="guide-volet" href="#${v.p}" data-guide-p="${v.p}" style="--g:${v.c}">
      <span class="guide-picto">${picto(v.p)}</span>
      <span class="guide-txt">
        <span class="guide-titre">${esc(v.titre)}</span>
        <span class="guide-accroche">${esc(v.accroche)}</span>
        <span class="guide-desc">${esc(v.texte)}</span>
        <span class="guide-lien">${esc(v.lien)}<span aria-hidden="true"> ›</span></span>
      </span>
    </a>`).join('');
  const options = CODES.map(c=>`<option value="${esc(c)}">${esc(D.communes[c])}</option>`).join('');
  return `<div class="guide-corps">
  <button type="button" class="guide-fermer" data-guide-fermer aria-label="Fermer le guide">×</button>
  <div class="guide-tete">
    <div class="eyebrow">Guide de visite</div>
    <h2 id="guide-titre">Bienvenue sur l'Observatoire environnemental</h2>
    <p>Les chiffres de l'environnement des ${CODES.length} communes de Normandie-Cabourg-Pays d'Auge, tirés de
      ${D.sources.length} sources de données ouvertes et reliés au plan climat (PCAET). Voici ce que vous pouvez y faire.</p>
  </div>
  <nav class="guide-volets" aria-label="Pages de l'observatoire">${cartes}</nav>
  <div class="guide-bas">
    <form class="guide-commune" id="guide-commune">
      <label for="guide-commune-choix">Accès direct à votre commune</label>
      <span class="guide-commune-ligne">
        <select id="guide-commune-choix" required><option value="">Choisir une commune…</option>${options}</select>
        <button class="btn" type="submit">Voir sa fiche</button>
      </span>
    </form>
    <ul class="guide-astuces">
      <li><b>Un lien par vue.</b> Chaque page a sa propre adresse : « Copier le lien » partage exactement ce que vous voyez.</li>
      <li><b>Des sigles expliqués.</b> Les termes soulignés en pointillé (ZAN, PCAET, ORECAN…) se définissent au survol.</li>
      <li><b>Des valeurs datées.</b> Chaque chiffre porte son année : le millésime dépend de la source.</li>
    </ul>
  </div>
  <div class="guide-actions">
    <button class="btn plein" type="button" data-guide-fermer>Commencer la visite</button>
    <label class="guide-masquer"><input type="checkbox" id="guide-masquer"> Ne plus afficher ce guide à l'arrivée</label>
    <span class="petit muted">Ce guide reste accessible depuis le bouton « Guide de visite », en haut de page.</span>
  </div>
</div>`;
}

const guideMasque = ()=>{ try { return localStorage.getItem(CLE_GUIDE) === '1' } catch(e){ return false } };
function noterChoixGuide(){
  const c = $('guide-masquer');
  if(!c) return;
  try { c.checked ? localStorage.setItem(CLE_GUIDE, '1') : localStorage.removeItem(CLE_GUIDE) }
  catch(e){ /* stockage refusé : sans effet */ }
}

function fermerGuide(){
  const d = $('guide');
  if(d && d.open) d.close();
}
function ouvrirGuide(){
  const d = $('guide');
  if(!d || d.open) return;
  if(!d.dataset.rempli){ d.innerHTML = contenuGuide(); d.dataset.rempli = '1' }
  if(typeof d.showModal === 'function') d.showModal(); else d.setAttribute('open', '');
  $('guide-masquer').checked = guideMasque();
  d.querySelector('.guide-corps').scrollTop = 0;
}

function brancherGuide(){
  const d = $('guide'), bouton = $('ouvrir-guide');
  if(!d) return;
  if(bouton) bouton.addEventListener('click', ouvrirGuide);
  d.addEventListener('close', noterChoixGuide);
  /* Échap ferme le guide seulement (pas le tiroir de la carte, derrière) */
  d.addEventListener('keydown', e=>{ if(e.key === 'Escape') e.stopPropagation() });
  d.addEventListener('click', e=>{
    if(e.target === d || e.target.closest('[data-guide-fermer]')){ fermerGuide(); return }
    const v = e.target.closest('[data-guide-p]');
    if(v){
      e.preventDefault();
      fermerGuide();
      const p = v.dataset.guideP;
      aller(p, p === 'commune' ? FICHE_CODE : '');
    }
  });
  d.addEventListener('submit', e=>{
    e.preventDefault();
    const code = $('guide-commune-choix').value;
    if(!estCommune(code)) return;
    fermerGuide();
    aller('commune', code);
  });
  /* arrivée sur l'accueil (adresse vide ou page d'accueil sans réglage), sauf si le visiteur l'a masqué */
  const h = location.hash.replace(/^#/, '');
  if(!guideMasque() && (h === '' || h === ACCUEIL)) ouvrirGuide();
}
