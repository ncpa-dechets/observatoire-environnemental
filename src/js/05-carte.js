/* ==========================================================================
   05. CARTE : MapLibre GL, plein écran
   Un indicateur à la fois, dessiné selon sa nature : relatif en aplats, absolu en cercles proportionnels.
   Fond : OpenFreeMap Positron par défaut, orthophoto IGN en bascule.
   Hors connexion, le fond se replie sur un aplat neutre : communes et couches,
   embarquées dans le fichier, restent affichées.
   ========================================================================== */
let LMAP = null, CARTE_PRETE = false, GEO = null, PTS = null, CLASSES = [];
let ETAT = null;                       /* état courant de la carte, voir etatCarte() */
const STYLE_POSITRON = 'https://tiles.openfreemap.org/styles/positron';
const STYLE_VIDE = {version:8, sources:{}, layers:[{id:'aplat', type:'background', paint:{'background-color':'#F2F0EB'}}]};
const TUILES_IGN = 'https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0'
  + '&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&FORMAT=image/jpeg'
  + '&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}';

/* ---------- état de la carte ↔ adresse (fonctions pures) ----------
   #carte?ind=…&annee=…&decoupage=…&fond=…&couches=…&com=…&panneau=replie
   ind=aucun : aucune analyse, limites communales seules (pour lire les couches de points sur le fond de carte).
   Les liens à deux emplacements (aplats=…&cercles=…) restent lus : le premier indicateur valide l'emporte.
   L'état garde aplats / cercles (l'un des deux vide, les deux sans analyse) pour le dessin, la légende et les exports. */
const CARTE_DEFAUT = {ind:'population', couches:[]};
const DECOUPAGES = ['defaut', 'jenks', 'quantiles', 'seuils'];

/* indicateurs d'une représentation, chaque parent suivi de ses détails */
function idsPour(rep){
  return IDS.filter(i=>!IND[i].parent).flatMap(i=>[i, ...enfants(i)]).filter(i=>IND[i].rep === rep);
}
/* indicateurs cartographiables, toutes représentations, dans l'ordre des thèmes */
function idsCarte(){
  return IDS.filter(i=>!IND[i].parent).flatMap(i=>[i, ...enfants(i)]).filter(i=>annees(i).length > 0 && communal(i));
}

function etatCarte(p = {}){
  const commun = {fond: p.fond === 'ortho' ? 'ortho' : 'plan',
    couches: new Set(p.couches === undefined ? CARTE_DEFAUT.couches : p.couches.split(',').filter(coucheConnue)),
    com: estCommune(p.com) ? p.com : '', replie: p.panneau === 'replie'};
  if(p.ind === 'aucun' || (p.ind === undefined && p.aplats === 'aucun' && p.cercles === 'aucun'))
    return {ind:'', annee:null, rep:'', aplats:'', an_a:null, cercles:'', an_c:null, decoupage:'defaut', ...commun};
  const ok = id=>!!(id && IND[id] && annees(id).length > 0 && communal(id));
  let ind = CARTE_DEFAUT.ind, an = p.annee;
  if(ok(p.ind)) ind = p.ind;
  else if(p.aplats !== 'aucun' && ok(p.aplats)){ ind = p.aplats; an = p.an_a }
  else if(ok(p.cercles)){ ind = p.cercles; an = p.an_c }
  const annee = annees(ind).includes(+an) ? +an : derniere(ind);
  /* catégories (spécialisation agricole) : aplats d'une couleur par catégorie, sans découpage */
  const rep = IND[ind].rep === 'aplats' || estCategoriel(ind) ? 'aplats' : 'cercles';
  let decoupage = DECOUPAGES.includes(p.decoupage) ? p.decoupage : 'defaut';
  if(rep !== 'aplats' || estCategoriel(ind) || (decoupage === 'seuils' && !IND[ind].seuils.length)) decoupage = 'defaut';
  return {ind, annee, rep,
    aplats: rep === 'aplats' ? ind : '', an_a: rep === 'aplats' ? annee : null,
    cercles: rep === 'cercles' ? ind : '', an_c: rep === 'cercles' ? annee : null, decoupage, ...commun};
}

function paramsCarte(e){
  const p = {};
  if(!e.ind) p.ind = 'aucun';
  else if(e.ind !== CARTE_DEFAUT.ind) p.ind = e.ind;
  if(e.ind && e.annee !== derniere(e.ind)) p.annee = e.annee;
  if(e.decoupage !== 'defaut') p.decoupage = e.decoupage;
  if(e.fond !== 'plan') p.fond = e.fond;
  const c = [...e.couches];
  if(c.join(',') !== CARTE_DEFAUT.couches.join(',')) p.couches = c.join(',') || 'aucune';
  if(e.com) p.com = e.com;
  if(e.replie) p.panneau = 'replie';
  return p;
}

/* ---------- légende et tiroir (gabarits HTML, testés sous Node) ---------- */
const COULEUR_CERCLES = '#2A6F7F';
const intervalle = (ind, c)=>c.min === c.max ? fmtInd(ind, c.min) : `${fmtInd(ind, c.min)} – ${fmtInd(ind, c.max)}`;
const titreInd = (ind, a)=>`${esc(IND[ind].c)}${unite(ind) ? ' (' + esc(unite(ind)) + ')' : ''}, ${a}`;
const ncpaInd = (ind, a)=>`<div class="ncpa">NCPA : <b>${fmtU(ind, val(ind, NCPA, a))}</b> ${badgeStatut(statut(ind, NCPA, a))}</div>`;

function svgCercles(ind){
  const vs = valeursLegende(vmaxInd(ind), IND[ind].d === 0);
  if(!vs.length) return '';
  const R = rayon(ind, vs[0]), W = 2 * R + 70, H = 2 * R + 10;   /* 8 px en haut pour l'étiquette du plus grand */
  return `<svg width="${W.toFixed(0)}" height="${H.toFixed(0)}" viewBox="0 0 ${W.toFixed(1)} ${H.toFixed(1)}" aria-hidden="true">`
    + vs.map(v=>{ const r = rayon(ind, v), cy = H - 2 - r;
      return `<circle cx="${(R + 2).toFixed(1)}" cy="${cy.toFixed(1)}" r="${r.toFixed(1)}" fill="${COULEUR_CERCLES}" fill-opacity=".55" stroke="#fff"/>`
        + `<line x1="${(R + 2).toFixed(1)}" x2="${(2 * R + 10).toFixed(1)}" y1="${(cy - r).toFixed(1)}" y2="${(cy - r).toFixed(1)}" stroke="#9AA3A4" stroke-dasharray="2 2"/>`
        + `<text x="${(2 * R + 13).toFixed(1)}" y="${(cy - r + 4).toFixed(1)}" font-size="11" fill="#5F6B6D">${fmt(v)}</text>` }).join('')
    + '</svg>';
}

function htmlLegende(e){
  if(!e.ind) return `<div class="bloc petit muted">Aucune analyse : limites communales seules. Survoler une commune pour son nom,
    un point d'une couche affichée pour son détail.</div>`;
  let h = '';
  if(e.cercles){
    const absentes = valeursCommunes(e.cercles, e.an_c).filter(x=>x[1] == null).length;
    h += `<div class="bloc"><b class="titre">${titreInd(e.cercles, e.an_c)}</b>`
      + (svgCercles(e.cercles) || '<span>Aucune valeur positive</span>')
      + (signe(e.cercles) ? ['pos', 'neg'].map(k=>`<div class="classe"><i style="background:${COULEURS_SIGNE[k]};border-radius:50%"></i>${esc(libellesSigne(e.cercles)[k])}</div>`).join('') : '')
      + (absentes ? `<div>${absentes} commune${absentes > 1 ? 's' : ''} sans donnée</div>` : '')
      + ncpaInd(e.cercles, e.an_c) + '</div>';
  }
  if(e.aplats){
    const cl = classesInd(e.aplats, e.an_a, e.decoupage);
    const absentes = valeursCommunes(e.aplats, e.an_a).filter(x=>x[1] == null).length;
    h += `<div class="bloc"><b class="titre">${titreInd(e.aplats, e.an_a)}</b>`
      + cl.map(c=>`<div class="classe">${c.zero ? `<i class="zero"></i><span class="classe-zero">0</span>`
          : `<i style="background:${c.couleur}"></i>${esc(c.lib || intervalle(e.aplats, c))}${c.cat ? ` <span class="muted">(${c.n})</span>` : ''}`}</div>`).join('')
      + (absentes ? `<div class="classe"><i class="hachures"></i>Donnée absente (${absentes})</div>` : '')
      + (estCategoriel(e.aplats) ? '<div class="ncpa muted">Entre parenthèses : nombre de communes</div>' : ncpaInd(e.aplats, e.an_a)) + '</div>';
  }
  return h;
}

