#!/usr/bin/env python3
"""apply_pointed_dripstone_icons.py - a flat icon and a flat dropped item for pointed dripstone.

    python3 apply_pointed_dripstone_icons.py --dry-run     (checks every patch, writes nothing)
    python3 apply_pointed_dripstone_icons.py               (patches)
    python3 apply_pointed_dripstone_icons.py --revert

Run after apply_pointed_dripstone_item.py. Without this, the item would be drawn like a block:
an isometric cube in the inventory and a spinning cube on the ground, with the plant-like
texture of the stalagmite on all six faces.

  * Inventory, hotbar, crafting and chest screens (InventoryUI.cpp, addBlockIcon): the item is a
    flat 16x16 sprite taken from the block atlas tile of the stalagmite tip, like a flower or a
    craft item, instead of a cube.
  * On the ground (DroppedItems): the item is a thin slab of small cubes cut from the same tile,
    one per opaque pixel, exactly like your tools, armor and materials (VOXEL_ITEMS). The model
    reads the block atlas (assets/textures/atlas.png, or MINI_VOXEL_BLOCK_ATLAS) once at start;
    if the atlas does not have the size the code expects (regenerate it with generate_atlas.py),
    the dropped item keeps the cube.

Touches: src/InventoryUI.cpp, src/DroppedItems.hpp, src/DroppedItems.cpp
Backups: <file>.before_pointed_icons
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

MARK = "DRIPSTONE_ITEM"
BACKUP_SUFFIX = ".before_pointed_icons"


def find(name, must_contain=None):
    direct = Path("src") / name
    candidates = [direct] if direct.exists() else []
    if not candidates:
        candidates = sorted(p for p in Path(".").rglob(name)
                            if "build" not in p.parts and not any(part.startswith(".") for part in p.parts))
    if must_contain:
        candidates = [c for c in candidates
                      if must_contain in c.read_text(encoding="utf-8", errors="ignore")]
    return candidates[0] if candidates else None


ICON_CODE = '''    if (isPointedDripstone(%(block)s)) {   // DRIPSTONE_ITEM: a flat sprite, not a cube
        const AtlasUvRect spriteUv = TextureAtlasLayout::blockTileUv(
            static_cast<int>(Chunk::textureForBlock(Block::PointedDripstoneUpTip, 0)));
        const float spriteInset = %(size)s * IconInset;
        const float spriteSpan = %(size)s * IconSpan;
        const Pt spriteCorners[4] = {
            {%(x)s + spriteInset, %(y)s + spriteInset},
            {%(x)s + spriteInset + spriteSpan, %(y)s + spriteInset},
            {%(x)s + spriteInset + spriteSpan, %(y)s + spriteInset + spriteSpan},
            {%(x)s + spriteInset, %(y)s + spriteInset + spriteSpan}};
        appendPoly(blockVertices, spriteCorners, Uv{spriteUv.u0, spriteUv.vTop, spriteUv.u1, spriteUv.vBottom},
                   1.0f, 1.0f, 1.0f, iconAlpha, true);
        return;
    }
'''

SLAB_CODE = '''    // DRIPSTONE_ITEM: pointed dripstone is a flat item: a slab of small cubes cut from the block
    // tile of the stalagmite tip (the block atlas is read once, here).
    {
        const char* configuredBlockAtlas = std::getenv("MINI_VOXEL_BLOCK_ATLAS");
        const std::filesystem::path blockAtlasPath = configuredBlockAtlas != nullptr
            ? std::filesystem::path(configuredBlockAtlas)
            : std::filesystem::path("assets/textures/atlas.png");
        LoadedImage blockAtlasImage;
        if (std::filesystem::exists(blockAtlasPath, ignored)
            && loadPngRgba(blockAtlasPath.string(), blockAtlasImage)
            && blockAtlasImage.width == TextureAtlasLayout::BlockWidth
            && blockAtlasImage.height == TextureAtlasLayout::BlockHeight) {
            const int tile = static_cast<int>(
                Chunk::textureForBlock(Block::PointedDripstoneUpTip, 0));
            const int column = tile % TextureAtlasLayout::BlockColumns;
            const int row = tile / TextureAtlasLayout::BlockColumns;
            const GLuint texture = createTexture(blockAtlasImage);
            if (texture != 0
                && !upload(pointedDripstoneVoxel,
                           buildIconSlab(blockAtlasImage,
                                         column * TextureAtlasLayout::BlockCellSize
                                             + TextureAtlasLayout::BlockPadding,
                                         row * TextureAtlasLayout::BlockCellSize
                                             + TextureAtlasLayout::BlockPadding,
                                         TextureAtlasLayout::BlockTileSize,
                                         TextureAtlasLayout::BlockTileSize),
                           texture)) {
                glDeleteTextures(1, &texture);
            }
        } else {
            std::cerr << "Voxel items: the block atlas is missing or has another size, pointed "
                         "dripstone keeps the cube model\\n";
        }
    }
'''


class PatchError(Exception):
    pass


class Patch:
    def __init__(self, path):
        self.path = Path(path)
        self.text = self.path.read_text(encoding="utf-8")

    def replace(self, old, new, label):
        count = self.text.count(old)
        if count != 1:
            raise PatchError("%s: anchor '%s' found %d times (expected exactly 1)"
                             % (self.path.name, label, count))
        self.text = self.text.replace(old, new, 1)

    def write(self):
        backup = self.path.with_name(self.path.name + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(self.path, backup)
        self.path.write_text(self.text, encoding="utf-8")


def collect(failures, action):
    try:
        action()
    except PatchError as error:
        failures.append(str(error))


def patch_ui(patch, failures):
    header = re.search(r"void\s+InventoryUI::addBlockIcon\s*\(\s*float\s+(\w+)\s*,\s*float\s+(\w+)\s*,"
                       r"\s*float\s+(\w+)\s*,\s*Block\s+(\w+)\s*\)\s*\{\n", patch.text)
    if header is None:
        failures.append("InventoryUI.cpp: InventoryUI::addBlockIcon(float, float, float, Block) not found")
        return
    if "a flat sprite, not a cube" in patch.text:
        return
    x, y, size, block = header.groups()
    patch.text = (patch.text[:header.end()]
                  + ICON_CODE % {"x": x, "y": y, "size": size, "block": block}
                  + patch.text[header.end():])


def patch_dropped(hpp, cpp, failures):
    collect(failures, lambda: hpp.replace(
        "    std::array<VoxelModel, static_cast<std::size_t>(CraftItem::Count)> craftVoxels{};\n",
        "    std::array<VoxelModel, static_cast<std::size_t>(CraftItem::Count)> craftVoxels{};\n"
        "    VoxelModel pointedDripstoneVoxel;   // DRIPSTONE_ITEM\n",
        "craftVoxels member"))
    collect(failures, lambda: cpp.replace(
        "    for (VoxelModel& model : craftVoxels) release(model);\n}\n",
        "    for (VoxelModel& model : craftVoxels) release(model);\n"
        "    release(pointedDripstoneVoxel);   // DRIPSTONE_ITEM\n}\n",
        "releaseVoxelModels"))
    collect(failures, lambda: cpp.replace(
        "        fromFiles(armorVoxels[static_cast<std::size_t>(armorId)], armorIconNames(armor));\n    }\n}\n",
        "        fromFiles(armorVoxels[static_cast<std::size_t>(armorId)], armorIconNames(armor));\n    }\n"
        + SLAB_CODE + "}\n",
        "end of buildVoxelModels"))
    collect(failures, lambda: cpp.replace(
        "        if (index < craftVoxels.size()) model = &craftVoxels[index];\n    }\n",
        "        if (index < craftVoxels.size()) model = &craftVoxels[index];\n"
        "    } else if (isPointedDripstone(item.type)) {   // DRIPSTONE_ITEM\n"
        "        model = &pointedDripstoneVoxel;\n    }\n",
        "voxelModelFor"))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()

    ui_path = find("InventoryUI.cpp", "addBlockIcon")
    hpp_path = find("DroppedItems.hpp", "craftVoxels")
    cpp_path = find("DroppedItems.cpp", "buildVoxelModels")
    for label, path in (("InventoryUI.cpp", ui_path), ("DroppedItems.hpp", hpp_path),
                        ("DroppedItems.cpp", cpp_path)):
        if path is None:
            print("ERROR: %s not found - run from the project root" % label)
            return 1
    targets = [ui_path, hpp_path, cpp_path]

    if args.revert:
        count = 0
        for path in targets:
            backup = path.with_name(path.name + BACKUP_SUFFIX)
            if backup.exists():
                shutil.copy2(backup, path)
                print("restored %s" % path)
                count += 1
        print("%d file(s) restored." % count)
        return 0

    ui, hpp, cpp = Patch(ui_path), Patch(hpp_path), Patch(cpp_path)
    if MARK in cpp.text and "pointedDripstoneVoxel" in hpp.text:
        print("Already applied, nothing to do.")
        return 0

    failures = []
    patch_ui(ui, failures)
    patch_dropped(hpp, cpp, failures)
    if failures:
        print("ERROR: these anchors do not match your files:\n    - " + "\n    - ".join(failures)
              + "\nNothing was written. Send me the output of:\n"
                "  grep -n -A6 \"addBlockIcon\\|craftVoxels\\|armorIconNames(armor));\" "
                "src/InventoryUI.cpp src/DroppedItems.hpp src/DroppedItems.cpp")
        return 1

    if args.dry_run:
        print("All patches apply cleanly. Nothing was written.")
        return 0

    for patch in (ui, hpp, cpp):
        patch.write()
        print("patched %s" % patch.path)
    print("Rebuild. Regenerate the block atlas first if you have not (python3 generate_atlas.py): the "
          "dropped item reads assets/textures/atlas.png and expects its new size.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
