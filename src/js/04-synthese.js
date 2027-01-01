/* ==========================================================================
   04. SYNTHÈSE : messages pour les élus (15-essentiel.js), chiffres clés NCPA par thème, consommation d'espaces, couverture
   ========================================================================== */
const CHIFFRES_CLES = [
  ['socle', ['population','population_dgf','superficie_ha']],
  ['biodiversite', ['part_znieff1','part_znieff2','part_natura2000','part_protection_forte','part_zones_humides','part_carhab_semi_naturels','densite_haies_ml_ha']],
  ['eau', ['prelev_eau_m3','part_conformite_pc','jours_secheresse_alerte','nitrates_rivieres_p90','phosphore_rivieres_p90','nitrates_nappes_moy','chlorures_nappes_moy','conductivite_nappes_moy','part_analyses_salinite_depassement','chlorures_nappes_marais_moy']],
  ['littoral', ['part_eaip_sm','km_cote_inec','part_cote_ouvrages','part_cote_recul_1950_2020','part_cote_recul_2000_2020','recul_max_2000_2020','nb_sites_baignade','nb_sites_baignade_excellents']],
  ['climat', ['temp_moyenne_c','ecart_temp_1961_1990','jours_chauds_25','jours_gel','cumul_pluie_mm']],
  ['air', ['emissions_nox_t','emissions_pm10_t','emissions_pm25_t','emissions_nh3_t']],
  ['sols', ['part_artif','part_impermeable','conso_enaf_2011_2020_ha','conso_enaf_depuis_2021_ha','rythme_enaf_vs_ref','part_conso_enaf','prairies_artif_2020_2023_ha']],
  ['agriculture', ['part_rpg_territoire','part_prairies_perm','part_cultures','prairies_retournees_ha','part_bio','nb_exploitations','sau_exploitations_ha','ugb_total']],
  ['risques', ['nb_catnat','nb_catnat_inondation','part_eaip_ce','part_rga_moyen_fort','nb_cavites','nb_icpe','nb_casias','nb_etablissements_irep','co2_irep_t','part_co2_irep_ges_industrie','part_so2_irep_territoire']],
  ['energie', ['conso_elec_mwh','conso_gaz_mwh','conso_petrole_mwh','conso_bois_mwh','puissance_pv_kw','taux_couverture_enr','prod_chaleur_enr_mwh','nb_pac_aerothermie','ges_teqco2','ges_teqco2_hab','ges_orecan_teqco2','ges_orecan_procedes','part_conso_fossile','taux_couverture_orecan','intensite_carbone_energie','stock_carbone_tc','flux_carbone_tco2e','taux_compensation_carbone']],
  ['habitat', ['part_res_secondaires','part_logements_vacants','part_rp_avant_1971','part_rp_fioul','part_dpe_fg','nb_dpe_logements','nb_entreprises_rge']],
  ['tourisme', ['rapport_pop_dgf_municipale','ecart_pop_dgf_municipale']],
  ['services', ['nb_step','capacite_step_eh','taux_charge_step','part_capacite_step_conforme','nb_step_non_conformes','nb_communes_raccordees']],
  ['mobilite', ['part_navettes_voiture','part_travail_commune','km_cyclable','nb_pdc_irve','pdc_irve_1000hab','part_vp_rechargeables','part_vp_critair_3plus','part_menages_sans_voiture','nb_lieux_covoiturage','passages_tc_jour','lignes_tc']],
  ['patrimoine', ['nb_monuments_historiques','nb_mh_classes','part_espaces_patrimoniaux','part_abords_mh','part_sites_inscrits','part_logements_espaces_patrimoniaux','part_dpe_fg_espaces_patrimoniaux','nb_lieux_culturels']],
];

/* chiffres montrés d'emblée, deux ou trois par thème, dans cet ordre ; les autres de CHIFFRES_CLES sont repliés sous
   « Voir tout le thème ». Le rapport NCPA et l'export gardent la liste complète. */
