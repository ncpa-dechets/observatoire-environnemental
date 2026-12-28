# Base de données consolidée — conception

28 décembre 2026. Statut : validé par le responsable de l’observatoire le 28 décembre 2026.

## Intention

Les 35 scripts de collecte alimentent aujourd'hui un site. Le responsable veut disposer **à la fois** du site **et**
d'une base de données consolidée, alimentée automatiquement par ces mêmes scripts, « avec des données en dur » : une
base à soi, qui reste disponible et exploitable même si une source change ou disparaît, lisible en SQLite et
intégrable dans PostgreSQL. Elle contient aussi les données accessoires qui fondent l'observatoire (communes,
contours, thèmes, sources, définitions, PCAET).

### Objectifs

- Un fichier unique, `observatoire_ncpa.gpkg` : un GeoPackage, donc une base SQLite, avec les géométries. Il s'ouvre
  dans QGIS, dans un outil SQLite, en Python ou en R.
- Le consolidé (valeurs, référentiels, couches) et le **détail utile** des sources qui en ont un.
- Une version datée, conservée après chaque collecte mensuelle qui change quelque chose.
- Un chargement dans PostgreSQL/PostGIS en une commande, clés et contraintes comprises.

### Non-objectifs

- Le site ne change pas : il continue de se construire depuis `data/processed`, pas depuis la base.
- Pas de serveur PostgreSQL à héberger ou à administrer dans ce projet : seulement de quoi en alimenter un.
- Pas d'archive intégrale des téléchargements bruts (≈ 1 Go par collecte complète).
- Pas de table de suivi des révisions : les anciennes valeurs se retrouvent dans les versions datées.
- Pas de détail pour les sources reçues déjà agrégées (INSEE, ORECAN, ALDO, GBIF…).

### Anti-objectifs (échecs même si « ça marche »)

- Une donnée interne non validée, ou un nom d'agent, se retrouve dans la base.
- Une panne de source fait disparaître son détail de la version suivante.
- La base et le site donnent deux valeurs différentes pour un même indicateur.
- La construction de la base empêche la mise à jour des données ou la publication du site.
- Le dépôt Git grossit à chaque collecte à cause d'un fichier binaire.

## État actuel

