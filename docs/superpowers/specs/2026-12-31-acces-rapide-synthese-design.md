# Barre d'accès rapide en haut de la synthèse — conception

31 décembre 2026. Statut : option B validée par le responsable de l'observatoire le 31 décembre 2026.

## Intention

La synthèse est la page d'accueil : longue, elle ne montre que deux ou trois chiffres par thème. La barre permet
d'aller droit à un indicateur ou à une commune, y compris s'ils ne figurent pas sur la page.

## Approches

- **A. Filtrer les tuiles** : simple, mais un indicateur absent de la synthèse semblerait ne pas exister.
- **B. Accès rapide en haut de la synthèse (retenue)** : tout l'observatoire, sans modifier la page.
- **C. Barre dans l'en-tête** : partout, mais en-tête chargé et doublon avec la page Indicateurs. Possible plus tard.

## Comportement

- Au-dessus de « L'essentiel », une ligne ; absente à l'impression et en présentation.
- Dès deux caractères : six suggestions au plus, communes (trois au plus s'il y a des indicateurs) puis indicateurs.
- Commune → sa fiche. Indicateur → la carte, ou son évolution s'il n'est connu que pour NCPA (comme les tuiles).
- « Voir les N indicateurs trouvés » → page Indicateurs, recherche déjà remplie.
- Clavier : ↑ ↓, Entrée, Échap. Entrée sans choix ouvre la commune si son nom est tapé, l'indicateur s'il est seul,
  sinon tous les résultats.

Choix de rédaction : les détails (secteurs, destinations) sont représentés par leur indicateur parent ; un mot trouvé
seulement dans une description n'est suggéré que si rien de mieux ne sort ; le champ se vide au retour sur la page.

## Hors périmètre

Actions du PCAET, sources, glossaire ; questions croisées (« population Cabourg »).

## Réalisation

`src/js/05c-acces-rapide.js`, sur le moteur de `05b-recherche.js` (accents, pluriels, synonymes).