const CHIFFRES_PHARES = {
  socle: ['population','population_dgf'],
  biodiversite: ['part_zones_humides','part_protection_forte','densite_haies_ml_ha'],
  eau: ['jours_secheresse_alerte','nitrates_nappes_moy','part_conformite_pc'],
  littoral: ['part_eaip_sm','part_cote_recul_2000_2020','nb_sites_baignade_excellents'],
  climat: ['ecart_temp_1961_1990','jours_chauds_25'],
  air: ['emissions_nox_t','emissions_pm25_t'],
  sols: ['part_artif','conso_enaf_depuis_2021_ha','rythme_enaf_vs_ref'],
  agriculture: ['part_prairies_perm','part_bio','nb_exploitations'],
  risques: ['nb_catnat','part_rga_moyen_fort','part_eaip_ce'],
  energie: ['part_conso_fossile','ges_orecan_teqco2','taux_couverture_orecan'],
  habitat: ['part_res_secondaires','part_dpe_fg','part_rp_fioul'],
  tourisme: ['rapport_pop_dgf_municipale','ecart_pop_dgf_municipale'],
  services: ['part_capacite_step_conforme','taux_charge_step'],
  mobilite: ['part_navettes_voiture','km_cyclable','part_vp_rechargeables'],
  patrimoine: ['nb_monuments_historiques','part_espaces_patrimoniaux'],
};

/* couleur de famille des thèmes : bande des tuiles et sommaire de la synthèse */
const COULEUR_THEME = {
  socle:'#5F6B6D',
  biodiversite:'#5E6B45', sols:'#5E6B45', agriculture:'#5E6B45',
  eau:'#2A6F7F', littoral:'#2A6F7F',
  climat:'#C27A2C', air:'#C27A2C', energie:'#C27A2C',
  risques:'#7A4019',
  habitat:'#7A5A86', tourisme:'#7A5A86', services:'#7A5A86', mobilite:'#7A5A86', patrimoine:'#7A5A86',
};
/* tuiles d'un thème : les chiffres phares, puis les autres dans un volet replié */
function tuilesTheme(t, ids){
  const connus = ids.filter(i=>IND[i]), phares = (CHIFFRES_PHARES[t] || []).filter(i=>connus.includes(i));
  const vus = phares.length ? phares : connus.slice(0, 3), suite = connus.filter(i=>!vus.includes(i));
  return `<div class="grille g3">${vus.map(tuile).join('')}</div>`
    + (suite.length ? `<details class="theme-suite"><summary>Voir tout le thème <span class="muted">(${suite.length} autre${suite.length > 1 ? 's' : ''} chiffre${suite.length > 1 ? 's' : ''})</span></summary>
      <div class="grille g4">${suite.map(tuile).join('')}</div></details>` : '');
}
function tuile(ind){
  if(!IND[ind]) return '';
  const a = derniere(ind), v = val(ind, NCPA, a);
  const [nombre, u] = [fmtInd(ind, v), unite(ind)];
  return `<div class="tuile" role="link" tabindex="0" data-ind="${ind}" title="Voir sur la carte">
    <span class="lib">${esc(IND[ind].l)}</span>
    <span class="val">${nombre}${u && nombre !== 'n.d.' ? `<small>${esc(u)}</small>` : ''}</span>
    ${evolution(ind)}
    <span class="meta">${metaInd(ind, a)}${badgeStatut(statut(ind, NCPA, a))}</span>
    <span class="vers" aria-hidden="true">${communal(ind) ? 'Carte' : 'Évolution'}</span></div>`;
}
/* courbe (NCPA par défaut) et variation depuis le début de la série */
function evolution(ind, code = NCPA){
  const c = courbe(ind, code);
  return c && c + texteEvolution(ind, code);
}
/* « +68 % depuis 2004–06 » (règles dans variation()) ; vide si la série ne permet pas de comparer */
function texteEvolution(ind, code = NCPA){
  const v = variation(ind, code);
  if(!v) return '';
  const e = v.ecart, signe = e > 0 ? '+' : e < 0 ? '−' : '';
  const dec = v.unite === '' ? 0 : Math.abs(e) < 10 ? 1 : 0;
  const partiel = v.annees.some(a=>statut(ind, code, a));
  const titre = [v.k > 1 ? `Moyenne ${v.periodeFin} comparée à la moyenne ${v.periode} (${v.k} années publiées chacune)` : '',
    partiel ? `Une des années comparées a un statut particulier (${[...new Set(v.annees.map(a=>statut(ind, code, a)).filter(Boolean).map(s=>NOTE_STATUT[s] || s))].join(', ')}) : la variation est indicative` : '']
    .filter(Boolean).join('. ');
  return `<span class="evol"${titre ? ` title="${esc(titre)}."` : ''}>`
    + `${signe}${fmt(Math.abs(e), dec)}${v.unite ? ' ' + esc(v.unite) : ''} depuis ${v.periode}${partiel ? '*' : ''}</span>`;
}
/* électricité et gaz de NCPA : par secteur (défaut) ou par énergie */
function grapheEnergie(vue){
  if(vue === 'energie') barresEmpilees($('graph-energie'), {annees: annees('conso_elec_mwh'), unite: 'MWh',
    series: [{id:'conso_elec_mwh', lib:'Électricité', couleur:PAL_ENERGIE[0]}, {id:'conso_gaz_mwh', lib:'Gaz', couleur:PAL_ENERGIE[1]}]});
  else empileParent($('graph-energie'), 'conso_elec_gaz_mwh');
  document.querySelectorAll('#energie-vue button').forEach(b=>b.setAttribute('aria-pressed', String(b.dataset.vue === (vue || 'secteur'))));
}

