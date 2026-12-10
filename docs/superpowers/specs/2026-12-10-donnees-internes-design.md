# Données internes : classeur de saisie partagé et import — conception

10 décembre 2026. Reprend deux lignes de la feuille de route : « Gabarit Excel d'import des données internes » (phase 2)
et « Statuts d'avancement des actions avec les services (modèle de tableau à remplir) » (phase 3).

## Intention

Une grande partie du suivi du PCAET repose sur des données que seule NCPA détient : 42 actions sur 97 ne peuvent être
suivies qu'avec des données internes (disponibilité `I`), 17 des 25 indicateurs de la page 92 aussi, et les 97 actions
sont au statut « à renseigner ». Le responsable de l'observatoire ne porte pas ces missions : il confie aux chargés de
mission un **classeur unique, partagé en édition collaborative**, qui doit être :

- simple à remplir pour un chargé de mission qui n'a jamais vu l'observatoire ;
- lisible sans ambiguïté par un script, pour mettre à jour le site sans ressaisie.

Rien de ce qui est saisi n'est publié avant **validation** par le responsable de l'observatoire.

### Objectifs

- Un classeur généré à partir du projet, avec deux onglets de saisie : **Avancement** (état des actions) et
  **Chiffres** (valeurs des indicateurs internes).
- Un script de collecte qui lit le classeur rempli, le contrôle, et n'intègre que les lignes validées.
- Le site affiche l'avancement réel des actions et les valeurs internes validées, marquées comme déclaratives.
- Campagnes répétables : régénérer le classeur pour une nouvelle campagne reprend ce qui a déjà été saisi.

### Non-objectifs

- Pas de saisie en ligne branchée en direct sur le site (formulaire, base de données) : le classeur fait l'aller-retour.
- Pas de gestion des droits par personne au-delà de la protection de la colonne « Validé ».
- Pas de remplacement des sources ouvertes : une valeur interne ne remplace jamais une valeur d'une source ouverte.
- Pas de répartition des actions par personne : chacun filtre sa colonne « Service ».

### Anti-objectifs (échecs même si « ça marche »)

- Une donnée non validée, ou le nom d'un agent, se retrouve dans le dépôt Git (public) ou sur le site.
- Le classeur brut (non validé) est versionné.
- Le chargé de mission doit connaître un identifiant technique, un format de date ISO ou le format long pour remplir.
- Le workflow mensuel sur GitHub échoue parce que le classeur n'est pas dans le dépôt.

## Contraintes

- Le dépôt `ncpa-dechets/observatoire-environnemental` est publié sur GitHub Pages : tout fichier versionné est public.
- Les valeurs passent par `ecrire_indicateurs()` (`scripts/commun.py`) : chaque indicateur doit être déclaré dans
  `data/config/indicateurs_def.csv` avec son `code_source`, et `check_data.py` reste bloquant.
- Statuts de valeur autorisés par `check_data.py` : `""`, `partiel`, `provisoire`, `année en cours`,
  `dont non localisées`, `estimée`.
- Le classeur sera ouvert dans Excel en ligne (OneDrive / SharePoint) ou Google Sheets : listes déroulantes, plages
  protégées et volets figés doivent survivre à l'aller-retour `.xlsx`.
- Séparateur `;` dans tous les CSV du projet (piège connu : un `;` dans un libellé décale les colonnes).

## Approches

| | Approche | Pour | Contre |
|---|---|---|---|
| **A (retenue)** | Classeur `.xlsx` généré depuis les fichiers de configuration, mis en partage par le responsable, redéposé en local puis importé par un script de collecte | Outil familier ; pré-remplissage complet ; relecture sûre ; même logique que l'export ORECAN déposé à la main | Aller-retour manuel (télécharger, déposer) |
| B | Formulaire en ligne (Forms) | Saisie guidée | 97 actions question par question ; réponses en vrac, difficiles à relire et valider |
| C | Page web de saisie dédiée | Sur mesure | Comptes supplémentaires pour les collègues, outil de plus à maintenir |

