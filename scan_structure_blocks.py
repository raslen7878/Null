#!/usr/bin/env python3
"""Lists every block used by the vanilla structure files that the game does not have yet.

Run from the project root (the folder that contains src/ and structers/):
    python3 scan_structure_blocks.py
    python3 scan_structure_blocks.py --roots structers/overworld structers/nether
    python3 scan_structure_blocks.py --chunk src/Chunk.hpp --out structure_blocks_report.txt

It reads the palette of every .nbt file (gzip NBT), counts how many blocks of each type the
structure really places, and compares the names with the `enum class Block` in Chunk.hpp.

Result for every vanilla block name:
  ok      : the enum has a block with that name (snake_case -> CamelCase)
  alias   : found after a small rename (wall_torch -> Torch, potted_x -> x ...)
  shaped  : a stairs / slab / wall whose base block exists (the shaped-block system handles it)
  variants: the enum has blocks that START with that name (OakDoor -> OakDoorBottomEastClosed...),
            so doors, signs, fence gates, beds... are there, one entry per state
  MISSING : nothing found. A "maybe" column shows the closest enum name, so you can spot a
            block that exists under another name (oak_log is Wood in your enum, for example).

Only reads files. Nothing in the project is changed.
"""
import argparse
import difflib
import gzip
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

IGNORED = {
    "air", "cave_air", "void_air", "jigsaw", "structure_void", "structure_block",
}


# ------------------------------------------------------------------ NBT reader
class Reader:
    def __init__(self, data):
        self.d = data
        self.i = 0

    def take(self, n):
        b = self.d[self.i:self.i + n]
        self.i += n
        return b

    def read(self, tag):
        if tag == 1:
            return struct.unpack(">b", self.take(1))[0]
        if tag == 2:
            return struct.unpack(">h", self.take(2))[0]
        if tag == 3:
            return struct.unpack(">i", self.take(4))[0]
        if tag == 4:
            return struct.unpack(">q", self.take(8))[0]
        if tag == 5:
            return struct.unpack(">f", self.take(4))[0]
        if tag == 6:
            return struct.unpack(">d", self.take(8))[0]
        if tag == 7:
            n = struct.unpack(">i", self.take(4))[0]
            self.take(n)
            return None
        if tag == 8:
            n = struct.unpack(">H", self.take(2))[0]
            return self.take(n).decode("utf-8", "replace")
        if tag == 9:
            inner = self.take(1)[0]
            n = struct.unpack(">i", self.take(4))[0]
            return [self.read(inner) for _ in range(n)]
        if tag == 10:
            out = {}
            while True:
                t = self.take(1)[0]
                if t == 0:
                    return out
                name = self.read(8)
                out[name] = self.read(t)
        if tag == 11:
            n = struct.unpack(">i", self.take(4))[0]
            self.take(4 * n)
            return None
        if tag == 12:
            n = struct.unpack(">i", self.take(4))[0]
            self.take(8 * n)
            return None
        raise ValueError(f"unknown NBT tag {tag}")


def load_nbt(path):
    raw = path.read_bytes()
    try:
        raw = gzip.decompress(raw)
    except OSError:
        pass  # already uncompressed
    r = Reader(raw)
    if r.take(1)[0] != 10:
        raise ValueError("root is not a compound")
    r.read(8)  # root name
    return r.read(10)


ID_RE = re.compile(r"^(minecraft:)?[a-z0-9_]+$")


def entry_name(entry):
    """Block name of one palette entry (compound with Name / name / Id, or a plain string)."""
    if isinstance(entry, str):
        return entry if ID_RE.match(entry) else None
    if isinstance(entry, dict):
        for key in ("Name", "name", "Id", "id", "block", "Block"):
            value = entry.get(key)
            if isinstance(value, str) and ID_RE.match(value):
                return value
        for value in entry.values():  # any string that looks like a block id
            if isinstance(value, str) and ID_RE.match(value) and ":" in value:
                return value
    return None


def palette_names(palette):
    names = [entry_name(e) for e in palette]
    return names if names and all(n for n in names) else None


