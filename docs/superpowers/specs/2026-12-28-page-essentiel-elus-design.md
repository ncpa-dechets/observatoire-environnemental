# Page « L'essentiel » pour les élus — conception

> Mise à jour du 28/12/2026 : les messages sont désormais en tête de la synthèse (`#synthese`), sans page ni onglet à
> part. Le réglage `ESSENTIEL_AU_MENU` et le bandeau « non validée » (section 8) n'existent plus.

28 décembre 2026. Statut : validé par le responsable de l'observatoire le 28 décembre 2026.

Mention « choix proposé » : décision prise à la rédaction, pas encore discutée avec le responsable.

## Intention

L'observatoire publie environ 300 indicateurs renseignés et sa synthèse affiche 115 tuiles. Un élu n'y trouve pas ce
qu'il doit en retenir. La page « L'essentiel » donne **sept messages rédigés** : un constat, un chiffre, un graphique,
une question à débattre.

### Objectifs

- Lue seule en quelques minutes, projetée en commission ou en conseil, ou jointe en deux pages A4 à un dossier de séance.
- Des phrases relues par le responsable, des chiffres et des graphiques qui se mettent à jour seuls.
- Aucune phrase affichée que les données contredisent.
- Chaque message renvoie à son indicateur détaillé et à sa source.

### Non-objectifs

- La synthèse actuelle et l'onglet PCAET ne changent pas.
- Pas de déclinaison par commune (la fiche pour les maires est un autre chantier).
- Pas de comparaison au Calvados ou à la Normandie dans cette version.
- Pas de modification des phrases depuis le site.
- Pas d'export HTML autonome de la page : l'impression en PDF suffit pour l'envoyer.

### Anti-objectifs (échecs même si « ça marche »)

- Une phrase affirme le contraire du graphique placé à côté.
- Une question dicte sa réponse ou met en cause une personne, une commune ou une entreprise.
- Un objectif provisoire est présenté comme voté.
- Une phrase à relire bloque la mise à jour mensuelle des données ou du site.
- La page grossit avec le temps et redevient une synthèse.

## Approches

| | Approche | Pour | Contre |
|---|---|---|---|
| A | Phrases générées automatiquement | Toujours à jour | Ton mécanique, nuances perdues |
| **B (retenue)** | Phrases dans un fichier relu, chiffres injectés, contrôle de validité | Texte nuancé, chiffres à jour, pas de phrase fausse | Relecture quand la situation change |
| C | Texte entièrement libre | Liberté totale | Peut devenir faux sans que personne ne le voie |

Le responsable a choisi **B** le 28 décembre 2026, avec une page **publique mais hors menu** tant qu'il ne l'a pas
validée.

Conséquence connue : hors menu ne veut pas dire réservé. La page s'ouvre avec son lien, et son contenu est lisible dans
le dépôt public.

## Conception

### 1. Circuit

```
data/config/messages_elus.csv (phrases) ─┐
data/processed/indicateurs.csv ──────────┼─► scripts/essentiel.py ─► DATA.essentiel ─► page #essentiel
data/config/pcaet_cibles.csv ────────────┘        │
                                                  └─► check_data.py : alerte « à relire »
```

`scripts/essentiel.py` calcule les mesures de chaque message, teste sa condition, remplace les repères par les chiffres.
`build_site.py` et `check_data.py` l'appellent. Le site affiche le résultat et dessine les graphiques.

### 2. Le fichier des phrases

`data/config/messages_elus.csv`, séparateur `;` comme les autres (donc **aucun point-virgule dans un texte**).

| Colonne | Contenu |
|---|---|
| `ordre` | place dans la page |
| `id` | identifiant du message, connu de `essentiel.py` |
| `titre` | le constat, en une phrase |
| `chiffre` | le chiffre mis en avant, par repère : `{valeur}` |
| `texte` | une ou deux phrases qui situent le chiffre |
| `question` | la question à débattre |
| `note` | précaution de lecture, en petit |
| `publie` | `oui` ou `non` |

Les repères entre accolades sont remplacés par des chiffres mis en forme (virgule décimale, unité). Aucun chiffre tiré
des données n'est écrit en dur.

**Changer une phrase** : modifier le fichier. **Ajouter un message** : une ligne, plus ses mesures et sa condition dans
`essentiel.py`.

### 3. Les sept messages

Chiffres vérifiés dans `indicateurs.csv` le 28 décembre 2026. Les textes sont une première rédaction, à relire.