- Tous les scripts écrivent leurs valeurs par `ecrire_indicateurs()` (`scripts/commun.py`) dans
  `data/processed/indicateurs.csv` : 58 133 lignes, clé commune × indicateur × année sans doublon, dont 11 482 sans
  valeur (surtout des communes sans station de mesure de l'eau : absence ≠ zéro).
- Référentiels dans `data/config/*.csv`, contours dans `data/sources/communes.geojson`, 27 couches GeoJSON simplifiées
  pour le web dans `data/processed/couches/`.
- Le détail est téléchargé dans `data/raw/` ou gardé en mémoire, puis perdu : `data/raw/` est ignoré par Git et la
  machine de GitHub est effacée après chaque collecte.
- `sorties/observatoire.gpkg` existe pour QGIS, écrit par trois scripts (02, 28, 30) ; partiel, local, non conservé.
- `maj.py` est le point d'entrée unique ; il remet `data/processed` en l'état quand un script échoue.

## Contraintes

- Le dépôt est destiné à être public : la base publiée l'est aussi.
- Séparateur `;`, codes INSEE actuels seulement, calculs en Lambert 93 (EPSG:2154).
- Délai du job mensuel : 60 minutes.
- Python et bibliothèques déjà présentes (`pandas`, `geopandas`, `pyogrio`, `sqlite3`). La version installée de
  `pyogrio` n'a pas le pilote PostgreSQL ; `ogr2ogr`, fourni avec QGIS, l'a.
- Licences différentes selon les sources : ODbL pour Geovelo et Atmo Normandie, « à préciser » pour ORECAN, CC BY-NC
  possible pour une partie de GBIF (comptages seulement).

## Approches

| | Approche | Pour | Contre |
|---|---|---|---|
| **1 (retenue)** | Base assemblée après chaque collecte à partir des sorties des scripts, versions datées sur GitHub | Site intact ; suivi ligne à ligne conservé dans Git ; base toujours reconstructible | La base se consulte, ne se modifie pas à la main |
| 2 | Base au centre, écrite par les scripts, site tiré de la base | Un seul lieu de vérité | Écriture, contrôles et site à refaire ; fichier binaire sans suivi des changements |
| 3 | PostgreSQL alimenté directement | Plusieurs utilisateurs connectés | Serveur à héberger, sauvegarder et ouvrir à GitHub ; collecte dépendante de lui |

Le responsable a choisi le contenu « consolidé et détail utile », puis l'approche **1**. Elle laisse la 3 ouverte.

## Conception

### 1. Circuit

```
scripts de collecte ──► data/processed (valeurs, couches)  ──► site (inchangé)
        │                          │
        └──► data/detail ──────────┴──► base.py construire ──► verifier ──► version datée (GitHub)
                  ▲                                                               │
                  └────────────── base.py reprendre (début de collecte) ◄─────────┘
```

`data/detail/` est ignoré par Git. Un nouveau script, `scripts/base.py`, a trois commandes :

- `reprendre` : télécharge la dernière version publiée et remet ses tables de détail dans `data/detail/` ;
- `construire` : assemble `sorties/observatoire_ncpa.gpkg`, entièrement refait à chaque fois ;
- `verifier` : contrôles bloquants (voir 6).

### 2. Tables du consolidé

Noms en français, minuscules, sans accent. Une valeur absente est `NULL`, jamais une chaîne vide.

| Table | Contenu | Clé |
|---|---|---|
| `communes` | 38 communes, contour plein IGN (Lambert 93), superficie, EPCI | `code_insee` |
| `territoires` | les 38 communes et NCPA, sans géométrie ; cible des valeurs | `code_territoire` |
| `themes`, `sources` | référentiels ; `sources` porte producteur, adresse, **licence** | `id`, `code_source` |
| `indicateurs` | les 435 définitions (`indicateurs_def.csv`) | `id` |
| `valeurs` | les valeurs : territoire, indicateur, année (entier), valeur (réel), statut, date de collecte | territoire × indicateur × année |
| `collectes` | journal des sources : millésime, date, remarque | `code_source` |
| `pcaet_actions`, `pcaet_fiches`, `pcaet_avancement` | actions, fiches du cahier 4, avancement validé | `code` |
| `pcaet_cibles`, `pcaet_etat_initial`, `pcaet_indicateurs_p92` | objectifs et repères | numéro de ligne |
| `pcaet_actions_indicateurs` | lien action ↔ indicateur, tiré de la liste séparée par des barres verticales | action × indicateur |
| `couche_<nom>` | les 27 couches web, remises en Lambert 93 | numéro |
| `dictionnaire` | description de chaque table et de chaque colonne | table × colonne |
| `version` | date, commit, version du schéma, empreinte du contenu | — |

- `valeurs` ne répète ni libellé, ni unité, ni thème : ils sont dans `indicateurs`. Une vue `v_valeurs` redonne le
  tableau à plat, avec commune, libellé, unité, thème, producteur et licence.
- Les autres listes séparées par des barres verticales restent en texte, documentées dans `dictionnaire`.
- Les couches web sont **simplifiées et découpées** à NCPA + 1 km : `dictionnaire` le dit, pour qu'on n'y calcule pas
  de surface. Leurs propriétés de type liste (`irep`, `rge`) sont stockées en texte JSON.

### 3. Tables de détail

Déclarées dans `scripts/base_schema.py` (colonnes, source, clé, type de géométrie), décrites dans
`dictionnaire_base.csv` et écrites par `ecrire_detail()`, dans `scripts/detail.py` (choix validés avec le plan du lot 2a,
au lieu d'un `tables_detail.csv` et de `commun.py`), qui refuse une table non déclarée, une clé en double ou un code
hors des 38 communes. Un fichier par table, écrit à côté puis renommé.

Chaque ligne porte `code_insee` (code actuel), `code_source` et `date_collecte`. Un objet à cheval sur plusieurs
communes (haie, parcelle, habitat) est découpé à la limite communale, comme le font déjà les calculs : il garde son
identifiant d'origine et reçoit sa longueur ou sa surface dans la commune. Les sommes retombent ainsi sur les
indicateurs publiés.

| Étape | Table | Script | Contenu |
|---|---|---|---|
| a. Habitat | `detail_dpe` | 14 | numéro, date, étiquettes énergie et GES, type, période de construction, surface, consommation, énergie de chauffage, position ; **sans adresse** |
| | `detail_batiments_logements` | 25 | identifiant BD TOPO, nombre de logements, point intérieur, en zone de bruit ou non |
| b. Eau | `detail_stations_eau`, `detail_analyses_eau` | 20 | stations ; analyses de nitrates, phosphore, chlorures, conductivité, sodium, avec un indicateur « retenue dans le calcul » |
| | `detail_prelevements_eau` | 11 | volume par ouvrage, usage et année |
| | `detail_controles_eau_potable` | 11 | conformité de chaque prélèvement (pas les valeurs mesurées) |
| c. Nature | `detail_haies`, `detail_habitats`, `detail_zones_humides` | 12, 30, 07 | géométries non simplifiées, type, longueur ou surface |
| d. Agriculture | `detail_parcelles_pac` | 17 | groupe de cultures et surface, une série par campagne depuis 2015 |
| e. Risques et entreprises | `detail_catnat`, `detail_icpe` | 03 | arrêtés et dates ; installations classées |
| | `detail_irep_emissions`, `detail_irep_dechets` | 35 | déclarations par établissement et par année |
| | `detail_rge` | 22 | établissement, domaine, dates de validité |

- **État présent ou historique** : une table de détail contient l'état de la dernière collecte (avec toutes les années
  que la source fournit). Les états antérieurs sont dans les versions datées.
- Le script 14 demande aujourd'hui à l'ADEME des totaux déjà calculés ; il lira les diagnostics un par un et en tirera
  ses deux indicateurs. Le script 28 garde sa propre lecture.
- CASIAS, cavités et mouvements de terrain ne sont lus qu'en nombre : ils restent hors du détail.
- Quand l'étape c est faite, les couches QGIS des scripts 02, 28 et 30 passent aussi par `ecrire_detail()`, et l'ancien
  `sorties/observatoire.gpkg` disparaît.

### 4. Panne, retard et poste local

- **Panne d'un script** : `maj.py` remet aussi en l'état les tables de détail de ce script.
- **Détail en retard** : sur GitHub, une source dont le détail manque ou est plus ancien que sa ligne du journal est
  « à faire », même si son échéance n'est pas atteinte. C'est ce qui remplit une nouvelle table la première fois, et
  ce qui rattrape une collecte faite depuis la console d'un poste (elle envoie les valeurs, pas le détail).
- **Reprise impossible** alors qu'une version existe : la collecte et le site continuent, mais aucune base n'est
  publiée ce jour-là, et le job finit en échec pour prévenir. Absence de toute version (première fois) : on continue.
- **Sur un poste** : `python scripts/base.py reprendre` (sans `gh` : `--fichier <archive téléchargée>`) puis `construire`. Une table de détail absente est signalée,
  sans bloquer.
- **Sur GitHub**, une table absente bloque la publication si la version précédente la contenait (elle aurait été perdue
  en route). Une table nouvelle dont la première collecte a échoué ne bloque rien : `version` la note « en attente ».

### 5. Versions publiées

Dans `maj-donnees.yml`, après l'enregistrement des données et avant le signalement des sources en échec : construire,
vérifier, publier une version GitHub (« release ») `base-AAAA-MM-JJ` avec le fichier `observatoire_ncpa.gpkg.zip` et
quelques lignes de description (sources mises à jour, nombre de lignes par table, licences).

- Rien n'est publié si l'empreinte du contenu, dates de collecte exclues, est celle de la version précédente.
- Deuxième version le même jour : suffixe `-2`.
- Toutes les versions sont conservées. Le README donne le lien stable vers la dernière.
- Une erreur dans ces étapes ne touche ni les données déjà enregistrées, ni la publication du site.

### 6. Contrôles bloquants

- `valeurs` a autant de lignes que `indicateurs.csv`, avec les mêmes valeurs et les mêmes absences.
- 38 communes, 39 territoires ; toute valeur renvoie à un territoire, un indicateur et une source connus.
- Géométries valides, en Lambert 93 ; chaque table et chaque colonne est décrite dans `dictionnaire`.
- **Recalcul** : pour chaque table de détail, au moins un indicateur publié est recalculé depuis la base et comparé
  (nombre de DPE, kilomètres de haies, volumes prélevés, surface PAC…), à l'arrondi publié près.
- Aucune ligne interne autre que celles déjà publiées dans `data/processed`. `base.py` ne lit jamais
  `data/sources/internes/`.

### 7. PostgreSQL

`scripts/vers_postgres.py` charge le GeoPackage dans un schéma `observatoire`, puis ajoute clés primaires, clés
étrangères, index et la vue `v_valeurs`. Il trouve `ogr2ogr` dans le PATH ou dans QGIS.

- Connexion par les variables habituelles de PostgreSQL ou un fichier de service ; jamais de mot de passe dans une
  commande, un fichier du dépôt ou un journal.
- `--sql fichier.sql` produit un fichier SQL à transmettre à un service informatique, sans connexion.
- Un rechargement remplace tout le schéma. Si des objets extérieurs en dépendent, il s'arrête avec un message clair.

## Découpage

1. **Lot 1, la base consolidée** : `base.py`, tables du consolidé, contrôles, versions datées, PostgreSQL, README.
   Utilisable seul.
2. **Lot 2, le détail** : `ecrire_detail()`, reprise et retard, puis les étapes a à e, une par une. Chacune est livrée
   avec son contrôle de recalcul et la mesure du poids ajouté.

Le poids total n'est pas encore mesuré (géométries des haies et 11 campagnes de parcelles surtout). Au-delà de 200 Mo
compressés, on s'arrête et on décide avec le responsable.

## Tests

- `tests/test_base.py`, sans réseau : construction depuis `data/processed`, clés, valeurs absentes, contenu identique
  à `indicateurs.csv`, empreinte stable entre deux constructions, base refusée si une valeur est altérée.
- `ecrire_detail()` : table non déclarée, clé en double, commune inconnue, écriture interrompue.
- `maj.py` : remise en état du détail après échec, source en retard, reprise impossible.
- PostgreSQL : chargement réel dans un PostGIS jetable sous Docker, deux fois de suite.
- À la main : ouverture dans QGIS, jointure `communes` × `v_valeurs`.

## Choix faits sans décision explicite du responsable (à vérifier)

- **Base publique**, comme le dépôt, téléchargeable par tous.
- **DPE** : position conservée, adresse retirée. Ces diagnostics sont déjà publics à l'ADEME, mais une position précise
  désigne souvent un logement.
- **ORECAN** : ses valeurs entrent dans la base comme elles sont déjà sur le site et dans le dépôt, licence « à
  préciser » affichée. Une demande à ORECAN sur ses conditions de diffusion est conseillée ; elle ne bloque pas.
- **Licences** : pas de licence unique pour la base. Chaque valeur renvoie à la licence de sa source, et la description
  de chaque version signale celles qui diffèrent de la Licence Ouverte (ODbL en particulier).
- Toutes les versions sont conservées, sans limite de durée.
- Ordre des étapes du détail : habitat, eau, nature, agriculture, risques et entreprises.
- Seuil d'alerte de 200 Mo.

## Laissé au développeur

- Organisation interne de `base.py`, calcul de l'empreinte, enregistrement de `v_valeurs` pour que QGIS l'affiche.
- Types et noms exacts des colonnes de détail, d'après les champs réellement fournis par chaque source.
- Moyen d'exécuter les contraintes SQL dans PostgreSQL.

## Interface pour les agents (ajout du 28/12/2026, demandé par l'utilisateur)

- **Site** : page `#donnees`, hors du menu, liée en bas de page. Elle lit la dernière version sur l'API publique de GitHub à
  son ouverture ; sans réponse, les liens stables restent. Le site n'est toujours pas construit à partir de la base.
- **Classeurs Excel** : joints à chaque version. Une version sans eux est republiée, même à contenu égal.
- **Console** : bloc « Base de données ». Il lance les mêmes commandes que le terminal et ne publie jamais.
- **Projet QGIS** : `observatoire_ncpa.qgz` dans l'archive de la base. Écrit en XML par `projet_qgis.py` à partir de la base,
  pour que les années et les classes suivent les données ; les indicateurs sont des filtres SQL, sans table ajoutée.
