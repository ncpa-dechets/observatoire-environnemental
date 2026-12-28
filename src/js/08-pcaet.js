/* ==========================================================================
   08. SUIVI DU PCAET : trajectoires des objectifs chiffrés, actions par axe (fiches du cahier 4),
   disponibilité des données, indicateurs p. 92, état de départ
   ========================================================================== */
const FPC = {axe:'', dispo:'', filtre:'', av:''};
const etatAv = a=>a.av ? a.av.s : 'à renseigner';
/* tant qu'aucun service n'a saisi d'avancement, la page n'en parle pas : ni étiquette, ni barre, ni filtre */
const avancementSaisi = ()=>D.actions.some(a=>a.av);

/* trois volets, chacun son adresse : #pcaet (trajectoires), #pcaet/actions, #pcaet/indicateurs */
const VOLETS_PCAET = ['trajectoires', 'actions', 'indicateurs'];
function choisirVolet(arg){
  const v = VOLETS_PCAET.includes(arg) ? arg : VOLETS_PCAET[0];
  VOLETS_PCAET.forEach(x=>{ $('pcaet-v-' + x).hidden = x !== v });
  document.querySelectorAll('#pcaet-choix button').forEach(b=>b.setAttribute('aria-pressed', String(b.dataset.volet === v)));
}

function lienIndicateur(i){
  if(!IND[i]) return '';
  const a = derniere(i);
  return `<a class="lien-ind" href="${esc(adresse('indicateurs', '', {ind: i}))}" data-ind="${i}" title="${esc(IND[i].l)} : voir le détail">${esc(IND[i].c)} : <b>${fmtU(i, val(i, NCPA, a))}</b> <span class="muted">${a}</span></a>`;
}

function barreDispo(liste){
  const n = liste.length || 1;
  const parts = ['O','P','D','I'].map(k=>[k, liste.filter(x=>x.dispo === k).length]).filter(x=>x[1]);
  return `<div class="empile" role="img" aria-label="Répartition par disponibilité">${parts.map(([k, v])=>
      `<div class="dispo-${k}" style="flex:${v};${k === 'P' ? 'color:#222' : ''}" title="${LIB_DISPO[k]} : ${v}">${v}</div>`).join('')}</div>
    <div class="legende">${parts.map(([k, v])=>`<span><i class="dispo-${k}"></i><b style="color:#1B211F">${k}</b> · ${LIB_DISPO[k]} : ${v} (${fmt(v / n * 100)} %)</span>`).join('')}</div>`;
}

/* Avancement des actions : états validés dans le classeur de suivi ; « à renseigner » sinon */
function barreAvancement(liste, legende = true){
  const n = liste.length || 1;
  const parts = Object.keys(LIB_AV).map(k=>[k, liste.filter(a=>etatAv(a) === k).length]).filter(x=>x[1]);
  return `<div class="empile${legende ? '' : ' mini'}" role="img" aria-label="Répartition par avancement">${parts.map(([k, v])=>
      `<div class="av-${LIB_AV[k]}" style="flex:${v}" title="${esc(k)} : ${v}">${legende ? v : ''}</div>`).join('')}</div>`
    + (legende ? `<div class="legende">${parts.map(([k, v])=>`<span><i class="av-${LIB_AV[k]}"></i>${esc(k)} : ${v} (${fmt(v / n * 100)} %)</span>`).join('')}</div>` : '');
}

/* Porteur de l'action : la Communauté de communes (en rouge dans le cahier 4) ou les communes et autres acteurs */
const porteNCPA = a=>/Normandie Cabourg|Communauté de communes|^NCPA/i.test(a.mo || '');

/* ---------- Trajectoires : séries de l'observatoire face aux objectifs chiffrés ----------
   Les inventaires ont été révisés depuis la stratégie (l'ammoniac de 2014 a été divisé par deux, par exemple) :
   l'objectif est appliqué en pourcentage à la valeur actuelle de l'année de référence, comme on le fait quand un
   inventaire change de méthode. Les valeurs publiées sont rappelées à côté. Entre l'année de référence et 2030, la
   trajectoire est tracée en ligne droite : c'est un repère de lecture, le PCAET ne fixe pas d'étapes. */
const PLANCHER = new Set(['prod_enr_orecan_mwh']);          /* objectif à atteindre ; les autres sont des plafonds */

