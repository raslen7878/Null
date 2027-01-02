#!/usr/bin/env python3
"""Assembles villages from structers/overworld/village/*.nbt into src/VillageData.cpp.

    python3 tools/make_villages.py      (from the project root; then run cmake again)

src/VillageData.cpp holds Mojang's designs: it is in .gitignore, keep it out of GitHub.
"""
import copy
import json
import random
import re
import tempfile
from pathlib import Path

import convert_structures as cs
import village_jigsaw

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "structers" / "overworld" / "village"
STYLES = ["plains", "desert", "savanna", "snowy", "taiga"]
VARIANTS = 8
POOLS = ROOT / "tools" / "village_pools.json"
RADIUS = 40      # pieces stay this close to the centre (World.cpp reaches 48 blocks)
MAX_DEPTH = 6
CROPS = {"sweet_berry_bush": ("SweetBerryBush", 3), "melon_stem": ("MelonStem", 7), "pumpkin_stem": ("PumpkinStem", 7), "wheat": ("WheatStage", 7), "carrots": ("CarrotStage", 3),
         "potatoes": ("PotatoStage", 3), "beetroots": ("BeetrootStage", 3)}


class VillageMapper(cs.Mapper):
    def expression(self, name, props):
        facing = props.get("facing", "north")
        if name == "bell" and self.game.has("BellState0"):
            attach = {"floor": "BellFloor", "ceiling": "BellCeiling"}.get(
                props.get("attachment", "floor"), "BellWall")
            return f"bellBlock({attach}, { {'south': 0, 'west': 1, 'north': 2, 'east': 3}[facing]})"
        if name.endswith("_pressure_plate") and not name.endswith("weighted_pressure_plate"):
            wood = cs.camel(name[:-len("_pressure_plate")])
            return f"redstone::pressurePlateBlock(redstone::PressurePlateVariant::{wood}, 0)"
        if name.endswith("_button"):
            wood = cs.camel(name[:-len("_button")])
            face = props.get("face", "wall")
            if face == "wall":  # "facing" points away from the wall the button is on
                mount = "Wall" + {"north": "South", "east": "West",
                                  "south": "North", "west": "East"}[facing]
            else:
                mount = ("Floor" if face == "floor" else "Ceiling") + (
                    "Z" if facing in ("east", "west") else "X")
            return (f"redstone::redstoneButtonBlock(redstone::ButtonVariant::{wood}, "
                    f"redstone::LeverMount::{mount}, false)")
        if name == "smooth_stone_slab" and self.game.has("SmoothStoneSlab"):
            return "Block::" + ("SmoothStone" if props.get("type") == "double" else "SmoothStoneSlab")
        if name.endswith("_trapdoor") and props.get("open") == "true":
            # the game names an open trapdoor by the side its board is on; Minecraft by the opposite one
            props = dict(props, facing={"north": "south", "south": "north",
                                        "east": "west", "west": "east"}[facing])
        if name.startswith("potted_") and self.game.has("FlowerPot"):
            return "Block::FlowerPot"
        if name.endswith("_bed"):
            half = "Head" if props.get("part") == "head" else "Foot"
            color = "" if name == "red_bed" and not self.game.has("RedBedFootNorth") else cs.camel(name[:-4])
            entry = color + "Bed" + half + cs.camel(props.get("facing", "north"))
            if self.game.has(entry):
                return "Block::" + entry
        if name == "ladder" and self.game.has("LadderNorth"):  # LADDER
            return "Block::Ladder" + cs.camel(facing)
        if name in CROPS:
            prefix, top = CROPS[name]
            stage = prefix + str(min(top, int(props.get("age", "0"))))
            if self.game.has(stage):
                return "Block::" + stage
        return super().expression(name, props)


