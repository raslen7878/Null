#!/usr/bin/env python3
"""apply_stonecutter_scroll.py  (STONECUTTER_SCROLL) - run AFTER apply_stonecutter_ui.py

Scrolling for stonecutters with more than 12 recipes, as in Minecraft:
* mouse wheel over the screen: one row (4 recipes) per notch;
* click the scroll bar or drag it with the left button (the handle follows the mouse);
* the handle is drawn where the scroll position is; with 12 recipes or fewer the disabled
  bar stays and nothing scrolls;
* a click on a cell selects the right recipe (the slot index already is "recipe + 2", so the
  selection and taking the result in main.cpp keep working unchanged);
* the scroll position goes back to the top every time a stonecutter is opened.
Files: InventoryUI.hpp, InventoryUI.cpp, main.cpp.

Usage: python3 apply_stonecutter_scroll.py [project_root]     Backups: <file>.before_stonecutter_scroll
Nothing is written unless every edit could be applied.
"""
import re
import sys
from pathlib import Path

TAG = "STONECUTTER_SCROLL"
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


# ================================================================ InventoryUI.hpp
hpp = find_one("InventoryUI.hpp", "stonecutterSlotAt")
text = hpp.read_text(encoding="utf-8")
if TAG in text:
    print("InventoryUI.hpp: already patched")
else:
    text = sub_once(
        text, r"(    void drawStonecutter\()",
        "    // " + TAG + ": the recipe grid shows 12 recipes; the rest is reached by scrolling.\n"
        "    void scrollStonecutter(int rows);   // wheel: +1 = one row down, -1 = one row up\n"
        "    bool stonecutterScrollerAt(int width, int height, double cursorX, double cursorY) const;\n"
        "    void dragStonecutterScroll(int width, int height, double cursorY);\n"
        "    void resetStonecutterScroll() { stonecutterScrollRow = 0; }\n" + r"\1",
        "InventoryUI.hpp methods")
    text = sub_once(
        text, r"(    const UiAssets\* assets\{nullptr\};\n)",
        lambda m: m.group(1) + "    int stonecutterScrollRow{0};     // first visible row of the recipe grid (" + TAG + ")\n"
        "    int stonecutterRecipeTotal{0};   // recipes of the current input, set while drawing\n",
        "InventoryUI.hpp members")
    STAGED[hpp] = text
    print("InventoryUI.hpp: patched")

# ================================================================ InventoryUI.cpp
cpp = find_one("InventoryUI.cpp", "stonecutterSlotRect")
text = cpp.read_text(encoding="utf-8")
if TAG in text:
    print("InventoryUI.cpp: already patched")
