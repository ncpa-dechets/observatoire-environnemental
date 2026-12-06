/* ==========================================================================
   08. SUIVI DU PCAET — actions par axe, disponibilité des données, indicateurs p. 92, état de départ
   ========================================================================== */
const FPC = {axe:'', dispo:'', filtre:''};

function lienIndicateur(i){
  if(!IND[i]) return '';
  const a = derniere(i);
  return `<span class="lien-ind" data-ind="${i}" title="${esc(IND[i].l)} — voir le détail">${esc(IND[i].c)} : <b>${fmtU(i, val(i, NCPA, a))}</b> <span class="muted">${a}</span></span>`;
}

function barreDispo(liste){
  const n = liste.length || 1;
  const parts = ['O','P','D','I'].map(k=>[k, liste.filter(x=>x.dispo === k).length]).filter(x=>x[1]);
  return `<div class="empile" role="img" aria-label="Répartition par disponibilité">${parts.map(([k, v])=>
      `<div class="dispo-${k}" style="flex:${v};${k === 'P' ? 'color:#222' : ''}" title="${LIB_DISPO[k]} : ${v}">${v}</div>`).join('')}</div>
    <div class="legende">${parts.map(([k, v])=>`<span><i class="dispo-${k}"></i><b style="color:#1B211F">${k}</b> · ${LIB_DISPO[k]} : ${v} (${fmt(v / n * 100)} %)</span>`).join('')}</div>`;
}

RENDU.pcaet = function(){
  const A = D.actions;
  const avecInd = A.filter(a=>a.ind.some(i=>IND[i]));
  const nEes = A.filter(a=>a.ees).length;
  $('pcaet-tuiles').innerHTML = [
    ['Actions recensées', A.length, `${A.length - nEes} du plan de démarrage, ${nEes} de l'EES 2019 à confirmer (PCAET : 122 annoncées)`],
    ['Actions-phares', A.filter(a=>a.phare).length, 'sur 17 actions-phares au PCAET'],
    ["Actions déjà suivies par l'observatoire", avecInd.length, 'au moins un indicateur calculé'],
    ['Statut renseigné', A.filter(a=>a.statut && a.statut !== 'à renseigner').length, "en attente du cahier 2 et du bilan à 3 ans"],
  ].map(([l, v, m])=>`<div class="tuile" style="cursor:default"><span class="lib">${l}</span><span class="val">${v}</span><span class="meta">${m}</span></div>`).join('');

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
    + D.p92.map(p=>`<tr><td>${esc(p.l)}</td><td class="petit">${esc(p.u)}</td><td class="petit">${p.comp.map(esc).join(', ') || '<span class="muted">—</span>'}</td><td class="petit">${esc(p.src)}</td><td><span class="tag dispo-${p.dispo}">${p.dispo}</span> <span class="petit muted">${LIB_DISPO[p.dispo]}</span></td>
      <td class="petit">${p.ind.some(i=>IND[i]) ? p.ind.filter(i=>IND[i]).map(lienIndicateur).join('') + '<br>' : ''}<span class="muted">${esc(p.rem)}</span></td></tr>`).join('')
    + '</tbody></table>';
  document.querySelectorAll('#pcaet-p92 .lien-ind').forEach(el=>el.addEventListener('click', ()=>aller('indicateurs', '', {ind:el.dataset.ind})));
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
  document.querySelectorAll('#pcaet-etat0 .lien-ind').forEach(el=>el.addEventListener('click', ()=>aller('indicateurs', '', {ind:el.dataset.ind})));
}

function listeActions(){
  const A = D.actions.filter(a=>(!FPC.axe || a.axe === +FPC.axe) && (!FPC.dispo || a.dispo === FPC.dispo)
    && (FPC.filtre !== 'phare' || a.phare) && (FPC.filtre !== 'ind' || a.ind.some(i=>IND[i]))
    && (FPC.filtre !== 'ees' || a.ees) && (FPC.filtre !== 'vig' || a.vig));
  $('pc-compte').textContent = `${A.length} action${A.length > 1 ? 's' : ''}`;
  const axes = [...new Map(A.map(a=>[a.axe, a.axe_l])).entries()];
  $('pcaet-axes').innerHTML = axes.map(([n, l])=>`<div class="carte-bloc axe-bloc"><div class="eyebrow">Axe ${n}</div><h2>${esc(l)}</h2>`
    + A.filter(a=>a.axe === n).map(a=>`<div class="action">
        <span class="code"><b>${a.code}</b>${a.phare ? ' <span class="phare" title="Action-phare">★</span>' : ''}</span>
        <span>${esc(a.l)}${a.ees ? ' <span class="tag tag-ees" title="Action de l\'annexe de l\'EES (version projet de juin 2019), absente du plan de démarrage : à confirmer avec le cahier 3">EES 2019</span>' : ''}<br><span class="petit muted">${esc(a.src)}</span></span>
        <span style="text-align:right"><span class="tag dispo-${a.dispo}" title="${LIB_DISPO[a.dispo]}">${a.dispo}</span><br><span class="petit muted">${esc(a.statut)}</span></span>
        ${a.ind.some(i=>IND[i]) ? `<span class="ind">${a.ind.map(lienIndicateur).join('')}</span>` : ''}
        ${a.rem ? `<span class="rem petit muted">${esc(a.rem)}</span>` : ''}
        ${a.vig ? `<details class="vig"><summary>Points de vigilance (EES)</summary>${esc(a.vig)}</details>` : ''}
      </div>`).join('') + '</div>').join('') || '<p class="muted">Aucune action ne correspond.</p>';
  document.querySelectorAll('#pcaet-axes .lien-ind').forEach(el=>el.addEventListener('click', ()=>aller('indicateurs', '', {ind:el.dataset.ind})));
}
