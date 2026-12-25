#!/usr/bin/env python3
"""REDSTONE_DISPENSER: dispenser + dropper as BLOCKS (phase 1: no storage / no firing yet).
 * Chunk.hpp: Block enum gets DispenserState0..+23 (kind(2) x facing(6) x triggered(2)), after TargetStateLast;
   TextureTile enum gets 4 tiles 621..624 (BlockRows 104 -> 105 in TextureAtlasLayout.hpp).
 * redstone/BlockStates.hpp: isDispenser, dispenserBlock(dropper, facing, triggered), dispenserIsDropper,
   dispenserFacing, dispenserTriggered.
 * Chunk.cpp: front face = dispenser/dropper picture (vertical one when it looks up/down), top/bottom = furnace
   top, sides = furnace side (the same pictures as the vanilla blocks).
 * BlockInteraction.cpp: placed with the front towards the clicked side (like the observer); breaking drops it.
 * Inventory.cpp: names "Dispenser" / "Dropper". main.cpp: optional test kit (4 + 4) before PLAYER_BOW.
 * TextureAtlas.cpp + generate_atlas.py: the 4 pictures (dispenser_front.png, dispenser_front_vertical.png,
   dropper_front.png, dropper_front_vertical.png). With  --from <Minecraft textures folder>  they are copied;
   otherwise grey placeholders are made.
NOTE: like the observer / hopper before it, the new block ids are inserted before Tnt in the Block enum, so ids of
blocks after it shift once (old test worlds with TNT/prismarine/slabs may look different).
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_DISPENSER).
Backups: *.before_dispenser_block.  Afterwards: python3 assets/textures/generate_atlas.py  then cbuild."""
import re
import shutil
import struct
import sys
import zlib
from pathlib import Path

MARK = "REDSTONE_DISPENSER"
DRY = "--dry-run" in sys.argv
FIRST_TILE = 621
FILES = ["dispenser_front.png", "dispenser_front_vertical.png", "dropper_front.png", "dropper_front_vertical.png"]
TILE_NAMES = ["DispenserFrontTexture", "DispenserFrontVerticalTexture", "DropperFrontTexture",
              "DropperFrontVerticalTexture"]


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name, folder):
    hits = [h for h in Path.cwd().rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and "nether" not in h.parts and h.parent.name.lower() == folder]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


def t_chunk_hpp(t):
    t = rep(t, "    TargetStateLast = TargetState0 + 15,\n",
            "    TargetStateLast = TargetState0 + 15,\n"
            f"    // {MARK}: dispenser / dropper = kind(2) x facing(6) x triggered(2); index = kind*12 + facing*2 + triggered\n"
            "    DispenserState0,\n"
            "    DispenserStateLast = DispenserState0 + 23,\n", "Block enum")
    m = list(re.finditer(r"(SeaLanternTexture)(\s*\n\};)", t))
    if len(m) != 1:
        raise ValueError("TextureTile enum end (SeaLanternTexture) not found exactly once")
    return (t[:m[0].end(1)] + f",\n    // {MARK}: tiles {FIRST_TILE}..{FIRST_TILE + 3}\n    " + ", ".join(TILE_NAMES)
            + t[m[0].start(2):])


HELPERS = f'''// {MARK}: dispenser / dropper. facing = the side the mouth looks at: 0 -x, 1 +x, 2 up, 3 down, 4 -z, 5 +z.
inline bool isDispenser(Block block) {{
    return block >= Block::DispenserState0 && block <= Block::DispenserStateLast;
}}
constexpr Block dispenserBlock(bool dropper, int facing, bool triggered) {{
    const int clamped = facing < 0 ? 0 : (facing > 5 ? 5 : facing);
    return static_cast<Block>(static_cast<int>(Block::DispenserState0) + (dropper ? 12 : 0) + clamped * 2
                              + (triggered ? 1 : 0));
}}
inline bool dispenserIsDropper(Block block) {{
    return isDispenser(block) && (static_cast<int>(block) - static_cast<int>(Block::DispenserState0)) >= 12;
}}
inline int dispenserFacing(Block block) {{
    return isDispenser(block) ? ((static_cast<int>(block) - static_cast<int>(Block::DispenserState0)) % 12) / 2 : 0;
}}
inline bool dispenserTriggered(Block block) {{
    return isDispenser(block) && ((static_cast<int>(block) - static_cast<int>(Block::DispenserState0)) & 1) != 0;
}}
'''


def t_states(t):
    return rep(t, "inline void observerDirection(int facing, int& dx, int& dy, int& dz) {",
               HELPERS + "inline void observerDirection(int facing, int& dx, int& dy, int& dz) {", "observerDirection")


