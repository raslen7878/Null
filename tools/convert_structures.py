#!/usr/bin/env python3
"""convert_structures.py - turns the vanilla structure files (.nbt) of the overworld into game data.

    python3 tools/convert_structures.py                 (from the project root)
    python3 tools/convert_structures.py --debug         (also prints every assembled variant)

Reads   structers/overworld/desert_well/*.nbt
        structers/overworld/pillager_outpost/*.nbt
Writes  src/StructureData.hpp   (the data layout and the small helpers World.cpp uses)
        src/StructureData.cpp   (the blocks of every structure, ready to stamp)

What it does
  * Block names are matched with the REAL `enum class Block` of src/Chunk.hpp (macros included)
    and with the stairs / slabs / walls families of src/ShapedBlocks.hpp. A vanilla block the game
    does not have is left out (the terrain stays) and is listed at the end of the run.
  * Stairs, doors, trapdoors and fence gates are written four times (one per turn of 90 degrees),
    so the game can turn a structure without knowing about block states.
  * The pillager outpost is built from its pieces with the jigsaw blocks of the files (base plate,
    watchtower, feature plates, cages, logs, tents ...) into a few complete variants.
  * `embed` = how many bottom layers are buried in the ground (printed; change it with
    --embed pillager_outpost=2).

Run it again whenever Chunk.hpp / ShapedBlocks.hpp got new blocks: blocks that were left out come in.
"""
import argparse
import gzip
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "src").is_dir() else ROOT.parent

DIRS = ["north", "east", "south", "west"]  # clockwise; the same numbering as ShapedBlocks.hpp
DIR_VECTOR = {"north": (0, -1), "east": (1, 0), "south": (0, 1), "west": (-1, 0)}
IGNORE = "IgnoreBlock"
AIR = "Block::Air"
AIR_NAMES = ("air", "cave_air", "void_air")
AIR_MODE = "covered"   # see --air


# ------------------------------------------------------------------ NBT reader
class Reader:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def unpack(self, fmt):
        size = struct.calcsize(fmt)
        value = struct.unpack_from(fmt, self.data, self.pos)[0]
        self.pos += size
        return value

    def string(self):
        length = self.unpack(">H")
        value = self.data[self.pos:self.pos + length].decode("utf-8", "replace")
        self.pos += length
        return value


def read_payload(r, tag):
    if tag == 1: return r.unpack(">b")
    if tag == 2: return r.unpack(">h")
    if tag == 3: return r.unpack(">i")
    if tag == 4: return r.unpack(">q")
    if tag == 5: return r.unpack(">f")
    if tag == 6: return r.unpack(">d")
    if tag == 7:
        n = r.unpack(">i")
        r.pos += n
        return None
    if tag == 8: return r.string()
    if tag == 9:
        inner = r.unpack(">b")
        return [read_payload(r, inner) for _ in range(r.unpack(">i"))]
    if tag == 10:
        result = {}
        while True:
            inner = r.unpack(">b")
            if inner == 0:
                return result
            name = r.string()
            result[name] = read_payload(r, inner)
    if tag == 11:
        n = r.unpack(">i")
        r.pos += 4 * n
        return None
    if tag == 12:
        n = r.unpack(">i")
        r.pos += 8 * n
        return None
    raise ValueError(f"unknown NBT tag {tag}")


def load_nbt(path):
    raw = Path(path).read_bytes()
    data = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    r = Reader(data)
    tag = r.unpack(">b")
    r.string()
    return read_payload(r, tag)


# ------------------------------------------------------------------ what the game has
def read_enum(chunk_hpp):
    """Names of `enum class Block`, with the function-like macros (doors, beds ...) expanded."""
    text = Path(chunk_hpp).read_text(encoding="utf-8", errors="replace")
    start = text.find("enum class Block")
    start = text.find("{", start)
    end = text.find("\n};", start)
    body = text[start + 1:end]
    body = re.sub(r"//[^\n]*", "", body)
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    body = body.replace("\\\n", " ")
    macros = {}
    for m in re.finditer(r"^[ \t]*#[ \t]*define[ \t]+(\w+)\(([^)]*)\)[ \t]*(.*)$", body, re.M):
        macros[m.group(1)] = ([x.strip() for x in m.group(2).split(",") if x.strip()], m.group(3))
    body = re.sub(r"^[ \t]*#.*$", "", body, flags=re.M)
    for name, (params, macro_body) in macros.items():
        def expand(match, params=params, macro_body=macro_body):
            out = macro_body
            for param, arg in zip(params, [a.strip() for a in match.group(1).split(",")]):
                out = re.sub(rf"\b{re.escape(param)}\s*##\s*", arg, out)
                out = re.sub(rf"\b{re.escape(param)}\b", arg, out)
            return " " + out + " "
        body = re.sub(rf"\b{re.escape(name)}\s*\(([^)]*)\)", expand, body)
    names, depth, token = set(), 0, ""
    for ch in body + ",":
        depth += ch in "([{"
        depth -= ch in ")]}"
        if ch == "," and depth == 0:
            m = re.match(r"\s*([A-Za-z_]\w*)", token)
            if m:
                names.add(m.group(1))
            token = ""
        else:
            token += ch
    return names


