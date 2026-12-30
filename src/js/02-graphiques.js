/* ==========================================================================
   02. GRAPHIQUES : histogramme, barres empilées, courbes, barres 100 %, profil, sucettes (SVG)
   Une série, une couleur ; repères nommés directement ; infobulle au survol.
   ========================================================================== */
/* infobulle d'un conteneur, pilotée par son propre code (trajectoire du PCAET) */
function infobulle(conteneur){
  let t = conteneur.querySelector && conteneur.querySelector('.infobulle');
  if(!t){ t = document.createElement('div'); t.className = 'infobulle'; conteneur.appendChild(t) }
  return {
    montre(x, y, html){ t.innerHTML = html; t.style.left = x + 'px'; t.style.top = y + 'px'; t.style.opacity = 1 },
    cache(){ t.style.opacity = 0 }
  };
}

/* infobulles des histogrammes et barres empilées : chaque zone de survol porte son texte (data-info, HTML échappé)
   et sa hauteur d'ancrage en unités du viewBox (data-y). Un seul écouteur sur la racine les affiche : le même code
   sert au site et, recopié tel quel par Function.toString, aux documents HTML exportés. Il ne doit donc utiliser
   aucune fonction ni donnée du site. */
function infobullesSvg(racine){
  let ouverte = null;
  const cacher = ()=>{ if(ouverte){ ouverte.style.opacity = 0; ouverte = null } };
  racine.addEventListener('mousemove', ev=>{
    const c = ev.target && ev.target.closest ? ev.target.closest('[data-info]') : null;
    const svg = c && c.ownerSVGElement, boite = svg && svg.parentNode;
    if(!boite){ cacher(); return }
    let t = [...boite.children].find(x=>x.classList.contains('infobulle'));
    if(!t){ t = document.createElement('div'); t.className = 'infobulle'; boite.appendChild(t) }
    const b = c.getBoundingClientRect(), r = boite.getBoundingClientRect(), W = svg.viewBox.baseVal.width || r.width;
    t.innerHTML = c.getAttribute('data-info');
    /* centrée sur la zone survolée, sans sortir du cadre */
    const demi = (t.offsetWidth || 0) / 2, x = b.left - r.left + b.width / 2;
    t.style.left = Math.max(demi, Math.min(r.width - demi, x)) + 'px';
    t.style.top = Math.max(16, (+c.getAttribute('data-y') || 0) * r.width / W) + 'px';
    t.style.opacity = 1;
    if(ouverte && ouverte !== t) ouverte.style.opacity = 0;
    ouverte = t;
  });
  racine.addEventListener('mouseout', ev=>{ if(!ev.relatedTarget) cacher() });
}