def read_piece(path):
    """A Piece whose jigsaws also carry the joint and the two priorities."""
    piece = cs.Piece(path)
    extra = {tuple(b["pos"]): b.get("nbt") or {} for b in cs.load_nbt(path).get("blocks", [])}
    for jigsaw in piece.jigsaws:
        nbt = extra.get(tuple(jigsaw["pos"]), {})
        jigsaw["joint"] = nbt.get("joint")
        jigsaw["selection"] = nbt.get("selection_priority", 0)
        jigsaw["placement"] = nbt.get("placement_priority", 0)
    piece.loot = {}
    for block in cs.load_nbt(path).get("blocks", []):
        table = (block.get("nbt") or {}).get("LootTable")
        if table:
            piece.loot[tuple(block["pos"])] = table.replace("minecraft:", "").removeprefix("chests/")
    return piece


def process(placed, lists, rng):
    """Apply each piece's processor list to its own copy of the cells."""
    for node in placed:
        rules = lists.get(node.element.get("processors"), [])
        if not rules:
            continue
        piece = copy.copy(node.piece)
        piece.cells = {}
        for pos, (name, props) in node.piece.cells.items():
            for source, chance, result in rules:
                hit = (name.endswith("_door") if source == "#door" else name == source)
                if hit and rng.random() < chance:
                    same = name.rsplit("_", 1)[-1] == result.rsplit("_", 1)[-1]
                    name, props = result, (props if same else {})
                    break
            piece.cells[pos] = (name, props)
        node.piece = piece


CACHE = {}


def load_template(template):
    """'village/plains/streets/corner_01' -> Piece, or None."""
    if template not in CACHE:
        path = SOURCE / (template.replace("minecraft:", "").removeprefix("village/") + ".nbt")
        CACHE[template] = read_piece(path) if path.exists() else None
    return CACHE[template]


def keep_roads(placed, cells, mins):
    """The dirt and grass around a house must not cut the street it stands next to."""
    for item in placed:
        if item.rigid:
            continue
        for pos, (name, _) in item.piece.cells.items():
            if name != "dirt_path":
                continue
            world = item.world(pos)
            target = tuple(world[i] - mins[i] for i in range(3))
            if cells.get(target, ("air", {}))[0] in ("air", "grass_block", "dirt"):
                cells[target] = (name, {})


def open_road_columns(cells, size, columns):
    """A column whose highest block is a road follows its own ground, also inside a house's box."""
    top = {}
    for (x, y, z), (name, _) in cells.items():
        if name not in cs.AIR_NAMES and y >= top.get((x, z), (-1, ""))[0]:
            top[x, z] = (y, name)
    for (x, z), (_, name) in top.items():
        if name == "dirt_path":
            columns[z * size[0] + x] = -1


def ground_columns(placed, size, mins):
    """For every column (x, z): -1 = follows its own ground, else an index into anchors."""
    columns = [-1] * (size[0] * size[2])
    anchors = []
    for item in placed:
        if item.anchor is None:
            continue
        anchor = (item.anchor[0] - mins[0], item.anchor[1] - mins[2])
        if anchor not in anchors:
            anchors.append(anchor)
        lo, hi = item.bbox
        for z in range(max(lo[2] - mins[2], 0), min(hi[2] - mins[2] + 1, size[2])):
            for x in range(max(lo[0] - mins[0], 0), min(hi[0] - mins[0] + 1, size[0])):
                columns[z * size[0] + x] = anchors.index(anchor)
    for item in placed:
        if item.anchor is None or not getattr(item.piece, "feature", False):
            continue
        group = anchors.index((item.anchor[0] - mins[0], item.anchor[1] - mins[2]))
        for pos in item.piece.cells:
            x, _, z = item.world(pos)
            i = (z - mins[2]) * size[0] + x - mins[0]
            if columns[i] < 0:
                columns[i] = group
    return columns, anchors


def ground_code(tables):
    """The C++ for villageGroundAnchor()."""
    lines = ["", "namespace structures {"]
    for name, _, size, columns, anchors in tables:
        lines.append(f"static const short {name}Columns[] = {{{','.join(map(str, columns))}}};")
        flat = ",".join(f"{x},{z}" for x, z in anchors)
        lines.append(f"static const short {name}Anchors[] = {{{flat}}};")
    lines.append("bool villageGroundAnchor(const Variant& v, int lx, int lz, int& anchorX, int& anchorZ) {")
    for name, ref, _, _, _ in tables:
        lines += [f"    if (&v == &{ref}) {{",
                  f"        const short group = {name}Columns[lz * v.sizeX + lx];",
                  f"        anchorX = group < 0 ? lx : {name}Anchors[group * 2];",
                  f"        anchorZ = group < 0 ? lz : {name}Anchors[group * 2 + 1];",
                  "        return true;", "    }"]
    lines += ["    return false;", "}", "}  // namespace structures", ""]
    return "\n".join(lines)


