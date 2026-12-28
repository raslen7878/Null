#!/usr/bin/env python3
"""Assembles villages from structers/overworld/village/*.nbt into src/VillageData.cpp.

    python3 tools/make_villages.py      (from the project root; then run cmake again)

src/VillageData.cpp holds Mojang's designs: it is in .gitignore, keep it out of GitHub.
"""
import random
import re
import tempfile
from pathlib import Path

import convert_structures as cs

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "structers" / "overworld" / "village"
STYLES = ["plains", "desert", "savanna", "snowy", "taiga"]
VARIANTS = 4
RADIUS = 40      # pieces stay this close to the centre (World.cpp reaches 48 blocks)
MAX_DEPTH = 6
CROPS = {"wheat": ("WheatStage", 7), "carrots": ("CarrotStage", 3),
         "potatoes": ("PotatoStage", 3), "beetroots": ("BeetrootStage", 3)}


def read_weights():
    """{"village/plains/houses/plains_small_house_1": weight} from the *VillagePools.java files,
    when they are somewhere under Decompiled/ (optional; without them every piece weighs 1)."""
    pattern = re.compile(r'legacy\(\s*"(?:minecraft:)?([^"]+)"[^()]*\)\s*,\s*(?:\(Object\))?\s*(\d+)')
    weights = {}
    for path in (ROOT / "Decompiled").rglob("*VillagePools.java"):
        for name, weight in pattern.findall(path.read_text(encoding="utf-8", errors="replace")):
            weights[name] = max(int(weight), weights.get(name, 0))
    return weights


WEIGHTS = read_weights()


def weighted_order(pieces, rng):
    """A random order in which a piece comes first as often as its weight says."""
    return sorted(pieces, key=lambda p: rng.random() ** (1.0 / max(p.weight, 1)), reverse=True)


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
        if name in CROPS:
            prefix, top = CROPS[name]
            stage = prefix + str(min(top, int(props.get("age", "0"))))
            if self.game.has(stage):
                return "Block::" + stage
        return super().expression(name, props)


def box(item):
    sx, sy, sz = item.piece.size
    if item.turns & 1:
        sx, sz = sz, sx
    lo = item.offset
    return lo, (lo[0] + sx - 1, lo[1] + sy - 1, lo[2] + sz - 1)


def overlaps(a, b):
    return all(a[0][i] <= b[1][i] and b[0][i] <= a[1][i] for i in range(3))


def inside(point, b):
    return all(b[0][i] <= point[i] <= b[1][i] for i in range(3))


def contains(outer, inner):
    # horizontally only: a house is much taller than the flat street box it stands in
    return all(outer[0][i] <= inner[0][i] and inner[1][i] <= outer[1][i] for i in (0, 2))


def load_piece(path):
    piece = cs.Piece(path)
    key = "village/" + path.relative_to(SOURCE).with_suffix("").as_posix()
    piece.weight = WEIGHTS.get(key, 1)
    piece.follows_ground = False
    return piece


def load(directory):
    pieces = [load_piece(p) for p in sorted(directory.glob("*.nbt"))]
    for piece in pieces:
        piece.follows_ground = directory.name in ("streets", "terminators")
    return pieces


def assemble(style, rng):
    base = SOURCE / style
    pools = {name: load(base / name) for name in ("town_centers", "streets", "houses", "terminators")}
    lamps = [load_piece(p) for p in sorted(base.glob("*lamp*.nbt"))]
    decor = lamps + [load_piece(p) for p in sorted(base.glob("*decoration*.nbt"))]
    root = cs.Placed(weighted_order(pools["town_centers"], rng)[0], rng.randrange(4), (0, 0, 0))
    lo, hi = box(root)
    root.offset = (-(hi[0] // 2), 0, -(hi[2] // 2))
    root.anchor = (0, 0)  # the centre of the village
    placed, used = [root], {}
    queue = [(root, 0)]
    inner = {}  # id(parent) -> boxes of the pieces placed inside it
    while queue:
        parent, depth = queue.pop(0)
        jigsaws = list(parent.piece.jigsaws)
        rng.shuffle(jigsaws)
        for jigsaw in jigsaws:
            last = jigsaw["pool"].rsplit("/", 1)[-1]
            if last == "streets":
                options = pools["streets"] if depth < MAX_DEPTH else []
                fallback = pools["terminators"]
            elif last == "houses":
                options, fallback = pools["houses"], []
            elif last == "decor":
                if rng.random() > 0.3:
                    continue
                options, fallback = decor, []
            else:
                continue  # villagers and animals: the game spawns them itself
            options = weighted_order(options, rng)
            front = parent.direction(jigsaw["front"])
            dx, dz = cs.DIR_VECTOR.get(front, (0, 0))
            origin = parent.world(jigsaw["pos"])
            target = (origin[0] + dx, origin[1] + {"up": 1, "down": -1}.get(front, 0), origin[2] + dz)
            parent_box = box(parent)
            nested = inside(target, parent_box)
            for piece in options + fallback:
                child = cs.attach(parent, jigsaw, piece)
                if child is None:
                    continue
                b = box(child)
                if any(abs(v) > RADIUS for v in (b[0][0], b[0][2], b[1][0], b[1][2])):
                    continue
                if nested:
                    taken = inner.setdefault(id(parent), [])
                    if not contains(parent_box, b) or any(overlaps(b, o) for o in taken):
                        continue
                    taken.append(b)
                elif any(overlaps(b, box(o)) for o in placed):
                    continue
                # a house takes the ground height of the street column it is connected to
                if piece.follows_ground:
                    child.anchor = None
                elif parent.piece.follows_ground:
                    child.anchor = (origin[0], origin[2])
                else:
                    child.anchor = parent.anchor
                placed.append(child)
                used[piece.name] = used.get(piece.name, 0) + 1
                queue.append((child, depth + 1))
                break
    return placed


def keep_roads(placed, cells, mins):
    """The dirt and grass around a house must not cut the street it stands next to."""
    for item in placed:
        if not item.piece.follows_ground:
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
        lo, hi = box(item)
        for z in range(max(lo[2] - mins[2], 0), min(hi[2] - mins[2] + 1, size[2])):
            for x in range(max(lo[0] - mins[0], 0), min(hi[0] - mins[0] + 1, size[0])):
                columns[z * size[0] + x] = anchors.index(anchor)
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


def main():
    game = cs.Game(ROOT / "src" / "Chunk.hpp", ROOT / "src" / "ShapedBlocks.hpp")
    mapper = VillageMapper(game, 0)
    print(f"piece weights from Decompiled/: {len(WEIGHTS)}" if WEIGHTS
          else "no *VillagePools.java under Decompiled/: every piece has weight 1")
    kinds = []
    tables = []
    for style in STYLES:
        if not (SOURCE / style / "town_centers").is_dir():
            continue
        variants = []
        for number in range(VARIANTS):
            placed = max((assemble(style, random.Random(f"{style}{number}{t}")) for t in range(6)), key=len)
            cells, size, mins = cs.flatten(placed)
            keep_roads(placed, cells, mins)
            ground = -mins[1]  # the layer of the town centre's paths
            anchor = (-mins[0], ground + 1, -mins[2])
            data = cs.VariantData(f"kVillage{style.title()}{number}", cells, size, mapper,
                                  ground + 1, anchor, "covered")
            variants.append(data)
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
    print("wrote src/VillageData.cpp")
    print("blocks left out:", dict(sorted(mapper.unsupported.items(), key=lambda kv: -kv[1])))


if __name__ == "__main__":
    main()