| | `id` | Titre | Chiffre | Texte | Question |
|---|---|---|---|---|---|
| 1 | `renouvelable` | La production renouvelable progresse, mais beaucoup trop lentement | 58 GWh | produits en 2024. Il en faudrait 197 à cette date pour être sur la trajectoire de 2030. | Quelles filières accélérer en priorité : solaire, bois, chaleur ? |
| 2 | `ges` | Les émissions de gaz à effet de serre baissent, un peu moins vite que prévu | −15 % | entre 2010 et 2023, pour −18 % attendus. L'industrie en émet 60 %. | Où agir en premier, hors industrie : routes, logements ou agriculture ? |
| 3 | `energie` | La consommation d'énergie suit la trajectoire | −8,6 % | entre 2010 et 2023, pour −7,8 % attendus. Les produits pétroliers en font encore 56 %. | Comment tenir ce rythme jusqu'en 2030 ? |
| 4 | `sols` | L'urbanisation ralentit, sans atteindre encore le rythme visé | 18,8 ha | consommés par an en moyenne depuis 2021, contre 27,9 ha entre 2011 et 2020. Le repère est de 14 ha. Dernière année connue, 2024 : 9,3 ha. | Où concentrer les hectares qui restent ? |
| 5 | `eau` | Les restrictions d'eau deviennent fréquentes | 5 années sur 10 | ont connu des restrictions entre 2017 et 2026. En 2026, elles ont duré 126 jours dans la commune la plus touchée. | Comment partager l'eau en été, quand la population augmente ? |
| 6 | `deplacements` | La voiture reste le moyen d'aller travailler | 83 % | des actifs vont travailler en voiture en 2023. 22 % travaillent dans leur commune, contre 27 % en 2012. | Quels trajets rendre possibles sans voiture ? |
| 7 | `mer` | Plus d'un quart du territoire est exposé à la mer | 27 % | du territoire se trouve sous le niveau des plus hautes mers extrêmes. | Quels projets éviter ou adapter dans ces secteurs ? |

Le message 5 diffère de la maquette, qui mettait en avant les 126 jours de 2026. En janvier, ce chiffre serait retombé
à zéro : la fréquence sur dix ans est plus stable et plus juste.

**Notes de lecture**

- 1, 2 et 3 : « Objectif provisoire, en attente du PCAET approuvé. Trajectoire tracée en ligne droite : le plan ne fixe
  pas d'étapes. »
- 2, en plus : « Un tiers des émissions vient des procédés industriels, sur lesquels la collectivité n'a pas de levier
  direct. » (33 % en 2023)
- 4 : « Repère : la moitié du rythme de 2011-2020, comme le vise la loi au niveau national. Ce n'est pas un plafond
  fixé à NCPA. »
- 5 : « Commune la plus touchée, et non l'ensemble du territoire. »
- 6 : « Moyen de transport principal, d'après le recensement. »
- 7 : « Enveloppe maximale établie en 2011, et non un zonage réglementaire. »

**Écartés** : entreprises RGE (comptées là où elles sont établies, pas là où elles travaillent), passoires thermiques
(échantillon des logements diagnostiqués, pas tout le parc), baisse de la lumière nocturne (le satellite voit mal les
LED), déchets (pas encore de données).

### 4. Condition de validité

Un message s'affiche si `publie` vaut `oui` **et** si sa condition est vraie. Les seuils sont des choix proposés.

| Message | La phrase reste vraie tant que… |
|---|---|
| `renouvelable` | la production dépasse celle de 2010 et reste sous la moitié du niveau attendu |
| `ges` | les émissions sont sous leur niveau de 2010, au-dessus du repère de 10 % au plus, et l'industrie est le premier secteur |
| `energie` | la consommation est au niveau du repère ou en dessous, et le pétrole en fait plus de la moitié |
| `sols` | la moyenne depuis 2021 est sous celle de 2011-2020 et au-dessus de sa moitié |
| `eau` | au moins 4 des 10 dernières années ont connu des restrictions |
| `deplacements` | la voiture sert à au moins 75 % des actifs, et la part travaillant sur place a baissé depuis 2012 |
| `mer` | la part exposée est d'au moins 25 % et de moins d'un tiers |

Sinon, le message est **retiré de la page** et `check_data.py` affiche par exemple :
`ALERTE : message élus « energie » à relire : consommation au-dessus du repère (1 320 GWh pour 1 281)`. Ce n'est pas une
erreur : les données et le site continuent d'être publiés. Sur GitHub, l'alerte est aussi écrite dans le résumé du job de
publication, sinon personne ne la verrait.

**Années de restriction d'eau.** Les dix dernières années publiées, sans l'année civile en cours tant qu'elle n'a pas
connu de restriction : un mois de janvier sans arrêté ne compte pas comme une année calme. L'année citée dans le texte
est la dernière qui a connu des restrictions.

**Erreurs bloquantes** : `id` inconnu ou en double, repère inconnu, titre, chiffre, texte ou question vide, `publie`
autre que `oui` ou `non`, indicateur absent de `indicateurs_def.csv`.