/* points : [{x:année, y:valeur, s:statut}] ; refs : [{v, l, couleur, tiret}] */
function histogramme(conteneur, ind, points, refs = []){
  const W = 640, H = 230, g = {h:14, d:12, b:26, gauche:46};
  const ys = points.map(p=>p.y).filter(v=>v!=null);
  if(!ys.length){ conteneur.innerHTML = '<p class="muted petit">Pas de série disponible.</p>'; return }
  /* valeurs négatives possibles (écart à une moyenne) : l'axe part du minimum, les barres partent de 0 */
  const max = Math.max(0, ...ys, ...refs.map(r=>r.v)) * 1.08 || 1, min = Math.min(0, ...ys) * 1.08;
  const n = points.length, pas = (W - g.gauche - g.d) / n, larg = Math.max(Math.min(4, pas - 1), pas - 6);
  const y = v => H - g.b - ((v - min) / (max - min)) * (H - g.h - g.b), y0 = y(0);
  const graduations = [0, .25, .5, .75, 1].map(f=>min + f * (max - min)), dec = max - min < 10 ? 1 : 0;
  /* écart à une moyenne (palette divergente) : chaud au-dessus, frais en dessous */
  const couleur = v=>IND[ind].pal === 'divergente' ? (v < 0 ? '#00869E' : '#C4502E') : '#6B8A4E';
  const tous = Math.ceil(n / 16);                 /* une étiquette d'année sur `tous` au-delà de 16 barres */
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(IND[ind].l)} par année">`;
  svg += graduations.map(v=>`<line class="grille-l" x1="${g.gauche}" x2="${W-g.d}" y1="${y(v)}" y2="${y(v)}"/>`
    + `<g class="axe"><text x="${g.gauche-6}" y="${y(v)+4}" text-anchor="end">${fmt(v, dec)}</text></g>`).join('');
  points.forEach((p, i)=>{
    const x = g.gauche + i * pas + (pas - larg) / 2;
    if(p.y != null){
      const h = Math.max(1, Math.abs(y(p.y) - y0)), r = Math.min(4, larg / 2, h), s = p.y < 0 ? -1 : 1;
      /* extrémité arrondie de 4 px, base posée sur la ligne du zéro */
      svg += `<path d="M${x},${y0} v${-s*(h-r)} q0,${-s*r} ${r},${-s*r} h${larg-2*r} q${r},0 ${r},${s*r} v${s*(h-r)} z" fill="${couleur(p.y)}"/>`;
    }
    const info = `<b>${p.x}</b> · ${fmtU(ind, p.y)}${p.s ? ' (' + esc(p.s) + ')' : ''}`;
    svg += `<rect class="cible" data-i="${i}" data-info="${esc(info)}" data-y="${y(p.y ?? 0).toFixed(1)}" x="${g.gauche + i*pas}" y="${g.h}" width="${pas}" height="${H-g.h-g.b}" fill="transparent"/>`;
    if(n <= 16 || i % (n <= 32 ? 2 : tous) === 0) svg += `<g class="axe"><text x="${x + larg/2}" y="${H-g.b+15}" text-anchor="middle">${p.x}</text></g>`;
  });
  refs.forEach(r=>{
    svg += `<line x1="${g.gauche}" x2="${W-g.d}" y1="${y(r.v)}" y2="${y(r.v)}" stroke="${r.couleur}" stroke-width="1.5" ${r.tiret?'stroke-dasharray="5 4"':''}/>`;
  });
  svg += `<line x1="${g.gauche}" x2="${W-g.d}" y1="${y0}" y2="${y0}" stroke="#C9C4B8"/></svg>`;
  /* repères nommés sous le graphique : jamais de texte sur les barres */
  const legende = refs.length ? `<div class="legende">${refs.map(r=>`<span><span style="display:inline-block;width:24px;vertical-align:middle;margin-right:5px;border-top:2px ${r.tiret?'dashed':'solid'} ${r.couleur}"></span>${esc(r.l)} : <b style="color:#1B211F">${fmtU(ind, r.v)}</b></span>`).join('')}</div>` : '';
  conteneur.innerHTML = svg + legende;
}

/* échelle d'affichage : les MWh passent en GWh, les tonnes en kilotonnes, au-delà de 10 000 */
const ECHELLES = {'MWh': 'GWh', 't éq. CO₂': 'kt éq. CO₂'};
function echelleAxe(unite, max){
  return ECHELLES[unite] && max >= 10000 ? {div:1000, u:ECHELLES[unite]} : {div:1, u:unite};
}

