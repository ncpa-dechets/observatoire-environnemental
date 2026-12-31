# Accueil, mode de lecture et accordéons des indicateurs : conception

31 décembre 2026. Statut : validé par le responsable de l'observatoire le 31 décembre 2026.

## Intention

La synthèse est longue et s'adresse d'abord aux élus et aux agents. Un habitant doit comprendre en une minute à quoi sert
le site et où en est le territoire. Les 301 indicateurs doivent se parcourir par thème, sans défiler dans un seul tableau.

## Décisions

- **Une seule liste de messages** (`DATA.essentiel`), affichée avec ou sans graphique et question selon le mode.
- **Évolution** : `variation()` seulement si elle complète le message. Elle est tue quand le message donne déjà une évolution
  (chiffre signé, moyennes comparées), car les périodes diffèrent et deux pourcentages se contrediraient (énergie : −8,6 %
  depuis 2010 dans le message, −3 % entre moyennes) ; tue aussi quand une des années comparées est incomplète.
  Écarté : l'afficher partout avec sa période, plus uniforme mais source de confusion.
- **Mode de lecture** : ancre, puis choix mémorisé, puis « Tout public ». Seul un clic sur la bascule est mémorisé : un lien
  reçu ne change pas la préférence du visiteur. En « Tout public », le reste de la page n'est pas généré. « Présenter » et
  « Imprimer les messages » sont en mode « Complet » ; `?message=…` ouvre la présentation dans les deux modes.
- **Accordéons** : un `<details>` par thème. Pendant une recherche, les thèmes sont classés selon leur meilleur résultat et les
  indicateurs par pertinence dans leur thème. Sans lien ni filtre, aucun indicateur n'est choisi d'office.
- **Impression** : les blocs repliés de la page affichée s'ouvrent le temps d'imprimer (`beforeprint`, `afterprint`).

## Hors périmètre

Données, scripts de collecte, `scripts/essentiel.py`, panneau de détail et export CSV des indicateurs.
