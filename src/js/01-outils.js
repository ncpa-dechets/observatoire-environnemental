/* ==========================================================================
   01. OUTILS : accès aux données, formats, palettes, exports
   DATA vient de build_site.py : valeurs[indicateur][code][année] = nombre | null
   ========================================================================== */
'use strict';
const D = DATA, NCPA = D.ncpa, IND = D.indicateurs;
const CODES = Object.keys(D.communes).sort((a,b)=>D.communes[a].localeCompare(D.communes[b],'fr'));
/* un code de commune de NCPA (jamais une propriété héritée : « constructor », « __proto__ ») */
const estCommune = c => Object.prototype.hasOwnProperty.call(D.communes, c);
const NOM = c => c===NCPA ? 'NCPA (ensemble)' : (D.communes[c] || c);
const THEME = Object.fromEntries(D.themes.map(t=>[t.id,t]));
const SOURCE = Object.fromEntries(D.sources.map(s=>[s.id,s]));
const ACTION = Object.fromEntries(D.actions.map(a=>[a.code,a]));
const IDS = Object.keys(IND);
/* indicateur connu par commune ; « territoire » : valeur de NCPA seulement (station météo, inventaire par EPCI) */
const communal = i=>IND[i]?.agr !== 'territoire';
/* indicateur à catégories (spécialisation agricole) : la valeur est un code, sans rang, médiane ni total NCPA ;
   seuils = codes, libSeuils = libellés, pal = couleurs, dans le même ordre (indicateurs_def.csv) */
const estCategoriel = i=>IND[i]?.rep === 'categories';
function categorie(ind, v){
  const i = IND[ind], k = v == null ? -1 : i.seuils.indexOf(v);
  return k < 0 ? null : {code: v, lib: i.libSeuils[k], couleur: i.pal[k]};
}
/* « Bovin mixte (11 communes), Polyculture, polyélevage (10)… » : les n catégories les plus fréquentes */
function resumeCategories(ind, annee = derniere(ind), n = 2){
  const cl = classesCategories(ind, annee);
  return cl.slice(0, n).map((c, k)=>`${esc(c.lib)} (${c.n}${k ? '' : ' communes'})`).join(', ') + (cl.length > n ? '…' : '');
}
/* pastille de couleur d'une catégorie, devant son libellé */
const pastille = c=>`<i class="pastille" style="background:${c}"></i>`;

/* une teinte, du clair au foncé (variables --seq-* du gabarit) */
const SEQ = ['#EEF1E6','#CFD8B8','#9FB27F','#6B8A4E','#3F5F2C'];
/* pressions et risques (artificialisation, nitrates, bruit…) : du sable au brun ; le vert dirait « favorable » et le rouge est
   réservé à l'alerte. `palette` = pression dans indicateurs_def.csv ; mêmes teintes dans projet_qgis.py */
const PRESSION = ['#F8EFDF','#EBCB9B','#D79C58','#A9652A','#663512'];
const ABSENT = '#F2F0EB';                    /* fond des hachures « donnée absente » */
const ZERO = '#FBFAF7';                      /* classe « 0 », distincte de l'absence */
/* divergente : dans la trajectoire (verts) → au-delà (rouges) */
const DIV = ['#3F5F2C','#9FB27F','#F2C9A0','#D9774A','#B91E27'];
/* commune choisie dans les graphiques, les mini-cartes et les classements (--maree) */
const COUL_SEL = '#2A6F7F';
/* catégorielles, ordre fixe, validées (dataviz/validate_palette.js, mode clair) ; le gris final = « autre » */
const PAL_SECTEURS = ['#00869E','#C2741A','#7B57B0','#4F8F2A','#A8A39A'];      /* résidentiel, tertiaire, industrie, agriculture, non affecté */
const PAL_DESTINATIONS = ['#C4502E','#00869E','#B88A12','#6A55A8','#8C877E'];  /* habitat, activité, mixte, infrastructures, inconnue */
const PAL_ENERGIE = ['#00869E','#C2741A'];                                     /* électricité, gaz */
/* flux d'énergie : fossile, électricité, renouvelable ; brun et vert plus écartés que ceux des secteurs, que confond un
   lecteur daltonien (le vert, clair, est toujours doublé d'une étiquette) */