function trajectoire(ind){
  const C = D.cibles.filter(c=>c.ind === ind).sort((x, y)=>x.a - y.a);
  const c0 = C[0], obs = annees(ind).map(a=>[+a, val(ind, NCPA, a)]).filter(p=>p[1] != null);
  const ref = val(ind, NCPA, c0.a0);
  if(!obs.length || ref == null) return null;
  const pts = [[c0.a0, ref], ...C.map(c=>[c.a, ref * (1 + c.evol / 100)])];
  const [aFin, vFin] = obs[obs.length - 1];
  /* repère sur la droite entre la référence et le premier objectif, à la dernière année connue */
  const c1 = C[0], attendu = ref * (1 + c1.evol / 100 * Math.min(1, (aFin - c0.a0) / (c1.a - c0.a0)));
  const plancher = PLANCHER.has(ind), ok = plancher ? vFin >= attendu : vFin <= attendu;
  return {C, obs, ref, pts, aFin, vFin, attendu, ok, plancher, evolObs: (vFin / ref - 1) * 100};
}

/* valeur de la trajectoire visée à l'année a (ligne brisée entre la référence et les objectifs), null avant la référence */
function surTrajectoire(t, a){
  if(a < t.pts[0][0]) return null;
  for(let i = 1; i < t.pts.length; i++){
    const [a0, v0] = t.pts[i - 1], [a1, v1] = t.pts[i];
    if(a <= a1) return v0 + (v1 - v0) * (a - a0) / (a1 - a0);
  }
  return t.pts[t.pts.length - 1][1];
}

/* Graphique d'une trajectoire : série constatée (aire et trait bleu-vert), trajectoire visée (tirets noirs, objectifs
   cerclés et chiffrés), écart à la dernière année connue (segment vert ou rouge entre la valeur et le repère).
   Au survol (souris, doigt ou flèches du clavier), un curseur suit les années et l'infobulle donne constaté, visé et écart. */
