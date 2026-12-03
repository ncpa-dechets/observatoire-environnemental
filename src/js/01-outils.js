/* ==========================================================================
   01. OUTILS — accès aux données, formats, classes de couleur, exports
   DATA vient de build_site.py : valeurs[indicateur][code][année] = nombre | null
   ========================================================================== */
'use strict';
const D = DATA, NCPA = D.ncpa, IND = D.indicateurs;
const CODES = Object.keys(D.communes).sort((a,b)=>D.communes[a].localeCompare(D.communes[b],'fr'));
const NOM = c => c===NCPA ? 'NCPA (ensemble)' : (D.communes[c] || c);
const THEME = Object.fromEntries(D.themes.map(t=>[t.id,t]));
const SOURCE = Object.fromEntries(D.sources.map(s=>[s.id,s]));
const ACTION = Object.fromEntries(D.actions.map(a=>[a.code,a]));
const IDS = Object.keys(IND);

/* une teinte, du clair au foncé (variables --seq-* du gabarit) */
const SEQ = ['#EEF1E6','#CFD8B8','#9FB27F','#6B8A4E','#3F5F2C'];
const ABSENT = '#F2F0EB';
const COULEURS_COUCHES = {znieff1:'#257de0', znieff2:'#6a4ce2', natura2000:'#00b894', protection_forte:'#f47230', icpe:'#B91E27'};
const LIB_COUCHES = {znieff1:'ZNIEFF de type I', znieff2:'ZNIEFF de type II', natura2000:'Natura 2000 (ZSC, ZPS)',
  protection_forte:'Protection forte ou foncière', icpe:'Installations classées (ICPE)'};
const LIB_DISPO = {O:'Données ouvertes', P:'En partie ouvertes', D:'À demander à un partenaire', I:'Données NCPA'};

const esc = s => String(s ?? '').replace(/[&<>"']/g, ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const $ = id => document.getElementById(id);

function annees(ind){
  const s = new Set();
  Object.values(D.valeurs[ind] || {}).forEach(o=>Object.keys(o).forEach(a=>s.add(+a)));
  return [...s].sort((a,b)=>a-b);
}
function derniere(ind){ const a = annees(ind); return a[a.length-1] }
function val(ind, code, annee = derniere(ind)){
  const v = D.valeurs[ind]?.[code]?.[annee];
  return v === undefined ? null : v;
}
function statut(ind, code, annee = derniere(ind)){ return D.statuts[ind]?.[code]?.[annee] || '' }
function valeursCommunes(ind, annee = derniere(ind)){ return CODES.map(c=>[c, val(ind, c, annee)]) }
function mediane(xs){
  const v = xs.filter(x=>x!=null && !isNaN(x)).sort((a,b)=>a-b);
  if(!v.length) return null;
  const m = v.length >> 1;
  return v.length % 2 ? v[m] : (v[m-1] + v[m]) / 2;
}
function rangDe(ind, code, annee = derniere(ind)){
  const v = val(ind, code, annee);
  if(v == null) return null;
  const tous = valeursCommunes(ind, annee).map(x=>x[1]).filter(x=>x!=null);
  return {rang: tous.filter(x=>x > v).length + 1, sur: tous.length};
}

const NF = {};
function fmt(v, d = 0){
  if(v == null || isNaN(v)) return '—';
  NF[d] = NF[d] || new Intl.NumberFormat('fr-FR', {minimumFractionDigits:d, maximumFractionDigits:d});
  return NF[d].format(v);
}
function fmtInd(ind, v){
  const i = IND[ind];
  if(!i) return fmt(v);
  if(i.u === 'classe') return v == null ? '—' : 'classe ' + fmt(v);
  return fmt(v, i.d);
}
function unite(ind){ const u = IND[ind].u; return (u === 'nb' || u === 'classe') ? '' : u }
function fmtU(ind, v){
  const s = fmtInd(ind, v), u = unite(ind);
  return (s === '—' || !u) ? s : s + ' ' + u;
}
const EXPLICATION_STATUT = {
  'partiel': "Une partie des consommations est couverte par le secret statistique : la valeur est incomplète.",
  'dont non localisées': "Le total NCPA inclut des installations que le registre ne rattache à aucune commune : il dépasse la somme des communes."
};
function badgeStatut(s){
  return s ? `<span class="statut" title="${esc(EXPLICATION_STATUT[s] || s)}">${esc(s)}</span>` : '';
}
function metaInd(ind, annee = derniere(ind)){
  const s = SOURCE[IND[ind].src];
  return `${annee ?? ''}${s ? ' · ' + esc(s.p.split(/[,(]/)[0].trim()) : ''}`;
}

/* classes par quantiles sur les valeurs communales ; moins de 5 valeurs distinctes = une classe par valeur */
function classes(valeurs, k = SEQ.length){
  const v = [...new Set(valeurs.filter(x=>x!=null && !isNaN(x)))].sort((a,b)=>a-b);
  if(!v.length) return [];
  if(v.length <= k) return v.map((x,i)=>({min:x, max:x, couleur:SEQ[Math.round(i * (k-1) / Math.max(1, v.length-1))]}));
  const tri = valeurs.filter(x=>x!=null && !isNaN(x)).sort((a,b)=>a-b);
  const bornes = [];
  for(let i = 1; i < k; i++) bornes.push(tri[Math.floor(i * tri.length / k)]);
  const uniques = [...new Set(bornes)];
  const out = []; let bas = tri[0];
  uniques.forEach((b, i)=>{ if(b > bas){ out.push({min:bas, max:b}); bas = b } });
  out.push({min:bas, max:tri[tri.length-1]});
  return out.map((c,i)=>({...c, couleur:SEQ[Math.round(i * (k-1) / Math.max(1, out.length-1))]}));
}
function couleurDe(v, cl){
  if(v == null || isNaN(v) || !cl.length) return ABSENT;
  for(let i = 0; i < cl.length; i++){
    const dernier = i === cl.length - 1;
    if(cl[i].min === cl[i].max ? v === cl[i].min : (v >= cl[i].min && (v < cl[i].max || dernier))) return cl[i].couleur;
  }
  return cl[cl.length-1].couleur;
}

/* exports */
function telecharger(nom, contenu, type){
  const a = document.createElement('a');
  a.href = typeof contenu === 'string' && contenu.startsWith('data:') ? contenu : URL.createObjectURL(new Blob([contenu], {type}));
  a.download = nom;
  document.body.appendChild(a); a.click(); a.remove();
}
function csv(lignes){
  const e = v => { const s = String(v ?? ''); return /[";\r\n]/.test(s) ? '"' + s.replace(/"/g,'""') + '"' : s };
  return '﻿' + lignes.map(l=>l.map(e).join(';')).join('\r\n');
}
const nombreCsv = v => v == null ? '' : String(v).replace('.', ',');   /* Excel en français */
function lignesLongues(ids){
  const tete = ['code_insee','commune','theme','composante','id_action_pcaet','indicateur','annee','valeur','unite','statut','source','date_collecte'];
  const out = [tete];
  ids.forEach(ind=>{
    const i = IND[ind], s = SOURCE[i.src] || {};
    [NCPA, ...CODES].forEach(c=>annees(ind).forEach(a=>{
      const v = val(ind, c, a);
      if(v === null && D.valeurs[ind]?.[c]?.[a] === undefined) return;
      out.push([c, c===NCPA ? 'NCPA' : D.communes[c], THEME[i.t]?.l || '', i.comp, i.act, ind, a, nombreCsv(v), i.u,
                statut(ind, c, a), s.p || '', s.collecte || '']);
    }));
  });
  return out;
}