/* flux d'énergie : année et périmètre au choix, dessin refait quand la largeur change, donc aussi à l'ouverture du bloc */
let FLUX_LARGEUR = 0;
function grapheFlux(){
  const a = +$('flux-annee').value || ANNEES_FLUX.at(-1), hors = !!$('flux-hors-industrie').checked;
  FLUX_LARGEUR = $('graph-flux').clientWidth || 0;      /* 0 : bloc replié, à redessiner à l'ouverture */
  const F = fluxDe(a, hors), T = totalFlux(F);
  $('flux-titre').textContent = `${partFlux(totalFamille(F, 'fossile'), T)} de l'énergie consommée${hors ? ' hors industrie' : ''} est fossile`;
  $('flux-sous-titre').textContent = `Consommation d'énergie finale de NCPA${hors ? ', hors industrie' : ''}, ${a} : ${fmt(T)} GWh, des énergies aux secteurs.`;
  $('flux-note-industrie').hidden = hors;
  sankey($('graph-flux'), a, {hors});
  $('flux-table').innerHTML = tableFlux(a, hors);
}
function preparerFlux(){
  const bloc = $('bloc-flux'), choix = $('flux-annee');
  bloc.hidden = !ANNEES_FLUX.length;
  if(bloc.hidden) return;
  if(!choix.dataset.pret){
    choix.dataset.pret = 1;
    choix.innerHTML = [...ANNEES_FLUX].reverse().map(a=>`<option value="${a}">${a}</option>`).join('');
    choix.addEventListener('change', grapheFlux);
    $('flux-hors-industrie').addEventListener('change', grapheFlux);
    if(typeof ResizeObserver !== 'undefined') new ResizeObserver(()=>{
      const l = $('graph-flux').clientWidth;
      if(l && l !== FLUX_LARGEUR) grapheFlux();
    }).observe($('graph-flux'));
  }
  grapheFlux();
}