/* tiroir d'une commune : grande valeur, repères (rang, NCPA, médiane), évolution, classement lisible */
function htmlTiroir(code, e, zones = []){
  if(!e.ind) return htmlTiroirSimple(code, zones);
  if(estCategoriel(e.ind)) return htmlTiroirCategorie(code, e, zones);
  const ind = e.ind, a = e.annee;
  const v = val(ind, code, a), r = rangDe(ind, code, a), u = unite(ind), n = fmtInd(ind, v);
  const med = mediane(valeursCommunes(ind, a).map(x=>x[1]));
  const evol = courbeTiroir(ind, code);
  let h = `<div class="tiroir-tete"><div><div class="eyebrow">Commune</div><h2>${esc(D.communes[code] || code)}</h2></div>
    <button type="button" id="tiroir-fermer" title="Fermer (Échap)" aria-label="Fermer">✕</button></div>
    <div class="tiroir-ind"><b class="tiroir-lib">${esc(IND[ind].l)}</b>
      <div class="valeur">${n}${u && n !== 'n.d.' ? `<small>${esc(u)}</small>` : ''} ${badgeStatut(statut(ind, code, a))}</div>
      <div class="petit muted">${metaInd(ind, a)}</div>
      <table class="tiroir-reperes"><tr><td>Rang parmi les communes</td><td>${r ? `<b>${r.rang}</b> / ${r.sur}` : 'n.d.'}</td></tr>
        <tr><td>NCPA</td><td><b class="repere">${fmtU(ind, val(ind, NCPA, a))}</b></td></tr>
        <tr><td>Médiane des communes</td><td>${fmtU(ind, med)}</td></tr></table></div>`;
  if(evol) h += `<div class="tiroir-bloc"><div class="tiroir-titre">Évolution ${annees(ind)[0]}–${derniere(ind)}</div>${evol}</div>`;
  h += `<div class="tiroir-bloc"><div class="tiroir-titre">Classement ${a}</div><div class="tiroir-graph" data-ind="${ind}" data-annee="${a}"></div></div>`;
  if(zones.length) h += `<div class="tiroir-zones"><b>Sous le point cliqué</b><ul class="serre">${zones.map(z=>`<li>${z}</li>`).join('')}</ul></div>`;
  return h + `<p style="margin:12px 0 0"><a href="#commune/${code}">Fiche commune →</a></p>`;
}

/* tiroir d'un indicateur à catégories : la catégorie de la commune, les chiffres qui l'accompagnent (exploitations,
   SAU), le nombre de communes qui la partagent et la répartition de toutes les communes, au lieu du rang et du classement */
function htmlTiroirCategorie(code, e, zones = []){
  const ind = e.ind, a = e.annee, c = categorie(ind, val(ind, code, a));
  const memes = c ? valeursCommunes(ind, a).filter(x=>x[1] === c.code).length : 0;
  const reperes = (CUMULS_CATEGORIES[ind] || []).filter(x=>IND[x] && annees(x).length).map(x=>{
    const ax = annees(x).includes(a) ? a : derniere(x);
    return `<tr><td>${esc(IND[x].c)} (${ax})</td><td><b>${fmtU(x, val(x, code, ax))}</b></td></tr>`;
  }).join('');
  let h = `<div class="tiroir-tete"><div><div class="eyebrow">Commune</div><h2>${esc(D.communes[code] || code)}</h2></div>
    <button type="button" id="tiroir-fermer" title="Fermer (Échap)" aria-label="Fermer">✕</button></div>
    <div class="tiroir-ind"><b class="tiroir-lib">${esc(IND[ind].l)}</b>
      <div class="valeur valeur-cat">${c ? pastille(c.couleur) + esc(c.lib) : 'n.d.'} ${badgeStatut(statut(ind, code, a))}</div>
      <div class="petit muted">${metaInd(ind, a)}</div>
      <table class="tiroir-reperes">${reperes}
        <tr><td>Communes de cette spécialisation</td><td>${c ? `<b>${memes}</b> / ${CODES.length}` : 'n.d.'}</td></tr></table></div>
    <div class="tiroir-bloc"><div class="tiroir-titre">Communes par catégorie, ${a}</div>${htmlRepartition(ind, a, code, true)}</div>`;
  if(zones.length) h += `<div class="tiroir-zones"><b>Sous le point cliqué</b><ul class="serre">${zones.map(z=>`<li>${z}</li>`).join('')}</ul></div>`;
  return h + `<p style="margin:12px 0 0"><a href="#commune/${code}">Fiche commune →</a></p>`;
}

/* tiroir sans analyse : la commune en bref et ce qui se trouve sous le point cliqué */
function htmlTiroirSimple(code, zones = []){
  const pop = val('population', code), sup = val('superficie_ha', code);
  let h = `<div class="tiroir-tete"><div><div class="eyebrow">Commune</div><h2>${esc(D.communes[code] || code)}</h2></div>
    <button type="button" id="tiroir-fermer" title="Fermer (Échap)" aria-label="Fermer">✕</button></div>
    <table class="tiroir-reperes"><tr><td>Code INSEE</td><td>${esc(code)}</td></tr>
      <tr><td>Population (${derniere('population') ?? ''})</td><td><b>${fmtU('population', pop)}</b></td></tr>
      <tr><td>Superficie</td><td>${fmtU('superficie_ha', sup)}</td></tr>
      <tr><td>Densité</td><td>${pop && sup ? fmt(pop / sup * 100) + ' hab/km²' : 'n.d.'}</td></tr></table>`;
  if(zones.length) h += `<div class="tiroir-zones"><b>Sous le point cliqué</b><ul class="serre">${zones.map(z=>`<li>${z}</li>`).join('')}</ul></div>`;
  else h += '<p class="petit muted" style="margin:10px 0 0">Afficher des couches (zonages, points) puis cliquer dessus pour leur détail.</p>';
  return h + `<p style="margin:12px 0 0"><a href="#commune/${code}">Fiche commune →</a></p>`;
}

/* infobulle de survol : commune, population, valeur de l'indicateur affiché et rang (inspirée de l'observatoire EPCI) */
function htmlSurvol(code, e){
  const pop = val('population', code);
  const tete = `<b>${esc(D.communes[code] || code)}</b>` + (pop != null ? `<div class="tip-ctx">${fmt(pop)} hab.</div>` : '');
  if(!e.ind) return tete;
  const ind = e.ind, a = e.annee, v = val(ind, code, a), r = rangDe(ind, code, a), s = statut(ind, code, a);
  if(estCategoriel(ind)){
    const n = v == null ? 0 : valeursCommunes(ind, a).filter(x=>x[1] === v).length;
    return tete + `<div>${esc(IND[ind].c)} : <span class="tip-val">${fmtInd(ind, v)}</span>${s ? ` <span class="tip-ctx">(${esc(s)})</span>` : ''}</div>`
      + `<div class="tip-ctx">${v == null ? 'donnée absente' : n > 1 ? `comme ${n - 1} autre${n > 2 ? 's' : ''} commune${n > 2 ? 's' : ''}` : 'seule commune de cette catégorie'} · ${a}</div>`;
  }
  return tete
    + `<div>${esc(IND[ind].c)} : <span class="tip-val">${fmtU(ind, v)}</span>${s ? ` <span class="tip-ctx">(${esc(s)})</span>` : ''}</div>`
    + `<div class="tip-ctx">${r ? `rang ${r.rang} sur ${r.sur} communes` : 'donnée absente'} · ${a}</div>`;
}

/* courbe d'évolution de la commune à taille réelle (348 px), valeurs de début et de fin ; '' si moins de deux années */
function courbeTiroir(ind, code){
  const pts = annees(ind).map(y=>[y, val(ind, code, y)]).filter(p=>p[1] != null);
  if(pts.length < 2) return '';
  /* valeurs de début et de fin en en-tête, hors du tracé ; axe des années dessous */
  const W = 348, H = 104, g = 6, d = 6, h0 = 26, b0 = 20;
  const vs = pts.map(p=>p[1]), mn = Math.min(...vs), mx = Math.max(...vs), et = mx - mn || 1;
  const X = i=>g + i * (W - g - d) / (pts.length - 1), Y = v=>h0 + (1 - (v - mn) / et) * (H - h0 - b0);
  const xy = pts.map((p, i)=>[X(i), Y(p[1])]), [x0, y0] = xy[0], [xf, yf] = xy[xy.length - 1];
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Évolution : ${esc(IND[ind].c)}">`
    + `<text x="0" y="13" font-size="12" fill="#5F6B6D">${pts[0][0]} : ${fmtInd(ind, pts[0][1])}</text>`
    + `<text x="${W}" y="13" font-size="12.5" font-weight="600" fill="${COULEUR_CERCLES}" text-anchor="end">${pts[pts.length - 1][0]} : ${fmtInd(ind, pts[pts.length - 1][1])}</text>`
    + `<line x1="${g}" x2="${W - d}" y1="${H - b0 + 4}" y2="${H - b0 + 4}" stroke="#ECE9E2"/>`
    + `<polyline points="${xy.map(([x, y])=>x.toFixed(1) + ',' + y.toFixed(1)).join(' ')}" fill="none" stroke="${COULEUR_CERCLES}" stroke-width="2"/>`
    + `<circle cx="${x0.toFixed(1)}" cy="${y0.toFixed(1)}" r="3" fill="${COULEUR_CERCLES}"/><circle cx="${xf.toFixed(1)}" cy="${yf.toFixed(1)}" r="4" fill="${COULEUR_CERCLES}"/>`
    + `<text x="0" y="${H - 2}" font-size="11.5" fill="#5F6B6D">${pts[0][0]}</text>`
    + `<text x="${W}" y="${H - 2}" font-size="11.5" fill="#5F6B6D" text-anchor="end">${pts[pts.length - 1][0]}</text></svg>`;
}

