# Observatoire environnemental — Normandie-Cabourg-Pays d'Auge

Observatoire environnemental des 38 communes de NCPA, adossé au PCAET.
Il collecte des données ouvertes, les range au format long, calcule des indicateurs par commune et
pour NCPA, et les restitue dans une page unique :

- **Synthèse** (page d'accueil) : barre d'accès rapide vers une commune ou un indicateur (`src/js/05c-acces-rapide.js`,
  mêmes synonymes que la page Indicateurs), phrase d'intention, puis « L'essentiel en chiffres », puis deux ou trois chiffres
  par thème (`CHIFFRES_PHARES`, `src/js/04-synthese.js`), les autres sous « Voir tout le thème », avec leur courbe d'évolution, flux d'énergie des énergies aux secteurs (diagramme de Sankey, année au choix, avec ou
  sans l'industrie), climat futur (projections 2030, 2050 et 2100 avec leur fourchette), électricité et gaz par secteur ou par énergie,
  consommation d'espaces par destination face à la trajectoire ZAN, parts du territoire protégées, couverture du plan ;
  ces graphiques sont dans des blocs repliables (le premier ouvert), imprimés ouverts ;
- **Carte** (plein écran) : un thème puis un indicateur, dessiné selon sa nature (relatif en aplats, absolu en cercles
  proportionnels) ; couches regroupées par thème : zonages du patrimoine naturel et zones humides, installations
  classées, aménagements cyclables, stations de recharge, lieux de covoiturage, arrêts de transport en commun,
  entreprises RGE, sites de baignade, stations de mesure de la qualité de l'eau, stations d'épuration, évolution du trait de côte (un point
  tous les 50 m), niveaux de bruit (Lden) et voies classées bruyantes, haies et habitats naturels CarHab (images en ligne), réservoirs et corridors de la trame verte et bleue (SRCE 2014), changements d'éclairage public détectés par satellite ; fond Positron ou orthophoto IGN ;
  option « Aucune analyse » (`ind=aucun`) : limites communales seules sur le fond, pour lire les couches de points ;
  un clic sur une commune ouvre un tiroir d'analyse (valeur, rang, évolution, classement) ; exports PNG légendé et GeoJSON ;
- **Indicateurs** : recherche en haut de page (accents et pluriels tolérés, mots courants reliés aux indicateurs :
  « canicule » trouve les jours chauds ; liste `SYNONYMES` à compléter dans `src/js/05b-recherche.js`), titres trouvés
  d'abord ; un accordéon par thème, fermé par défaut, les thèmes phares en tête (`THEMES_PHARES`, `src/js/06-indicateurs.js`),
  « Tout déplier / Tout replier » ; filtres par thème, composante et action PCAET ; une recherche ou un filtre ouvre les thèmes
  qui ont des résultats et masque les autres, un lien `?ind=…` ou `?theme=…` ouvre le bon ; détails (secteurs, destinations)
  repliés sous leur indicateur ; évolution NCPA et classement des communes ; export CSV au format long ;
- **Fiches et rapports** : un seul onglet pour les trois documents, choisis en haut de page (fiche d'une commune,
  atlas de plusieurs communes, rapport d'ensemble NCPA) ; chacun garde son adresse (`#commune/14117`, `#atlas`, `#rapport`) :
  - **Fiche commune** : profil de la commune parmi les 38, ses consommations par secteur et par destination,
    tous les indicateurs face à NCPA et à la médiane des communes, et sous chaque thème un encadré « À l'échelle de
    NCPA » pour les valeurs qui n'existent pas à la commune (climat, air, raccordement), imprimable ;
  - **Atlas** : les fiches de plusieurs communes (toutes par défaut) en un seul document imprimable en PDF : couverture,
    sommaire, une page « À l'échelle de NCPA » pour les indicateurs sans valeur par commune (climat, air…), puis
    une fiche par page (situation, chiffres clés, distinctions, profil, tableaux des thèmes retenus) ;
    réglages dans l'adresse (`#atlas?com=14117,14225&themes=sols,nuisances&sans=profil`) ;
  - **Rapport NCPA** : un rapport d'ensemble de l'EPCI imprimable en PDF : couverture, sommaire, puis un chapitre par
    thème retenu (chiffres clés, graphiques, tableau de tous les indicateurs avec évolution et communes extrêmes), sources ;
    réglages dans l'adresse (`#rapport?themes=sols,eau&sans=graphiques,communes`) ;
  - les trois documents se téléchargent aussi en un fichier HTML autonome (« Télécharger (HTML) ») : lisible sans
    connexion, infobulles des graphiques et sommaire cliquables, liens vers l'observatoire en ligne, valeurs du jour
    de l'export ; pas de carte MapLibre (les mini-cartes SVG sont reprises) ;
- **Suivi du PCAET**, en trois volets (`#pcaet`, `#pcaet/actions`, `#pcaet/indicateurs`) ; l'avancement n'apparaît qu'une
  fois un premier état saisi : trajectoires des objectifs chiffrés (énergie, GES, polluants) face aux séries de
  l'observatoire ; 97 fiches actions du cahier 4 par axe et objectif opérationnel (porteur, coût, échéance, indicateurs
  de suivi prévus), reliées à une donnée quand elle existe ; disponibilité des données (O / P / D / I) ; 25 indicateurs
  de la page 92 ;
- **Sources et méthode** : journal des sources (millésime, date de collecte), règles de calcul, vigilance.

**Glossaire** : sur toutes les pages sauf la carte, les sigles (ORECAN, IREP, ZAN, ALDO, EES, CITEPA, Agence ORE,
ODRÉ, Cerema, PCAET, EPCI) sont soulignés en pointillé à leur première occurrence dans chaque section ; survol, focus
clavier ou tap ouvrent une infobulle (nom complet, définition, lien vers la ligne de la source dans « Sources et
méthode », `#sources?ancre=source-<code>`). Rien à l'impression ; l'infobulle suit dans les exports HTML. Ajouter un
terme : une entrée dans `GLOSSAIRE` (`src/js/01d-glossaire.js`), avec `toutPublic: true` s'il est trop courant pour être
souligné ailleurs que dans la synthèse « Tout public » (NCPA, ha) ; `data-no-glossary` sur un élément l'en exclut.

**L'essentiel en chiffres**, en tête de la synthèse : sept messages, chacun avec un chiffre, son millésime, son état, un
constat, un graphique et une question à débattre. L'évolution depuis le début de la série (`variation()`, jamais l'écart
avec l'année précédente) s'y ajoute quand la série la permet et que le message n'en donne pas déjà une. « Présenter » les projette un par écran (`#synthese?message=ges`),
« Imprimer les messages » donne deux pages A4. Les anciens liens `#essentiel` mènent à la synthèse.
Voir [Messages pour les élus](#messages-pour-les-élus).

**Mode de lecture** de la synthèse (`src/js/04-synthese.js`) : « Tout public », par défaut, montre la phrase d'intention et les
chiffres essentiels avec leur lien, sigles expliqués ; « Complet » montre toute la page (messages avec graphique et question,
« Présenter », « Imprimer les messages », chiffres par thème, graphiques de synthèse). Adresse : `#synthese?mode=simple` ou
`#synthese?mode=complet`. Le choix se fait dans le sélecteur sous la phrase d'intention, ou avec « Voir la synthèse complète » en
bas de « Tout public ». Priorité : l'adresse, puis le dernier choix du visiteur (`localStorage`, clé
`observatoire-ncpa.mode-lecture`), puis « Tout public ». Un lien partagé ne change pas la préférence de celui qui l'ouvre.

**Guide de visite** : à chaque arrivée sur la page d'accueil, une fenêtre présente les pages du menu (une carte par page,
qui y mène), un accès direct à la fiche d'une commune et trois astuces (lien par vue, sigles, millésimes). Une case
« Ne plus afficher ce guide à l'arrivée » le masque aux visites suivantes ; le choix est noté dans le navigateur
(`localStorage`, clé `observatoire-ncpa.guide-masque`) et se décoche en rouvrant le guide. Un lien partagé vers une
autre page ne l'ouvre pas. Le bouton « Guide de visite » de l'en-tête le rouvre. Contenu : `src/js/13-guide.js`.

Chaque page a une adresse propre (`#carte?ind=part_natura2000&couches=natura2000,icpe&com=14117`,
`#commune/14117`…). Les liens à deux emplacements (`aplats=…&cercles=…`) restent lus : le premier indicateur valide
l'emporte.

Le site est un **fichier HTML unique et autonome** (`dist/index.html`, ≈ 3,5 Mo) : MapLibre, données et
couches sont embarqués, seuls les fonds de carte demandent internet.

## Données couvertes

| Thème | Indicateurs | Source |
|---|---|---|
| Biodiversité | parts du territoire en ZNIEFF I, ZNIEFF II, Natura 2000, protection forte ; nombre de sites | PatriNat / INPN, WFS Géoplateforme |
| Biodiversité | zones humides inventoriées (part, surface, dont dégradées), milieux fortement prédisposés | DREAL Normandie |
| Biodiversité | linéaire et densité de haies | IGN, OFB (Dispositif de suivi des bocages) |
| Biodiversité | parts du territoire en habitats naturels et semi-naturels (prairies et pelouses, fourrés, forêts de feuillus, eau), dont sur sol humide ; surface | PatriNat (OFB, MNHN), CarHab, WFS Géoplateforme |
| Biodiversité | trame verte et bleue : part et surface en réservoir de biodiversité, parts en corridor bleu, vert et fragile | DREAL Normandie, SRCE de 2014 repris par le SRADDET |
| Biodiversité | espèces observées sur dix ans glissants (toutes, oiseaux, plantes, insectes) et nombre d'observations, 2015– | GBIF, API occurrence/search sur le contour des communes |
| Eau | volumes prélevés 2012– par usage (eau potable, irrigation, industrie, autres) ; conformité de l'eau du robinet 2020– ; jours en restriction sécheresse 2010– | BNPE et contrôle sanitaire (Hub'Eau), VigiEau |
| Eau | nitrates et phosphore dans les cours d'eau (percentile 90), nitrates dans les nappes, 2000– | Naïades et ADES (Hub'Eau) |
| Eau | salinité des nappes 1992– : chlorures (moyenne et maximum annuels), conductivité à 25 °C, sodium, qualitomètres mesurés, analyses au-delà des références de l'eau potable ; zoom sur le marais de la Dives (communes à 20 % au moins dans la ZNIEFF II, NCPA) ; fiche de chaque qualitomètre avec ses courbes | ADES (Hub'Eau) |
| Littoral | sites de baignade et sites d'excellente qualité | Cerema (TACCT), d'après le ministère de la Santé |
| Littoral | côte suivie, part en recul 1950–2020 et 2000–2020, linéaire en recul, recul le plus rapide, part fixée par des ouvrages | Cerema, indicateur national de l'érosion côtière (version 2026) |
| Climat | température moyenne, écart à 1961–1990, jours chauds, jours de gel (Caen-Carpiquet, 1950–), pluie (Dozulé, 1968–) ; NCPA seulement | Météo-France, données mensuelles |
| Climat futur | température en été, nuits chaudes, jours très chauds, jours de gel, jours de sol sec en été : référence 1976-2005 et projections 2030, 2050, 2100 ; NCPA seulement, hors des indicateurs | Météo-France (Climadiag Commune), diffusion Ecolab |
| Air | émissions de NOx, PM10, PM2,5, NH3, COVNM, SO2 (inventaires 2005–2023) ; NCPA seulement | Atmo Normandie |
| Littoral | part du territoire dans l'enveloppe des inondations potentielles par submersion marine | Géorisques (EAIP, BRGM, DGPR) |
| Risques | reconnaissances CatNat (dont inondation), risques recensés, ICPE, CASIAS, radon, cavités souterraines, mouvements de terrain | Géorisques, API v1 |
| Risques | parts du territoire exposées aux argiles (moyen ou fort) et dans l'enveloppe des inondations par débordement de cours d'eau | Géorisques, WFS (BRGM, DGPR) |
| Risques | établissements déclarant leurs rejets (2003–) : CO₂ fossile, NOx, SO₂, particules, COVNM, NH3, métaux lourds, rejets par milieu, déchets dangereux et non dangereux, polluants déclarés sous le seuil ; parts du CO₂, des NOx et du SO₂ du territoire (NCPA) ; fiche de chaque établissement | Registre des émissions polluantes (IREP, Géorisques) |
| Habitat | logements, parts des résidences secondaires, des logements vacants, des résidences principales d'avant 1971 et chauffées au fioul (2012, 2017, 2023) | INSEE, recensement (API Melodi) |
| Habitat | DPE de logements depuis juillet 2021, part classée F ou G | ADEME, DPE logements existants |
| Habitat | entreprises RGE au 1er janvier depuis 2016, dont efficacité énergétique et énergies renouvelables (2022–) | ADEME, historique RGE |
| Agriculture | surface déclarée à la PAC, parts de prairies permanentes, de prairies temporaires et de cultures (2015–2025) ; prairies permanentes mises en culture chaque année | IGN, registre parcellaire graphique (RPG) |
| Agriculture | surface et part en agriculture biologique déclarées à la PAC (2019–2023, 2025) | Agence Bio, IGN (RPG) |
| Agriculture | exploitations, SAU (2010, 2020), cheptel en UGB, emplois agricoles, spécialisation de la commune (OTEX en 12 postes), par commune du siège | Agreste, recensement agricole 2020 |
| Énergie | émissions de gaz à effet de serre 2016 par secteur et par habitant (ordre de grandeur) | CITEPA, inventaire territorialisé (ADEME) |
| Énergie | NCPA seulement : consommation de produits pétroliers par secteur, de bois-énergie et des autres énergies (2005–2023) ; chaleur renouvelable par filière, foyers bois, pompes à chaleur, chaufferies, capteurs solaires (2004–2024) ; historiques des GES par secteur et par gaz, procédés industriels (2005–2023) et du photovoltaïque (2004–2024) | ORECAN (Atmo Normandie, Biomasse Normandie), export déposé à la main |
| Énergie | stock de carbone des sols, de la biomasse et des produits bois par occupation du sol, par hectare (2023) ; séquestration nette annuelle 2013–2023 (forêts, changements d'occupation, produits bois), par hectare | ADEME, outil ALDO |
| Énergie | NCPA seulement : part fossile de la consommation et consommation fossile par secteur, couverture de la consommation par la production renouvelable, intensité carbone de l'énergie (émissions de combustion), taux de compensation des GES par la séquestration et bilan net (2014–2023) | ORECAN, outil ALDO |
| Services | stations d'épuration en service, capacité, charge maximale, taux de charge, stations non conformes, part de la capacité conforme (2016–) ; communes raccordées (NCPA) | Portail de l'assainissement collectif (base ERU) |
| Patrimoine | monuments historiques classés et inscrits ; parts du territoire dans les abords des monuments, en site classé, en site inscrit, en SPR et dans leur union (secteur ABF) | Mérimée (ministère de la Culture), Géoportail de l'urbanisme (servitudes AC1, AC2, AC4) |
| Patrimoine | logements (BD TOPO) et DPE situés en espace protégé, part des DPE F-G en espace protégé | IGN, ADEME |
| Patrimoine | lieux culturels : bibliothèques, cinémas, librairies et presse, autres ; unités paysagères (couche) | Basilic (ministère de la Culture), atlas des paysages (DREAL Normandie) |
| Énergie | consommations d'électricité et de gaz 2011–2025, par secteur (résidentiel, tertiaire, industrie, agriculture, non affecté), par habitant, part résidentielle ; photovoltaïque, puissance et production renouvelables, couverture | Agence ORE, registre national (ODRÉ) |
| Occupation du sol | consommation d'ENAF annuelle 2011–2024 et par destination (habitat, activité, mixte, infrastructures, inconnue), référence ZAN, rythme depuis 2021 | Cerema |
| Occupation du sol | surfaces et parts artificialisées et imperméabilisées 2020 et 2023 ; artificialisation et désartificialisation 2020–2023, dont formations herbacées, prairies (croisement avec le RPG 2020) et terres agricoles | IGN, OCS GE du Calvados, RPG |
| Mobilité | points et stations de recharge, puissance, points pour 1 000 habitants ; lieux et places de covoiturage | Base nationale des IRVE, BNLC (transport.data.gouv.fr) |
| Mobilité | linéaire d'aménagements cyclables par type, pour 1 000 habitants | Geovelo, d'après OpenStreetMap |
| Mobilité | domicile-travail : parts voiture, transports en commun, vélo, marche ; travail dans la commune ; ménages sans voiture (2012, 2017, 2023) | INSEE, recensement (API Melodi) |
| Mobilité | transports en commun un mardi : arrêts desservis, passages, lignes, passages pour 1 000 habitants (un état par collecte) | Région Normandie, GTFS agrégé (transport.data.gouv.fr) |
| Mobilité | voitures particulières 2011–2026, dont électriques ou hybrides rechargeables, part Crit'Air 3 et plus | SDES, parc de véhicules au niveau communal |
| Nuisances | parts du territoire exposées au bruit des infrastructures (Lden ≥ 55 dB, Ln ≥ 50 dB) et en dépassement des valeurs limites ; logements exposés (BD TOPO) | DDTM du Calvados, cartes de bruit stratégiques 2022 ; IGN, BD TOPO |
| Nuisances | linéaire de voies classées bruyantes par catégorie, part du territoire en secteur affecté par le bruit | DDTM du Calvados, classement sonore 2024 |
| Nuisances | radiance nocturne moyenne vue par satellite 2014–2025 ; communes qui éteignent l'éclairage public en cœur de nuit (NCPA) | Cerema, cartographie nationale des pratiques d'éclairage nocturne (VIIRS) |
| Socle | population municipale 2006–2023 (géographie en vigueur), population DGF 2018–2026, superficie | INSEE (geo.api.gouv.fr et séries historiques), OFGL d'après la DGCL, IGN |
| Tourisme | population DGF en plus de la population municipale et rapport des deux (exercice N face au millésime N-3), premier repère de l'influence touristique | OFGL, INSEE |
| PCAET | avancement des 97 actions ; 134 indicateurs de suivi internes (fiches du cahier 4, page 92 de l'EES), publiés une fois saisis et validés | NCPA, classeur de suivi rempli par les services (données internes déclaratives) |

## Organisation du dépôt

```
data/
  config/        Paramètres versionnés
    communes_ncpa.csv          38 communes (codes INSEE actuels)
    themes.csv                 17 thèmes du plan × composantes PCAET
    collecte.csv               un script de collecte par ligne : sources, échéance en jours, prérequis, poids
    indicateurs_def.csv        définition de chaque indicateur (thème, composante, action, unité, agrégation, représentation)
    pcaet_actions.csv          les 97 actions du cahier 4 (projet 2025) : libellé court, action-phare, données de
                               suivi, disponibilité, indicateurs liés, statut, points de vigilance ERC de l'EES
    pcaet_fiches.csv           contenu des fiches du cahier 4, extrait par scripts/pcaet_fiches.py (à relancer à la
                               main sur la version approuvée) : porteur, partenaires, coût, échéance, indicateurs de suivi
    pcaet_cibles.csv           objectifs chiffrés (référence, 2030, 2050) reliés à un indicateur ; révisés en 2023
                               quand ils le sont, provisoires jusqu'à l'approbation
    pcaet_indicateurs_p92.csv  les 25 indicateurs environnementaux de la page 92 (dispositif de suivi de l'EES,
                               partie 6) : unité et composantes concernées
    pcaet_etat_initial.csv     état de départ chiffré par l'EES (ORECAN 2014, ENR 2016, ALDO), repères hors séries
    sources.csv                producteurs, jeux, licences
    dictionnaire_base.csv      description de chaque table et colonne de la base consolidée
  sources/       Contours communaux IGN (pleins pour les calculs, simplifiés pour le web) ; populations/ : séries de
                 population municipale (INSEE, depuis 2006) et de population DGF (OFGL), déposées à la main (format
                 long : code_insee_actuel;annee;indicateur;population ; le fichier aux années les plus récentes est
                 lu) ; orecan/ : export ORECAN
                 de NCPA (format de rapportage), téléchargé à la main sur orecan.fr à chaque inventaire (s'il y en a
                 plusieurs, celui qui porte sur les années les plus récentes est lu) ; internes/ : classeur de suivi
                 des données internes rempli et validé — ignoré par Git, jamais envoyé (voir « Données internes »)
  processed/     VERSIONNÉ
    indicateurs.csv            format long : code_insee;commune;theme;composante;id_action_pcaet;indicateur;annee;valeur;unite;statut;source;date_collecte
    journal_sources.csv        date de collecte, millésime, nombre de lignes par source
    flux_energie.csv           consommation d'énergie finale de NCPA, énergie × secteur (ORECAN) : annee;energie;secteur;valeur_gwh ;
                               lu par le diagramme de flux, à part des indicateurs (double emploi avec l'Agence ORE)
    climat_futur.csv           projections climatiques de NCPA (Climadiag Commune) : indicateur;horizon;valeur;bas;haut ; à part des
                               indicateurs observés (2100 y serait la dernière année connue), absent de la base consolidée
    avancement_actions.csv     avancement validé des actions : code;avancement;commentaire;mis_a_jour;service;date_validation
    couches/*.geojson          zonages découpés sur NCPA + 1 km, ICPE
  raw/           Téléchargements bruts horodatés — ignoré par Git
  detail/        Détail des sources pour la base consolidée (DPE un par un…) — ignoré par Git
scripts/
  commun.py                    référentiel, Lambert 93, écriture au format long, journal, passage des anciens codes INSEE
  01_referentiel_communes.py   populations municipale (séries depuis 2006) et DGF, rapport des deux, superficie
  02_zonages_inpn.py           zonages : parts fusionnées, couches web, GeoPackage
  03_georisques.py             CatNat, risques, ICPE, CASIAS, radon
  04_energie_ore.py            consommations et production d'électricité
  05_conso_espaces_cerema.py   consommation d'ENAF
  06_ocsge.py                  OCS GE : artificialisation, imperméabilisation (décret 2023-1096)
  07_zones_humides.py          zones humides et milieux prédisposés (DREAL Normandie)
  08_mobilite.py               bornes de recharge (IRVE), lieux de covoiturage (BNLC)
  09_cyclable.py               aménagements cyclables (Geovelo)
  10_navettes_insee.py         déplacements domicile-travail (INSEE, Melodi)
  11_eau.py                    prélèvements, eau du robinet, sécheresse, baignade
  12_haies.py                  haies (Dispositif de suivi des bocages)
  13_logements_insee.py        logements (INSEE, Melodi)
  14_dpe_ademe.py              diagnostics de performance énergétique (ADEME)
  15_parc_vehicules.py         parc de voitures particulières (SDES)
  16_aleas_georisques.py       argiles, enveloppes des inondations (WFS Géorisques, BRGM)
  17_rpg.py                    RPG : prairies, cultures, retournements, prairies artificialisées
  18_agriculture_bio.py        surfaces en agriculture biologique (Agence Bio, RPG)
  19_recensement_agricole.py   recensement agricole 2020 (Agreste, Géoclip)
  20_qualite_eau.py            nitrates et phosphore des cours d'eau et des nappes (Hub'Eau)
  21_erosion_cotiere.py        indicateur national de l'érosion côtière 2026 (Cerema)
  22_rge.py                    entreprises RGE (ADEME)
  23_transports_gtfs.py        desserte en transports en commun (GTFS régional)
  24_climat_air_ges.py         climat observé (Météo-France), émissions de polluants (Atmo Normandie), GES (CITEPA)
  25_bruit.py                  cartes de bruit stratégiques, classement sonore, logements exposés (BD TOPO)
  26_carbone_aldo.py           stocks et flux de carbone des sols, forêts et produits bois (ADEME, ALDO)
  27_assainissement.py         stations d'épuration : capacité, charge, conformité, communes raccordées (base ERU)
  28_patrimoine.py             monuments historiques, espaces protégés (ABF), logements et DPE, lieux culturels, paysages
  29_orecan.py                 inventaire ORECAN : énergies hors électricité et gaz, flux énergie × secteur, chaleur renouvelable,
                               historiques GES et PV
  30_carhab.py                 habitats naturels et semi-naturels (CarHab)
  34_donnees_internes.py       données internes : lignes validées du classeur de suivi (valeurs, avancement des actions)
  35_irep.py                   rejets polluants et déchets des établissements industriels (IREP)
  36_climat_futur.py           climat futur : projections 2030, 2050 et 2100 par EPCI (Météo-France, Climadiag Commune)
  donnees_internes.py          génère le classeur de suivi à remplir par les services (gabarit, reprise d'une campagne)
  maj.py                       mise à jour : scripts échus ou choisis, contrôles, site, tests, rapport
  console.py, console.html     console locale (navigateur) : suivi des sources, mise à jour, surveillance du dossier
  check_data.py                contrôles bloquants
  build_site.py                assemble dist/index.html
  projet_qgis.py               projet QGIS livré avec la base : groupes, couleurs, indicateurs clés
  excel.py                     classeurs Excel tirés de la base (base.py excel, et à chaque version publiée)
  base.py, base_schema.py      base consolidée (GeoPackage) : construction, contrôles, versions datées ; tables et liens
  detail.py                    détail des sources : écriture contrôlée et lecture des tables detail_…
  vers_postgres.py             charge la base consolidée dans PostgreSQL/PostGIS, ou l'écrit en fichier SQL
src/             gabarit HTML et modules JavaScript (chargés dans l'ordre des numéros)
tests/           tests Node sur le fichier construit
sorties/         observatoire_ncpa.gpkg : base consolidée ; observatoire.gpkg : zonages non simplifiés pour QGIS (scripts
                 02, 28, 30) — ignoré par Git
```

## Mettre à jour les données

Un seul point d'entrée, identique sur un poste, sur GitHub ou sur un serveur : `scripts/maj.py`. Il lit
`data/config/collecte.csv`, lance les scripts choisis dans l'ordre du fichier, puis les contrôles, la construction du
site et les tests, et écrit un rapport (`sorties/rapport_maj.md`, journaux complets dans `sorties/journaux/`).

```bash
pip install -r scripts/requirements.txt
python scripts/maj.py --liste              # état de chaque script : dernière collecte, à faire / à jour
python scripts/maj.py                      # les scripts arrivés à échéance (date du journal + échéance de collecte.csv)
python scripts/maj.py --sources bruit,rge  # quelques scripts (colonne « nom »)
python scripts/maj.py --tout               # tout (≈ 1 Go de téléchargements) ; --sans-lourds écarte les gros
python scripts/maj.py --simulation         # affiche ce qui serait lancé
```

- **Une source en panne n'arrête pas les autres** : `data/processed` est remis dans l'état d'avant ce script, ses
  valeurs déjà publiées restent ; un script dont le prérequis a échoué est sauté (`rpg` après `ocsge`, `bio` après `rpg`).
- **Rapport** : par script, valeurs ajoutées, modifiées, retirées ; variations de NCPA de 20 % ou plus à vérifier ;
  fin du journal des échecs.
- **Code de sortie** : 1 si les contrôles ou les tests échouent (ne rien publier) ; une source en échec seule laisse 0,
  sauf avec `--strict` (2).
- Le travail ponctuel reste possible script par script (`python scripts/11_eau.py --historique` pour relire la
  sécheresse depuis 2010).

### Console locale

Double-cliquer **`console.bat`** à la racine du dossier cloné (ou `python scripts/console.py`) : la console s'ouvre
dans le navigateur (http://127.0.0.1:8770) et tourne tant que sa fenêtre reste ouverte. Elle n'écoute que ce poste.

- **Sources** : dernière collecte, prochaine échéance, état (à faire / à jour), dernier passage ; mise à jour des
  sources cochées, des sources échues ou de tout ; journal en direct ; rapport. Un nouvel export ORECAN déposé dans
  `data/sources/orecan/` fait passer `orecan` « à faire », un nouveau fichier de populations dans
  `data/sources/populations/` fait passer `referentiel`, un classeur de suivi déposé dans `data/sources/internes/`
  fait passer `internes` (sur le poste seulement, pas sur GitHub). Le classeur lui-même n'est jamais envoyé.
- **Surveillance du dossier** : une modification dans `data/config` ou `src` relance les contrôles de cohérence et
  reconstruit le site (`dist/index.html`, bouton « Ouvrir le site »).
- **GitHub** : vérifie les nouveautés toutes les 15 min et les récupère sur un clic (puis contrôles et construction) ;
  « Enregistrer et envoyer » récupère d'abord les nouveautés, puis enregistre et envoie `data/processed` et
  `data/sources/orecan` et `data/sources/populations` seulement : un fichier déposé sur le poste part avec les
  valeurs qu'il a produites, et
  la collecte de GitHub le relira. Rien n'est envoyé sans clic.
- **Mise à jour automatique** (case à cocher, désactivée par défaut) : les sources échues, toutes les heures, tant que
  la console est ouverte. Inutile tant que la collecte mensuelle de GitHub est active : c'est elle qui fait foi,
  la console sert au suivi, aux mises à jour ponctuelles et à l'aperçu.

Pour l'ouvrir à chaque session : un raccourci vers `console.bat` dans le dossier Démarrage de Windows
(`Win + R`, `shell:startup`).

Scripts un par un, dans l'ordre :

```bash
python scripts/01_referentiel_communes.py
python scripts/02_zonages_inpn.py
python scripts/03_georisques.py          # ≈ 2 min (38 communes × 5 appels)
python scripts/04_energie_ore.py
python scripts/05_conso_espaces_cerema.py   # télécharge 33 Mo la première fois
python scripts/06_ocsge.py               # ≈ 280 Mo d'archives 7z la première fois, demande 7-Zip
python scripts/07_zones_humides.py       # ≈ 160 Mo d'archives la première fois
python scripts/08_mobilite.py            # ≈ 120 Mo (IRVE) à chaque fois
python scripts/09_cyclable.py            # ≈ 70 Mo (Geovelo) à chaque fois
python scripts/10_navettes_insee.py
python scripts/11_eau.py                 # ≈ 10 min (eau du robinet) ; --historique : sécheresse depuis 2010, 600 Mo
python scripts/12_haies.py
python scripts/13_logements_insee.py
python scripts/14_dpe_ademe.py
python scripts/15_parc_vehicules.py
python scripts/16_aleas_georisques.py   # ≈ 1 min, 20 Mo de couches WFS
python scripts/17_rpg.py                # ≈ 1 min, 11 campagnes en WFS ; après 06_ocsge.py (différentiel)
python scripts/18_agriculture_bio.py    # après 17_rpg.py ; 75 Mo de fichiers Agence Bio la première fois
python scripts/19_recensement_agricole.py
python scripts/20_qualite_eau.py         # ≈ 1 min
python scripts/21_erosion_cotiere.py     # 280 Mo d'archive la première fois
python scripts/22_rge.py
python scripts/23_transports_gtfs.py     # ≈ 50 Mo (GTFS régional) à chaque fois
python scripts/24_climat_air_ges.py
python scripts/25_bruit.py               # 22 Mo d'archives la première fois, ≈ 1 min (BD TOPO)
python scripts/26_carbone_aldo.py
python scripts/27_assainissement.py      # un export ERU par année depuis 2016, ≈ 1 min
python scripts/28_patrimoine.py          # Mérimée ≈ 100 Mo et Basilic ≈ 50 Mo la première fois, ≈ 2 min (BD TOPO)
python scripts/30_carhab.py              # ≈ 115 Mo (WFS) à chaque fois, ≈ 2 min
python scripts/31_trame_verte_bleue.py   # ≈ 47 Mo la première fois (archives Atom)
python scripts/32_especes_gbif.py        # ≈ 900 requêtes à l'API GBIF, ≈ 10 min
python scripts/33_eclairage_nocturne.py  # lecture à distance du GeoPackage du Cerema, ≈ 1 min
python scripts/35_irep.py                # ≈ 90 Mo la première fois (une archive par année), après 29_orecan.py
python scripts/36_climat_futur.py
python scripts/check_data.py
python scripts/build_site.py             # → dist/index.html
node --test tests/site.test.cjs          # Node.js 22+
pip install -r scripts/requirements-dev.txt && python -m pytest tests/   # sans réseau
```

Sous Windows, préfixer au besoin par `set PYTHONIOENCODING=utf-8` pour l'affichage des accents en console.

## Données internes (classeur de suivi)

Ce que seuls les services de NCPA savent (avancement des actions du PCAET, tonnages de compost, aides versées,
participants…) passe par un classeur Excel commun, rempli à plusieurs. Rien n'est publié sans validation.

1. **Générer le classeur** : `python scripts/donnees_internes.py generer` → `sorties/donnees_internes_<date>.xlsx`.
   Il repart de ce qui est déjà publié ; `--depuis <classeur rempli>` reprend plutôt la campagne précédente telle
   quelle (lignes non validées et sources comprises) ; `--annee` fixe l'année des chiffres demandés (par défaut l'année
   dernière). Feuilles « Avancement » (97 actions) et « Chiffres » (une ligne par indicateur interne et par année).
2. **Le mettre en partage** (OneDrive / SharePoint ou Google Drive) et **protéger les colonnes jaunes « Validé » et
   « Remarque du valideur »** dans l'outil de partage (plage protégée modifiable par le seul responsable) : le fichier
   généré n'a pas de protection, elle bloquerait aussi le valideur.
3. Les chargés de mission filtrent leur service et remplissent les cellules blanches (mode d'emploi en première
   feuille). Pour une autre année ou une commune, ils copient la ligne entière.
4. **Valider** : mettre « oui » dans « Validé » sur les lignes relues. Une ligne validée lors d'une campagne
   précédente porte « reconduit » : inchangée, elle reste publiée sans relecture ; modifiée, le rapport d'import la
   classe « À RELIRE » et la version publiée est conservée jusqu'au nouveau « oui ». Pour retirer une ligne du site,
   mettre « non ».
5. **Importer** : télécharger le classeur en `.xlsx`, le déposer dans `data/sources/internes/` (un seul classeur par
   génération : retirer l'ancien), puis mettre à jour `internes` dans la console (ou
   `python scripts/34_donnees_internes.py`). Le rapport liste les lignes en attente de validation, écartées, et les
   erreurs bloquantes (identifiant inconnu, commune pour un indicateur connu à l'échelle de NCPA seulement, doublon,
   valeur illisible ou ambiguë comme « 1.250 », total NCPA différent de la somme des communes) : dans ce cas rien
   n'est importé.

Seules les lignes validées sortent du poste, dans `indicateurs.csv` (source `ncpa_interne`) et
`avancement_actions.csv` ; la colonne « Renseigné par » n'est jamais exportée. Un indicateur interne n'apparaît sur le
site qu'une fois une valeur validée ; l'onglet PCAET montre l'avancement de chaque action, sa répartition et celle de
chaque axe. Ajouter un indicateur interne : une ligne `int_…` de source `ncpa_interne` dans `indicateurs_def.csv`,
il entre dans le classeur suivant. Le tri des indicateurs retenus est expliqué dans
`docs/superpowers/specs/2026-12-10-tri-indicateurs-internes.md`.

## Messages pour les élus

Les phrases de « L'essentiel » sont dans `data/config/messages_elus.csv`, les chiffres sont calculés par
`scripts/essentiel.py` à chaque construction du site.

- **Changer une phrase** : modifier le fichier. Les repères entre accolades (`{production} GWh`) sont remplacés par les
  chiffres du jour ; un repère mal écrit bloque la publication et le message d'erreur donne la liste des repères possibles.
  Pas de point-virgule dans un texte : c'est le séparateur.
- **Relire avec les chiffres du jour** : `python scripts/essentiel.py`. Sur GitHub, la même liste figure dans le résumé
  du job de publication.
- **Retirer un message** : `non` dans la colonne `publie`.
- **Phrase contredite par une nouvelle donnée** (un retard rattrapé, par exemple) : le message disparaît de la synthèse et
  une alerte « à relire » en donne la raison. Rien n'est bloqué. La condition de chaque message est dans `essentiel.py`.
- **Ajouter un message** : une ligne dans le fichier et une fonction dans `essentiel.py` (mesures et condition).

Si tous les messages sont retirés, la synthèse commence directement par ses chiffres. Les textes, même retirés, restent
lisibles dans le dépôt.

## Base de données consolidée

Un seul fichier réunit les données de l'observatoire : `observatoire_ncpa.gpkg`, un GeoPackage, c'est-à-dire une base
SQLite avec des géométries. Il contient les 38 communes et leurs contours, toutes les valeurs, les définitions des
indicateurs, les thèmes, les sources et leurs licences, le PCAET, les couches de la carte et le détail de certaines
sources. La table `dictionnaire` décrit chaque colonne. Le site n'en dépend pas : les deux sont tirés des mêmes fichiers.

**Télécharger la dernière version** (lien stable, actif dès la première version publiée) :
<https://github.com/ncpa-dechets/observatoire-environnemental/releases/latest/download/observatoire_ncpa.gpkg.zip>.
Les versions précédentes restent dans *Releases* : c'est là que se retrouvent les anciennes valeurs d'un chiffre révisé.

**Pour les agents** : la page `#donnees` du site (lien « Télécharger les données » en bas de page, absente du menu) propose
les fichiers de la dernière version, sa date et son contenu. Hors du menu ne veut pas dire protégée : elle est publique,
comme la base. Deux classeurs Excel accompagnent la base, tirés d'elle par `scripts/excel.py` :

- `observatoire_ncpa_indicateurs.xlsx` : dernières valeurs (une colonne par commune), toutes les années, définitions, sources ;
- `observatoire_ncpa_habitat.xlsx` : un DPE ou un bâtiment de logements par ligne.

**Sans ligne de commande** : `console.bat`, bloc « Base de données » : construire et vérifier, exporter en Excel, écrire le
fichier pour PostgreSQL, reprendre la version publiée, ouvrir le dossier. La console ne publie jamais de version.

**Dans QGIS** : décompresser l'archive (clic droit, *Extraire tout*), puis ouvrir `observatoire_ncpa.qgz` sans le séparer de
la base. Les couches y sont rangées par thème, aux couleurs du site, avec une vingtaine d'indicateurs par commune : cercles
pour les valeurs absolues, aplats pour les relatives. Pour en afficher un autre : dupliquer une couche du même type, clic
droit, *Filtrer*, remplacer l'identifiant de l'indicateur et l'année (table « Définition des indicateurs »), puis refaire les
classes dans *Propriétés > Symbologie*. Le projet est écrit par `scripts/projet_qgis.py`, sans QGIS, à chaque version : une
nouvelle couche y entre d'elle-même, en gris, dans « Autres couches » tant qu'elle n'est pas décrite dans `COUCHES`. Après un
changement de présentation, augmenter `VERSION_PROJET` pour que la base soit republiée. Testé avec QGIS 3.44 et 4.4.

Les tables `couche_…` sont simplifiées pour le web : ne pas y calculer de surface.

**En SQL** (DB Browser for SQLite, Python, R…), la vue `v_valeurs` donne tout à plat :

```sql
SELECT territoire, annee, valeur, unite, producteur
FROM v_valeurs
WHERE indicateur = 'conso_elec_gaz_mwh' AND type = 'commune' AND annee = 2024
ORDER BY valeur DESC;
```

Une valeur vide est une donnée absente, pas un zéro. NCPA a ses propres lignes (`type = 'epci'`) : filtrer sur `type`
avant toute somme.

**Le détail des sources** (tables `detail_…`) donne les objets un par un derrière les indicateurs. Pour l'instant, l'habitat :

- `detail_dpe` : chaque diagnostic de performance énergétique de logement depuis juillet 2021, avec étiquettes, surface,
  consommations, énergies et position, **sans adresse**. C'est un échantillon des logements vendus, loués ou rénovés, pas
  le parc entier. Une position sur quatre environ est approchée (`statut_geocodage`) : pour compter par commune, se servir
  de `code_insee`, pas de la position.
- `detail_batiments_logements` : chaque bâtiment de la BD TOPO qui compte un logement ou plus, et sa situation par rapport
  aux zones de bruit.

```sql
-- part de F et G selon l'énergie de chauffage
SELECT energie_chauffage, count(*) AS dpe, round(100.0 * sum(etiquette_dpe IN ('F', 'G')) / count(*), 1) AS part_fg
FROM detail_dpe GROUP BY 1 ORDER BY dpe DESC;
```

Les scripts de collecte écrivent ce détail dans `data/detail/` (hors de Git), `base.py verifier` en recalcule les
indicateurs publiés. Sur GitHub, chaque collecte repart du détail de la dernière version publiée ; une source dont le
détail manque ou est en retard est relue avant son échéance.

**Construire sur un poste** :

```bash
python scripts/base.py reprendre       # facultatif : détail de la dernière version publiée
python scripts/base.py construire      # → sorties/observatoire_ncpa.gpkg, quelques secondes, sans réseau
python scripts/base.py verifier        # compare la base aux fichiers du projet
python scripts/base.py excel           # → classeurs Excel, dans sorties/
python scripts/base.py qgis            # → projet QGIS, à côté de la base
```

Depuis une archive déjà téléchargée : `python scripts/base.py reprendre --fichier observatoire_ncpa.gpkg.zip`. Sans détail du tout, la base se construit quand
même : `verifier` signale les tables absentes. Un détail d'une autre date que les valeurs du dépôt est une erreur :
mettre le dépôt à jour, ou relancer la source (`python scripts/maj.py --sources dpe,bruit`).

**Dans PostgreSQL** (extension PostGIS nécessaire) :

```bash
python scripts/vers_postgres.py --sql observatoire.sql   # fichier SQL autonome, à transmettre ou à exécuter
pip install -r scripts/requirements-postgres.txt         # une fois, pour charger directement
python scripts/vers_postgres.py                          # connexion par PGHOST, PGDATABASE, PGUSER… et pgpass
```

Le schéma `observatoire` est réservé à la base : **toutes ses tables sont remplacées à chaque chargement**, y compris
celles qu'on y aurait ajoutées. Mettre ses propres tables et vues dans un autre schéma ; si une vue dépend de la base, le
chargement s'arrête sans rien changer et la nomme.

**Licences** : il n'y a pas de licence unique. Chaque valeur garde celle de sa source (table `sources`, vue `v_valeurs`) ;
la page de chaque version liste celles qui diffèrent de la Licence Ouverte (ODbL notamment).

**Une nouvelle colonne ou une nouvelle couche** entre d'elle-même dans la base ; il reste à la décrire dans
`data/config/dictionnaire_base.csv`, sinon `verifier` le signale et la version n'est pas publiée.

## Ajouter un indicateur ou une source

1. Déclarer l'indicateur dans `data/config/indicateurs_def.csv` (et la source dans `sources.csv` si elle est nouvelle).
   Les six dernières colonnes règlent sa représentation :

   | Colonne | Valeurs | Rôle |
   |---|---|---|
   | `representation` | `aplats`, `cercles` ou `categories` | `cercles` pour les valeurs absolues (agrégation `somme`, `distinct`), `aplats` pour les relatives (`union`, `ratio`, classes), `categories` pour un code par commune (agrégation `categorie`, ligne NCPA vide : spécialisation agricole) ; contrôlé par `check_data.py` |
   | `decoupage` | vide (Jenks), `quantiles`, `seuils` | méthode de classes par défaut des aplats |
   | `seuils` | ex. `25\|50\|100\|200` | bornes de référence, croissantes (avec `decoupage=seuils`) |
   | `libelles_seuils` | un libellé par classe (n + 1), séparés par `\|` | légende des classes de référence |
   | (catégories) | `seuils` = codes, `libelles_seuils` = un libellé par code, `palette` = une couleur `#rrggbb` par code | légende et couleurs fixes ; ni rang ni médiane : la carte, le tiroir, le catalogue et le rapport montrent la répartition des communes par catégorie |
   | `palette` | vide (séquentielle, verts), `pression` (bruns), `divergente` ou `divergente_inverse` | pression quand une valeur élevée est défavorable (artificialisation, nitrates, bruit, risques) ; divergente quand une cible sépare « dans la trajectoire » et « au-delà » ; inverse quand une valeur élevée est favorable ; sur un indicateur en `cercles`, `divergente` fait des cercles signés (surface ∝ valeur absolue, couleur selon le signe, `libelles_seuils` = « négatif\|positif ») |
   | `parent` | identifiant d'un indicateur | détail d'un total (secteur, destination) : même représentation, somme des détails = parent |
2. Écrire un script `NN_<source>.py` qui produit des lignes `{code_insee, indicateur, annee, valeur, statut}` et appelle
   `ecrire_indicateurs()` puis `journal()` (voir `03_georisques.py`, le plus simple).
3. Relier l'indicateur à une action dans `pcaet_actions.csv` (colonne `indicateurs`).
4. `check_data.py`, `build_site.py` : l'indicateur apparaît partout (carte, tableau, fiche, PCAET).
5. Pour afficher la donnée elle-même sur la carte, écrire un `couches/<nom>.geojson` (WGS 84), ajouter `<nom>` à
   `ORDRE_COUCHES` (`build_site.py`) et le décrire dans `DEF_COUCHES` (`src/js/01-outils.js`) : libellé, couleur,
   thème de regroupement, `points: true` pour des points, `infobulle` pour le détail au clic.

## Sémiologie

- **Valeurs absolues → cercles proportionnels**, surface proportionnelle à la valeur, posés sur le point intérieur de
  la commune (pôle d'inaccessibilité, jamais hors de la commune) ; échelle fixe toutes années confondues pour que
  l'évolution se lise ; taille fixe à l'écran.
- **Valeurs relatives → aplats** : classes de Jenks par défaut, quantiles au choix, seuils de référence quand une cible
  existe (rythme de consommation d'ENAF face à la trajectoire ZAN, palette divergente). Le zéro forme une classe à part,
  la donnée absente est hachurée : absence ≠ zéro.
- **Graphiques en SVG maison**, sans bibliothèque : barres empilées (secteurs, destinations), courbes des tuiles,
  barres sur 100 %, profil d'une commune, classement en sucettes. Palettes catégorielles fixes, contrôlées pour les
  daltonismes ; le gris est réservé à « non affecté » et « inconnue ».

## Principes

- **Format long, sans exception.** Une ligne = une commune (ou NCPA) × un indicateur × une année.
- **Codes INSEE actuels.** Un ancien code est rattaché à sa commune nouvelle via les successions du COG (API INSEE),
  jamais par le nom (ex. 14300 → 14743 dans les consommations d'énergie 2011–2017).
- **Surfaces en Lambert 93**, zonages d'une même famille fusionnés avant tout calcul de part.
- **Échelle.** Une valeur communale quand la source la donne. Un équipement qui sert plusieurs communes (station
  d'épuration, ouvrage de prélèvement) est compté dans sa commune d'implantation, jamais recopié sur les communes
  desservies ; la carte en donne la liste. Une donnée publiée pour l'EPCI, une station de mesure ou un service
  intercommunal reste en agrégation `territoire`.
- **Agrégat NCPA** : somme (effectifs, volumes), recalcul sur le territoire (parts, ratios), maximum (classes, point
  de mesure le plus dégradé). Agrégation `territoire` : valeur connue pour NCPA seulement (station météo, inventaire
  publié par EPCI) ; ces indicateurs restent hors de la carte, la synthèse et le tableau des indicateurs montrent leur
  évolution, la fiche commune et l'atlas les rappellent dans un encadré « À l'échelle de NCPA ».
- **Absence ≠ zéro.** Le secret statistique est marqué `partiel` ; le total NCPA de production inclut les installations
  que le registre ne localise pas (`dont non localisées`).
- **Rien n'est construit sans contrôle** : codes, doublons, bornes des parts, cohérence NCPA / communes, journal complet.
- **Aucune donnée interne non validée** dans ce dépôt : il est destiné à être public.

## Publication

- **Mise à jour des données** (`maj-donnees.yml`) : chaque mois le 3 à 5 h UTC, `maj.py` lance les scripts arrivés à
  échéance, puis enregistre `data/processed` s'il a changé (message : scripts mis à jour). À la main
  (*Actions → Mise à jour des données → Run workflow*) : une liste de scripts, ou tout. Le rapport s'affiche dans le
  résumé du job, les journaux sont gardés 30 jours (artefact `journaux-maj`). Si une source échoue, les autres sont
  quand même enregistrées et le job finit en échec, ce qui déclenche le courriel de GitHub.
- **Base consolidée** : à la fin du même workflow, une version datée (`base-AAAA-MM-JJ`) est publiée dans *Releases* si
  le contenu a changé. Une erreur à cette étape fait finir le job en échec, sans toucher aux données ni au site.
  Le détail des sources est repris de la version précédente au début du job ; s'il ne peut pas l'être, ou si une table
  de détail a disparu, aucune base n'est publiée ce jour-là.
- **Tests** (`tests.yml`) : à chaque pull request vers `main`, tests Python, contrôles de cohérence, assemblage et
  tests du site ; ne publie rien.
- **Publication du site** (`publication.yml`) : après chaque mise à jour (même partielle), à chaque push qui touche
  le site ou les données, ou à la main.

Prérequis : *Settings → Pages → Source : GitHub Actions* et *Workflow permissions : Read and write*.
Sur un serveur de l'EPCI, la même commande se planifie (Planificateur de tâches ou cron) ; il faut Python 3.12,
7-Zip, Node 22 et un accès internet sortant vers les sources (`HTTPS_PROXY` est pris en compte).

## Sources et licences

| Donnée | Producteur | Licence |
|---|---|---|
| Populations légales | INSEE, via geo.api.gouv.fr | Licence Ouverte 2.0 |
| Population DGF | OFGL, d'après la DGCL | Licence Ouverte 2.0 |
| Contours communaux, orthophotographie | IGN | Licence Ouverte 2.0 |
| ZNIEFF, Natura 2000, APPB, réserves, Conservatoire du littoral | PatriNat (OFB, MNHN), Géoplateforme | Licence Ouverte 2.0 |
| CatNat, risques, ICPE, CASIAS, radon, cavités, mouvements de terrain, argiles, EAIP | Géorisques (BRGM, MTE) | Licence Ouverte 2.0 |
| Consommations d'électricité et de gaz | Agence ORE | Licence Ouverte 2.0 |
| Registre des installations de production | ODRÉ | Licence Ouverte 2.0 |
| Consommation d'espaces NAF | Cerema | Licence Ouverte 2.0 |
| Occupation du sol à grande échelle (OCS GE) | IGN | Licence Ouverte 2.0 |
| Zones humides, milieux prédisposés | DREAL Normandie | Licence Ouverte 2.0 |
| Bornes de recharge (IRVE), lieux de covoiturage (BNLC) | Etalab, transport.data.gouv.fr | Licence Ouverte 2.0 |
| Aménagements cyclables | Geovelo, © contributeurs OpenStreetMap | ODbL |
| Déplacements domicile-travail | INSEE | Licence Ouverte 2.0 |
| Prélèvements (BNPE), eau du robinet | OFB, agences de l'eau, ministère de la Santé, via Hub'Eau | Licence Ouverte 2.0 |
| Restrictions sécheresse | VigiEau (MTE) | Licence Ouverte 2.0 |
| Qualité des sites de baignade | Cerema (TACCT) | Licence Ouverte 2.0 |
| Haies | IGN, OFB | Licence Ouverte 2.0 |
| Logements (recensement) | INSEE | Licence Ouverte 2.0 |
| Diagnostics de performance énergétique | ADEME | Licence Ouverte 2.0 |
| Parc de véhicules | SDES | Licence Ouverte 2.0 |
| Registre parcellaire graphique | IGN, d'après l'ASP | Licence Ouverte 2.0 |
| Parcelles en agriculture biologique | Agence Bio | Licence Ouverte 2.0 |
| Recensement agricole | Agreste (ministère de l'Agriculture) | Licence Ouverte 2.0 |
| Qualité des cours d'eau et des nappes | Agences de l'eau, OFB, BRGM, via Hub'Eau | Licence Ouverte 2.0 |
| Indicateur national de l'érosion côtière | Cerema | Licence Ouverte 2.0 |
| Entreprises RGE | ADEME | Licence Ouverte 2.0 |
| Horaires des transports en commun (GTFS) | Région Normandie, transport.data.gouv.fr | Licence Ouverte 2.0 |
| Données climatologiques | Météo-France | Licence Ouverte 2.0 |
| Projections climatiques (Climadiag Commune) | Météo-France, diffusion Ecolab | Licence Ouverte 2.0 |
| Émissions de polluants atmosphériques | Atmo Normandie | ODbL |
| Inventaire de GES territorialisé | CITEPA, ADEME | Licence Ouverte 2.0 |
| Stocks et flux de carbone (ALDO) | ADEME, d'après CITEPA, GIS Sol, IGN | Licence Ouverte 2.0 |
| Stations de traitement des eaux usées (base ERU) | Ministère de la Transition écologique | Licence Ouverte 2.0 |
| Immeubles protégés au titre des monuments historiques (Mérimée) | Ministère de la Culture | Licence Ouverte 2.0 |
| Servitudes d'utilité publique AC1, AC2, AC4 | Géoportail de l'urbanisme | Licence Ouverte 2.0 |
| Base des lieux et équipements culturels (Basilic) | Ministère de la Culture (DEPS) | Licence Ouverte 2.0 |
| Unités paysagères de Normandie | DREAL Normandie | Licence Ouverte 2.0 |
| Fond de carte Positron | OpenFreeMap, © contributeurs OpenStreetMap | ODbL |
| MapLibre GL JS | MapLibre | BSD-3-Clause (`vendor/LICENSE-maplibre.txt`) |

La suite est dans [`ROADMAP.md`](ROADMAP.md).