/* barres empilées par année ; series : [{id, lib, couleur}] lues pour `code` ; refs comme histogramme */
function barresEmpilees(conteneur, {annees: ans, series, code = NCPA, refs = [], unite = ''}){
  const W = 640, H = 240, g = {h:14, d:12, b:26, gauche:50};
  const tot = ans.map(a=>series.reduce((s, x)=>s + (val(x.id, code, a) || 0), 0));
  if(!tot.some(t=>t > 0)){ conteneur.innerHTML = '<p class="muted petit">Pas de série disponible.</p>'; return }
  const max = Math.max(...tot, ...refs.map(r=>r.v)) * 1.08;
  const ech = echelleAxe(unite, max), n = ans.length, pas = (W - g.gauche - g.d) / n, larg = Math.max(4, pas - 6);
  const y = v=>H - g.b - (v / max) * (H - g.h - g.b);
  const partiel = a=>series.some(x=>statut(x.id, code, a));
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(series.map(x=>x.lib).join(', '))} par année">`;
  [0, .25, .5, .75, 1].forEach(f=>{ const v = f * max / 1.08;
    svg += `<line class="grille-l" x1="${g.gauche}" x2="${W-g.d}" y1="${y(v)}" y2="${y(v)}"/><g class="axe"><text x="${g.gauche-6}" y="${y(v)+4}" text-anchor="end">${fmt(v / ech.div, v / ech.div < 10 && v > 0 ? 1 : 0)}</text></g>` });
  ans.forEach((a, i)=>{
    const x = g.gauche + i * pas + (pas - larg) / 2;
    let cumul = 0;
    series.forEach(s=>{
      const v = val(s.id, code, a) || 0;
      if(v <= 0) return;
      const y1 = y(cumul + v), h = y(cumul) - y1;
      /* 1 px de surface entre segments empilés */
      svg += `<rect class="seg" x="${x.toFixed(1)}" y="${y1.toFixed(1)}" width="${larg.toFixed(1)}" height="${Math.max(0.5, h - 1).toFixed(1)}" fill="${s.couleur}"/>`;
      cumul += v;
    });
    const lignes = series.slice().reverse().map(s=>{ const v = val(s.id, code, a);
      return `<i style="display:inline-block;width:9px;height:9px;background:${s.couleur};margin-right:4px"></i>${esc(s.lib)} : ${v == null ? 'n.d.' : fmt(v / ech.div, ech.div > 1 ? 1 : IND[s.id].d)}${statut(s.id, code, a) ? '*' : ''}` });
    const info = `<b>${a}</b> · total ${fmt(tot[i] / ech.div, ech.div > 1 ? 1 : 0)} ${esc(ech.u)}<br>${lignes.join('<br>')}`;
    svg += `<rect class="cible" data-i="${i}" data-info="${esc(info)}" data-y="${y(tot[i]).toFixed(1)}" x="${g.gauche + i*pas}" y="${g.h}" width="${pas}" height="${H-g.h-g.b}" fill="transparent"/>`;
    if(n <= 16 || i % 2 === 0) svg += `<g class="axe"><text x="${x + larg/2}" y="${H-g.b+15}" text-anchor="middle">${a}${partiel(a) ? '*' : ''}</text></g>`;
  });
  refs.forEach(r=>{ svg += `<line x1="${g.gauche}" x2="${W-g.d}" y1="${y(r.v)}" y2="${y(r.v)}" stroke="${r.couleur}" stroke-width="1.5" ${r.tiret ? 'stroke-dasharray="5 4"' : ''}/>` });
  svg += `<line x1="${g.gauche}" x2="${W-g.d}" y1="${H-g.b}" y2="${H-g.b}" stroke="#C9C4B8"/><text x="4" y="10" font-size="11" fill="#5F6B6D">${esc(ech.u)}</text></svg>`;
  const legende = `<div class="legende">${series.map(s=>`<span><i style="background:${s.couleur}"></i>${esc(s.lib)}</span>`).join('')}`
    + refs.map(r=>`<span><span style="display:inline-block;width:24px;vertical-align:middle;margin-right:5px;border-top:2px ${r.tiret ? 'dashed' : 'solid'} ${r.couleur}"></span>${esc(r.l)} : <b style="color:#1B211F">${fmt(r.v, 1)} ${esc(unite)}</b></span>`).join('') + '</div>';
  const note = ans.some(partiel) ? '<p class="petit muted" style="margin:4px 0 0">* valeur partielle (secret statistique) : le total est sous-estimé.</p>' : '';
  conteneur.innerHTML = svg + legende + note;
}

/* courbe d'une série de points [[année, valeur], …] hors indicateurs (station, établissement) : années extrêmes,
   minimum et maximum, référence en tirets ; '' si moins de deux points */
function courbePoints(pts, {ref = null, unite = '', titre = ''} = {}){
  if(!pts || pts.length < 2) return '';
  const W = 260, H = 92, g = {h:16, b:16, gauche:4, d:4};
  const vs = pts.map(p=>p[1]).concat(ref != null ? [ref] : []);
  const mn = Math.min(0, ...vs), mx = Math.max(...vs) * 1.05 || 1;
  const a0 = pts[0][0], a1 = pts[pts.length - 1][0], ea = a1 - a0 || 1;
  const x = a=>g.gauche + (a - a0) / ea * (W - g.gauche - g.d), y = v=>H - g.b - (v - mn) / (mx - mn) * (H - g.h - g.b);
  const pmax = pts.reduce((m, p)=>p[1] > m[1] ? p : m);
  let svg = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(titre)}" style="display:block;margin:4px 0">`;
  if(ref != null) svg += `<line x1="${g.gauche}" x2="${W - g.d}" y1="${y(ref).toFixed(1)}" y2="${y(ref).toFixed(1)}" stroke="#B91E27" stroke-dasharray="4 3"/>`
    + `<text x="${W - g.d}" y="${(y(ref) - 3).toFixed(1)}" text-anchor="end" font-size="9" fill="#B91E27">référence ${fmt(ref)} ${esc(unite)}</text>`;
  svg += `<polyline fill="none" stroke="#00869E" stroke-width="1.6" points="${pts.map(p=>x(p[0]).toFixed(1) + ',' + y(p[1]).toFixed(1)).join(' ')}"/>`
    + pts.map(p=>`<circle cx="${x(p[0]).toFixed(1)}" cy="${y(p[1]).toFixed(1)}" r="1.8" fill="#00869E"><title>${p[0]} : ${fmt(p[1])} ${esc(unite)}</title></circle>`).join('')
    + `<text x="${x(pmax[0]).toFixed(1)}" y="${(y(pmax[1]) - 4).toFixed(1)}" text-anchor="middle" font-size="9" fill="#1B211F">${fmt(pmax[1])}</text>`
    + `<text x="${g.gauche}" y="${H - 3}" font-size="9" fill="#5F6B6D">${a0}</text><text x="${W - g.d}" y="${H - 3}" text-anchor="end" font-size="9" fill="#5F6B6D">${a1}</text>`
    + `<text x="${g.gauche}" y="10" font-size="9" fill="#5F6B6D">${esc(titre)} (${esc(unite)})</text></svg>`;
  return svg;
}