Le responsable a choisi **A**, avec **un seul classeur commun** (plutôt qu'un classeur par personne) partagé en
édition collaborative, et une **validation avant publication**.

## Conception

### 1. Le classeur (généré)

Script `scripts/donnees_internes.py generer` → `sorties/donnees_internes_<AAAA-MM-JJ>.xlsx` (dossier non versionné).
Feuilles, dans l'ordre :

**« Mode d'emploi »** : une page : à quoi sert le classeur, comment filtrer son service, ce qu'il faut remplir (cellules
blanches) et ne pas toucher (cellules grisées), qui contacter. Courte, en français courant.

**« Avancement »** : une ligne par action (97), ordre du cahier 4, volets figés sur l'en-tête et les colonnes d'identité.

| Colonne | Rempli par | Contenu |
|---|---|---|
| Code | généré, grisé | `HAB1.1` |
| Axe | généré, grisé | libellé de l'axe |
| Action | généré, grisé | libellé court |
| Porteur (cahier 4) | généré, grisé | maître d'ouvrage de la fiche |
| Service | chargé de mission | texte libre, filtrable (liste déroulante alimentée par une feuille « Listes », complétable) |
| Avancement | chargé de mission | liste : `Pas commencée` / `En cours` / `Réalisée` / `Abandonnée` / `Reportée` |
| Commentaire | chargé de mission | texte libre : ce qui a été fait, ce qui bloque |
| Mis à jour le | chargé de mission | date (format de cellule date) |
| Renseigné par | chargé de mission | nom ou initiales — **jamais exporté** |
| Validé | responsable seul | liste `oui` / `non`, plage protégée |
| Remarque du valideur | responsable seul | texte libre, plage protégée |

**« Chiffres »** : une ligne par indicateur interne et par année. Le générateur crée une ligne vide par indicateur pour
l'année de la campagne (année N-1) ; le chargé de mission duplique la ligne pour d'autres années ou d'autres communes.

| Colonne | Rempli par | Contenu |
|---|---|---|
| Code action | généré, grisé | action liée (vide pour un indicateur p. 92 sans action) |
| Indicateur | généré, grisé | libellé lisible |
| Unité | généré, grisé | `t`, `km`, `nb`… |
| Identifiant | généré, masqué ou grisé | id de `indicateurs_def.csv` — la clé lue par l'import |
| Service | chargé de mission | comme dans « Avancement » |
| Année | chargé de mission | entier, validation de données 2005–année en cours |
| Commune | chargé de mission | liste : `NCPA (tout le territoire)` + les 38 communes ; défaut NCPA |
| Valeur | chargé de mission | nombre, validation de données « décimal » |
| Estimation ? | chargé de mission | case `oui` → statut `estimée` |
| Source ou fichier d'origine | chargé de mission | texte libre (tableau de bord, facture, rapport…) |
| Renseigné par | chargé de mission | **jamais exporté** |
| Validé | responsable seul | `oui` / `non`, protégé |
| Remarque du valideur | responsable seul | protégé |

**« Listes »** (masquée) : sources des listes déroulantes. **« Méta »** (masquée) : version du gabarit, date de
génération, liste des identifiants attendus — l'import refuse un classeur d'un autre gabarit.

Mise en forme : cellules à remplir en blanc, cellules générées en gris clair, colonnes réservées au valideur en
couleur distincte ; largeurs et retours à la ligne réglés pour lire les libellés sans redimensionner.

**Reprise d'une campagne précédente** : `generer --depuis <classeur rempli>` recopie les lignes saisies (toutes, validées
ou non) dans le nouveau classeur, et ajoute pour chaque indicateur une ligne vide pour la nouvelle année. Sans
`--depuis`, le générateur repart de l'état publié (`avancement_actions.csv` et valeurs `ncpa_interne` de
`indicateurs.csv`), marquées `Validé = oui`.