def find_palettes(node, found=None, path=""):
    """Every list that looks like a block palette, anywhere in the file."""
    if found is None:
        found = []
    if isinstance(node, dict):
        for key, value in node.items():
            find_palettes(value, found, path + "/" + key)
    elif isinstance(node, list):
        names = palette_names(node) if node and isinstance(node[0], (dict, str)) else None
        if names and "palette" in path.lower():
            found.append((path, names))
        else:
            for value in node:
                find_palettes(value, found, path)
    return found


def outline(node, depth=0, limit=3):
    """Short description of an NBT tree, for the unreadable-file diagnostics."""
    pad = "    " * depth
    if isinstance(node, dict):
        lines = []
        for key, value in list(node.items())[:12]:
            if isinstance(value, (dict, list)) and depth < limit:
                kind = "compound" if isinstance(value, dict) else f"list[{len(value)}]"
                lines.append(f"{pad}{key}: {kind}")
                lines.extend(outline(value, depth + 1, limit))
            else:
                lines.append(f"{pad}{key}: {repr(value)[:70]}")
        return lines
    if isinstance(node, list):
        lines = []
        for value in node[:2]:
            if isinstance(value, (dict, list)) and depth < limit:
                lines.append(f"{pad}- {'compound' if isinstance(value, dict) else 'list'}")
                lines.extend(outline(value, depth + 1, limit))
            else:
                lines.append(f"{pad}- {repr(value)[:70]}")
        return lines
    return [pad + repr(node)[:70]]


def block_counts(root):
    """{vanilla block name: number of placed blocks} for one structure."""
    palettes = find_palettes(root)
    if not palettes:
        raise ValueError("no block palette found")
    palette = palettes[0][1]
    counts = Counter()
    blocks = root.get("blocks")
    if isinstance(blocks, list):
        for block in blocks:
            state = block.get("state") if isinstance(block, dict) else None
            if isinstance(state, int) and 0 <= state < len(palette):
                counts[palette[state].replace("minecraft:", "")] += 1
    for _, names in palettes:  # variants that only exist in the other palettes
        for name in names:
            counts.setdefault(name.replace("minecraft:", ""), 0)
    return counts


# ------------------------------------------------------------------ Block enum
def enum_names(chunk_hpp):
    """Names of `enum class Block`, including the ones written by function-like macros
    (DYED_BED_STATES(White), WOOD_DOOR_STATES(Spruce) ...)."""
    text = chunk_hpp.read_text(encoding="utf-8", errors="replace")
    start = text.find("enum class Block")
    if start < 0:
        sys.exit("ERROR: 'enum class Block' not found in " + str(chunk_hpp))
    start = text.find("{", start)
    end = text.find("\n};", start)
    body = text[start + 1:end]
    body = re.sub(r"//[^\n]*", "", body)
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    body = body.replace("\\\n", " ")  # join lines that end with a backslash
    # collect the macros, then drop every preprocessor line
    macros = {}
    for m in re.finditer(r"^[ \t]*#[ \t]*define[ \t]+(\w+)\(([^)]*)\)[ \t]*(.*)$", body, re.M):
        params = [x.strip() for x in m.group(2).split(",") if x.strip()]
        macros[m.group(1)] = (params, m.group(3))
    body = re.sub(r"^[ \t]*#.*$", "", body, flags=re.M)
    for name, (params, macro_body) in macros.items():
        def expand(match, params=params, macro_body=macro_body):
            args = [a.strip() for a in match.group(1).split(",")]
            out = macro_body
            for param, arg in zip(params, args):
                out = re.sub(rf"\b{re.escape(param)}\s*##\s*", arg, out)
                out = re.sub(rf"\s*##\s*{re.escape(param)}\b", arg, out)
                out = re.sub(rf"\b{re.escape(param)}\b", arg, out)
            return " " + out + " "
        body = re.sub(rf"\b{re.escape(name)}\s*\(([^)]*)\)", expand, body)
    names = set()
    depth = 0
    token = ""
    for ch in body + ",":
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)", token)
            if m:
                names.add(m.group(1))
            token = ""
        else:
            token += ch
    return names


