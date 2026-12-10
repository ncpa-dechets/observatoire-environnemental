/* ==========================================================================
   12. EXPORT HTML : la fiche, l'atlas ou le rapport en un seul fichier HTML autonome
   Le document affiché est recopié avec les styles du site (ceux de l'impression compris) et un petit script :
   infobulles des graphiques (infobullesSvg) et du glossaire (glossaireInteractif), recopiées telles quelles ; le
   sommaire reste cliquable. Les liens vers les
   autres pages de l'observatoire deviennent des adresses complètes, ouvertes dans un nouvel onglet. Le fichier se lit
   sans connexion et garde les valeurs du jour de l'export. La carte MapLibre n'est pas reprise, les mini-cartes SVG oui.
   ========================================================================== */
const nomFichier = s=>String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
  .replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const dateIso = d=>`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const dateFr = iso=>String(iso).split('-').reverse().join('/');

const EXPORT_HTML = {
  commune: {nom: ()=>`fiche-${nomFichier(D.communes[FICHE_CODE] || FICHE_CODE)}`, titre: ()=>`Fiche de ${D.communes[FICHE_CODE] || FICHE_CODE}`},
  atlas: {nom: ()=>'atlas-communes-ncpa', titre: ()=>'Atlas des communes'},
  rapport: {nom: ()=>'rapport-ensemble-ncpa', titre: ()=>'Rapport d\'ensemble NCPA'},
};

/* règles propres au fichier exporté, ajoutées après celles du site */
const CSS_EXPORT = `:root{--h-entete:0px}
html{scroll-behavior:smooth}
.export-html .entete-impression{display:flex;align-items:center;gap:14px;padding:0 0 10px;margin:0 0 18px;
  border-bottom:2px solid var(--vert);font-size:13px;color:var(--ardoise)}
.export-html .entete-impression img{height:44px;width:auto}
.export-html .entete-impression b{display:block;color:var(--encre);font-size:15px}
.export-html .export-source{margin-left:auto;text-align:right;font-size:12px}
.export-html .export-source a{color:var(--maree)}
.export-html .tuile,.export-html .tuile:hover{cursor:default;border-color:var(--trait);box-shadow:none}
.export-html tr{cursor:default}
.export-html .mini-carte path{cursor:default}
.export-html .mini-carte path:not(.sel):hover{fill:#E9E7E0}
.export-html [id]{scroll-margin-top:14px}
@media print{.export-html .export-source a{display:none}}`;

/* styles du site, sans ceux de MapLibre (la carte n'est pas exportée) */
function stylesDuSite(){
  return [...document.querySelectorAll('style')].map(s=>s.textContent)
    .filter(t=>!t.trimStart().startsWith('/* MapLibre')).join('\n');
}

/* copie du document mise au propre pour un fichier isolé ; base : adresse du site en ligne ('' : hors ligne,
   les liens vers les autres pages sont alors retirés, leur texte gardé) */
function nettoyerCopie(copie, page, base){
  const tous = sel=>[...copie.querySelectorAll(sel)];
  tous('.infobulle, .choix-doc, .no-print, .aide-carte, .atlas-reglages, .titre-page .droite, button.btn, .tuile .vers')
    .forEach(e=>e.remove());
  if(page !== 'commune') tous('.titre-page').forEach(e=>e.remove());
  copie.classList.add('on');
  /* sommaire de la fiche : boutons de défilement remplacés par des ancres */
  tous('button[data-cible]').forEach(b=>{
    const a = document.createElement('a');
    a.href = '#' + b.dataset.cible; a.textContent = b.textContent;
    b.replaceWith(a);
  });
  tous('a[href^="#"]').forEach(a=>{
    const h = a.getAttribute('href'), id = h.slice(1);
    a.removeAttribute('data-ancre');
    if(id && copie.querySelector(`[id="${id.replace(/"/g, '')}"]`)) return;      /* ancre interne au document */
    if(!base){ a.replaceWith(...a.childNodes); return }
    a.setAttribute('href', base + h); a.setAttribute('target', '_blank'); a.setAttribute('rel', 'noopener');
  });
  /* tuiles, lignes de tableau et mini-carte : plus de navigation au clic (le lien du libellé reste) */
  tous('[role="link"]').forEach(e=>{ e.removeAttribute('role'); e.removeAttribute('tabindex'); e.removeAttribute('title') });
  tous('tr.cliquable').forEach(e=>{ e.classList.remove('cliquable'); e.removeAttribute('title') });
  /* termes du glossaire : copiés fermés (l'infobulle du fichier exporté les rouvre) */
  tous('.glossary-term[aria-expanded="true"]').forEach(e=>{
    e.setAttribute('aria-expanded', 'false'); e.removeAttribute('aria-controls'); e.removeAttribute('aria-describedby');
  });
  tous('path[data-code]').forEach(p=>{
    p.removeAttribute('data-code');
    const t = p.querySelector('title');
    if(t) t.textContent = t.textContent.replace(/ : ouvrir la fiche$/, '');
  });
  return copie;
}