let NB_TRAJ = 0;                     /* le même graphique peut être sur deux pages : un dégradé par dessin */
function graphiqueTrajectoire(conteneur, ind, t){
  const W = 560, H = 236, g = {h:22, d:18, b:26, gauche:40};
  const xMin = Math.min(t.obs[0][0], t.C[0].a0), xMax = Math.max(...t.C.map(c=>c.a));
  const brut = Math.max(...t.obs.map(p=>p[1]), ...t.pts.map(p=>p[1]));
  const e = echelleAxe(IND[ind].u, brut);
  /* graduations rondes : pas de 1, 2 ou 5 × 10^n, environ quatre intervalles */
  const p10 = 10 ** Math.floor(Math.log10(brut / e.div / 4)), pas = [1, 2, 5, 10].map(k=>k * p10).find(k=>brut / e.div / k <= 4.5);
  const max = Math.ceil(brut / e.div / pas) * pas, grad = Array.from({length: Math.round(max / pas) + 1}, (_, i)=>i * pas);
  const x = a=>g.gauche + (a - xMin) / (xMax - xMin) * (W - g.gauche - g.d);
  const y = v=>H - g.b - v / e.div / max * (H - g.h - g.b);
  const dec = pas < 1 ? 1 : 0, dv = max < 100 ? 1 : 0;
  const nb = v=>fmt(v / e.div, dv), f = v=>nb(v) + ' ' + e.u;
  const P = pts=>pts.map(([a, v])=>`${x(a).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
  const BLEU = '#2A6F7F', VISEE = '#1B211F', ROUGE = '#B91E27', VERT = '#4F7A35', id = `tr-${ind.replace(/\W/g, '')}-${++NB_TRAJ}`;
  const y0 = y(0), [aF, vF] = [t.aFin, t.vFin];

  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(IND[ind].l)} : série constatée et trajectoire visée par le PCAET">
    <defs><linearGradient id="${id}" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="${BLEU}" stop-opacity=".22"/><stop offset="1" stop-color="${BLEU}" stop-opacity="0"/></linearGradient></defs>`;
  /* années à venir : fond légèrement teinté */
  s += `<rect x="${x(aF).toFixed(1)}" y="${g.h - 6}" width="${(W - g.d - x(aF)).toFixed(1)}" height="${(y0 - g.h + 6).toFixed(1)}" fill="#F7F5F0" rx="4"/>`
    + `<text class="traj-note" x="${(W - g.d - 4).toFixed(1)}" y="${g.h + 5}" text-anchor="end">années à venir</text>`;
  s += grad.map(v=>`<line class="grille-l" x1="${g.gauche}" x2="${W - g.d}" y1="${y(v * e.div).toFixed(1)}" y2="${y(v * e.div).toFixed(1)}"${v ? ' stroke-dasharray="2 3"' : ''}/>`
    + `<g class="axe"><text x="${g.gauche - 7}" y="${(y(v * e.div) + 3.5).toFixed(1)}" text-anchor="end">${fmt(v, dec)}</text></g>`).join('');
  s += `<g class="axe"><text x="${g.gauche - 7}" y="${g.h - 11}" text-anchor="start" style="font-weight:600">${esc(e.u)}</text></g>`;
  s += `<line x1="${g.gauche}" x2="${W - g.d}" y1="${y0}" y2="${y0}" stroke="#C9C4B8"/>`;
  for(let a = Math.ceil(xMin / 10) * 10; a <= xMax; a += 10)
    s += `<line x1="${x(a)}" x2="${x(a)}" y1="${y0}" y2="${y0 + 4}" stroke="#C9C4B8"/><g class="axe"><text x="${x(a)}" y="${H - g.b + 17}" text-anchor="middle">${a}</text></g>`;

  /* série constatée : aire dégradée sous le trait */
  s += `<polygon points="${x(t.obs[0][0]).toFixed(1)},${y0} ${P(t.obs)} ${x(aF).toFixed(1)},${y0}" fill="url(#${id})"/>`;
  /* trajectoire visée */
  s += `<polyline points="${P(t.pts)}" fill="none" stroke="${VISEE}" stroke-width="1.6" stroke-dasharray="6 4" stroke-linecap="round" opacity=".85"/>`;
  /* écart à la dernière année connue */
  const coulEcart = t.ok ? VERT : ROUGE;
  s += `<line x1="${x(aF)}" x2="${x(aF)}" y1="${y(vF).toFixed(1)}" y2="${y(t.attendu).toFixed(1)}" stroke="${coulEcart}" stroke-width="3" stroke-linecap="round" opacity=".45"/>`
    + `<path d="M${x(aF)},${(y(t.attendu) - 4).toFixed(1)}l4,4l-4,4l-4,-4z" fill="#fff" stroke="${VISEE}" stroke-width="1.5"/>`;
  s += `<polyline points="${P(t.obs)}" fill="none" stroke="${BLEU}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>`;
  s += t.obs.slice(0, -1).map(([a, v])=>`<circle cx="${x(a).toFixed(1)}" cy="${y(v).toFixed(1)}" r="2.4" fill="${BLEU}" stroke="#fff" stroke-width="1"/>`).join('');
  /* dernière valeur : point appuyé, chiffre du côté opposé à la trajectoire */
  const dessus = vF >= t.attendu;
  s += `<circle cx="${x(aF)}" cy="${y(vF).toFixed(1)}" r="4.5" fill="${BLEU}" stroke="#fff" stroke-width="2"/>`
    + `<text class="traj-val" x="${x(aF)}" y="${(y(vF) + (dessus ? -10 : 19)).toFixed(1)}" text-anchor="middle" fill="${BLEU}">${nb(vF)}</text>`;
  /* objectifs : anneau et valeur, posée du côté libre de la ligne (au-dessus si elle monte, en dessous si elle descend) */
  t.pts.slice(1).forEach(([a, v], i)=>{
    const monte = v >= t.pts[i][1], dernier = i === t.pts.length - 2;
    s += `<circle cx="${x(a).toFixed(1)}" cy="${y(v).toFixed(1)}" r="5.5" fill="#fff" stroke="${VISEE}" stroke-width="2.2"/>`
      + `<text class="traj-val" x="${(x(a) + (dernier ? 6 : 0)).toFixed(1)}" y="${(y(v) + (monte ? -11 : 20)).toFixed(1)}" text-anchor="${dernier ? 'end' : 'middle'}" fill="${VISEE}">${nb(v)}</text>`;
  });
  /* curseur de survol */
  s += `<g class="traj-curseur" style="opacity:0"><line y1="${g.h - 6}" y2="${y0}" stroke="#1B211F" stroke-opacity=".35" stroke-dasharray="2 2"/>
    <circle class="c-obs" r="5" fill="${BLEU}" stroke="#fff" stroke-width="2"/><circle class="c-vise" r="4.5" fill="#fff" stroke="${VISEE}" stroke-width="2"/></g>`;
  s += `<rect class="traj-zone" x="${g.gauche}" y="0" width="${W - g.gauche - g.d}" height="${y0}" fill="transparent"/></svg>`;

  conteneur.innerHTML = s;
  conteneur.tabIndex = 0;
  const svg = conteneur.querySelector('svg'), cur = svg.querySelector('.traj-curseur'), tip = infobulle(conteneur);
  const obs = new Map(t.obs);
  /* années lisibles : celles des inventaires, puis chaque année à venir jusqu'au dernier objectif */
  const ANS = [...t.obs.map(p=>p[0])];
  for(let a = aF + 1; a <= xMax; a++) ANS.push(a);
  const proche = a=>ANS.reduce((m, b)=>Math.abs(b - a) < Math.abs(m - a) ? b : m, ANS[0]);
  const signe = v=>(v > 0 ? '+' : v < 0 ? '−' : '') + fmt(Math.abs(v) / e.div, dv);
  let an = null;
  const montre = a=>{
    an = a = proche(a);
    const vo = obs.get(a), vv = surTrajectoire(t, a), cible = t.C.find(c=>c.a === a);
    const X = x(a), lignes = [];
    if(vo != null) lignes.push(`<i style="background:${BLEU}"></i>Constaté : <b>${f(vo)}</b>`);
    if(vv != null) lignes.push(`<i class="tirets"></i>${cible ? 'Objectif' : 'Trajectoire'} : <b>${f(vv)}</b>${cible ? ` <span class="gris">(${cible.evol > 0 ? '+' : ''}${fmt(cible.evol, cible.evol % 1 ? 1 : 0)} % / ${cible.a0})</span>` : ''}`);
    if(vo != null && vv != null && a > t.pts[0][0]){
      const d = vo - vv, ok = t.plancher ? d >= 0 : d <= 0;
      lignes.push(`<span style="color:${ok ? '#A9D18E' : '#F2A3A7'}">Écart : <b>${signe(d)} ${esc(e.u)}</b> (${d > 0 ? '+' : ''}${fmt(d / vv * 100, 1)} %)</span>`);
    }
    if(a > aF && vo == null && !cible) lignes.push('<span class="gris">repère en ligne droite, le PCAET ne fixe pas d\'étape</span>');
    cur.style.opacity = 1;
    cur.querySelector('line').setAttribute('x1', X); cur.querySelector('line').setAttribute('x2', X);
    const co = cur.querySelector('.c-obs'), cv = cur.querySelector('.c-vise');
    co.style.display = vo != null ? '' : 'none'; co.setAttribute('cx', X); co.setAttribute('cy', y(vo ?? 0));
    cv.style.display = vv != null ? '' : 'none'; cv.setAttribute('cx', X); cv.setAttribute('cy', y(vv ?? 0));
    const k = svg.getBoundingClientRect().width / W, haut = Math.min(...[vo, vv].filter(v=>v != null).map(y), y0);
    tip.montre(X * k, haut * k - 8, `<b>${a}</b><br>${lignes.join('<br>')}`);
    /* l'infobulle reste dans la carte */
    const b = conteneur.querySelector('.infobulle'), l = b.offsetWidth / 2, lc = conteneur.clientWidth;
    b.style.left = Math.max(l, Math.min(lc - l, X * k)) + 'px';
  };
  const cache = ()=>{ cur.style.opacity = 0; tip.cache(); an = null };
  svg.querySelector('.traj-zone').addEventListener('pointermove', ev=>{
    const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) * W / r.width;
    montre(xMin + (px - g.gauche) / (W - g.gauche - g.d) * (xMax - xMin));
  });
  svg.querySelector('.traj-zone').addEventListener('pointerleave', cache);
  conteneur.addEventListener('blur', cache);
  conteneur.addEventListener('keydown', ev=>{
    const pas = {ArrowLeft: -1, ArrowRight: 1, Home: -1e4, End: 1e4}[ev.key];
    if(pas == null) return;
    ev.preventDefault();
    const i = an == null ? ANS.indexOf(aF) : Math.max(0, Math.min(ANS.length - 1, ANS.indexOf(an) + pas));
    montre(ANS[i]);
  });
}