/* séries empilables d'un indicateur décomposé (secteurs, destinations), palette fixe par famille */
const PAL_ENFANTS = {conso_elec_gaz_mwh: PAL_SECTEURS, conso_enaf_ha: PAL_DESTINATIONS, ges_orecan_teqco2: PAL_GES,
  prod_chaleur_enr_mwh: PAL_CHALEUR, conso_petrole_mwh: [PAL_GES[2], PAL_GES[5], PAL_GES[0], PAL_GES[1], PAL_GES[4]],
  conso_fossile_gwh: [PAL_GES[0], PAL_GES[1], PAL_GES[2], PAL_GES[3], PAL_GES[5], PAL_GES[4]]};
function seriesEnfants(ind){
  const pal = PAL_ENFANTS[ind] || PAL_SECTEURS;
  return enfants(ind).map((id, i)=>({id, lib: IND[id].c, couleur: pal[i % pal.length]}));
}
/* barres empilées d'un parent sur toutes ses années ; repères ZAN pour la consommation d'ENAF */
function empileParent(conteneur, ind, code = NCPA){
  const ref = ind === 'conso_enaf_ha' ? val('conso_enaf_2011_2020_ha', code, 2020) : null;
  barresEmpilees(conteneur, {annees: annees(enfants(ind)[0]), series: seriesEnfants(ind), code, unite: IND[ind].u,
    refs: ref != null ? [{v: ref/10, l:'Moyenne 2011–2020', couleur:'#5F6B6D'},
                         {v: ref/20, l:'Moitié (trajectoire ZAN)', couleur:'#1B211F', tiret:true}] : []});
}

/* courbe d'évolution miniature (tuiles) ; '' si moins de deux années renseignées */
function courbe(ind, code = NCPA){
  const pts = annees(ind).map(a=>[a, val(ind, code, a)]).filter(p=>p[1] != null);
  if(pts.length < 2) return '';
  const vs = pts.map(p=>p[1]), mn = Math.min(...vs), mx = Math.max(...vs), et = mx - mn || 1;
  /* coordonnées entières (une unité du viewBox ≈ un pixel affiché) ; trait et couleur dans la feuille de style :
     une courbe par ligne de tableau, 38 fiches dans l'atlas */
  const xy = pts.map((p, i)=>[Math.round(i * 176 / (pts.length - 1) + 2), Math.round(36 - (p[1] - mn) / et * 32)]);
  const [xf, yf] = xy[xy.length - 1];
  return `<svg class="courbe" viewBox="0 0 180 40" preserveAspectRatio="none" aria-hidden="true">`
    + `<polyline points="${xy.join(' ')}"/><circle cx="${xf}" cy="${yf}" r="3"/></svg>`;
}
/* variation entre le début et la fin d'une série. Une année isolée trompe sur une série bruitée (une année
   exceptionnelle au départ, la météo d'une année) : à partir de 6 années, on compare les moyennes des 3 premières et
   des 3 dernières, à partir de 30 années celles des 10 premières et des 10 dernières.
   En écart absolu pour les parts (une part de part se lit mal : points) et les températures (le zéro des °C est
   arbitraire), pour les petits effectifs (de 1 à 3 stations, « +200 % » ne dit rien) et quand le départ est nul ou
   négatif (un pourcentage n'a alors pas de sens, ou change de signe : flux de carbone). */
const ECART_ABSOLU = {'%': 'pt', '°C': '°C'};
function variation(ind, code = NCPA){
  const pts = annees(ind).map(a=>[a, val(ind, code, a)]).filter(p=>p[1] != null);
  if(pts.length < 2) return null;
  const k = pts.length >= 30 ? 10 : pts.length >= 6 ? 3 : 1;
  const moy = s=>s.reduce((t, p)=>t + p[1], 0) / s.length;
  const d = pts.slice(0, k), f = pts.slice(-k), a = moy(d), b = moy(f), u = IND[ind].u;
  let unite = ECART_ABSOLU[u] || '%';
  const absolu = !!ECART_ABSOLU[u] || a <= 0 || (u === 'nb' && Math.max(a, b) < 10);
  if(absolu && !ECART_ABSOLU[u]) unite = u === 'nb' ? '' : u;
  const an = p=>p[0], periode = s=>s.length > 1 ? `${an(s[0])}–${String(an(s[s.length - 1])).slice(-2)}` : String(an(s[0]));
  return {debut: an(pts[0]), fin: an(pts[pts.length - 1]), k, annees: [...d, ...f].map(an), unite,
    ecart: absolu ? b - a : (b / a - 1) * 100, periode: periode(d), periodeFin: periode(f)};
}

