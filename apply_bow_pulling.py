#!/usr/bin/env python3
# BOW_PULLING: the bow in the third-person avatar's hand changes picture while you draw it
# (the same three drawing pictures as the first-person hand: BowPulling0/1/2).
#   - DroppedItems builds 3 extra icon models from the ui atlas
#   - drawHeld() gets a bowFrame argument (0 = not drawing, 1..3 = pulling picture)
#   - main.cpp passes bowHandFrame
# Run from the project root (after apply_item_in_hand.py):
#   python3 apply_bow_pulling.py
# Backups: <file>.bak_bow_pulling
import os
import shutil
import sys

SKIP_DIRS = {".git", "build", "assets", "decompiled", "node_modules", "__pycache__"}


def read(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def backup(path):
    target = path + ".bak_bow_pulling"
    if not os.path.exists(target):
        shutil.copy2(path, target)


def pick(name, must_contain):
    hits = []
    for folder, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        if name in files:
            path = os.path.join(folder, name)
            if must_contain in read(path):
                hits.append(path)
    if len(hits) != 1:
        print("ERROR: expected exactly one %s containing %r, found %s" % (name, must_contain, hits))
        print("       (run apply_item_in_hand.py first)")
        sys.exit(1)
    return hits[0]


def patch(path, edits, done_marker):
    text = read(path)
    if done_marker in text:
        print("already patched:", path)
        return
    for label, old, new in edits:
        if text.count(old) != 1:
            print("ERROR: anchor '%s' not found exactly once in %s. Nothing changed there." % (label, path))
            sys.exit(1)
        text = text.replace(old, new)
    backup(path)
    write(path, text)
    print("patched", path)


HPP_EDITS = [
    ("member",
     "    std::array<VoxelModel, static_cast<std::size_t>(CraftItem::Count)> craftVoxels{};\n",
     "    std::array<VoxelModel, static_cast<std::size_t>(CraftItem::Count)> craftVoxels{};\n"
     "    std::array<VoxelModel, 3> bowPullingVoxels{}; // BOW_PULLING: the three drawing pictures\n"),
    ("signature",
     "                  GLuint uiAtlas, const ItemStack& stack, const Mat4& armModel) const;\n",
     "                  GLuint uiAtlas, const ItemStack& stack, const Mat4& armModel,\n"
     "                  int bowFrame = 0) const; // bowFrame: 0 = idle, 1..3 = pulling picture\n"),
]

CPP_EDITS = [
    ("release",
     "    for (VoxelModel& model : craftVoxels)\n        release(model);\n",
     "    for (VoxelModel& model : craftVoxels)\n        release(model);\n"
     "    for (VoxelModel& model : bowPullingVoxels) // BOW_PULLING\n        release(model);\n"),
    ("build",
     "    } else {\n        std::cerr << \"Voxel items: ui atlas not readable, materials keep the flat model\\n\";\n",
     "        // BOW_PULLING: the bow's three drawing pictures (the plain bow is built above)\n"
     "        const UiTextureTile pullingTiles[3] = {UiTextureTile::BowPulling0,\n"
     "                                               UiTextureTile::BowPulling1,\n"
     "                                               UiTextureTile::BowPulling2};\n"
     "        for (std::size_t pulling = 0; pulling < 3; ++pulling) {\n"
     "            const int tile = static_cast<int>(pullingTiles[pulling]);\n"
     "            const int column = tile % TextureAtlasLayout::UiColumns;\n"
     "            const int row = tile / TextureAtlasLayout::UiColumns;\n"
     "            upload(bowPullingVoxels[pulling],\n"
     "                   buildIconSlab(\n"
     "                       atlasImage,\n"
     "                       column * TextureAtlasLayout::UiCellSize + TextureAtlasLayout::UiPadding,\n"
     "                       row * TextureAtlasLayout::UiCellSize + TextureAtlasLayout::UiPadding,\n"
     "                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiTileSize),\n"
     "                   0);\n"
     "        }\n"
     "    } else {\n        std::cerr << \"Voxel items: ui atlas not readable, materials keep the flat model\\n\";\n"),
    ("signature",
     "                            const Mat4& armModel) const {\n",
     "                            const Mat4& armModel, int bowFrame) const {\n"),
    ("use",
     "    if (item.craftItem == CraftItem::Bow)\n        display = Display::Bow;\n",
     "    if (item.craftItem == CraftItem::Bow) {\n"
     "        display = Display::Bow;\n"
     "        if (bowFrame >= 1 && bowFrame <= 3) { // BOW_PULLING: the drawing picture\n"
     "            const VoxelModel& pulling = bowPullingVoxels[static_cast<std::size_t>(bowFrame - 1)];\n"
     "            if (pulling.vao != 0) {\n"
     "                vao = pulling.vao;\n"
     "                vertexCount = pulling.count;\n"
     "                texture = pulling.texture != 0 ? pulling.texture : uiAtlas;\n"
     "            }\n"
     "        }\n"
     "    }\n"),
]

MAIN_EDITS = [
    ("main",
     "                                              inventory.selectedStack(), handArmModel);\n",
     "                                              inventory.selectedStack(), handArmModel,\n"
     "                                              bowHandFrame); // BOW_PULLING\n"),
]


def main():
    dropped_hpp = pick("DroppedItems.hpp", "drawHeld")
    dropped_cpp = pick("DroppedItems.cpp", "DroppedItems::drawHeld")
    main_cpp = pick("main.cpp", "droppedItems.drawHeld(")
    patch(dropped_hpp, HPP_EDITS, "bowPullingVoxels")
    patch(dropped_cpp, CPP_EDITS, "bowPullingVoxels")
    patch(main_cpp, MAIN_EDITS, "BOW_PULLING")
    print("\nDone. Rebuild, hold a bow with arrows in third person and draw it.")


if __name__ == "__main__":
    main()