function cartesTrajectoires(){
  const inds = [...new Set(D.cibles.map(c=>c.ind))].filter(i=>IND[i]);
  const GROUPES = {energie:'Énergie', ges:'Gaz à effet de serre', air:'Polluants atmosphériques'};
  return inds.map(ind=>{
    const t = trajectoire(ind);
    if(!t) return '';
    const c0 = t.C[0], u = IND[ind].u, e = echelleAxe(u, t.ref), f = v=>fmt(v / e.div, v / e.div < 100 ? 1 : 0) + ' ' + e.u;
    const signe = v=>(v > 0 ? '+' : '') + fmt(v, Math.abs(v) < 10 && v % 1 ? 1 : 0) + ' %';
    const revisee = c0.version.startsWith('révisée');
    const etat = t.ok ? ['ok', 'Sur la trajectoire'] : ['ecart', t.plancher ? 'En dessous de la trajectoire' : 'Au-dessus de la trajectoire'];
    const objectifs = t.C.map(c=>`<li><b>${c.a}</b> : ${signe(c.evol)} par rapport à ${c.a0}, soit ${f(t.ref * (1 + c.evol / 100))} rapporté à la série
      <span class="muted">(publié : ${fmt(c.v, c.v % 1 ? 1 : 0)} ${esc(c.u)}${c.rem ? '. ' + esc(c.rem) : ''})</span></li>`).join('');
    return `<div class="carte-bloc trajectoire">
      <div class="eyebrow">${GROUPES[c0.g] || ''}</div>
      <h3>${esc(c0.l)} <span class="etat-traj etat-${etat[0]}">${etat[1]}</span></h3>
      <div class="traj-chiffres">
        <div><span>Constaté en ${t.aFin}</span><b style="color:#2A6F7F">${f(t.vFin)}</b><small>${signe(t.evolObs)} depuis ${c0.a0}</small></div>
        <div><span>Repère ${t.aFin}</span><b>${f(t.attendu)}</b><small>ligne droite vers ${t.C[0].a}</small></div>
        <div><span>Écart au repère</span><b class="etat-${etat[0]}-txt">${t.vFin - t.attendu > 0 ? '+' : ''}${f(t.vFin - t.attendu)}</b><small>${signe((t.vFin / t.attendu - 1) * 100)}</small></div>
      </div>
      <div class="graph traj-graph" data-traj="${ind}"></div>
      <div class="legende traj-legende">
        <span><svg width="26" height="10" aria-hidden="true"><line x1="1" x2="25" y1="5" y2="5" stroke="#2A6F7F" stroke-width="2.4" stroke-linecap="round"/><circle cx="13" cy="5" r="2.6" fill="#2A6F7F"/></svg>${esc(IND[ind].c)} (observatoire)</span>
        <span><svg width="26" height="12" aria-hidden="true"><line x1="1" x2="25" y1="6" y2="6" stroke="#1B211F" stroke-width="1.6" stroke-dasharray="5 3"/><circle cx="13" cy="6" r="4" fill="#fff" stroke="#1B211F" stroke-width="2"/></svg>Trajectoire et objectifs</span>
        <span><svg width="12" height="16" aria-hidden="true"><line x1="6" x2="6" y1="2" y2="14" stroke="${t.ok ? '#4F7A35' : '#B91E27'}" stroke-width="3" stroke-linecap="round" opacity=".45"/></svg>Écart au repère</span></div>
      <ul class="petit objectifs">${objectifs}</ul>
      <p class="petit muted">Départ : ${c0.v0 != null ? `${fmt(c0.v0, c0.v0 % 1 ? 1 : 0)} ${esc(c0.u)} en ${c0.a0} dans le PCAET, ` : ''}${f(t.ref)} dans la série actuelle.
        Objectif ${revisee ? '<b>révisé en 2023, provisoire jusqu\'à l\'approbation</b>' : 'de 2019, non révisé dans la note de 2025'}. ${esc(c0.src)}.</p>
    </div>`;
  }).join('');
}