FACE = f'''    if (redstone::isDispenser(block)) {{   // {MARK}: mouth on the facing side, furnace pictures elsewhere
        const int facing = redstone::dispenserFacing(block);
        const bool dropper = redstone::dispenserIsDropper(block);
        if (face == facing) {{
            const bool vertical = facing == 2 || facing == 3;
            if (dropper) return vertical ? TextureTile::DropperFrontVerticalTexture : TextureTile::DropperFrontTexture;
            return vertical ? TextureTile::DispenserFrontVerticalTexture : TextureTile::DispenserFrontTexture;
        }}
        return (face == 2 || face == 3) ? TextureTile::FurnaceTop : TextureTile::FurnaceSide;
    }}
'''


def t_chunk_cpp(t):
    return rep(t, "    // REDSTONE_OBSERVER_TARGET: observer (eye / back / sides) and target block. Faces: 0 -x, 1 +x, 2 top, 3 bottom, 4 -z, 5 +z.\n",
               FACE + "    // REDSTONE_OBSERVER_TARGET: observer (eye / back / sides) and target block. Faces: 0 -x, 1 +x, 2 top, 3 bottom, 4 -z, 5 +z.\n",
               "observer face branch")


def t_interaction(t):
    t = rep(t, "|| redstone::isPiston(actual) || redstone::isPistonHead(actual))) {   // REDSTONE_PISTON_PLACE",
            "|| redstone::isPiston(actual) || redstone::isPistonHead(actual)\n"
            f"            || redstone::isDispenser(actual))) {{   // REDSTONE_PISTON_PLACE, {MARK}", "break condition")
    t = rep(t, "            else if (redstone::isObserver(actual)) drop = redstone::observerBlock(0, false);   // REDSTONE_OBSERVER_TARGET\n",
            "            else if (redstone::isObserver(actual)) drop = redstone::observerBlock(0, false);   // REDSTONE_OBSERVER_TARGET\n"
            f"            else if (redstone::isDispenser(actual))   // {MARK}\n"
            "                drop = redstone::dispenserBlock(redstone::dispenserIsDropper(actual), 0, false);\n", "break drop")
    return rep(t, "        placementBlock = redstone::observerBlock(static_cast<int>(hit.face), false);\n",
               "        placementBlock = redstone::observerBlock(static_cast<int>(hit.face), false);\n"
               f"    // {MARK}: the mouth looks at the clicked side (face order: -x +x top bottom -z +z)\n"
               "    if (redstone::isDispenser(placementBlock))\n"
               "        placementBlock = redstone::dispenserBlock(redstone::dispenserIsDropper(placementBlock),\n"
               "                                                  static_cast<int>(hit.face), false);\n", "placement")


def t_inventory(t):
    return rep(t, '    if (redstone::isObserver(block)) return "Observer";   // REDSTONE_OBSERVER_TARGET_ITEMS\n',
               '    if (redstone::isObserver(block)) return "Observer";   // REDSTONE_OBSERVER_TARGET_ITEMS\n'
               f'    if (redstone::isDispenser(block)) return redstone::dispenserIsDropper(block) ? "Dropper" : "Dispenser";   // {MARK}\n',
               "names")


def t_layout(t):
    return rep(t, "constexpr int BlockRows = 104;", f"constexpr int BlockRows = 105;   // {MARK}: tiles through 624\n"
               "//", "BlockRows")


def t_atlas(t):
    entries = ",".join(f'{{{FIRST_TILE + i},"{f}"}}' for i, f in enumerate(FILES))
    block = (f"    {{   // {MARK}: dispenser / dropper pictures, tiles {FIRST_TILE}..{FIRST_TILE + 3}\n"
             f"        static_assert(static_cast<int>(TextureTile::DispenserFrontTexture) == {FIRST_TILE}\n"
             f"                      && static_cast<int>(TextureTile::DropperFrontVerticalTexture) == {FIRST_TILE + 3},\n"
             f'                      "Dispenser tile indices must match generate_atlas.py");\n'
             f"        static_assert({FIRST_TILE + 3} < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
             f'                      "Dispenser textures exceed the block atlas");\n'
             f"        constexpr std::array<std::pair<int, const char*>, {len(FILES)}> dispenserFiles{{{{\n"
             f"            {entries}\n"
             f"        }}}};\n"
             f"        for (const auto& entry : dispenserFiles) {{\n"
             f"            LoadedImage tile;\n"
             f"            const auto path = directory / entry.second;\n"
             f"            if (!loadPngRgba(path.string(), tile)\n"
             f"                || !copyAtlasTile(atlas, tile, entry.first, TextureAtlasLayout::BlockTileSize,\n"
             f"                                  TextureAtlasLayout::BlockPadding,\n"
             f"                                  TextureAtlasLayout::BlockColumns)) {{\n"
             f"                std::cerr << \"Could not add block texture '\" << path << \"'\\n\";\n"
             f"            }}\n"
             f"        }}\n"
             f"    }}\n")
    return rep(t, "    return true;\n}\n\nbool patchUiAtlas(", block + "    return true;\n}\n\nbool patchUiAtlas(",
               "TextureAtlas.cpp patchBlockAtlas end")