def read_shaped_families(shaped_hpp):
    """[(name, source, woodType, wall, stairs)] in the order of ShapedFamilies (the order = the id)."""
    text = Path(shaped_hpp).read_text(encoding="utf-8", errors="replace")
    start = text.find("ShapedFamilies[] = {")
    end = text.find("};", start)
    rows = []
    for m in re.finditer(r'\{"([^"]+)",\s*Block::(\w+),\s*(-?\d+),\s*(true|false)(?:,\s*(true|false))?\}',
                         text[start:end]):
        rows.append((m.group(1), m.group(2), int(m.group(3)), m.group(4) == "true",
                     m.group(5) != "false"))
    if not rows:
        sys.exit("ERROR: no ShapedFamilies rows found in " + str(shaped_hpp))
    return rows


class Game:
    def __init__(self, chunk_hpp, shaped_hpp):
        self.enum = read_enum(chunk_hpp)
        self.families = read_shaped_families(shaped_hpp)
        self.family_by_slug = {}
        for index, (name, _, _, _, _) in enumerate(self.families):
            self.family_by_slug.setdefault(name.lower().replace(" ", "_"), index)

    def has(self, name):
        return name in self.enum


def camel(name):
    return "".join(p[:1].upper() + p[1:] for p in name.split("_") if p)


WOODS = {"oak": "Oak", "spruce": "Spruce", "birch": "Birch", "jungle": "Jungle", "acacia": "Acacia",
         "dark_oak": "DarkOak", "mangrove": "Mangrove", "cherry": "Cherry", "pale_oak": "PaleOak",
         "bamboo": "Bamboo", "crimson": "Crimson", "warped": "Warped", "poplar": "Poplar"}
PLAIN_ALIASES = {
    "grass_block": "Grass", "snow_block": "Snow", "bricks": "BrickBlock", "mud": "MudBlock",
    "oak_log": "Wood", "oak_leaves": "Leaves", "suspicious_sand": "Sand",
    "suspicious_gravel": "Gravel", "wall_torch": "Torch", "soul_wall_torch": "Torch",
    # names the game spells differently from Minecraft (kept as they are in Chunk.hpp)
    "soul_sand": "SouldSand", "sulfur": "Sulfer", "potent_sulfur": "PotentSulfer",
    "smithing_table": "SmitingTable", "glowstone": "glowstone",
    "chiseled_polished_blackstone": "ChiseldPolishedBlackstone",
    "cracked_polished_blackstone_bricks": "CrackedPolishedBlackStoneBrick",
    "red_poplar_leaves": "RedPopularLeaves",
}
SKIPPED = {"structure_void", "structure_block", "light", "barrier"}
# A block the game does not have yet is replaced by a look-alike (the first one that exists), so the
# structure has no holes. As soon as the real block is in Chunk.hpp it is used instead; the list of
# what was replaced is printed at the end.
SUBSTITUTES = {
    "magma_block": ["Netherrack", "Obsidian"],
    "oak_planks": ["SprucePlanks", "BirchPlanks"],
    "jungle_planks": ["DarkOakPlanks", "SprucePlanks"],
    "acacia_planks": ["SprucePlanks", "BirchPlanks"],
    "water_cauldron": ["Cauldron"],
}


def rotate_dir(name, turns):
    return DIRS[(DIRS.index(name) + turns) & 3]


def rotate_props(props, turns):
    """The properties of a block after the piece is turned clockwise `turns` times."""
    if not turns:
        return props
    out = dict(props)
    if out.get("facing") in DIRS:
        out["facing"] = rotate_dir(out["facing"], turns)
    if out.get("axis") in ("x", "z") and turns & 1:
        out["axis"] = "z" if out["axis"] == "x" else "x"
    return out


