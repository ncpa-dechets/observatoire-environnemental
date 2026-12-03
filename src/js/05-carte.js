/* ==========================================================================
   05. CARTE — MapLibre GL
   Fond : OpenFreeMap Positron par défaut, orthophoto IGN en bascule.
   Hors connexion, le fond se replie sur un aplat neutre : communes et couches,
   embarquées dans le fichier, restent affichées.
   ========================================================================== */
let LMAP = null, CARTE_PRETE = false, GEO = null, CLASSES = [];
const CARTE = {theme:'biodiversite', ind:'part_znieff1', annee:null, fond:'plan', couches:new Set(['znieff1'])};
const STYLE_POSITRON = 'https://tiles.openfreemap.org/styles/positron';
const STYLE_VIDE = {version:8, sources:{}, layers:[{id:'aplat', type:'background', paint:{'background-color':'#F2F0EB'}}]};
const TUILES_IGN = 'https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0'
  + '&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&FORMAT=image/jpeg'
  + '&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}';

/* ---------- état de la carte ↔ adresse (fonctions pures) ----------
   #carte?aplats=…&an_a=…&cercles=…&an_c=…&decoupage=…&fond=…&couches=…&com=…&panneau=replie
   Ancien format accepté : ind=X&annee=A range X selon sa représentation, l'autre emplacement à « aucun ». */
const CARTE_DEFAUT = {aplats:'part_znieff1', couches:['znieff1']};
const DECOUPAGES = ['defaut', 'jenks', 'quantiles', 'seuils'];

/* indicateurs d'une représentation, chaque parent suivi de ses détails */
function idsPour(rep){
  return IDS.filter(i=>!IND[i].parent).flatMap(i=>[i, ...enfants(i)]).filter(i=>IND[i].rep === rep);
}

function etatCarte(p = {}){
  const valide = (id, rep)=>IND[id] && IND[id].rep === rep && annees(id).length > 0;
  const annee = (id, a)=>id && annees(id).includes(+a) ? +a : (id ? derniere(id) : null);
  let aplats = CARTE_DEFAUT.aplats, cercles = '', an_a = p.an_a, an_c = p.an_c;
  if(p.ind && IND[p.ind]){
    if(IND[p.ind].rep === 'aplats'){ aplats = p.ind; an_a = p.annee } else { aplats = ''; cercles = p.ind; an_c = p.annee }
  }
  if(p.aplats === 'aucun') aplats = '';
  else if(p.aplats && valide(p.aplats, 'aplats')) aplats = p.aplats;
  if(p.cercles && valide(p.cercles, 'cercles')) cercles = p.cercles;
  let decoupage = DECOUPAGES.includes(p.decoupage) ? p.decoupage : 'defaut';
  if(decoupage === 'seuils' && !(aplats && IND[aplats].seuils.length)) decoupage = 'defaut';
  return {aplats, an_a:annee(aplats, an_a), cercles, an_c:annee(cercles, an_c), decoupage,
    fond: p.fond === 'ortho' ? 'ortho' : 'plan',
    couches: new Set(p.couches === undefined ? CARTE_DEFAUT.couches : p.couches.split(',').filter(k=>COUCHES[k])),
    com: D.communes[p.com] ? p.com : '', replie: p.panneau === 'replie'};
}

function paramsCarte(e){
  const p = {};
  if(e.aplats !== CARTE_DEFAUT.aplats) p.aplats = e.aplats || 'aucun';
  if(e.aplats && e.an_a !== derniere(e.aplats)) p.an_a = e.an_a;
  if(e.cercles) p.cercles = e.cercles;
  if(e.cercles && e.an_c !== derniere(e.cercles)) p.an_c = e.an_c;
  if(e.decoupage !== 'defaut') p.decoupage = e.decoupage;
  if(e.fond !== 'plan') p.fond = e.fond;
  const c = [...e.couches];
  if(c.join(',') !== CARTE_DEFAUT.couches.join(',')) p.couches = c.join(',') || 'aucune';
  if(e.com) p.com = e.com;
  if(e.replie) p.panneau = 'replie';
  return p;
}

