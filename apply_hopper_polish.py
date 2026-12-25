#!/usr/bin/env python3
"""HOPPER_POLISH: (1) the hopper faces like in vanilla when placed, (2) the real gui/hopper.png panel.

  * BlockInteraction.cpp : the spout points away from the clicked side and never up
        click the top / bottom of a block   -> spout down
        click the side of a chest / furnace -> spout points INTO that block
        (so a hopper placed beside a chest feeds it; a hopper on top of a chest drains it)
  * InventoryUI.hpp/.cpp : the hopper screen draws assets/textures/gui/hopper.png (176 x 133 at the
        top-left of the file, as in vanilla); without the file it keeps the plain panel

Run from the project root, AFTER apply_hopper_ui.py:   python3 apply_hopper_polish.py [--root DIR]
All-or-nothing. Backups: <file>.before_hopper_polish.
"""
import argparse
import pathlib
import shutil
import sys

TAG = "HOPPER_POLISH"
EDITS = {}


def fail(message):
    raise SystemExit("apply_hopper_polish.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


# ------------------------------------------------------------------ BlockInteraction.cpp
edit("BlockInteraction.cpp",
     "    // REDSTONE_PISTON_PLACE: the piston faces the clicked side (face order: -x +x top bottom -z +z)\n",
     "    // HOPPER_POLISH: the spout points away from the clicked side, and never up (face order:\n"
     "    // -x +x top bottom -z +z; hopper facing: 0 down 1 north 2 east 3 south 4 west)\n"
     "    if (redstone::isHopper(placementBlock)) {\n"
     "        constexpr int hopperFacingOfFace[6] = {2, 4, 0, 0, 3, 1};\n"
     "        placementBlock = redstone::hopperBlock(hopperFacingOfFace[static_cast<int>(hit.face)]);\n"
     "    }\n"
     "    // REDSTONE_PISTON_PLACE: the piston faces the clicked side (face order: -x +x top bottom -z +z)\n")

# ------------------------------------------------------------------ InventoryUI.hpp / .cpp
edit("InventoryUI.hpp",
     "    bool nautilusPanelTried{false};\n",
     "    bool nautilusPanelTried{false};\n"
     "    GLuint hopperPanel{0};   // HOPPER_POLISH: gui/hopper.png (loaded on first use)\n"
     "    bool hopperPanelTried{false};\n"
     "    int hopperPanelSize[2]{0, 0};\n")
edit("InventoryUI.cpp",
     "    nautilusPanelTried = false;\n"
     "    if (vbo != 0) glDeleteBuffers(1, &vbo);\n",
     "    nautilusPanelTried = false;\n"
     "    if (hopperPanel != 0) {   // HOPPER_POLISH\n"
     "        glDeleteTextures(1, &hopperPanel);\n"
     "        hopperPanel = 0;\n"
     "    }\n"
     "    hopperPanelTried = false;\n"
     "    if (vbo != 0) glDeleteBuffers(1, &vbo);\n")
edit("InventoryUI.cpp",
     "    if (dispenserMode) addPanel(layout.panel.x, layout.panel.y, layout.panel.width, 166.0f * s, s);   // REDSTONE_DISPENSER_UI\n"
     "    else addPanel(layout.panel.x, layout.panel.y + 33.0f * s, layout.panel.width, 133.0f * s, s);\n"
     "    for (int index = 0; index < hopperSlots; ++index) {\n"
     "        const Rect r = hopperSlotRect(layout, index, dispenserMode);\n"
     "        addInsetSlot(r.x, r.y, slotBox);\n"
     "    }\n"
     "    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {\n"
     "        const Rect r = mainSlotRect(layout, index);\n"
     "        addInsetSlot(r.x, r.y, slotBox);\n"
     "    }\n"
     "    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {\n"
     "        const Rect r = hotbarSlotRect(layout, column);\n"
     "        addInsetSlot(r.x, r.y, slotBox);\n"
     "    }\n",
     "    // HOPPER_POLISH: gui/hopper.png (176 x 133, top-left of the file) replaces the plain panel and\n"
     "    // its slot frames; the dispenser / dropper screen keeps the plain one.\n"
     "    if (!dispenserMode && !hopperPanelTried) {\n"
     "        hopperPanelTried = true;\n"
     "        LoadedImage image;\n"
     "        if (loadPngRgba(\"assets/textures/gui/hopper.png\", image)) {\n"
     "            hopperPanel = createTexture(image);\n"
     "            hopperPanelSize[0] = image.width;\n"
     "            hopperPanelSize[1] = image.height;\n"
     "        }\n"
     "    }\n"
     "    const bool hopperTextured = !dispenserMode && hopperPanel != 0;\n"
     "    if (hopperTextured) {\n"
     "        drawVertices(width, height, uiAtlas);   // the dark overlay first\n"
     "        const float imageWidth = static_cast<float>(std::max(1, hopperPanelSize[0]));\n"
     "        const float imageHeight = static_cast<float>(std::max(1, hopperPanelSize[1]));\n"
     "        addQuad(layout.panel.x, layout.panel.y + 33.0f * s, layout.panel.width, 133.0f * s,\n"
     "                1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f,\n"
     "                176.0f / imageWidth, 133.0f / imageHeight);\n"
     "        drawVertices(width, height, hopperPanel);\n"
     "    } else {\n"
     "    if (dispenserMode) addPanel(layout.panel.x, layout.panel.y, layout.panel.width, 166.0f * s, s);   // REDSTONE_DISPENSER_UI\n"
     "    else addPanel(layout.panel.x, layout.panel.y + 33.0f * s, layout.panel.width, 133.0f * s, s);\n"
     "    for (int index = 0; index < hopperSlots; ++index) {\n"
     "        const Rect r = hopperSlotRect(layout, index, dispenserMode);\n"
     "        addInsetSlot(r.x, r.y, slotBox);\n"
     "    }\n"
     "    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {\n"
     "        const Rect r = mainSlotRect(layout, index);\n"
     "        addInsetSlot(r.x, r.y, slotBox);\n"
     "    }\n"
     "    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {\n"
     "        const Rect r = hotbarSlotRect(layout, column);\n"
     "        addInsetSlot(r.x, r.y, slotBox);\n"
     "    }\n"
     "    }\n")


def find_file(root, name):
    direct = root / "src" / name
    if direct.is_file():
        return direct
    hits = [p for p in root.rglob(name) if p.is_file()
            and not any(part in ("tests", "tools", "build", "build_asan", "end", "nether", ".git")
                        for part in p.parts)]
    if len(hits) == 1:
        return hits[0]
    fail(f"could not find a unique {name} under {root} (found {len(hits)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    root = pathlib.Path(parser.parse_args().root).resolve()
    if "HOPPER_UI" not in find_file(root, "InventoryUI.cpp").read_text(encoding="utf-8"):
        fail("InventoryUI.cpp has no HOPPER_UI: run apply_hopper_ui.py first")
    results = {}
    for name, functions in EDITS.items():
        path = find_file(root, name)
        text = path.read_text(encoding="utf-8")
        if TAG in text:
            print(f"{path}: already patched, skipping")
            continue
        for function in functions:
            text = function(text)
        results[path] = text
    for path, text in results.items():
        backup = path.with_name(path.name + ".before_hopper_polish")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    print("Done. Rebuild: hoppers placed beside a chest now point into it; the hopper screen uses hopper.png.")


if __name__ == "__main__":
    sys.exit(main())
