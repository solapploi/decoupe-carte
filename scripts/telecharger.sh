#!/bin/sh
# Télécharge les sources Natural Earth (domaine public) dans un dossier dédié.
# Usage : sh telecharger.sh <dossier> [10m|50m]
#   10m : trait de côte au 1:10 millions (10 Mo + 1,3 Mo), pour zoomer jusqu'à une île ;
#   50m : 1:50 millions (1,5 Mo), suffisant pour une carte de continent ou du monde.
set -eu
DOSSIER=${1:?"Usage : sh telecharger.sh <dossier> [10m|50m]"}
ECHELLE=${2:-10m}
BASE=https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson
mkdir -p "$DOSSIER"
curl -fsSL -o "$DOSSIER/ne_${ECHELLE}_land.geojson" "$BASE/ne_${ECHELLE}_land.geojson"
# Les petites îles n'existent qu'au 1:10 millions ; sans elles, une bonne partie des archipels manque.
if [ "$ECHELLE" = 10m ]; then
  curl -fsSL -o "$DOSSIER/ne_10m_minor_islands.geojson" "$BASE/ne_10m_minor_islands.geojson"
fi
ls -l "$DOSSIER"