/* parts du territoire NCPA, barres sur 100 % */
function barres100(conteneur, items, note = 'Part du territoire de NCPA, dernière année (barre pleine = 100 %).'){
  conteneur.innerHTML = items.map(({lib, ind})=>{
    const v = val(ind, NCPA);
    return `<div class="barre100"><span>${esc(lib)}</span><span class="fond"><span style="width:${Math.max(0, Math.min(100, v || 0)).toFixed(1)}%"></span></span><b>${fmtU(ind, v)}</b></div>`;
  }).join('') + '<p class="petit muted" style="margin:6px 0 0">' + esc(note) + '</p>';
}

/* profil d'une commune : une ligne par indicateur relatif, regroupées par thème.
   Sur chaque ligne : les autres communes en fins traits (tapis), l'écart interquartile en bande claire,
   NCPA en trait sombre, la commune en point rouge cerclé de blanc ; valeur de la commune à droite.
   opts.lien(ind) : adresse ouverte au clic sur la ligne (libellé et bande de fond) ;
   opts.fond : id d'un fond défini une fois (defsProfil) ; seuls la commune et sa valeur sont alors dessinées
   (atlas : le fond, identique pour toutes les communes, n'est pas répété dans chaque fiche) */
const PROFIL = {W: 640, G: 170, Dr: 92, pasY: 25, pasT: 24, haut: 18};
PROFIL.L = PROFIL.W - PROFIL.G - PROFIL.Dr;
/* géométrie commune à toutes les communes : en-têtes de thème, lignes, échelle de chaque ligne */
function lignesProfil(ids){
  ids = ids.filter(communal);          /* climat, air… : valeur de NCPA seulement, rien à situer */
  const {G, L, pasY, pasT, haut} = PROFIL;
  /* un groupe par thème, dans l'ordre de première apparition (un thème n'est jamais coupé en deux) */
  const groupes = [];
  ids.forEach(ind=>{
    const t = IND[ind].t, g = groupes.find(x=>x.t === t);
    if(g) g.ids.push(ind); else groupes.push({t, ids: [ind]});
  });
  const H = haut + groupes.length * pasT + ids.length * pasY + 4, tetes = [], lignes = [];
  let y = haut;
  groupes.forEach(({t, ids: gi})=>{
    tetes.push({t, y});
    y += pasT;
    gi.forEach(ind=>{
      const yy = y + pasY / 2;
      y += pasY;
      const a = derniere(ind), cv = valeursCommunes(ind, a).filter(x=>x[1] != null), vs = cv.map(x=>x[1]).sort((p, q)=>p - q);
      const ligne = {ind, yy, a, cv, vs};
      lignes.push(ligne);
      if(!vs.length) return;
      const q = f=>vs[Math.min(vs.length - 1, Math.floor(f * (vs.length - 1)))];
      /* bord droit plafonné à Q3 + 3 × écart interquartile ; sans dispersion sous ce plafond (communes presque
         toutes à 0), on revient au maximum pour ne pas poser la valeur commune au milieu de l'axe */
      const lim = q(.75) + 3 * (q(.75) - q(.25)), lo = vs[0];
      let hi = Math.max(...vs.filter(v=>v <= lim), lo);
      if(hi <= lo) hi = vs[vs.length - 1];
      Object.assign(ligne, {q, hi, X: v=>G + (hi > lo ? (Math.min(v, hi) - lo) / (hi - lo) : 0) * L});
    });
  });
  return {H, tetes, lignes};
}
/* fond du profil : repères d'axe, thèmes, libellés, bandes, tapis des communes autres que `code`, NCPA.
   Sans infobulle par commune quand `code` est vide (fond partagé) ou avec opts.sansInfobulles */
