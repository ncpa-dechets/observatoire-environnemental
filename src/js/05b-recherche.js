/* ==========================================================================
   05b. RECHERCHE D'INDICATEURS : accents, pluriels et sigles tolérés, mots courants reliés aux mots des indicateurs
   Ajouter un synonyme : une ligne dans SYNONYMES. À gauche, ce que l'on tape (plusieurs termes séparés par des
   virgules) ; à droite, les mots du titre des indicateurs à trouver, affichés sous le champ (« Recherche étendue à »).
   ========================================================================== */
const SYNONYMES = [
  ['canicule, vague de chaleur', ['jours chauds']],
  ['réchauffement', ['température', 'jours chauds']],
  ['froid, neige', ['jours de gel']],
  ['pluie, pluviométrie', ['précipitations']],
  ['sécheresse, pénurie, pénurie d\'eau, manque d\'eau', ['restriction d\'eau']],
  ['pollution, polluant', ['émissions de particules', 'émissions d\'oxydes', 'émissions d\'ammoniac', 'rejets polluants', 'métaux lourds', 'nitrates', 'phosphore']],
  ['air, qualité de l\'air, pollution de l\'air, pollution atmosphérique', ['émissions de particules', 'émissions d\'oxydes', 'émissions d\'ammoniac']],
  ['pollution de l\'eau', ['nitrates', 'phosphore']],
  ['pollution lumineuse, lumière, éclairage', ['éclairage public', 'radiance']],
  ['nuisance sonore, sonore', ['bruit']],
  ['GES, gaz à effet de serre, effet de serre', ['GES', 'gaz à effet de serre']],
  ['CO2, carbone', ['gaz à effet de serre', 'carbone']],
  ['eau potable', ['eau du robinet']],
  ['nappe, nappe phréatique', ['eaux souterraines']],
  ['rivière, fleuve', ['cours d\'eau']],
  ['sel, salinité, eau salée', ['chlorures', 'salinité', 'sodium', 'conductivité']],
  ['assainissement, eaux usées, STEP, station d\'épuration', ['épuration', 'eaux usées']],
  ['érosion, falaise, recul de la côte', ['côte en recul', 'recul du trait de côte', 'côte fixée par des ouvrages']],
  ['plage', ['baignade']],
  ['crue', ['inondation', 'débordement']],
  ['fissure, maison fissurée', ['argiles']],
  ['usine, industrie, Seveso', ['installations classées', 'industrielles', 'établissements déclarant']],
  ['bétonisation, urbanisation, artificialisation, étalement urbain, ZAN', ['artificialisée', 'imperméabilisée', 'consommation d\'espaces naturels', 'consommation d\'ENAF']],
  ['biodiversité, nature', ['ZNIEFF', 'Natura 2000', 'protection forte', 'espèces', 'habitats naturels', 'haies', 'zone humide']],
  ['zone protégée, espace naturel protégé, réserve naturelle', ['protection forte', 'Natura 2000', 'ZNIEFF', 'site classé']],
  ['animal, faune', ['espèces d\'oiseaux', 'espèces d\'insectes']],
  ['flore', ['espèces de plantes']],
  ['bocage', ['haies']],
  ['arbre', ['haies', 'forêts']],
  ['marais', ['zone humide']],
  ['bio, agriculture bio', ['agriculture biologique']],
  ['ferme, agriculteur', ['exploitations']],
  ['élevage, bétail, vache', ['cheptel', 'prairies']],
  ['vide, inoccupé', ['vacants']],
  ['maison', ['logements', 'résidences']],
  ['passoire, passoire thermique, passoire énergétique', ['classés F ou G']],
  ['isolation, rénovation', ['efficacité énergétique', 'performance énergétique', 'classés F ou G']],
  ['DPE', ['performance énergétique', 'classés F ou G']],
  ['artisan', ['entreprises RGE']],
  ['chauffage', ['chauffées', 'chaleur', 'chaufferies']],
  ['mazout', ['fioul']],
  ['pétrole, essence, carburant, diesel', ['pétroliers', 'énergies fossiles']],
  ['solaire, panneau solaire, panneau photovoltaïque', ['photovoltaïque', 'solaires']],
  ['éolien, éolienne', ['électrique renouvelable']],
  ['PAC', ['pompes à chaleur']],
  ['borne, borne de recharge, borne électrique', ['points de recharge', 'stations de recharge', 'puissance de recharge']],
  ['piste cyclable, vélo, bicyclette', ['cyclables', 'vélo']],
  ['automobile', ['voitures']],
  ['bus, car, train, transport public', ['transport en commun']],
  ['marche, piéton', ['travailler à pied']],
  ['habitant, démographie', ['population']],
  ['touriste, tourisme, vacancier', ['population DGF', 'résidences secondaires']],
  ['château, église', ['monuments historiques']],
];