/* ---------- panneau ---------- */
/* deux listes : le thème, puis les indicateurs de ce thème (le thème se déduit de l'indicateur, l'adresse ne change pas) */
function themesCarte(){ return [...new Set(idsCarte().map(i=>IND[i].t))] }
function optionsTheme(choisi){
  const th = choisi ? IND[choisi].t : '';
  return `<option value="" ${th ? '' : 'selected'}>Aucune analyse (limites communales seules)</option>`
    + themesCarte().map(t=>`<option value="${t}" ${t === th ? 'selected' : ''}>${esc(THEME[t].l)} (${idsCarte().filter(i=>IND[i].t === t).length})</option>`).join('');
}
function optionsInd(choisi){
  return idsCarte().filter(i=>IND[i].t === IND[choisi].t)
    .map(i=>`<option value="${i}" ${i === choisi ? 'selected' : ''}>${IND[i].parent ? '  · ' : ''}${esc(IND[i].l)}</option>`).join('');
}
/* premier indicateur d'un thème : celui qu'on affiche quand on change de thème */
function premierInd(theme){ return idsCarte().find(i=>IND[i].t === theme) }

/* sous la case cochée : catégories d'une couche de lignes, ou remarque (zoom minimal…) */
function sousLegende(k){
  const d = DEF_COUCHES[k] || {};
  const note = d.note ? `<div class="sous-legende muted">${esc(d.note)}</div>` : '';
  if(d.couleurs) return `<div class="sous-legende">${Object.entries(d.couleurs).map(([c, x])=>`<span><i style="background:${x}"></i>${esc((d.libelles || {})[c] || c)}</span>`).join('')}</div>` + note;
  return note;
}

/* pastille de légende d'une couche selon sa nature */
function pictoCouche(k){
  const c = COULEURS_COUCHES[k];
  if(estPoints(k)){
    const cs = Object.values(DEF_COUCHES[k].couleurs || {});
    const fond = cs.length ? `conic-gradient(${cs.map((x, i)=>`${x} ${i * 360 / cs.length}deg ${(i + 1) * 360 / cs.length}deg`).join(',')})` : c;
    return `background:${fond};border-radius:50%;width:12px;border:2px solid #fff;box-shadow:0 0 0 1px ${cs[0] || c}`;
  }
  if(estLignes(k)){
    const cs = Object.values(DEF_COUCHES[k].couleurs || {[k]:c});
    return `height:4px;border-radius:2px;background:linear-gradient(90deg,${cs.map((x, i)=>`${x} ${i * 100 / cs.length}% ${(i + 1) * 100 / cs.length}%`).join(',')})`;
  }
  if(estTuiles(k)) return `background:repeating-linear-gradient(135deg,${c} 0 2px,#fff 2px 5px);border:1px solid ${c}`;
  if(DEF_COUCHES[k]?.couleurs){
    const cs = Object.values(DEF_COUCHES[k].couleurs);
    return `background:linear-gradient(90deg,${cs.map((x, i)=>`${x} ${i * 100 / cs.length}% ${(i + 1) * 100 / cs.length}%`).join(',')});opacity:.85`;
  }
  return `background:${c}33;border:2px solid ${c}`;
}

/* couches regroupées par thème, dans l'ordre des thèmes. Groupes repliés par défaut ; s'ouvrent d'eux-mêmes :
   le groupe du thème de l'indicateur affiché et ceux des thèmes voisins, et tout groupe dont une couche est affichée.
   Un groupe ouvert ou fermé à la main le reste jusqu'au prochain changement de thème. */
const COUCHES_VOISINES = {
  sols:['biodiversite'], agriculture:['biodiversite'], eau:['services', 'littoral'], littoral:['risques'],
  risques:['littoral'], energie:['habitat'],
  tourisme:['littoral', 'patrimoine'], habitat:['patrimoine'],
};
const GROUPES_MANUELS = new Map();      /* groupe → ouvert (true) ou fermé (false) à la main */
const groupesDuTheme = t=>t ? [t, ...(COUCHES_VOISINES[t] || [])] : [];
function groupeOuvert(g, e, actives){
  if(GROUPES_MANUELS.has(g)) return GROUPES_MANUELS.get(g);
  return actives > 0 || groupesDuTheme(e.ind && IND[e.ind]?.t).includes(g);
}
function htmlCouches(e){
  const ordre = D.themes.map(t=>t.id);
  const groupes = [...new Set(clesCouches().map(k=>DEF_COUCHES[k]?.t || 'autre'))]
    .sort((a, b)=>ordre.indexOf(a) - ordre.indexOf(b));
  return groupes.map(g=>{
    const ks = clesCouches().filter(k=>(DEF_COUCHES[k]?.t || 'autre') === g);
    const actives = ks.filter(k=>e.couches.has(k)).length;
    return `<details class="groupe-couches" data-groupe="${g}" ${groupeOuvert(g, e, actives) ? 'open' : ''}>
      <summary>${esc(THEME[g]?.l || 'Autres couches')}${actives ? ` <span class="muted petit">· ${actives} affichée${actives > 1 ? 's' : ''}</span>` : ''}</summary>`
      + ks.map(k=>`<label class="couche">
      <input type="checkbox" data-champ="couche" value="${k}" ${e.couches.has(k) ? 'checked' : ''}>
      <i style="${pictoCouche(k)}"></i>
      ${esc(LIB_COUCHES[k] || k)} <span class="muted petit">${COUCHES[k] ? '(' + COUCHES[k].features.length + ')' : '(en ligne)'}</span></label>`
      + (e.couches.has(k) ? sousLegende(k) : '')).join('')
      + '</details>';
  }).join('');
}
function optionsAnnee(ind, a){
  return ind ? annees(ind).slice().reverse().map(x=>`<option ${x === a ? 'selected' : ''}>${x}</option>`).join('') : '';
}
const LIB_DECOUPAGE = {defaut:'Par défaut', jenks:'Seuils naturels', quantiles:'Quantiles', seuils:'Seuils de référence'};

function panneauCarte(){
  const e = ETAT;
  if(!e.ind) return panneauSansAnalyse(e);
  const ia = IND[e.ind];
  const decoupages = ['defaut', 'jenks', 'quantiles'].concat(ia.seuils.length ? ['seuils'] : []);
  const lecture = `<p style="margin:4px 0"><b>${esc(ia.l)}</b> : ${esc(ia.calc)}.${ia.lect ? ' ' + esc(ia.lect) + '.' : ''}
    <span class="muted">Source : ${esc(SOURCE[ia.src]?.p || '')}</span></p>`;
  /* le découpage en classes ne concerne que les aplats : absent pour les cercles */
  const decoupage = e.rep === 'aplats' && !estCategoriel(e.ind) ? `<label class="champ">Découpage<select data-champ="decoupage">${decoupages.map(d=>`<option value="${d}" ${d === e.decoupage ? 'selected' : ''}>${LIB_DECOUPAGE[d]}${d === 'defaut' ? ' (' + LIB_DECOUPAGE[ia.dec || 'jenks'].toLowerCase() + ')' : ''}</option>`).join('')}</select></label>` : '';
  $('carte-panneau-corps').innerHTML = `
    <div class="groupe-carte">
      <label class="champ">Thème<select data-champ="theme">${optionsTheme(e.ind)}</select></label>
      <label class="champ">Indicateur<select data-champ="ind">${optionsInd(e.ind)}</select></label>
      <div class="ligne"><label class="champ">Année<select data-champ="annee" ${annees(e.ind).length < 2 ? 'disabled' : ''}>${optionsAnnee(e.ind, e.annee)}</select></label>${decoupage}</div>
    </div>
    <div class="carte-legende" id="carte-legende">${htmlLegende(e)}</div>
    <div><div class="eyebrow" style="color:var(--ardoise);margin-bottom:3px">Couches</div>${htmlCouches(e)}</div>
    ${lecture ? `<details><summary>Lecture et méthode</summary><div class="lecture" style="margin-top:6px">${lecture}</div></details>` : ''}
    ${htmlExportsCarte()}`;
  finPanneau(e);
}
const htmlExportsCarte = ()=>`<div class="exports"><button class="btn" id="exp-png" type="button">Exporter (PNG)</button><button class="btn" id="exp-geojson" type="button">Exporter (GeoJSON)</button></div>`;
/* sans analyse : le thème seul (pour revenir à un indicateur), une note, les couches */
function panneauSansAnalyse(e){
  $('carte-panneau-corps').innerHTML = `
    <div class="groupe-carte">
      <label class="champ">Thème<select data-champ="theme">${optionsTheme('')}</select></label>
    </div>
    <div class="carte-legende" id="carte-legende">${htmlLegende(e)}</div>
    <div><div class="eyebrow" style="color:var(--ardoise);margin-bottom:3px">Couches</div>${htmlCouches(e)}</div>
    ${htmlExportsCarte()}`;
  finPanneau(e);
}
function finPanneau(e){
  $('carte-panneau').classList.toggle('replie', e.replie);
  document.body.classList.toggle('panneau-replie', e.replie);
  const b = $('carte-replier');
  b.textContent = e.replie ? 'déplier »' : '« replier';
  if(b.setAttribute) b.setAttribute('aria-expanded', String(!e.replie));
  $('exp-png').addEventListener('click', exporterPng);
  $('exp-geojson').addEventListener('click', exporterGeojson);
  ($('carte-fond').querySelectorAll('button') || []).forEach(b=>b.setAttribute('aria-pressed', String(b.dataset.fond === e.fond)));
}