function fondProfil(P, code, opts = {}){
  const {W, G, L, pasY} = PROFIL, parCommune = code && !opts.sansInfobulles;
  let corps = `<text x="${G}" y="10" font-size="10" fill="#736E66">valeur la plus faible</text>`
    + `<text x="${G + L}" y="10" font-size="10" fill="#736E66" text-anchor="end">la plus forte</text>`;
  P.tetes.forEach(({t, y})=>{
    corps += `<text x="0" y="${y + 15}" font-size="10" font-weight="700" letter-spacing=".08em" fill="#5F6B6D">${esc((THEME[t]?.l || t).toUpperCase())}</text>`
      + `<line x1="0" x2="${W}" y1="${y + 20.5}" y2="${y + 20.5}" stroke="#E2DED5"/>`;
  });
  P.lignes.forEach(({ind, yy, a, cv, vs, q, hi, X})=>{
    const lib = `<text x="0" y="${yy + 4}" font-size="11.5" fill="#1B211F">${esc(IND[ind].c)}</text>`;
    corps += (opts.lien ? `<a href="${esc(opts.lien(ind))}" class="profil-lien"><title>${esc(IND[ind].l)} : voir sur la carte</title>`
      + `<rect x="0" y="${yy - pasY / 2}" width="${W}" height="${pasY}" fill="transparent"/>${lib}</a>` : lib)
      + `<line x1="${G}" x2="${G + L}" y1="${yy}" y2="${yy}" stroke="#ECE9E2"/>`;
    if(!vs.length) return;
    /* écart interquartile : la moitié centrale des communes */
    const [x1, x3] = [X(q(.25)), X(q(.75))];
    corps += `<rect x="${x1.toFixed(1)}" y="${yy - 4}" width="${Math.max(2, x3 - x1).toFixed(1)}" height="8" rx="4" fill="#E4E7DA"><title>La moitié des communes : ${fmtU(ind, q(.25))} à ${fmtU(ind, q(.75))}</title></rect>`;
    const autres = cv.filter(([c])=>c !== code);
    if(!parCommune){
      /* un seul tracé par ligne : mêmes traits, sans infobulle par commune */
      const traits = autres.filter(([, v])=>v <= hi).map(([, v])=>`M${X(v).toFixed(1)} ${yy - 5}v10`).join('');
      if(traits) corps += `<path d="${traits}" stroke="#7E8A6A" stroke-opacity=".5" stroke-width="1.2"/>`;
      if(autres.some(([, v])=>v > hi)) corps += `<path d="M${G + L + 2},${yy - 3}l3,3l-3,3" fill="none" stroke="#9AA38A" stroke-width="1.2"/>`;
    } else autres.forEach(([c, v])=>{
      const titre = `<title>${esc(D.communes[c])} : ${fmtU(ind, v)}</title>`;
      corps += v > hi
        ? `<path d="M${G + L + 2},${yy - 3}l3,3l-3,3" fill="none" stroke="#9AA38A" stroke-width="1.2">${titre}</path>`
        : `<line x1="${X(v).toFixed(1)}" x2="${X(v).toFixed(1)}" y1="${yy - 5}" y2="${yy + 5}" stroke="#7E8A6A" stroke-opacity=".5" stroke-width="1.2">${titre}</line>`;
    });
    const n = val(ind, NCPA, a);
    if(n != null) corps += `<line x1="${X(n).toFixed(1)}" x2="${X(n).toFixed(1)}" y1="${yy - 8}" y2="${yy + 8}" stroke="#1B211F" stroke-width="1.5" stroke-linecap="round"><title>NCPA : ${fmtU(ind, n)}</title></line>`;
  });
  return corps;
}
/* fond partagé des profils de l'atlas : toutes les communes dans le tapis ; le point de chaque fiche
   recouvre le trait de sa propre commune */
const defsProfil = (ids, id = 'profil-fond')=>`<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><g id="${id}">${
  fondProfil(lignesProfil(ids), '')}</g></defs></svg>`;
function profil(conteneur, code, ids, opts = {}){
  const {W, G, L} = PROFIL, P = lignesProfil(ids);
  let corps = opts.fond ? `<use href="#${opts.fond}"/>` : fondProfil(P, code, opts);
  P.lignes.forEach(({ind, yy, a, vs, hi, X})=>{
    if(!vs.length) return;
    const v = val(ind, code, a);
    const titreV = `<title>${esc(D.communes[code])} : ${fmtU(ind, v)}</title>`;
    if(v != null) corps += v > hi
      ? `<polygon points="${G + L - 1},${yy - 5} ${G + L + 7},${yy} ${G + L - 1},${yy + 5}" fill="${COUL_SEL}" stroke="#fff" stroke-width="1.5">${titreV}</polygon>`
      : `<circle cx="${X(v).toFixed(1)}" cy="${yy}" r="4.5" fill="${COUL_SEL}" stroke="#fff" stroke-width="2">${titreV}</circle>`;
    corps += `<text x="${W}" y="${yy + 4}" font-size="11.5" fill="#1B211F" font-weight="600" text-anchor="end">${fmtU(ind, v)}</text>`;
  });
  const pastille = (style)=>`<i style="${style}"></i>`;
  conteneur.innerHTML = `<svg viewBox="0 0 ${W} ${P.H}" role="${opts.lien ? 'group' : 'img'}" aria-label="Profil de ${esc(D_NOM(code))} parmi les communes" class="profil-svg">${corps}</svg>`
    + `<div class="legende profil-legende">`
    + `<span>${pastille('width:9px;height:9px;border-radius:50%;background:var(--maree);border:0')}${esc(D_NOM(code))}</span>`
    + `<span>${pastille('width:1.5px;height:12px;border-radius:0;background:#7E8A6A;opacity:.6;border:0;margin-right:3px')}${pastille('width:1.5px;height:12px;border-radius:0;background:#7E8A6A;opacity:.6;border:0')}les autres communes</span>`
    + `<span>${pastille('width:22px;height:8px;border-radius:4px;background:#E4E7DA;border:0')}la moitié des communes</span>`
    + `<span>${pastille('width:2px;height:14px;border-radius:1px;background:#1B211F;border:0')}NCPA</span>`
    + `<span>▸ au-delà du bord droit (valeur exceptionnelle)</span></div>`;
}
const D_NOM = c=>D.communes[c] || c;