# ------------------------------------------------------------------ vanilla block -> C++
class Mapper:
    def __init__(self, game, stairs_flip):
        self.game = game
        self.stairs_flip = stairs_flip
        self.unsupported = {}   # vanilla name -> number of cells
        self.notes = {}

    def note(self, text):
        self.notes[text] = self.notes.get(text, 0) + 1

    def drop(self, name):
        self.unsupported[name] = self.unsupported.get(name, 0) + 1
        return IGNORE

    def expression(self, name, props):
        if name == "wall_torch":  # WALL_TORCH
            side = {"north": "South", "east": "West", "south": "North", "west": "East"}
            entry = "WallTorch" + side.get(props.get("facing", "north"), "South")
            if self.game.has(entry):
                return "Block::" + entry
        """C++ expression for one vanilla block (already turned), or IgnoreBlock."""
        g = self.game
        if name in ("air", "cave_air", "void_air"):
            return AIR
        if name in SKIPPED:
            return IGNORE
        shaped = self.shaped(name, props)
        if shaped:
            return shaped
        if name == "water":
            return "Block::Water" if g.has("Water") else self.drop(name)
        if name == "lava":
            return "Block::Lava" if g.has("Lava") else self.drop(name)
        door = self.openable(name, props)
        if door:
            return door
        if name.endswith("_log") or name.endswith("_wood") or name == "oak_log":
            if props.get("axis", "y") != "y":
                self.note("logs lying on their side are placed upright (the game has no log axis)")
        if name in PLAIN_ALIASES and g.has(PLAIN_ALIASES[name]):
            return "Block::" + PLAIN_ALIASES[name]
        if name == "nether_wart" and g.has("NetherWartStage0"):
            return "Block::NetherWartStage" + str(min(3, int(props.get("age", "0"))))
        if name.endswith("candle") and props.get("lit") == "true" and g.has(camel(name) + "Lit"):
            return "Block::" + camel(name) + "Lit"          # the candle count is not stored
        candidate = camel(name)
        if name.endswith("_bricks") and not g.has(candidate) and g.has(candidate[:-1]):
            candidate = candidate[:-1]                       # the game says Brick, not Bricks
        if not g.has(candidate) and name not in PLAIN_ALIASES:
            for substitute in SUBSTITUTES.get(name, []):
                if g.has(substitute):
                    self.note(f"{name} is not in the game yet: {substitute} is used instead")
                    return "Block::" + substitute
        if g.has(candidate):
            return "Block::" + candidate
        return self.drop(name)

    def shaped(self, name, props):
        for suffix, kind in (("_stairs", "stairs"), ("_slab", "slab"), ("_wall", "wall")):
            if not name.endswith(suffix) or name.endswith("_wall_sign") or name.endswith("_wall_torch"):
                continue
            slug = name[: -len(suffix)]
            family = self.game.family_by_slug.get(slug)
            if family is None:
                return self.drop(name)
            _, _, _, has_wall, has_stairs = self.game.families[family]
            if kind == "stairs":
                if not has_stairs:
                    return self.drop(name)
                facing = (DIRS.index(props.get("facing", "north")) + self.stairs_flip) & 3
                half = 1 if props.get("half") == "top" else 0
                return f"shapedStairsBlock({family}, {facing}, {half})"
            if kind == "wall":
                return f"shapedWallBlock({family})" if has_wall else self.drop(name)
            half = {"bottom": "ShapedBottom", "top": "ShapedTop", "double": "ShapedDouble"}[
                props.get("type", "bottom")]
            return f"shapedSlabBlock({family}, {half})"
        return None

    def openable(self, name, props):
        """Doors, trapdoors and fence gates: one enum entry per state."""
        for suffix, make in (("_door", self.door), ("_trapdoor", self.trapdoor),
                             ("_fence_gate", self.gate)):
            if name.endswith(suffix) and name != "iron_trapdoor_x":
                wood = name[: -len(suffix)]
                prefix = WOODS.get(wood) or {"iron": "Iron"}.get(wood)
                if prefix is None:
                    return self.drop(name)
                return make(prefix, name, props)
        return None

    def door(self, prefix, name, props):
        facing = camel(props.get("facing", "north"))
        half = "Top" if props.get("half") == "upper" else "Bottom"
        state = "Open" if props.get("open") == "true" else "Closed"
        entry = f"{prefix}Door{half}{facing}{state}"
        return "Block::" + entry if self.game.has(entry) else self.drop(name)

    def trapdoor(self, prefix, name, props):
        facing = camel(props.get("facing", "north"))
        state = "Open" if props.get("open") == "true" else "Closed"
        entry = f"{prefix}Trapdoor{facing}{state}"
        return "Block::" + entry if self.game.has(entry) else self.drop(name)

    def gate(self, prefix, name, props):
        facing = camel(props.get("facing", "north"))
        state = "Open" if props.get("open") == "true" else "Closed"
        entry = f"{prefix}FenceGate{facing}{state}"
        return "Block::" + entry if self.game.has(entry) else self.drop(name)


# ------------------------------------------------------------------ structure pieces
def entry_name(entry):
    value = entry.get("Name") or entry.get("name") or entry.get("id") or entry.get("Id")
    return value.replace("minecraft:", "")


def entry_props(entry):
    return entry.get("Properties") or entry.get("properties") or {}


