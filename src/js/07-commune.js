/* ==========================================================================
   07. FICHE COMMUNE — tous les indicateurs face à NCPA et à la médiane des communes
   Mini-carte en SVG (projection plate corrigée de la latitude), sans fond.
   ========================================================================== */
function miniCarte(code){
  const W = 300, lat0 = 49.24 * Math.PI / 180;
  let w = 180, s = 90, e = -180, n = -90;
  const parcours = c=>{ if(typeof c[0] === 'number'){ w = Math.min(w,c[0]); e = Math.max(e,c[0]); s = Math.min(s,c[1]); n = Math.max(n,c[1]) } else c.forEach(parcours) };
  GEO_COMMUNES.features.forEach(f=>parcours(f.geometry.coordinates));
  const k = W / ((e - w) * Math.cos(lat0)), H = (n - s) * k;
  const pt = ([x, y])=>`${((x - w) * Math.cos(lat0) * k).toFixed(1)},${((n - y) * k).toFixed(1)}`;
  const chemin = g=>(g.type === 'Polygon' ? [g.coordinates] : g.coordinates)
    .map(p=>p.map(r=>'M' + r.map(pt).join('L') + 'Z').join('')).join('');
  return `<svg viewBox="0 0 ${W} ${H.toFixed(0)}" role="img" aria-label="Situation de ${esc(D.communes[code])} dans NCPA">`
    + GEO_COMMUNES.features.map(f=>`<path d="${chemin(f.geometry)}" class="${f.properties.code_insee === code ? 'sel' : ''}"><title>${esc(D.communes[f.properties.code_insee])}</title></path>`).join('')
    + '</svg>';
}

function position(ind, code, a){
  const vals = valeursCommunes(ind, a).map(x=>x[1]).filter(v=>v!=null), v = val(ind, code, a);
  if(v == null || vals.length < 2) return '';
  const min = Math.min(...vals), max = Math.max(...vals);
  const x = max > min ? (v - min) / (max - min) * 56 : 28;
  return `<span class="position" title="Position parmi les 38 communes (du minimum au maximum)"><b style="left:${x.toFixed(0)}px"></b></span>`;
}

RENDU.commune = function(arg){
  const code = D.communes[arg] ? arg : (CODES.find(c=>D.communes[c] === 'Cabourg') || CODES[0]);
  const sel = $('fiche-commune');
  if(!sel.options.length){
    sel.innerHTML = CODES.map(c=>`<option value="${c}">${esc(D.communes[c])}</option>`).join('');
    sel.addEventListener('change', e=>aller('commune', e.target.value));
  }
  sel.value = code;
  $('fiche-titre').textContent = D.communes[code];
  $('fiche-carte').innerHTML = miniCarte(code);

  const r = id=>rangDe(id, code);
  const pop = val('population', code), sup = val('superficie_ha', code);
  $('fiche-resume').innerHTML = `<h2>${esc(D.communes[code])}</h2>
    <p class="petit" style="margin:0">Code INSEE ${code}<br>
    Population : <b>${fmtU('population', pop)}</b> (${derniere('population')}), ${r('population') ? r('population').rang + 'e sur 38' : ''}<br>
    Superficie : <b>${fmtU('superficie_ha', sup)}</b><br>
    Densité : <b>${pop && sup ? fmt(pop / sup * 100) + ' hab/km²' : '—'}</b></p>
    <p style="margin:10px 0 0"><a href="#carte?ind=part_znieff1">Voir la commune sur la carte</a></p>`;

  let h = '';
  [...new Set(IDS.map(i=>IND[i].t))].filter(t=>t !== 'socle').forEach(t=>{
    h += `<h3 style="margin-top:${h ? 16 : 0}px">${esc(THEME[t].l)}</h3><table><thead><tr><th>Indicateur</th><th class="n">${esc(D.communes[code])}</th>
      <th class="n">NCPA</th><th class="n">Médiane des communes</th><th class="n">Rang</th><th>Position</th><th class="n">Année</th></tr></thead><tbody>`;
    IDS.filter(i=>IND[i].t === t && i !== 'conso_enaf_ha').forEach(i=>{
      const a = derniere(i), rg = rangDe(i, code, a);
      h += `<tr><td>${esc(IND[i].l)}${unite(i) ? ` <span class="muted petit">(${esc(unite(i))})</span>` : ''}</td>
        <td class="n"><b>${fmtInd(i, val(i, code, a))}</b>${badgeStatut(statut(i, code, a))}</td>
        <td class="n">${fmtInd(i, val(i, NCPA, a))}</td>
        <td class="n">${fmtInd(i, mediane(valeursCommunes(i, a).map(x=>x[1])))}</td>
        <td class="n">${rg ? rg.rang + ' / ' + rg.sur : '—'}</td>
        <td>${position(i, code, a)}</td><td class="n">${a}</td></tr>`;
    });
    h += '</tbody></table>';
  });
  $('fiche-contenu').innerHTML = h + `<p class="petit muted" style="margin:10px 0 0">Rang : 1 = valeur la plus élevée des communes renseignées.
    Pour les parts, NCPA est recalculée sur l'ensemble du territoire, ce n'est pas une moyenne des communes.</p>`;
};
