/* ==========================================================================
   07. FICHE COMMUNE : tous les indicateurs face à NCPA et à la médiane des communes
   Chiffres clés, ce qui distingue la commune, profil, barres empilées, tableaux par thème avec évolution ;
   mini-carte en SVG (projection plate corrigée de la latitude), sans fond, cliquable ; sommaire et colonne collante.
   Navigation : liste, recherche, boutons ◀ ▶ et flèches du clavier. Toute ligne mène à la carte de l'indicateur.
   ========================================================================== */
let FICHE_CODE = '', FICHE_PRETE = false;

/* indicateurs du bandeau ; « densite » est calculée (population / superficie) */
const FICHE_CLES = ['population', 'densite', 'part_artif', 'rythme_enaf_vs_ref', 'conso_elec_gaz_mwh_hab',
  'taux_couverture_enr', 'part_navettes_voiture', 'densite_haies_ml_ha'];

const lienCarte = (ind, code)=>adresse('carte', '', {ind, com: code});

/* contours de la mini-carte, calculés une fois (l'atlas en dessine une par commune) */
let MINI_CARTE = null;
function contoursMiniCarte(){
  if(MINI_CARTE) return MINI_CARTE;
  const W = 300, lat0 = 49.24 * Math.PI / 180;
  let w = 180, s = 90, e = -180, n = -90;
  const parcours = c=>{ if(typeof c[0] === 'number'){ w = Math.min(w,c[0]); e = Math.max(e,c[0]); s = Math.min(s,c[1]); n = Math.max(n,c[1]) } else c.forEach(parcours) };
  GEO_COMMUNES.features.forEach(f=>parcours(f.geometry.coordinates));
  const k = W / ((e - w) * Math.cos(lat0)), H = (n - s) * k;
  const pt = ([x, y])=>`${((x - w) * Math.cos(lat0) * k).toFixed(1)},${((n - y) * k).toFixed(1)}`;
  const chemin = g=>(g.type === 'Polygon' ? [g.coordinates] : g.coordinates)
    .map(p=>p.map(r=>'M' + r.map(pt).join('L') + 'Z').join('')).join('');
  return MINI_CARTE = {W, H, chemins: GEO_COMMUNES.features.map(f=>[f.properties.code_insee, chemin(f.geometry)])};
}
/* atlas : les contours sont définis une fois (defsMiniCarte) et chaque fiche ne trace que sa commune */
const defsMiniCarte = ()=>`<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><g id="mini-fond">${
  contoursMiniCarte().chemins.map(([, d])=>`<path d="${d}" fill="#E9E7E0" stroke="#fff" stroke-width=".6"/>`).join('')}</g></defs></svg>`;
function miniCarteLegere(code){
  const {W, H, chemins} = contoursMiniCarte(), sel = chemins.find(([c])=>c === code);
  return `<svg viewBox="0 0 ${W} ${H.toFixed(0)}" role="img" aria-label="${code ? `Situation de ${esc(D.communes[code])} dans NCPA` : 'Les communes de NCPA'}">`
    + `<use href="#mini-fond"/>${sel ? `<path d="${sel[1]}" class="sel"/>` : ''}</svg>`;
}
function miniCarte(code){
  const {W, H, chemins} = contoursMiniCarte();
  return `<svg viewBox="0 0 ${W} ${H.toFixed(0)}" role="img" aria-label="Situation de ${esc(D.communes[code])} dans NCPA">`
    + chemins.map(([c, d])=>
      `<path d="${d}" data-code="${esc(c)}" class="${c === code ? 'sel' : ''}"><title>${esc(D.communes[c])}${c === code ? '' : ' : ouvrir la fiche'}</title></path>`
    ).join('')
    + '</svg>';
}

