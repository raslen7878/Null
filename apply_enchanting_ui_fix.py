#!/usr/bin/env python3
"""
apply_enchanting_ui_fix.py

Fixes the Enchanting Table screen so it matches gui/enchanting_table/enchanting_table.png:
  * lapis slot moved to (34,46) next to the item slot (14,46)   [was (15,66)]
  * slot rectangles use the outer border coordinates (1px shift fixed)
  * offer buttons at y = 14 + 19*i                              [was 15 + 19*i]
  * the book no longer overlaps the lapis slot
  * level_1..3 icons (and *_disabled) are loaded and drawn on the buttons
  * offer text starts after the icon; the level cost is right-aligned
  * the book and the slot hover highlight were queued and then thrown away by
    drawSprite()'s vertices.clear(); they are now flushed before the buttons

Usage (from the folder that contains src/):
    python apply_enchanting_ui_fix.py            # patches src/
    python apply_enchanting_ui_fix.py path/to/src
    python apply_enchanting_ui_fix.py --dry-run

Backups are written next to each file as *.bak_enchant. Safe to run twice
(already-patched files are detected and skipped).
"""
import shutil
import sys
from pathlib import Path

MARKER = "ENCHANT_UI_FIX"


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"[FAIL] {label}: expected 1 match, found {count}")
    return text.replace(old, new, 1)


# --------------------------------------------------------------------------- #
def patch_hpp(text):
    if MARKER in text:
        return text
    return replace_once(
        text,
        "    GLuint enchantmentSlotHighlighted{0}; // gui/enchanting_table/enchantment_slot_highlighted.png\n",
        "    GLuint enchantmentSlotHighlighted{0}; // gui/enchanting_table/enchantment_slot_highlighted.png\n"
        "    // ENCHANT_UI_FIX: gui/enchanting_table/level_1..3(.png / _disabled.png), 16x16\n"
        "    std::array<GLuint, 3> enchantLevelIcons{};\n"
        "    std::array<GLuint, 3> enchantLevelIconsDisabled{};\n",
        "UiAssets.hpp members",
    )


def patch_assets_cpp(text):
    if MARKER in text:
        return text
    anchor = (
        '    assets.enchantmentSlotHighlighted = loadFirstTexture("highlighted enchantment slot", {\n'
        '        directory + "/gui/enchanting_table/enchantment_slot_highlighted.png"});\n'
    )
    load = (
        "    // ENCHANT_UI_FIX: lapis-cost icons drawn on the three offer buttons\n"
        "    for (int level = 1; level <= 3; ++level) {\n"
        '        const std::string base = directory + "/gui/enchanting_table/level_"\n'
        "            + std::to_string(level);\n"
        '        assets.enchantLevelIcons[static_cast<std::size_t>(level - 1)] =\n'
        '            loadFirstTexture("enchantment level icon", {base + ".png"});\n'
        '        assets.enchantLevelIconsDisabled[static_cast<std::size_t>(level - 1)] =\n'
        '            loadFirstTexture("disabled enchantment level icon", {base + "_disabled.png"});\n'
        "    }\n"
    )
    text = replace_once(text, anchor, anchor + load, "UiAssets.cpp load")

    old = "    assets = UiAssets{};\n}\n"
    new = (
        "    // ENCHANT_UI_FIX\n"
        "    for (const auto* icons : {&assets.enchantLevelIcons, &assets.enchantLevelIconsDisabled}) {\n"
        "        for (GLuint texture : *icons) {\n"
        "            if (texture != 0) glDeleteTextures(1, &texture);\n"
        "        }\n"
        "    }\n"
        "    assets = UiAssets{};\n}\n"
    )
    return replace_once(text, old, new, "UiAssets.cpp release")


def patch_inventory_cpp(text):
    if "ENCHANT_UI_FIX: outer slot borders" not in text:
        text = patch_inventory_layout(text)
    if "ENCHANT_UI_FIX_FLUSH" not in text:
        text = replace_once(
            text,
            "    const auto drawSprite = [&](GLuint texture, Rect rect) {\n"
            "        if (texture == 0) return;\n",
            "    // ENCHANT_UI_FIX_FLUSH: draw the book / hover quads queued above before\n"
            "    // drawSprite() starts clearing `vertices` for every button sprite.\n"
            "    drawVertices(width, height, uiAtlas);\n"
            "    const auto drawSprite = [&](GLuint texture, Rect rect) {\n"
            "        if (texture == 0) return;\n",
            "flush before sprites",
        )
    return text