def camel(name):
    return "".join(part[:1].upper() + part[1:] for part in name.split("_") if part)


SHAPED = ("_stairs", "_slab", "_wall")

# vanilla names the enum spells differently
# (oak_planks is NOT here on purpose: the game only has "WoodenPlanks" as a crafting item,
# there is no oak planks block in the enum yet, so the scanner reports it as MISSING)
ALIASES = {
    "soul_sand": "SouldSand", "sulfur": "Sulfer", "potent_sulfur": "PotentSulfer",
    "smithing_table": "SmitingTable", "glowstone": "glowstone",
    "chiseled_polished_blackstone": "ChiseldPolishedBlackstone",
    "cracked_polished_blackstone_bricks": "CrackedPolishedBlackStoneBrick",
    "red_poplar_leaves": "RedPopularLeaves",
    "grass_block": "Grass",
    "snow_block": "Snow",
    "bricks": "BrickBlock",
    "mud": "MudBlock",
}

# vanilla names whose states are stored by a family of enum entries with another prefix
PREFIX_ALIASES = {
    "carrots": "CarrotStage",
    "potatoes": "PotatoStage",
    "redstone_wire": "RedstoneDust",
    "rail": "RailState",
    "comparator": "RedstoneComparatorState",
    "sticky_piston": "PistonState",
}


def candidates(name):
    """Possible enum names for a vanilla block name, most likely first."""
    out = [camel(name)]
    if name.startswith("oak_"):
        out.append(camel(name[4:]))
    if name == "oak_log":
        out.append("Wood")
    if name == "oak_leaves":
        out.append("Leaves")
    if name.startswith("wall_"):
        out.append(camel(name[5:]))
    if name.endswith("_wall_sign"):
        out.append(camel(name.replace("_wall_sign", "_sign")))
    if name.endswith("_wall_hanging_sign"):
        out.append(camel(name.replace("_wall_hanging_sign", "_hanging_sign")))
    if name.endswith("_wall_banner"):
        out.append(camel(name.replace("_wall_banner", "_banner")))
    if name.startswith("potted_"):
        out.append(camel(name[7:]))
        out.append("FlowerPot")
    if name.endswith("_bricks"):
        out.append(camel(name[:-1]))
    if name.endswith("_brick"):
        out.append(camel(name + "s"))
    return out