RENDU.pcaet = function(arg){
  choisirVolet(arg);
  const A = D.actions;
  const avecInd = A.filter(a=>a.ind.some(i=>IND[i]));
  const traj = [...new Set(D.cibles.map(c=>c.ind))].map(trajectoire).filter(Boolean);
  $('pcaet-tuiles').innerHTML = [
    ['Fiches actions', A.length, `cahier 4, projet de juin 2025 (123 actions en comptant les déclinaisons communales)`],
    ['Actions-phares', A.filter(a=>a.phare).length, `${A.filter(porteNCPA).length} actions portées par NCPA, ${A.length - A.filter(porteNCPA).length} par les communes ou d'autres acteurs`],
    ["Actions déjà suivies par l'observatoire", avecInd.length, 'au moins un indicateur calculé'],
  ].map(([l, v, m])=>`<div class="tuile" style="cursor:default"><span class="lib">${l}</span><span class="val">${v}</span><span class="meta">${m}</span></div>`).join('');

  const tenus = traj.filter(t=>t.ok).length;
  $('pcaet-bilan').innerHTML = `<b>${tenus} objectif${tenus > 1 ? 's' : ''} sur ${traj.length}</b> ${tenus > 1 ? 'sont' : 'est'} sur la trajectoire, à la dernière année connue (énergie, gaz à effet de serre, air).`;
  $('pcaet-cibles').innerHTML = cartesTrajectoires();
  $('pcaet-cibles').querySelectorAll('[data-traj]').forEach(el=>graphiqueTrajectoire(el, el.dataset.traj, trajectoire(el.dataset.traj)));

  $('pcaet-dispo').innerHTML = `<h3 style="margin-top:0">Actions (${A.length})</h3>${barreDispo(A)}
    ${avancementSaisi() ? `<h3>Avancement des actions</h3>${barreAvancement(A)}` : ''}`;
  $('pcaet-dispo92').innerHTML = barreDispo(D.p92);
  $('pc-av-champ').hidden = !avancementSaisi();

  const axes = [...new Map(A.map(a=>[a.axe, a.axe_l])).entries()];
  const sel = $('pc-axe');
  if(!sel.options.length){
    sel.innerHTML = '<option value="">Tous</option>' + axes.map(([n, l])=>`<option value="${n}">Axe ${n} · ${esc(l)}</option>`).join('');
    const maj = (k, v)=>{ FPC[k] = v; listeActions() };
    sel.addEventListener('change', e=>maj('axe', e.target.value));
    $('pc-dispo').addEventListener('change', e=>maj('dispo', e.target.value));
    $('pc-filtre').addEventListener('change', e=>maj('filtre', e.target.value));
    $('pc-av').addEventListener('change', e=>maj('av', e.target.value));
  }
  listeActions();

  $('pcaet-p92').innerHTML = `<table><thead><tr><th>Indicateur</th><th>Unité</th><th>Composantes concernées</th><th>Source possible</th><th>Disponibilité</th><th>Dans l'observatoire</th></tr></thead><tbody>`
    + D.p92.map(p=>`<tr><td>${esc(p.l)}</td><td class="petit">${esc(p.u)}</td><td class="petit">${p.comp.map(esc).join(', ') || '<span class="muted">n.d.</span>'}</td><td class="petit">${esc(p.src)}</td><td><span class="tag dispo-${p.dispo}">${p.dispo}</span> <span class="petit muted">${LIB_DISPO[p.dispo]}</span></td>
      <td class="petit">${p.ind.some(i=>IND[i]) ? p.ind.filter(i=>IND[i]).map(lienIndicateur).join('') + '<br>' : ''}<span class="muted">${esc(p.rem)}</span></td></tr>`).join('')
    + '</tbody></table>';
  etatDepart();
};