/* indicateur à catégories : indicateurs additionnés par catégorie dans le tableau de répartition,
   avec leur en-tête abrégé pour le tiroir de la carte */
const CUMULS_CATEGORIES = {specialisation_agricole: ['nb_exploitations', 'sau_exploitations_ha']};
const ENTETES_COURTS = {nb_exploitations: 'Exploit.', sau_exploitations_ha: 'SAU'};

/* répartition des communes par catégorie (tient lieu de classement) : nombre de communes et totaux par catégorie ;
   la ligne de la catégorie de `selection` est mise en avant ; compact : en-têtes abrégés (tiroir de la carte) */
function htmlRepartition(ind, annee = derniere(ind), selection = '', compact = false){
  const cl = classesCategories(ind, annee);
  if(!cl.length) return '<p class="muted petit">Aucune valeur communale.</p>';
  const vals = valeursCommunes(ind, annee);
  const cumuls = (CUMULS_CATEGORIES[ind] || []).filter(c=>IND[c] && annees(c).length);
  const anC = c=>annees(c).includes(annee) ? annee : derniere(c);
  const somme = (c, code)=>vals.filter(x=>x[1] === code).reduce((s, [x])=>s + (val(c, x, anC(c)) || 0), 0);
  const vSel = selection ? val(ind, selection, annee) : null;
  const absentes = vals.filter(x=>x[1] == null).length;
  const tete = c=>(compact && ENTETES_COURTS[c] || IND[c].c) + (unite(c) ? ` (${unite(c)})` : '');
  return `<table class="repartition${compact ? ' compacte' : ''}"><thead><tr><th>${compact ? 'Catégorie' : esc(IND[ind].c)}</th>`
    + `<th class="n">${compact ? 'Comm.' : 'Communes'}</th>`
    + cumuls.map(c=>`<th class="n" title="${esc(IND[c].l)}">${esc(tete(c))}</th>`).join('') + '</tr></thead><tbody>'
    + cl.map(c=>`<tr${c.min === vSel ? ' class="sel"' : ''}><td>${pastille(c.couleur)}${esc(c.lib)}</td><td class="n">${c.n}</td>`
      + cumuls.map(x=>`<td class="n">${fmtInd(x, somme(x, c.min))}</td>`).join('') + '</tr>').join('')
    + '</tbody></table>'
    + `<p class="petit muted" style="margin:4px 0 0">${cumuls.length ? `${cumuls.map(c=>esc(IND[c].c)).join(' et ')} : total des communes de chaque catégorie, ${anC(cumuls[0])}.` : ''}`
    + `${absentes ? ` ${absentes} commune${absentes > 1 ? 's' : ''} sans valeur.` : ''}${noteCategories(ind, annee)}</p>`;
}
/* « 6 communes : valeur estimée par la source. » (statuts des communes d'un indicateur à catégories) */
function noteCategories(ind, annee){
  const n = {};
  valeursCommunes(ind, annee).forEach(([c])=>{ const s = statut(ind, c, annee); if(s) n[s] = (n[s] || 0) + 1 });
  return Object.entries(n).map(([s, k])=>` ${k} commune${k > 1 ? 's' : ''} : ${esc(NOTE_STATUT[s] || s)}.`).join('');
}

/* classement des communes en sucettes ; repère : médiane pour les volumes, NCPA pour les parts.
   opts.limite : nombre de lignes avant « tout afficher » ; opts.centre : 3 communes de part et d'autre de la sélection */