class Piece:
    """One .nbt file: cells {(x, y, z): (name, props)} and its jigsaw blocks."""

    def __init__(self, path):
        data = load_nbt(path)
        self.name = Path(path).stem
        self.size = tuple(data["size"])
        palettes = data.get("palettes")
        palette = palettes[0] if palettes else data.get("palette", [])
        self.cells = {}
        self.jigsaws = []
        for block in data.get("blocks", []):
            x, y, z = block["pos"]
            entry = palette[block["state"]]
            name, props = entry_name(entry), dict(entry_props(entry))
            if name == "jigsaw":
                nbt = block.get("nbt") or {}
                orientation = props.get("orientation", "north_up")
                front, _, top = orientation.partition("_")
                self.jigsaws.append({
                    "pos": (x, y, z), "front": front, "top": top or "up",
                    "pool": (nbt.get("pool") or "").replace("minecraft:", ""),
                    "name": (nbt.get("name") or "").replace("minecraft:", ""),
                    "target": (nbt.get("target") or "").replace("minecraft:", ""),
                    "final": (nbt.get("final_state") or "minecraft:air").replace("minecraft:", ""),
                })
                continue
            self.cells[(x, y, z)] = (name, props)


def parse_final_state(text):
    """'minecraft:oak_planks[facing=north]' -> (name, props)"""
    name, _, rest = text.partition("[")
    props = {}
    for part in rest.rstrip("]").split(","):
        if "=" in part:
            key, _, value = part.partition("=")
            props[key.strip()] = value.strip()
    return name.replace("minecraft:", ""), props


def rot_xz(x, z, size_x, size_z, turns):
    """A cell of a piece turned clockwise: the turned box starts at (0, 0)."""
    turns &= 3
    if turns == 0:
        return x, z
    if turns == 1:
        return size_z - 1 - z, x
    if turns == 2:
        return size_x - 1 - x, size_z - 1 - z
    return z, size_x - 1 - x


def vertical(direction):
    return direction in ("up", "down")


class Placed:
    def __init__(self, piece, turns, offset):
        self.piece = piece
        self.turns = turns
        self.offset = offset

    def world(self, pos):
        x, y, z = pos
        rx, rz = rot_xz(x, z, self.piece.size[0], self.piece.size[2], self.turns)
        return (self.offset[0] + rx, self.offset[1] + y, self.offset[2] + rz)

    def direction(self, name):
        return name if vertical(name) else rotate_dir(name, self.turns)


def opposite(direction):
    return {"up": "down", "down": "up"}.get(direction) or rotate_dir(direction, 2)


# which pieces a jigsaw pool may hold (the pool files are not in the project, these are the vanilla ones)
def pool_key(pool):
    last = pool.rsplit("/", 1)[-1]
    if last in ("towers", "tower"):
        return "towers"
    if last in ("feature_plates", "feature_plate"):
        return "feature_plates"
    if last == "features":
        return "features"
    return None


# The wiki: the tower always generates, and up to 15 smaller structures (cages, tents, logs, targets)
# around it with a 1 in 13 chance each, so about one on average and rarely more than 3. The four
# variants carry 0, 1, 1 and 2 of them (a feature plate is only built for a feature).
FEATURE_COUNTS = [0, 1, 1, 2]
LIMITS = {"towers": 1, "feature_plates": 3, "features": 4}
PRIORITY = {"towers": 0, "feature_plates": 1, "features": 2}


def attach(parent, jigsaw, child_piece):
    """Place child_piece so that one of its jigsaws meets `jigsaw` of `parent`; None if none fits."""
    front = parent.direction(jigsaw["front"])
    top = parent.direction(jigsaw["top"])
    for key in child_piece.jigsaws:
        if key["name"] != jigsaw["target"]:
            continue
        for turns in range(4):
            child = Placed(child_piece, turns, (0, 0, 0))
            if child.direction(key["front"]) != opposite(front):
                continue
            if vertical(front) and not vertical(key["top"]) and child.direction(key["top"]) != top:
                continue
            anchor = child.world(key["pos"])
            vector = {"up": (0, 1, 0), "down": (0, -1, 0)}.get(front)
            if vector is None:
                dx, dz = DIR_VECTOR[front]
                vector = (dx, 0, dz)
            origin = parent.world(jigsaw["pos"])
            child.offset = (origin[0] + vector[0] - anchor[0], origin[1] + vector[1] - anchor[1],
                            origin[2] + vector[2] - anchor[2])
            return child
    return None