/* État de départ chiffré par l'EES (ORECAN 2014, ALDO) : repères, pas des points des séries de l'observatoire */
function etatDepart(){
  const ligne = e=>{
    const ok = e.ind && IND[e.ind];
    const meme = ok ? val(e.ind, NCPA, +e.a) : null;
    const obs = !ok ? '<span class="muted">pas encore suivi</span>'
      : (meme != null ? `${e.a} : <b>${fmtU(e.ind, meme)}</b><br>` : '') + lienIndicateur(e.ind);
    return `<tr><td>${esc(e.l)}<br><span class="petit muted">${esc(e.rem)}</span></td>
      <td style="white-space:nowrap"><b>${fmt(e.v, e.v % 1 ? 1 : 0)}</b> ${esc(e.u)} <span class="muted">${e.a}</span></td>
      <td class="petit">${esc(e.src)}, p. ${esc(e.p)}</td><td class="petit">${obs}</td></tr>`;
  };
  $('pcaet-etat0').innerHTML = `<table><thead><tr><th>Grandeur</th><th>Valeur de l'EES</th><th>Source (page du PDF)</th><th>Dans l'observatoire</th></tr></thead><tbody>`
    + D.etat0.map(ligne).join('') + '</tbody></table>';
}

/* Contenu de la fiche du cahier 4, replié sous l'action */
function detailFiche(a){
  if(!a.titre) return '';
  const champ = (l, v)=>v ? `<dt>${l}</dt><dd>${v}</dd>` : '';
  const liste = x=>x.length ? `<ul>${x.map(i=>`<li>${esc(i)}</li>`).join('')}</ul>` : '';
  return `<details class="fiche"><summary>Fiche du cahier 4 (p. ${a.page})</summary><dl>
    ${champ('Intitulé', esc(a.titre))}
    ${champ('Porteur', esc(a.mo))}${champ('Partenaires', esc(a.part))}${champ('Coût prévisionnel', esc(a.cout))}
    ${champ('Échéance', esc(a.ech))}${champ('Cibles', esc(a.cib))}${champ('Secteurs', esc(a.sect.join(', ')))}
    ${champ('Indicateurs de suivi prévus', liste(a.suivi))}${champ('Impact climat, air, énergie', esc(a.imp.join(', ')))}
    ${champ('Autres bénéfices', esc(a.benef))}${champ('Descriptif', esc(a.desc))}</dl></details>`;
}