### 5. La page

```
┌──────────────────────────────────────────────────────────────┐
│ L'essentiel                          [Présenter] [Imprimer]  │
│ Normandie-Cabourg-Pays d'Auge en sept messages               │
├──────────────────────────────────────────────────────────────┤
│ (Objectif en retard)                │                        │
│ 1. La production renouvelable…      │      graphique         │
│ 58 GWh  produits en 2024…           │                        │
│ À débattre : quelles filières…      │                        │
│ note · Voir le détail et la source  │                        │
├──────────────────────────────────────────────────────────────┤
│ …                                                            │
└──────────────────────────────────────────────────────────────┘
```

- Adresse : `#essentiel`. Le nombre annoncé suit le nombre de messages affichés.
- **État**, écrit en toutes lettres et pas seulement en couleur : « Objectif en retard », « Sur la trajectoire » (calculés)
  ou « À surveiller » (messages sans objectif chiffré du PCAET).
- **Graphiques** : ceux du site, sans bibliothèque nouvelle.

| Message | Graphique |
|---|---|
| 1, 2, 3 | constaté et trajectoire visée (`graphiqueTrajectoire`) |
| 4 | hectares par an, avec le repère en tirets (`histogramme`) |
| 5 | jours de restriction par an (`histogramme`) |
| 6 | parts voiture, marche, vélo, transports en commun (`barres100`) |
| 7 | parts exposées à la mer et aux cours d'eau (`barres100`) |

- **Lien** « Voir le détail et la source » vers la page Indicateurs, réglée sur l'indicateur du message.
- **Vocabulaire** : pas de sigle dans les titres, les textes et les questions, sauf PCAET.
- Téléphone : graphique sous le texte. Aucun message affichable : la page le dit et renvoie à la synthèse.

### 6. Présenter

« Présenter » affiche un message par écran, en plein écran si le navigateur l'accepte, sinon dans toute la fenêtre.

- Flèches du clavier, espace, télécommande de présentation (Page suivante, Page précédente) ou boutons à l'écran ;
  `Échap` pour sortir, avec retour au message affiché.
- Repère « 2 / 7 », titre et chiffre lisibles du fond d'une salle, sans défilement sur un écran 16:9.
- Adresse `#essentiel?message=ges` : ouvre la présentation sur ce message.
- Fonctionne sans connexion, avec une copie de `dist/index.html` sur le poste.

### 7. Imprimer

Deux pages A4 : messages 1 à 4, puis 5 à 7 avec la date des données et l'adresse de la page. Aucun message coupé entre
deux pages, états lisibles en noir et blanc.

### 8. Hors menu, puis au menu

Un seul réglage dans `build_site.py`, `ESSENTIEL_AU_MENU`, vaut `False` au départ.

| | `False` | `True` |
|---|---|---|
| Onglet | absent | premier onglet |
| Bandeau sur la page | « Version de travail, non validée » (imprimé et présenté aussi) | aucun |
| Guide de visite | inchangé | une carte « L'essentiel » en premier |

La page d'accueil reste la synthèse dans les deux cas (choix proposé). L'accroche du guide pour la synthèse,
« L'essentiel en un coup d'œil », devient « Les chiffres clés par thème » pour éviter la confusion.

## Points d'attention pour le développement

- La règle de trajectoire existe en JavaScript (`trajectoire()`, `08-pcaet.js`) et sera refaite en Python pour tester les
  phrases : un test vérifie que les deux donnent le même résultat.
- `graphiqueTrajectoire()` nomme son dégradé d'après l'indicateur : le même graphique sur deux pages donnerait deux
  identifiants égaux. Lui ajouter un suffixe.
- `barres100()` écrit toujours « Part du territoire » sous le graphique : à rendre réglable pour les déplacements.
- Module `src/js/15-essentiel.js`, section `#p-essentiel` dans le gabarit, page ajoutée à `PAGES` et `TITRES`.
- La valeur de 2026 pour l'eau vient de la dernière collecte de l'année et peut manquer les derniers jours de décembre.

## Tests

- Python : mesures, chaque condition vraie et fausse, repère inconnu, erreurs bloquantes, message retiré sans blocage,
  règle de l'année en cours pour l'eau.
- Site : rendu de la page, absence du menu et bandeau, aucun `{repère}` restant, liens vers des indicateurs existants,
  même trajectoire qu'en Python, page sans message.
- Dans le navigateur : ordinateur, téléphone, présentation au clavier, impression sur deux pages.

## Points soumis au responsable, validés le 28 décembre 2026

1. Les sept messages : titres, textes et questions (section 3).
2. Les seuils qui retirent une phrase (section 4).
3. L'accueil du site qui reste la synthèse (section 8).
