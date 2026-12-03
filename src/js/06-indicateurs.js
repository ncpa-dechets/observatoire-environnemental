/* ==========================================================================
   06. INDICATEURS — tableau filtrable, détail par commune et évolution, export long
   ========================================================================== */
const FILTRE = {theme:'', comp:'', action:'', texte:'', sel:''};

function indicateursFiltres(){
  const q = FILTRE.texte.trim().toLowerCase();
  const actionInd = FILTRE.action ? new Set(ACTION[FILTRE.action]?.ind || []) : null;
  return IDS.filter(i=>{
    const d = IND[i];
    return (!FILTRE.theme || d.t === FILTRE.theme)
      && (!FILTRE.comp || d.comp === FILTRE.comp || (THEME[d.t]?.comp || []).includes(FILTRE.comp) && d.comp === '')
      && (!actionInd || actionInd.has(i) || d.act === FILTRE.action)
      && (!q || [d.l, d.c, d.calc, d.lect, i].join(' ').toLowerCase().includes(q));
  });
}

function optionsFiltres(){
  const themes = [...new Set(IDS.map(i=>IND[i].t))];
  $('f-theme').innerHTML = '<option value="">Tous</option>' + themes.map(t=>`<option value="${t}">${esc(THEME[t].l)}</option>`).join('');
  $('f-comp').innerHTML = '<option value="">Toutes</option>' + D.composantes.map(c=>`<option>${esc(c)}</option>`).join('');
  const actions = D.actions.filter(a=>a.ind.length || IDS.some(i=>IND[i].act === a.code));
  $('f-action').innerHTML = '<option value="">Toutes</option>' + actions.map(a=>`<option value="${a.code}">${a.code} · ${esc(a.l)}</option>`).join('');
  $('f-theme').value = FILTRE.theme; $('f-comp').value = FILTRE.comp; $('f-action').value = FILTRE.action; $('f-texte').value = FILTRE.texte;
}

function tableIndicateurs(){
  const ids = indicateursFiltres();
  $('f-compte').textContent = `${ids.length} indicateur${ids.length > 1 ? 's' : ''}`;
  let h = '', cour = '';
  ids.forEach(i=>{
    const d = IND[i], a = derniere(i), vals = valeursCommunes(i, a).map(x=>x[1]).filter(v=>v!=null);
    if(d.t !== cour){ cour = d.t; h += `<tr class="groupe"><td colspan="7">${esc(THEME[d.t].l)}</td></tr>` }
    h += `<tr class="cliquable${FILTRE.sel === i ? ' sel' : ''}" data-ind="${i}">
      <td><b>${esc(d.l)}</b>${unite(i) ? ` <span class="muted petit">(${esc(unite(i))})</span>` : ''}</td>
      <td class="n"><b>${fmtInd(i, val(i, NCPA, a))}</b>${badgeStatut(statut(i, NCPA, a))}</td>
      <td class="n">${a}</td>
      <td class="n">${vals.length ? fmtInd(i, Math.min(...vals)) : '—'}</td>
      <td class="n">${fmtInd(i, mediane(vals))}</td>
      <td class="n">${vals.length ? fmtInd(i, Math.max(...vals)) : '—'}</td>
      <td class="petit">${d.comp ? `<span class="puce-comp">${esc(d.comp)}</span>` : ''}${d.act ? `<span class="code">${esc(d.act)}</span>` : ''}</td></tr>`;
  });
  $('t-ind-corps').innerHTML = h || '<tr><td colspan="7" class="muted">Aucun indicateur ne correspond.</td></tr>';
  $('t-ind').querySelectorAll('tr.cliquable').forEach(tr=>tr.addEventListener('click', ()=>{
    FILTRE.sel = tr.dataset.ind; memoriserFiltres(); tableIndicateurs();
  }));
  if(!ids.includes(FILTRE.sel)) FILTRE.sel = ids[0] || '';
  detailIndicateur(FILTRE.sel);
}

function detailIndicateur(i){
  const el = $('detail-ind');
  if(!i){ el.innerHTML = '<p class="muted">Choisir un indicateur.</p>'; return }
  const d = IND[i], an = annees(i), a = an[an.length-1], s = SOURCE[d.src] || {};
  const actions = D.actions.filter(x=>x.ind.includes(i) || d.act === x.code);
  el.innerHTML = `<div class="eyebrow">${esc(THEME[d.t].l)}</div><h2 style="margin:2px 0 6px">${esc(d.l)}</h2>
    <p class="petit" style="margin:0 0 4px"><b>Calcul</b> : ${esc(d.calc)}.</p>
    ${d.lect ? `<p class="petit" style="margin:0 0 4px"><b>Lecture</b> : ${esc(d.lect)}.</p>` : ''}
    <p class="petit muted" style="margin:0 0 8px">Source : ${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.p)}</a>` : esc(s.p || '')} · collecté le ${esc(s.collecte || '—')}
      ${actions.length ? ' · Actions PCAET : ' + actions.map(x=>`<b>${x.code}</b>`).join(', ') : ''}</p>
    <div style="display:flex;gap:6px;margin-bottom:10px"><button class="btn" id="det-carte" type="button">Voir sur la carte</button></div>
    ${an.length > 1 ? `<h3>Évolution NCPA</h3><div class="graph" id="det-serie"></div>` : ''}
    <h3>Par commune, ${a}</h3><div id="det-rang"></div>`;
  $('det-carte').addEventListener('click', ()=>aller('carte', '', {ind:i}));
  if(an.length > 1) histogramme($('det-serie'), i, an.map(x=>({x, y:val(i, NCPA, x), s:statut(i, NCPA, x)})));
  classement($('det-rang'), i, a);
}

function memoriserFiltres(){
  memoriser('indicateurs', '', {theme:FILTRE.theme, comp:FILTRE.comp, action:FILTRE.action, q:FILTRE.texte, ind:FILTRE.sel});
}

RENDU.indicateurs = function(arg, p){
  Object.assign(FILTRE, {theme:p.theme || '', comp:p.comp || '', action:p.action || '', texte:p.q || '', sel:p.ind || FILTRE.sel});
  optionsFiltres();
  if(!$('f-theme').dataset.pret){
    $('f-theme').dataset.pret = 1;
    const maj = (k, v)=>{ FILTRE[k] = v; memoriserFiltres(); tableIndicateurs() };
    $('f-theme').addEventListener('change', e=>maj('theme', e.target.value));
    $('f-comp').addEventListener('change', e=>maj('comp', e.target.value));
    $('f-action').addEventListener('change', e=>maj('action', e.target.value));
    $('f-texte').addEventListener('input', e=>maj('texte', e.target.value));
    $('exp-csv').addEventListener('click', ()=>telecharger('observatoire_env_ncpa_indicateurs.csv',
      csv(lignesLongues(indicateursFiltres())), 'text/csv;charset=utf-8'));
  }
  tableIndicateurs();
};