const PAL_FAMILLES_ENERGIE = ['#A9501C','#00869E','#7DB342'];
/* GES d'ORECAN : mêmes couleurs que les secteurs de l'Agence ORE pour résidentiel, tertiaire, industrie, agriculture */
const PAL_GES = ['#00869E','#C2741A','#B88A12','#C9C4B8','#4F8F2A','#7B57B0','#8C877E'];  /* rés., tert., routier, autres transports, agri., industrie, déchets */
const PAL_CHALEUR = ['#8A5A2B','#00869E','#B88A12','#C4502E','#E0A100'];      /* bois domestique, aérothermie, bois collectif, géothermie, solaire */
/* couches de la carte : libellé, couleur, thème (regroupement du panneau), nature.
   Nature : surfaces (par défaut), `points`, `lignes` ; points et lignes prennent une couleur par catégorie avec
   `couleurs` (et `libelles`) sur la propriété `cat` ; `petit` : points serrés (un tous les 50 m…),
   ou `tuiles` : images servies en ligne (WMS), non embarquées dans le fichier.
   Une couche embarquée se déclare ici et dans ORDRE_COUCHES (build_site.py) ; `infobulle` décrit une entité cliquée. */
const WMS_GEOPF = couche=>'https://data.geopf.fr/wms-v/ows?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&FORMAT=image/png&TRANSPARENT=true'
  + `&LAYERS=${couche}&STYLES=&CRS=EPSG:3857&BBOX={bbox-epsg-3857}&WIDTH=256&HEIGHT=256`;