function preparerFutur(){
  $('bloc-futur').hidden = !CLIMAT_FUTUR.length;
  if(!CLIMAT_FUTUR.length) return;
  $('futur-titre').textContent = titreFutur();
  $('futur-note').textContent = NOTE_FUTUR;
  climatFutur($('graph-futur'));
  $('futur-table').innerHTML = tableFutur();
}

/* ---------- mode de lecture ----------
   « Tout public » (simple) : la phrase d'intention, les chiffres essentiels et leurs liens ; « Complet » : toute la page.
   Priorité : l'adresse (#synthese?mode=complet), puis le dernier choix du visiteur (localStorage), puis « Tout public ».
   Seul un clic (sélecteur, ou « Voir la synthèse complète ») est mémorisé : un lien reçu ne change pas la préférence du visiteur. */
const CLE_MODE = 'observatoire-ncpa.mode-lecture', MODES = ['simple', 'complet'];
let MODE = MODES[0];
let MODE_ADRESSE = '';        /* mode écrit dans l'adresse, à y laisser quand la présentation s'ouvre et se ferme */
const modeValide = m=>MODES.includes(m) ? m : '';
const modeMemorise = ()=>{ try { return modeValide(localStorage.getItem(CLE_MODE)) } catch(e){ return '' } };
function lireMode(params = {}){
  MODE_ADRESSE = modeValide(params.mode);
  /* sans aucun message, la lecture simple serait vide */
  MODE = ESSENTIEL.messages.length ? MODE_ADRESSE || modeMemorise() || MODES[0] : 'complet';
}
function choisirMode(mode){
  try { localStorage.setItem(CLE_MODE, mode) } catch(e){ /* stockage refusé : le mode reste dans l'adresse */ }
  memoriser('synthese', '', {mode});
  RENDU.synthese('', {mode});
}
/* bouton en bas de « Tout public » : la page complète, reprise en haut, sur le sélecteur qui permet de revenir */
function lireComplet(){
  choisirMode('complet');
  const b = document.querySelector('#mode-lecture [data-mode="complet"]');
  if(b?.focus) b.focus({preventScroll: true});
  if(typeof scrollTo === 'function') scrollTo(0, 0);
}
function preparerMode(){
  $('mode-lecture').hidden = !ESSENTIEL.messages.length;
  document.querySelectorAll('#mode-lecture button').forEach(b=>{
    b.setAttribute('aria-pressed', String(b.dataset.mode === MODE));
    if(!b.dataset.pret){ b.dataset.pret = 1; b.addEventListener('click', ()=>{ if(b.dataset.mode !== MODE) choisirMode(b.dataset.mode) }) }
  });
}

RENDU.synthese = function(arg, params){
  lireMode(params);
  preparerMode();
  preparerAcces();
  rendreEssentiel(params);
  $('synthese-chiffres').hidden = MODE === 'simple';
  if(MODE === 'simple') ['synthese-tuiles', 'flux-table', 'futur-table', 'synthese-couverture'].forEach(id=>{ $(id).innerHTML = '' });
  else rendreChiffres();
};

