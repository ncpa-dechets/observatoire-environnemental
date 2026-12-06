/* ==========================================================================
   01c. CERCLES — symboles proportionnels (valeurs absolues)
   Surface proportionnelle à la valeur ; échelle fixe par indicateur, toutes années
   confondues, pour que l'évolution se lise ; taille fixe à l'écran (légende juste
   à tout niveau de zoom).
   ========================================================================== */
const R_MAX = 30;                      /* rayon en px de la plus grande valeur communale */
const VMAX = {};
/* cercles signés (palette divergente sur un indicateur en cercles, ex. flux de carbone) : surface ∝ |valeur|,
   couleur selon le signe ; libelles_seuils donne « libellé négatif|libellé positif » */
const signe = ind=>IND[ind]?.rep === 'cercles' && IND[ind]?.pal === 'divergente';
const COULEURS_SIGNE = {neg:'#C2741A', pos:'#4F8F2A'};
const libellesSigne = ind=>{ const l = IND[ind]?.libSeuils || []; return {neg: l[0] || 'Valeur négative', pos: l[1] || 'Valeur positive'} };

function vmaxInd(ind){
  if(!(ind in VMAX)){
    /* communes seulement : la ligne NCPA n'est pas cartographiée */
    let m = 0;
    const s = signe(ind);
    CODES.forEach(c=>Object.values(D.valeurs[ind]?.[c] || {}).forEach(v=>{ if(v != null && (s ? Math.abs(v) : v) > m) m = s ? Math.abs(v) : v }));
    VMAX[ind] = m;
  }
  return VMAX[ind];
}

function rayon(ind, v){
  const m = vmaxInd(ind);
  if(v != null && signe(ind)) v = Math.abs(v);
  return v == null || isNaN(v) || v <= 0 || !m ? 0 : R_MAX * Math.sqrt(v / m);
}

/* plus grand nombre de la forme f × 10ⁿ inférieur ou égal à x, f pris dans `facteurs` */
function joli(x, facteurs = [5, 2, 1]){
  if(!(x > 0)) return 0;
  const p = Math.pow(10, Math.floor(Math.log10(x)));
  return facteurs.map(f=>f * p).find(y=>y <= x * (1 + 1e-9));
}

/* trois valeurs de légende décroissantes : maximum (arrondi fin), moitié et dixième (arrondis ronds) ;
   entier = comptage ou effectif : pas de valeur fractionnaire ni inférieure à 1 */
function valeursLegende(vmax, entier = false){
  if(!(vmax > 0)) return [];
  const vs = [joli(vmax, [8, 6, 5, 4, 3, 2.5, 2, 1.5, 1]), joli(vmax / 2), joli(vmax / 10)]
    .filter(x=>x > 0 && (!entier || (x >= 1 && Number.isInteger(x))));
  return [...new Set(vs)];
}
