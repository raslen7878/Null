#!/usr/bin/env python3
"""apply_pointed_dripstone_item.py - pointed dripstone as an item: it drops and can be placed.

    python3 apply_pointed_dripstone_item.py --dry-run     (checks every patch, writes nothing)
    python3 apply_pointed_dripstone_item.py               (patches)
    python3 apply_pointed_dripstone_item.py --revert

Run after apply_pointed_dripstone_v2.py (and, for the sounds and effects, the other dripstone
scripts). It does not need them to compile, but it needs the five shapes.

THE ITEM
  One item, "Pointed Dripstone", is stored in the inventory as Block::PointedDripstoneUpTip; the
  shape and the direction are decided when it is placed. It stacks like a block.

STAGE A - BlockInteraction.cpp (the game logic; the file is patched completely)
  * Breaking: every cell of pointed dripstone that goes (the one you mine, the cells above a
    stalagmite or below a stalactite that lose their support, and a whole column when the block it
    grows from is broken) drops ONE item, like Minecraft.
  * Placing: the tip points away from the rock it stands on or hangs from:
      - up when there is a solid block (or the stalagmite you click) under the cell,
      - down when there is one above it;
    the face you click decides which is tried first (the bottom face: down first, any other face:
    up first). If neither fits, nothing is placed. A plant in the cell is built over. It needs no
    room for the player, because pointed dripstone has no collision.
  * The shape follows the neighbours like in Minecraft: placing on a stalagmite makes the old tip a
    frustum and the new cell the tip, and a tip placed against the tip of the opposite kind merges.
  * Other blocks can no longer be built over a pointed cell (they used to replace it silently and
    leave its neighbours loose), and a stalactite that stands on the floor you break stays attached.

STAGE B - Inventory / DroppedItems (files that this script has to find; any step it cannot match
  is reported and skipped, it never writes something it is not sure about)
  * Inventory::isValidBlock() accepts the item, and the item gets the name "Pointed Dripstone";
  * DroppedItems must have a model for the block id (checked, and widened when it is short).
  The inventory and hotbar ICON is drawn by InventoryUI.cpp (not touched): a block with a plant
  texture may look flat or odd there. If it does, send InventoryUI.cpp and DroppedItems.cpp.

Touches: src/BlockInteraction.cpp, src/Inventory.cpp, src/DroppedItems.hpp, src/DroppedItems.cpp
Backups: <file>.before_pointed_item
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

MARK = "DRIPSTONE_ITEM"
BACKUP_SUFFIX = ".before_pointed_item"
ITEM = "PointedDripstoneUpTip"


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


HELPERS = '''// DRIPSTONE_ITEM: every cell of pointed dripstone that goes while it is broken drops one item
// (Block::PointedDripstoneUpTip is the item). The cells are remembered here and the caller drops
// them once the block is really gone.
std::vector<Vec3>& pointedDropList() {
    static std::vector<Vec3> list;
    return list;
}

void rememberPointedDrop(int x, int y, int z) {
    pointedDropList().push_back({static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.4f,
                                 static_cast<float>(z) + 0.5f});
}

void dropPointedDripstone(DroppedItems& droppedItems) {
    std::vector<Vec3>& list = pointedDropList();
    for (const Vec3& position : list) droppedItems.spawn(Block::PointedDripstoneUpTip, position);
    list.clear();
}

'''

PLACE_CODE = '''
// DRIPSTONE_ITEM: placing pointed dripstone. The tip points away from the rock it stands on or
// hangs from: up when there is a solid block (or a stalagmite) under the cell, down when there is
// one above it; the clicked face decides which is tried first (the bottom face: down first). A
// plant in the cell is built over. It needs no room for the player (no collision).
bool placePointedDripstone(World& world, Inventory& inventory, const BlockRayHit& hit) {
    const BlockPosition at = hit.placement;
    Block destination = Block::Air;
    if (!world.tryGetBlockAtWorld(at.x, at.y, at.z, destination)) return false;
    const bool plant = isPlantBlock(destination) && !isPointedDripstone(destination);
    if (destination != Block::Air && !plant) return false;

    const auto hasRoot = [&](bool up) {
        const int rootY = at.y + (up ? -1 : 1);
        Block root = Block::Air;
        if (!world.tryGetBlockAtWorld(at.x, rootY, at.z, root)) return false;
        if (isPointedDripstone(root)) return isStalagmiteBlock(root) == up;
        return world.isSolidAtBlock(at.x, rootY, at.z);
    };
    const bool firstTry = hit.face != BlockFace::Bottom;   // up first, unless the bottom face
    bool up = firstTry;
    if (!hasRoot(firstTry)) {
        if (!hasRoot(!firstTry)) return false;
        up = !firstTry;
    }

    if (plant) clearPlantCell(world, at.x, at.y, at.z);
    const int tipStep = up ? 1 : -1;
    if (!world.setBlockAtWorld(at.x, at.y, at.z, makePointedDripstone(up, PointedThickness::Tip))) {
        return false;
    }
    PointedThickness shape = PointedThickness::Tip;
    if (pointedShapeAt(world, at.x, at.y, at.z, up, true, shape)) {   // true: join the opposite tip
        world.setBlockAtWorld(at.x, at.y, at.z, makePointedDripstone(up, shape));
    }
    refreshPointedColumn(world, at.x, at.y - tipStep, at.z, -tipStep);   // the old tip is not a tip now
    refreshPointedCell(world, at.x, at.y + tipStep, at.z);                // a tip in front joins in
    return inventory.remove(Inventory::MainSlotCount + inventory.selectedHotbar(), 1);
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


def patch_interaction(s):
    failures = []
    original_replace = s.replace

    def replace(old, new, label):
        try:
            original_replace(old, new, label)
        except PatchError as error:
            failures.append(str(error))

    s.replace = replace
    s.replace("// DRIPSTONE_INTERACTION: a stalactite fell. The cells are already gone; tell the game where it\n",
              HELPERS + "// DRIPSTONE_INTERACTION: a stalactite fell. The cells are already gone; tell the game where it\n",
              "stalactite fall comment")
    s.replace("        world.setBlockAtWorld(x, y, z, Block::Air);\n        ++removed;\n",
              "        world.setBlockAtWorld(x, y, z, Block::Air);\n"
              "        rememberPointedDrop(x, y, z);   // DRIPSTONE_ITEM\n"
              "        ++removed;\n",
              "clearDripstoneColumn removal")
    s.replace("    world.setBlockAtWorld(x, y, z, Block::Air);\n"
              "    clearDripstoneColumn(world, x, y + tipStep, z, tipStep);\n",
              "    world.setBlockAtWorld(x, y, z, Block::Air);\n"
              "    rememberPointedDrop(x, y, z);   // DRIPSTONE_ITEM\n"
              "    clearDripstoneColumn(world, x, y + tipStep, z, tipStep);\n",
              "breakPointedDripstone removal")
    s.replace("    refreshPointedColumn(world, x, y - tipStep, z, -tipStep);\n}\n",
              "    refreshPointedColumn(world, x, y - tipStep, z, -tipStep);\n}\n" + PLACE_CODE,
              "end of breakPointedDripstone")
    # a stalactite that touches the floor stays attached when the floor is broken: clearPlantCell
    # must leave pointed dripstone alone (it has its own rules). Anchored on the function header,
    # so it does not matter what the body looks like.
    header = re.search(r"(void|bool)\s+clearPlantCell\s*\(\s*World\s*&\s*(\w+)\s*,\s*int\s+(\w+)\s*,"
                       r"\s*int\s+(\w+)\s*,\s*int\s+(\w+)\s*\)\s*\{\n", s.text)
    if header is None:
        failures.append("BlockInteraction.cpp: the function clearPlantCell(World&, int, int, int) "
                        "was not found")
    elif "pointed dripstone has its own rules" not in s.text:
        returns = "return false;" if header.group(1) == "bool" else "return;"
        world_name, x_name, y_name, z_name = header.group(2, 3, 4, 5)
        s.text = (s.text[:header.end()]
                  + "    {   // DRIPSTONE_ITEM: pointed dripstone has its own rules (breakPointedDripstone)\n"
                  + "        Block pointedCell = Block::Air;\n"
                  + "        if (%s.tryGetBlockAtWorld(%s, %s, %s, pointedCell) && isPointedDripstone(pointedCell)) {\n"
                  % (world_name, x_name, y_name, z_name)
                  + "            %s\n" % returns
                  + "        }\n"
                  + "    }\n"
                  + s.text[header.end():])
    # drops
    s.replace("            breakPointedDripstone(world, hit.block.x, hit.block.y, hit.block.z);\n",
              "            breakPointedDripstone(world, hit.block.x, hit.block.y, hit.block.z);\n"
              "            dropPointedDripstone(droppedItems);   // DRIPSTONE_ITEM\n",
              "break pointed")
    s.replace("    clearDripstoneColumn(world, hit.block.x, hit.block.y - 1, hit.block.z, -1);\n",
              "    clearDripstoneColumn(world, hit.block.x, hit.block.y - 1, hit.block.z, -1);\n"
              "    dropPointedDripstone(droppedItems);   // DRIPSTONE_ITEM\n",
              "break support")
    # placing
    s.replace("    const ItemStack stack = inventory.selectedStack();\n"
              "    if (stack.empty() || stack.count <= 0 || intersectsPlayer) {\n"
              "        return false;\n"
              "    }\n",
              "    const ItemStack stack = inventory.selectedStack();\n"
              "    if (stack.empty() || stack.count <= 0) return false;\n"
              "    if (!stack.isCraftItem() && isPointedDripstone(stack.type)) {   // DRIPSTONE_ITEM\n"
              "        return placePointedDripstone(world, inventory, hit);\n"
              "    }\n"
              "    if (intersectsPlayer) return false;\n",
              "placeSelectedBlock head")
    s.replace("    BlockPosition placeAt = hit.placement;\n"
              "    if (isPlantBlock(hit.blockType) || hit.blockType == Block::SnowLayer) {\n"
              "        placeAt = hit.block;\n"
              "    }\n",
              "    BlockPosition placeAt = hit.placement;\n"
              "    if ((isPlantBlock(hit.blockType) && !isPointedDripstone(hit.blockType))   // DRIPSTONE_ITEM\n"
              "        || hit.blockType == Block::SnowLayer) {\n"
              "        placeAt = hit.block;\n"
              "    }\n",
              "placeAt")
    s.replace("    clearPlantCell(world, placeAt.x, placeAt.y, placeAt.z);\n\n"
              "    if (!world.setBlockAtWorld(placeAt.x, placeAt.y, placeAt.z, placementBlock)) {",
              "    if (isPointedDripstone(destination)) return false;   // DRIPSTONE_ITEM: not built over\n"
              "    clearPlantCell(world, placeAt.x, placeAt.y, placeAt.z);\n\n"
              "    if (!world.setBlockAtWorld(placeAt.x, placeAt.y, placeAt.z, placementBlock)) {",
              "build over")
    s.replace = original_replace
    if failures:
        raise PatchError("these anchors of BlockInteraction.cpp do not match your file:\n    - "
                         + "\n    - ".join(failures)
                         + "\n  Send me the output of:  grep -n -B2 -A12 "
                           "\"clearPlantCell\\|stack.empty()\\|placeAt = hit\" src/BlockInteraction.cpp")


# ---------------------------------------------------------------- stage B
def block_ids(chunk_hpp):
    text = chunk_hpp.read_text(encoding="utf-8")
    start = text.index("enum class Block")
    body = text[text.index("{", start) + 1:text.index("};", start)]
    body = re.sub(r"//[^\n]*", "", body)
    names = []
    for part in body.split(","):
        name = part.strip().split("=")[0].strip()
        if name:
            names.append(name)
    return {name: index for index, name in enumerate(names)}


def stage_b(report, patches, dry_run):
    """Returns nothing; appends human readable lines to `report` and patches to `patches`."""
    chunk = find("Chunk.hpp", "PointedDripstoneUpTip")
    ids = block_ids(chunk) if chunk else {}
    item_id = ids.get(ITEM)

    inventory = find("Inventory.cpp", "isValidBlock")
    if inventory is None:
        report.append("Inventory.cpp: NOT FOUND - the item cannot be picked up yet. Send Inventory.cpp.")
    else:
        patch = Patch(inventory)
        text = patch.text
        match = re.search(r"bool\s+Inventory::isValidBlock\s*\(\s*(?:const\s+)?Block\s+(\w+)\s*\)\s*\{\n", text)
        if match is None:
            report.append("Inventory.cpp: isValidBlock() not recognised - send Inventory.cpp.")
        elif "Block::%s" % ITEM in text[match.end():match.end() + 400]:
            report.append("Inventory.cpp: isValidBlock() already accepts the item.")
        else:
            argument = match.group(1)
            patch.text = (text[:match.end()]
                          + "    if (%s == Block::%s) return true;   // DRIPSTONE_ITEM\n" % (argument, ITEM)
                          + text[match.end():])
            report.append("Inventory.cpp: isValidBlock() accepts the item.")
        name_line = re.search(r'^( *)case Block::DripstoneBlock: return "Dripstone Block";[^\n]*\n',
                              patch.text, re.MULTILINE)
        if name_line is None:
            report.append("Inventory.cpp: the display name was not added (no 'Dripstone Block' case found) "
                          "- the item may show a default name. Send Inventory.cpp.")
        elif "Block::%s:" % ITEM in patch.text:
            report.append("Inventory.cpp: the item already has a name.")
        else:
            end = name_line.end()
            patch.text = (patch.text[:end] + '%scase Block::%s: return "Pointed Dripstone";   // DRIPSTONE_ITEM\n'
                          % (name_line.group(1), ITEM) + patch.text[end:])
            report.append('Inventory.cpp: the item is called "Pointed Dripstone".')
        if patch.text != text:
            patches.append(patch)

    # DroppedItems must have a model for the id of the item.
    hpp = find("DroppedItems.hpp")
    cpp = find("DroppedItems.cpp")
    if hpp is None or cpp is None or item_id is None:
        report.append("DroppedItems.hpp/.cpp: NOT FOUND - cannot check that dropped items of this block "
                      "have a model. Send DroppedItems.hpp and DroppedItems.cpp.")
        return
    hpp_patch, cpp_patch = Patch(hpp), Patch(cpp)
    count = re.search(r"static_cast<std::size_t>\(Block::(\w+)\)\s*\+\s*1", hpp_patch.text)
    loop = re.search(r"blockId\s*<=\s*static_cast<int>\(Block::(\w+)\)", cpp_patch.text)
    if count is None or loop is None:
        report.append("DroppedItems: the model count / loop were not recognised - send DroppedItems.hpp "
                      "and DroppedItems.cpp.")
        return
    changed = False
    for patch, found, what in ((hpp_patch, count, "model count"), (cpp_patch, loop, "model loop")):
        last = found.group(1)
        if ids.get(last, -1) >= item_id:
            report.append("DroppedItems: the %s already covers the item (up to %s)." % (what, last))
        else:
            patch.text = (patch.text[:found.start(1)] + ITEM + patch.text[found.end(1):])
            report.append("DroppedItems: the %s was widened from %s to %s." % (what, last, ITEM))
            changed = True
    if changed:
        patches.extend([hpp_patch, cpp_patch])


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()

    interaction = find("BlockInteraction.cpp", "clearDripstoneColumn")
    if interaction is None:
        print("ERROR: BlockInteraction.cpp (with the dripstone break logic) not found - run "
              "apply_pointed_dripstone_v2.py first, from the project root")
        return 1

    if args.revert:
        count = 0
        for name in ("BlockInteraction.cpp", "Inventory.cpp", "DroppedItems.hpp", "DroppedItems.cpp"):
            path = find(name)
            if path is None:
                continue
            backup = path.with_name(path.name + BACKUP_SUFFIX)
            if backup.exists():
                shutil.copy2(backup, path)
                print("restored %s" % path)
                count += 1
        print("%d file(s) restored." % count)
        return 0

    game = Patch(interaction)
    if MARK in game.text:
        print("Stage A is already applied.")
        return 0
    if "pointedDripstoneAt" not in (find("Chunk.hpp") or interaction).read_text(encoding="utf-8"):
        print("ERROR: run apply_pointed_dripstone_v2.py first (the five shapes).")
        return 1
    try:
        patch_interaction(game)
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1

    report = []
    patches = [game]
    try:
        stage_b(report, patches, args.dry_run)
    except Exception as error:   # stage B must never stop stage A
        report.append("Stage B failed (%s) - send Inventory.cpp, DroppedItems.hpp and DroppedItems.cpp." % error)

    print("Stage A (BlockInteraction.cpp): OK")
    print("Stage B:")
    for line in report:
        print("  - " + line)
    if args.dry_run:
        print("\nAll patches apply cleanly. Nothing was written.")
        return 0

    for patch in patches:
        patch.write()
        print("patched %s" % patch.path)
    print("\nRebuild. The icon of the item in the inventory comes from InventoryUI.cpp (not touched).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
