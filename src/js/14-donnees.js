/* ==========================================================================
   14. DONNÉES À TÉLÉCHARGER : page hors du menu (lien en bas de page), pour les agents qui ne se servent pas du code
   Les fichiers sont ceux de la dernière version publiée sur GitHub (scripts/base.py publier). Leur date, leur taille
   et leur contenu sont lus à l'ouverture de la page ; si GitHub ne répond pas, les liens restent, sans ces précisions.
   ========================================================================== */
const VERSIONS = 'https://github.com/ncpa-dechets/observatoire-environnemental/releases';
const API_VERSION = 'https://api.github.com/repos/ncpa-dechets/observatoire-environnemental/releases/latest';
const FICHIERS_DONNEES = [
  {f: 'observatoire_ncpa_indicateurs.xlsx', t: 'Classeur Excel', d: 'Tous les indicateurs, commune par commune : dernières valeurs, historique, définitions et sources.', pour: 'tableaux, notes, courriers'},
  {f: 'observatoire_ncpa_habitat.xlsx', t: 'Habitat en détail (Excel)', d: 'Un diagnostic énergétique ou un bâtiment de logements par ligne. Sans adresse.', pour: 'politique du logement, rénovation'},
  {f: 'observatoire_ncpa.gpkg.zip', t: 'Projet QGIS et base complète', d: 'Couches rangées par thème et indicateurs par commune, déjà en couleurs. À décompresser (clic droit, Extraire tout), puis ouvrir observatoire_ncpa.qgz.', pour: 'cartographie, requêtes SQL'},
];
/* tables de la base montrées aux agents : nom technique → en clair */
const TABLES_DONNEES = {
  valeurs: 'Valeurs (territoire, indicateur, année)', indicateurs: 'Indicateurs définis', communes: 'Communes, avec leur contour',
  collectes: 'Sources collectées', pcaet_fiches: 'Fiches actions du PCAET',
  detail_dpe: 'Diagnostics de performance énergétique', detail_batiments_logements: 'Bâtiments de logements',
};
let VERSION_DONNEES = null;          /* lue une fois par visite : {etat: 'ok'|'aucune'|'inconnue', date, tailles, lignes} */

function lireVersion(v){
  const lignes = {};
  for(const m of String(v.body || '').matchAll(/^\| (\w+) \| (\d+) \|\r?$/gm)) lignes[m[1]] = +m[2];
  return {etat: 'ok', date: String(v.published_at || '').slice(0, 10), lignes,
    tailles: Object.fromEntries((v.assets || []).map(a=>[a.name, a.size]))};
}
async function chercherVersion(){
  try {
    const r = await fetch(API_VERSION, {headers: {Accept: 'application/vnd.github+json'}});
    if(r.status === 404) return {etat: 'aucune'};
    return r.ok ? lireVersion(await r.json()) : {etat: 'inconnue'};
  } catch(e){ return {etat: 'inconnue'} }
}
/* « 2,7 Mo » ; en dessous, en Ko */
const taille = o=>o >= 1e6 ? `${fmt(o / 1e6, 1)} Mo` : `${fmt(Math.max(1, Math.round(o / 1e3)))} Ko`;

function rendreDonnees(v){
  const connue = v?.etat === 'ok';
  $('donnees-etat').innerHTML = !v ? '<p class="muted">Recherche de la dernière version…</p>'
    : connue ? `<div class="ok">Version du <b>${esc(dateFr(v.date))}</b>. Une nouvelle version paraît le 3 du mois, si des données ont changé.</div>`
    : v.etat === 'aucune' ? '<div class="alerte"><b>Pas encore de version publiée.</b> La première paraîtra après la prochaine collecte, le 3 du mois. En attendant, les valeurs affichées sur ce site se téléchargent en bas de page.</div>'
    : '<div class="alerte">La date de la dernière version n\'a pas pu être lue. Les liens ci-dessous mènent toujours à la plus récente.</div>';
  const liste = FICHIERS_DONNEES.filter(x=>!connue || v.tailles[x.f] != null);
  $('donnees-fichiers').innerHTML = !v || v.etat === 'aucune' ? '' : liste.map(x=>`<div class="carte-bloc fichier-donnees">
      <h2>${esc(x.t)}</h2><p>${esc(x.d)}</p><p class="petit muted">Pour : ${esc(x.pour)}</p>
      <a class="btn plein" href="${VERSIONS}/latest/download/${x.f}">Télécharger${connue ? ` (${taille(v.tailles[x.f])})` : ''}</a></div>`).join('');
  const lignes = connue ? Object.entries(TABLES_DONNEES).filter(([t])=>v.lignes[t]) : [];
  $('donnees-contenu').hidden = !lignes.length;
  $('donnees-contenu').innerHTML = `<h2>Ce que contient cette version</h2><table><thead><tr><th>Contenu</th><th class="n">Lignes</th></tr></thead><tbody>${
    lignes.map(([t, l])=>`<tr><td>${esc(l)}</td><td class="n">${fmt(v.lignes[t])}</td></tr>`).join('')}</tbody></table>
    <p class="petit"><a href="${VERSIONS}" target="_blank" rel="noopener">Versions précédentes</a> : pour retrouver l'ancienne valeur d'un chiffre révisé.</p>`;
}
RENDU.donnees = function(){
  rendreDonnees(VERSION_DONNEES);
  $('donnees-csv').onclick = ()=>telecharger('observatoire_env_ncpa_toutes_valeurs.csv', csv(lignesLongues(IDS)), 'text/csv;charset=utf-8');
  /* une réponse manquée est redemandée à la visite suivante de la page */
  if(typeof fetch === 'undefined' || VERSION_DONNEES?.etat === 'ok') return;
  return chercherVersion().then(v=>{ VERSION_DONNEES = v; rendreDonnees(v) });
};