def assemble_outpost(pieces, variant, report):
    """One complete outpost: base plate + one watchtower + feature plates, each with one feature."""
    tower_name = "watchtower_overgrown" if variant % 2 else "watchtower"
    features = [n for n in ("feature_cage1", "feature_cage2", "feature_cage_with_allays",
                            "feature_logs", "feature_targets", "feature_tent1", "feature_tent2")
                if n in pieces]
    # a different start for every variant, so the four variants carry different features
    features = features[variant * 2 % max(len(features), 1):] + features[:variant * 2 % max(len(features), 1)]
    root = Placed(pieces["base_plate"], 0, (0, 0, 0))
    placed = [root]
    queue = [(root, 0)]
    used = {"towers": 0, "feature_plates": 0, "features": 0}
    used_features = set()
    limits = dict(LIMITS)
    limits["feature_plates"] = limits["features"] = FEATURE_COUNTS[variant % len(FEATURE_COUNTS)]
    while queue:
        parent, depth = queue.pop(0)
        if depth >= 3:
            continue
        features_here = 0
        open_jigsaws = [j for j in parent.piece.jigsaws if pool_key(j["pool"])]
        open_jigsaws.sort(key=lambda j: (PRIORITY[pool_key(j["pool"])], j["pos"]))
        for jigsaw in open_jigsaws:
            key = pool_key(jigsaw["pool"])
            if used[key] >= limits[key]:
                continue
            if key == "features" and (features_here >= 1 or parent.piece.name != "feature_plate"):
                continue   # only a feature plate carries a feature, and only one
            if key == "towers":
                options = [tower_name] if tower_name in pieces else []
            elif key == "feature_plates":
                options = ["feature_plate"] if "feature_plate" in pieces else []
            else:
                options = [n for n in features if n not in used_features]
            if not options:
                continue
            child = None
            for name in options:   # the first one that has a matching jigsaw
                child = attach(parent, jigsaw, pieces[name])
                if child is not None:
                    break
            if child is None:
                report.append(f"  jigsaw at {jigsaw['pos']} of {parent.piece.name}: nothing fits "
                              f"(pool {jigsaw['pool']}, target {jigsaw['target']})")
                continue
            used[key] += 1
            if key == "features":
                features_here += 1
                used_features.add(child.piece.name)
            placed.append(child)
            queue.append((child, depth + 1))
    return placed


def flatten(placed):
    """{(x, y, z): (name, props)} of an assembled structure, moved so the lowest corner is (0, 0, 0)."""
    cells = {}
    for item in placed:
        for pos, (name, props) in item.piece.cells.items():
            target = item.world(pos)
            props = rotate_props(props, item.turns)
            if name in ("air", "cave_air", "void_air") and target in cells:
                continue
            if target in cells and cells[target][0] not in ("air", "cave_air", "void_air"):
                if name in ("air", "cave_air", "void_air"):
                    continue
            cells[target] = (name, props)
        for jigsaw in item.piece.jigsaws:
            target = item.world(jigsaw["pos"])
            name, props = parse_final_state(jigsaw["final"])
            if target not in cells:
                cells[target] = (name, rotate_props(props, item.turns))
    if not cells:
        return {}, (0, 0, 0), (0, 0, 0)
    mins = [min(p[i] for p in cells) for i in range(3)]
    maxs = [max(p[i] for p in cells) for i in range(3)]
    moved = {(x - mins[0], y - mins[1], z - mins[2]): v for (x, y, z), v in cells.items()}
    return moved, (maxs[0] - mins[0] + 1, maxs[1] - mins[1] + 1, maxs[2] - mins[2] + 1), tuple(mins)


