/* ==========================================================================
   02c. CLIMAT FUTUR : projections de Météo-France pour NCPA (Climadiag Commune)
   D.climatFutur = {indicateur: [[horizon, médiane, bas, haut], …]} (data/processed/climat_futur.csv), référence d'abord.
   À part des indicateurs : ce ne sont pas des observations. Un petit graphique par indicateur, chacun à son échelle :
   point = médiane, barre = fourchette ; pas de courbe entre les horizons, dont les écarts de temps diffèrent.
   ========================================================================== */
const CLIMAT_FUTUR = [
  {id: 'temperature_ete', l: 'Température moyenne en été', def: 'de l\'air, jour et nuit', u: '°C', d: 1},
  {id: 'nuits_chaudes', l: 'Nuits chaudes par an', def: 'jamais sous 20 °C', u: 'nuits', d: 0},
  {id: 'jours_tres_chauds', l: 'Jours très chauds par an', def: '35 °C ou plus', u: 'jours', d: 0},
  {id: 'jours_gel_projetes', l: 'Jours de gel par an', def: 'minimale sous 0 °C', u: 'jours', d: 0},
  {id: 'jours_sol_sec_ete', l: 'Jours de sol sec en été', def: 'sur les trois mois d\'été', u: 'jours', d: 0},
].filter(i=>(D.climatFutur || {})[i.id]);
const COUL_FUTUR = {point: '#A9501C', barre: '#EBCB9B', reference: '#5F6B6D'};
const futurDe = id=>D.climatFutur[id].map(([h, v, bas, haut])=>({h, v, bas, haut}));
const uniteFutur = (i, v)=>i.u === '°C' ? ' °C' : ' ' + (Math.abs(v) < 2 ? i.u.replace(/s$/, '') : i.u);
const fourchette = (i, p)=>`${fmt(p.bas, i.d)} à ${fmt(p.haut, i.d)}`;

