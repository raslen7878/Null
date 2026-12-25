#!/usr/bin/env python3
"""apply_stonecutter_ui.py  (STONECUTTER_GRID)

Makes the Stonecutter screen look and work like Minecraft's:
* the recipes are a grid of 4 columns x 3 rows of 16x18 cells starting at (52, 14) of the panel
  (until now only three recipes fitted, in a made-up layout);
* every cell is drawn with the textures gui/recipe.png, recipe_highlighted.png (mouse over) and
  recipe_selected.png, the item sits on top of it;
* the scroll bar at (119, 15): scroller.png, or scroller_disabled.png when nothing can scroll
  (the bar is only drawn, scrolling past 12 recipes is not implemented: the first 12 are shown);
* the label "Inventory" above the player's inventory.
Files: InventoryUI.cpp, UiAssets.hpp, UiAssets.cpp (loads the five new textures; every one is
optional: without them the old highlight is used).
main.cpp does not change.

Usage: python3 apply_stonecutter_ui.py [project_root]      Backups: <file>.before_stonecutter_grid
Nothing is written unless every edit could be applied.
"""
import re
import sys
from pathlib import Path

TAG = "STONECUTTER_GRID"
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
SKIP = {"__pycache__", ".git"}
STAGED = {}


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def find_one(name, must_contain):
    found = []
    for path in ROOT.rglob(name):
        if not path.is_file() or SKIP & set(path.parts) or ".before_" in path.name or ".backup" in path.name:
            continue
        if any(p.startswith("build") for p in path.relative_to(ROOT).parts):
            continue
        if must_contain in path.read_text(encoding="utf-8", errors="ignore"):
            found.append(path)
    if not found:
        fail(f"{name} (containing '{must_contain}') not found under {ROOT}")
    if len(found) > 1:
        fail(f"several {name} found:\n  " + "\n  ".join(map(str, found)))
    return found[0]


def sub_once(text, pattern, replacement, label, flags=re.S):
    new, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        fail(f"anchor not found for: {label}")
    return new


# ------------------------------------------------------------------ UiAssets.hpp
hpp = find_one("UiAssets.hpp", "stonecutterSawAnimation")
text = hpp.read_text(encoding="utf-8")
if "stonecutterRecipeSelected" in text:
    print("UiAssets.hpp: already patched")
else:
    text = sub_once(
        text, r"(GLuint stonecutterSawAnimation\{0\};[^\n]*\n)",
        lambda m: m.group(1) +
        "    GLuint stonecutterRecipe{0};              // gui/recipe.png (16x18)   " + TAG + "\n"
        "    GLuint stonecutterRecipeHighlighted{0};   // gui/recipe_highlighted.png\n"
        "    GLuint stonecutterRecipeSelected{0};      // gui/recipe_selected.png\n"
        "    GLuint stonecutterScroller{0};            // gui/scroller.png (12x15)\n"
        "    GLuint stonecutterScrollerDisabled{0};    // gui/scroller_disabled.png\n",
        "UiAssets.hpp members")
    STAGED[hpp] = text
    print("UiAssets.hpp: patched")

# ------------------------------------------------------------------ UiAssets.cpp
cpp = find_one("UiAssets.cpp", "stonecutterSawAnimation")
text = cpp.read_text(encoding="utf-8")
if "stonecutterRecipeSelected" in text:
    print("UiAssets.cpp: already patched")
else:
    def loader(member, label, filename):
        return (f'    assets.{member} = loadFirstTexture("{label}", {{\n'
                f'        directory + "/gui/{filename}",\n'
                f'        directory + "/gui/stonecutter/{filename}",\n'
                f'        directory + "/gui/sprites/container/stonecutter/{filename}"}});\n')
    loads = ("    // " + TAG + ": recipe cells and the scroll bar of the stonecutter screen\n"
             + loader("stonecutterRecipe", "recipe.png", "recipe.png")
             + loader("stonecutterRecipeHighlighted", "recipe_highlighted.png", "recipe_highlighted.png")
             + loader("stonecutterRecipeSelected", "recipe_selected.png", "recipe_selected.png")
             + loader("stonecutterScroller", "scroller.png", "scroller.png")
             + loader("stonecutterScrollerDisabled", "scroller_disabled.png", "scroller_disabled.png"))
    text = sub_once(text, r"(\n)(    LoadedImage stonecutterSaw;\n)",
                    lambda m: m.group(1) + loads + m.group(2), "UiAssets.cpp loaders")
    text = sub_once(
        text, r"(assets\.stonecutter\.texture,\n\s*assets\.stonecutterSawAnimation,)",
        lambda m: m.group(1) + "\n                               assets.stonecutterRecipe, assets.stonecutterRecipeHighlighted,"
        "\n                               assets.stonecutterRecipeSelected, assets.stonecutterScroller,"
        "\n                               assets.stonecutterScrollerDisabled,", "UiAssets.cpp release list")
    STAGED[cpp] = text
    print("UiAssets.cpp: patched")

# ------------------------------------------------------------------ InventoryUI.cpp
ui = find_one("InventoryUI.cpp", "stonecutterSlotRect")
text = ui.read_text(encoding="utf-8")
if TAG in text:
    print("InventoryUI.cpp: already patched")
