/* ==========================================================================
   09. SOURCES ET MÉTHODE : journal des sources, règles de calcul, vigilance
   ========================================================================== */
RENDU.sources = function(){
  const nbInd = id=>id === 'climadiag' ? CLIMAT_FUTUR.length : IDS.filter(i=>IND[i].src === id).length;
  $('sources-table').innerHTML = `<table><thead><tr><th>Producteur</th><th>Jeu de données</th><th>Accès</th><th>Millésime</th>
    <th>Collecte</th><th class="n">Lignes</th><th class="n">Indicateurs</th><th>Licence</th></tr></thead><tbody>`
    + D.sources.map(s=>`<tr id="source-${esc(s.id)}"><td><b>${esc(s.p)}</b></td><td>${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.jeu)}</a>` : esc(s.jeu)}
        ${s.rem ? `<br><span class="petit muted">${esc(s.rem)}</span>` : ''}</td><td class="petit">${esc(s.acces)}</td><td class="petit">${esc(s.millesime)}</td>
        <td class="petit">${esc(s.collecte) || '<span class="muted">non collecté</span>'}</td><td class="n">${fmt(s.n)}</td><td class="n">${nbInd(s.id)}</td>
        <td class="petit">${esc(s.lic)}</td></tr>`).join('') + '</tbody></table>';

  $('methode').innerHTML = `<h2>Règles de calcul</h2><ul class="serre petit">
    <li><b>Format long</b> : une ligne = une commune × un indicateur × une année, plus une ligne NCPA. Ajouter un indicateur n'ajoute que des lignes.</li>
    <li><b>Référentiel</b> : les ${CODES.length} codes INSEE actuels. Un ancien code (commune fusionnée) est rattaché à sa commune nouvelle par les successions du Code officiel géographique, jamais par le nom.</li>
    <li><b>Surfaces</b> : calculées en Lambert 93 (EPSG:2154). Les zonages d'une même famille sont fusionnés avant le calcul des parts (une ZNIEFF I incluse dans une ZNIEFF II n'est pas comptée deux fois entre elles, ZSC et ZPS sont fusionnées).</li>
    <li><b>Échelle</b> : une valeur communale quand la source la donne (ALDO, recensement…) ; un équipement qui sert plusieurs communes (station d'épuration, ouvrage de prélèvement) est compté dans sa commune d'implantation, jamais recopié sur les communes qu'il dessert ; une donnée publiée pour l'EPCI, une station de mesure ou un service intercommunal reste à l'échelle de NCPA : hors de la carte, dans l'encadré « À l'échelle de NCPA » de la fiche commune.</li>
    <li><b>Agrégat NCPA</b> : somme pour les effectifs et les volumes, recalcul sur l'ensemble du territoire pour les parts et les ratios, maximum pour les classes. Jamais de moyenne de parts communales.</li>
    <li><b>Absence ≠ zéro</b> : une valeur absente reste vide. Le secret statistique est signalé « partiel ». Une commune sans réseau de gaz n'a pas de valeur de gaz.</li>
    <li><b>Contrôles bloquants</b> avant chaque construction : codes, doublons, parts entre 0 et 100, unités, statuts et années, cohérence de la ligne NCPA avec les communes, pics isolés d'une année à l'autre, journal des sources complet.</li>
    <li><b>Exports</b> : CSV au format long (séparateur « ; », virgule décimale), GeoJSON de la couche communale avec l'indicateur affiché, PNG de la carte.</li></ul>`;

  $('vigilance').innerHTML = `<h2>Points de vigilance</h2>
    <div class="alerte"><b>Couverture partielle.</b> ${D.sources.length} sources ; ${D.themes.filter(t=>t.v0).length} thèmes couverts sur les ${D.themes.length} du plan (${D.themes.filter(t=>!t.v0).map(t=>esc(t.l)).join(', ') || 'aucun manquant'} à venir). ${avancementSaisi() ? '' : "L'avancement des actions du PCAET n'est pas encore renseigné. "}Les objectifs chiffrés sont provisoires, en attente du PCAET approuvé.</div>
    <ul class="serre petit">
    <li><b>Zonages ≠ protection.</b> Les ZNIEFF sont des inventaires de connaissance ; seules les APPB, réserves et terrains du Conservatoire du littoral relèvent ici d'une protection.</li>
    <li><b>CatNat</b> : mesure les événements reconnus depuis 1982, pas l'exposition actuelle au risque.</li>
    <li><b>Énergie</b> : à la commune, électricité et gaz de réseau seulement ; fioul, bois et carburants (ORECAN) sont connus pour NCPA seulement. Ratios par habitant permanent : les communes touristiques paraissent plus consommatrices.</li>
    <li><b>Production renouvelable</b> : le registre agrège les installations de moins de 36 kW, et une partie n'est rattachée à aucune commune. Le total NCPA les inclut.</li>
    <li><b>Climat futur</b> : des projections, pas des observations. La médiane se lit avec sa fourchette ; la référence (1976-2005, pour NCPA) n'est pas celle des températures observées (1961-1990, Caen-Carpiquet).</li>
    <li><b>Consommation d'espaces</b> : issue des fichiers fonciers, elle mesure un flux annuel ; l'OCS GE (2020, 2023) mesure le stock artificialisé.</li>
    <li><b>Évolutions</b> : à partir de six années publiées, les tuiles comparent les moyennes des trois premières et des trois dernières (dix et dix à partir de trente années) ; en écart absolu pour les parts, les températures et les petits effectifs.</li>
    <li><b>Carbone (ALDO)</b> : stocks de référence régionaux appliqués aux surfaces du CITEPA, pas des mesures ; un ordre de grandeur, utile pour comparer et suivre la tendance.</li>
    <li><b>Stations d'épuration</b> : la conformité réglementaire (depuis 2023) est plus exigeante que la conformité nationale des années précédentes ; la série a une rupture.</li>
    <li><b>Millésimes hétérogènes</b> : chaque valeur affiche son année ; ne pas additionner des années différentes.</li>
    <li><b>Données internes</b> (SDEC ENERGIE, SYVEDAC, services NCPA) : jamais dans ce dépôt sans validation, il est destiné à être public.</li></ul>`;
};