function optionsCarte(){
  const themes = [...new Set(IDS.map(i=>IND[i].t))];
  $('carte-theme').innerHTML = themes.map(t=>`<option value="${t}">${esc(THEME[t].l)}</option>`).join('');
  $('carte-theme').value = CARTE.theme;
  const ids = IDS.filter(i=>IND[i].t === CARTE.theme);
  $('carte-ind').innerHTML = ids.map(i=>`<option value="${i}">${esc(IND[i].l)}</option>`).join('');
  $('carte-ind').value = CARTE.ind;
  const an = annees(CARTE.ind);
  $('carte-annee').innerHTML = an.slice().reverse().map(a=>`<option>${a}</option>`).join('');
  $('carte-annee').value = CARTE.annee;
  $('carte-annee').disabled = an.length < 2;
  $('carte-fond').value = CARTE.fond;
  $('carte-couches').innerHTML = Object.keys(COUCHES).map(k=>{
    const n = COUCHES[k].features.length;
    return `<label class="couche"><input type="checkbox" value="${k}" ${CARTE.couches.has(k) ? 'checked' : ''}>
      <i style="${k === 'icpe' ? `background:${COULEURS_COUCHES[k]};border-radius:50%;width:12px` : `background:${COULEURS_COUCHES[k]}33;border:2px solid ${COULEURS_COUCHES[k]}`}"></i>
      ${esc(LIB_COUCHES[k])} <span class="muted petit">(${n})</span></label>`;
  }).join('');
  const i = IND[CARTE.ind];
  $('carte-lecture').innerHTML = `<b>${esc(i.l)}</b><br>${esc(i.calc)}.${i.lect ? '<br>' + esc(i.lect) + '.' : ''}
    <br><span class="muted">Source : ${esc(SOURCE[i.src]?.p || '')}</span>`;
}

function regler(changement){
  Object.assign(CARTE, changement);
  if(changement.theme && !changement.ind) CARTE.ind = IDS.find(i=>IND[i].t === CARTE.theme);
  if(!annees(CARTE.ind).includes(+CARTE.annee)) CARTE.annee = derniere(CARTE.ind);
  memoriser('carte', '', {ind:CARTE.ind, annee:CARTE.annee, fond:CARTE.fond === 'plan' ? '' : CARTE.fond,
                          couches:[...CARTE.couches].join(',') || 'aucune'});
  optionsCarte();
  dessineCarte();
}

RENDU.carte = function(arg, p){
  if(p.ind && IND[p.ind]){ CARTE.ind = p.ind; CARTE.theme = IND[p.ind].t }
  CARTE.annee = p.annee && annees(CARTE.ind).includes(+p.annee) ? +p.annee : derniere(CARTE.ind);
  if(p.fond) CARTE.fond = p.fond;
  if(p.couches !== undefined) CARTE.couches = new Set(p.couches.split(',').filter(k=>COUCHES[k]));
  optionsCarte();
  if(!$('carte-theme').dataset.pret){
    $('carte-theme').dataset.pret = 1;
    $('carte-theme').addEventListener('change', e=>regler({theme:e.target.value}));
    $('carte-ind').addEventListener('change', e=>regler({ind:e.target.value}));
    $('carte-annee').addEventListener('change', e=>regler({annee:+e.target.value}));
    $('carte-fond').addEventListener('change', e=>regler({fond:e.target.value}));
    $('carte-couches').addEventListener('change', e=>{
      const s = new Set(CARTE.couches); e.target.checked ? s.add(e.target.value) : s.delete(e.target.value);
      regler({couches:s});
    });
    $('exp-png').addEventListener('click', exporterPng);
    $('exp-geojson').addEventListener('click', exporterGeojson);
  }
  montreCarte();
};