/* un réglage change : état → adresse → panneau, légende, carte */
function reglerCarte(changement){
  const p = {...paramsCarte(ETAT), ...changement};
  Object.keys(changement).forEach(k=>{ if(changement[k] === '' || changement[k] == null) delete p[k] });
  if('ind' in changement){ delete p.annee; if(p.decoupage === 'seuils') delete p.decoupage }
  ETAT = etatCarte(p);
  memoriser('carte', '', paramsCarte(ETAT));
  panneauCarte();
  dessineCarte();
  /* le tiroir suit l'indicateur et l'année affichés */
  if(ETAT.com) ouvrirTiroir(ETAT.com, ZONES_TIROIR);
}

/* Échap ferme le tiroir, sur la page carte seulement (ETAT survit quand on change de page) */
function echapCarte(ev){
  if(ev.key === 'Escape' && ETAT && ETAT.com && lireAdresse().page === 'carte') fermerTiroir();
}

function ecouteurs(){
  $('carte-panneau-corps').addEventListener('change', ev=>{
    const t = ev.target, ch = t.dataset && t.dataset.champ;
    if(!ch) return;
    if(ch === 'theme'){
      const i = t.value ? premierInd(t.value) : 'aucun';
      if(i){ GROUPES_MANUELS.clear(); reglerCarte({ind: i}) }
      return;
    }
    if(ch === 'couche'){
      const s = new Set(ETAT.couches); t.checked ? s.add(t.value) : s.delete(t.value);
      reglerCarte({couches: [...s].join(',') || 'aucune'});
    } else reglerCarte({[ch]: t.value});
  });
  /* « toggle » ne remonte pas : écouté en capture. Seuls les clics de l'utilisateur sur l'en-tête comptent comme
     choix manuel (le navigateur émet aussi « toggle » quand le panneau est redessiné avec un groupe ouvert) */
  $('carte-panneau-corps').addEventListener('click', ev=>{
    const s = ev.target.closest && ev.target.closest('summary');
    const d = s && s.parentElement;
    if(d && d.dataset && d.dataset.groupe) GROUPES_MANUELS.set(d.dataset.groupe, !d.open);
  });
  $('carte-fond').addEventListener('click', ev=>{
    const f = ev.target.closest && ev.target.closest('button[data-fond]');
    if(f && f.dataset.fond !== ETAT.fond) reglerCarte({fond: f.dataset.fond});
  });
  $('carte-replier').addEventListener('click', ()=>{
    ETAT.replie = !ETAT.replie;
    memoriser('carte', '', paramsCarte(ETAT));
    panneauCarte();
  });
  document.addEventListener('keydown', echapCarte);
}

/* ---------- tiroir ---------- */
let ZONES_TIROIR = [];      /* zonages sous le dernier clic, réaffichés quand un réglage change */
function ouvrirTiroir(code, zones = []){
  ETAT.com = code; ZONES_TIROIR = zones;
  memoriser('carte', '', paramsCarte(ETAT));
  const t = $('carte-tiroir');
  t.innerHTML = htmlTiroir(code, ETAT, zones);
  t.hidden = false;
  $('p-carte').classList.add('tiroir-ouvert');     /* décale la bascule plan / photo et le zoom à gauche du tiroir */
  (t.querySelectorAll('.tiroir-graph') || []).forEach(g=>classement(g, g.dataset.ind, +g.dataset.annee, code, {centre:true, compact:true}));
  const f = $('tiroir-fermer');
  if(f) f.addEventListener('click', fermerTiroir);
  selectionCarte();
}
function fermerTiroir(){
  ETAT.com = '';
  memoriser('carte', '', paramsCarte(ETAT));
  $('carte-tiroir').hidden = true;
  $('p-carte').classList.remove('tiroir-ouvert');
  selectionCarte();
}
function selectionCarte(){
  if(CARTE_PRETE) ['communes-sel-fond', 'communes-sel'].forEach(id=>LMAP.setFilter(id, ['==', ['get', 'code_insee'], ETAT.com || '']));
}

RENDU.carte = function(arg, p){
  const etroit = typeof window !== 'undefined' && window.innerWidth && window.innerWidth < 1000;
  ETAT = etatCarte(etroit && p.panneau === undefined ? {...p, panneau:'replie'} : p);
  if(!$('carte-panneau-corps').dataset.pret){ $('carte-panneau-corps').dataset.pret = 1; ecouteurs() }
  panneauCarte();
  if(ETAT.com) ouvrirTiroir(ETAT.com); else { $('carte-tiroir').hidden = true; $('p-carte').classList.remove('tiroir-ouvert') }
  montreCarte();
};

/* ---------- MapLibre ---------- */
function montreCarte(){
  if(typeof maplibregl === 'undefined') return;
  if(LMAP){ LMAP.resize(); dessineCarte(); return }
  LMAP = new maplibregl.Map({container:'map', style:STYLE_POSITRON, center:[-0.1,49.24], zoom:10.3,
    attributionControl:{compact:true}, canvasContextAttributes:{preserveDrawingBuffer:true}});
  LMAP.addControl(new maplibregl.NavigationControl({showCompass:false}), 'top-right');
  LMAP.addControl(new maplibregl.ScaleControl({unit:'metric'}), 'bottom-right');
  let repli = false;
  const passerEnRepli = ()=>{
    if(CARTE_PRETE || repli) return;
    repli = true;
    LMAP.setStyle(STYLE_VIDE);
    const attente = setInterval(()=>{ if(LMAP.isStyleLoaded()){ clearInterval(attente); ajouteCouches() } }, 100);
  };
  LMAP.on('load', ()=>{ if(!repli) ajouteCouches() });
  LMAP.on('error', e=>{
    const u = String((e.error && (e.error.url || e.error.message)) || '');
    if(!CARTE_PRETE && u.includes('openfreemap')) passerEnRepli();
  });
  setTimeout(passerEnRepli, 8000);
}

/* motif 8 × 8 px de hachures grises pour « donnée absente » */
function motifHachures(){
  const n = 8, data = new Uint8Array(n * n * 4);
  for(let y = 0; y < n; y++) for(let x = 0; x < n; x++){
    const trait = (x + y) % n === 0, o = (y * n + x) * 4;
    [data[o], data[o + 1], data[o + 2], data[o + 3]] = trait ? [0xB9, 0xB4, 0xA8, 255] : [0xF2, 0xF0, 0xEB, 255];
  }
  return {width:n, height:n, data};
}

