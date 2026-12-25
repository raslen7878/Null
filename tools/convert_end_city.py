#!/usr/bin/env python3
"""convert_end_city.py - turns Minecraft End City structure files (.nbt) into end/EndCityData.cpp.

    python3 tools/convert_end_city.py [nbt_dir] [output.cpp]

nbt_dir   default: end/assets/structures/end_city   (the files of the game: base_floor.nbt, ...)
output    default: end/EndCityData.cpp

Every piece becomes a dense table of blocks (palette index per cell) plus a list of markers
(shulker spawns, chest loot spots, chests, ladders, ...). Blocks the End cannot show yet
(chests, ladders, brewing stand, dragon head) are left alone when the piece is placed.
Run it again after adding more pieces (third_floor_1, third_floor_2, third_roof, tower_base,
tower_piece, tower_top): the generator uses whatever pieces exist.
"""

import gzip
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent


# ---- a small NBT reader (no dependencies) ----------------------------------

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
        value = list(r.data[r.pos:r.pos + n])
        r.pos += n
        return value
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
    if tag == 11: return [r.unpack(">i") for _ in range(r.unpack(">i"))]
    if tag == 12: return [r.unpack(">q") for _ in range(r.unpack(">i"))]
    raise ValueError(f"unknown NBT tag {tag}")


def load_nbt(path):
    raw = Path(path).read_bytes()
    data = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    r = Reader(data)
    tag = r.unpack(">b")
    r.string()
    return read_payload(r, tag)


# ---- block mapping ------------------------------------------------------------

FACING = {"east": 0, "west": 1, "south": 2, "north": 3}          # same numbering as stairsOf()
SHAPE = {"straight": 0, "inner_left": 1, "inner_right": 2, "outer_left": 3, "outer_right": 4}
ROD = {"up": "Block::EndRod", "down": "Block::EndRodDown", "north": "Block::EndRodNorth",
       "south": "Block::EndRodSouth", "east": "Block::EndRodEast", "west": "Block::EndRodWest"}
MARKER_KIND = {"Sentry": 0, "Chest": 1, "Elytra": 2}
KIND_CHEST, KIND_LADDER, KIND_DECOR, KIND_OTHER = 3, 4, 5, 9
KIND_DRAGON_HEAD, KIND_BREWING_STAND = 6, 7
IGNORE = "IgnoreBlock"
unsupported = set()


def block_expression(entry):
    name = (entry.get("id") or entry.get("Name")).replace("minecraft:", "")
    props = entry.get("properties") or entry.get("Properties") or {}
    if name == "air":
        return "Block::Air"
    if name in ("structure_block", "chest", "ladder", "brewing_stand", "dragon_wall_head", "dragon_head"):
        return IGNORE
    if name == "purpur_block":
        return "Block::PurpurBlock"
    if name == "purpur_pillar":
        return {"y": "Block::PurpurPillar", "x": "Block::PurpurPillarX", "z": "Block::PurpurPillarZ"}[props.get("axis", "y")]
    if name == "end_stone_bricks":
        return "Block::EndStoneBricks"
    if name == "magenta_stained_glass":
        return "Block::MagentaGlass"
    if name == "obsidian":
        return "Block::Obsidian"
    if name == "purpur_slab":
        kind = props.get("type", "bottom")
        return {"bottom": "Block::PurpurSlab", "top": "Block::PurpurSlabTop", "double": "Block::PurpurBlock"}[kind]
    if name == "purpur_stairs":
        return "stairsOf(false, {}, {}, {})".format(
            FACING[props["facing"]], "true" if props.get("half") == "top" else "false",
            SHAPE[props.get("shape", "straight")])
    if name == "end_rod":
        return ROD[props.get("facing", "up")]
    unsupported.add(name)
    return IGNORE


def identifier(name):
    return "k" + "".join(part.capitalize() for part in name.split("_"))