NOTES = []


def t_generator(t):
    lines = "".join(f'    ({FIRST_TILE + i}, "blocks/{f}", "{f[:-4]}"),\n' for i, f in enumerate(FILES))
    m = list(re.finditer(r'    \(620, "blocks/[^"]*", "[^"]*"\),\n', t))
    if len(m) != 1:
        raise ValueError("generate_atlas.py: tuple 620 not found exactly once")
    t = t[:m[0].end()] + f"    # {MARK}\n" + lines + t[m[0].end():]
    rows = list(re.finditer(r"^(\w*ROWS\w*\s*=\s*)104\b", t, re.M))
    if len(rows) == 1:
        t = t[:rows[0].start()] + rows[0].group(1) + "105" + t[rows[0].end():]
    else:
        NOTES.append("generate_atlas.py: no single 'ROWS = 104' line found - make sure its block row count is 105.")
    return t


def t_main(t):
    anchor = "    // PLAYER_BOW / STARTER_BOW"
    code = (f"    // {MARK}: test kit (top-up on every launch; remove this block when done).\n    {{\n"
            "        if (inventory.count(redstone::dispenserBlock(false, 0, false)) < 4)\n"
            "            inventory.add(redstone::dispenserBlock(false, 0, false), 4 - inventory.count(redstone::dispenserBlock(false, 0, false)));\n"
            "        if (inventory.count(redstone::dispenserBlock(true, 0, false)) < 4)\n"
            "            inventory.add(redstone::dispenserBlock(true, 0, false), 4 - inventory.count(redstone::dispenserBlock(true, 0, false)));\n"
            "    }\n")
    return rep(t, anchor, code + anchor, "kit anchor")


def png(path, pixels):
    raw = b"".join(b"\x00" + bytes(v for px in row for v in px) for row in pixels)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def placeholder(name):
    dropper = name.startswith("dropper")
    vertical = "vertical" in name
    rows = []
    for yy in range(16):
        row = []
        for xx in range(16):
            shade = 122 + ((xx * 7 + yy * 13) % 5) * 7
            px = (shade, shade, shade, 255)
            lo, hi = (5, 10) if dropper else (4, 11)
            if lo <= xx <= hi and lo <= yy <= hi:
                px = (40, 40, 40, 255) if not vertical else (52, 52, 52, 255)
                if not dropper and 6 <= xx <= 9 and 6 <= yy <= 9:
                    px = (22, 22, 22, 255)
            row.append(px)
        rows.append(row)
    return rows


def prepare_pictures(blocks):
    src_dir = None
    if "--from" in sys.argv:
        i = sys.argv.index("--from")
        if i + 1 >= len(sys.argv):
            die("--from needs a folder.")
        src_dir = Path(sys.argv[i + 1]).expanduser()
        if not src_dir.is_dir():
            die(f"--from folder not found: {src_dir}")
    notes = []
    for f in FILES:
        target = blocks / f
        found = next(iter(src_dir.rglob(f)), None) if src_dir else None
        if found:
            notes.append(f"{f}: copied from {found}")
            if not DRY:
                shutil.copyfile(found, target)
        elif target.exists():
            notes.append(f"{f}: already in {blocks}")
        else:
            notes.append(f"{f}: placeholder made (pass --from <Minecraft textures folder> for the real picture)")
            if not DRY:
                png(target, placeholder(f))
    return notes


def main():
    plan = [(locate("Chunk.hpp", "src"), t_chunk_hpp), (locate("BlockStates.hpp", "redstone"), t_states),
            (locate("Chunk.cpp", "src"), t_chunk_cpp), (locate("BlockInteraction.cpp", "src"), t_interaction),
            (locate("Inventory.cpp", "src"), t_inventory), (locate("TextureAtlasLayout.hpp", "src"), t_layout),
            (locate("TextureAtlas.cpp", "src"), t_atlas), (locate("generate_atlas.py", "textures"), t_generator)]
    main_hits = [h for h in Path.cwd().rglob("main.cpp") if h.parent.name == "src" and ".before" not in h.name
                 and not any(p.startswith("build") for p in h.parts)]
    if len(main_hits) == 1 and main_hits[0].read_text(encoding="utf-8").count("    // PLAYER_BOW / STARTER_BOW") == 1:
        plan.append((main_hits[0], t_main))
    else:
        NOTES.append("main.cpp: PLAYER_BOW anchor not found - no test kit added (get the blocks another way).")
    blocks = Path.cwd() / "assets" / "textures" / "blocks"
    if not blocks.is_dir():
        die(f"{blocks} not found - run from the project root.")
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        die("Partly applied already - restore the *.before_dispenser_block files first.")
    for note in prepare_pictures(blocks):
        print("picture:", note)
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_dispenser_block")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    for n in NOTES:
        print("note:", n)
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Now run: python3 assets/textures/generate_atlas.py  and  cbuild.")


main()
