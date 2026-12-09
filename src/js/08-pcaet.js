/* ==========================================================================
   08. SUIVI DU PCAET : trajectoires des objectifs chiffrés, actions par axe (fiches du cahier 4),
   disponibilité des données, indicateurs p. 92, état de départ
   ========================================================================== */
const FPC = {axe:'', dispo:'', filtre:''};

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

function graphiqueTrajectoire(ind, t){
  const W = 420, H = 196, g = {h:20, d:20, b:24, gauche:44};
  const xMin = Math.min(t.obs[0][0], t.C[0].a0), xMax = Math.max(...t.C.map(c=>c.a));
  const brut = Math.max(...t.obs.map(p=>p[1]), ...t.pts.map(p=>p[1]));
  const e = echelleAxe(IND[ind].u, brut);
  /* graduations rondes : pas de 1, 2 ou 5 × 10^n, environ quatre intervalles */
  const p10 = 10 ** Math.floor(Math.log10(brut / e.div / 4)), pas = [1, 2, 5, 10].map(k=>k * p10).find(k=>brut / e.div / k <= 4.5);
  const max = Math.ceil(brut / e.div / pas) * pas, grad = Array.from({length: max / pas + 1}, (_, i)=>i * pas);
  const x = a=>g.gauche + (a - xMin) / (xMax - xMin) * (W - g.gauche - g.d);
  const y = v=>H - g.b - v / e.div / max * (H - g.h - g.b);
  const dec = pas < 1 ? 1 : 0, f = v=>fmt(v / e.div, max < 100 ? 1 : 0) + ' ' + e.u;
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(IND[ind].l)} : série et objectifs du PCAET">`;
  s += `<g class="axe"><text x="2" y="10">${esc(e.u)}</text></g>`;
  s += grad.map(v=>`<line class="grille-l" x1="${g.gauche}" x2="${W - g.d}" y1="${y(v * e.div)}" y2="${y(v * e.div)}"/>`
    + `<g class="axe"><text x="${g.gauche - 6}" y="${y(v * e.div) + 4}" text-anchor="end">${fmt(v, dec)}</text></g>`).join('');
  for(let a = Math.ceil(xMin / 10) * 10; a <= xMax; a += 10)
    s += `<g class="axe"><text x="${x(a)}" y="${H - g.b + 15}" text-anchor="middle">${a}</text></g>`;
  /* trajectoire visée (tirets rouges) puis série constatée (trait plein) */
  s += `<polyline points="${t.pts.map(([a, v])=>`${x(a).toFixed(1)},${y(v).toFixed(1)}`).join(' ')}" fill="none" stroke="#B91E27" stroke-width="1.6" stroke-dasharray="5 4"/>`;
  s += t.pts.slice(1).map(([a, v], i)=>`<circle cx="${x(a)}" cy="${y(v)}" r="4.5" fill="#fff" stroke="#B91E27" stroke-width="2"><title>Objectif ${a} : ${f(v)} (${t.C[i].evol > 0 ? '+' : ''}${fmt(t.C[i].evol, t.C[i].evol % 1 ? 1 : 0)} % par rapport à ${t.C[i].a0})</title></circle>`).join('');
  s += `<polyline points="${t.obs.map(([a, v])=>`${x(a).toFixed(1)},${y(v).toFixed(1)}`).join(' ')}" fill="none" stroke="#2A6F7F" stroke-width="2.2"/>`;
  s += t.obs.map(([a, v])=>`<circle cx="${x(a)}" cy="${y(v)}" r="2.6" fill="#2A6F7F"><title>${a} : ${f(v)}</title></circle>`).join('');
  return s + '</svg>';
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
      ${graphiqueTrajectoire(ind, t)}
      <div class="legende"><span><span class="trait" style="border-top:2px solid #2A6F7F"></span>${esc(IND[ind].c)} (observatoire)</span>
        <span><span class="trait" style="border-top:2px dashed #B91E27"></span>Trajectoire visée</span></div>
      <p class="petit">Constaté : <b>${signe(t.evolObs)}</b> entre ${c0.a0} et ${t.aFin} (${f(t.vFin)}). Repère ${t.aFin} sur la ligne droite vers ${t.C[0].a} : ${f(t.attendu)}.</p>
      <ul class="petit objectifs">${objectifs}</ul>
      <p class="petit muted">Départ : ${c0.v0 != null ? `${fmt(c0.v0, c0.v0 % 1 ? 1 : 0)} ${esc(c0.u)} en ${c0.a0} dans le PCAET, ` : ''}${f(t.ref)} dans la série actuelle.
        Objectif ${revisee ? '<b>révisé en 2023, provisoire jusqu\'à l\'approbation</b>' : 'de 2019, non révisé dans la note de 2025'}. ${esc(c0.src)}.</p>
    </div>`;
  }).join('');
}

RENDU.pcaet = function(){
  const A = D.actions;
  const avecInd = A.filter(a=>a.ind.some(i=>IND[i]));
  const traj = [...new Set(D.cibles.map(c=>c.ind))].map(trajectoire).filter(Boolean);
  $('pcaet-tuiles').innerHTML = [
    ['Fiches actions', A.length, `cahier 4, projet de juin 2025 (123 actions en comptant les déclinaisons communales)`],
    ['Actions-phares', A.filter(a=>a.phare).length, `${A.filter(porteNCPA).length} actions portées par NCPA, ${A.length - A.filter(porteNCPA).length} par les communes ou d'autres acteurs`],
    ["Actions déjà suivies par l'observatoire", avecInd.length, 'au moins un indicateur calculé'],
    ['Objectifs sur la trajectoire', `${traj.filter(t=>t.ok).length} / ${traj.length}`, "énergie, GES et air, à la dernière année connue"],
  ].map(([l, v, m])=>`<div class="tuile" style="cursor:default"><span class="lib">${l}</span><span class="val">${v}</span><span class="meta">${m}</span></div>`).join('');

  $('pcaet-cibles').innerHTML = cartesTrajectoires();

  $('pcaet-dispo').innerHTML = `<h3 style="margin-top:0">Actions (${A.length})</h3>${barreDispo(A)}
    <h3>Indicateurs environnementaux de la page 92 (${D.p92.length})</h3>${barreDispo(D.p92)}`;

  const axes = [...new Map(A.map(a=>[a.axe, a.axe_l])).entries()];
  const sel = $('pc-axe');
  if(!sel.options.length){
    sel.innerHTML = '<option value="">Tous</option>' + axes.map(([n, l])=>`<option value="${n}">Axe ${n} · ${esc(l)}</option>`).join('');
    const maj = (k, v)=>{ FPC[k] = v; listeActions() };
    sel.addEventListener('change', e=>maj('axe', e.target.value));
    $('pc-dispo').addEventListener('change', e=>maj('dispo', e.target.value));
    $('pc-filtre').addEventListener('change', e=>maj('filtre', e.target.value));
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
  const A = D.actions.filter(a=>(!FPC.axe || a.axe === +FPC.axe) && (!FPC.dispo || a.dispo === FPC.dispo)
    && (FPC.filtre !== 'phare' || a.phare) && (FPC.filtre !== 'ind' || a.ind.some(i=>IND[i]))
    && (FPC.filtre !== 'ncpa' || porteNCPA(a)) && (FPC.filtre !== 'autres' || !porteNCPA(a))
    && (FPC.filtre !== 'vig' || a.vig));
  $('pc-compte').textContent = `${A.length} action${A.length > 1 ? 's' : ''}`;
  const axes = [...new Map(A.map(a=>[a.axe, a.axe_l])).entries()];
  $('pcaet-axes').innerHTML = axes.map(([n, l])=>{
    let obj = null;
    return `<div class="carte-bloc axe-bloc"><div class="eyebrow">Axe ${n}</div><h2>${esc(l)}</h2>`
    + A.filter(a=>a.axe === n).map(a=>{
        const titreObj = a.obj && a.obj !== obj ? `<div class="obj-op">${esc(a.obj)}</div>` : '';
        obj = a.obj;
        return `${titreObj}<div class="action">
        <span class="code"><b>${a.code}</b>${a.phare ? ' <span class="phare" title="Action-phare">★</span>' : ''}</span>
        <span>${esc(a.l)}<br><span class="petit muted">${esc(a.mo || '')}${a.ech ? ' · ' + esc(a.ech) : ''}</span></span>
        <span style="text-align:right"><span class="tag dispo-${a.dispo}" title="${LIB_DISPO[a.dispo]}">${a.dispo}</span><br><span class="petit muted">${esc(a.statut)}</span></span>
        ${a.ind.some(i=>IND[i]) ? `<span class="ind">${a.ind.map(lienIndicateur).join('')}</span>` : ''}
        ${a.rem ? `<span class="rem petit muted">${esc(a.rem)}</span>` : ''}
        <span class="rem petit"><span class="muted">Données de suivi : ${esc(a.src)}</span></span>
        ${detailFiche(a)}
        ${a.vig ? `<details class="vig"><summary>Points de vigilance (EES)</summary>${esc(a.vig)}</details>` : ''}
      </div>`}).join('') + '</div>';
  }).join('') || '<p class="muted">Aucune action ne correspond.</p>';
}