function ajouteCouches(){
  if(CARTE_PRETE) return;
  const sym = (LMAP.getStyle().layers || []).find(l=>l.type === 'symbol');
  const avant = sym ? sym.id : undefined;
  LMAP.addSource('ign', {type:'raster', tiles:[TUILES_IGN], tileSize:256, maxzoom:19, attribution:'© IGN – Géoplateforme'});
  LMAP.addLayer({id:'ign', type:'raster', source:'ign', layout:{visibility:'none'}}, avant);
  if(!LMAP.hasImage('hachures')) LMAP.addImage('hachures', motifHachures());

  GEO = JSON.parse(JSON.stringify(GEO_COMMUNES));
  PTS = JSON.parse(JSON.stringify(GEO_CENTRES));
  LMAP.addSource('communes', {type:'geojson', data:GEO});
  LMAP.addLayer({id:'communes-aplat', type:'fill', source:'communes',
    paint:{'fill-color':['coalesce',['get','_fill'],ZERO], 'fill-opacity':0.85}}, avant);
  LMAP.addLayer({id:'communes-absent', type:'fill', source:'communes', filter:['==',['get','_absent'],true],
    paint:{'fill-pattern':'hachures', 'fill-opacity':0.9}}, avant);
  LMAP.addLayer({id:'communes-trait', type:'line', source:'communes', paint:{'line-color':'#FFFFFF','line-width':1.2}}, avant);

  /* zonages : aplat léger + contour ; ordre fixe, les plus vastes dessous */
  /* images en ligne (haies…) : au-dessus du fond, sous les communes ; apparaissent à partir de minzoom */
  clesCouches().filter(estTuiles).forEach(k=>{
    const d = DEF_COUCHES[k];
    LMAP.addSource('z-' + k, {type:'raster', tiles:[d.tuiles], tileSize:256, attribution:d.attribution || ''});
    LMAP.addLayer({id:idCouche(k), type:'raster', source:'z-' + k, minzoom:d.minzoom || 0, layout:{visibility:'none'}}, avant);
  });
  Object.keys(COUCHES).filter(k=>!estPoints(k) && !estLignes(k)).forEach(k=>{
    /* zonage à catégories (niveaux de bruit…) : couleur par `cat`, aplat plus soutenu, trait fin */
    const d = DEF_COUCHES[k] || {}, cs = Object.entries(d.couleurs || {});
    const couleur = cs.length ? ['match', ['get', 'cat'], ...cs.flat(), COULEURS_COUCHES[k]] : COULEURS_COUCHES[k];
    LMAP.addSource('z-' + k, {type:'geojson', data:COUCHES[k]});
    LMAP.addLayer({id:'z-' + k + '-aplat', type:'fill', source:'z-' + k, layout:{visibility:'none'},
      paint:{'fill-color':couleur, 'fill-opacity':d.opacite || 0.16}}, avant);
    LMAP.addLayer({id:'z-' + k + '-trait', type:'line', source:'z-' + k, layout:{visibility:'none'},
      paint:{'line-color':couleur, 'line-width':cs.length ? 0.6 : 1.6}}, avant);
  });
  LMAP.addLayer({id:'communes-survol', type:'line', source:'communes', filter:['==',['get','code_insee'],''],
    paint:{'line-color':'#1B211F','line-width':2.5}}, avant);
  /* commune choisie : trait noir sur liseré blanc, lisible sur toutes les teintes et sur la photo */
  LMAP.addLayer({id:'communes-sel-fond', type:'line', source:'communes', filter:['==',['get','code_insee'],''],
    paint:{'line-color':'#FFFFFF','line-width':7}}, avant);
  LMAP.addLayer({id:'communes-sel', type:'line', source:'communes', filter:['==',['get','code_insee'],''],
    paint:{'line-color':'#1B211F','line-width':3.2}}, avant);

  /* cercles proportionnels : grands dessous (circle-sort-key), au-dessus des zonages, sous les ICPE */
  LMAP.addSource('centres', {type:'geojson', data:PTS});
  /* ombre portée très légère : copie décalée, sombre et floue, sous chaque cercle */
  LMAP.addLayer({id:'cercles-ombre', type:'circle', source:'centres', filter:['>',['get','_r'],0],
    paint:{'circle-radius':['+', ['get','_r'], 1], 'circle-color':'#1B211F', 'circle-opacity':0.16,
      'circle-blur':['min', 0.5, ['/', 4, ['max', ['get','_r'], 1]]], 'circle-translate':[1.5, 2]}}, avant);
  LMAP.addLayer({id:'cercles', type:'circle', source:'centres', filter:['>',['get','_r'],0],
    layout:{'circle-sort-key':['-', 0, ['get','_r']]},
    paint:{'circle-radius':['get','_r'], 'circle-color':['coalesce', ['get','_c'], COULEUR_CERCLES], 'circle-opacity':0.55,
      'circle-stroke-color':'#FFFFFF', 'circle-stroke-width':1.2}}, avant);
  /* lignes (aménagements cyclables) : couleur par catégorie, au-dessus des aplats et sous les cercles */
  Object.keys(COUCHES).filter(estLignes).forEach(k=>{
    const cs = DEF_COUCHES[k].couleurs || {};
    LMAP.addSource('z-' + k, {type:'geojson', data:COUCHES[k]});
    LMAP.addLayer({id:idCouche(k), type:'line', source:'z-' + k, layout:{visibility:'none', 'line-cap':'round'},
      paint:{'line-color':['match', ['get', 'cat'], ...Object.entries(cs).flat(), COULEURS_COUCHES[k]],
        'line-width':['interpolate', ['linear'], ['zoom'], 9, 2, 14, 4.5]}}, avant);
  });
  /* couches de points (ICPE, stations de recharge…) : au-dessus de tout, rayon qui grandit avec le zoom */
  Object.keys(COUCHES).filter(estPoints).forEach(k=>{
    LMAP.addSource('z-' + k, {type:'geojson', data:COUCHES[k]});
    const d = DEF_COUCHES[k], cs = Object.entries(d.couleurs || {});
    LMAP.addLayer({id:idCouche(k), type:'circle', source:'z-' + k, layout:{visibility:'none'},
      paint:{'circle-radius':['interpolate', ['linear'], ['zoom'], 9, d.petit ? 2.5 : 4, 14, d.petit ? 5 : 7],
        'circle-color':cs.length ? ['match', ['get', 'cat'], ...cs.flat(), COULEURS_COUCHES[k]] : COULEURS_COUCHES[k],
        'circle-stroke-color':'#fff', 'circle-stroke-width':d.petit ? 0.6 : 2}});
  });

  /* survol : un point de couche affichée a la priorité, puis un cercle qui déborde sur la commune voisine */
  let survolee = '';
  const survol = (code, ev, html)=>{
    if(code !== survolee){ survolee = code; LMAP.setFilter('communes-survol', ['==',['get','code_insee'],code]) }
    LMAP.getCanvas().style.cursor = code || html ? 'pointer' : '';
    html ? tipCarte(ev, html) : code ? tipCarte(ev, htmlSurvol(code, ETAT)) : tipCarteOff();
  };
  LMAP.on('mousemove', e=>{
    const pts = htmlSurvolPoints(e.point);
    if(pts) return survol('', e.originalEvent, pts);
    const f = LMAP.queryRenderedFeatures(e.point, {layers:['cercles']})[0]
      || LMAP.queryRenderedFeatures(e.point, {layers:['communes-aplat']})[0];
    survol(f ? f.properties.code_insee : '', e.originalEvent);
  });
  LMAP.getCanvas().addEventListener('mouseleave', ()=>survol(''));
  LMAP.on('movestart', tipCarteOff);
  LMAP.on('click', e=>{ tipCarteOff(); clicCarte(e) });
  CARTE_PRETE = true;
  cadre();
  dessineCarte();
}

/* infobulle collée au pointeur, retournée près des bords */
function tipCarte(ev, html){
  const t = $('carte-tip');
  t.innerHTML = html; t.style.opacity = 1;
  const r = t.getBoundingClientRect();
  let x = ev.clientX + 14, y = ev.clientY - 10;
  if(x + r.width > innerWidth - 8) x = ev.clientX - r.width - 14;
  if(y + r.height > innerHeight - 8) y = innerHeight - r.height - 8;
  t.style.left = x + 'px'; t.style.top = y + 'px';
}
function tipCarteOff(){ $('carte-tip').style.opacity = 0 }

/* infobulle des couches de points affichées sous le pointeur (trois au plus), ou '' */
function htmlSurvolPoints(pt){
  const ids = Object.keys(COUCHES).filter(estPoints).map(idCouche)
    .filter(id=>LMAP.getLayer(id) && LMAP.getLayoutProperty(id, 'visibility') === 'visible');
  if(!ids.length) return '';
  /* marge de quelques pixels : les points sont petits */
  const trouves = LMAP.queryRenderedFeatures([[pt.x - 4, pt.y - 4], [pt.x + 4, pt.y + 4]], {layers:ids});
  const vus = new Set(), items = [];
  trouves.forEach(z=>{
    const p = z.properties, cle = z.layer.id + (p.aiot || p.id || p.nom || JSON.stringify(z.geometry.coordinates));
    if(vus.has(cle)) return; vus.add(cle);
    items.push({k:z.layer.id.replace(/^z-/, '').replace(/-points$/, ''), p:propsCouche(p)});
  });
  if(!items.length) return '';
  /* le nom de la couche n'est répété que lorsqu'elle change */
  const html = items.slice(0, 3).map((it, i)=>(i ? '<hr class="tip-sep">' : '')
    + (i && items[i - 1].k === it.k ? '' : `<div class="tip-couche">${esc(LIB_COUCHES[it.k] || it.k)}</div>`)
    + `<div class="tip-point">${DEF_COUCHES[it.k].infobulle(it.p)}</div>`).join('');
  const reste = items.length - 3;
  return html + (reste > 0 ? `<div class="tip-ctx" style="margin-top:4px">+ ${reste} autre${reste > 1 ? 's' : ''} à proximité</div>` : '');
}

