/* ==========================================================================
   04. SYNTHÈSE — chiffres clés NCPA par thème, consommation d'espaces, couverture
   ========================================================================== */
const CHIFFRES_CLES = [
  ['socle', ['population','superficie_ha']],
  ['biodiversite', ['part_znieff1','part_znieff2','part_natura2000','part_protection_forte']],
  ['sols', ['conso_enaf_2011_2020_ha','conso_enaf_depuis_2021_ha','rythme_enaf_vs_ref','part_conso_enaf']],
  ['risques', ['nb_catnat','nb_catnat_inondation','nb_icpe','nb_casias']],
  ['energie', ['conso_elec_mwh','conso_gaz_mwh','puissance_pv_kw','taux_couverture_enr']],
];

function tuile(ind){
  if(!IND[ind]) return '';
  const a = derniere(ind), v = val(ind, NCPA, a);
  const [nombre, u] = [fmtInd(ind, v), unite(ind)];
  return `<div class="tuile" role="link" tabindex="0" data-ind="${ind}" title="Voir sur la carte">
    <span class="lib">${esc(IND[ind].l)}</span>
    <span class="val">${nombre}${u && nombre !== '—' ? `<small>${esc(u)}</small>` : ''}</span>
    <span class="meta">${metaInd(ind, a)}${badgeStatut(statut(ind, NCPA, a))}</span></div>`;
}

RENDU.synthese = function(){
  $('synthese-tuiles').innerHTML = CHIFFRES_CLES.map(([t, ids])=>{
    const th = THEME[t];
    return `<div class="theme-tete"><h2>${esc(th.l)}</h2>${th.comp.map(c=>`<span class="puce-comp">${esc(c)}</span>`).join('')}</div>
      <div class="grille g4">${ids.map(tuile).join('')}</div>`;
  }).join('');
  document.querySelectorAll('#synthese-tuiles .tuile').forEach(el=>{
    const go = ()=>aller('carte', '', {ind: el.dataset.ind});
    el.addEventListener('click', go);
    el.addEventListener('keydown', e=>{ if(e.key === 'Enter') go() });
  });

  /* consommation d'ENAF annuelle, avec les repères de la trajectoire ZAN */
  const ind = 'conso_enaf_ha', ref = val('conso_enaf_2011_2020_ha', NCPA, 2020);
  histogramme($('graph-enaf'), ind, annees(ind).map(a=>({x:a, y:val(ind, NCPA, a)})),
    ref != null ? [{v: ref/10, l:'Moyenne 2011–2020', couleur:'#5F6B6D', tiret:true},
                   {v: ref/20, l:'Moitié (trajectoire ZAN)', couleur:'#B91E27', tiret:true}] : []);

  /* couverture : thèmes, composantes, PCAET */
  const parComp = {};
  IDS.forEach(i=>{ if(IND[i].comp) parComp[IND[i].comp] = (parComp[IND[i].comp] || 0) + 1 });
  const avecInd = D.actions.filter(a=>a.ind.some(i=>IND[i])).length;
  const p92 = D.p92.filter(p=>p.ind && IND[p.ind]).length;
  $('synthese-couverture').innerHTML = `
    <h3 style="margin-top:0">Thèmes du plan (${D.themes.filter(t=>t.v0).length} sur ${D.themes.length} amorcés)</h3>
    <div>${D.themes.map(t=>`<span class="puce-comp" style="${t.v0 ? '' : 'background:#fff;color:#8A8F88;border-style:dashed'}" title="${esc(t.contenu)}">${t.v0 ? '✓ ' : ''}${esc(t.l)}</span>`).join('')}</div>
    <h3>Composantes environnementales du PCAET</h3>
    <table><tbody>${D.composantes.map(c=>`<tr><td>${esc(c)}</td><td class="n">${parComp[c] ? parComp[c] + ' indicateur' + (parComp[c] > 1 ? 's' : '') : '<span class="muted">à venir</span>'}</td></tr>`).join('')}</tbody></table>
    <h3>Suivi du PCAET</h3>
    <p class="petit" style="margin:0">${avecInd} actions sur ${D.actions.length} ont déjà un indicateur dans l'observatoire ·
      ${p92} indicateur sur ${D.p92.length} de la page 92 est approché (artificialisation, en attendant l'OCS GE).
      <a href="#pcaet">Voir le suivi</a>.</p>`;
};
