#!/usr/bin/env bash
set -euo pipefail

SRC_DIR="${1:-src}"
OUT_FILE="${2:-recipe_refs2.txt}"

: > "$OUT_FILE"

append_sep() {
    printf '=====\n' >> "$OUT_FILE"
}

require_file() {
    if [[ ! -f "$1" ]]; then
        echo "[warn] missing file: $1" >&2
        return 1
    fi
    return 0
}

if require_file "$SRC_DIR/Crafting.hpp"; then
    sed -n '1,72p' "$SRC_DIR/Crafting.hpp" >> "$OUT_FILE"
    append_sep
fi

if require_file "$SRC_DIR/Crafting.cpp"; then
    grep -n -B2 -A9 "WaxedOxidizedCopperDoor" "$SRC_DIR/Crafting.cpp" | head -120 >> "$OUT_FILE" || true
    append_sep

    grep -n -B1 -A8 "CraftRecipeId::Bread" "$SRC_DIR/Crafting.cpp" >> "$OUT_FILE" || true
    append_sep

    grep -n -B1 -A3 "// Bread" "$SRC_DIR/Crafting.cpp" >> "$OUT_FILE" || true
    append_sep

    grep -n "static_assert" "$SRC_DIR/Crafting.cpp" >> "$OUT_FILE" || true
    append_sep
fi

if require_file "$SRC_DIR/RecipeBook.cpp"; then
    grep -n -E -B2 -A4 "CraftRecipeId::Bread|CraftRecipeId::WaxedOxidizedCopperDoor" "$SRC_DIR/RecipeBook.cpp" >> "$OUT_FILE" || true
fi

echo "Wrote $OUT_FILE"
