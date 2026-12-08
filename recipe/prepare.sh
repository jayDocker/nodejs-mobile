#!/usr/bin/env bash
# Rebuild the mobile tree from the pinned Node release plus this recipe.
#
#   ./recipe/prepare.sh [workdir]
#
# Downloads the pinned tarball (unless already present), extracts it, applies
# mobile.patch + blob sidecars, and verifies every manifest entry. Exits
# non-zero if the produced tree does not match the recipe.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
work="${1:-build/recipe-work}"
mkdir -p "$work"
cd "$work"

name="$(awk '$1=="name"{print $2}' "$here/upstream-base.txt")"
url="$(awk '$1=="url"{print $2}' "$here/upstream-base.txt")"
sha="$(awk '$1=="sha256"{print $2}' "$here/upstream-base.txt")"

if [ ! -f "$name" ]; then
  curl -fL --retry 3 --retry-all-errors -o "$name" "$url"
fi
echo "$sha  $name" | sha256sum -c -

tar -xJf "$name"
src="${name%.tar.xz}"

python3 "$here/apply_recipe.py" "$src"
echo "recipe prepared at: $work/$src"