else:
    if "STONECUTTER_GRID" not in text:
        fail("run apply_stonecutter_ui.py first (STONECUTTER_GRID not found in InventoryUI.cpp)")
    # the slot under the mouse is the RECIPE (cell + the rows scrolled away)
    text = sub_once(
        text, r"(        if \(stonecutterSlotRect\(layout, index\)\.contains\(x, y\)\) return )index;",
        lambda m: m.group(1) + "index + stonecutterScrollRow * 4;   // " + TAG, "recipe under the mouse")
    members = """// STONECUTTER_SCROLL: how many rows the grid can scroll (12 recipes = 3 rows are visible).
static int stonecutterMaxScrollRow(int recipeCount) {
    return std::max(0, (recipeCount + 3) / 4 - 3);
}

void InventoryUI::scrollStonecutter(int rows) {
    stonecutterScrollRow = std::clamp(stonecutterScrollRow + rows, 0,
                                      stonecutterMaxScrollRow(stonecutterRecipeTotal));
}

bool InventoryUI::stonecutterScrollerAt(int width, int height, double cursorX, double cursorY) const {
    if (width <= 0 || height <= 0 || stonecutterRecipeTotal <= StonecutterVisibleRecipes) return false;
    const Layout layout = makeLayout(width, height, false);
    return guiRect(layout, 119.0f, 14.0f, 12.0f, 56.0f)
        .contains(static_cast<float>(cursorX), static_cast<float>(cursorY));
}

void InventoryUI::dragStonecutterScroll(int width, int height, double cursorY) {
    const int maxRow = stonecutterMaxScrollRow(stonecutterRecipeTotal);
    if (width <= 0 || height <= 0 || maxRow <= 0) return;
    const Layout layout = makeLayout(width, height, false);
    // The handle (15 high) follows the mouse over the 54 high track: 39 pixels of travel.
    const float top = guiRect(layout, 119.0f, 14.0f, 12.0f, 54.0f).y;
    const float offset = std::clamp((static_cast<float>(cursorY) - top - 7.5f * layout.s)
                                    / (39.0f * layout.s), 0.0f, 1.0f);
    stonecutterScrollRow = std::clamp(static_cast<int>(offset * static_cast<float>(maxRow) + 0.5f), 0, maxRow);
}

"""
    text = sub_once(text, r"(\nvoid InventoryUI::drawStonecutter\()",
                    lambda m: "\n" + members.rstrip("\n") + "\n" + m.group(1), "member functions")
    text = sub_once(
        text, r"(    const int hovered = stonecutterSlotAt\(width, height, cursorX, cursorY, hasStoneInput\);\n)",
        lambda m: "    stonecutterRecipeTotal = recipeCount;   // " + TAG + "\n"
        "    stonecutterScrollRow = std::min(stonecutterScrollRow, stonecutterMaxScrollRow(recipeCount));\n"
        "    const int firstRecipe = stonecutterScrollRow * 4;\n" + m.group(1), "scroll state in draw")
    text = sub_once(
        text, r"    const int shownRecipes = std::min\(recipeCount, StonecutterVisibleRecipes\);\n",
        "    const int shownRecipes = std::max(0, std::min(recipeCount - firstRecipe, StonecutterVisibleRecipes));\n",
        "visible recipes")
    text = sub_once(
        text,
        r"        for \(int recipe = 0; recipe < shownRecipes; \+\+recipe\) \{\n            drawSprite\(recipe == selected",
        "        for (int cell = 0; cell < shownRecipes; ++cell) {\n            const int recipe = firstRecipe + cell;\n            drawSprite(recipe == selected",
        "cell sprites loop")
    text = sub_once(text, r"stonecutterSlotRect\(layout, recipe \+ 2\)\);\n        \}\n    \}\n    if \(assets != nullptr\) \{",
                    "stonecutterSlotRect(layout, cell + 2));\n        }\n    }\n    if (assets != nullptr) {", "cell rect")
    text = sub_once(
        text, r"            drawSprite\(scrollerTexture, guiRect\(layout, 119\.0f, 15\.0f, 12\.0f, 15\.0f\)\);\n",
        "            const int maxRow = stonecutterMaxScrollRow(recipeCount);\n"
        "            const float scrollOffset = maxRow > 0\n"
        "                ? static_cast<float>(stonecutterScrollRow) / static_cast<float>(maxRow) : 0.0f;\n"
        "            drawSprite(scrollerTexture,\n"
        "                       guiRect(layout, 119.0f, 15.0f + 39.0f * scrollOffset, 12.0f, 15.0f));\n",
        "scroll handle position")
    text = sub_once(
        text,
        r"    if \(!hasRecipeSprites && hasStoneInput\) \{\n        const Rect selectedRect = stonecutterSlotRect\(layout, selected \+ 2\);\n"
        r"        addSlotHover\(selectedRect\.x, selectedRect\.y, slotBox\);\n    \}\n",
        "    if (!hasRecipeSprites && hasStoneInput && selected >= firstRecipe\n"
        "        && selected < firstRecipe + shownRecipes) {\n"
        "        const Rect selectedRect = stonecutterSlotRect(layout, selected - firstRecipe + 2);\n"
        "        addSlotHover(selectedRect.x, selectedRect.y, slotBox);\n    }\n", "fallback selection highlight")
    text = sub_once(
        text, r"        const Rect hoveredRect = stonecutterSlotRect\(layout, hovered\);\n",
        "        const Rect hoveredRect = stonecutterSlotRect(layout, hovered < 2 ? hovered : hovered - firstRecipe);\n",
        "fallback hover highlight")
    text = sub_once(
        text,
        r"        for \(int recipe = 0; recipe < shownRecipes; \+\+recipe\) \{\n            const Block result = stonecutterRecipeResult\(input\.type, recipe\);\n"
        r"            drawItem\(recipeItemRect\(recipe\),",
        "        for (int cell = 0; cell < shownRecipes; ++cell) {\n"
        "            const int recipe = firstRecipe + cell;\n"
        "            const Block result = stonecutterRecipeResult(input.type, recipe);\n"
        "            drawItem(recipeItemRect(cell),", "recipe items loop")
    STAGED[cpp] = text
    print("InventoryUI.cpp: patched")