def chest_code(chests):
    lines = ["", "namespace structures {",
             "const char* villageChestTable(const Variant& v, int x, int y, int z) {"]
    for ref, x, y, z, table in chests:
        lines.append(f"    if (&v == &{ref} && x == {x} && y == {y} && z == {z}) return \"{table}\";")
    lines += ["    return nullptr;", "}", "}  // namespace structures", ""]
    return "\n".join(lines)


def main():
    if not POOLS.exists():
        raise SystemExit(f"ERROR: {POOLS} not found: run tools/extract_village_pools.py first")
    assembler = village_jigsaw.Assembler(json.loads(POOLS.read_text(encoding="utf-8")), load_template)
    game = cs.Game(ROOT / "src" / "Chunk.hpp", ROOT / "src" / "ShapedBlocks.hpp")
    mapper = VillageMapper(game, 0)
    rules_file = ROOT / "tools" / "village_processors.json"
    if not rules_file.exists():
        raise SystemExit("ERROR: run tools/extract_village_processors.py first")
    processors = json.loads(rules_file.read_text(encoding="utf-8"))
    kinds = []
    tables = []
    chests = []
    for style in STYLES:
        if not (SOURCE / style / "town_centers").is_dir():
            continue
        variants = []
        for number in range(VARIANTS):
            placed = assembler.assemble(f"village/{style}/town_centers",
                                        random.Random(f"{style}{number}"))
            process(placed, processors, random.Random(f"p{style}{number}"))
            cells, size, mins = cs.flatten(
                sorted(placed, key=lambda n: not getattr(n.piece, "feature", False)))
            keep_roads(placed, cells, mins)
            ground = -mins[1]  # the layer of the town centre's paths
            anchor = (-mins[0], ground + 1, -mins[2])
            data = cs.VariantData(f"kVillage{style.title()}{number}", cells, size, mapper,
                                  ground + 1, anchor, "covered")
            variants.append(data)
            for node in placed:
                for pos, table in getattr(node.piece, "loot", {}).items():
                    x, y, z = (a - b for a, b in zip(node.world(pos), mins))
                    chests.append((f"village_{style}Variants[{number}]", x, y, z, table))
            columns, anchors = ground_columns(placed, size, mins)
            open_road_columns(cells, size, columns)
            tables.append((data.ident, f"village_{style}Variants[{number}]", size, columns, anchors))
            print(f"{style} {number}: {len(placed)} pieces, size {size}")
        kinds.append((f"village_{style}", variants))
    with tempfile.TemporaryDirectory() as tmp:
        cs.write_output(kinds, Path(tmp) / "v.cpp", Path(tmp) / "v.hpp")
        text = (Path(tmp) / "v.cpp").read_text(encoding="utf-8")
    text = text.replace("const Kind* findKind(const char* name)", "const Kind* villageDataKind(const char* name)")
    text = text.replace('#include "StructureData.hpp"', '#include "VillageStructure.hpp"')
    (ROOT / "src" / "VillageData.cpp").write_text(text + ground_code(tables), encoding="utf-8")
    with open(ROOT / "src" / "VillageData.cpp", "a", encoding="utf-8") as out:
        out.write(chest_code(chests))
    print("wrote src/VillageData.cpp")
    print(f"chests with a loot table: {len(chests)}")
    print(f"features placed: {assembler.features}")
    if assembler.missing:
        print(f"missing .nbt files ({len(assembler.missing)}):", sorted(assembler.missing)[:10])
    print("blocks left out:", dict(sorted(mapper.unsupported.items(), key=lambda kv: -kv[1])))


if __name__ == "__main__":
    main()
