---
name: decoupe-carte
description: >
  Fabrique un fond de carte vectoriel léger pour un site web (un seul chemin SVG, 30 à 50 Ko
  compressés) à partir du trait de côte Natural Earth, domaine public : découpe au cadre utile,
  simplification plus fine là où le site zoome, projection de Mercator exprimée en degrés pour
  que le zoom ne soit qu'un changement de viewBox, donc pilotable au défilement. Fournit le
  script de découpe (Python, bibliothèque standard), un module navigateur (cadrage par largeur
  d'écran, zoom ancré, quadrillage, barre d'échelle) et la méthode de vérification. À utiliser
  dès qu'un site, une page ou une animation demande une carte dessinée (côtes, îles, continents,
  trajets, zone desservie, carte qui zoome au scroll) sans tuiles ni Google Maps ni Mapbox, ou
  quand une carte de ce type est coupée, trop lourde ou anguleuse.
  English: lightweight SVG coastline basemap from Natural Earth for websites, clip + zoned
  simplification + degree-based Mercator, scroll-driven zoom.
---

# Découpe de carte : un fond SVG léger depuis Natural Earth

La carte d'un site n'a pas besoin de tuiles. Un seul chemin SVG, découpé à la zone que le site montre et simplifié juste assez pour chaque niveau de zoom, pèse 30 à 50 Ko compressés, s'affiche sans service tiers, se colore en CSS et zoome sans rien recalculer.

## Fichiers

| Fichier | Rôle |
|---|---|
| `scripts/telecharger.sh` | Télécharge Natural Earth (1:10 ou 1:50 millions) dans un dossier |
| `scripts/decouper.py` | Découpe, simplifie, projette, écrit le module JS (ou JSON, ou SVG) et un rapport |
| `scripts/carte-vue.js` | Module navigateur : projection, cadrage par largeur d'écran, zoom ancré, quadrillage, échelle, `CarteSVG` |
| `exemples/antilles-atlantique.json` | Réglages complets d'une carte qui va du gros plan sur une île au recul sur un océan |
| `exemples/demo.html` | Démo du recul piloté par un curseur |

## Méthode

### 1. Lister les vues avant de découper

Une vue, c'est ce que le site montre à un moment donné, pour une largeur d'écran donnée.

- Pour chaque carte du site, noter :
  - la vue la plus serrée, où l'on zoome le plus ;
  - la vue la plus large ;
  - et chacune à trois largeurs : téléphone, tablette, bureau.
- **Le téléphone en portrait montre le plus de latitude** : c'est souvent lui qui fixe les bords nord et sud.
- Une vue dont la largeur est plafonnée (5ᵉ valeur des cadrages) ne grandit plus au-delà, mais sa hauteur suit encore l'écran.

### 2. Télécharger les sources

```bash
sh scripts/telecharger.sh <dossier-sources> 10m
```

- Utiliser le 1:10 millions dès qu'on zoome sur une île ou une côte. Le fichier `minor_islands` est indispensable : sans lui, une bonne partie des archipels manque.
- Le 1:50 millions suffit pour une carte de continent.
- Placer les sources dans un dossier à elles, hors du dossier des scripts, et lancer Python avec `-I`.
- **Garder une copie des sources dans le projet** (ou noter leur adresse) : un dossier temporaire peut être vidé, et la carte ne pourrait alors plus être régénérée.

### 3. Écrire les réglages

Partir de `exemples/antilles-atlantique.json`. Tous les nombres sont en degrés.

- **`cadre`** `[lon min, lat min, lon max, lat max]` : l'union de toutes les vues, plus 10 % de marge. Tout ce qui sort du cadre est coupé net, et ce bord droit se voit dès qu'une vue le dépasse.
- **`regles`** : elles sont essayées dans l'ordre et la première qui correspond au centre du polygone l'emporte. Une règle se déclenche :
  - par `boites`, une liste de rectangles ;
  - ou par `lat_hors` `[sud, nord]`, pour les terres situées hors de cette bande de latitude.
- **`defaut`** : la règle de tout le reste.
- **`lieux`** `{nom: [lon, lat]}` : ils sont projetés et exportés pour poser points, trajets et étiquettes.
- **`vues`** `{nom: [lon min, lat min, lon max, lat max]}` : le script signale toute vue qui sort du cadre.

Comment régler chaque règle :

- **`tolerance`** = un pixel à l'écran dans la vue la plus serrée de la zone, soit la largeur de la vue en degrés divisée par la largeur d'écran en pixels. Exemple : 0,55° affichés sur 390 px donnent 0,0014°.
- **`decimales`** : assez pour que l'arrondi reste sous la tolérance.

  | Tolérance | Décimales |
  |---|---|
  | 0,001 à 0,002° | 4 |
  | 0,01° | 3 |
  | 0,05° | 2 |
  | 0,2° | 1 |

- **`aire_min`**, en degrés carrés projetés : environ (3 px)² dans la vue la plus serrée, soit (3 × tolérance)². Elle écarte les îlots qui ne seraient qu'un point. Prendre plus petit pour garder une île qui compte pour le client.
- **Terres vues seulement de loin** (hautes latitudes, bords du cadre) : tolérance grossière (0,2°) et aire minimale élevée (0,3). Elles coûtent sinon le tiers du poids.

