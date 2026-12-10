/* ==========================================================================
   06. INDICATEURS : tableau filtrable, détail par commune et évolution, export long
   ========================================================================== */
/* ouverts : indicateurs parents dont les détails (secteurs, destinations) sont dépliés */
const FILTRE = {theme:'', comp:'', action:'', texte:'', sel:'', ouverts:new Set()};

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

function ligneIndicateur(i, nbEnfants, enfant){
  const d = IND[i], a = derniere(i), vals = valeursCommunes(i, a).map(x=>x[1]).filter(v=>v!=null);
  const ouvert = FILTRE.ouverts.has(i);
  /* catégories : ni total NCPA, ni minimum, médiane ou maximum ; les plus fréquentes à la place */
  const chiffres = estCategoriel(i)
    ? `<td class="n muted">n.d.</td><td class="n">${a}</td><td colspan="3" class="petit">${resumeCategories(i, a)}</td>`
    : `<td class="n"><b>${fmtInd(i, val(i, NCPA, a))}</b>${badgeStatut(statut(i, NCPA, a))}</td>
      <td class="n">${a}</td>
      <td class="n">${vals.length ? fmtInd(i, Math.min(...vals)) : 'n.d.'}</td>
      <td class="n">${fmtInd(i, mediane(vals))}</td>
      <td class="n">${vals.length ? fmtInd(i, Math.max(...vals)) : 'n.d.'}</td>`;
  const pli = nbEnfants ? `<button type="button" class="deplier" data-deplier="${i}" aria-expanded="${ouvert}" title="${ouvert ? 'Replier' : 'Déplier'} les ${nbEnfants} détails">${ouvert ? '▾' : '▸'}</button>` : '';
  return `<tr class="cliquable${enfant ? ' enfant' : ''}${FILTRE.sel === i ? ' sel' : ''}" data-ind="${i}" tabindex="0" aria-selected="${FILTRE.sel === i}">
      <td>${pli}<b>${esc(enfant ? d.c : d.l)}</b>${unite(i) ? ` <span class="muted petit">(${esc(unite(i))})</span>` : ''}</td>
      ${chiffres}
      <td class="petit">${d.comp && !enfant ? `<span class="puce-comp">${esc(d.comp)}</span>` : ''}${d.act ? `<span class="code">${esc(d.act)}</span>` : ''}</td></tr>`;
}

function tableIndicateurs(){
  const ids = indicateursFiltres(), dans = new Set(ids);
  if(IND[FILTRE.sel]?.parent) FILTRE.ouverts.add(IND[FILTRE.sel].parent);
  $('f-compte').textContent = `${ids.length} indicateur${ids.length > 1 ? 's' : ''}`;
  /* un détail se range sous son parent ; il reste à plat si le filtre a écarté le parent */
  let h = '', cour = '';
  ids.filter(i=>!dans.has(IND[i].parent)).forEach(i=>{
    const d = IND[i], fils = enfants(i).filter(x=>dans.has(x));
    if(d.t !== cour){ cour = d.t; h += `<tr class="groupe"><td colspan="7">${esc(THEME[d.t].l)}</td></tr>` }
    h += ligneIndicateur(i, fils.length, false);
    if(FILTRE.ouverts.has(i)) fils.forEach(x=>{ h += ligneIndicateur(x, 0, true) });
  });
  $('t-ind-corps').innerHTML = h || '<tr><td colspan="7" class="muted">Aucun indicateur ne correspond.</td></tr>';
  /* une ligne s'ouvre au clic, ou au clavier (Entrée, Espace) ; le focus reste sur la ligne après le rendu */
  const choisir = tr=>{ FILTRE.sel = tr.dataset.ind; memoriserFiltres(); tableIndicateurs();
    const n = $('t-ind').querySelector(`tr.cliquable[data-ind="${tr.dataset.ind}"]`); if(n && n.focus) n.focus() };
  $('t-ind').querySelectorAll('tr.cliquable').forEach(tr=>{
    tr.addEventListener('click', ()=>choisir(tr));
    tr.addEventListener('keydown', e=>{ if(e.target === tr && (e.key === 'Enter' || e.key === ' ')){ e.preventDefault(); choisir(tr) } });
  });
  $('t-ind').querySelectorAll('[data-deplier]').forEach(b=>b.addEventListener('click', e=>{
    e.stopPropagation();
    const i = b.dataset.deplier;
    FILTRE.ouverts.has(i) ? FILTRE.ouverts.delete(i) : FILTRE.ouverts.add(i);
    tableIndicateurs();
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
    <p class="petit muted" style="margin:0 0 8px">Source : ${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.p)}</a>` : esc(s.p || '')} · collecté le ${esc(s.collecte || 'n.d.')}
      ${actions.length ? ' · Actions PCAET : ' + actions.map(x=>`<b>${x.code}</b>`).join(', ') : ''}</p>
    ${communal(i) ? '<div style="display:flex;gap:6px;margin-bottom:10px"><button class="btn" id="det-carte" type="button">Voir sur la carte</button></div>'
      : '<p class="petit muted" style="margin:0 0 10px">Valeur connue pour l\'ensemble de NCPA seulement : pas de carte ni de détail par commune.</p>'}
    ${an.length > 1 || enfants(i).length ? `<h3>Évolution NCPA${enfants(i).length ? ', détail' : ''}</h3><div class="graph" id="det-serie"></div>` : ''}
    ${communal(i) ? `<h3>${estCategoriel(i) ? 'Communes par catégorie' : 'Par commune'}, ${a}</h3><div id="det-rang"></div>` : ''}`;
  if(!communal(i)){
    if(an.length > 1) histogramme($('det-serie'), i, an.map(x=>({x, y:val(i, NCPA, x), s:statut(i, NCPA, x)})));
    return;
  }
  $('det-carte').addEventListener('click', ()=>aller('carte', '', {ind:i}));
  if(enfants(i).length) empileParent($('det-serie'), i);
  else if(an.length > 1) histogramme($('det-serie'), i, an.map(x=>({x, y:val(i, NCPA, x), s:statut(i, NCPA, x)})));
  classement($('det-rang'), i, a, '', {limite: 12});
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