function listeActions(){
  const avance = avancementSaisi();
  const A = D.actions.filter(a=>(!FPC.axe || a.axe === +FPC.axe) && (!FPC.dispo || a.dispo === FPC.dispo)
    && (FPC.filtre !== 'phare' || a.phare) && (FPC.filtre !== 'ind' || a.ind.some(i=>IND[i]))
    && (FPC.filtre !== 'ncpa' || porteNCPA(a)) && (FPC.filtre !== 'autres' || !porteNCPA(a))
    && (FPC.filtre !== 'vig' || a.vig) && (!FPC.av || etatAv(a) === FPC.av));
  $('pc-compte').textContent = `${A.length} action${A.length > 1 ? 's' : ''}`;
  const axes = [...new Map(A.map(a=>[a.axe, a.axe_l])).entries()];
  $('pcaet-axes').innerHTML = axes.map(([n, l])=>{
    let obj = null;
    return `<div class="carte-bloc axe-bloc"><div class="eyebrow">Axe ${n}</div><h2>${esc(l)}</h2>${avance ? barreAvancement(D.actions.filter(a=>a.axe === n), false) : ''}`
    + A.filter(a=>a.axe === n).map(a=>{
        const titreObj = a.obj && a.obj !== obj ? `<div class="obj-op">${esc(a.obj)}</div>` : '';
        obj = a.obj;
        return `${titreObj}<div class="action">
        <span class="code"><b>${a.code}</b>${a.phare ? ' <span class="phare" title="Action-phare">★</span>' : ''}</span>
        <span>${esc(a.l)}<br><span class="petit muted">${esc(a.mo || '')}${a.ech ? ' · ' + esc(a.ech) : ''}</span></span>
        <span style="text-align:right"><span class="tag dispo-${a.dispo}" title="${LIB_DISPO[a.dispo]}">${a.dispo}</span>${avance ? `<br><span class="tag av-${LIB_AV[etatAv(a)]}">${esc(etatAv(a))}</span>` : ''}</span>
        ${a.ind.some(i=>IND[i]) ? `<span class="ind">${a.ind.map(lienIndicateur).join('')}</span>` : ''}
        ${a.rem ? `<span class="rem petit muted">${esc(a.rem)}</span>` : ''}
        ${a.av && (a.av.c || a.av.d) ? `<span class="rem petit">${esc(a.av.c)}${a.av.d ? ` <span class="muted">· mis à jour le ${dateFr(a.av.d)}${a.av.srv ? ', ' + esc(a.av.srv) : ''}</span>` : ''}</span>` : ''}
        <span class="rem petit"><span class="muted">Données de suivi : ${esc(a.src)}</span></span>
        ${detailFiche(a)}
        ${a.vig ? `<details class="vig"><summary>Points de vigilance (EES)</summary>${esc(a.vig)}</details>` : ''}
      </div>`}).join('') + '</div>';
  }).join('') || '<p class="muted">Aucune action ne correspond.</p>';
}
