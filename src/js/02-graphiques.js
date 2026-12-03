/* ==========================================================================
   02. GRAPHIQUES — histogramme annuel et classement des communes, en SVG
   Une série, une couleur ; repères nommés directement ; infobulle au survol.
   ========================================================================== */
function infobulle(conteneur){
  let t = conteneur.querySelector && conteneur.querySelector('.infobulle');
  if(!t){ t = document.createElement('div'); t.className = 'infobulle'; conteneur.appendChild(t) }
  return {
    montre(x, y, html){ t.innerHTML = html; t.style.left = x + 'px'; t.style.top = y + 'px'; t.style.opacity = 1 },
    cache(){ t.style.opacity = 0 }
  };
}

/* points : [{x:année, y:valeur, s:statut}] ; refs : [{v, l, couleur, tiret}] */
function histogramme(conteneur, ind, points, refs = []){
  const W = 640, H = 230, g = {h:14, d:12, b:26, gauche:46};
  const ys = points.map(p=>p.y).filter(v=>v!=null);
  if(!ys.length){ conteneur.innerHTML = '<p class="muted petit">Pas de série disponible.</p>'; return }
  const max = Math.max(...ys, ...refs.map(r=>r.v)) * 1.08 || 1;
  const n = points.length, pas = (W - g.gauche - g.d) / n, larg = Math.max(4, pas - 6);
  const y = v => H - g.b - (v / max) * (H - g.h - g.b);
  const graduations = [0, .25, .5, .75, 1].map(f=>f * max);
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(IND[ind].l)} par année">`;
  svg += graduations.map(v=>`<line class="grille-l" x1="${g.gauche}" x2="${W-g.d}" y1="${y(v)}" y2="${y(v)}"/>`
    + `<g class="axe"><text x="${g.gauche-6}" y="${y(v)+4}" text-anchor="end">${fmt(v, max < 10 ? 1 : 0)}</text></g>`).join('');
  points.forEach((p, i)=>{
    const x = g.gauche + i * pas + (pas - larg) / 2;
    if(p.y != null){
      const h = Math.max(1, H - g.b - y(p.y)), r = Math.min(4, larg / 2, h);
      /* extrémité arrondie de 4 px, base posée sur l'axe */
      svg += `<path d="M${x},${H-g.b} v${-(h-r)} q0,${-r} ${r},${-r} h${larg-2*r} q${r},0 ${r},${r} v${h-r} z" fill="#6B8A4E"/>`;
    }
    svg += `<rect class="cible" data-i="${i}" x="${g.gauche + i*pas}" y="${g.h}" width="${pas}" height="${H-g.h-g.b}" fill="transparent"/>`;
    if(n <= 16 || i % 2 === 0) svg += `<g class="axe"><text x="${x + larg/2}" y="${H-g.b+15}" text-anchor="middle">${p.x}</text></g>`;
  });
  refs.forEach(r=>{
    svg += `<line x1="${g.gauche}" x2="${W-g.d}" y1="${y(r.v)}" y2="${y(r.v)}" stroke="${r.couleur}" stroke-width="1.5" ${r.tiret?'stroke-dasharray="5 4"':''}/>`;
  });
  svg += `<line x1="${g.gauche}" x2="${W-g.d}" y1="${H-g.b}" y2="${H-g.b}" stroke="#C9C4B8"/></svg>`;
  /* repères nommés sous le graphique : jamais de texte sur les barres */
  const legende = refs.length ? `<div class="legende">${refs.map(r=>`<span><span style="display:inline-block;width:24px;vertical-align:middle;margin-right:5px;border-top:2px ${r.tiret?'dashed':'solid'} ${r.couleur}"></span>${esc(r.l)} : <b style="color:#1B211F">${fmtU(ind, r.v)}</b></span>`).join('')}</div>` : '';
  conteneur.innerHTML = svg + legende;
  const tip = infobulle(conteneur);
  (conteneur.querySelectorAll('.cible') || []).forEach(c=>{
    c.addEventListener('mousemove', ()=>{
      const p = points[+c.dataset.i], box = c.getBoundingClientRect(), ref = conteneur.getBoundingClientRect();
      tip.montre(box.left - ref.left + box.width/2, Math.max(16, y(p.y ?? 0) * ref.width / W),
        `<b>${p.x}</b> · ${fmtU(ind, p.y)}${p.s ? ' (' + esc(p.s) + ')' : ''}`);
    });
    c.addEventListener('mouseleave', tip.cache);
  });
}

/* classement horizontal des 38 communes ; repère : NCPA pour les parts, médiane pour les volumes */
function classement(conteneur, ind, annee, selection){
  const lignes = valeursCommunes(ind, annee).filter(x=>x[1]!=null).sort((a,b)=>b[1]-a[1]);
  const absentes = CODES.length - lignes.length;
  if(!lignes.length){ conteneur.innerHTML = '<p class="muted petit">Aucune valeur communale.</p>'; return }
  const max = Math.max(...lignes.map(x=>x[1])) || 1;
  const parSomme = IND[ind].agr === 'somme' || IND[ind].agr === 'distinct';
  const ref = parSomme ? mediane(lignes.map(x=>x[1])) : val(ind, NCPA, annee);
  const refLib = parSomme ? 'médiane des communes' : 'NCPA';
  let h = `<p class="petit muted" style="margin:0 0 6px">Repère (trait vertical) : ${refLib}, ${fmtU(ind, ref)}.${absentes ? ` ${absentes} commune(s) sans valeur.` : ''}</p><div class="rang">`;
  lignes.forEach(([c, v])=>{
    const st = statut(ind, c, annee);
    h += `<span class="nom${c===selection?' sel':''}" title="${esc(D.communes[c])}">${esc(D.communes[c])}</span>`
      + `<span class="ligne-ref" style="height:12px"><span class="barre" style="display:block;width:${(v/max*100).toFixed(1)}%;${c===selection?'background:#B91E27':''}"></span>`
      + (ref != null ? `<span style="position:absolute;left:${(ref/max*100).toFixed(1)}%;top:-2px;bottom:-2px;width:2px;background:#1B211F;opacity:.55"></span>` : '')
      + `</span><span class="v">${fmtInd(ind, v)}${st ? '*' : ''}</span>`;
  });
  conteneur.innerHTML = h + '</div>' + (lignes.some(([c])=>statut(ind, c, annee)) ? '<p class="petit muted">* valeur partielle (secret statistique).</p>' : '');
}
