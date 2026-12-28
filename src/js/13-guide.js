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
  essentiel: '<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9h8M8 12.5h5"/>',
  synthese: '<rect x="3" y="12" width="4" height="9" rx="1"/><rect x="10" y="7" width="4" height="14" rx="1"/><rect x="17" y="3" width="4" height="18" rx="1"/>',
  carte: '<path d="M9 4 3 6.5v13L9 17l6 2.5 6-2.5V4l-6 2.5L9 4Z"/><path d="M9 4v13M15 6.5v13"/>',
  indicateurs: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M3 14.5h18M9 9v11"/>',
  commune: '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4M10 12h5M10 16h5"/><path d="M4 7v14h11" opacity=".55"/>',
  pcaet: '<path d="M4 20c0-8 5-14 16-16-1 9-6 15-13 15"/><path d="M4 20c3-5 6-8 10-10"/>',
  sources: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 5 5"/>',
};
const picto = id=>`<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7"
  stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${PICTO[id]}</svg>`;

/* une carte par page : identifiant de la page, couleur, titre, accroche, texte, libellé du lien */
function voletsGuide(){
  const n = {communes: CODES.length, indicateurs: IDS.length, sources: D.sources.length, actions: D.actions.length};
  const essentiel = {p: 'essentiel', c: '#B91E27', titre: 'L\'essentiel', accroche: 'Ce qu\'il faut retenir',
    texte: 'Quelques messages rédigés pour les élus : un constat, un graphique et une question à débattre. À projeter ou à imprimer.',
    lien: 'Lire l\'essentiel'};
  return [
    ...(ESSENTIEL.menu ? [essentiel] : []),
    {p: 'synthese', c: '#5E6B45', titre: 'Synthèse', accroche: 'Les chiffres clés par thème',
      texte: 'Les chiffres clés de NCPA thème par thème, avec leur évolution, et les grands graphiques : énergie, gaz à effet de serre, consommation d\'espaces.',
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
  if(!guideMasque() && (h === '' || h === accueil())) ouvrirGuide();
}