const lienFiche = (url, txt)=>url ? ` · <a href="${esc(url)}" target="_blank" rel="noopener">${txt}</a>` : '';
const DEF_COUCHES = {
  zones_humides:{l:'Zones humides (DREAL)', c:'#1aa6b7', t:'biodiversite'},
  znieff1:{l:'ZNIEFF de type I', c:'#257de0', t:'biodiversite'},
  znieff2:{l:'ZNIEFF de type II', c:'#6a4ce2', t:'biodiversite'},
  natura2000:{l:'Natura 2000 (ZSC, ZPS)', c:'#00b894', t:'biodiversite'},
  protection_forte:{l:'Protection forte ou foncière', c:'#f47230', t:'biodiversite'},
  icpe:{l:'Installations classées (ICPE)', c:'#B91E27', t:'risques', points:true,
    infobulle:p=>`<b>${esc(p.nom)}</b> · ICPE ${esc(p.regime || '')}${p.seveso && p.seveso !== 'Non Seveso' ? ' · ' + esc(p.seveso) : ''} <span class="muted">${esc(p.etat || '')}</span>`},
  irep:{l:'Établissements déclarant des rejets polluants (IREP)', c:'#8C3B12', t:'risques', points:true,
    couleurs:{actif:'#8C3B12', ancien:'#B7A99A'}, libelles:{actif:'Déclarations récentes', ancien:'Plus de déclaration depuis deux ans'},
    infobulle:p=>{
      const co2 = (p.hist_co2 || []).find(h=>h[0] === p.derniere);
      return `<b>${esc(p.nom)}</b> · ${esc(p.commune)}<br><span class="muted">${esc(p.ape || '')}</span>`
        + `<br>Déclarations ${p.premiere}–${p.derniere}${co2 ? ` · CO₂ fossile ${p.derniere} : <b>${fmt(co2[1])} t</b>` : ''}`;
    },
    /* au clic : quantités chiffrées de la dernière année, historiques, polluants déclarés sous le seuil */
    fiche:p=>{
      const q = kg=>kg >= 1000 ? `${fmt(kg / 1000, kg >= 1e5 ? 0 : 1)} t` : `${fmt(kg, 1)} kg`;
      const pol = (p.polluants || []).filter(x=>x[2] > 0);
      return DEF_COUCHES.irep.infobulle(p)
        + (p.eprtr ? `<br><span class="muted petit">Activité E-PRTR : ${esc(p.eprtr)}</span>` : '')
        + (pol.length ? `<table class="petit" style="margin-top:6px;border-collapse:collapse;width:100%"><caption style="text-align:left;font-weight:600">Quantités déclarées en ${p.derniere}</caption>`
          + pol.map(x=>`<tr><td>${esc(x[1])}</td><td class="muted">${esc(x[0])}</td><td style="text-align:right;white-space:nowrap"><b>${q(x[2])}</b></td></tr>`).join('') + '</table>'
          : `<br><span class="muted">Aucune quantité au-delà du seuil de déclaration en ${p.derniere}.</span>`)
        + courbePoints(p.hist_co2, {unite:'t/an', titre:'CO₂ fossile'})
        + courbePoints(p.hist_nox, {unite:'t/an', titre:'Oxydes d\'azote'})
        + courbePoints(p.hist_so2, {unite:'t/an', titre:'Oxydes de soufre'})
        + courbePoints(p.hist_dd, {unite:'t/an', titre:'Déchets dangereux produits'})
        + ((p.sous_seuil || []).length ? `<details class="petit"><summary>${p.sous_seuil.length} polluant${p.sous_seuil.length > 1 ? 's' : ''} déclaré${p.sous_seuil.length > 1 ? 's' : ''} sous le seuil en ${p.derniere}</summary>${p.sous_seuil.map(esc).join('<br>')}</details>` : '')
        + '<span class="muted petit">Registre des émissions polluantes (IREP, Géorisques). Seules les quantités au-delà du seuil de déclaration sont chiffrées.</span>';
    }},
  irve:{l:'Stations de recharge (IRVE)', c:'#1E9E5A', t:'mobilite', points:true,
    infobulle:p=>`<b>${esc(p.nom || 'Station de recharge')}</b> · ${p.nb_pdc} point${p.nb_pdc > 1 ? 's' : ''} de charge`
      + (p.kw_max ? `, jusqu'à ${fmt(p.kw_max)} kW` : '')
      + `<br><span class="muted">${[p.amenageur, p.implantation, p.acces, p.adresse].filter(Boolean).map(esc).join(' · ')}</span>`},
  amenagements_cyclables:{l:'Aménagements cyclables', c:'#1E9E5A', t:'mobilite', lignes:true,
    couleurs:{voie_verte:'#1E9E5A', piste:'#257de0', bande:'#C2741A', autre:'#8C877E'},
    libelles:{voie_verte:'Voie verte', piste:'Piste cyclable', bande:'Bande ou double sens', autre:'Autre aménagement'},
    infobulle:p=>`<b>${esc(p.type)}</b>${p.nom ? ' · ' + esc(p.nom) : ''} <span class="muted">OpenStreetMap</span>`},
  bruit_lden:{l:'Bruit des routes et du fer (Lden, CBS 2022)', c:'#C2741A', t:'nuisances', opacite:0.3,
    couleurs:{'55':'#F2D27A', '60':'#E9A84C', '65':'#D9762B', '70':'#B91E27', '75':'#6E1423'},
    libelles:{'55':'55–60 dB', '60':'60–65 dB', '65':'65–70 dB', '70':'70–75 dB', '75':'75 dB et plus'},
    infobulle:p=>`<b>${esc(p.nom_site)}</b><br><span class="muted">${esc(p.type)} · DDTM du Calvados</span>`},
  classement_sonore:{l:'Voies classées bruyantes', c:'#B91E27', t:'nuisances', lignes:true,
    couleurs:{'1':'#6E1423', '2':'#B91E27', '3':'#D9762B', '4':'#E9A84C', '5':'#C9B98A'},
    libelles:{'1':'Catégorie 1 (300 m)', '2':'Catégorie 2 (250 m)', '3':'Catégorie 3 (100 m)', '4':'Catégorie 4 (30 m)', '5':'Catégorie 5 (10 m)'},
    infobulle:p=>`<b>${esc(p.nom || p.type)}</b> · ${esc(p.type)} de catégorie ${esc(p.cat)}<br><span class="muted">secteur affecté de ${p.largeur} m de part et d'autre · classement sonore 2024</span>`},
  eclairage_nocturne:{l:'Éclairage public la nuit (changements détectés)', c:'#E0B13A', t:'nuisances', opacite:0.45,
    note:'dernier changement détecté par satellite',
    couleurs:{E:'#1F2D50', R:'#6A7FB5', A:'#E0B13A', D:'#E8772E', X:'#BDB8AE', HT:'#EFECE6'},
    libelles:{E:'Extinction en cœur de nuit', R:'Extinction partielle ou rénovation', A:'Abandon de l\'extinction ou extension',
      D:'Extension du parc', X:'Aucun changement détecté', HT:'Non étudiée (trop peu éclairée)'},
    infobulle:p=>`<b>${esc(p.nom)}</b> · ${esc(DEF_COUCHES.eclairage_nocturne.libelles[p.cat] || '')}`
      + (p.detail ? `<br>${esc(p.detail)}` : '')
      + `<br><span class="muted">Radiance ${p.radiance != null ? fmt(p.radiance, 2) + ' nW/cm²/sr' : 'n.d.'} en ${p.annee} · Cerema, satellite VIIRS</span>`},
  haies:{l:'Haies (bocage)', c:'#4F8F2A', t:'biodiversite', tuiles:WMS_GEOPF('HAIES.BOCAGES'), minzoom:11, note:'visibles en zoomant',
    attribution:'© IGN, OFB – Dispositif de suivi des bocages'},
  /* légende : les classes de CarHab présentes dans NCPA, couleurs de la légende officielle (Carhab_legende_hexagone) */
  carhab:{l:'Habitats naturels (CarHab)', c:'#73BAB2', t:'biodiversite', tuiles:WMS_GEOPF('Carhab_habitat'), minzoom:10,
    note:'visibles en zoomant ; carte modélisée au 1/25 000, zones bâties non cartographiées',
    attribution:'© PatriNat (OFB, MNHN) – CarHab',
    couleurs:{oah:'#9D5293', oam:'#DA3B3B', obh:'#73BAB2', obm:'#A6CB84', obs:'#E0DC5E',
      fah:'#58144F', fam:'#7F2121', fbh:'#2A5D62', fbm:'#394B26', fbs:'#59510C',
      eau:'#45A0D9', min:'#CFDBC1', cult:'#E9E9E9'},
    libelles:{oah:'Milieu ouvert, sol acide et humide', oam:'Milieu ouvert, sol acide et mésique',
      obh:'Milieu ouvert, sol basique et humide', obm:'Milieu ouvert, sol basique et mésique',
      obs:'Milieu ouvert, sol basique et sec', fah:'Forêt, sol acide et humide', fam:'Forêt, sol acide et mésique',
      fbh:'Forêt, sol basique et humide', fbm:'Forêt, sol basique et mésique', fbs:'Forêt, sol basique et sec',
      eau:'Milieu aquatique', min:'Milieu minéral', cult:'Habitat cultivé'}},
  tvb_reservoirs:{l:'Réservoirs de biodiversité (SRCE 2014)', c:'#2E6B1F', t:'biodiversite', opacite:0.3,
    couleurs:{humide:'#2A7FB8', littoral:'#00A0A0', boise:'#2E6B1F', ouvert:'#B5A33B'},
    libelles:{humide:'Milieux humides', littoral:'Milieux littoraux', boise:'Milieux boisés', ouvert:'Milieux ouverts'},
    infobulle:p=>`<b>${esc(p.nom_site)}</b><br><span class="muted">${esc(p.type)}, repris par le SRADDET</span>`},
  tvb_corridors:{l:'Corridors écologiques (SRCE 2014)', c:'#6BAF4F', t:'biodiversite', opacite:0.22,
    note:'matrices verte et bleue au 1/100 000',
    couleurs:{B1:'#2A7FB8', B2:'#9CC8E6', V1:'#4F8F2A', V2:'#A6CB84', V3:'#D9E8C9'},
    libelles:{B1:'Corridor bleu fragile', B2:'Corridor bleu robuste', V1:'Corridor vert fragile', V2:'Corridor vert robuste',
      V3:'Corridor vert très robuste'},
    infobulle:p=>`<b>${esc(p.nom_site)}</b><br><span class="muted">${esc(p.type)}</span>`},
  baignade:{l:'Sites de baignade', c:'#00869E', t:'littoral', points:true,
    infobulle:p=>`<b>${esc(p.nom)}</b> · baignade en ${esc(p.type)} · qualité <b>${esc((p.qualite || '').toLowerCase())}</b> <span class="muted">(saisons 2021–2024)</span>`},
  stations_eau:{l:'Stations de mesure de la qualité de l\'eau', c:'#00869E', t:'eau', points:true,
    couleurs:{riviere:'#00869E', nappe:'#7B57B0'}, libelles:{riviere:'Cours d\'eau', nappe:'Nappe (source, forage, puits)'},
    infobulle:p=>`<b>${esc(p.nom)}</b>${p.cours_eau ? ' · ' + esc(p.cours_eau) : ''}${p.commune ? ' · ' + esc(p.commune) : ''}`
      + (p.nitrates != null ? `<br>Nitrates : <b>${fmt(p.nitrates, 1)} mg/L</b> <span class="muted">(${p.cat === 'riviere' ? 'percentile 90' : 'moyenne'} ${p.an_nitrates})</span>` : '')
      + (p.phosphore != null ? `<br>Phosphore total : <b>${fmt(p.phosphore, 2)} mg/L</b> <span class="muted">(percentile 90 ${p.an_phosphore})</span>` : '')
      + (p.chlorures != null ? `<br>Chlorures : <b>${fmt(p.chlorures)} mg/L</b> <span class="muted">(moyenne ${p.an_chlorures})</span>` : '')
      + (p.conductivite != null ? `<br>Conductivité : <b>${fmt(p.conductivite)} µS/cm</b> <span class="muted">(moyenne ${p.an_conductivite})</span>` : '')
      + (p.sodium != null ? `<br>Sodium : <b>${fmt(p.sodium)} mg/L</b> <span class="muted">(moyenne ${p.an_sodium})</span>` : '')
      + (p.marais ? '<br><span class="muted">Commune du marais de la Dives</span>' : ''),
    /* au clic : infobulle et évolution de la salinité (moyennes annuelles, références de l'eau potable) */
    fiche:p=>DEF_COUCHES.stations_eau.infobulle(p)
      + courbePoints(p.hist_chlorures, {ref:250, unite:'mg/L', titre:'Chlorures'})
      + courbePoints(p.hist_conductivite, {ref:1100, unite:'µS/cm', titre:'Conductivité à 25 °C'})
      + (p.hist_chlorures || p.hist_conductivite ? '<span class="muted petit">Signaux de salinisation, insuffisants seuls pour conclure à une intrusion marine. Hub\'Eau (ADES).</span>' : '')},
  erosion_cotiere:{l:'Évolution du trait de côte 2000–2020', c:'#B91E27', t:'littoral', points:true, petit:true,
    couleurs:{recul:'#B91E27', stable:'#B88A12', avancee:'#1E9E5A', ouvrage:'#5C5F5A', manquant:'#C9C5BC'},
    libelles:{recul:'Recul', stable:'Non perceptible', avancee:'Avancée', ouvrage:'Ouvrages (côte fixée)', manquant:'Traits de côte manquants'},
    infobulle:p=>{
      const t = v=>v == null ? 'n.d.' : `${v > 0 ? '+' : v < 0 ? '−' : ''}${fmt(Math.abs(v), 2)} m/an`;
      return `<b>${esc(p.commune)}</b> · ${esc(p.milieu || '')}<br>1950–2020 : <b>${t(p.taux_1950_2020)}</b> · 2000–2020 : <b>${t(p.taux_2000_2020)}</b> · 2010–2020 : <b>${t(p.taux_2010_2020)}</b>`
        + '<br><span class="muted">Cerema, INEC 2026 (− : recul)</span>';
    }},
  step:{l:'Stations d’épuration', c:'#2A6F7F', t:'services', points:true,
    couleurs:{conforme:'#2A6F7F', non_conforme:'#B91E27', inconnue:'#8C877E'},
    libelles:{conforme:'Conforme (équipement et performance)', non_conforme:'Non conforme', inconnue:'Conformité inconnue'},
    infobulle:p=>{
      const conf = {conforme:'conforme', non_conforme:'<b>non conforme</b>', inconnue:'inconnue'};
      return `<b>${esc(p.nom)}</b> · ${esc(p.commune)}${p.hors_ncpa ? ' <span class="muted">(hors NCPA)</span>' : ''}`
        + `<br>Capacité <b>${fmt(p.capacite)} EH</b> · charge maximale ${fmt(p.charge)} EH${p.taux != null ? ` (<b>${p.taux} %</b>)` : ''} <span class="muted">${p.annee}</span>`
        + `<br>Équipement ${conf[p.equipement]} · performance ${conf[p.performance]}${p.cause ? ` <span class="muted">(${esc(p.cause)})</span>` : ''}`
        + `<br>Communes de NCPA raccordées : ${p.raccordees.length ? p.raccordees.map(esc).join(', ') : 'aucune'}${p.autres_communes ? ` <span class="muted">+ ${p.autres_communes} hors NCPA</span>` : ''}`
        + `<br><span class="muted">${[p.filiere, p.mise_en_service ? 'en service depuis ' + p.mise_en_service : '', p.exploitant].filter(Boolean).map(esc).join(' · ')}</span>`;
    }},
  rge:{l:'Entreprises RGE', c:'#7B57B0', t:'habitat', points:true,
    infobulle:p=>`<b>${esc(p.nom)}</b> · ${esc(p.commune)}<br><span class="muted">${(p.domaines || []).map(esc).join(' · ')}</span>`},
  arrets_tc:{l:'Arrêts de transport en commun', c:'#1B211F', t:'mobilite', points:true,
    couleurs:{train:'#1F5FA8', car:'#1B211F', bus:'#8C877E'}, libelles:{train:'Gare (train)', car:'Car régional', bus:'Bus urbain'},
    infobulle:p=>`<b>${esc(p.nom)}</b> · ${esc(p.commune)}<br>${(p.lignes || []).map(esc).join(', ')} · <b>${p.passages}</b> passage${p.passages > 1 ? 's' : ''} le mardi de référence`},
  covoiturage:{l:'Lieux de covoiturage', c:'#C2741A', t:'mobilite', points:true,
    infobulle:p=>`<b>${esc(p.nom && p.nom !== 'NC' ? p.nom : 'Lieu de covoiturage')}</b> · ${esc(p.type || '')}`
      + `${p.places != null ? ` · ${p.places} place${p.places > 1 ? 's' : ''}` : ' · places non déclarées'}`
      + (p.adresse ? `<br><span class="muted">${esc(p.adresse)}</span>` : '')},
  unites_paysageres:{l:'Unités paysagères (atlas DREAL 2024)', c:'#8C877E', t:'patrimoine', opacite:0.22,
    couleurs:{'03':'#00869E', '04':'#7B57B0', '07':'#4F8F2A', '08':'#B88A12', '10':'#C4502E'},
    libelles:{'03':'Littoral du Bessin à la Dives', '04':'Littoral de la Dives à la Touques', '07':'Plateaux et vallées du Pays d’Auge',
      '08':'Marais de la Dives et coteaux', '10':'Plaine de Caen'}},
  abords_mh:{l:'Abords des monuments historiques', c:'#C2741A', t:'patrimoine'},
  sites_proteges:{l:'Sites classés et inscrits', c:'#4F8F2A', t:'patrimoine', opacite:0.25,
    couleurs:{classe:'#2E6B1F', inscrit:'#9FB27F'}, libelles:{classe:'Site classé', inscrit:'Site inscrit'}},
  spr:{l:'Site patrimonial remarquable', c:'#7B57B0', t:'patrimoine', opacite:0.25},
  monuments_historiques:{l:'Monuments historiques', c:'#7B3B6B', t:'patrimoine', points:true,
    couleurs:{classe:'#7B3B6B', inscrit:'#E9A84C'}, libelles:{classe:'Classé (au moins en partie)', inscrit:'Inscrit'},
    infobulle:p=>`<b>${esc(p.nom)}</b> · ${esc(p.commune)}${p.siecle ? ` <span class="muted">${esc(p.siecle)}</span>` : ''}`
      + `<br>${esc(p.protection || '')}${lienFiche(p.url, 'notice Mérimée')}`},
  lieux_culture:{l:'Lieux culturels', c:'#00869E', t:'patrimoine', points:true,
    couleurs:{bibliotheque:'#00869E', cinema:'#C4502E', librairie:'#B88A12', autre:'#7B57B0'},
    libelles:{bibliotheque:'Bibliothèque', cinema:'Cinéma', librairie:'Librairie, presse', autre:'Autre (spectacle, musée)'},
    infobulle:p=>`<b>${esc(p.nom)}</b> · ${esc(p.commune)}<br><span class="muted">${[p.type, p.label].filter(Boolean).map(esc).join(' · ')}</span>`},
};
const DEF_SURFACE = p=>`<b>${esc(p.nom_site)}</b> · ${esc(p.type)}${lienFiche(p.url_fiche, 'fiche INPN')}`;
const COULEURS_COUCHES = Object.fromEntries(Object.entries(DEF_COUCHES).map(([k, d])=>[k, d.c]));
const LIB_COUCHES = Object.fromEntries(Object.entries(DEF_COUCHES).map(([k, d])=>[k, d.l]));
const estPoints = k=>!!DEF_COUCHES[k]?.points;
const estLignes = k=>!!DEF_COUCHES[k]?.lignes;
const estTuiles = k=>!!DEF_COUCHES[k]?.tuiles;
const idCouche = k=>estPoints(k) ? 'z-' + k + '-points' : estLignes(k) ? 'z-' + k + '-trait' : estTuiles(k) ? 'z-' + k + '-tuiles' : 'z-' + k + '-aplat';
/* couches proposées : les embarquées (ordre de build_site.py), puis les couches en ligne */
const clesCouches = ()=>[...Object.keys(COUCHES), ...Object.keys(DEF_COUCHES).filter(k=>estTuiles(k) && !COUCHES[k])];
const coucheConnue = k=>!!(COUCHES[k] || estTuiles(k));
const LIB_DISPO = {O:'Données ouvertes', P:'En partie ouvertes', D:'À demander à un partenaire', I:'Données NCPA'};
/* avancement des actions saisi par les services (classeur de suivi, lignes validées) → classe CSS */
const LIB_AV = {'Pas commencée':'pas-commencee', 'En cours':'en-cours', 'Réalisée':'realisee', 'Abandonnée':'abandonnee',
  'Reportée':'reportee', 'à renseigner':'vide'};