def classify(name, enum):
    if name in IGNORED:
        return "ignored", ""
    cands = candidates(name)
    if cands[0] in enum:
        return "ok", cands[0]
    if ALIASES.get(name) in enum:
        return "alias", ALIASES[name]
    for c in cands[1:]:
        if c in enum:
            return "alias", c
    prefix_alias = PREFIX_ALIASES.get(name)
    if prefix_alias and any(e.startswith(prefix_alias) for e in enum):
        return "variants", prefix_alias + "* (check)"
    if (name.endswith("_button") and "RedstoneButtonState0" in enum) or (
            name.endswith("_pressure_plate") and "RedstonePressurePlateState0" in enum):
        return "variants", "RedstoneButton/PressurePlateState* (check the wood / stone type)"
    if name.endswith("_bed") and "BedFootNorth" in enum:
        return "variants", "BedFoot*/BedHead* (check the colour)"
    prefix = cands[0]
    if (prefix + "State0") in enum:                      # Bell -> BellState0 .. BellStateLast
        return "variants", prefix + "State*"
    if len(prefix) >= 5 and any(e.startswith(prefix) for e in enum):
        return "variants", prefix + "*"
    for suffix in SHAPED:
        if name.endswith(suffix):
            base = name[: -len(suffix)]
            bases = [base, base + "s", base + "_planks", base + "_block"]
            if base.startswith("oak"):
                bases.append("oak_planks")
            for b in bases:
                for c in candidates(b):
                    if c in enum:
                        return "shaped", c
            return "MISSING", "base: " + camel(base)
    close = difflib.get_close_matches(cands[0], sorted(enum), n=1, cutoff=0.8)
    return "MISSING", (close[0] if close else "")


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--roots", nargs="+", default=["structers/overworld", "structers/nether"],
                    help="folders with the .nbt files (do not list both data/ and overworld/: "
                         "they are copies of each other)")
    ap.add_argument("--chunk", default=None, help="path of Chunk.hpp (default: src/Chunk.hpp)")
    ap.add_argument("--out", default="structure_blocks_report.txt")
    args = ap.parse_args()

    chunk = Path(args.chunk) if args.chunk else next(
        (p for p in (Path("src/Chunk.hpp"), Path("Chunk.hpp")) if p.exists()), None)
    if not chunk or not chunk.exists():
        sys.exit("ERROR: Chunk.hpp not found (use --chunk)")
    enum = enum_names(chunk)
    print(f"{len(enum)} block names in the enum ({chunk})")

    report = []
    for root_dir in args.roots:
        root = Path(root_dir)
        files = sorted(root.rglob("*.nbt"))
        if not files:
            print(f"no .nbt files under {root}")
            continue
        total = Counter()
        used_by = defaultdict(Counter)  # block -> {family: count}
        bad = 0
        bad_by_family = Counter()
        samples = {}
        for f in files:
            try:
                tree = load_nbt(f)
                counts = block_counts(tree)
            except Exception as exc:  # damaged / unusual file
                bad += 1
                rel = f.relative_to(root).parts
                bad_by_family[rel[0] if len(rel) > 1 else f.stem] += 1
                key = f"{type(exc).__name__}: {exc}"
                if key not in samples:
                    try:
                        samples[key] = (f, outline(tree))
                    except Exception:
                        samples[key] = (f, ["(file could not be parsed as NBT)"])
                continue
            rel = f.relative_to(root).parts
            family = rel[0] if len(rel) > 1 else f.stem
            if family == "village" and len(rel) > 2:
                family = "village/" + rel[1]
            for name, n in counts.items():
                total[name] += n
                used_by[name][family] += n

        status = {name: classify(name, enum) for name in total}
        missing = sorted((n for n in total if status[n][0] == "MISSING"),
                         key=lambda n: -total[n])
        report.append(f"=== {root}: {len(files)} files ({bad} unreadable), "
                      f"{len(total)} block types ===")
        summary = Counter(s[0] for s in status.values())
        report.append("ok {ok}, alias {alias}, variants {variants}, shaped {shaped}, "
                      "MISSING {MISSING}, ignored {ignored}".format(**{k: summary.get(k, 0)
                      for k in ("ok", "alias", "variants", "shaped", "MISSING", "ignored")}))
        if bad:
            report.append("")
            report.append("Unreadable files per family: " +
                          ", ".join(f"{k} {v}" for k, v in bad_by_family.most_common()))
            for key, (path, lines) in samples.items():
                report.append(f"  error '{key}' first seen in {path}")
                report.append("  what is inside that file:")
                report.extend("    " + ln for ln in lines[:40])
        report.append("")
        report.append("MISSING blocks (most used first):")
        report.append(f"{'block':38}{'placed':>9}  {'maybe':26}used by")
        for n in missing:
            fams = ", ".join(f for f, _ in used_by[n].most_common(4))
            report.append(f"{n:38}{total[n]:>9}  {status[n][1]:26}{fams}")
        report.append("")
        report.append("Found under another name (alias / variants / shaped):")
        for n in sorted(total):
            if status[n][0] in ("alias", "variants", "shaped"):
                report.append(f"  {n:36} -> {status[n][1]}   ({status[n][0]})")
        report.append("")
        by_family = defaultdict(set)
        for n in missing:
            for fam in used_by[n]:
                by_family[fam].add(n)
        report.append("Missing blocks per structure family:")
        for fam, names in sorted(by_family.items(), key=lambda kv: -len(kv[1])):
            report.append(f"  {fam:28}{len(names):>3}  {', '.join(sorted(names))}")
        report.append("")

    text = "\n".join(report)
    Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    print(f"\nFull report saved to {args.out}")


if __name__ == "__main__":
    main()