/* tuiles par thème, graphiques de synthèse et couverture : mode « Complet » seulement */
function rendreChiffres(){
  const teinte = t=>COULEUR_THEME[t] ? ` style="--t:${COULEUR_THEME[t]}"` : '';
  const sommaire = `<nav class="sommaire-themes" aria-label="Aller au thème">${CHIFFRES_CLES.map(([t])=>
      `<button type="button" data-cible="theme-${t}"${teinte(t)}><i></i>${esc(THEME[t].l)}</button>`).join('')}
    <button type="button" data-cible="synthese-graphes"><i></i>Graphiques</button></nav>`;
  $('synthese-tuiles').innerHTML = sommaire + CHIFFRES_CLES.map(([t, ids])=>{
    const th = THEME[t];
    return `<div class="theme-bloc"${teinte(t)}><div class="theme-tete" id="theme-${t}"><h2>${esc(th.l)}</h2>${th.comp.map(c=>`<span class="puce-comp">${esc(c)}</span>`).join('')}</div>
      ${tuilesTheme(t, ids)}
      ${t === 'climat' && CLIMAT_FUTUR.length ? '<p class="lien-futur"><button type="button" class="btn" data-cible="bloc-futur">Voir le climat futur (2030, 2050, 2100)</button></p>' : ''}</div>`;
  }).join('');
  document.querySelectorAll('#synthese-tuiles button[data-cible]').forEach(b=>b.addEventListener('click', ()=>{
    const c = $(b.dataset.cible);
    if(!c) return;
    if(c.tagName === 'DETAILS') c.open = true;           /* « Voir le climat futur » : bloc repliable */
    c.scrollIntoView({behavior: 'smooth', block: 'start'});
  }));
  document.querySelectorAll('#synthese-tuiles .tuile').forEach(el=>{
    const i = el.dataset.ind, go = ()=>communal(i) ? aller('carte', '', {ind: i}) : aller('indicateurs', '', {ind: i});
    if(!communal(i)) el.title = 'Voir l\'évolution (valeur de NCPA seulement)';
    el.addEventListener('click', go);
    el.addEventListener('keydown', e=>{ if(e.key === 'Enter') go() });
  });

  preparerFlux();
  preparerFutur();
  grapheEnergie('secteur');
  document.querySelectorAll('#energie-vue button').forEach(b=>{
    if(!b.dataset.pret){ b.dataset.pret = 1; b.addEventListener('click', ()=>grapheEnergie(b.dataset.vue)) }
  });
  /* consommation d'ENAF annuelle par destination, avec les repères de la trajectoire ZAN */
  empileParent($('graph-enaf'), 'conso_enaf_ha');
  /* inventaire ORECAN de NCPA : GES par secteur, chaleur renouvelable par filière */
  empileParent($('graph-ges'), 'ges_orecan_teqco2');
  empileParent($('graph-chaleur'), 'prod_chaleur_enr_mwh');
  barres100($('graph-biodiv'), CHIFFRES_CLES.find(x=>x[0] === 'biodiversite')[1].map(ind=>({lib: IND[ind].c, ind})));

  /* couverture : thèmes, composantes, PCAET */
  const parComp = {};
  IDS.forEach(i=>{ if(IND[i].comp) parComp[IND[i].comp] = (parComp[IND[i].comp] || 0) + 1 });
  const avecInd = D.actions.filter(a=>a.ind.some(i=>IND[i])).length;
  const p92 = D.p92.filter(p=>p.ind.some(i=>IND[i])).length;
  $('synthese-couverture').innerHTML = `
    <h3 style="margin-top:0">Thèmes du plan (${D.themes.filter(t=>t.v0).length} sur ${D.themes.length} couverts)</h3>
    <div>${D.themes.map(t=>`<span class="puce-comp" style="${t.v0 ? '' : 'background:#fff;color:#6B706A;border-style:dashed'}" title="${esc(t.contenu)}">${t.v0 ? '✓ ' : ''}${esc(t.l)}</span>`).join('')}</div>
    <h3>Composantes environnementales du PCAET</h3>
    <table><tbody>${D.composantes.map(c=>`<tr><td>${esc(c)}</td><td class="n">${parComp[c] ? parComp[c] + ' indicateur' + (parComp[c] > 1 ? 's' : '') : '<span class="muted">à venir</span>'}</td></tr>`).join('')}</tbody></table>
    <h3>Suivi du PCAET</h3>
    <p class="petit" style="margin:0">${avecInd} actions sur ${D.actions.length} ont déjà un indicateur dans l'observatoire ·
      ${p92} indicateur${p92 > 1 ? 's' : ''} sur ${D.p92.length} de la page 92 ${p92 > 1 ? 'sont suivis' : 'est suivi'}, dont certains approchés.
      <a href="#pcaet/actions">Voir le suivi</a>.</p>`;
}
