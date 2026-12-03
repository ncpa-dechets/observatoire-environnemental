/* ==========================================================================
   01c. CERCLES — symboles proportionnels (valeurs absolues)
   Surface proportionnelle à la valeur ; échelle fixe par indicateur, toutes années
   confondues, pour que l'évolution se lise ; taille fixe à l'écran (légende juste
   à tout niveau de zoom).
   ========================================================================== */
const R_MAX = 30;                      /* rayon en px de la plus grande valeur communale */
const VMAX = {};

function vmaxInd(ind){
  if(!(ind in VMAX)){
    /* communes seulement : la ligne NCPA n'est pas cartographiée */
    let m = 0;
    CODES.forEach(c=>Object.values(D.valeurs[ind]?.[c] || {}).forEach(v=>{ if(v != null && v > m) m = v }));
    VMAX[ind] = m;
  }
  return VMAX[ind];
}

function rayon(ind, v){
  const m = vmaxInd(ind);
  return v == null || isNaN(v) || v <= 0 || !m ? 0 : R_MAX * Math.sqrt(v / m);
}

/* plus grand nombre de la forme {1, 2, 5} × 10ⁿ inférieur ou égal à x */
function joli(x){
  if(!(x > 0)) return 0;
  const p = Math.pow(10, Math.floor(Math.log10(x)));
  return [5, 2, 1].map(f=>f * p).find(y=>y <= x * (1 + 1e-9));
}

/* trois valeurs de légende décroissantes : maximum, moitié, dixième, arrondis */
function valeursLegende(vmax){
  if(!(vmax > 0)) return [];
  return [...new Set([joli(vmax), joli(vmax / 2), joli(vmax / 10)].filter(x=>x > 0))];
}