/* page HTML complète : en-tête (logo, provenance), document, infobulles.
   La balise fermante du script s'écrit <\/script> : écrite en clair, elle fermerait le script du site lui-même. */
function pageHtmlAutonome({titre, corps, styles, logo = '', lien = '', extrait, construit, baseSite = null}){
  const sansFin = s=>String(s).replace(/<\/(style|script)/gi, '<\\/$1');
  return `<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(titre)} · Observatoire environnemental NCPA</title>
<meta name="generator" content="Observatoire environnemental NCPA, version ${esc(construit.version)}">
<style>
${sansFin(styles)}
</style>
<style>
${CSS_EXPORT}
</style>
</head>
<body class="export-html">
<main>
<header class="entete-impression">
  ${logo ? `<img src="${esc(logo)}" alt="Normandie Cabourg Pays d'Auge, communauté de communes">` : ''}
  <span><b>Observatoire environnemental</b>Normandie-Cabourg-Pays d'Auge · données ouvertes</span>
  <span class="export-source">Extrait le ${esc(extrait)} · données du ${esc(dateFr(construit.date))}${
    lien ? `<br><a href="${esc(lien)}" target="_blank" rel="noopener">Ouvrir dans l'observatoire</a>` : ''}</span>
</header>
${corps}
</main>
<script>
(${sansFin(infobullesSvg.toString())})(document);
(${sansFin(glossaireInteractif.toString())})(document, ${sansFin(JSON.stringify(GLOSSAIRE))}, ${sansFin(JSON.stringify(baseSite))});
<\/script>
</body>
</html>
`;
}

function exporterHtml(page){
  const conf = EXPORT_HTML[page], source = $('p-' + page);
  if(!conf || !source) return;
  const enLigne = /^https?:$/.test(location.protocol), base = location.href.split('#')[0];
  const copie = nettoyerCopie(source.cloneNode(true), page, enLigne ? base : '');
  const logo = (document.querySelector('.entete-impression img') || {}).src || '';
  const maintenant = new Date();
  telecharger(`${conf.nom()}-${dateIso(maintenant)}.html`, pageHtmlAutonome({titre: conf.titre(), corps: copie.outerHTML,
    styles: stylesDuSite(), logo, lien: enLigne ? location.href : '', extrait: dateFr(dateIso(maintenant)), construit: BUILD,
    baseSite: enLigne ? base : null}),
    'text/html;charset=utf-8');
}

/* boutons « Télécharger (HTML) » : data-export-html = page du document (commune, atlas, rapport) */
function brancherExportHtml(){
  document.addEventListener('click', e=>{
    const b = e.target.closest && e.target.closest('[data-export-html]');
    if(b) exporterHtml(b.dataset.exportHtml);
  });
}