/* commune voisine dans l'ordre alphabétique (pas = -1 ou +1), en boucle */
function voisine(code, pas){
  const i = CODES.indexOf(code);
  return CODES[((i < 0 ? 0 : i) + pas + CODES.length) % CODES.length];
}
/* recherche tolérante : accents, casse, tirets ; nom exact, puis début, puis contenu, puis code INSEE */
const normNom = s=>String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[-'’\s]+/g, ' ').trim();
function chercheCommune(txt){
  const q = normNom(txt);
  if(!q) return null;
  if(estCommune(q)) return q;
  const noms = CODES.map(c=>[c, normNom(D.communes[c])]);
  const r = noms.find(x=>x[1] === q) || noms.find(x=>x[1].startsWith(q)) || noms.find(x=>x[1].includes(q));
  return r ? r[0] : null;
}

/* tuile du bandeau : valeur de la commune, repère (NCPA pour les parts et ratios, médiane pour les volumes), évolution */
function tuileCommune(ind, code){
  if(ind === 'densite'){
    const d = c=>{ const p = val('population', c), s = val('superficie_ha', c); return p != null && s ? p / s * 100 : null };
    const v = d(code), n = d(NCPA);
    return `<div class="tuile" role="link" tabindex="0" data-ind="population" title="Voir la population sur la carte">
      <span class="lib">Densité de population</span>
      <span class="val">${fmt(v)}<small>hab/km²</small></span>
      ${repere(v, n, 'NCPA', fmt(n) + ' hab/km²')}
      <span class="meta">${derniere('population') ?? ''} · population / superficie</span></div>`;
  }
  if(!IND[ind]) return '';
  const a = derniere(ind), v = val(ind, code, a), volume = IND[ind].rep !== 'aplats';
  const ref = volume ? mediane(valeursCommunes(ind, a).map(x=>x[1])) : val(ind, NCPA, a);
  const [nombre, u] = [fmtInd(ind, v), unite(ind)];
  return `<div class="tuile" role="link" tabindex="0" data-ind="${ind}" title="Voir sur la carte">
    <span class="lib">${esc(IND[ind].l)}</span>
    <span class="val">${nombre}${u && nombre !== 'n.d.' ? `<small>${esc(u)}</small>` : ''}</span>
    ${repere(v, ref, volume ? 'médiane des communes' : 'NCPA', fmtU(ind, ref))}
    ${evolution(ind, code)}
    <span class="meta">${metaInd(ind, a)}${badgeStatut(statut(ind, code, a))}</span></div>`;
}
function repere(v, ref, nom, txt){
  if(v == null || ref == null) return `<span class="cmp">${esc(nom)} : <b>${txt}</b></span>`;
  const [f, mot] = v > ref ? ['▲', 'au-dessus'] : v < ref ? ['▼', 'en dessous'] : ['=', 'égal'];
  return `<span class="cmp" title="${mot} de la valeur ${esc(nom)}">${f} ${esc(nom)} : <b>${txt}</b></span>`;
}

/* indicateurs relatifs où la commune fait partie des `seuil` valeurs extrêmes, ex æquo compris ;
   une valeur partagée par plus de `seuil` communes (beaucoup de 0) ne distingue rien */
function distinctions(code, seuil = 3){
  const hautes = [], basses = [];
  idsPour('aplats').forEach(ind=>{
    const a = derniere(ind), v = val(ind, code, a);
    if(v == null) return;
    const vs = valeursCommunes(ind, a).map(x=>x[1]).filter(x=>x != null);
    if(vs.length < 10) return;
    const sup = vs.filter(x=>x > v).length, inf = vs.filter(x=>x < v).length, egal = vs.length - sup - inf;
    const item = {ind, a, v, sur: vs.length, egal};
    if(sup + egal <= seuil && inf > 0) hautes.push({...item, rang: sup + 1});
    else if(inf + egal <= seuil && sup > 0) basses.push({...item, rang: inf + 1});
  });
  const tri = (p, q)=>p.rang - q.rang || p.egal - q.egal;
  return {hautes: hautes.sort(tri).slice(0, seuil), basses: basses.sort(tri).slice(0, seuil)};
}
function htmlDistinctions(code){
  const {hautes, basses} = distinctions(code);
  const nom = esc(D.communes[code]);
  const ligne = (x, sens)=>`<li><a href="${esc(lienCarte(x.ind, code))}">${esc(IND[x.ind].c)}</a> : <b>${fmtU(x.ind, x.v)}</b>
    <span class="rg">· ${x.rang === 1 ? 'la plus ' + sens : x.rang + '<sup>e</sup> plus ' + sens} sur ${x.sur}${x.egal > 1 ? ' (ex æquo)' : ''}
    · NCPA ${fmtU(x.ind, val(x.ind, NCPA, x.a))}</span></li>`;
  const liste = (xs, sens)=>xs.length ? `<ul>${xs.map(x=>ligne(x, sens)).join('')}</ul>` : '<p class="petit muted" style="margin:0">Aucun indicateur.</p>';
  return `<h2>Ce qui distingue ${nom}</h2>
    <div class="distinct">
      <div><h3>Parmi les valeurs les plus élevées</h3>${liste(hautes, 'élevée')}</div>
      <div><h3>Parmi les valeurs les plus faibles</h3>${liste(basses, 'faible')}</div>
    </div>
    <p class="petit muted" style="margin:8px 0 0">Indicateurs relatifs (parts, ratios) de la dernière année, où la commune figure
      parmi les 3 valeurs extrêmes des communes renseignées. Une valeur élevée n'est pas forcément favorable.</p>`;
}

/* thèmes des tableaux de la fiche et de l'atlas : au moins un indicateur avec une valeur, communal ou non (hors socle) */
const themesTableaux = ()=>[...new Set(IDS.filter(i=>annees(i).length).map(i=>IND[i].t))].filter(t=>t !== 'socle' && THEME[t]);

/* indicateurs connus pour NCPA seulement : encadré à part, pour ne pas les lire comme une valeur de la commune ;
   entete = false : sans la ligne d'explication (page « À l'échelle de NCPA » de l'atlas, expliquée une fois) */
const idsEchelleNcpa = t=>IDS.filter(i=>IND[i].t === t && !IND[i].parent && !communal(i) && annees(i).length);
function htmlEchelleNcpa(t, entete = true){
  const ids = idsEchelleNcpa(t);
  if(!ids.length) return '';
  return `<div class="echelle-ncpa">${entete ? `<p class="petit"><b>À l'échelle de NCPA</b> <span class="muted">· non disponible par commune
    (station de mesure, inventaire ou service intercommunal)</span></p>` : ''}<table><tbody>`
    + ids.map(i=>{
      const a = derniere(i);
      return `<tr><td><a href="${esc(adresse('indicateurs', '', {ind: i}))}">${esc(IND[i].l)}</a>${unite(i) ? ` <span class="muted petit">(${esc(unite(i))})</span>` : ''}</td>
        <td class="n"><b>${fmtInd(i, val(i, NCPA, a))}</b>${badgeStatut(statut(i, NCPA, a))}</td>
        <td class="evol-cell">${evolution(i, NCPA)}</td><td class="n">${a}</td></tr>`;
    }).join('') + '</tbody></table></div>';
}

/* opts.themes : thèmes retenus (tous par défaut) ; opts.ancres = false : sans id (l'atlas répète les tableaux) ;
   opts.echelle = false : sans les encadrés « À l'échelle de NCPA », ni les thèmes qui n'ont que cet encadré
   (l'atlas les réunit sur une page à part au lieu de les répéter dans chaque fiche) */
function htmlTableaux(code, opts = {}){
  let h = '';
  themesTableaux().filter(t=>!opts.themes || opts.themes.includes(t)).forEach(t=>{
    const ids = IDS.filter(i=>IND[i].t === t && i !== 'conso_enaf_ha' && !IND[i].parent && communal(i) && annees(i).length);
    const echelle = opts.echelle === false ? '' : htmlEchelleNcpa(t);
    if(!ids.length && !echelle) return;
    /* atlas (ancres = false) : lignes sans navigation au clic, le lien du libellé suffit */
    const ligne = i=>opts.ancres === false ? '<tr>' : `<tr class="cliquable" data-ind="${i}" title="Voir sur la carte">`;
    h += `<h3${opts.ancres === false ? ` class="atlas-theme"` : ` id="fiche-t-${t}"`} style="margin-top:${h ? 16 : 0}px">${esc(THEME[t].l)}</h3>`;
    if(!ids.length){ h += echelle; return }
    h += `<table><thead><tr><th>Indicateur</th><th class="n">${esc(D.communes[code])}</th>
      <th>Évolution</th><th class="n">NCPA</th><th class="n">Médiane des communes</th><th class="n">Rang</th><th class="n">Année</th></tr></thead><tbody>`;
    ids.forEach(i=>{
      const a = derniere(i), rg = rangDe(i, code, a);
      if(estCategoriel(i)){ h += ligneCategorie(i, code, a, ligne(i)); return }
      h += `${ligne(i)}<td><a href="${esc(lienCarte(i, code))}">${esc(IND[i].l)}</a>${unite(i) ? ` <span class="muted petit">(${esc(unite(i))})</span>` : ''}</td>
        <td class="n"><b>${fmtInd(i, val(i, code, a))}</b>${badgeStatut(statut(i, code, a))}</td>
        <td class="evol-cell">${evolution(i, code)}</td>
        <td class="n">${fmtInd(i, val(i, NCPA, a))}</td>
        <td class="n">${fmtInd(i, mediane(valeursCommunes(i, a).map(x=>x[1])))}</td>
        <td class="n">${rg ? rg.rang + ' / ' + rg.sur : 'n.d.'}</td>
        <td class="n">${a}</td></tr>`;
    });
    h += '</tbody></table>' + echelle;
  });
  if(!h) return '';                    /* atlas : thèmes retenus tous sans valeur par commune */
  return h + `<p class="petit muted" style="margin:10px 0 0">Rang : 1 = valeur la plus élevée des communes renseignées.
    Évolution : de la première à la dernière année disponible pour la commune (en points pour les parts).
    Pour les parts, NCPA est recalculée sur l'ensemble du territoire, ce n'est pas une moyenne des communes.</p>`;
}

/* ligne d'un indicateur à catégories : la catégorie et le nombre de communes qui la partagent, au lieu de NCPA,
   de la médiane et du rang */
function ligneCategorie(i, code, a, tr = `<tr class="cliquable" data-ind="${i}" title="Voir sur la carte">`){
  const v = val(i, code, a), c = categorie(i, v);
  const n = c ? valeursCommunes(i, a).filter(x=>x[1] === v).length : 0;
  return `${tr}<td><a href="${esc(lienCarte(i, code))}">${esc(IND[i].l)}</a></td>
    <td class="n"><b>${c ? pastille(c.couleur) + esc(c.lib) : 'n.d.'}</b>${badgeStatut(statut(i, code, a))}</td>
    <td class="evol-cell"></td>
    <td colspan="3" class="petit">${!c ? '' : n > 1 ? `comme ${n - 1} autre${n > 2 ? 's' : ''} commune${n > 2 ? 's' : ''} sur ${CODES.length}` : 'seule commune de cette catégorie'}</td>
    <td class="n">${a}</td></tr>`;
}

function htmlSommaire(){
  const b = (id, l)=>`<button type="button" data-cible="${id}">${esc(l)}</button>`;
  const themes = themesTableaux();
  return `<h3>Synthèse</h3>${b('fiche-cles', 'Chiffres clés')}${b('fiche-distinct', 'Ce qui la distingue')}${b('fiche-b-profil', 'Profil')}
    <h3>Graphiques</h3>${b('fiche-b-energie', 'Électricité et gaz')}${b('fiche-b-enaf', 'Espaces consommés')}
    <h3>Indicateurs par thème</h3>${themes.map(t=>b('fiche-t-' + t, THEME[t].l)).join('')}`;
}

function preparerFiche(){
  if(FICHE_PRETE) return;
  FICHE_PRETE = true;
  const sel = $('fiche-commune'), rech = $('fiche-recherche');
  sel.innerHTML = CODES.map(c=>`<option value="${c}">${esc(D.communes[c])}</option>`).join('');
  sel.addEventListener('change', e=>aller('commune', e.target.value));
  $('fiche-liste').innerHTML = CODES.map(c=>`<option value="${esc(D.communes[c])}"></option>`).join('');
  $('fiche-prec').addEventListener('click', ()=>aller('commune', voisine(FICHE_CODE, -1)));
  $('fiche-suiv').addEventListener('click', ()=>aller('commune', voisine(FICHE_CODE, 1)));
  const ouvrir = c=>{ rech.value = ''; rech.classList.remove('introuvable'); rech.blur(); aller('commune', c) };
  /* choix dans la liste proposée : le texte est alors un nom exact */
  rech.addEventListener('input', ()=>{
    rech.classList.remove('introuvable');
    const c = CODES.find(x=>D.communes[x] === rech.value);
    if(c) ouvrir(c);
  });
  rech.addEventListener('keydown', e=>{
    if(e.key === 'Escape'){ rech.value = ''; rech.classList.remove('introuvable') }
    if(e.key !== 'Enter') return;
    const c = chercheCommune(rech.value);
    if(c) ouvrir(c); else rech.classList.add('introuvable');
  });
  /* flèches ← → : commune précédente ou suivante, hors champs de saisie */
  document.addEventListener('keydown', e=>{
    if(lireAdresse().page !== 'commune' || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    if(e.target && e.target.closest && e.target.closest('input, select, textarea')) return;
    if(e.key === 'ArrowLeft' || e.key === 'ArrowRight'){ e.preventDefault(); aller('commune', voisine(FICHE_CODE, e.key === 'ArrowLeft' ? -1 : 1)) }
  });
  $('fiche-carte').addEventListener('click', e=>{
    const p = e.target.closest && e.target.closest('path[data-code]');
    if(p && p.dataset.code !== FICHE_CODE) aller('commune', p.dataset.code);
  });
  /* tuiles et lignes de tableau : la carte de l'indicateur, tiroir de la commune ouvert */
  const versCarte = sel=>e=>{
    if(e.type === 'keydown' && e.key !== 'Enter') return;
    const el = e.target.closest && e.target.closest(sel);
    if(!el || (e.target.closest('a') && e.type === 'click')) return;   /* un lien suit déjà sa propre adresse */
    location.hash = lienCarte(el.dataset.ind, FICHE_CODE);
  };
  ['click', 'keydown'].forEach(t=>$('fiche-cles').addEventListener(t, versCarte('.tuile[data-ind]')));
  $('fiche-contenu').addEventListener('click', versCarte('tr[data-ind]'));
  $('fiche-sommaire').addEventListener('click', e=>{
    const b = e.target.closest && e.target.closest('button[data-cible]'), cible = b && $(b.dataset.cible);
    if(cible && cible.scrollIntoView) cible.scrollIntoView({behavior: 'smooth', block: 'start'});
  });
}

RENDU.commune = function(arg){
  const code = estCommune(arg) ? arg : (CODES.find(c=>D.communes[c] === 'Cabourg') || CODES[0]);
  FICHE_CODE = code;
  preparerFiche();
  $('fiche-commune').value = code;
  const [prec, suiv] = [voisine(code, -1), voisine(code, 1)];
  $('fiche-prec').title = `Commune précédente : ${D.communes[prec]} (flèche ←)`;
  $('fiche-suiv').title = `Commune suivante : ${D.communes[suiv]} (flèche →)`;
  $('fiche-titre').textContent = D.communes[code];
  $('fiche-carte').innerHTML = miniCarte(code);

  $('fiche-cles').innerHTML = FICHE_CLES.map(i=>tuileCommune(i, code)).join('');
  $('fiche-distinct').innerHTML = htmlDistinctions(code);

  const r = id=>rangDe(id, code);
  const pop = val('population', code), sup = val('superficie_ha', code);
  $('fiche-resume').innerHTML = `<h2>${esc(D.communes[code])}</h2>
    <p class="petit" style="margin:0">Code INSEE ${code}<br>
    Population : <b>${fmtU('population', pop)}</b> (${derniere('population')}), ${r('population') ? r('population').rang + 'e sur ' + r('population').sur : ''}<br>
    ${phraseDGF(code) ? phraseDGF(code).replace(/^p/, 'P') + '<br>' : ''}
    Superficie : <b>${fmtU('superficie_ha', sup)}</b><br>
    Densité : <b>${pop && sup ? fmt(pop / sup * 100) + ' hab/km²' : 'n.d.'}</b></p>
    <p class="no-print" style="margin:10px 0 0"><a href="#carte?com=${code}">Voir la commune sur la carte</a></p>`;
  $('fiche-sommaire').innerHTML = htmlSommaire();

  profil($('fiche-profil'), code, idsPour('aplats'), {lien: ind=>lienCarte(ind, code)});
  empileParent($('fiche-energie'), 'conso_elec_gaz_mwh', code);
  empileParent($('fiche-enaf'), 'conso_enaf_ha', code);
  $('fiche-contenu').innerHTML = htmlTableaux(code);
};
