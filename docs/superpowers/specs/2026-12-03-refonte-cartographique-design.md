# Chantier 1 — Refonte cartographique et graphique

*Conception validée le 3 décembre 2026. Premier des trois chantiers de la suite de la v0 ;
viendront ensuite les sols (OCS GE) puis l'eau et le littoral.*

## Intention

L'observatoire sert d'abord aux **agents et techniciens de NCPA** (données denses, filtres, exports), puis aux
**élus** : la synthèse doit pouvoir leur être montrée plus tard sans refonte. Le chantier rend le site plus visuel
et lui applique une **sémiologie cartographique stricte** :

- valeur **absolue** (effectif, volume, stock) → **symbole proportionnel** (cercle) ;
- valeur **relative** (part, ratio, densité, classe) → **figuré de surface** (aplat) ;
- dans le module carte, **la carte occupe le plus de place possible à l'écran**.

Il s'applique aux 30 indicateurs actuels et fixe les règles dont hériteront ceux des chantiers suivants.

## Objectifs

1. Chaque indicateur est cartographié selon sa nature : 20 indicateurs sur 30 passent des aplats aux cercles (17 en `somme`, 2 en `distinct`, plus `nb_risques`).
2. La page carte est plein écran (mise en page « C ») et permet de **superposer un indicateur en aplats et un
   indicateur en cercles**.
3. Les aplats sont découpés selon une méthode déclarée par indicateur (seuils naturels par défaut, seuils de
   référence quand un objectif existe), avec une classe « 0 » distincte de « donnée absente ».
4. Cinq graphiques nouveaux ou refaits (synthèse, fiche commune, indicateurs).
5. Les consommations d'énergie par secteur et la consommation d'ENAF par destination sont stockées en séries annuelles.

## Hors champ

- Nouvelles sources (OCS GE, eau, littoral : chantiers 2 et 3), émissions de GES.
- Version élus dédiée (phase 4 de la feuille de route).
- Cartes bivariées en couleur, animation temporelle, comparaison Calvados / Normandie.

## À éviter absolument