def find_anchor(placed, mins):
    """The middle of the watchtower at the level of its chest (the top floor), in the cells of the
    assembled structure. Minecraft spawns the pillagers of an outpost in a box around this point."""
    for item in placed:
        if not item.piece.name.startswith("watchtower"):
            continue
        sx, sy, sz = item.piece.size
        chest_y = None
        for pos, (name, props) in item.piece.cells.items():
            if name == "chest":
                chest_y = pos[1] if chest_y is None else max(chest_y, pos[1])
        if chest_y is None:
            chest_y = max((p[1] for p, (n, _) in item.piece.cells.items() if n not in AIR_NAMES), default=0)
        wx, wy, wz = item.world((sx // 2, chest_y, sz // 2))
        return (wx - mins[0], wy - mins[1], wz - mins[2])
    return None


def single(piece):
    placed = [Placed(piece, 0, (0, 0, 0))]
    return flatten(placed)


# ------------------------------------------------------------------ one variant -> C++ data
class VariantData:
    def __init__(self, ident, cells, size, mapper, embed_override, anchor=None, air_mode=None):
        self.ident = ident
        air_mode = air_mode or AIR_MODE
        self.size = size
        self.anchor = anchor
        sx, sy, sz = size
        descriptors, index = [], {}
        grid = [None] * (sx * sy * sz)
        # The files carry a lot of air (the whole box of every piece). Writing all of it would
        # sweep away the grass and the trees around the structure, so (AIR_MODE "covered") only the
        # air that has a block of the structure above it is kept: rooms, shafts, under roofs.
        highest = {}
        for (x, y, z), (name, props) in cells.items():
            if name not in AIR_NAMES:
                highest[(x, z)] = max(highest.get((x, z), -1), y)
        for (x, y, z), (name, props) in cells.items():
            if name in AIR_NAMES:
                covered = highest.get((x, z), -1) > y
                if air_mode == "water":
                    if not covered:
                        continue                  # open water around the structure stays as it is
                    name, props = "water", {}     # the inside is flooded
                elif air_mode == "none" or (air_mode == "covered" and not covered):
                    continue
            key = (name, tuple(sorted(props.items())))
            if key not in index:
                index[key] = len(descriptors)
                descriptors.append(key)
            grid[(y * sz + z) * sx + x] = index[key]
        ignore_key = ("__ignore__", ())
        index[ignore_key] = len(descriptors)
        descriptors.append(ignore_key)
        self.cells = [index[ignore_key] if c is None else c for c in grid]
        if len(descriptors) > 255:
            sys.exit(f"ERROR: {ident} has {len(descriptors)} different blocks (the limit is 255)")
        self.palettes = []
        for turns in range(4):
            row = []
            for name, props in descriptors:
                if name == "__ignore__":
                    row.append(IGNORE)
                else:
                    row.append(mapper.expression(name, rotate_props(dict(props), turns)))
            self.palettes.append(row)
        self.embed = embed_override if embed_override is not None else self.guess_embed(cells, size)
        if self.anchor is None:                       # no tower: the middle of the footprint
            self.anchor = (size[0] // 2, self.embed, size[2] // 2)

    def guess_embed(self, cells, size):
        """Bottom layers that are as wide as the first one are buried: the first narrower layer is
        the one that stands on the ground."""
        counts = []
        for y in range(size[1]):
            counts.append(sum(1 for (x, yy, z), (n, _) in cells.items()
                              if yy == y and n not in ("air", "cave_air", "void_air")))
        if not counts or counts[0] == 0:
            return 0
        embed = 0
        while embed < len(counts) - 1 and embed < 4 and counts[embed] >= 0.9 * counts[0]:
            embed += 1
        return max(embed, 1)

    def profile(self, cells):
        sx, sy, sz = self.size
        return [sum(1 for (x, y, z), (n, _) in cells.items()
                    if y == layer and n not in ("air", "cave_air", "void_air")) for layer in range(sy)]


# ------------------------------------------------------------------ output
HEADER_HPP = '''#pragma once
// Generated by tools/convert_structures.py from the vanilla structure files. Do not edit.
// STRUCTURES_V1: data of the structures World.cpp places (desert well, pillager outpost ...).
#include "Chunk.hpp"

namespace structures {

// A cell the structure does not touch (the terrain stays).
inline constexpr Block IgnoreBlock = static_cast<Block>(0xFFFF);

struct Variant {
    int sizeX;
    int sizeY;
    int sizeZ;
    const Block* palette;        // 4 turns of paletteSize entries: palette[turn * paletteSize + index]
    int paletteSize;
    const unsigned char* cells;  // palette index of the cell (x, y, z): [(y * sizeZ + z) * sizeX + x]
    int embed;                   // bottom layers that are buried in the ground
    int anchorX;                 // the middle of the watchtower at its chest level (outposts) or of
    int anchorY;                 // the structure (wells), in cells of the unturned variant
    int anchorZ;
};

struct Kind {
    const char* name;
    const Variant* variants;
    int variantCount;
};

// nullptr when the kind is not in the data.
const Kind* findKind(const char* name);

// Width (x) and depth (z) of a variant turned `turn` times.
inline int footprintWidth(const Variant& v, int turn) { return (turn & 1) ? v.sizeZ : v.sizeX; }
inline int footprintDepth(const Variant& v, int turn) { return (turn & 1) ? v.sizeX : v.sizeZ; }

// The cell of the turned variant at (rx, rz) (counted from its corner) -> the cell of the piece.
inline void toLocal(const Variant& v, int turn, int rx, int rz, int& lx, int& lz) {
    switch (turn & 3) {
    case 0: lx = rx; lz = rz; break;
    case 1: lx = rz; lz = v.sizeZ - 1 - rx; break;
    case 2: lx = v.sizeX - 1 - rx; lz = v.sizeZ - 1 - rz; break;
    default: lx = v.sizeX - 1 - rz; lz = rx; break;
    }
}

// A cell (lx, lz) of the variant -> the same cell of the variant turned `turn` times (from its corner).
inline void toTurned(const Variant& v, int turn, int lx, int lz, int& rx, int& rz) {
    switch (turn & 3) {
    case 0: rx = lx; rz = lz; break;
    case 1: rx = v.sizeZ - 1 - lz; rz = lx; break;
    case 2: rx = v.sizeX - 1 - lx; rz = v.sizeZ - 1 - lz; break;
    default: rx = lz; rz = v.sizeX - 1 - lx; break;
    }
}

inline Block blockAt(const Variant& v, int turn, int lx, int ly, int lz) {
    const unsigned char index = v.cells[(ly * v.sizeZ + lz) * v.sizeX + lx];
    return v.palette[(turn & 3) * v.paletteSize + index];
}

}  // namespace structures
'''


def write_output(kinds, out_cpp, out_hpp):
    out_hpp.write_text(HEADER_HPP, encoding="utf-8")
    lines = [
        "// Generated by tools/convert_structures.py from the vanilla structure files. Do not edit.",
        '#include "StructureData.hpp"',
        "",
        "#include <cstring>",
        "",
        "namespace structures {",
        "namespace {",
        "",
    ]
    written = set()
    for kind, variants in kinds:
        for v in variants:
            if v.ident in written:
                continue
            written.add(v.ident)
            palette = []
            for turn in range(4):
                palette.extend(v.palettes[turn])
            lines.append(f"const Block {v.ident}Palette[] = {{")
            for start in range(0, len(palette), 3):
                lines.append("    " + ", ".join(palette[start:start + 3]) + ",")
            lines.append("};")
            lines.append(f"const unsigned char {v.ident}Cells[] = {{")
            for start in range(0, len(v.cells), 40):
                lines.append("    " + ",".join(str(c) for c in v.cells[start:start + 40]) + ",")
            lines.append("};")
            lines.append("")
        lines.append(f"const Variant {kind}Variants[] = {{")
        for v in variants:
            lines.append("    {%d, %d, %d, %sPalette, %d, %sCells, %d, %d, %d, %d}," % (
                v.size[0], v.size[1], v.size[2], v.ident, len(v.palettes[0]), v.ident, v.embed,
                v.anchor[0], v.anchor[1], v.anchor[2]))
        lines.append("};")
        lines.append("")
    lines.append("const Kind kKinds[] = {")
    for kind, variants in kinds:
        lines.append('    {"%s", %sVariants, %d},' % (kind, kind, len(variants)))
    lines += ["};", "", "}  // namespace", "",
              "const Kind* findKind(const char* name) {",
              "    for (const Kind& kind : kKinds) {",
              "        if (std::strcmp(kind.name, name) == 0) return &kind;",
              "    }",
              "    return nullptr;",
              "}", "", "}  // namespace structures", ""]
    out_cpp.write_text("\n".join(lines), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=str(ROOT / "structers" / "overworld"))
    ap.add_argument("--chunk", default=str(ROOT / "src" / "Chunk.hpp"))
    ap.add_argument("--shaped", default=str(ROOT / "src" / "ShapedBlocks.hpp"))
    ap.add_argument("--out-dir", default=str(ROOT / "src"))
    ap.add_argument("--embed", action="append", default=[], help="kind=layers, e.g. desert_well=3")
    ap.add_argument("--stairs-flip", type=int, default=0, choices=[0, 1, 2, 3],
                    help="turn every stairs by n quarter turns if they face the wrong way in the game")
    ap.add_argument("--air", choices=["covered", "all", "none"], default="covered",
                    help="covered (default): only air under a block of the structure is written; "
                         "all: every air cell of the files (clears the terrain around); none: no air")
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--jigsaws", action="store_true", help="print the jigsaw blocks of every piece and stop")
    args = ap.parse_args()
    global AIR_MODE
    AIR_MODE = args.air
    embeds = {}
    for item in args.embed:
        key, _, value = item.partition("=")
        embeds[key] = int(value)

    if args.jigsaws:
        for path in sorted(Path(args.source).rglob("*.nbt")):
            piece = Piece(path)
            print(f"{path.parent.name}/{piece.name}: size {piece.size}, {len(piece.jigsaws)} jigsaw(s)")
            for j in piece.jigsaws:
                print(f"    at {j['pos']} {j['front']}_{j['top']}  pool={j['pool']}  name={j['name']}  "
                      f"target={j['target']}  final={j['final']}")
        return

    game = Game(args.chunk, args.shaped)
    mapper = Mapper(game, args.stairs_flip)
    source = Path(args.source)
    kinds = []
    report = []

    # ---- desert well: the well (the suspicious sand piece is only a few blocks of sand to dig)
    well_path = source / "desert_well" / "well.nbt"
    if well_path.exists():
        cells, size, _ = single(Piece(well_path))
        kinds.append(("desert_well", [VariantData("kDesertWell0", cells, size, mapper, embeds.get("desert_well"))]))
        well = kinds[-1][1][0]
        report.append(f"desert_well: size {size}, embed {well.embed}, layer counts {well.profile(cells)}")
    else:
        print(f"note: {well_path} not found, no desert well")

    # ---- pillager outpost: assembled from its pieces with the jigsaw blocks
    outpost_dir = source / "pillager_outpost"
    if outpost_dir.is_dir() and (outpost_dir / "base_plate.nbt").exists():
        pieces = {p.stem: Piece(p) for p in sorted(outpost_dir.glob("*.nbt"))}
        variants = []
        for number in range(4):
            problems = []
            placed = assemble_outpost(pieces, number, problems)
            cells, size, mins = flatten(placed)
            anchor = find_anchor(placed, mins)
            data = VariantData(f"kPillagerOutpost{number}", cells, size, mapper, embeds.get("pillager_outpost"), anchor)
            variants.append(data)
            report.append(f"pillager_outpost variant {number}: {len(placed)} pieces "
                          f"({', '.join(p.piece.name for p in placed)}), size {size}, embed {data.embed}, "
                          f"tower anchor {data.anchor}")
            report.append(f"  layer counts {data.profile(cells)}")
            for item in placed:
                report.append(f"    {item.piece.name}: turns {item.turns}, offset {item.offset}")
            report.extend(problems)
        kinds.append(("pillager_outpost", variants))
    else:
        print(f"note: {outpost_dir}/base_plate.nbt not found, no pillager outpost")

    # ---- the easy structures: every file is a variant (ruined portal, shipwrecks, ocean ruins) ...
    default_embed = {"ruined_portal": 1, "shipwreck": 2, "shipwreck_beached": 1,
                     "underwater_ruin_warm": 1, "underwater_ruin_cold": 1}

    def simple_kind(kind, folder, keep, repeat, air_mode):
        directory = source / folder
        files = [f for f in sorted(directory.glob("*.nbt")) if keep(f.stem)] if directory.is_dir() else []
        if not files:
            print(f"note: no files for {kind} in {directory}")
            return
        camel_kind = camel(kind)
        embed = embeds.get(kind, default_embed.get(kind))
        variants, summary = [], []
        for number, path in enumerate(files):
            cells, size, _ = single(Piece(path))
            data = VariantData(f"k{camel_kind}{number}", cells, size, mapper, embed, None, air_mode)
            variants.extend([data] * repeat(path.stem))
            summary.append(f"{path.stem} {size[0]}x{size[1]}x{size[2]}")
        kinds.append((kind, variants))
        report.append(f"{kind}: {len(files)} pieces ({len(variants)} entries with the weights), embed {embed}, "
                      f"air '{air_mode}'")
        report.append("    " + ", ".join(summary[:12]) + (" ..." if len(summary) > 12 else ""))

    simple_kind("ruined_portal", "ruined_portal", lambda n: True,
                lambda n: 1 if n.startswith("giant") else 6, "covered")      # giants: about 5%
    simple_kind("shipwreck", "shipwreck", lambda n: True, lambda n: 1, "water")
    simple_kind("shipwreck_beached", "shipwreck", lambda n: not n.startswith("upsidedown"),
                lambda n: 1, "covered")
    simple_kind("underwater_ruin_warm", "underwater_ruin",
                lambda n: n.startswith("warm_") or n.startswith("big_warm"),
                lambda n: 1 if n.startswith("big_") else 3, "water")
    simple_kind("underwater_ruin_cold", "underwater_ruin",
                lambda n: not (n.startswith("warm_") or n.startswith("big_warm")),
                lambda n: 1 if n.startswith("big_") else 3, "water")

    # ---- ... and the igloo: a top, and half of the time a shaft of middle pieces and a lab below it
    igloo_dir = source / "igloo"
    if all((igloo_dir / f"{name}.nbt").exists() for name in ("top", "middle", "bottom")):
        parts = {name: Piece(igloo_dir / f"{name}.nbt") for name in ("top", "middle", "bottom")}
        variants = []
        for number, depth in enumerate([0, 0, 5, 9]):       # Minecraft: 4 to 11 pieces deep, 50% of them
            placed = [Placed(parts["top"], 0, (0, 0, 0))]
            if depth:
                for step in range(depth - 1):                 # the offsets of Minecraft's IglooPieces
                    placed.append(Placed(parts["middle"], 0, (2, -3 - 3 * step, 4)))
                placed.append(Placed(parts["bottom"], 0, (0, -3 - 3 * depth, -2)))
            cells, size, mins = flatten(placed)
            embed = embeds.get("igloo", 1 - mins[1])          # the floor of the top is the ground block
            data = VariantData(f"kIgloo{number}", cells, size, mapper, embed, None, "covered")
            variants.append(data)
            report.append(f"igloo variant {number}: {'top only' if not depth else f'top + {depth - 1} middle + bottom'}"
                          f", size {size}, embed {embed}")
        kinds.append(("igloo", variants))
        ladders = {name: sorted({(x, z) for (x, y, z), (n, _) in piece.cells.items() if n == "ladder"})
                   for name, piece in parts.items()}
        report.append(f"    ladder columns (x, z) per piece: {ladders}  <- they should line up with the offsets above")
    else:
        print(f"note: igloo pieces (top, middle, bottom) not found in {igloo_dir}")

    if not kinds:
        sys.exit("ERROR: no structure files found under " + str(source))
    out_dir = Path(args.out_dir)
    write_output(kinds, out_dir / "StructureData.cpp", out_dir / "StructureData.hpp")
    print(f"wrote {out_dir / 'StructureData.hpp'} and {out_dir / 'StructureData.cpp'}")
    for line in report:
        print(line)
    if mapper.unsupported:
        print("\nVanilla blocks the game does not have (left out, the terrain stays): " +
              ", ".join(f"{n} x{c}" for n, c in sorted(mapper.unsupported.items(), key=lambda kv: -kv[1])))
    for text, count in mapper.notes.items():
        print(f"note: {text} ({count} palette entries)")
    if args.debug:
        for kind, variants in kinds:
            for v in variants:
                print(f"\n{v.ident}: palette of turn 0: {v.palettes[0]}")


if __name__ == "__main__":
    main()
