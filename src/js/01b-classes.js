/* ==========================================================================
   01b. CLASSES : découpage des aplats (valeurs relatives)
   Seuils naturels (Jenks) par défaut, quantiles, ou seuils de référence déclarés
   dans indicateurs_def.csv. Une classe « 0 » à part, distincte de « donnée absente ».
   Une classe = {min, max, couleur, zero?, lib?} ; une valeur appartient à la plus haute
   classe dont le minimum est atteint.
   ========================================================================== */

/* Fisher-Jenks : bornes supérieures (incluses) des k-1 premières classes de `tries` (croissantes) */
function jenks(tries, k){
  const n = tries.length;
  const bas = Array.from({length:n + 1}, ()=>new Array(k + 1).fill(0));
  const vari = Array.from({length:n + 1}, ()=>new Array(k + 1).fill(0));
  for(let j = 1; j <= k; j++){ bas[1][j] = 1; for(let i = 2; i <= n; i++) vari[i][j] = Infinity }
  for(let l = 2; l <= n; l++){
    let s1 = 0, s2 = 0, w = 0, v = 0;
    for(let m = 1; m <= l; m++){
      const i3 = l - m + 1, x = tries[i3 - 1];
      s2 += x * x; s1 += x; w++;
      v = s2 - s1 * s1 / w;
      const i4 = i3 - 1;
      if(i4) for(let j = 2; j <= k; j++){
        if(vari[l][j] >= v + vari[i4][j - 1]){ bas[l][j] = i3; vari[l][j] = v + vari[i4][j - 1] }
      }
    }
    bas[l][1] = 1; vari[l][1] = v;
  }
  const bornes = new Array(k - 1);
  let fin = n;
  for(let j = k; j >= 2; j--){ const debut = bas[fin][j]; bornes[j - 2] = tries[debut - 2]; fin = debut - 1 }
  return bornes;
}

/* n couleurs prises dans la palette, du clair au foncé (ou dans l'ordre pour la divergente) */
function teintes(pal, n, decaler = false){
  if(decaler) pal = pal.slice(1);       /* laisse la teinte la plus claire à la classe 0 (n ≤ pal.length − 1) */
  return Array.from({length:n}, (_, i)=>pal[Math.round(i * (pal.length - 1) / Math.max(1, n - 1))]);
}

function classes(valeurs, opts = {}){
  const {methode = 'jenks', seuils = [], libelles = [], palette = 'sequentielle', k: K = SEQ.length} = opts;
  const v = valeurs.filter(x=>x != null && !isNaN(x)).sort((a, b)=>a - b);
  if(!v.length) return [];
  /* divergente_inverse : une valeur élevée est favorable (séquestration), les verts en haut */
  const pal = palette === 'divergente' ? DIV : palette === 'divergente_inverse' ? [...DIV].reverse() : palette === 'pression' ? PRESSION : SEQ;

  if(methode === 'seuils' && seuils.length){
    /* une classe par intervalle, même vide : la légende garde tous les libellés */
    const n = seuils.length + 1, coul = teintes(pal, n);
    return coul.map((couleur, i)=>({min: i ? seuils[i - 1] : Math.min(v[0], seuils[0]),
      max: i < seuils.length ? seuils[i] : Math.max(v[v.length - 1], seuils[seuils.length - 1]),
      couleur, ...(libelles[i] ? {lib: libelles[i]} : {})}));
  }

  const zero = v.includes(0), nz = v.filter(x=>x !== 0);
  const out = zero ? [{min:0, max:0, couleur:ZERO, zero:true, lib:'0'}] : [];
  if(!nz.length) return out;
  /* avec la classe 0, une classe non nulle de moins : la teinte la plus claire lui revient en propre */
  const k = zero ? K - 1 : K;
  const distinctes = [...new Set(nz)];
  let groupes;
  if(distinctes.length <= k) groupes = distinctes.map(x=>[x, x]);
  else if(methode === 'quantiles'){
    const uniques = [...new Set(Array.from({length:k - 1}, (_, i)=>nz[Math.floor((i + 1) * nz.length / k)]))];
    groupes = []; let b = nz[0];
    uniques.forEach(u=>{ if(u > b){ groupes.push([b, u]); b = u } });
    groupes.push([b, nz[nz.length - 1]]);
  } else {
    const hauts = jenks(nz, k);
    groupes = []; let debut = 0;
    hauts.concat([nz[nz.length - 1]]).forEach((h, i, t)=>{
      const fin = i === t.length - 1 ? nz.length : nz.lastIndexOf(h) + 1;
      if(fin > debut){ groupes.push([nz[debut], nz[fin - 1]]); debut = fin }
    });
  }
  const coul = teintes(pal, groupes.length, zero);
  return out.concat(groupes.map(([min, max], i)=>({min, max, couleur:coul[i]})));
}

/* catégories présentes parmi les communes, n = nombre de communes ; les plus fréquentes d'abord, le code 0
   (« sans exploitation ») en dernier */
function classesCategories(ind, annee = derniere(ind)){
  const i = IND[ind], vs = valeursCommunes(ind, annee).map(x=>x[1]);
  return i.seuils.map((code, k)=>({min: code, max: code, couleur: i.pal[k], lib: i.libSeuils[k], cat: true,
      n: vs.filter(v=>v === code).length}))
    .filter(c=>c.n)
    .sort((a, b)=>(a.min === 0) - (b.min === 0) || b.n - a.n || i.seuils.indexOf(a.min) - i.seuils.indexOf(b.min));
}

/* découpage d'un indicateur selon sa déclaration ; methode : 'defaut' | 'jenks' | 'quantiles' | 'seuils' */
function classesInd(ind, annee = derniere(ind), methode = 'defaut'){
  const i = IND[ind];
  if(i.rep === 'categories') return classesCategories(ind, annee);
  let m = methode === 'defaut' ? (i.dec || 'jenks') : methode;
  if(m === 'seuils' && !(i.seuils || []).length) m = 'jenks';
  return classes(valeursCommunes(ind, annee).map(x=>x[1]), m === 'seuils'
    ? {methode:m, seuils:i.seuils, libelles:i.libSeuils || [], palette:i.pal || 'sequentielle'}
    : {methode:m, palette:i.pal === 'pression' ? 'pression' : 'sequentielle'});
}

function couleurDe(v, cl){
  if(v == null || isNaN(v) || !cl.length) return ABSENT;
  if(cl[0].cat){ const c = cl.find(x=>x.min === v); return c ? c.couleur : ABSENT }
  const z = cl.find(c=>c.zero), n = cl.filter(c=>!c.zero);
  if(z && v === 0) return z.couleur;
  if(!n.length) return z ? z.couleur : ABSENT;
  let c = n[0];
  for(const x of n) if(v >= x.min) c = x;
  return c.couleur;
}