- Un stock (population, MWh, hectares, nombre d'ICPE…) en aplats, ou une part en cercles.
- Une carte plus petite qu'aujourd'hui, à quelque largeur d'écran que ce soit.
- Une bibliothèque JavaScript supplémentaire : le site reste **un fichier HTML autonome**, MapLibre seule bibliothèque.
- Casser les adresses existantes (`#carte?ind=…`, liens des tuiles de la synthèse, des actions PCAET).
- Confondre 0 et absence : une commune sans donnée ne doit jamais ressembler à une commune à 0.

## Contraintes

- Fichier unique `dist/index.html` assemblé par `build_site.py` ; seuls les fonds de carte demandent internet.
- Format long sans exception (`indicateurs.csv`), codes INSEE actuels, statut `partiel` conservé.
- Les contrôles bloquants de `check_data.py` et les tests Node (`tests/site.test.cjs`) doivent passer, et sont étendus.
- Interface en français, charte existante (rouge NCPA, verts, `--maree`), police Calibri / Carlito.

## Approches envisagées

| | Approche | Pour | Contre |
|---|---|---|---|
| **A — retenue** | Étendre le module SVG maison (`02-graphiques.js`) | Aucune dépendance, fichier léger, style homogène, impression propre | Chaque type de graphique est à coder |
| B | Observable Plot + D3 (~300 Ko) | Beaucoup de types prêts | Style à harmoniser, infobulles et accessibilité à reprendre, dépendance à maintenir |
| C | Apache ECharts (~1 Mo) | Interactions riches, export intégré | Poids doublé, rendu générique, impression moins nette |

Choix de l'utilisateur : **A**, parce que les graphiques retenus sont simples et que le site repose déjà sur ce
principe. Pour la carte, une seule voie sensée : garder MapLibre et ajouter une couche de cercles.

## Décisions

### 1. Mode de représentation (décidé par l'utilisateur, application : mon choix)

Nouvelle colonne `representation` dans `indicateurs_def.csv`, valeurs `cercles` ou `aplats` :

- `agregation` = `somme` ou `distinct` → `cercles` (contrôle bloquant dans `check_data.py`) ;
- `union`, `ratio` → `aplats` ;
- `max` : `radon` (classe 1 à 3) → `aplats` ; `nb_risques` (comptage) → `cercles`.

`population` et `superficie_ha` passent en cercles comme les autres absolus.

### 2. Découpage des aplats (décidé par l'utilisateur)

Nouvelles colonnes dans `indicateurs_def.csv` :

- `decoupage` : `jenks` (défaut), `quantiles` ou `seuils` ;
- `seuils` : bornes séparées par `|`, obligatoires si `decoupage` = `seuils` ;
- `palette` : `sequentielle` (défaut, verts actuels `SEQ`) ou `divergente`.

Règles :

- 5 classes au plus ; moins si les valeurs distinctes sont moins nombreuses (règle actuelle conservée).
- **Classe « 0 » à part** quand au moins une commune vaut exactement 0 : les classes sont calculées sur les valeurs
  non nulles. *Mon choix :* 0 = blanc cassé uni ; donnée absente = **hachures grises** (motif ajouté à MapLibre
  par `addImage`, repris dans la légende). La mini-carte de la fiche commune reste une carte de situation, sans valeurs.
- `rythme_enaf_vs_ref` : `seuils` = `25|50|100|200`, palette divergente (vert ≤ 50 % = dans la trajectoire ZAN,
  rouge > 100 % = accélère), libellés de classes explicites dans la légende. Les autres indicateurs restent en `jenks`
  tant qu'aucune cible du cahier 2 n'est saisie.
- **Sélecteur « Découpage »** dans le panneau de la carte : *par défaut · seuils naturels · quantiles · seuils de
  référence* (ce dernier seulement si l'indicateur en a). Mémorisé dans l'adresse.

### 3. Cercles proportionnels (mon choix, validé sur maquette)

- Position : **point intérieur** de chaque commune (pôle d'inaccessibilité, `shapely.ops.polylabel`, tolérance ≈ 10 m
  en Lambert 93), calculé dans `build_site.py` et embarqué avec les contours (`GEO_CENTRES`). Jamais le centroïde,
  qui peut tomber hors d'une commune concave ou littorale.
- **Surface proportionnelle à la valeur** : `r = Rmax · √(v / vmax)`, `vmax` = maximum communal **sur toutes les
  années** de l'indicateur, pour que l'évolution se lise d'une année à l'autre.
- Taille **fixe à l'écran** (ne grossit pas au zoom) : la légende reste juste à tout niveau de zoom. `Rmax` ≈ 30 px,
  ajusté pour que la plus grande commune ne recouvre pas la moitié du territoire.
- Couleur unique `--maree` (#2A6F7F), opacité 0,55, contour blanc ; grands cercles dessous, petits dessus.
- Valeur 0 : pas de cercle ; absence : pas de cercle, compte des communes sans donnée dans la légende.
- Légende : trois cercles emboîtés, valeurs arrondies (maximum, moitié, dixième environ) ; total NCPA à côté.
- Valeur `partiel` : signalée dans le tiroir et l'infobulle (« * partiel, secret statistique »), pas sur le cercle.

### 4. Page carte : mise en page « C » (décidé par l'utilisateur)

- Sur la page carte, le titre de page disparaît et la carte occupe **toute la hauteur et la largeur sous l'en-tête**
  (onglets conservés). Les boutons d'export passent dans le panneau.
- **Panneau flottant en haut à gauche, repliable** (état mémorisé dans l'adresse), contenant :
  - *Aplats* : thème, indicateur (liste limitée aux indicateurs `aplats`, plus « aucun »), année, découpage ;
  - *Cercles* : thème, indicateur (liste limitée aux indicateurs `cercles`, plus « aucun »), année ;
  - fond de carte, couches (zonages, ICPE), note de lecture repliable, exports.
  Le choix des listes impose la sémiologie : impossible de mettre un stock en aplats.
- **Par défaut** : aplats = `part_znieff1`, cercles = aucun (comme aujourd'hui, carte lisible d'emblée).
- **Légende flottante** en bas, à droite du panneau : bloc cercles au-dessus du bloc aplats, valeur NCPA de chacun.
- **Tiroir d'analyse à droite**, ouvert au clic sur une commune (remplace l'infobulle actuelle) :
  nom, puis pour chaque indicateur affiché valeur, rang sur 38, statut ; classement en sucettes centré sur la commune ;
  courbe d'évolution si l'indicateur a une série ; zonages et ICPE situés sous le clic ; lien vers la fiche commune.
  Fermeture par ✕ ou Échap. Commune sélectionnée surlignée et mémorisée dans l'adresse.
- **Adresse** : `#carte?aplats=…&an_a=…&cercles=…&an_c=…&decoupage=…&fond=…&couches=…&com=…&panneau=replie`.
  Compatibilité : `ind=X` est rangé dans l'emplacement correspondant à la représentation de X ; `annee=` suit ;
  *mon choix :* l'autre emplacement est mis à « aucun », pour que le lien montre exactement l'indicateur demandé
  (une tuile « ICPE » n'ouvre pas des cercles d'ICPE sur des aplats de ZNIEFF). Avec cercles seuls, les communes
  gardent un fond neutre uni.
- Écrans étroits (< 1000 px) : panneau replié par défaut, tiroir en volet bas.
- **Exports** (mon choix) : PNG composé de la carte, d'un titre, des deux légendes et de la source ;
  GeoJSON avec les valeurs des deux indicateurs affichés.

### 5. Graphiques (retenus par l'utilisateur)

Tous en SVG dans `02-graphiques.js`, infobulle au survol, valeurs `partiel` signalées.

1. **Synthèse — énergie** : consommation d'électricité et de gaz de NCPA, 2011–2025, en barres empilées
   **par secteur** ; bascule « par énergie » (électricité / gaz).
2. **Synthèse — tuiles** : chaque tuile dont l'indicateur a une série gagne une courbe d'évolution et la variation
   depuis le début de la série.
3. **Synthèse — biodiversité** : part du territoire NCPA sous chaque zonage, barres sur 100 %.
4. **Synthèse — ENAF** : l'histogramme actuel devient des barres empilées **par destination**, repères ZAN conservés.
5. **Fiche commune — profil parmi les 38** : une ligne par indicateur `aplats`, la commune en rouge dans le nuage des
   37 autres, NCPA en trait. Le tableau reste dessous (jauge « Position » supprimée, redondante). La fiche ajoute les
   séries de la commune (énergie par secteur, ENAF par destination) en barres empilées.
6. **Indicateurs — classement en sucettes** avec la médiane (ou NCPA pour les parts), à la place des barres pleines ;
   même composant dans le tiroir de la carte. L'évolution NCPA passe en barres empilées quand l'indicateur a un détail.

### 6. Nouvelles séries (décidé par l'utilisateur, découpage : mon choix)

Nouvelle colonne `parent` dans `indicateurs_def.csv` : un indicateur de détail déclare l'indicateur qu'il décompose.
`check_data.py` contrôle que la somme des détails égale le parent, par commune et par année (tolérance actuelle).

- **Énergie (Agence ORE, `04_energie_ore.py`)** : nouveau parent `conso_elec_gaz_mwh` (électricité + gaz, 2011–2025)
  et cinq détails `conso_residentiel_mwh`, `conso_tertiaire_mwh`, `conso_industrie_mwh`, `conso_agriculture_mwh`,
  `conso_non_affecte_mwh` (électricité + gaz, code `INCONNU` de l'ORE). Statut `partiel` dès qu'une maille est
  secrétisée. `conso_elec_mwh` et `conso_gaz_mwh` sont conservés (bascule « par énergie »).
- **ENAF (Cerema, `05_conso_espaces_cerema.py`)** : cinq détails annuels de `conso_enaf_ha`, 2011–2024 :
  `conso_enaf_an_habitat_ha`, `…_activite_ha`, `…_mixte_ha`, `…_infra_ha` (routes + voies ferrées),
  `…_inconnu_ha`. Les cumuls actuels `conso_enaf_habitat_ha` et `conso_enaf_activite_ha` sont conservés.
- Tous en `somme`, donc en cercles. Dans les listes et le tableau des indicateurs, les détails sont rangés sous leur
  parent (repliés par défaut dans le tableau).

### 7. Contrôles et tests

- `check_data.py` : cohérence `representation` / `agregation`, `seuils` présents et croissants si requis,
  somme des détails = parent.
- `tests/site.test.cjs` : seuils naturels (bornes croissantes, classe 0 isolée), seuils de référence, rayon en racine
  carrée et `vmax` toutes années, compatibilité de l'adresse `ind=`, rendu sans erreur des six pages remaniées et du tiroir.
- Vérification visuelle dans le navigateur (aperçu `observatoire-env`) avant de déclarer terminé.
- README et ROADMAP mis à jour.

## Laissé au constructeur

- Tailles exactes (Rmax, largeur du panneau et du tiroir), animations d'ouverture.
- Palette catégorielle des 5 secteurs et des 5 destinations : à construire et valider avec le skill `dataviz`,
  cohérente avec la charte.
- Implémentation de Jenks (algorithme classique, 38 valeurs : coût négligeable).
- Ordre des modules JS et découpage en fichiers.
