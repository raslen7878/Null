#!/usr/bin/env python3
"""
UI fix #2 for the Null/mini_voxel project:
  1. Restores the in-game hotbar slot backgrounds + selected-slot highlight.
  2. Recipe-book page buttons: use gui/page_forward(.png / _highlighted.png) and
     gui/page_backward(.png / _highlighted.png), at the vanilla positions.
     The highlighted texture is shown while the mouse is over the button.
     The button is hidden on the first/last page, like vanilla.

Run from the project root:   python3 apply_ui_fix.py
Backups: <file>.before_ui_fix.  All-or-nothing: if an anchor doesn't match once,
nothing is written.
"""
import shutil
import sys
from pathlib import Path

src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("src")
EDITS = {}

EDITS["UiAssets.hpp"] = [(
"""    GLuint recipeSlotUncraftable{0};  // slot_uncraftable.png (recipe book slot)
""",
"""    GLuint recipeSlotUncraftable{0};  // slot_uncraftable.png (recipe book slot)
    GLuint pageForward{0};              // page_forward.png (12x17)
    GLuint pageForwardHighlighted{0};   // page_forward_highlighted.png
    GLuint pageBackward{0};             // page_backward.png
    GLuint pageBackwardHighlighted{0};  // page_backward_highlighted.png
""")]

EDITS["UiAssets.cpp"] = [
("""        directory + "/../gui/slot_uncraftable.png"});
""",
"""        directory + "/../gui/slot_uncraftable.png"});
    assets.pageForward = loadFirstTexture("page_forward.png", {
        directory + "/gui/page_forward.png",
        directory + "/gui/recipe_book/page_forward.png"});
    assets.pageForwardHighlighted = loadFirstTexture("page_forward_highlighted.png", {
        directory + "/gui/page_forward_highlighted.png",
        directory + "/gui/recipe_book/page_forward_highlighted.png"});
    assets.pageBackward = loadFirstTexture("page_backward.png", {
        directory + "/gui/page_backward.png",
        directory + "/gui/recipe_book/page_backward.png"});
    assets.pageBackwardHighlighted = loadFirstTexture("page_backward_highlighted.png", {
        directory + "/gui/page_backward_highlighted.png",
        directory + "/gui/recipe_book/page_backward_highlighted.png"});
"""),
("""                               assets.recipeSlotUncraftable,
                               assets.recipeSlotCraftable};""",
"""                               assets.recipeSlotUncraftable,
                               assets.recipeSlotCraftable,
                               assets.pageForward, assets.pageForwardHighlighted,
                               assets.pageBackward, assets.pageBackwardHighlighted};"""),
]

EDITS["InventoryUI.cpp"] = [
# vanilla button positions (book is 147x166; buttons are 12x17)
("""Rect pageBackRect(const Layout& layout) { return bookGuiRect(layout, 30.0f, 149.0f, 12.0f, 15.0f); }
Rect pageForwardRect(const Layout& layout) { return bookGuiRect(layout, 105.0f, 149.0f, 12.0f, 15.0f); }""",
"""Rect pageBackRect(const Layout& layout) { return bookGuiRect(layout, 38.0f, 137.0f, 12.0f, 17.0f); }
Rect pageForwardRect(const Layout& layout) { return bookGuiRect(layout, 93.0f, 137.0f, 12.0f, 17.0f); }"""),
# textured buttons (falls back to the old drawn arrows if the PNGs are missing)
("""            arrowShape(pageBackRect(layout), false, page > 0);
            arrowShape(pageForwardRect(layout), true, page < pageCount - 1);""",
"""            const auto pageButton = [&](const Rect& r, bool forward, bool enabled) {
                if (!enabled) return;  // hidden on the first / last page, like vanilla
                const bool hovered = r.contains(cursorPixelX, cursorPixelY);
                GLuint texture = 0;
                if (assets != nullptr) {
                    texture = forward
                        ? (hovered && assets->pageForwardHighlighted != 0
                               ? assets->pageForwardHighlighted : assets->pageForward)
                        : (hovered && assets->pageBackwardHighlighted != 0
                               ? assets->pageBackwardHighlighted : assets->pageBackward);
                }
                if (texture != 0) {
                    drawVertices(width, height, uiAtlas);  // flush what is queued below it
                    addQuad(r.x, r.y, r.width, r.height, 1.0f, 1.0f, 1.0f, 1.0f, true,
                            0.0f, 0.0f, 1.0f, 1.0f);
                    drawVertices(width, height, texture);
                } else {
                    arrowShape(r, forward, true);
                }
            };
            pageButton(pageBackRect(layout), false, page > 0);
            pageButton(pageForwardRect(layout), true, page < pageCount - 1);"""),
# page label at the vanilla height, white with shadow
("""                    layout.book.y + 152.5f * s, label.c_str(), s,
                    titleR, titleR, titleR, false);""",
"""                    layout.book.y + 141.0f * s, label.c_str(), s,
                    1.0f, 1.0f, 1.0f, true);"""),
# hotbar backgrounds + selection
("""        const float hotY = hotbarY(height, size, false);
for (int index = 0;""",
"""        const float hotY = hotbarY(height, size, false);
        for (int slotIndex = 0; slotIndex < static_cast<int>(Inventory::HotbarSlotCount);
             ++slotIndex) {
            addSlot(left + static_cast<float>(slotIndex) * (size + gap), hotY,
                    static_cast<float>(size),
                    static_cast<std::size_t>(slotIndex) == inventory.selectedHotbar());
        }
for (int index = 0;"""),
]

texts = {}
for name, edits in EDITS.items():
    path = src / name
    if not path.is_file():
        sys.exit(f"ERROR: {path} not found (run from the project root or pass the src path)")
    text = path.read_text(encoding="utf-8")
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            sys.exit(f"ERROR: in {name} an anchor matched {n} times (expected 1):\n{old[:140]}...\n"
                     "Nothing was changed. Send me this file again.")
        text = text.replace(old, new)
    texts[name] = text

for name, text in texts.items():
    path = src / name
    shutil.copy2(path, str(path) + ".before_ui_fix")
    path.write_text(text, encoding="utf-8")
    print("patched", path)
print("Done. Rebuild: cmake --build build")