### 4. Découper et lire le rapport

```bash
python3 -I scripts/decouper.py reglages.json src/carte-donnees.js <sources>/ne_10m_land.geojson <sources>/ne_10m_minor_islands.geojson
```

- Le rapport donne :
  - le nombre de tracés ;
  - le poids brut et compressé ;
  - le nombre de tracés par règle ;
  - les vues qui sortent du cadre.
- Budget : **50 Ko compressés au plus** pour une carte d'accueil.
- Si le poids dépasse le budget, remonter dans l'ordre :
  1. la tolérance des zones lointaines ;
  2. leur aire minimale ;
  3. la tolérance par défaut.
- Ne jamais grossir la zone fine.

Sorties possibles :
- `.js` : module ES qui exporte `TERRES`, `LIEUX` et `CADRE` ;
- `.json` : mêmes données ;
- `.svg` : fichier autonome, cadré sur le cadre.

### 5. Afficher

`scripts/carte-vue.js` (module ES, sans dépendance).

- **Un seul chemin pour toutes les terres**, posé une fois. Zoomer, reculer ou suivre le défilement ne change que le `viewBox`. Avec la projection en degrés, x vaut directement la longitude.
- **`cadrer(cadrage, W, H)`** : donne une vue aux proportions de l'écran qui contient le cadrage voulu.
  - Les cadrages ont une variante `bureau`, `tablette` et `mobile`. Les paliers par défaut sont 760 et 1 100 px.
  - Le centre se donne en `[longitude, versY(latitude)]`.
  - Comme la vue a toujours les proportions de l'écran, le SVG reste en `preserveAspectRatio="none"` sans déformation.
- **`entre(a, b, t, ancre)`** : passage d'une vue à l'autre.
  - La largeur varie en échelle logarithmique : un zoom linéaire paraît trop lent au début et trop brusque à la fin.
  - L'ancre est le lieu qui doit rester en place, par exemple le point de départ d'un trajet.
- **Trait de côte** : `vector-effect="non-scaling-stroke"` garde la même épaisseur à tous les zooms.
- **Trajets animés** (`pathLength="1"` et `stroke-dashoffset`) : surtout pas de `non-scaling-stroke`, qui casse le tiret. Leur épaisseur se donne en unités de carte, recalculée à chaque vue. `CarteSVG` le fait pour tout élément du groupe `dessus` qui porte `data-epaisseur` (en pixels).
- **Étiquettes, points, graduations** en HTML par-dessus la carte, placés avec `carte.px([x, y])` : le texte reste net, sélectionnable et lisible par les lecteurs d'écran.
- **Couleurs** en CSS : `.carte-mer`, `.carte-terres`, `.carte-grille line`.
- **`grille(vb, W)`** et **`echelle(vb, W)`** se calculent depuis la projection : méridiens ronds, barre d'échelle exacte à la latitude du centre.

### 6. Vérifier

- Dans le navigateur, appeler `limites(vb)` pour chaque vue extrême, à chaque largeur : 320, 390, 768 en portrait, 1 024, 1 440 et 1 920 px. Chaque résultat doit rester dans le cadre. Les reporter dans `vues` et relancer la découpe.
- Faire des captures à ces mêmes largeurs, au début et à la fin de chaque zoom. Chercher :
  - un bord droit, signe d'un cadre trop petit ;
  - une côte anguleuse en gros plan, signe d'une tolérance trop grossière ou d'une source trop pauvre ;
  - une île qui manque, signe d'une aire minimale trop haute ou de `minor_islands` absent.
- Pour une carte pilotée au défilement, vérifier aussi le mouvement réduit (`prefers-reduced-motion`) : afficher directement la vue finale.

## Limites et pièges

- **Natural Earth 1:10 millions reste anguleux en très gros plan**, à l'échelle d'une baie. Deux solutions :
  - borner le zoom à une vue d'au moins 0,5° de large ;
  - prendre une source nationale plus fine, comme l'IGN en France ou l'OSM coastlines. Demander l'accord de l'utilisateur avant tout téléchargement de ce type.
- **Les trous ne sont pas gardés** : lacs intérieurs et mers fermées restent en terre. Pour les montrer, ajouter `ne_10m_lakes` comme une couche à part, colorée en mer.
- **Mercator** : ne convient pas au-delà de 80° de latitude, ni pour une carte du monde dont on veut comparer les surfaces.
- **Pas de passage de l'antiméridien** (180°) : découper le Pacifique en deux cadres.
- Le centre d'un polygone, qui sert à choisir la règle, est la moyenne de ses points. Un grand continent qui touche une zone fine reste donc en règle par défaut. Mettre une boîte fine sur la seule côte voulue ne suffit pas : il faut une boîte qui contienne le centre de l'île.

## Source et licence

- Natural Earth (naturalearthdata.com) est dans le domaine public. Aucune mention n'est obligatoire ; « Fond de carte : Natural Earth » reste une bonne pratique.
- Le code de cette skill est sous licence MIT.