### 2. Les indicateurs internes (configuration)

Nouvelle source `ncpa_interne` dans `sources.csv` (« NCPA, services — données internes déclaratives, saisies dans le
classeur de suivi et validées »). Les indicateurs internes sont déclarés dans `indicateurs_def.csv` avec ce
`code_source`, comme les autres : thème, composante, `id_action_pcaet`, unité, agrégation (`territoire` pour une
valeur NCPA ; `somme` si les communes sont renseignées), représentation.

Périmètre initial :

- les 17 indicateurs de la page 92 marqués `I` (`pcaet_indicateurs_p92.csv`) : leur colonne `indicateur_lie` reçoit
  l'id créé ;
- les indicateurs de suivi prévus par les fiches du cahier 4 (`pcaet_fiches.csv`, colonne `indicateurs_suivi`, 172
  mentions, 157 distinctes) **pour les actions dont les données ne sont pas ouvertes** (`dispo` ≠ `O`), après tri à
  la main : on écarte ce qu'une source ouverte couvre déjà, on fusionne les doublons, on renvoie vers l'onglet
  « Avancement » ce qui n'est pas un nombre (« Réalisation du diagnostic », « oui/non »).

Décision du responsable : **tout le périmètre dès la première campagne** (actions `I`, `P` et `D`), plutôt qu'un
premier classeur réduit. Attendu : une centaine de lignes après tri. Le tri est présenté au responsable (liste des
indicateurs retenus, écartés et pourquoi) avant d'être versionné.

Le tri est fait une fois, versionné dans `indicateurs_def.csv`, et le générateur ne lit que ce fichier : ajouter un
indicateur interne = ajouter une ligne dans `indicateurs_def.csv`.

### 3. L'import (collecte)

`scripts/34_donnees_internes.py` (même script que `donnees_internes.py importer`, ou appel de celui-ci), déclaré
dans `collecte.csv` et dans `DEPOTS` de `maj.py` (`data/sources/internes`), comme l'export ORECAN.

- Dossier de dépôt `data/sources/internes/` **ajouté au `.gitignore`**. Le plus récent par date de génération (feuille
  « Méta ») est lu ; deux classeurs de même génération différents → arrêt, comme ORECAN.
- **Classeur absent** (cas du workflow GitHub) : le script ne fait rien, sort sans erreur et ne touche pas aux données
  déjà publiées.
- Contrôles **bloquants** (rien n'est écrit) : gabarit inconnu, identifiant absent de `indicateurs_def.csv`, code
  d'action inconnu, commune hors des 38, doublon validé commune × indicateur × année, valeur non numérique dans une
  ligne validée.
- Contrôles **signalés** (la ligne est ignorée et listée dans le rapport) : ligne validée sans valeur, année hors bornes,
  ligne non validée, ligne sans identifiant dont le libellé ne correspond à aucun indicateur.
- **Alerte** (la ligne est importée, l'alerte figure au rapport) : valeur qui varie de plus d'un facteur 10 par rapport à
  l'année précédente — une valeur validée n'est pas écartée en silence.
- **Communes** : un indicateur `territoire` n'accepte que « NCPA (tout le territoire) » (liste déroulante limitée sur
  sa ligne ; une commune saisie quand même est bloquante). Pour un indicateur `somme`, si seules des communes sont
  renseignées, la ligne NCPA est leur somme, au statut `partiel` tant que les 38 ne le sont pas ; si NCPA et communes
  sont saisies et que la somme diffère de plus de 2 % (tolérance de `check_data.py`), c'est bloquant.
- **Sortie valeurs** : lignes `Validé = oui` de « Chiffres » → `ecrire_indicateurs(lignes, "ncpa_interne")`, statut
  `estimée` si la case est cochée ; `journal("ncpa_interne", <date du classeur>, …)`. « NCPA (tout le territoire) » →
  code `SIREN_NCPA`.
- **Sortie avancement** : lignes `Validé = oui` de « Avancement » → nouveau fichier versionné
  `data/processed/avancement_actions.csv` : `code;avancement;commentaire;mis_a_jour;service;date_validation`. Pas de
  colonne « Renseigné par ». Une action sans ligne validée n'y figure pas.
- Rapport en fin d'exécution (et dans la console) : nombre de lignes importées, en attente de validation, ignorées
  avec la raison.

### 4. Le site

- `build_site.py` lit `avancement_actions.csv` : le statut d'une action devient son avancement validé (sinon
  « à renseigner »), avec commentaire et date. `pcaet_actions.csv` n'est pas modifié (la colonne `statut` reste la
  valeur par défaut).
