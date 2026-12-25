#!/usr/bin/env python3
"""
Recipe-book button: load the real textures gui/button.png and
gui/button_highlighted.png directly (20x18, no atlas squashing).
If they are missing, the old atlas tile is used as a fallback.

Run from the project root (after apply_ui_fix.py):  python3 apply_button_fix.py
Backups: <file>.before_button_fix. All-or-nothing.
"""
import shutil
import sys
from pathlib import Path

src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("src")
EDITS = {}

EDITS["UiAssets.hpp"] = [(
"""    GLuint pageBackwardHighlighted{0};  // page_backward_highlighted.png
""",
"""    GLuint pageBackwardHighlighted{0};  // page_backward_highlighted.png
    GLuint bookButton{0};               // button.png (recipe book toggle, 20x18)
    GLuint bookButtonHighlighted{0};    // button_highlighted.png
""")]

EDITS["UiAssets.cpp"] = [
("""        directory + "/gui/recipe_book/page_backward_highlighted.png"});
""",
"""        directory + "/gui/recipe_book/page_backward_highlighted.png"});
    assets.bookButton = loadFirstTexture("button.png", {
        directory + "/gui/button.png",
        directory + "/gui/recipe_book/button.png"});
    assets.bookButtonHighlighted = loadFirstTexture("button_highlighted.png", {
        directory + "/gui/button_highlighted.png",
        directory + "/gui/recipe_book/button_highlighted.png"});
"""),
("""assets.pageBackward, assets.pageBackwardHighlighted};""",
"""assets.pageBackward, assets.pageBackwardHighlighted,
                               assets.bookButton, assets.bookButtonHighlighted};"""),
]

EDITS["InventoryUI.cpp"] = [(
"""        const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(tile);
        addQuad(button.x, button.y, button.width, button.height,
                1.0f, 1.0f, 1.0f, 1.0f, true, uv.u0, uv.vTop, uv.u1, uv.vBottom);
    }
""",
"""        const bool lit = bookOpen || buttonHovered;
        const GLuint buttonTexture = assets == nullptr ? 0
            : (lit && assets->bookButtonHighlighted != 0 ? assets->bookButtonHighlighted
                                                         : assets->bookButton);
        if (buttonTexture != 0) {
            drawVertices(width, height, uiAtlas);  // flush what is queued below it
            addQuad(button.x, button.y, button.width, button.height,
                    1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
            drawVertices(width, height, buttonTexture);
        } else {
            const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(tile);
            addQuad(button.x, button.y, button.width, button.height,
                    1.0f, 1.0f, 1.0f, 1.0f, true, uv.u0, uv.vTop, uv.u1, uv.vBottom);
        }
    }
""")]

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
    shutil.copy2(path, str(path) + ".before_button_fix")
    path.write_text(text, encoding="utf-8")
    print("patched", path)
print("Done. Rebuild: cmake --build build")
