# Feuille de route

D'après le plan de démarrage v2 (3 décembre 2026). Chaque phase est utilisable seule.

## Phase 0 — Décembre 2026 : cadrage

- [x] Cahier 1 récupéré : c'est l'évaluation environnementale stratégique (SDEC ENERGIE, version projet de juin 2019),
  état initial, incidences et mesures ERC, dispositif de suivi (source du tableau p. 92), annexe des actions
- [x] Projet de PCAET soumis à la consultation (juin 2025) : cahier 3 (stratégie, encore celle de 2019), cahier 4
  (plan d'actions, 97 fiches), synthèse et note de comparaison des stratégies 2019 et 2023 (objectifs révisés)
- [ ] Récupérer la version approuvée du PCAET (délibération de l'automne 2025), le cahier 3 révisé, le bilan à 3 ans et
  l'avancement des actions
- [ ] Note de cadrage (objectifs, public, porteur) à faire valider
- [ ] Contacter le SDEC ENERGIE et le SYVEDAC pour les données de suivi
- [x] Table des actions du PCAET (`data/config/pcaet_actions.csv`, 37 actions reliées à une donnée) et référentiel des 38 communes
- [x] Table des actions complétée d'après l'annexe de l'EES : 68 actions ajoutées (105 en tout, 122 annoncées), rien de
  supprimé ni renuméroté
- [x] Actions recalées sur le cahier 4 (97 fiches, 20 actions-phares, numérotation du cahier 4) : MOB2.2 et MOB2.3,
  MOB5.1 et MOB5.2, DYN1.2 et DYN1.3 échangées ; MOB3.2, ECO3.2 et ECO3.3 ajoutées ; AM1 et AGRI1 dans l'axe 6. Les
  10 actions de 2019 sans fiche propre sont regroupées dans une autre (remarque de la fiche d'accueil), aucune n'est
  abandonnée
- [ ] Inventorier les scripts existants réutilisables (mobilité, eau, urbanisme, déchets)

## Phase 1 — Janvier 2027 : socle et prototype

- [x] Arborescence, format long avec `composante` et `id_action_pcaet`, journal des sources, contrôles bloquants
- [x] Zonages INPN, risques Géorisques, énergie Agence ORE / ODRÉ, consommation d'espaces Cerema
- [x] Page HTML v0 : synthèse, carte, indicateurs filtrables par composante, fiche commune, suivi PCAET, sources
- [x] GeoPackage local pour QGIS (`sorties/observatoire.gpkg`)
- [x] Refonte cartographique : carte plein écran, aplats et cercles proportionnels superposables, découpages (Jenks, quantiles, seuils), tiroir d'analyse, graphiques de la synthèse, de la fiche et des indicateurs ; énergie par secteur et ENAF par destination
- [x] **Chantier 2** — OCS GE (Calvados, 2020, 2023 + différentiel) : surfaces artificialisées et imperméabilisées, formations herbacées et terres agricoles artificialisées (4 indicateurs de la p. 92)
- [x] OCS GE × RPG : prairies artificialisées 2020–2023, prairies converties en terres agricoles (2 indicateurs de la p. 92)
- [x] Zones humides et milieux prédisposés (DREAL Normandie), couche sur la carte
- [x] Habitats naturels et semi-naturels (CarHab, PatriNat) : parts par grand type d'habitat et sur sol humide, couche en images sur la carte

## Phase 2 — Février–mars 2027 : élargissement

- [x] **Chantier 3** — Eau : prélèvements (BNPE), eau du robinet (Hub'Eau), sécheresse (VigiEau depuis 2010), baignade (TACCT)
- [x] Eau, suite : nitrates et phosphore des cours d'eau, nitrates des nappes (Hub'Eau)
- [x] Salinité des nappes (Hub'Eau, ADES) : chlorures, conductivité, sodium depuis 1992, analyses au-delà des
  références de l'eau potable, zoom sur le marais de la Dives, fiche de chaque qualitomètre
- [ ] Salinité, suite : périmètre de la charte du marais de la Dives à la place de la ZNIEFF II ; piézomètres du
  marais s'il en existe hors du réseau ADES
- [ ] Eau, suite : pesticides (cours d'eau, nappes, eau distribuée), nitrates dans l'eau distribuée ; état écologique DCE
- [x] **Chantier 3** — Littoral : indicateur national de l'érosion côtière (mise à jour 2026)
- [x] Climat observé (Météo-France) ; air : émissions de polluants d'Atmo Normandie ; GES : inventaire CITEPA 2016
- [x] Climat futur : projections 2030, 2050 et 2100 de Climadiag Commune (Météo-France, jeux par EPCI d'Ecolab)
- [ ] Climat futur, suite : valeurs par commune (publiées, écarts faibles dans NCPA) ; vagues de chaleur et cumuls de
  pluie (non repérés en décembre 2026) ; air : indice ATMO quotidien
- [x] ORECAN (export de janvier 2026, déposé à la main) : seulement ce que les autres sources n'ont pas : produits pétroliers,
  bois et autres énergies, chaleur renouvelable, historiques GES (2005–2023) et photovoltaïque. CITEPA, Agence ORE, Atmo et
  ODRÉ restent les sources de référence. Industrie de Ranville : 60 % des GES en 2023, procédés hors combustion 33 %
- [ ] ORECAN : vérifier les conditions de diffusion (licence) ; années douteuses à signaler (2015 transport routier,
  2019 répartition des secteurs de l'électricité) ; année de référence 2014 de l'EES à reprendre dans l'inventaire actuel
- [x] Mobilité : bornes de recharge (IRVE, MOB3.1), lieux de covoiturage (BNLC, MOB1.4)
- [x] Mobilité : aménagements cyclables (Geovelo, MOB2.1–2.2), domicile-travail INSEE (MOB1.3)
- [x] Mobilité, suite : GTFS régional (MOB4.3)
- [ ] Mobilité, suite : stationnements vélo ; fréquentation des gares (MOB4.1)
- [x] Haies (Dispositif de suivi des bocages, ENR1.2), affichées en images sur la carte
- [x] Trame verte et bleue : réservoirs et corridors des SRCE de 2014 (DREAL), couches sur la carte
- [ ] Trame verte et bleue, suite : basculer sur la cartographie mise à jour par la Région (étude de 2026, non publiée) ; trame noire régionale
- [x] Espèces observées par commune (GBIF) : toutes, oiseaux, plantes, insectes, et effort d'observation sur dix ans glissants
- [ ] Mares : inventaire PRAM du CEN Normandie (accès sur compte et demande, BD TOPO trop lacunaire : 2 mares sur NCPA), action ADAP4.4
- [x] Habitat : logements INSEE (résidences secondaires, vacance, avant 1971, fioul), DPE ADEME (part F-G) ; ménages sans voiture
- [x] Parc de voitures particulières SDES 2011– (rechargeables, Crit'Air 3 et plus, MOB3.1)
- [x] Risques : cavités, mouvements de terrain, exposition aux argiles, enveloppes des inondations (EAIP cours d'eau et submersion)
- [ ] Exposition des habitants et des logements aux risques (inondation, submersion, argiles ; âges, résidences,
  maisons et appartements) : reporté, aucun jeu Fideli communal ouvert repéré en décembre 2026. Piste de repli :
  croiser EAIP et argiles avec la BD TOPO et la population carroyée Filosofi (estimation)
- [x] Rejets des établissements industriels (IREP, 2003–) : polluants, milieux, déchets, parts du territoire,
  couche et fiches des établissements
- [ ] Couches argiles et EAIP sur la carte ; zonages réglementaires des PPR
- [x] Agriculture : RPG 2015– (prairies permanentes, cultures, retournements), bio (Agence Bio, RPG), recensement agricole 2020
- [ ] Agriculture, suite : couche des prairies permanentes sur la carte ; recensement 2030 ; séries 2000–2010 par commune (archives Agreste hors ligne)
- [x] RGE (HAB3.2), série au 1er janvier depuis 2016
- [ ] Indicateurs NCPA : picanes (RGE ALTI × RPG × OCS GE), marais de la Dives (périmètre de la charte), postes électriques inondables
- [x] Classeur de suivi des données internes (134 indicateurs : ceux des fiches du cahier 4 et les 17 de la p. 92) :
  généré, rempli à plusieurs, seules les lignes validées sont importées ; le classeur reste hors du dépôt
- [x] Nuisances : bruit des infrastructures (CBS 4e échéance, classement sonore 2024), logements exposés (BD TOPO)
- [x] Pollution lumineuse : radiance VIIRS 2014–2025 et changements d'éclairage détectés (Cerema), RES2.2
- [ ] Nuisances, suite : CBS 5e échéance (2027) ; population exposée des tableaux CBS
- [ ] Volet déchets, dont le déploiement des PAV (reprendre observatoire-epci / SINOE)
- [x] Séquestration carbone : stocks et flux ALDO par commune (ADEME), cercles signés sur la carte
- [x] Dépendance énergétique et bilan carbone (ORECAN, ALDO) : part fossile, consommation fossile par secteur,
  couverture renouvelable toutes énergies, intensité carbone de l'énergie, compensation et bilan net
- [ ] Précarité énergétique (logement, mobilité, cumul, factures, taux d'effort) : reporté, GÉODIP (ONPE) n'offre
  pas de téléchargement communal ouvert repéré en décembre 2026 ; comparaison Calvados et France prévue
- [x] Assainissement collectif : stations d'épuration de la base ERU 2016– (capacité, charge, conformité, raccordements)
- [x] Patrimoine et paysages : monuments historiques (Mérimée), abords, sites classés et inscrits, SPR (servitudes GPU),
  logements et DPE en espace protégé (secteur ABF), lieux culturels (Basilic), unités paysagères (DREAL). Écartés :
  Maisons des Illustres et jardins remarquables (aucun dans NCPA), sous-unités paysagères (non définies sur NCPA)
- [ ] Patrimoine, suite : installations solaires en secteur ABF (registre ODRÉ agrégé ; cadastre solaire Soleil 14 à
  demander au SDEC ENERGIE) ; zones de présomption de prescription archéologique (DRAC, non diffusées)
- [ ] Assainissement non collectif et indicateurs de service (SISPEA : P301.3 conformité ANC, D301.0, P204.3, P205.3) :
  NCPA est l'unique service, valeurs en agrégation `territoire`. Les extractions de data.ofb.fr répondent 403 aux
  téléchargements automatisés : fichier à déposer à la main ou rapport annuel (RPQS) de NCPA
- [ ] Hydrologie (Hub'Eau, repérée le 6/12/2026) : bras de l'Ancre à Cricqueville (I221361001, débits mensuels depuis
  1969 : QMNA, module), Dives au Mesnil-Mauger (I205103002, 1993–) et Laizon à Croissanville (I220382002, 2000–) en
  amont ; nappe à Hérouvillette (01206X0013/P, 2018–) ; assecs ONDE (API en erreur 500 ce jour-là). Valeurs `territoire`
  et stations sur la carte

## Phase 3 — Avril 2027 : suivi du PCAET et exports

- [x] État de départ du cahier 1 (`pcaet_etat_initial.csv`) et points de vigilance de l'EES dans l'onglet PCAET
- [x] Objectifs chiffrés (`pcaet_cibles.csv`) et trajectoires dans l'onglet PCAET : consommation d'énergie, production
  renouvelable, GES, procédés industriels, 6 polluants
- [ ] Remplacer les objectifs révisés provisoires par ceux de la version approuvée
- [x] Statuts d'avancement des actions avec les services (feuille « Avancement » du classeur de suivi), avancement par axe
- [ ] Première campagne de saisie avec les chargés de mission
- [ ] Comparaison Calvados / Normandie quand la source le permet
- [x] Atlas des communes imprimable (page `#atlas`)
- [x] Export XLSX ; projet QGIS livré avec le GeoPackage (couches groupées, indicateurs clés)
- [ ] Atlas QGIS (mise en page imprimable) branché sur le GeoPackage

## Phase 4 — Mai 2027 : automatisation et transmission

- [x] Orchestrateur `scripts/maj.py` (scripts échus ou choisis, échec isolé, rapport) ; workflow mensuel le 3
- [x] Base consolidée, lot 1 : GeoPackage unique (valeurs, référentiels, couches, PCAET), contrôles, versions datées,
  chargement dans PostgreSQL
- [x] Base consolidée, lot 2a : détail de l'habitat (DPE un par un, bâtiments de logements), repris d'une version à l'autre
- [ ] Base consolidée, lot 2, suite : détail des sources, une étape à la fois — b. eau (analyses,
  prélèvements), c. nature (haies, habitats, zones humides), d. agriculture (parcelles PAC), e. risques et entreprises
- [ ] Cache des téléchargements bruts sur GitHub ; ticket automatique si une source échoue
- [x] Console locale (`console.bat`) : suivi des sources, mise à jour à la demande, surveillance du dossier, GitHub
- [ ] Passation DSI (serveur EPCI, `--publier <dossier>`)
- [ ] Publication validée
- [ ] LISEZMOI complété, passation à un collègue
- [x] Version élus : page « L'essentiel », sept messages rédigés, présentation et impression sur deux pages
- [x] « L'essentiel » : messages validés, en tête de la synthèse (page d'accueil), sans onglet à part
- [x] Synthèse : barre d'accès rapide vers une commune (sa fiche) ou un indicateur (carte ou évolution)
- [ ] « L'essentiel » : objectifs du PCAET approuvé

## Pièges connus

- **WFS Géoplateforme** : sans `SRSNAME=EPSG:2154`, les géométries arrivent en Web Mercator.
- **Agence ORE** : l'ancien portail Opendatasoft ne répond plus ; l'API est désormais data-fair. Les fichiers anciens
  utilisent des codes de communes fusionnées (14300 → 14743) : `code_actuel()` les rattache via l'API COG de l'INSEE.
- **Géorisques** : certaines chaînes arrivent en double encodage (« PrÃ©s ») : `reparer_texte()`.
- **Registre ODRÉ** : le jeu est millésimé (`…-311225`) ; passer au suivant chaque année.
- **Cerema** : l'URL du fichier change à chaque millésime (constante en tête de `05_conso_espaces_cerema.py`).
- **OCS GE** : les noms de ressources portent le millésime et la date de livraison (`MILLESIMES`, `DIFF` en tête de
  `06_ocsge.py`) ; le différentiel ne contient que les polygones qui ont changé. Prairies et cultures sont confondues
  (CS2.2.1).
- **Zones humides DREAL** : le WFS geo-ide ne sert que du GML, on passe par l'archive Atom. Les codes `dn` des milieux
  prédisposés ne sont pas documentés dans le fichier : lecture d'après la notice et le recoupement avec l'inventaire
  (en-tête de `07_zones_humides.py`).
- **IRVE** : un même point de charge figure dans plusieurs jeux sources (dédoublonnage sur `id_pdc_itinerance`) ;
  le code INSEE déclaré est faux une fois sur cinq, on rattache par les coordonnées. Pas de série temporelle fiable.
- **VigiEau** : l'historique est un JSON de 12 Go. `11_eau.py --historique` le lit une fois en flux et garde l'extrait
  NCPA dans `data/raw/eau/` ; sans l'option, seule l'année en cours est recalculée (années passées conservées).
- **INSEE Melodi** : 30 requêtes par minute sans clé ; les codes GEO sont millésimés (`2026-COM-…`), `COM-…` suffit.
- **INSEE Melodi, pagination** : au-delà de `maxResult`, l'API ne renvoie pas de page suivante : interroger par lots de
  communes (`13_logements_insee.py`) et refuser un lot plein.
- **DPE ADEME** : `code_insee_ban` (adresse géocodée) ; DPE d'immeuble écartés (ils recouvrent les appartements).
- **Géorisques WFS** : les couches portent leur géométrie en WKB à plusieurs échelles dans les propriétés (`geom_l93_*`),
  retirées avant l'archivage. Les EAIP sont servies par `mapsref.brgm.fr`, les argiles par `www.georisques.gouv.fr/services`.
- **RPG (WFS Géoplateforme)** : plus de 5 000 parcelles par campagne, pagination par `STARTINDEX` vérifiée sur le
  nombre de parcelles annoncé (`RESULTTYPE=hits`). Couches `RPG.<année>` jusqu'en 2024, `LANDUSE.AGRICULTURE<année>`
  ensuite. Les contours des parcelles bougent d'une campagne à l'autre : rogner avant de croiser deux années.
- **Bio** : l'Agence Bio publie 2019–2023 (fichiers régionaux), l'IGN l'attribut `bio` à partir de 2025 ; pas de 2024.
- **Agreste Géoclip** : pas d'export par commune, mais `GC_indic.php` renvoie un tableau de valeurs aligné sur
  `GC_refdata.php` (empreinte `ctrlCodesMD5`) ; secret statistique = -99999. Le serveur n'envoie pas son certificat
  intermédiaire (HARICA GEANT TLS R1, publié seulement en HTTP) : il est versionné dans
  `data/config/harica_geant_tls_r1.pem`, et `19_recensement_agricole.py` l'ajoute aux autorités de certifi après
  contrôle de son empreinte SHA-256. À son renouvellement, remplacer le fichier et l'empreinte. Les séries 2000–2010 (`stru1`)
  existent mais leur liste de communes ne se charge pas (erreur 500).
- **Hub'Eau, qualité des cours d'eau** : le filtre `code_groupe_parametre` est ignoré (renvoie tout) ; interroger par
  `code_parametre`. Les pesticides demanderont la liste des paramètres Sandre.
- **INEC** : archive nationale de 280 Mo contenant une archive par période ; les profils portent le code INSEE. Taux par
  régression pondérée (WLS), à défaut écart entre les traits extrêmes (EPR).
- **RGE** : pas de code INSEE, rattachement par les coordonnées ; l'historique (ouvert en août 2014) ne se remplit qu'au
  fil de 2015 : série depuis 2016. Domaines actuels depuis 2021 seulement (« anciens domaines avant 2021 » avant).
- **GTFS régional** : seulement l'offre à venir. Chaque collecte ajoute son année (`lignes_conservees()`), le jour de
  référence est le mardi le plus desservi des six semaines suivantes : comparer à la même saison. La ligne
  Deauville–Dives-Cabourg n'apparaissait pas en décembre 2026.
- **Météo-France** : les fichiers mensuels peuvent contenir des mois incomplets (`NBTM`, `NBRR`) : douze mois à au
  plus trois jours manquants pour une année.
- **Atmo Normandie** : une couche WFS par année d'inventaire (`emi_normandie_epci_<année>`), sans GES ; les années
  sont lues dans les capacités du service.
- **CITEPA 2016** : codes communaux d'avant les fusions (Gerrots 14300) : rattachés par les prédécesseurs du COG.
- **ALDO (data-fair ADEME)** : codes communaux ADMIN EXPRESS 2018 (Gerrots 14300) ; le stock total inclut les produits
  bois de la récolte locale ; dans l'export, flux positif = séquestration. Le millésime est lu dans la description du jeu.
- **Base ERU** : pas de fichier en ligne, le formulaire poste vers `/controllers/GetDataExportSteuHandler.php` (CSV
  séparé par « | ») ; une année non publiée renvoie une erreur 500. Colonnes de conformité renommées en 2023
  (conformité réglementaire au lieu de nationale).
- **Séparateur `;`** : un point-virgule dans un libellé ou une lecture de `indicateurs_def.csv` décale les colonnes.
- **Bruit (geo-ide DDTM 14)** : les archives Atom `datasetAggregate` regroupent une couche par dossier ; on les repère
  par la fin du nom de fichier (`INFRA_A_LD_4EME_ECH_S_014`…), les couches « INFRA » réunissent routes et fer. Les
  logements exposés viennent de la BD TOPO (`CQL_FILTER` sur `nombre_de_logements>0`, pages de 5 000 triées par
  `cleabs`, total vérifié sur `numberMatched`).
- **SRCE (geo-ide DREAL)** : réservoirs pour toute la Normandie, corridors pour l'ex-Basse-Normandie seulement ; les
  corridors sont la vectorisation des matrices verte et bleue et couvrent 83 % de NCPA : la classe `CD_SYM` (B1, V1
  fragiles) est plus parlante que la simple présence.
- **GBIF** : le paramètre `geometry` attend un WKT dont l'anneau extérieur tourne dans le sens trigonométrique (sinon
  le polygone est lu comme son complément) ; un filtre sur `coordinateUncertaintyInMeters` exclut les observations
  qui ne la déclarent pas (la moitié), d'où son absence. Les années récentes continuent de se remplir.
- **Éclairage (Cerema)** : GeoPackage national de 114 Mo ; un filtre attributaire à distance (`where`) le parcourt
  en entier (plus de 3 min), la lecture par `bbox` utilise l'index spatial (≈ 45 s). L'URL porte la date de dépôt :
  la changer à chaque mise à jour. Codes `changes_EP` d'après le rapport technique (HT : hors tache lumineuse).
- **Cahier 4 du PCAET** : `find_tables` de PyMuPDF perd ou dédouble des fiches selon sa version (1.28 et 2.0
  diffèrent) ; `pcaet_fiches.py` lit les lignes de texte par position. Trois mises en page de fiche (4 colonnes, colonne
  « Action », déclinaison par commune), intitulés parfois collés au titre. ADAP1.4, DE1.1 et ECO3.2 sont imprimées deux
  fois (renvoi « Cf. axe ») : le premier exemplaire est gardé. La fiche ENR1.5 reprend par erreur le descriptif de ECO3.2.
- **Objectifs du PCAET** : les inventaires ont été révisés depuis la stratégie (ammoniac de 2014 : 464 t dans le PCAET,
  245 t aujourd'hui). Les objectifs sont appliqués en pourcentage à la valeur actuelle de l'année de référence. La note
  de comparaison de 2025 mêle baisses et niveaux visés (« −321 kt » est le niveau de 2050, −48 %).
- **IREP (Géorisques)** : une archive par année (`files.georisques.fr/irep/<année>.zip`), huit CSV nationaux, encodage
  et projections variables (WGS 84, Lambert 93, Lambert II étendu). Depuis 2021, les polluants sous le seuil de
  déclaration figurent avec « < seuil » au lieu d'une quantité : à compter à part, jamais comme zéro. Un même site peut
  changer d'identifiant (deux identifiants pour la cimenterie de Ranville et pour la briqueterie de Bavent).
- **Hub'Eau, qualité des nappes** : les coordonnées des qualitomètres sont souvent celles du bourg de la commune
  (plusieurs points au même endroit) : pas de test « point dans un zonage », on rattache par la commune.