# ================================================================ main.cpp
main = find_one("main.cpp", "bool stonecutterOpen")
text = main.read_text(encoding="utf-8")
if TAG in text:
    print("main.cpp: already patched")
else:
    text = sub_once(text, r"(bool stonecutterOpen = false;\n)",
                    lambda m: m.group(1) + "int stonecutterWheelRows = 0;   // " + TAG + ": wheel notches waiting to scroll the recipes\n",
                    "global wheel counter")
    text = sub_once(
        text, r"(void scrollCallback\(GLFWwindow\*, double, double yOffset\) \{\n    if \(yOffset == 0\.0\) return;\n)",
        lambda m: m.group(1) + "    if (stonecutterOpen) {   // " + TAG + "\n"
        "        stonecutterWheelRows += yOffset > 0.0 ? -1 : 1;\n        return;\n    }\n", "scroll callback")
    block = """        // STONECUTTER_SCROLL: the mouse wheel and the scroll bar of the stonecutter screen.
        static bool stonecutterScrolling = false;
        if (stonecutterOpen) {
            double scrollCursorX = 0.0;
            double scrollCursorY = 0.0;
            glfwGetCursorPos(window, &scrollCursorX, &scrollCursorY);
            int scrollFramebufferWidth = 0;
            int scrollFramebufferHeight = 0;
            glfwGetFramebufferSize(window, &scrollFramebufferWidth, &scrollFramebufferHeight);
            int scrollWindowWidth = 0;
            int scrollWindowHeight = 0;
            glfwGetWindowSize(window, &scrollWindowWidth, &scrollWindowHeight);
            if (scrollWindowWidth > 0 && scrollWindowHeight > 0) {
                scrollCursorX *= static_cast<double>(scrollFramebufferWidth) / scrollWindowWidth;
                scrollCursorY *= static_cast<double>(scrollFramebufferHeight) / scrollWindowHeight;
            }
            if (stonecutterWheelRows != 0) {
                inventoryUI.scrollStonecutter(stonecutterWheelRows);
                stonecutterWheelRows = 0;
            }
            if (leftClicked && inventoryUI.stonecutterScrollerAt(
                    scrollFramebufferWidth, scrollFramebufferHeight, scrollCursorX, scrollCursorY)) {
                stonecutterScrolling = true;
            }
            if (!leftMouseDown) stonecutterScrolling = false;
            if (stonecutterScrolling) {
                inventoryUI.dragStonecutterScroll(scrollFramebufferWidth, scrollFramebufferHeight,
                                                  scrollCursorY);
            }
        } else {
            stonecutterScrolling = false;
            stonecutterWheelRows = 0;
        }
"""
    text = sub_once(text, r"(        const bool rightClicked = rightMouseDown && !rightMouseWasDown;\n)",
                    lambda m: m.group(1) + block, "per-frame scroll block")
    text = sub_once(text, r"(\n)([ \t]*)(stonecutterOpen = true;\n)",
                    lambda m: m.group(1) + m.group(2) + m.group(3) + m.group(2) +
                    "inventoryUI.resetStonecutterScroll();   // " + TAG + "\n", "reset on open")
    STAGED[main] = text
    print("main.cpp: patched")

for path, new_text in STAGED.items():
    backup = path.with_name(path.name + ".before_stonecutter_scroll")
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
print(f"\n{len(STAGED)} file(s) written. Rebuild; to test, give the stonecutter a block with more than 12 recipes.")