- Onglet PCAET : badge d'avancement coloré à la place du texte « à renseigner », commentaire et « mis à jour le … »
  sous l'action ; barre de répartition par avancement à côté de la barre de disponibilité, et par axe (« avancement par
  axe » de la feuille de route) ; filtre par avancement.
- Indicateurs internes : se comportent comme les autres (tableau, fiche, rapport, carte si renseignés par commune) ;
  leur source s'affiche « NCPA, données internes déclaratives ». Un indicateur interne sans valeur validée n'apparaît
  nulle part sur le site.
- Page 92 : la ligne d'un indicateur `I` qui a reçu une valeur renvoie vers celle-ci.

### 5. Le circuit, côté responsable

1. `python scripts/donnees_internes.py generer` → classeur dans `sorties/`.
2. Mise en ligne dans OneDrive/SharePoint ou Google Drive, protection des colonnes « Validé » et « Remarque du
   valideur » (à refaire à la main dans l'outil : la protection `.xlsx` sans mot de passe n'est pas reprise partout ;
   le mode d'emploi du responsable le dit).
3. Les chargés de mission remplissent.
4. Le responsable relit, met `oui` dans « Validé ».
5. Téléchargement en `.xlsx`, dépôt dans `data/sources/internes/` → la console marque la source « à faire » ; mise à jour
   et envoi comme pour ORECAN.

Un paragraphe du README décrit ce circuit ; la ligne de la feuille de route est cochée.

## Tests

- `tests/test_donnees_internes.py` : génération (feuilles, colonnes, listes, nombre de lignes), aller-retour
  génération → saisie simulée → import ; chaque contrôle bloquant et signalé ; absence du classeur sans erreur ;
  « Renseigné par » absent des sorties ; lignes non validées absentes des sorties.
- `tests/site.test.cjs` : rendu d'une action avec avancement, barre par avancement, indicateur `ncpa_interne`.
- Vérification manuelle : ouvrir le classeur généré dans Excel (et si possible Google Sheets), contrôler listes
  déroulantes, volets figés et couleurs.

## Choix faits sans décision explicite du responsable (à vérifier)

- Statut `Reportée` ajouté aux quatre statuts discutés.
- Campagne par défaut sur l'année N-1 (une ligne vide par indicateur).
- « Renseigné par » demandé dans le classeur (pour que le valideur sache qui relancer) mais jamais exporté.
- Alerte (non bloquante, la valeur est importée) sur une valeur qui varie d'un facteur 10 d'une année à l'autre.
- Pas de protection de feuille dans le `.xlsx` (elle bloquerait aussi le valideur sans mot de passe) : couleurs
  seulement, la protection se pose dans l'outil de partage.
- Protection des colonnes du valideur à refaire à la main dans l'outil de partage.

## Laissé au développeur

- Bibliothèque de génération : `openpyxl`, déjà dans `requirements.txt`.
- Identifiants des indicateurs internes (préfixe conseillé : `int_`), thèmes et composantes de chacun, d'après l'action
  liée.
- Couleurs des badges d'avancement, cohérentes avec la charte du site.
- Détails du texte du mode d'emploi.