def convert_piece(path):
    data = load_nbt(path)
    sx, sy, sz = data["size"]
    palette = data["palette"]
    expressions = [block_expression(entry) for entry in palette]
    # Dense table: index = (y * sz + z) * sx + x. Cells the file does not mention stay Ignore.
    unique = []
    for expression in expressions:
        if expression not in unique:
            unique.append(expression)
    if IGNORE not in unique:
        unique.append(IGNORE)
    cells = [unique.index(IGNORE)] * (sx * sy * sz)
    markers = []
    for block in data["blocks"]:
        x, y, z = block["pos"]
        entry = palette[block["state"]]
        name = (entry.get("id") or entry.get("Name")).replace("minecraft:", "")
        props = entry.get("properties") or entry.get("Properties") or {}
        cells[(y * sz + z) * sx + x] = unique.index(expressions[block["state"]])
        if name == "structure_block":
            metadata = (block.get("nbt") or {}).get("metadata", "")
            markers.append((x, y, z, MARKER_KIND.get(metadata, KIND_OTHER), 0))
        elif name == "chest":
            markers.append((x, y, z, KIND_CHEST, FACING.get(props.get("facing", "north"), 3)))
        elif name == "ladder":
            markers.append((x, y, z, KIND_LADDER, FACING.get(props.get("facing", "north"), 3)))
        elif name == "brewing_stand":
            markers.append((x, y, z, KIND_BREWING_STAND, 0))
        elif name == "dragon_wall_head":
            markers.append((x, y, z, KIND_DRAGON_HEAD, FACING.get(props.get("facing", "north"), 3)))
        elif name == "dragon_head":
            # standing on the floor: rotation 0 south, 4 west, 8 north, 12 east (nearest quarter)
            turn = int(round(int(props.get("rotation", "0")) / 4.0)) % 4
            markers.append((x, y, z, KIND_DRAGON_HEAD, (2, 1, 3, 0)[turn]))
    return Path(path).stem, (sx, sy, sz), unique, cells, markers


def main():
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "end" / "assets" / "structures" / "end_city"
    output = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "end" / "EndCityData.cpp"
    files = sorted(source.glob("*.nbt"))
    if not files:
        raise SystemExit(f"No .nbt files in {source}")
    pieces = [convert_piece(path) for path in files]

    lines = [
        "// Generated by tools/convert_end_city.py from the End City structure files. Do not edit.",
        '#include "EndCityData.hpp"',
        "",
        "namespace end_dim {",
        "namespace {",
        "",
    ]
    for name, size, palette, cells, markers in pieces:
        ident = identifier(name)
        lines.append(f"constexpr Block {ident}Palette[] = {{{', '.join(palette)}}};")
        body = []
        for start in range(0, len(cells), 40):
            body.append("    " + ",".join(str(c) for c in cells[start:start + 40]) + ",")
        lines.append(f"constexpr unsigned char {ident}Cells[] = {{")
        lines.extend(body)
        lines.append("};")
        if markers:
            entries = ", ".join("{%d,%d,%d,%d,%d}" % m for m in markers)
            lines.append(f"constexpr EndCityMarker {ident}Markers[] = {{{entries}}};")
        lines.append("")
    lines.append("constexpr EndCityPieceData kPieces[] = {")
    for name, size, palette, cells, markers in pieces:
        ident = identifier(name)
        marker_ref = f"{ident}Markers" if markers else "nullptr"
        lines.append('    {"%s", %d, %d, %d, %sPalette, %d, %sCells, %s, %d},' % (
            name, size[0], size[1], size[2], ident, len(palette), ident, marker_ref, len(markers)))
    lines += [
        "};",
        "",
        "}",
        "",
        "const EndCityPieceData* findEndCityPiece(const char* name) {",
        "    for (const EndCityPieceData& piece : kPieces) {",
        "        const char* a = piece.name;",
        "        const char* b = name;",
        "        while (*a != 0 && *a == *b) { ++a; ++b; }",
        "        if (*a == *b) return &piece;",
        "    }",
        "    return nullptr;",
        "}",
        "",
        "}",
        "",
    ]
    output.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {output} ({len(pieces)} pieces: {', '.join(p[0] for p in pieces)})")
    if unsupported:
        print("note: skipped blocks the End does not have:", ", ".join(sorted(unsupported)))


if __name__ == "__main__":
    main()