function classement(conteneur, ind, annee, selection, opts = {}){
  /* des catégories ne se classent pas : leur répartition en tient lieu */
  if(estCategoriel(ind)){ conteneur.innerHTML = htmlRepartition(ind, annee, selection, opts.compact); return }
  const lignes = valeursCommunes(ind, annee).filter(x=>x[1] != null).sort((a, b)=>b[1] - a[1]);
  const absentes = CODES.length - lignes.length;
  if(!lignes.length){ conteneur.innerHTML = '<p class="muted petit">Aucune valeur communale.</p>'; return }
  /* valeurs négatives (flux de carbone) : l'axe part du minimum, les tiges partent de 0 */
  const min = Math.min(0, ...lignes.map(x=>x[1])), max = Math.max(0, ...lignes.map(x=>x[1])) || (min < 0 ? 0 : 1);
  const parSomme = IND[ind].agr === 'somme' || IND[ind].agr === 'distinct';
  const ref = parSomme ? mediane(lignes.map(x=>x[1])) : val(ind, NCPA, annee);
  const refLib = parSomme ? 'médiane des communes' : 'NCPA';
  let vues = lignes, debut = 0;
  if(opts.centre && selection){
    const i = lignes.findIndex(x=>x[0] === selection);
    debut = Math.max(0, Math.min(lignes.length - 7, (i < 0 ? 0 : i) - 3));
    vues = lignes.slice(debut, debut + 7);
  } else if(opts.limite && opts.limite < lignes.length) vues = lignes.slice(0, opts.limite);
  /* compact : dessiné à la largeur réelle du tiroir de la carte (348 px), texte à taille normale */
  const k0 = opts.compact;
  const W = k0 ? 348 : 520, G = k0 ? 156 : 150, Dr = k0 ? 54 : 56, L = W - G - Dr, pas = k0 ? 23 : 18, H = vues.length * pas + 8;
  const fs = k0 ? 12.5 : 11.5, fv = k0 ? 12 : 11, rc = k0 ? 5 : 4.5;
  const X = v=>G + (v - min) / (max - min || 1) * L, X0 = X(0);
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Classement des communes : ${esc(IND[ind].c)}">`;
  vues.forEach(([c, v], k)=>{
    const y = 10 + k * pas, sel = c === selection, st = statut(ind, c, annee);
    let lib = `${debut + k + 1}. ${D.communes[c]}`;
    if(k0 && lib.length > 22) lib = lib.slice(0, 21) + '…';
    svg += `<text x="${G - 8}" y="${y + 4}" text-anchor="end" font-size="${fs}" fill="${sel ? COUL_SEL : '#1B211F'}" ${sel ? 'font-weight="700"' : ''}><title>${esc(D.communes[c])}</title>${esc(lib)}</text>`
      + `<line x1="${X0.toFixed(1)}" x2="${X(v).toFixed(1)}" y1="${y}" y2="${y}" stroke="${sel ? '#9CC3CC' : '#CFD8B8'}" stroke-width="${k0 ? 2.5 : 2}"/>`
      + `<circle cx="${X(v).toFixed(1)}" cy="${y}" r="${rc}" fill="${sel ? COUL_SEL : '#6B8A4E'}"><title>${esc(D.communes[c])} : ${fmtU(ind, v)}</title></circle>`
      + `<text x="${((v < 0 ? X0 : X(v)) + 8).toFixed(1)}" y="${y + 4}" font-size="${fv}" fill="${sel ? COUL_SEL : '#5F6B6D'}" ${sel ? 'font-weight="700"' : ''}>${fmtInd(ind, v)}${st ? '*' : ''}</text>`;
  });
  if(min < 0) svg += `<line x1="${X0.toFixed(1)}" x2="${X0.toFixed(1)}" y1="2" y2="${H - 2}" stroke="#9AA3A4"/>`;
  if(ref != null) svg += `<line x1="${X(ref).toFixed(1)}" x2="${X(ref).toFixed(1)}" y1="2" y2="${H - 2}" stroke="#1B211F" stroke-opacity=".55" stroke-dasharray="3 3"/>`;
  svg += '</svg>';
  const tout = vues.length < lignes.length && !opts.centre
    ? `<button class="btn" type="button" data-tout style="margin-top:4px">Tout afficher (${lignes.length})</button>` : '';
  conteneur.innerHTML = `<p class="petit muted" style="margin:0 0 4px">Repère (tirets) : ${refLib}, ${fmtU(ind, ref)}.${absentes ? ` ${absentes} commune(s) sans valeur.` : ''}${opts.centre ? ` Rang ${debut + 1} à ${debut + vues.length} sur ${lignes.length}.` : ''}</p>`
    + svg + tout + noteStatuts(vues.map(([c])=>statut(ind, c, annee)));
  const b = conteneur.querySelector && conteneur.querySelector('[data-tout]');
  if(b) b.addEventListener('click', ()=>classement(conteneur, ind, annee, selection, {}));
}
