/* ==========================================================================
   02b. FLUX D'ÉNERGIE (diagramme de Sankey) : consommation d'énergie finale de NCPA, des énergies aux secteurs
   D.fluxEnergie = [[année, énergie, secteur, GWh], …] (ORECAN, data/processed/flux_energie.csv), flux nuls exclus.
   Une couleur par famille d'énergie ; chaque énergie et chaque secteur est nommé à côté de son bloc.
   Survol sans script (:has() dans la feuille de style, classes f-e0, f-s0, n-e0…) et infobulles communes (data-info) :
   le dessin garde les deux dans les documents HTML exportés.
   ========================================================================== */
const FAMILLES_ENERGIE = {fossile: {l: 'Énergies fossiles', c: PAL_FAMILLES_ENERGIE[0]},
  elec: {l: 'Électricité', c: PAL_FAMILLES_ENERGIE[1]}, enr: {l: 'Énergies renouvelables', c: PAL_FAMILLES_ENERGIE[2]}};
/* id : libellé d'ORECAN ; l : libellé affiché, une entrée par ligne */
const FLUX_ENERGIES = [
  {id: 'Produits pétroliers', l: ['Produits pétroliers'], f: 'fossile'},
  {id: 'Gaz Naturel', l: ['Gaz naturel'], f: 'fossile'},
  {id: 'Autres énergies non renouvelables', l: ['Autres non', 'renouvelables'], f: 'fossile'},
  {id: 'Electricité', l: ['Électricité'], f: 'elec'},
  {id: 'Bois-énergie', l: ['Bois-énergie'], f: 'enr'},
  {id: 'Autres énergies renouvelables', l: ['Autres', 'renouvelables'], f: 'enr'}];
const FLUX_INDUSTRIE = 'Industrie hors branche énergie';
const FLUX_SECTEURS = [
  {id: 'Transport routier', l: ['Transport routier']}, {id: FLUX_INDUSTRIE, l: ['Industrie']},
  {id: 'Résidentiel', l: ['Résidentiel']}, {id: 'Tertiaire', l: ['Tertiaire']}, {id: 'Agriculture', l: ['Agriculture']},
  {id: 'Transport non routier', l: ['Autres transports']}];

const ANNEES_FLUX = [...new Set((D.fluxEnergie || []).map(f=>f[0]))].sort((a, b)=>a - b);
const fluxDe = (annee, hors = false)=>(D.fluxEnergie || []).filter(f=>f[0] === annee && !(hors && f[2] === FLUX_INDUSTRIE))
  .map(([, e, s, v])=>({e, s, v}));
const totalFlux = F=>F.reduce((t, f)=>t + f.v, 0);
const partFlux = (v, t)=>{ const p = v / t * 100; return p > 0 && p < 1 ? 'moins de 1 %' : fmt(p) + ' %' };
const totalFamille = (F, f)=>totalFlux(F.filter(x=>FLUX_ENERGIES.find(e=>e.id === x.e)?.f === f));