/* « CO₂ », « l'Œuvre », « PM2,5 » → « co2 », « l oeuvre », « pm2 5 » */
const normRecherche = s=>String(s ?? '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  .replace(/œ/g, 'oe').replace(/æ/g, 'ae').replace(/[^a-z0-9]+/g, ' ').trim();
const MOTS_VIDES = new Set('a au aux avec ce ces combien comment d dans de des du en est et il l la le les nos notre ou par pour quel quelle quelles quels qu que qui s sont sur t un une y'.split(' '));
/* mots utiles, au singulier : la comparaison se fait sur le début des mots */
const motsUtiles = s=>normRecherche(s).split(' ').filter(m=>m && !MOTS_VIDES.has(m)).map(m=>m.length > 3 ? m.replace(/[sx]$/, '') : m);

/* terme tapé, en mots utiles → synonymes ; les plus longs d'abord : « pollution de l'eau » avant « pollution » */
const CLES_SYNONYMES = SYNONYMES.flatMap(([tapes, trouves])=>tapes.split(',').map(t=>({mots: motsUtiles(t), trouves})))
  .sort((a, b)=>b.mots.length - a.mots.length);

/* textes d'un indicateur, préparés à la première recherche */
let TEXTES_RECHERCHE = null;
function textesRecherche(){
  if(!TEXTES_RECHERCHE) TEXTES_RECHERCHE = IDS.map(i=>{
    const d = IND[i], t = (...x)=>` ${normRecherche(x.join(' '))} `;
    return {i, titre: t(d.l, d.c), theme: t(THEME[d.t].l), tout: t(d.l, d.c, d.calc, d.lect, d.comp, SOURCE[d.src]?.p || '', i)};
  });
  return TEXTES_RECHERCHE;
}

/* recherche découpée en termes ; chacun accepte plusieurs écritures (le mot tapé, puis ses synonymes) */
function termesRecherche(q){
  const mots = motsUtiles(q), termes = [];
  for(let k = 0; k < mots.length;){
    const reste = mots.slice(k);
    /* mot en cours de frappe : « canicu » vaut déjà « canicule » */
    const vaut = (m, j)=>m === reste[j] || (j === reste.length - 1 && reste[j].length >= 5 && m.startsWith(reste[j]));
    const cle = CLES_SYNONYMES.find(c=>c.mots.length <= reste.length && c.mots.every(vaut));
    const n = cle ? cle.mots.length : 1;
    termes.push({tape: reste.slice(0, n), autres: cle ? cle.trouves : []});
    k += n;
  }
  return termes;
}

/* indicateurs trouvés → palier : 0 dans le titre, 1 dans le thème, 2 dans la description seulement.
   null : rien à chercher. Un mot de trois lettres ou moins doit être entier (« bio » n'est pas « biomasse »),
   sauf si rien n'est trouvé ainsi (« zni » en cours de frappe). */
function rechercherIndicateurs(q){
  const termes = termesRecherche(q), trouves = new Map();
  if(!termes.length) return null;
  const mots = termes.flatMap(t=>t.tape), textes = textesRecherche();
  for(const entier of [true, false]){
    const a = (texte, m)=>texte.includes(' ' + m) && (!entier || m.length > 3 || texte.includes(` ${m} `) || texte.includes(` ${m}s `) || texte.includes(` ${m}x `));
    const tous = (texte, ms)=>ms.every(m=>a(texte, m));
    const parTitre = x=>termes.every(t=>tous(x.titre, t.tape) || t.autres.some(s=>tous(x.titre, motsUtiles(s))));
    textes.filter(parTitre).forEach(x=>trouves.set(x.i, 0));
    const titres = trouves.size;
    textes.forEach(x=>{
      if(trouves.has(x.i)) return;
      const debut = motsUtiles(x.theme).slice(0, mots.length).join(' ') === mots.join(' ');
      if(debut || (!titres && tous(x.theme, mots))) trouves.set(x.i, 1);
      else if(tous(x.tout, mots)) trouves.set(x.i, 2);
    });
    if(trouves.size) break;
  }
  /* un détail (secteur, destination) est rangé sous son parent : le parent prend le meilleur palier des deux */
  trouves.forEach((p, i)=>{ const par = IND[i].parent; if(trouves.has(par) && trouves.get(par) > p) trouves.set(par, p) });
  return trouves;
}
/* synonymes utilisés, à dire au lecteur : « canicule » n'est pas « jours chauds » */
const synonymesUtilises = q=>[...new Set(termesRecherche(q).flatMap(t=>t.autres))];