/* queryRenderedFeatures rend les tableaux (lignes, domaines…) en texte JSON : on les relit */
function propsCouche(p){
  return Object.fromEntries(Object.entries(p).map(([c, v])=>{
    if(typeof v === 'string' && v[0] === '['){ try { return [c, JSON.parse(v)] } catch(_){} }
    return [c, v];
  }));
}

function clicCarte(e){
  const couches = Object.keys(COUCHES).map(idCouche)
    .filter(id=>LMAP.getLayer(id) && LMAP.getLayoutProperty(id, 'visibility') === 'visible');
  const trouves = couches.length ? LMAP.queryRenderedFeatures(e.point, {layers:couches}) : [];
  const vus = new Set(), zones = [];
  trouves.forEach(z=>{
    const p = z.properties, cle = (p.id_mnhn || p.aiot || p.id || p.nom) + z.layer.id;
    if(vus.has(cle)) return; vus.add(cle);
    const k = z.layer.id.replace(/^z-/, '').replace(/-(points|aplat|trait)$/, '');
    /* fiche détaillée au clic quand la couche en a une, sinon l'infobulle du survol */
    zones.push((DEF_COUCHES[k]?.fiche || DEF_COUCHES[k]?.infobulle || DEF_SURFACE)(propsCouche(p)));
  });
  const com = LMAP.queryRenderedFeatures(e.point, {layers:['cercles']})[0]
    || LMAP.queryRenderedFeatures(e.point, {layers:['communes-aplat']})[0];
  if(com) ouvrirTiroir(com.properties.code_insee, zones);
  else if(zones.length) new maplibregl.Popup({maxWidth:'300px'}).setLngLat(e.lngLat).setHTML(zones.join('<hr style="border:0;border-top:1px solid #eee;margin:6px 0">')).addTo(LMAP);
}

/* emprise du territoire [[ouest, sud], [est, nord]] */
function bornesTerritoire(){
  let w = 180, s = 90, e = -180, n = -90;
  const parcours = c=>{ if(typeof c[0] === 'number'){ w = Math.min(w,c[0]); e = Math.max(e,c[0]); s = Math.min(s,c[1]); n = Math.max(n,c[1]) } else c.forEach(parcours) };
  GEO_COMMUNES.features.forEach(f=>parcours(f.geometry.coordinates));
  return [[w, s], [e, n]];
}
function cadre(){
  /* marge à gauche pour le panneau flottant */
  const gauche = ETAT && !ETAT.replie && LMAP.getContainer().clientWidth >= 1000 ? 310 : 24;
  LMAP.fitBounds(bornesTerritoire(), {padding:{top:24, bottom:24, left:gauche, right:24}, duration:0});
}

function dessineCarte(){
  $('carte-legende').innerHTML = htmlLegende(ETAT);
  if(!CARTE_PRETE) return;
  const e = ETAT;
  CLASSES = e.aplats ? classesInd(e.aplats, e.an_a, e.decoupage) : [];
  GEO.features.forEach(f=>{
    const v = e.aplats ? val(e.aplats, f.properties.code_insee, e.an_a) : null;
    f.properties._fill = e.aplats ? couleurDe(v, CLASSES) : ZERO;
    f.properties._absent = !!e.aplats && v == null;
  });
  PTS.features.forEach(f=>{
    const v = e.cercles ? val(e.cercles, f.properties.code_insee, e.an_c) : null;
    f.properties._r = e.cercles ? rayon(e.cercles, v) : 0;
    f.properties._c = e.cercles && signe(e.cercles) ? COULEURS_SIGNE[v < 0 ? 'neg' : 'pos'] : COULEUR_CERCLES;
  });
  LMAP.getSource('communes').setData(GEO);
  LMAP.getSource('centres').setData(PTS);
  const ortho = e.fond === 'ortho';
  LMAP.setLayoutProperty('ign', 'visibility', ortho ? 'visible' : 'none');
  LMAP.setPaintProperty('communes-aplat', 'fill-opacity', !e.ind ? 0 : ortho ? (e.aplats ? 0.55 : 0) : 0.85);
  /* limites communales : blanches sur la photo, gris ardoise sur le plan clair (le blanc s'y perdait) */
  LMAP.setPaintProperty('communes-trait', 'line-color', ortho ? '#FFFFFF' : '#7A8587');
  LMAP.setPaintProperty('communes-trait', 'line-width', ortho || !e.ind ? 1.2 : 0.9);
  clesCouches().forEach(k=>{
    const vis = e.couches.has(k) ? 'visible' : 'none';
    (estPoints(k) || estLignes(k) || estTuiles(k) ? [idCouche(k)] : ['z-' + k + '-aplat', 'z-' + k + '-trait'])
      .forEach(id=>LMAP.getLayer(id) && LMAP.setLayoutProperty(id, 'visibility', vis));
  });
  selectionCarte();
}

/* ---------- exports ---------- */
function nomExport(e, ext){ return e.ind ? `carte_${e.ind}_${e.annee}.${ext}` : `carte_communes.${ext}` }

function proprietesExport(code, e){
  if(!e.ind) return {code_insee:code, commune:D.communes[code]};
  const ind = e.ind, a = e.annee;
  return {code_insee:code, commune:D.communes[code], indicateur:ind, libelle:IND[ind].l, annee:a,
    valeur:val(ind, code, a), ...(estCategoriel(ind) ? {categorie:categorie(ind, val(ind, code, a))?.lib || null} : {}),
    unite:IND[ind].u, statut:statut(ind, code, a), source:SOURCE[IND[ind].src]?.p || ''};
}

function exporterGeojson(){
  const fc = {type:'FeatureCollection', features:GEO_COMMUNES.features.map(f=>({type:'Feature', geometry:f.geometry,
    properties:proprietesExport(f.properties.code_insee, ETAT)}))};
  telecharger(nomExport(ETAT, 'geojson'), JSON.stringify(fc), 'application/geo+json');
}

/* cadrage de l'export, en pixels du canevas de la carte : l'emprise du territoire et une marge, élargie à gauche
   jusqu'à ce que la pile des légendes (en bas à gauche) ne recouvre plus aucune commune. Une partie du territoire
   hors de l'écran (carte zoomée) : on garde ce qui est affiché. {g, h, w, hh} = gauche, haut, largeur, hauteur */
function cadrageExport(x, li, lc, k){
  const carte = LMAP.getCanvas(), Wc = carte.width, Hc = carte.height, m = 16 * k;
  const [[o, s], [e, n]] = bornesTerritoire();
  const pts = [[o, s], [o, n], [e, s], [e, n]].map(p=>LMAP.project(p));
  let g = Math.max(0, Math.min(...pts.map(p=>p.x)) * k - m), d = Math.min(Wc, Math.max(...pts.map(p=>p.x)) * k + m);
  let h = Math.max(0, Math.min(...pts.map(p=>p.y)) * k - m), b = Math.min(Hc, Math.max(...pts.map(p=>p.y)) * k + m);
  if(d - g < 50 * k || b - h < 50 * k) return {g:0, h:0, w:Wc, hh:Hc};      /* territoire hors de la vue */
  /* taille minimale : de quoi loger le titre, le logo et les légendes */
  const etendre = (a, z, min, max)=>{
    if(z - a >= min) return [a, z];
    const c = (a + z) / 2; a = Math.max(0, c - min / 2); z = Math.min(max, a + min); return [Math.max(0, z - min), z];
  };
  [g, d] = etendre(g, d, Math.min(Wc, 640 * k), Wc);
  [h, b] = etendre(h, b, Math.min(Hc, 400 * k), Hc);
  const leg = dessinerLegendes(x, li, lc, 0, 0, k, b - h - 24 * k, true);
  if(leg.w){
    const communes = LMAP.getLayer('communes-aplat') ? ['communes-aplat'] : [];
    for(let i = 0; i < 80 && g > 0 && communes.length; i++){
      const zone = [[(g + 12 * k) / k, (b - 12 * k - leg.h) / k], [(g + 24 * k + leg.w) / k, (b - 12 * k) / k]];   /* 12 px d'air à droite */
      if(!LMAP.queryRenderedFeatures(zone, {layers:communes}).length) break;
      g = Math.max(0, g - 16 * k);
    }
  }
  return {g:Math.round(g), h:Math.round(h), w:Math.round(d - g), hh:Math.round(b - h)};
}