/* blocs d'une colonne, de haut en bas : au moins 38 px chacun, pour que les étiquettes ne se touchent pas */
const FLUX_PLACE = 38, FLUX_ECART = 10;
function colonneFlux(defs, F, cle, k){
  let y = 0;
  const n = defs.map((d, i)=>({...d, i, v: totalFlux(F.filter(f=>f[cle] === d.id))})).filter(d=>d.v > 0).map(d=>{
    const h = Math.max(2, d.v * k), place = Math.max(FLUX_PLACE, h), o = {...d, h, place, y: y + (place - h) / 2};
    y += place + FLUX_ECART;
    return o;
  });
  return {n, H: y - FLUX_ECART};
}
/* W : largeur du dessin en pixels ; même échelle pour toutes les années, les hauteurs se comparent de l'une à l'autre */
function svgFlux(annee, {hors = false, W = 900} = {}){
  const F = fluxDe(annee, hors), T = totalFlux(F), tous = ANNEES_FLUX.map(a=>fluxDe(a, hors));
  const etroit = W < 560, marge = etroit ? 104 : 168, larg = 12, tete = 26, p = v=>v.toFixed(1);
  const k = 390 / Math.max(...tous.map(totalFlux));
  const H = Math.max(...tous.flatMap(x=>[colonneFlux(FLUX_ENERGIES, x, 'e', k).H, colonneFlux(FLUX_SECTEURS, x, 's', k).H]));
  const G = colonneFlux(FLUX_ENERGIES, F, 'e', k), S = colonneFlux(FLUX_SECTEURS, F, 's', k);
  const x0 = marge + larg, x1 = W - marge - larg, m = (x0 + x1) / 2;
  [G, S].forEach(c=>c.n.forEach(n=>{ n.y += tete + (H - c.H) / 2; n.suite = n.y }));
  const L = [];
  G.n.forEach(g=>S.n.forEach(s=>{ const f = F.find(x=>x.e === g.id && x.s === s.id); if(f) L.push({g, s, v: f.v, h: f.v * k}) }));
  L.forEach(l=>{ l.y0 = l.g.suite + l.h / 2; l.g.suite += l.h; l.y1 = l.s.suite + l.h / 2; l.s.suite += l.h });
  const nom = n=>n.l.join(' ');
  const liens = L.map(l=>{
    const info = `<b>${esc(nom(l.g))} → ${esc(nom(l.s))}</b><br>${fmt(l.v)} GWh, ${partFlux(l.v, T)} du total<br>${partFlux(l.v, l.s.v)} de l'énergie du secteur`;
    return `<path class="flux f-e${l.g.i} f-s${l.s.i}" data-info="${esc(info)}" data-y="${p((l.y0 + l.y1) / 2)}" stroke="${FAMILLES_ENERGIE[l.g.f].c}" `
      + `stroke-width="${p(Math.max(1.2, l.h - 1))}" d="M${x0},${p(l.y0)} C${m},${p(l.y0)} ${m},${p(l.y1)} ${x1},${p(l.y1)}"/>`;
  }).join('');
  const bloc = (n, gauche)=>{
    const lignes = etroit && n.l.length === 1 && n.l[0].length > 13 ? n.l[0].split(' ') : n.l;
    const x = gauche ? marge - 8 : W - marge + 8, y = n.y + n.h / 2 - lignes.length * 7.5 + 4, haut = n.y + (n.h - n.place) / 2;
    const detail = L.filter(l=>(gauche ? l.g : l.s) === n).sort((a, b)=>b.v - a.v)
      .map(l=>`${esc(nom(gauche ? l.s : l.g))} : ${fmt(l.v)} GWh (${partFlux(l.v, n.v)})`).join('<br>');
    return `<g class="noeud n-${gauche ? 'e' : 's'}${n.i}" data-info="${esc(`<b>${esc(nom(n))} : ${fmt(n.v)} GWh</b><br>${detail}`)}" data-y="${p(haut)}">`
      + `<rect x="${gauche ? 0 : x1}" y="${p(haut)}" width="${x0}" height="${p(n.place)}" fill="transparent"/>`
      + `<rect x="${gauche ? marge : x1}" y="${p(n.y)}" width="${larg}" height="${p(n.h)}" rx="2" fill="${gauche ? FAMILLES_ENERGIE[n.f].c : '#5F6B6D'}"/>`
      + `<text text-anchor="${gauche ? 'end' : 'start'}">${lignes.map((t, i)=>`<tspan x="${x}" y="${p(y + i * 15)}">${esc(t)}</tspan>`).join('')}`
      + `<tspan class="valeur" x="${x}" y="${p(y + lignes.length * 15)}">${fmt(n.v)} GWh · ${partFlux(n.v, T)}</tspan></text></g>`;
  };
  return `<svg class="sankey${etroit ? ' etroit' : ''}" viewBox="0 0 ${W} ${Math.ceil(H + tete + 8)}" role="img" aria-label="Consommation d'énergie finale de NCPA en ${annee}, des énergies aux secteurs : ${fmt(T)} GWh">`
    + `<text class="colonne" x="${x0}" y="12" text-anchor="end">Énergie</text><text class="colonne" x="${x1}" y="12">Secteur</text>`
    + liens + G.n.map(n=>bloc(n, true)).join('') + S.n.map(n=>bloc(n, false)).join('') + '</svg>';
}
function legendeFlux(annee, hors = false){
  const F = fluxDe(annee, hors), T = totalFlux(F);
  return `<div class="legende">${Object.entries(FAMILLES_ENERGIE).map(([f, {l, c}])=>
    `<span><i style="background:${c}"></i>${esc(l)} : <b style="color:#1B211F">${partFlux(totalFamille(F, f), T)}</b> (${fmt(totalFamille(F, f))} GWh)</span>`).join('')}</div>`;
}
function tableFlux(annee, hors = false){
  const F = fluxDe(annee, hors), T = totalFlux(F), presents = (defs, cle)=>defs.filter(d=>F.some(f=>f[cle] === d.id));
  const es = presents(FLUX_ENERGIES, 'e'), ss = presents(FLUX_SECTEURS, 's'), n = v=>`<td class="n">${v ? fmt(v) : '–'}</td>`;
  const ligne = (lib, G)=>`<tr><td>${lib}</td>${ss.map(s=>n(totalFlux(G.filter(f=>f.s === s.id)))).join('')}<td class="n"><b>${fmt(totalFlux(G))}</b></td></tr>`;
  return `<table><thead><tr><th>GWh, ${annee}</th>${ss.map(s=>`<th class="n">${esc(s.l.join(' '))}</th>`).join('')}<th class="n">Total</th></tr></thead><tbody>`
    + es.map(e=>ligne(esc(e.l.join(' ')), F.filter(f=>f.e === e.id))).join('') + ligne('<b>Total</b>', F) + '</tbody></table>';
}
/* dessin à la largeur du conteneur (les étiquettes gardent leur taille sur téléphone) */
function sankey(conteneur, annee, {hors = false} = {}){
  if(!fluxDe(annee, hors).length){ conteneur.innerHTML = '<p class="muted petit">Pas de données disponibles.</p>'; return }
  conteneur.innerHTML = legendeFlux(annee, hors) + `<div class="graph">${svgFlux(annee, {hors, W: Math.max(300, conteneur.clientWidth || 900)})}</div>`;
}