def patch_inventory_layout(text):
    # 1) hit-testing -------------------------------------------------------- #
    text = replace_once(
        text,
        "    if (guiRect(layout, 15.0f, 47.0f, 18.0f, 18.0f).contains(x, y)) return 0;\n"
        "    if (guiRect(layout, 15.0f, 66.0f, 18.0f, 18.0f).contains(x, y)) return 1;\n"
        "    for (int offer = 0; offer < 3; ++offer) {\n"
        "        if (guiRect(layout, 60.0f, 15.0f + 19.0f * offer, 108.0f, 19.0f)\n",
        "    // ENCHANT_UI_FIX: outer slot borders of enchanting_table.png\n"
        "    if (guiRect(layout, 14.0f, 46.0f, 18.0f, 18.0f).contains(x, y)) return 0;\n"
        "    if (guiRect(layout, 34.0f, 46.0f, 18.0f, 18.0f).contains(x, y)) return 1;\n"
        "    for (int offer = 0; offer < 3; ++offer) {\n"
        "        if (guiRect(layout, 60.0f, 14.0f + 19.0f * offer, 108.0f, 19.0f)\n",
        "enchantingTableSlotAt",
    )

    # 2) slot rectangles used while drawing ---------------------------------- #
    text = replace_once(
        text,
        "        return guiRect(layout, slot == 0 ? 15.0f : 15.0f,\n"
        "                       slot == 0 ? 47.0f : 66.0f, 18.0f, 18.0f);\n",
        "        return guiRect(layout, slot == 0 ? 14.0f : 34.0f, 46.0f, 18.0f, 18.0f);\n",
        "itemRect",
    )

    # 3) procedural fallback panel (no texture) ------------------------------ #
    text = replace_once(
        text,
        "        addInsetSlot(panelX + 15.0f * s, panelY + 47.0f * s, 18.0f * s);\n"
        "        addInsetSlot(panelX + 15.0f * s, panelY + 66.0f * s, 18.0f * s);\n",
        "        addInsetSlot(panelX + 14.0f * s, panelY + 46.0f * s, 18.0f * s);\n"
        "        addInsetSlot(panelX + 34.0f * s, panelY + 46.0f * s, 18.0f * s);\n",
        "fallback slots",
    )

    # 4) book position -------------------------------------------------------- #
    text = replace_once(
        text,
        "    // Keep the book in the narrow space between the two input slots and offers.\n",
        "    // ENCHANT_UI_FIX: the book lives above the two input slots (x 8..58, y 16..44).\n",
        "book comment",
    )
    text = replace_once(
        text,
        "    const float bookY = panelY + (36.0f + std::sin(bookPhase * 1.8f) * 1.0f) * s;\n"
        "    addCraftItemIcon(panelX + 38.0f * s, bookY, 20.0f * s, CraftItem::Book);\n",
        "    const float bookY = panelY + (16.0f + std::sin(bookPhase * 1.8f) * 1.0f) * s;\n"
        "    addCraftItemIcon(panelX + 18.0f * s, bookY, 28.0f * s, CraftItem::Book);\n",
        "book position",
    )

    # 5) offer buttons + level icons ------------------------------------------ #
    text = replace_once(
        text,
        "        const Rect rect = guiRect(layout, 60.0f, 15.0f + 19.0f * index,\n"
        "                                  108.0f, 19.0f);\n",
        "        const Rect rect = guiRect(layout, 60.0f, 14.0f + 19.0f * index,\n"
        "                                  108.0f, 19.0f);\n",
        "button rect",
    )
    text = replace_once(
        text,
        "        drawSprite(texture, rect);\n"
        "        if (!active && texture == 0) {\n",
        "        drawSprite(texture, rect);\n"
        "        if (assets != nullptr) {\n"
        "            const auto i = static_cast<std::size_t>(index);\n"
        "            drawSprite(active ? assets->enchantLevelIcons[i]\n"
        "                              : assets->enchantLevelIconsDisabled[i],\n"
        "                       guiRect(layout, 61.0f, 15.0f + 19.0f * index, 16.0f, 16.0f));\n"
        "        }\n"
        "        if (!active && texture == 0) {\n",
        "level icons",
    )

    # 6) offer text ------------------------------------------------------------ #
    text = replace_once(
        text,
        "        const float x = panelX + 64.0f * s;\n"
        "        const float y = panelY + (20.0f + 19.0f * index) * s;\n"
        "        const std::string label = std::string(offerName(offer.choice)) + \" \"\n"
        "            + roman(offer.enchantmentLevel) + \"  \" + std::to_string(offer.levelCost);\n"
        "        addText(x, y, label.c_str(), s, 0.3f, 0.95f, 0.35f, true);\n",
        "        // ENCHANT_UI_FIX: name after the 16px icon, level cost right-aligned\n"
        "        const float x = panelX + 80.0f * s;\n"
        "        const float y = panelY + (19.0f + 19.0f * index) * s;\n"
        "        const std::string label = std::string(offerName(offer.choice)) + \" \"\n"
        "            + roman(offer.enchantmentLevel);\n"
        "        const std::string cost = std::to_string(offer.levelCost);\n"
        "        addText(x, y, label.c_str(), s, 1.0f, 1.0f, 1.0f, true);\n"
        "        addText(panelX + 165.0f * s - textWidth(cost, s), y, cost.c_str(), s,\n"
        "                0.3f, 0.95f, 0.35f, true);\n",
        "offer text",
    )
    return text


# --------------------------------------------------------------------------- #
def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    src = Path(args[0]) if args else Path("src")
    jobs = [
        ("UiAssets.hpp", patch_hpp),
        ("UiAssets.cpp", patch_assets_cpp),
        ("InventoryUI.cpp", patch_inventory_cpp),
    ]
    results = {}
    for name, fn in jobs:
        path = src / name
        if not path.is_file():
            raise SystemExit(f"[FAIL] not found: {path}")
        original = path.read_text(encoding="utf-8")
        patched = fn(original)                      # raises before writing anything
        if patched == original:
            print(f"[skip] {name}: already patched")
            continue
        results[path] = (original, patched)

    for path, (original, patched) in results.items():
        if dry:
            print(f"[dry-run] {path.name}: OK ({len(patched) - len(original):+d} chars)")
            continue
        shutil.copyfile(path, str(path) + ".bak_enchant")
        path.write_text(patched, encoding="utf-8")
        print(f"[ok] patched {path}")
    if not dry and results:
        print("Done. Rebuild the project; backups are *.bak_enchant")


if __name__ == "__main__":
    main()