/* PNG : bandeau-titre avec le logo à droite, carte recadrée sur le territoire, légendes empilées en bas à gauche
   (indicateur au-dessus, couches dessous), échelle en bas à droite, flèche du nord en haut à droite, pied avec les sources */
function exporterPng(){
  if(!CARTE_PRETE) return;
  LMAP.once('render', ()=>{
    try{
      const carte = LMAP.getCanvas(), k = carte.width / carte.clientWidth || 1;
      const couches = [...ETAT.couches].map(k=>LIB_COUCHES[k] || k);
      const titres = ETAT.ind ? [`${IND[ETAT.ind].l} (${ETAT.annee})`]
        : [couches.length ? couches.slice(0, 3).join(' · ') + (couches.length > 3 ? ` (+ ${couches.length - 3})` : '') : 'Communes de NCPA'];
      const li = lignesLegende(ETAT), lc = lignesCouches(ETAT, LMAP.getZoom());
      const c = document.createElement('canvas'), x = c.getContext('2d');
      const z = cadrageExport(x, li, lc, k);
      const tete = (30 + 20 * titres.length) * k, pied = 26 * k, W = z.w, H = z.hh + tete + pied;
      c.width = W; c.height = H;
      const police = (t, g = false)=>{ x.font = `${g ? '600 ' : ''}${t * k}px Calibri, "Segoe UI", Carlito, sans-serif` };
      x.fillStyle = '#FFFFFF'; x.fillRect(0, 0, W, H);
      x.fillStyle = '#B91E27'; x.fillRect(0, 0, W, 4 * k);
      /* logo de la collectivité (image embarquée en data URI : le canvas reste exportable) */
      const logo = document.querySelector('.logo img');
      let largLogo = 0;
      if(logo && logo.complete && logo.naturalWidth){
        const hl = Math.min(tete - 16 * k, 44 * k), wl = hl * logo.naturalWidth / logo.naturalHeight;
        x.drawImage(logo, W - wl - 14 * k, (tete - hl) / 2 + 2 * k, wl, hl);
        largLogo = wl + 24 * k;
      }
      const largTexte = W - 28 * k - largLogo;
      x.fillStyle = '#1B211F'; police(16, true);
      titres.forEach((t, i)=>x.fillText(t, 14 * k, (24 + 20 * i) * k, largTexte));
      x.fillStyle = '#5F6B6D'; police(12); x.fillText(`Normandie-Cabourg-Pays d'Auge · ${CODES.length} communes`, 14 * k, tete - 10 * k, largTexte);
      x.drawImage(carte, z.g, z.h, z.w, z.hh, 0, tete, z.w, z.hh);
      dessinerLegendes(x, li, lc, 12 * k, tete + z.hh - 12 * k, k, z.hh - 24 * k);
      dessinerEchelle(x, W - 14 * k, tete + z.hh - 12 * k, k, z.w / k);
      dessinerNord(x, W - 22 * k, tete + 14 * k, k, LMAP.getBearing());
      const sources = ETAT.ind ? SOURCE[IND[ETAT.ind].src]?.p || '' : '';
      const attributions = [...ETAT.couches].map(k=>DEF_COUCHES[k]?.tuiles && DEF_COUCHES[k].attribution).filter(Boolean);
      x.fillStyle = '#5F6B6D'; police(11);
      x.fillText(`Sources : ${sources ? sources + ' · ' : ''}${attributions.length ? attributions.join(', ') + ' · ' : ''}fond © OpenFreeMap, © contributeurs OpenStreetMap${ETAT.fond === 'ortho' ? ', © IGN' : ''} · Observatoire environnemental NCPA, ${BUILD.date}`, 14 * k, H - 9 * k, W - 28 * k);
      telecharger(nomExport(ETAT, 'png'), c.toDataURL('image/png'));
    }catch(err){ alert('Export impossible : le fond de carte ne l\'autorise pas (' + err.message + ').') }
  });
  LMAP.triggerRepaint();
}

/* forme de la pastille d'une couche dans la légende exportée, comme sur la carte */
const formeCouche = k=>estPoints(k) ? 'point' : estLignes(k) ? 'ligne' : estTuiles(k) ? 'tuile' : 'surface';

/* lignes de la légende des couches affichées : une ligne par couche, ou son nom suivi de ses catégories */
function lignesCouches(e, zoom = Infinity){
  const ks = clesCouches().filter(k=>e.couches.has(k));
  if(!ks.length) return [];
  const lignes = [{t:'titre', s:'Couches'}];
  ks.forEach(k=>{
    const d = DEF_COUCHES[k] || {}, f = formeCouche(k), lib = LIB_COUCHES[k] || k;
    const cache = d.minzoom && zoom < d.minzoom ? ' (non visible à cette échelle)' : '';
    if(d.couleurs){
      lignes.push({t:'sous-titre', s:lib + cache});
      Object.entries(d.couleurs).forEach(([cat, c])=>lignes.push({t:'classe', f, c, s:(d.libelles || {})[cat] || cat, retrait:true}));
    } else lignes.push({t:'classe', f, c:COULEURS_COUCHES[k], s:lib + cache});
  });
  return lignes;
}

/* lignes de la légende exportée, mêmes informations que htmlLegende() : partiel, communes sans donnée */
function lignesLegende(e){
  const lignes = [];
  const ncpa = (ind, an)=>`NCPA : ${fmtU(ind, val(ind, NCPA, an))}${statut(ind, NCPA, an) ? ' (' + statut(ind, NCPA, an) + ')' : ''}`;
  if(e.cercles){
    const vs = valeursLegende(vmaxInd(e.cercles), IND[e.cercles].d === 0);
    const absentes = valeursCommunes(e.cercles, e.an_c).filter(v=>v[1] == null).length;
    lignes.push({t:'titre', s:`${IND[e.cercles].c}${unite(e.cercles) ? ' (' + unite(e.cercles) + ')' : ''}, ${e.an_c}`});
    if(vs.length) lignes.push({t:'cercles', vs, h:2 * rayon(e.cercles, vs[0]) + 6});
    if(signe(e.cercles)) ['pos', 'neg'].forEach(k=>lignes.push({t:'classe', c:COULEURS_SIGNE[k], s:libellesSigne(e.cercles)[k]}));
    if(absentes) lignes.push({t:'texte', s:`${absentes} commune${absentes > 1 ? 's' : ''} sans donnée`});
    lignes.push({t:'texte', s:ncpa(e.cercles, e.an_c)});
  }
  if(e.aplats){
    lignes.push({t:'titre', s:`${IND[e.aplats].c}${unite(e.aplats) ? ' (' + unite(e.aplats) + ')' : ''}, ${e.an_a}`});
    classesInd(e.aplats, e.an_a, e.decoupage).forEach(c=>lignes.push({t:'classe', c:c.couleur,
      s:c.zero ? '0' : (c.lib || intervalle(e.aplats, c)) + (c.cat ? ` (${c.n})` : '')}));
    const absentes = valeursCommunes(e.aplats, e.an_a).filter(v=>v[1] == null).length;
    if(absentes) lignes.push({t:'classe', c:'hachures', s:`Donnée absente (${absentes})`});
    lignes.push({t:'texte', s:estCategoriel(e.aplats) ? 'Entre parenthèses : nombre de communes' : ncpa(e.aplats, e.an_a)});
  }
  return lignes;
}

/* pastille 18 × 11 px d'une ligne de légende exportée, selon la forme : aplat (classes), hachures (donnée absente),
   point, ligne, image en ligne (tuile) ou zonage (surface) ; (bx, by) = coin supérieur gauche */
