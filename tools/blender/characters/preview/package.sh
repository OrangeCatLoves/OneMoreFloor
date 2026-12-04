#!/usr/bin/env bash
# Gathers the character configurator's files, ready to publish as an Artifact: the page, characters.json, both
# models from the export stage and three.js's Draco decoder. The models go as base64 text (<gender>.glb.txt),
# because the artifact host doesn't serve .glb files; the page decodes them.
#
# First export the models on the home PC and fetch them:
#   tools/homepc/blender.sh tools/blender/characters/build_players.py --stage export --out Temp/characters/web
#   tools/homepc/pull.sh Temp/characters/web
# Then, from the project root in Git Bash:
#   tools/blender/characters/preview/package.sh <out dir>
# and publish <out dir>/index.html with the other files beside it, at the same paths.
set -euo pipefail

out="${1:?usage: package.sh <out dir>}"
src="Temp/characters/web"
here="tools/blender/characters/preview"

mkdir -p "$out/draco"
cp "$here/index.html" "$out/index.html"
cp "$src/characters.json" "$out/characters.json"
for g in male female; do
  base64 -w 0 "$src/$g.glb" > "$out/$g.glb.txt"
done
curl -sSfL --max-time 120 -o "$out/draco/draco_decoder.js" \
  "https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/libs/draco/gltf/draco_decoder.js"
echo "Packaged the configurator in $out"