const esc = s => String(s ?? '').replace(/[&<>"']/g, ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const $ = id => document.getElementById(id);

/* années renseignées d'un indicateur, toutes communes confondues ; mémorisées (les données ne changent pas) */
const ANNEES = {};
function annees(ind){
  if(ANNEES[ind]) return ANNEES[ind];
  const s = new Set();
  Object.values(D.valeurs[ind] || {}).forEach(o=>Object.keys(o).forEach(a=>s.add(+a)));
  return ANNEES[ind] = [...s].sort((a,b)=>a-b);
}
/* indicateurs de détail qui décomposent `ind` (secteurs, destinations), dans l'ordre de déclaration */
function enfants(ind){ return IDS.filter(i=>IND[i].parent === ind) }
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
  if(v == null || estCategoriel(ind)) return null;
  const tous = valeursCommunes(ind, annee).map(x=>x[1]).filter(x=>x!=null);
  return {rang: tous.filter(x=>x > v).length + 1, sur: tous.length};
}

const NF = {};
function fmt(v, d = 0){
  if(v == null || isNaN(v)) return 'n.d.';
  NF[d] = NF[d] || new Intl.NumberFormat('fr-FR', {minimumFractionDigits:d, maximumFractionDigits:d});
  return NF[d].format(v);
}
function fmtInd(ind, v){
  const i = IND[ind];
  if(!i) return fmt(v);
  if(i.rep === 'categories') return categorie(ind, v)?.lib || 'n.d.';
  if(i.u === 'classe') return v == null ? 'n.d.' : 'classe ' + fmt(v);
  return fmt(v, i.d);
}
function unite(ind){ const u = IND[ind].u; return (u === 'nb' || u === 'classe' || u === 'catégorie') ? '' : u }
/* « population DGF 2026 : 12 529, soit 3,36 × la population municipale » (fiches, atlas, rapport) */
function phraseDGF(code){
  const a = derniere('population_dgf'), p = val('population_dgf', code, a), r = val('rapport_pop_dgf_municipale', code, a);
  if(p == null) return '';
  return `population DGF ${a} <b>${fmtU('population_dgf', p)}</b>${r != null ? `, soit ${fmt(r, 2)} × la population municipale` : ''}`;
}
function fmtU(ind, v){
  const s = fmtInd(ind, v), u = unite(ind);
  return (s === 'n.d.' || !u) ? s : s + ' ' + u;
}
const EXPLICATION_STATUT = {
  'partiel': "Valeur incomplète : secret statistique (consommations) ou donnée non déclarée par la source (places de covoiturage).",
  'année en cours': "L'année n'est pas terminée : le décompte s'arrête à la date de collecte.",
  'provisoire': "Valeur provisoire : la source la révise pendant plusieurs années (parc de véhicules, mis à jour avec les contrôles techniques ; observations naturalistes, publiées avec retard).",
  'dont non localisées': "Le total NCPA inclut des installations que le registre ne rattache à aucune commune : il dépasse la somme des communes.",
  'estimée': "Valeur signalée comme estimée par la source : la commune compte peu d'exploitations (secret statistique)."
};
/* note sous un classement : le sens de l'astérisque selon les statuts présents (secret statistique, valeur provisoire…) */
const NOTE_STATUT = {'partiel':'valeur partielle (secret statistique)', 'provisoire':'valeur provisoire', 'année en cours':'année en cours',
  'dont non localisées':'total avec des installations non localisées', 'estimée':'valeur estimée par la source'};
function noteStatuts(statuts){
  const s = [...new Set(statuts.filter(Boolean))];
  return s.length ? `<p class="petit muted">* ${s.map(x=>esc(NOTE_STATUT[x] || x)).join(' ; ')}.</p>` : '';
}
function badgeStatut(s){
  return s ? `<span class="statut" title="${esc(EXPLICATION_STATUT[s] || s)}">${esc(s)}</span>` : '';
}
function metaInd(ind, annee = derniere(ind)){
  const s = SOURCE[IND[ind].src];
  return `${annee ?? ''}${s ? ' · ' + esc(s.p.split(/[,(]/)[0].trim()) : ''}`;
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