function dessinerPastille(x, l, bx, by, k){
  const w = 18 * k, h = 11 * k;
  x.save(); x.lineWidth = k;
  if(l.c === 'hachures' || l.f === 'tuile'){
    x.beginPath(); x.rect(bx, by, w, h); x.clip();
    x.fillStyle = l.c === 'hachures' ? ABSENT : '#FFFFFF'; x.fillRect(bx, by, w, h);
    x.strokeStyle = l.c === 'hachures' ? '#B9B4A8' : l.c; x.lineWidth = l.c === 'hachures' ? k : 1.6 * k;
    for(let i = -11; i < 18; i += 4){ x.beginPath(); x.moveTo(bx + i * k, by + h); x.lineTo(bx + (i + 11) * k, by); x.stroke() }
    if(l.f === 'tuile'){ x.lineWidth = k; x.strokeRect(bx, by, w, h) }
  } else if(l.f === 'point'){
    x.beginPath(); x.arc(bx + w / 2, by + h / 2, 5 * k, 0, 2 * Math.PI);
    x.fillStyle = l.c; x.fill(); x.strokeStyle = '#FFFFFF'; x.lineWidth = 1.5 * k; x.stroke();
    x.beginPath(); x.arc(bx + w / 2, by + h / 2, 5.8 * k, 0, 2 * Math.PI); x.strokeStyle = 'rgba(0,0,0,.25)'; x.lineWidth = .6 * k; x.stroke();
  } else if(l.f === 'ligne'){
    x.beginPath(); x.moveTo(bx + 1.5 * k, by + h / 2); x.lineTo(bx + w - 1.5 * k, by + h / 2);
    x.strokeStyle = l.c; x.lineWidth = 3.5 * k; x.lineCap = 'round'; x.stroke();
  } else if(l.f === 'surface'){
    /* catégorie d'un zonage : teinte soutenue ; zonage simple : aplat léger et contour, comme sur la carte */
    x.globalAlpha = l.retrait ? .7 : .22; x.fillStyle = l.c; x.fillRect(bx, by, w, h);
    x.globalAlpha = 1; x.strokeStyle = l.c; x.lineWidth = (l.retrait ? 1 : 1.8) * k; x.strokeRect(bx, by, w, h);
  } else {
    x.fillStyle = l.c; x.fillRect(bx, by, w, h);
    x.strokeStyle = 'rgba(0,0,0,.15)'; x.strokeRect(bx, by, w, h);     /* teinte blanche */
  }
  x.restore();
}

/* cadre de légende dessiné en 2D ; (x0, bas) = coin inférieur gauche. Au-delà de hMax de haut, les lignes passent
   sur une colonne de plus. mesure = true : rien n'est dessiné, renvoie seulement {w, h} */
function dessinerCadre(x, lignes, x0, bas, k, hMax = Infinity, mesure = false, wMin = 0){
  const haut = l=>(l.t === 'cercles' ? l.h : 17) * k;
  const retrait = l=>l.retrait ? 10 * k : 0;
  const police = l=>`${l.t === 'titre' ? '600 ' : ''}${12 * k}px Calibri, "Segoe UI", sans-serif`;
  const largeur = l=>{ x.font = police(l); return x.measureText(l.s || '').width + retrait(l) + (l.t === 'classe' ? 34 : 20) * k };
  /* répartition en colonnes : un nom de couche ne reste pas seul en bas de colonne */
  const cols = [[]];
  let hc = 0;
  lignes.forEach((l, i)=>{
    const suite = l.t === 'sous-titre' && lignes[i + 1] ? haut(lignes[i + 1]) : 0;
    if(cols[cols.length - 1].length && hc + haut(l) + suite > hMax - 16 * k){ cols.push([]); hc = 0 }
    cols[cols.length - 1].push(l); hc += haut(l);
  });
  const lc = cols.map(c=>Math.max(cols.length > 1 ? 120 * k : 160 * k, ...c.map(largeur)));
  const ecart = wMin - lc.reduce((s, w)=>s + w, 0);
  if(ecart > 0) lc[lc.length - 1] += ecart;     /* même largeur que le cadre voisin de la pile */
  const W = lc.reduce((s, w)=>s + w, 0), H = Math.max(...cols.map(c=>c.reduce((s, l)=>s + haut(l), 0))) + 16 * k;
  if(mesure) return {w:W, h:H};
  x.fillStyle = 'rgba(255,255,255,.95)'; x.strokeStyle = '#E2DED5'; x.lineWidth = k;
  x.fillRect(x0, bas - H, W, H); x.strokeRect(x0, bas - H, W, H);
  let xc = x0;
  cols.forEach((col, ic)=>{
    let y = bas - H + 8 * k;
    col.forEach(l=>{
      const h = haut(l), xl = xc + retrait(l);
      if(l.t === 'cercles'){
        const R = rayon(ETAT.cercles, l.vs[0]) * k, cx = xl + 10 * k + R;
        l.vs.forEach(v=>{ const r = rayon(ETAT.cercles, v) * k, cy = y + h - 3 * k - r;
          x.beginPath(); x.arc(cx, cy, r, 0, 2 * Math.PI); x.fillStyle = 'rgba(42,111,127,.55)'; x.fill(); x.strokeStyle = '#fff'; x.stroke();
          x.fillStyle = '#5F6B6D'; x.font = `${11 * k}px Calibri, sans-serif`; x.fillText(fmt(v), cx + R + 6 * k, cy - r + 4 * k) });
      } else if(l.t === 'classe'){
        dessinerPastille(x, l, xl + 10 * k, y + 3 * k, k);
        x.fillStyle = '#1B211F'; x.font = police(l); x.fillText(l.s, xl + 34 * k, y + 13 * k);
      } else {
        x.fillStyle = l.t === 'texte' ? '#5F6B6D' : '#1B211F';
        x.font = police(l); x.fillText(l.s, xl + 10 * k, y + 13 * k);
      }
      y += h;
    });
    xc += lc[ic];
  });
  return {w:W, h:H};
}

/* pile des légendes, même largeur : indicateur au-dessus, couches dessous ; (x0, bas) = coin inférieur gauche.
   Trop haute pour hMax, la légende des couches passe sur plusieurs colonnes. Renvoie {w, h} */
function dessinerLegendes(x, li, lc, x0, bas, k, hMax, mesure = false){
  const ecart = 8 * k;
  const mi = li.length ? dessinerCadre(x, li, 0, 0, k, hMax, true) : {w:0, h:0};
  const hc = Math.max(hMax - (mi.h ? mi.h + ecart : 0), 80 * k);
  const mc = lc.length ? dessinerCadre(x, lc, 0, 0, k, hc, true) : {w:0, h:0};
  const w = Math.max(mi.w, mc.w), h = mi.h + mc.h + (mi.h && mc.h ? ecart : 0);
  if(mesure) return {w, h};
  if(lc.length) dessinerCadre(x, lc, x0, bas, k, hc, false, w);
  if(li.length) dessinerCadre(x, li, x0, bas - (mc.h ? mc.h + ecart : 0), k, hMax, false, w);
  return {w, h};
}

/* échelle graphique discrète : longueur ronde proche de 90 px, mesurée au centre de la carte ; (droite, bas) = coin */
function dessinerEchelle(x, droite, bas, k, largeurCss){
  const lat = LMAP.getCenter().lat;
  const mpp = 40075016.686 * Math.cos(lat * Math.PI / 180) / (512 * Math.pow(2, LMAP.getZoom()));    /* mètres par px CSS */
  const cible = Math.min(90, largeurCss / 5) * mpp, p = Math.pow(10, Math.floor(Math.log10(cible)));
  const d = [5, 2, 1].map(m=>m * p).find(v=>v <= cible) || p;
  const w = d / mpp * k, lib = d >= 1000 ? `${fmt(d / 1000)} km` : `${fmt(d)} m`;
  const g = droite - w, y = bas - 4 * k;
  x.save(); x.lineCap = 'square';
  /* liseré blanc dessous, trait gris ardoise dessus : lisible sur le plan comme sur la photo */
  [['rgba(255,255,255,.85)', 3.5 * k], ['#3F4A4C', 1.2 * k]].forEach(([c, e])=>{
    x.strokeStyle = c; x.lineWidth = e; x.beginPath();
    x.moveTo(g, y - 5 * k); x.lineTo(g, y); x.lineTo(droite, y); x.lineTo(droite, y - 5 * k); x.stroke();
  });
  x.font = `${11 * k}px Calibri, "Segoe UI", sans-serif`; x.textAlign = 'center';
  x.lineWidth = 3 * k; x.strokeStyle = 'rgba(255,255,255,.85)'; x.lineJoin = 'round';
  x.strokeText(lib, g + w / 2, y - 5 * k); x.fillStyle = '#3F4A4C'; x.fillText(lib, g + w / 2, y - 5 * k);
  x.restore();
}

/* flèche du nord discrète, tournée selon l'orientation de la carte ; (cx, haut) = centre haut du « N » */
function dessinerNord(x, cx, haut, k, cap = 0){
  x.save();
  x.translate(cx, haut + 22 * k); x.rotate(-cap * Math.PI / 180);
  const pointe = [[0, -12], [5, 6], [0, 2], [-5, 6]];
  x.beginPath(); pointe.forEach(([px, py], i)=>x[i ? 'lineTo' : 'moveTo'](px * k, py * k)); x.closePath();
  x.lineJoin = 'round'; x.lineWidth = 3 * k; x.strokeStyle = 'rgba(255,255,255,.85)'; x.stroke();
  x.fillStyle = '#3F4A4C'; x.fill();
  x.font = `600 ${11 * k}px Calibri, "Segoe UI", sans-serif`; x.textAlign = 'center';
  x.lineWidth = 3 * k; x.strokeText('N', 0, -15 * k); x.fillText('N', 0, -15 * k);
  x.restore();
}