else:
    # 1. the slot rectangles: recipes become a 4 x 3 grid of 16 x 18 cells
    text = sub_once(
        text, r"Rect stonecutterSlotRect\(const Layout& layout, int index\) \{.*?\n\}\n",
        """// STONECUTTER_GRID: 12 recipes are visible, as a grid of 4 columns x 3 rows (Minecraft).
constexpr int StonecutterVisibleRecipes = 12;

Rect stonecutterSlotRect(const Layout& layout, int index) {
    switch (index) {
    case 0: return guiRect(layout, 19.0f, 31.0f, 18.0f, 18.0f);   // input
    case 1: return guiRect(layout, 138.0f, 31.0f, 18.0f, 18.0f);  // output
    default: {                                                    // recipe cells, 16 x 18
        const int cell = index - 2;
        return guiRect(layout, 52.0f + 16.0f * static_cast<float>(cell % 4),
                       14.0f + 18.0f * static_cast<float>(cell / 4), 16.0f, 18.0f);
    }
    }
}
""", "stonecutterSlotRect")
    # 2. hit test of the recipe cells
    text = sub_once(
        text,
        r"    if \(stonecutterSlotRect\(layout, 2\)\.contains\(x, y\)\) return 2;\n"
        r"    if \(stonecutterSlotRect\(layout, 3\)\.contains\(x, y\)\) return 3;\n"
        r"    if \(stonecutterSlotRect\(layout, 4\)\.contains\(x, y\)\) return 4;\n",
        "    for (int index = 2; index < 2 + StonecutterVisibleRecipes; ++index) {   // " + TAG + "\n"
        "        if (stonecutterSlotRect(layout, index).contains(x, y)) return index;\n"
        "    }\n", "stonecutterSlotAt")
    # 3. the label "Inventory"
    text = sub_once(
        text, r'(    addText\(panelX \+ 8\.0f \* s, panelY \+ 6\.0f \* s, "Stonecutter", s,\n            0\.25f, 0\.25f, 0\.25f, false\);\n)',
        lambda m: m.group(1) +
        '    addText(panelX + 8.0f * s, panelY + 73.0f * s, "Inventory", s,   // ' + TAG + "\n"
        "            0.25f, 0.25f, 0.25f, false);\n", "Inventory label")
    # 4. cells, scroll bar and highlights
    text = sub_once(
        text,
        r"    vertices\.clear\(\);\n    if \(hasStoneInput\) \{\n        const Rect selectedRect = stonecutterSlotRect\(layout, selected \+ 2\);\n"
        r"        addSlotHover\(selectedRect\.x, selectedRect\.y, slotBox\);\n    \}\n"
        r"    if \(hovered >= 0 && \(hovered == 0 \|\| hasStoneInput\)\) \{\n"
        r"        const Rect hoveredRect = stonecutterSlotRect\(layout, hovered\);\n"
        r"        addSlotHover\(hoveredRect\.x, hoveredRect\.y, slotBox\);\n    \}\n"
        r"    drawVertices\(width, height, uiAtlas\);\n",
        """    // STONECUTTER_GRID: the recipe cells (normal / mouse over / selected) and the scroll bar
    const bool hasRecipeSprites = assets != nullptr && assets->stonecutterRecipe != 0
        && assets->stonecutterRecipeHighlighted != 0 && assets->stonecutterRecipeSelected != 0;
    const int shownRecipes = std::min(recipeCount, StonecutterVisibleRecipes);
    const auto drawSprite = [&](GLuint texture, const Rect& rect) {
        vertices.clear();
        addQuad(rect.x, rect.y, rect.width, rect.height, 1.0f, 1.0f, 1.0f, 1.0f, true,
                0.0f, 0.0f, 1.0f, 1.0f);
        drawVertices(width, height, texture);
    };
    if (hasRecipeSprites) {
        for (int recipe = 0; recipe < shownRecipes; ++recipe) {
            drawSprite(recipe == selected ? assets->stonecutterRecipeSelected
                       : hovered == recipe + 2 ? assets->stonecutterRecipeHighlighted
                                               : assets->stonecutterRecipe,
                       stonecutterSlotRect(layout, recipe + 2));
        }
    }
    if (assets != nullptr) {
        const GLuint scrollerTexture = recipeCount > StonecutterVisibleRecipes
            ? assets->stonecutterScroller : assets->stonecutterScrollerDisabled;
        if (scrollerTexture != 0) {
            drawSprite(scrollerTexture, guiRect(layout, 119.0f, 15.0f, 12.0f, 15.0f));
        }
    }
    // The item of a recipe cell sits on the 16 x 16 square at the top of the 16 x 18 cell.
    const auto recipeItemRect = [&](int recipe) {
        const Rect cell = stonecutterSlotRect(layout, recipe + 2);
        return Rect{cell.x - s, cell.y, 18.0f * s, 18.0f * s};
    };
    vertices.clear();
    if (!hasRecipeSprites && hasStoneInput) {
        const Rect selectedRect = stonecutterSlotRect(layout, selected + 2);
        addSlotHover(selectedRect.x, selectedRect.y, slotBox);
    }
    if (hovered >= 0 && (hovered == 0 || hasStoneInput) && (!hasRecipeSprites || hovered < 2)) {
        const Rect hoveredRect = stonecutterSlotRect(layout, hovered);
        addSlotHover(hoveredRect.x, hoveredRect.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);
""", "highlights and sprites")
    # 5. the items of the recipes (first 12, on the cells)
    text = sub_once(
        text,
        r"        for \(int recipe = 0; recipe < recipeCount; \+\+recipe\) \{\n            const Block result = stonecutterRecipeResult\(input\.type, recipe\);\n"
        r"            drawItem\(stonecutterSlotRect\(layout, recipe \+ 2\),",
        "        for (int recipe = 0; recipe < shownRecipes; ++recipe) {\n"
        "            const Block result = stonecutterRecipeResult(input.type, recipe);\n"
        "            drawItem(recipeItemRect(recipe),", "recipe items")
    STAGED[ui] = text
    print("InventoryUI.cpp: patched")

for path, new_text in STAGED.items():
    backup = path.with_name(path.name + ".before_stonecutter_grid")
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
print(f"\n{len(STAGED)} file(s) written. Rebuild and open a stonecutter with a stone-like block in it.")
