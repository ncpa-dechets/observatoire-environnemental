# Feuille de route

D'après le plan de démarrage v2 (3 décembre 2026). Chaque phase est utilisable seule.

## Phase 0 — Décembre 2026 : cadrage

- [ ] Récupérer les cahiers 1 (diagnostic) et 2 (stratégie), la version approuvée du PCAET et le bilan à 3 ans (2025)
- [ ] Note de cadrage (objectifs, public, porteur) à faire valider
- [ ] Contacter le SDEC ENERGIE et le SYVEDAC pour les données de suivi
- [x] Table des actions du PCAET (`data/config/pcaet_actions.csv`, 37 actions reliées à une donnée) et référentiel des 38 communes
- [ ] Reconstruire la table complète des actions (doublon ADAP2.2, DE1.1 cité mais absent, MOB1.1–1.2, ENR1.3, RES3.2 manquants)
- [ ] Inventorier les scripts existants réutilisables (mobilité, eau, urbanisme, déchets)

## Phase 1 — Janvier 2027 : socle et prototype

- [x] Arborescence, format long avec `composante` et `id_action_pcaet`, journal des sources, contrôles bloquants
- [x] Zonages INPN, risques Géorisques, énergie Agence ORE / ODRÉ, consommation d'espaces Cerema
- [x] Page HTML v0 : synthèse, carte, indicateurs filtrables par composante, fiche commune, suivi PCAET, sources
- [x] GeoPackage local pour QGIS (`sorties/observatoire.gpkg`)
- [x] Refonte cartographique : carte plein écran, aplats et cercles proportionnels superposables, découpages (Jenks, quantiles, seuils), tiroir d'analyse, graphiques de la synthèse, de la fiche et des indicateurs ; énergie par secteur et ENAF par destination
- [x] **Chantier 2** — OCS GE (Calvados, 2020, 2023 + différentiel) : surfaces artificialisées et imperméabilisées, formations herbacées et terres agricoles artificialisées (4 indicateurs de la p. 92)
- [ ] OCS GE × RPG : séparer prairies et cultures (prairies artificialisées, prairies converties en terres agricoles)
- [x] Zones humides et milieux prédisposés (DREAL Normandie), couche sur la carte

## Phase 2 — Février–mars 2027 : élargissement

- [x] **Chantier 3** — Eau : prélèvements (BNPE), eau du robinet (Hub'Eau), sécheresse (VigiEau depuis 2010), baignade (TACCT)
- [ ] Eau, suite : qualité des cours d'eau et des nappes (Hub'Eau), pesticides et nitrates dans l'eau distribuée
- [ ] **Chantier 3** — Littoral : indicateur national de l'érosion côtière (mise à jour 2026)
- [ ] Climat : DRIAS / TRACC ; air : Atmo Normandie, ORECAN
- [x] Mobilité : bornes de recharge (IRVE, MOB3.1), lieux de covoiturage (BNLC, MOB1.4)
- [x] Mobilité : aménagements cyclables (Geovelo, MOB2.1–2.2), domicile-travail INSEE (MOB1.3)
- [ ] Mobilité, suite : GTFS (MOB4.3), stationnements vélo
- [x] Haies (Dispositif de suivi des bocages, ENR1.2), affichées en images sur la carte
- [ ] RGE (HAB3.2)
- [ ] Indicateurs NCPA : picanes (RGE ALTI × RPG × OCS GE), marais de la Dives (périmètre de la charte), postes électriques inondables
- [ ] Gabarit Excel d'import des données internes (17 indicateurs de la p. 92), hors dépôt public tant que non validées
- [ ] Volet déchets, dont le déploiement des PAV (reprendre observatoire-epci / SINOE)

## Phase 3 — Avril 2027 : suivi du PCAET et exports

- [ ] Statuts d'avancement, cibles du cahier 2, état de départ du cahier 1 dans `pcaet_actions.csv`
- [ ] Indicateurs face aux cibles, avancement par axe
- [ ] Comparaison Calvados / Normandie quand la source le permet
- [ ] Export XLSX ; atlas QGIS branché sur le GeoPackage

## Phase 4 — Mai 2027 : automatisation et transmission

- [ ] Publication validée : déclencheurs automatiques des workflows (mensuel le 3)
- [ ] LISEZMOI complété, passation à un collègue
- [ ] Version élus (synthèse) si demandée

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
- **Séparateur `;`** : un point-virgule dans un libellé ou une lecture de `indicateurs_def.csv` décale les colonnes.