function montreCarte(){
  if(typeof maplibregl === 'undefined') return;
  if(LMAP){ LMAP.resize(); dessineCarte(); return }
  LMAP = new maplibregl.Map({container:'map', style:STYLE_POSITRON, center:[-0.1,49.24], zoom:10.3,
    attributionControl:{compact:true}, canvasContextAttributes:{preserveDrawingBuffer:true}});
  LMAP.addControl(new maplibregl.NavigationControl({showCompass:false}), 'top-left');
  LMAP.addControl(new maplibregl.ScaleControl({unit:'metric'}), 'bottom-left');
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

function ajouteCouches(){
  if(CARTE_PRETE) return;
  const sym = (LMAP.getStyle().layers || []).find(l=>l.type === 'symbol');
  const avant = sym ? sym.id : undefined;
  LMAP.addSource('ign', {type:'raster', tiles:[TUILES_IGN], tileSize:256, maxzoom:19, attribution:'© IGN – Géoplateforme'});
  LMAP.addLayer({id:'ign', type:'raster', source:'ign', layout:{visibility:'none'}}, avant);

  GEO = JSON.parse(JSON.stringify(GEO_COMMUNES));
  LMAP.addSource('communes', {type:'geojson', data:GEO});
  LMAP.addLayer({id:'communes-aplat', type:'fill', source:'communes',
    paint:{'fill-color':['coalesce',['get','_fill'],ABSENT], 'fill-opacity':0.8}}, avant);
  LMAP.addLayer({id:'communes-trait', type:'line', source:'communes', paint:{'line-color':'#FFFFFF','line-width':1.2}}, avant);
  LMAP.addLayer({id:'communes-survol', type:'line', source:'communes', filter:['==',['get','code_insee'],''],
    paint:{'line-color':'#1B211F','line-width':2.5}}, avant);

  /* zonages : aplat léger + contour ; ordre fixe, les plus vastes dessous */
  Object.keys(COUCHES).filter(k=>k !== 'icpe').forEach(k=>{
    LMAP.addSource('z-' + k, {type:'geojson', data:COUCHES[k]});
    LMAP.addLayer({id:'z-' + k + '-aplat', type:'fill', source:'z-' + k, layout:{visibility:'none'},
      paint:{'fill-color':COULEURS_COUCHES[k], 'fill-opacity':0.16}}, avant);
    LMAP.addLayer({id:'z-' + k + '-trait', type:'line', source:'z-' + k, layout:{visibility:'none'},
      paint:{'line-color':COULEURS_COUCHES[k], 'line-width':1.6}}, avant);
  });
  if(COUCHES.icpe){
    LMAP.addSource('z-icpe', {type:'geojson', data:COUCHES.icpe});
    LMAP.addLayer({id:'z-icpe-points', type:'circle', source:'z-icpe', layout:{visibility:'none'},
      paint:{'circle-radius':5, 'circle-color':COULEURS_COUCHES.icpe, 'circle-stroke-color':'#fff', 'circle-stroke-width':2}});
  }

  const survol = (code)=>LMAP.setFilter('communes-survol', ['==',['get','code_insee'],code || '']);
  LMAP.on('mousemove', 'communes-aplat', e=>{ LMAP.getCanvas().style.cursor = 'pointer'; survol(e.features[0].properties.code_insee) });
  LMAP.on('mouseleave', 'communes-aplat', ()=>{ LMAP.getCanvas().style.cursor = ''; survol('') });
  LMAP.on('click', e=>{
    const couches = Object.keys(COUCHES).map(k=>k === 'icpe' ? 'z-icpe-points' : 'z-' + k + '-aplat')
      .filter(id=>LMAP.getLayer(id) && LMAP.getLayoutProperty(id, 'visibility') === 'visible');
    const zones = couches.length ? LMAP.queryRenderedFeatures(e.point, {layers:couches}) : [];
    const com = LMAP.queryRenderedFeatures(e.point, {layers:['communes-aplat']})[0];
    if(!zones.length && !com) return;
    let h = '';
    if(com){
      const c = com.properties.code_insee, v = val(CARTE.ind, c, CARTE.annee);
      h += `<b>${esc(D.communes[c] || c)}</b><br>${esc(IND[CARTE.ind].c)} : <b>${fmtU(CARTE.ind, v)}</b> ${badgeStatut(statut(CARTE.ind, c, CARTE.annee))}
        <br><span class="muted">${CARTE.annee}</span> · <a href="#commune/${c}">fiche commune</a>`;
    }
    const vus = new Set();
    zones.forEach(z=>{
      const p = z.properties, cle = (p.id_mnhn || p.aiot || p.nom) + z.layer.id;
      if(vus.has(cle)) return; vus.add(cle);
      h += `<hr style="border:0;border-top:1px solid #eee;margin:6px 0">` + (z.layer.id === 'z-icpe-points'
        ? `<b>${esc(p.nom)}</b><br>ICPE · ${esc(p.regime || '')}${p.seveso && p.seveso !== 'Non Seveso' ? ' · ' + esc(p.seveso) : ''}<br><span class="muted">${esc(p.etat || '')}</span>`
        : `<b>${esc(p.nom_site)}</b><br>${esc(p.type)}${p.url_fiche ? ` · <a href="${esc(p.url_fiche)}" target="_blank" rel="noopener">fiche INPN</a>` : ''}`);
    });
    new maplibregl.Popup({maxWidth:'300px'}).setLngLat(e.lngLat).setHTML(h).addTo(LMAP);
  });
  CARTE_PRETE = true;
  cadre();
  dessineCarte();
}

function cadre(){
  let w = 180, s = 90, e = -180, n = -90;
  const parcours = c=>{ if(typeof c[0] === 'number'){ w = Math.min(w,c[0]); e = Math.max(e,c[0]); s = Math.min(s,c[1]); n = Math.max(n,c[1]) } else c.forEach(parcours) };
  GEO_COMMUNES.features.forEach(f=>parcours(f.geometry.coordinates));
  LMAP.fitBounds([[w,s],[e,n]], {padding:24, duration:0});
}

function dessineCarte(){
  const valeurs = valeursCommunes(CARTE.ind, CARTE.annee);
  CLASSES = classes(valeurs.map(x=>x[1]));
  legendeCarte(valeurs);
  if(!CARTE_PRETE) return;
  const vals = Object.fromEntries(valeurs);
  GEO.features.forEach(f=>{ const v = vals[f.properties.code_insee]; f.properties._fill = couleurDe(v, CLASSES); f.properties._v = v });
  LMAP.getSource('communes').setData(GEO);
  const ortho = CARTE.fond === 'ortho';
  LMAP.setLayoutProperty('ign', 'visibility', ortho ? 'visible' : 'none');
  LMAP.setPaintProperty('communes-aplat', 'fill-opacity', ortho ? 0.5 : 0.8);
  Object.keys(COUCHES).forEach(k=>{
    const vis = CARTE.couches.has(k) ? 'visible' : 'none';
    (k === 'icpe' ? ['z-icpe-points'] : ['z-' + k + '-aplat', 'z-' + k + '-trait'])
      .forEach(id=>LMAP.getLayer(id) && LMAP.setLayoutProperty(id, 'visibility', vis));
  });
}

function legendeCarte(valeurs){
  const absentes = valeurs.filter(x=>x[1] == null).length;
  const ind = CARTE.ind;
  const intervalle = c=>c.min === c.max ? fmtInd(ind, c.min) : `${fmtInd(ind, c.min)} – ${fmtInd(ind, c.max)}`;
  $('carte-legende').innerHTML = `<b style="color:#1B211F">${esc(IND[ind].c)}${unite(ind) ? ' (' + esc(unite(ind)) + ')' : ''}, ${CARTE.annee}</b>`
    + CLASSES.map(c=>`<span><i style="background:${c.couleur}"></i>${intervalle(c)}</span>`).join('')
    + (absentes ? `<span><i style="background:${ABSENT}"></i>Donnée absente (${absentes})</span>` : '')
    + `<span style="margin-left:auto">NCPA : <b style="color:#1B211F">${fmtU(ind, val(ind, NCPA, CARTE.annee))}</b> ${badgeStatut(statut(ind, NCPA, CARTE.annee))}</span>`;
}

function exporterPng(){
  if(!CARTE_PRETE) return;
  try{
    LMAP.triggerRepaint();
    LMAP.once('render', ()=>telecharger(`carte_${CARTE.ind}_${CARTE.annee}.png`, LMAP.getCanvas().toDataURL('image/png')));
  }catch(e){ alert('Export impossible : le fond de carte ne l\'autorise pas (' + e.message + ').') }
}
function exporterGeojson(){
  const fc = {type:'FeatureCollection', features:GEO_COMMUNES.features.map(f=>({type:'Feature', geometry:f.geometry,
    properties:{code_insee:f.properties.code_insee, commune:D.communes[f.properties.code_insee], indicateur:CARTE.ind,
      libelle:IND[CARTE.ind].l, annee:CARTE.annee, valeur:val(CARTE.ind, f.properties.code_insee, CARTE.annee),
      unite:IND[CARTE.ind].u, statut:statut(CARTE.ind, f.properties.code_insee, CARTE.annee),
      source:SOURCE[IND[CARTE.ind].src]?.p || ''}}))};
  telecharger(`communes_${CARTE.ind}_${CARTE.annee}.geojson`, JSON.stringify(fc), 'application/geo+json');
}