/* échelle : les nombres de jours partent de 0 ; une température n'a pas de zéro utile, elle est cadrée sur ses valeurs */
function echelleFutur(i, P){
  const vs = P.flatMap(p=>[p.v, p.bas, p.haut]).filter(v=>v != null), haut = Math.max(...vs);
  if(i.u === '°C') return [Math.floor(Math.min(...vs)) - 1, Math.ceil(haut)];
  const pas = [1, 2, 5, 10, 20, 50].find(x=>haut <= 5 * x) || 100;
  return [0, Math.ceil(haut / pas) * pas];
}
function svgFutur(i){
  const P = futurDe(i.id), W = 240, H = 176, g = {h: 16, d: 14, b: 24, gauche: 26}, [min, max] = echelleFutur(i, P);
  const y = v=>H - g.b - (v - min) / (max - min) * (H - g.h - g.b), larg = (W - g.gauche - g.d) / P.length, n = v=>v.toFixed(1);
  const grille = [min, (min + max) / 2, max].map(v=>`<line class="grille-l" x1="${g.gauche}" x2="${W - 2}" y1="${n(y(v))}" y2="${n(y(v))}"/>`
    + `<g class="axe"><text x="${g.gauche - 5}" y="${n(y(v) + 4)}" text-anchor="end">${fmt(v, Number.isInteger(v) ? 0 : 1)}</text></g>`).join('');
  const reference = `<line x1="${g.gauche}" x2="${W - 2}" y1="${n(y(P[0].v))}" y2="${n(y(P[0].v))}" stroke="${COUL_FUTUR.reference}" stroke-dasharray="3 3" stroke-opacity=".7"/>`;
  const points = P.map((p, k)=>{
    const x = g.gauche + larg * (k + .5) - 4, ref = p.bas == null;
    const info = `<b>${ref ? p.h : 'Vers ' + p.h}</b> : ${fmt(p.v, i.d)}${uniteFutur(i, p.v)}<br>${ref ? 'climat récent' : 'de ' + fourchette(i, p)}`;
    return (ref ? '' : `<rect x="${n(x - 5)}" y="${n(y(p.haut))}" width="10" height="${n(Math.max(2, y(p.bas) - y(p.haut)))}" rx="4" fill="${COUL_FUTUR.barre}"/>`)
      + `<circle cx="${n(x)}" cy="${n(y(p.v))}" r="5" fill="${ref ? COUL_FUTUR.reference : COUL_FUTUR.point}" stroke="#fff" stroke-width="2"/>`
      + `<text class="valeur" x="${n(x + 9)}" y="${n(y(p.v) + 4)}">${fmt(p.v, i.d)}</text>`
      + `<g class="axe"><text x="${n(x)}" y="${H - 7}" text-anchor="middle">${p.h}</text></g>`
      + `<rect x="${n(g.gauche + larg * k)}" y="0" width="${n(larg)}" height="${H}" fill="transparent" data-info="${esc(info)}" data-y="${n(y(ref ? p.v : p.haut))}"/>`;
  }).join('');
  const resume = P.map(p=>`${p.h} : ${fmt(p.v, i.d)}`).join(', ');
  return `<svg class="futur" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`${i.l}, ${resume}`)}">${grille}${reference}${points}</svg>`;
}
function climatFutur(conteneur){
  conteneur.innerHTML = `<div class="legende"><span><i style="width:10px;height:10px;background:${COUL_FUTUR.reference};border-radius:50%"></i>climat récent (${futurDe(CLIMAT_FUTUR[0].id)[0].h})</span>`
    + `<span><i style="width:10px;height:10px;background:${COUL_FUTUR.point};border-radius:50%"></i>projection médiane</span>`
    + `<span><i style="background:${COUL_FUTUR.barre}"></i>fourchette basse à haute</span></div>`
    + `<div class="futur-grille">${CLIMAT_FUTUR.map(i=>`<div class="futur-case"><b>${esc(i.l)}</b><span class="petit muted">${esc(i.def)}${i.u === '°C' ? ', en °C' : ''}</span>`
      + `<div class="graph">${svgFutur(i)}</div></div>`).join('')}</div>`;
}
function tableFutur(){
  const hs = futurDe(CLIMAT_FUTUR[0].id).map(p=>p.h);
  return `<table><thead><tr><th>Médiane (fourchette)</th>${hs.map(h=>`<th class="n">${h}</th>`).join('')}</tr></thead><tbody>`
    + CLIMAT_FUTUR.map(i=>`<tr><td>${esc(i.l)}${i.u === '°C' ? ' (°C)' : ''}</td>${futurDe(i.id).map(p=>
      `<td class="n"><b>${fmt(p.v, i.d)}</b>${p.bas == null ? '' : ` <span class="muted">(${fourchette(i, p)})</span>`}</td>`).join('')}</tr>`).join('') + '</tbody></table>';
}
/* constat en titre, tiré des données : écart de température en été entre la référence et le dernier horizon */
function titreFutur(){
  const t = CLIMAT_FUTUR.some(i=>i.id === 'temperature_ete') ? futurDe('temperature_ete') : [], e = t.length ? t.at(-1).v - t[0].v : 0;
  return e > 0 ? `Climat futur : des étés plus chauds de ${fmt(e, 1)} °C vers ${t.at(-1).h}` : 'Climat futur';
}
const NOTE_FUTUR = 'Projections de Météo-France (Climadiag Commune), pas des observations. Elles suivent la trajectoire nationale de réchauffement : '
  + 'France à +2 °C vers 2030, +2,7 °C vers 2050 et +4 °C vers 2100, par rapport à l\'ère préindustrielle. Chaque graphique a sa propre échelle. '
  + 'À ne pas mettre bout à bout avec les températures observées de l\'observatoire, mesurées à Caen-Carpiquet et comparées à 1961-1990.';
