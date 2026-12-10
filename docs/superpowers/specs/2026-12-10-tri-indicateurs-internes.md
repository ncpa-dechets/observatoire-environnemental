# Tri des indicateurs internes

10 décembre 2026. Source : indicateurs de suivi des fiches du cahier 4 (`pcaet_fiches.csv`) pour les actions dont les
données ne sont pas ouvertes (`dispo` ≠ `O`), et les 17 indicateurs `I` de la page 92. Voir la conception
`2026-12-10-donnees-internes-design.md`.

**134 indicateurs retenus** (6 saisissables par commune, les autres pour tout NCPA).

## Retenus

| Action | Identifiant | Indicateur | Unité | Origine |
|---|---|---|---|---|
| HAB1.1 | `int_rdv_renovation` | Rendez-vous de conseil en rénovation avec des particuliers | nb | fiche |
| HAB1.1 | `int_animations_renovation` | Animations sur la rénovation énergétique | nb | fiche |
| HAB1.1 | `int_mwh_economises_renovation` | Énergie économisée par les rénovations accompagnées | MWh | fiche |
| HAB1.1 | `int_plaintes_bruit_renovation` | Plaintes de bruit liées aux rénovations thermiques | nb | p92 |
| HAB1.3 | `int_cheques_eco_demandes` | Chèques éco-énergie demandés | nb | fiche |
| HAB1.3 | `int_cheques_eco_attribues` | Chèques éco-énergie attribués | nb | fiche |
| HAB1.2 | `int_partenaires_renovation` | Acteurs locaux partenaires de NCPA pour la rénovation de l'habitat | nb | fiche |
| HAB2.1 | `int_logements_renoves_opah` | Logements rénovés dans le cadre de l'OPAH | nb | fiche |
| HAB2.2 | `int_bailleurs_engages` | Bailleurs sociaux engagés dans la rénovation | nb | fiche |
| HAB2.2 | `int_renovations_programmees_social` | Rénovations programmées par les bailleurs sociaux | nb | fiche |
| HAB2.2 | `int_logements_sociaux_renoves` | Logements sociaux rénovés | nb | fiche |
| HAB3.1 | `int_participants_visites` | Participants aux visites d'opérations exemplaires | nb | fiche |
| HAB3.3 | `int_artisans_formes` | Artisans formés à l'écorénovation | nb | p92 |
| MOB1.1 | `int_utilisateurs_autostop` | Utilisateurs de l'autostop sécurisé | nb | fiche |
| MOB1.5 | `int_entreprises_pdmie` | Entreprises impliquées dans le plan de mobilité interentreprises | nb | fiche |
| MOB1.5 | `int_salaries_pdmie` | Salariés bénéficiaires du plan de mobilité interentreprises | nb | fiche |
| MOB1.5 | `int_usagers_alternatifs_pdmie` | Salariés utilisant les modes doux et les transports en commun (plan interentreprises) | nb | fiche |
| MOB2.1 | `int_km_voies_douces_realisees` | Voies douces réalisées dans l'année | km | fiche · par commune |
| MOB2.1 | `int_reclamations_voies_douces` | Réclamations des utilisateurs sur les voies douces | nb | fiche |
| MOB2.2 | `int_aides_vae` | Aides à l'achat de vélos électriques octroyées | nb | fiche |
| MOB2.3 | `int_stationnements_velo` | Places de stationnement vélo aménagées | nb | fiche · par commune |
| MOB3.3 | `int_bornes_recharge_velo` | Bornes publiques de recharge pour vélos électriques | nb | fiche · par commune |
| MOB3.5 | `int_stations_hydrogene` | Stations hydrogène sur ou à proximité du territoire | nb | fiche |
| MOB3.6 | `int_stations_gnv` | Stations GNV créées | nb | fiche |
| MOB4.1 | `int_services_pole_multimodal` | Services et équipements du pôle multimodal Dives-Cabourg | nb | fiche |
| MOB4.1 | `int_usagers_pole_multimodal` | Usagers du pôle multimodal Dives-Cabourg | nb | fiche |
| MOB4.2 | `int_solutions_saisonnieres` | Solutions saisonnières de déplacement touristique | nb | fiche |
| MOB5.1 | `int_usagers_coworking` | Utilisateurs des espaces de travail partagé | nb | fiche |
| MOB5.2 | `int_agents_teletravail` | Agents de NCPA pratiquant le télétravail | nb | fiche |
| MOB5.2 | `int_jours_teletravail` | Journées de télétravail des agents de NCPA | nb | fiche |
| MOB6.1 | `int_agents_ecoconduite` | Agents formés à l'écoconduite | nb | fiche |
| MOB6.2 | `int_vehicules_alternatifs` | Véhicules de la collectivité électriques ou à carburant alternatif | nb | fiche |
| TPUB1.2 | `int_audits_batiments_publics` | Audits énergétiques de bâtiments publics réalisés | nb | fiche |
| TPUB1.1 | `int_actions_regulation` | Actions sur la régulation du chauffage des bâtiments publics | nb | fiche |
| TPUB1.1 | `int_actions_isolation` | Actions d'isolation thermique des bâtiments publics | nb | fiche |
| TPUB1.2 | `int_actions_chauffage` | Remplacements d'installations de chauffage des bâtiments publics | nb | fiche |
| TPUB1.2 | `int_renovations_lourdes_publiques` | Bâtiments publics ayant fait l'objet d'une rénovation lourde | nb | fiche |
| TPUB1.2 | `int_renovations_ecomateriaux` | Rénovations de bâtiments publics avec des écomatériaux | nb | p92 |
| TPUB1.1 | `int_mwh_economises_publics` | Énergie économisée dans les bâtiments publics | MWh | fiche |
| TPUB1.1 | `int_euros_economises_publics` | Dépenses d'énergie économisées dans les bâtiments publics | € | fiche |
| TPUB1.3 | `int_collectivites_elec_verte` | Collectivités ayant choisi un contrat d'électricité verte | nb | fiche |
| TPUB1.3 | `int_batiments_elec_verte` | Bâtiments alimentés en électricité verte | nb | fiche |
| TPUB1.3 | `int_part_elec_verte` | Part d'électricité verte dans les bâtiments du groupement d'achat | % | fiche |
| TPUB2.1 | `int_diagnostics_air_interieur` | Diagnostics de la qualité de l'air intérieur des bâtiments publics | nb | fiche |
| TPUB2.1 | `int_preconisations_air_interieur` | Préconisations sur l'air intérieur mises en œuvre | nb | fiche |
| RES1.1 | `int_invest_assainissement` | Investissements réalisés en assainissement | € | fiche |
| RES1.3 | `int_invest_eau_potable` | Investissements réalisés sur les canalisations d'eau potable | € | fiche |
| RES2.1 | `int_foyers_ep_remplaces` | Foyers d'éclairage public énergivores ou vétustes remplacés | nb | fiche |
| RES2.1 | `int_foyers_ep_restants` | Foyers d'éclairage public énergivores ou vétustes restants | nb | fiche |
| RES2.1 | `int_foyers_ep_led` | Foyers d'éclairage public à LED | nb | fiche |
| RES2.1 | `int_foyers_ep_optimises` | Foyers d'éclairage public optimisés | nb | fiche |
| RES3.2 | `int_projets_reseaux_energie` | Projets recensés sur les réseaux de distribution d'énergie | nb | fiche |
| RES3.3 | `int_raccordements_gaz` | Habitants raccordés au gaz en remplacement du fioul | nb | fiche |
| DE1.1 | `int_compost_produit_t` | Compost produit sur la plateforme | t | fiche+p92 |
| DE1.1 | `int_dechets_verts_compostes_t` | Déchets verts reçus sur la plateforme de compostage | t | fiche+p92 |
| DE1.1 | `int_boues_compostees_t` | Boues reçues sur la plateforme de compostage | t | fiche+p92 |
| DE1.1 | `int_compost_epandu_ncpa_t` | Compost épandu sur NCPA (d'après l'origine des acheteurs) | t | p92 |
| DE1.1 | `int_cout_plateforme_compostage` | Coût de gestion de la plateforme de compostage | € | fiche |
| DE1.1 | `int_plaintes_olfactives` | Plaintes olfactives (épandage, compostage) | nb | p92 |
| DE1.1 | `int_rotations_vehicules` | Rotations des véhicules de la plateforme | nb | p92 |
| DE1.1 | `int_km_vehicules` | Kilomètres parcourus par les véhicules de la plateforme | km | p92 |
| DE1.1 | `int_carburant_vehicules_l` | Carburant consommé par les véhicules de la plateforme | L | p92 |
| DE1.1 | `int_bruit_plateforme_db` | Bruit aux abords de la plateforme de compostage | dB | p92 |
| DE1.2 | `int_foyers_composteurs` | Foyers équipés d'un composteur | nb | fiche |
| DE1.2 | `int_sites_compostage_partage` | Sites de compostage partagé équipés | nb | fiche |
| DE1.2 | `int_om_t` | Ordures ménagères résiduelles collectées | t | fiche |
| DE1.3 | `int_biodechets_t` | Biodéchets collectés et valorisés | t | fiche |
| DE2.2 | `int_detourne_enfouissement_t` | Déchets détournés de l'enfouissement | t | fiche |
| DE2.3 | `int_dechets_valorises_acgb_t` | Déchets industriels valorisés par ACGB | t | fiche |
| DE3.1 | `int_reemploi_t` | Objets récupérés sur la zone de réemploi | t | fiche |
| DE3.2 | `int_etablissements_antigaspi` | Établissements bénéficiant d'une animation contre le gaspillage alimentaire | nb | fiche |
| DE3.2 | `int_entreprises_antigaspi` | Entreprises touchées par l'action contre le gaspillage alimentaire | nb | fiche |
| DE4.1 | `int_verre_t` | Verre collecté dans les colonnes de tri | t | fiche |
| DE4.1 | `int_part_verre_om` | Part de verre dans les ordures ménagères résiduelles | % | fiche |
| DE4.2 | `int_verre_manifestations_t` | Verre collecté lors des manifestations | t | fiche |
| DE4.2 | `int_demandes_bornes_mobiles` | Demandes de bornes de tri mobiles | nb | fiche |
| DE4.3 | `int_nouveaux_flux_t` | Déchets de nouveaux types récupérés ou détournés | t | fiche |
| DE4.4 | `int_recyclables_t` | Déchets recyclables collectés (tri sélectif) | t | fiche |
| DE4.5 | `int_bennes_bicompartimentees` | Bennes à ordures bicompartimentées acquises | nb | fiche |
| ECO1.1 | `int_actions_com_tourisme` | Actions de communication du réseau d'acteurs du tourisme | nb | fiche |
| ECO1.1 | `int_reunions_tourisme` | Réunions de mise en réseau des acteurs du tourisme | nb | fiche |
| ECO1.1 | `int_operateurs_impliques` | Opérateurs touristiques impliqués | nb | fiche |
| ECO1.1 | `int_operateurs_labellises` | Opérateurs touristiques labellisés | nb | fiche |
| ECO2.1 | `int_ventes_production_locale` | Production locale vendue sur le territoire (chiffre d'affaires) | € | fiche |
| ECO2.2 | `int_part_bio_cantines` | Part de produits bio dans les cantines | % | fiche |
| ECO2.2 | `int_part_local_cantines` | Part de produits locaux dans les cantines | % | fiche |
| ECO2.3 | `int_producteurs_locaux` | Producteurs locaux touchés | nb | fiche |
| ECO3.1 | `int_entreprises_ecologie_indus` | Entreprises impliquées dans l'écologie industrielle (ZA de Dives-sur-Mer) | nb | fiche |
| ECO3.1 | `int_actions_mutualisation` | Actions de mutualisation entre entreprises | nb | fiche |
| ECO3.2 | `int_entreprises_lettre` | Entreprises destinataires de la lettre d'informations | nb | fiche |
| ENR1.1 | `int_actions_bois_energie` | Actions engagées pour la filière bois-énergie | nb | fiche |
| ENR1.2 | `int_km_haies_plan_gestion` | Linéaire de haies couvert par un plan de gestion | km | fiche |
| ENR1.3 | `int_bois_plateforme_m3` | Bois stocké sur la plateforme de séchage | m³ | fiche |
| ENR1.3 | `int_humidite_bois` | Humidité du bois-énergie livré | % | p92 |
| ENR1.4 | `int_etudes_chaufferies` | Études de chaufferies bois dans les bâtiments publics | nb | fiche |
| ENR1.4 | `int_chaufferies_publiques` | Chaufferies bois réalisées dans les bâtiments publics | nb | fiche |
| ENR1.4 | `int_puissance_chaufferies_kw` | Puissance cumulée des chaufferies bois publiques | kW | fiche |
| ENR1.4 | `int_production_chaufferies_mwh` | Production annuelle des chaufferies bois publiques | MWh | fiche |
| ENR2.1 | `int_simulations_cadastre` | Projets simulés sur le cadastre solaire | nb | fiche |
| ENR2.1 | `int_installations_solaires_projet` | Installations solaires en projet (cadastre solaire) | nb | fiche |
| ENR4.1 | `int_actions_info_methanisation` | Actions d'information sur la méthanisation | nb | fiche |
| ENR4.1 | `int_participants_methanisation` | Participants aux actions d'information sur la méthanisation | nb | fiche |
| ENR4.1 | `int_acteurs_methanisation` | Acteurs intéressés par un projet de méthanisation | nb | fiche |
| ENR4.1 | `int_digestat_t` | Digestat de méthanisation épandu | t | p92 |
| ENR4.1 | `int_perimetre_methaniseurs_km` | Périmètre de collecte des méthaniseurs (rayon) | km | p92 |
| AM1.1 | `int_etudes_env_za` | Études environnementales globales de zones d'activités | nb | fiche |
| AM1.2 | `int_plu_compatibles` | Documents d'urbanisme compatibles avec le PCAET | nb | fiche |
| AM1.3 | `int_commerces_hors_centralites` | Implantations commerciales hors des centralités | nb | fiche |
| AM1.3 | `int_commerces_centralites` | Commerces créés dans les centralités | nb | fiche |
| AM1.4 | `int_logements_dents_creuses` | Logements construits dans le tissu urbain existant | nb | fiche |
| ADAP1.2 | `int_actions_inondation_identifiees` | Actions de prévention des inondations identifiées pour NCPA | nb | fiche |
| ADAP1.2 | `int_actions_inondation_realisees` | Actions de prévention des inondations mises en œuvre par NCPA | nb | fiche |
| ADAP1.3 | `int_postes_securises` | Postes électriques inondables sécurisés | nb | fiche |
| ADAP2.2 | `int_step_reutilisation` | Stations d'épuration dont l'eau est réutilisée pour l'arrosage | nb | fiche |
| ADAP2.2 | `int_eau_economisee_m3` | Eau potable économisée par la réutilisation des eaux usées traitées | m³ | fiche |
| ADAP2.3 | `int_cuves_vendues` | Cuves de récupération d'eau de pluie vendues | nb | fiche |
| ADAP2.3 | `int_habitants_informes_eau_pluie` | Habitants informés sur les récupérateurs d'eau de pluie | nb | p92 |
| ADAP3.1 | `int_haies_plantees_m` | Haies plantées par NCPA | m | fiche+p92 · par commune |
| ADAP3.1 | `int_arbres_plantes` | Arbres plantés par NCPA | nb | fiche · par commune |
| ADAP3.1 | `int_surfaces_plantees_ha` | Surfaces plantées par NCPA | ha | p92 · par commune |
| ADAP4.1 | `int_acteurs_apicoles` | Acteurs impliqués dans le schéma apicole | nb | fiche |
| ADAP4.1 | `int_ruches` | Ruches installées | nb | fiche |
| ADAP4.2 | `int_actions_agriculteurs` | Actions de pratiques vertueuses menées par les agriculteurs | nb | fiche |
| ADAP4.2 | `int_prairies_melliferes_ha` | Prairies mellifères | ha | fiche |
| ADAP4.4 | `int_mares_recensees` | Mares recensées | nb | fiche |
| ADAP4.4 | `int_mares_restaurees` | Mares restaurées | nb | fiche |
| DYN1.1 | `int_agents_ecogestes` | Agents sensibilisés aux écogestes | nb | fiche |
| DYN1.1 | `int_conso_elec_collectivites_mwh` | Consommation d'électricité des bâtiments des collectivités | MWh | fiche |
| DYN1.2 | `int_enfants_ecoles` | Enfants sensibilisés dans les écoles | nb | fiche |
| DYN1.2 | `int_classes` | Classes participantes | nb | fiche |
| DYN1.3 | `int_enfants_loisirs` | Enfants sensibilisés dans les centres de loisirs | nb | fiche |
| DYN1.3 | `int_centres_loisirs` | Centres de loisirs participants | nb | fiche |
| DYN2.1 | `int_actions_com_pcaet` | Actions de communication sur le PCAET | nb | fiche |
| DYN2.2 | `int_partenaires_pcaet` | Partenaires engagés dans le PCAET | nb | fiche |

## Écartés

| Action | Indicateur de la fiche | Raison |
|---|---|---|
| HAB1.1 | Performance énergétique des habitations rénovées | pas un chiffre de suivi : la part de DPE F-G (`part_dpe_fg`, ADEME) en donne l'évolution |
| HAB1.2 / HAB1.3 | Chèques énergie demandés, attribués | en double dans les deux fiches : un seul indicateur, rattaché à HAB1.3 |
| HAB2.3 | Logements rénovés | en double avec HAB2.2 (logements sociaux rénovés) |
| MOB2.3 | Km de pistes cyclables aménagés | couvert par `km_cyclable_piste` (Geovelo, série ouverte) |
| MOB3.4 | Stations hydrogène à proximité | fusionné avec MOB3.5 (« sur ou à proximité du territoire ») |
| TPUB1.1 | Nombre d'audits | en double avec TPUB1.2 |
| RES2.1 | Communes présentes à la réunion d'information | ponctuel : commentaire de l'avancement |
| DE1.1 | Tonnages de déchets verts et boues ; intrants (p. 92) | regroupés : déchets verts et boues séparés, l'indicateur p. 92 « intrants » renvoie aux deux |
| DE1.3 | Volume des ordures ménagères | en double avec DE1.2 (`int_om_t`) |
| DE3.1 | Tonnages valorisés « en unités » | une seule unité retenue : la tonne |
| ENR1.4 | Nombre de chaufferies réalisées (hors public) | couvert par `nb_chaufferies_bois` (ORECAN) ; seules les chaufferies publiques sont demandées |
| ENR1.5 | Chaufferies bois dans les bâtiments privés | couvert par `nb_chaufferies_bois` (ORECAN) |
| ENR2.1 | Installations solaires réalisées | couvert par le registre ODRÉ (`puissance_pv_kw`) |
| ENR3.1 | Éoliennes et puissance potentielles | résultats d'une étude ponctuelle : commentaire de l'avancement |
| DYN2.2 | Actions du PCAET réalisées | calculé à partir de l'onglet « Avancement » |
| TPUB2.1, RES3.3 | « ➢ Les réseaux publics », « ➢ La gestion des déchets » | titres de chapitre lus par erreur dans les fiches |

## Renvoyés vers l'onglet « Avancement »

Réponses oui/non ou étapes : elles se disent dans le statut et le commentaire de l'action, pas dans un chiffre.

HAB3.3 (étude), MOB1.2 (adhésion), MOB2.1 (diagnostic), MOB3.1 (enquête), RES1.1 (programme de travaux), RES1.2 (étude),
RES1.3 (plan pluriannuel), RES2.2 (action réalisée), RES3.1 (étude), DE1.1 (caractérisation), DE1.3 (caractérisation),
DE2.1 (projet en place), DE3.2 (étude), DE4.4 (caractérisation), DE4.5 (expérimentation), ECO3.3 (actions oui/non),
ENR3.1 (étude), ADAP1.2 (étude), ADAP1.3 (poste de Dives sécurisé), ADAP2.2 (étude), ADAP2.4 (étude, installation),
ADAP3.2 (action réalisée), ADAP4.1 (opportunité, schéma), ADAP4.5 (actions mises en œuvre), AGRI1.1 (action réalisée).
