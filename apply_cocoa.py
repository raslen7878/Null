#!/usr/bin/env python3
"""Cocoa: pods that grow on jungle logs, and cocoa beans. Run from the project root.
All numbers (block ids, tile numbers, atlas rows) are computed from your files as they are now.
It edits sources only; then run the atlas generator (printed at the end)."""
import pathlib
import re
import shutil
import sys

ADD_COCOA = r'''// COCOA: a pod hanging on the side of a jungle log. The stage (0..2) sets its size and the
// picture; facing = the way it looks away from the log. Pixels: the 16 x 16 skin of the stage
// holds the top picture (top left), the side picture (bottom) and the stem (top right).
void Chunk::addCocoa(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                     float light) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float podSize[3] = {4.0f, 6.0f, 8.0f};
    constexpr float podHeight[3] = {5.0f, 7.0f, 9.0f};
    constexpr float sideStart[3] = {11.0f, 9.0f, 8.0f};
    int stage = cocoaStage(block);
    stage = stage < 0 ? 0 : (stage > 2 ? 2 : stage);
    const int facing = cocoaFacing(block);
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(
        static_cast<int>(TextureTile::CocoaStage0Texture) + stage);
    const float w = podSize[stage];
    const float h = podHeight[stage];
    const float gap = stage == 0 ? 1.0f : 0.0f;

    // Boxes in pixels for a pod whose log is to the south (+z); turned below.
    // side picture: left, top row, width, height. top picture: left, top row, size.
    struct Part {
        float lo[3];
        float hi[3];
        float sideX, sideY, sideW, sideH;
        float topX, topY, topSize;
    };
    const Part parts[2] = {
        {{8.0f - w * 0.5f, 12.0f - h, 16.0f - gap - w},
         {8.0f + w * 0.5f, 12.0f, 16.0f - gap},
         sideStart[stage], 4.0f, w, h, 0.0f, 0.0f, w},
        {{6.0f, 12.0f, 15.4f}, {10.0f, 16.0f, 15.9f}, 12.0f, 0.0f, 4.0f, 4.0f, 12.0f, 0.0f, 4.0f}};

    const auto turn = [facing](const float in[3], float out[3]) {
        const float cx = in[0] - 8.0f;
        const float cz = in[2] - 8.0f;
        float rx = cx;
        float rz = cz;
        if (facing == 1) {
            rx = -cz;
            rz = cx;
        } else if (facing == 2) {
            rx = -cx;
            rz = -cz;
        } else if (facing == 3) {
            rx = cz;
            rz = -cx;
        }
        out[0] = rx + 8.0f;
        out[1] = in[1];
        out[2] = rz + 8.0f;
    };

    for (const Part& part : parts) {
        float a[3];
        float b[3];
        turn(part.lo, a);
        turn(part.hi, b);
        float lo[3];
        float hi[3];
        for (int axis = 0; axis < 3; ++axis) {
            lo[axis] = a[axis] < b[axis] ? a[axis] : b[axis];
            hi[axis] = a[axis] < b[axis] ? b[axis] : a[axis];
        }
        for (int face = 0; face < 6; ++face) {
            for (int corner : order) {
                float p[3];
                for (int axis = 0; axis < 3; ++axis) {
                    p[axis] = offsets[face][corner][axis] > 0.5f ? hi[axis] : lo[axis];
                }
                const float acrossX = (p[0] - lo[0]) / (hi[0] - lo[0]);
                const float acrossZ = (p[2] - lo[2]) / (hi[2] - lo[2]);
                const float up = (p[1] - lo[1]) / (hi[1] - lo[1]);
                float px = 0.0f;
                float py = 0.0f;
                if (face == 2 || face == 3) { // top / bottom
                    px = part.topX + acrossX * part.topSize;
                    py = part.topY + (face == 2 ? 1.0f - acrossZ : acrossZ) * part.topSize;
                } else {
                    const float across = face == 0   ? acrossZ
                                         : face == 1 ? 1.0f - acrossZ
                                         : face == 4 ? 1.0f - acrossX
                                                     : acrossX;
                    px = part.sideX + across * part.sideW;
                    py = part.sideY + (1.0f - up) * part.sideH;
                }
                vertices.insert(
                    vertices.end(),
                    {static_cast<float>(worldX) + p[0] / 16.0f,
                     static_cast<float>(y) + p[1] / 16.0f,
                     static_cast<float>(worldZ) + p[2] / 16.0f, uv.u0 + (uv.u1 - uv.u0) * px / 16.0f,
                     uv.vTop + (uv.vBottom - uv.vTop) * py / 16.0f, light, WhiteTint[corner][0],
                     WhiteTint[corner][1], WhiteTint[corner][2], WhiteTint[corner][3]});
            }
        }
    }
}

'''

MARK = "COCOA_V1"
P = pathlib.Path

HELPERS = """// COCOA: a pod on the side of a jungle log. 3 growth stages x 4 facings. facing = the way the
// pod looks away from its log: 0 north (-z), 1 east (+x), 2 south (+z), 3 west (-x).
inline bool isCocoaBlock(Block block) {
    return block >= Block::CocoaState0 && block <= Block::CocoaStateLast;
}
inline int cocoaStage(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::CocoaState0)) / 4;
}
inline int cocoaFacing(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::CocoaState0)) % 4;
}
inline Block cocoaBlock(int stage, int facing) {
    return static_cast<Block>(static_cast<int>(Block::CocoaState0) + stage * 4 + facing);
}
inline bool isCocoaLog(Block block) {
    return block == Block::JungleLog || block == Block::StrippedJungleLog;
}
"""

MESH_CALL = """                        if (isCocoaBlock(block)) { // COCOA
                            addCocoa(vertices, worldX, y, worldZ, block,
                                     plantEmission +
                                         blockFaceLight(
                                             BlockFace::Top,
                                             columnSkyLight[static_cast<std::size_t>(y)]));
                            continue;
                        }
"""

BREAK = """        if (isCocoaBlock(actual)) { // COCOA: one bean, three when ripe
            const Vec3 podCentre{static_cast<float>(hit.block.x) + 0.5f,
                                 static_cast<float>(hit.block.y) + 0.5f,
                                 static_cast<float>(hit.block.z) + 0.5f};
            if (!droppedItems.spawnCraftStack(CraftItem::CocoaBeans,
                                              cocoaStage(actual) >= 2 ? 3 : 1, podCentre)) {
                return false;
            }
            if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {
                droppedItems.removeLast();
                return false;
            }
            spawnBreakBurst(actual, {static_cast<float>(hit.block.x),
                                     static_cast<float>(hit.block.y),
                                     static_cast<float>(hit.block.z)});
            return true;
        }
"""

PLACE = """    if (stack.isCraftItem() && stack.craftItem == CraftItem::CocoaBeans) { // COCOA
        int facing = -1;
        switch (hit.face) {
        case BlockFace::Back: // clicked the north side of the log: the pod hangs north of it
            facing = 0;
            break;
        case BlockFace::Right:
            facing = 1;
            break;
        case BlockFace::Front:
            facing = 2;
            break;
        case BlockFace::Left:
            facing = 3;
            break;
        default:
            break;
        }
        if (facing < 0 || !isCocoaLog(hit.blockType))
            return false;
        static const int podDirX[4] = {0, 1, 0, -1};
        static const int podDirZ[4] = {-1, 0, 1, 0};
        const int podX = hit.block.x + podDirX[facing];
        const int podZ = hit.block.z + podDirZ[facing];
        Block spot = Block::Air;
        if (!world.tryGetBlockAtWorld(podX, hit.block.y, podZ, spot) || spot != Block::Air)
            return false;
        if (!world.setBlockAtWorld(podX, hit.block.y, podZ, cocoaBlock(0, facing)))
            return false;
        if (!inventory.remove(toolSlot, 1)) {
            world.setBlockAtWorld(podX, hit.block.y, podZ, Block::Air);
            return false;
        }
        return true;
    }

"""

GROW = """
    // COCOA: pods grow on jungle logs; a pod whose log is gone falls off.
    for (int x = centerX - ScanRadius; x <= centerX + ScanRadius; ++x) {
        for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {
            for (int y = std::max(1, centerY - ScanDepth);
                 y <= centerY + ScanDepth && y < Chunk::Height; ++y) {
                Block pod = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, pod) || !isCocoaBlock(pod))
                    continue;
                static const int podDirX[4] = {0, 1, 0, -1};
                static const int podDirZ[4] = {-1, 0, 1, 0};
                const int facing = cocoaFacing(pod);
                Block log = Block::Air;
                if (world.tryGetBlockAtWorld(x - podDirX[facing], y, z - podDirZ[facing], log) &&
                    !isCocoaLog(log)) {
                    world.setBlockAtWorld(x, y, z, Block::Air);
                    continue;
                }
                if (cocoaStage(pod) < 2 && randomDrop(160))
                    world.setBlockAtWorld(x, y, z, cocoaBlock(cocoaStage(pod) + 1, facing));
            }
        }
    }
"""

SOUND = """    if (isCocoaBlock(block)) { // COCOA
        category = SoundCategory::Wood;
        return true;
    }
"""

TILE_ENTRIES = """    # COCOA
    (698, "blocks/cocoa_stage0.png", "Cocoa stage 0"),
    (699, "blocks/cocoa_stage1.png", "Cocoa stage 1"),
    (700, "blocks/cocoa_stage2.png", "Cocoa stage 2"),
"""


def read(path):
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def add_comma_to_last_entry(text):
    """Make sure the last entry (code line) of `text` ends with a comma, keeping its comment."""
    lines = text.rstrip().split("\n")
    for index in range(len(lines) - 1, -1, -1):
        code = lines[index].split("//")[0].split("#")[0].strip()
        if not code:
            continue
        if not code.endswith(","):
            m = re.match(r"^(.*?\S)(\s*(//|#).*)?$", lines[index])
            lines[index] = m.group(1) + "," + (m.group(2) or "")
        break
    return "\n".join(lines) + "\n"


def last_enum_value(body, what):
    """Value of the last enumerator of an enum body (numbers, 'name', 'name + n')."""
    body = re.sub(r"/\*.*?\*/", "", re.sub(r"//[^\n]*", "", body), flags=re.S)
    values, value = {}, -1
    for item in (x.strip() for x in body.split(",")):
        if not item:
            continue
        m = re.fullmatch(r"(\w+)\s*(?:=\s*(.+))?", item, re.S)
        if not m:
            sys.exit(f"Cannot read the enum {what} (entry {item!r}). Nothing was changed.")
        name, expr = m.group(1), m.group(2)
        if expr is None:
            value += 1
        else:
            expr = expr.strip()
            m2 = re.fullmatch(r"(\w+)(?:\s*\+\s*(\d+))?", expr)
            if re.fullmatch(r"-?(0x[0-9a-fA-F]+|\d+)", expr):
                value = int(expr, 0)
            elif m2 and m2.group(1) in values:
                value = values[m2.group(1)] + int(m2.group(2) or 0)
            else:
                sys.exit(f"Cannot read the enum {what} (value {expr!r}). Nothing was changed.")
        values[name] = value
    return value


def main():
    files = {
        "chunk_hpp": P("src/Chunk.hpp"), "chunk_cpp": P("src/Chunk.cpp"),
        "interaction": P("src/BlockInteraction.cpp"), "inventory_hpp": P("src/Inventory.hpp"),
        "inventory_cpp": P("src/Inventory.cpp"), "hand": P("src/HandRenderer.hpp"),
        "dropped": P("src/DroppedItems.cpp"), "ui": P("src/InventoryUI.cpp"),
        "atlas_hpp": P("src/TextureAtlas.hpp"), "layout": P("src/TextureAtlasLayout.hpp"),
        "sound": P("src/SoundManager.cpp"), "atlas_py": P("assets/textures/generate_atlas.py"),
    }
    texts, crlf = {}, {}
    for key, path in files.items():
        if not path.is_file():
            sys.exit(f"Missing {path}: run this from the project root.")
        texts[key], crlf[key] = read(path)
    if any(MARK in t for t in texts.values()):
        print("Already applied, nothing to do.")
        return

    errors = []

    def sub_one(key, pattern, repl, flags=0):
        texts[key], n = re.subn(pattern, repl, texts[key], flags=flags)
        if n != 1:
            errors.append(f"{files[key]}: {pattern!r} matched {n} times")

    before = lambda extra: (lambda m: extra + m.group(0))
    after = lambda extra: (lambda m: m.group(0) + extra)

    def append_to_enum(key, header, extra):
        m = re.search(r"(" + header + r"[^{]*\{)(.*?)(\n\};)", texts[key], re.S)
        if not m:
            errors.append(f"{files[key]}: enum {header!r} not found")
            return None
        body = add_comma_to_last_entry(m.group(2))
        texts[key] = texts[key][:m.start()] + m.group(1) + body + extra + m.group(3) + texts[key][m.end():]

    # --- numbers computed from the files as they are now
    atlas_py = texts["atlas_py"]

    def table_entries(name):
        m = re.search(name + r"\s*=\s*[\(\[]\n(.*?\n)[\)\]]", texts["atlas_py"], re.S)
        if not m:
            sys.exit(f"Cannot find {name} in generate_atlas.py. Nothing was changed.")
        return m, [int(i) for i in re.findall(r"^\s*\((\d+),", m.group(1), re.M)]

    block_match, block_indices = table_entries("PATCHED_BLOCK_TILES")
    ui_match, ui_indices = table_entries("PATCHED_UI_TILES")

    # --- Chunk.hpp
    tile_header = r"enum class TextureTile"
    probe = re.search(r"(" + tile_header + r"[^{]*\{)(.*?)(\n\};)", texts["chunk_hpp"], re.S)
    if not probe:
        sys.exit("enum class TextureTile not found in Chunk.hpp. Nothing was changed.")
    block_tile = max(last_enum_value(probe.group(2), "TextureTile"), max(block_indices)) + 1
    ui_probe = re.search(r"(enum class UiTextureTile[^{]*\{)(.*?)(\n\};)", texts["atlas_hpp"], re.S)
    if not ui_probe:
        sys.exit("enum class UiTextureTile not found in TextureAtlas.hpp. Nothing was changed.")
    ui_tile = max(last_enum_value(ui_probe.group(2), "UiTextureTile"), max(ui_indices)) + 1

    append_to_enum("chunk_hpp", r"enum class Block\b",
                   "    // COCOA (COCOA_V1): 3 stages x 4 facings, appended to keep saved block IDs\n"
                   "    CocoaState0,\n    CocoaStateLast = CocoaState0 + 11")
    sub_one("chunk_hpp", r"(inline constexpr std::size_t BlockCount =\s*static_cast<std::size_t>\(Block::)\w+(\) \+)",
            lambda m: m.group(1) + "CocoaStateLast" + m.group(2))
    sub_one("chunk_hpp", r"inline bool isTntBlock\(Block block\) \{", before(HELPERS))
    append_to_enum("chunk_hpp", tile_header,
                   f"    CocoaStage0Texture = {block_tile}, // COCOA_V1: tiles {block_tile}..{block_tile + 2}\n"
                   "    CocoaStage1Texture,\n    CocoaStage2Texture")
    sub_one("chunk_hpp", r"\(block >= Block::CactusFlower && block <= Block::BrownMushroom\)",
            lambda m: "isCocoaBlock(block) || " + m.group(0))
    sub_one("chunk_hpp",
            r"[ \t]*if \(block == Block::Bamboo \|\| block == Block::BambooSmallLeaves \|\|\s*"
            r"block == Block::BambooLargeLeaves\) \{", before(MESH_CALL))
    sub_one("chunk_hpp",
            r"    static void addBambooStalk\(std::vector<float>& vertices, int worldX, int y, int worldZ,\s*"
            r"float light\);[^\n]*\n",
            after("    static void addCocoa(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
                  "                         Block block, float light); // COCOA\n"))

    # --- Chunk.cpp
    sub_one("chunk_cpp", r"    if \(block == Block::JungleSapling\)\n",
            before("    if (isCocoaBlock(block)) // COCOA\n"
                   "        return static_cast<TextureTile>(\n"
                   "            static_cast<int>(TextureTile::CocoaStage0Texture) + cocoaStage(block));\n"))
    sub_one("chunk_cpp", r"void Chunk::addBambooStalk\(", before(ADD_COCOA))

    # --- BlockInteraction.cpp
    sub_one("interaction", r"[ \t]*if \(isCropBlock\(actual\)\) \{\n[ \t]*const int cropDrops = dropCrop\(droppedItems, actual,",
            before(BREAK))
    sub_one("interaction",
            r"    if \(!stack\.isCraftItem\(\) \|\| !isPlantableCrop\(stack\.craftItem\) \|\| hit\.face != BlockFace::Top \|\|",
            before(PLACE))
    sub_one("interaction",
            r"(static_cast<Block>\(static_cast<unsigned char>\(bush\) \+ 1U\)\);\s*\}\s*\}\s*\}\n)(\}\n)",
            lambda m: m.group(1) + GROW + m.group(2))

    # --- the bean item
    sub_one("inventory_hpp", r"\n    Count = (\d+)\n\};",
            lambda m: f"\n    CocoaBeans = {m.group(1)}, // COCOA\n    Count = {int(m.group(1)) + 1}\n}};")
    item_value = re.search(r"\n    Count = (\d+)\n\};", texts["inventory_hpp"])
    sub_one("inventory_cpp", r'    case CraftItem::SweetBerries:\s*return "Sweet Berries";\n',
            after('    case CraftItem::CocoaBeans:\n        return "Cocoa Beans"; // COCOA\n'))
    sub_one("hand", r"            case CraftItem::SweetBerries:\s*return static_cast<int>\(UiTextureTile::SweetBerries\);\n",
            after("            case CraftItem::CocoaBeans: // COCOA\n"
                  "                return static_cast<int>(UiTextureTile::CocoaBeans);\n"))
    sub_one("dropped", r"    case CraftItem::SweetBerries:\s*return static_cast<int>\(UiTextureTile::SweetBerries\);\n",
            after("    case CraftItem::CocoaBeans: // COCOA\n"
                  "        return static_cast<int>(UiTextureTile::CocoaBeans);\n"))
    sub_one("ui", r"    if \(item == CraftItem::SweetBerries\) \{.*?\n    \}\n",
            lambda m: m.group(0) + m.group(0).replace("SweetBerries", "CocoaBeans").rstrip("\n")
            + " // COCOA\n", flags=re.DOTALL)
    append_to_enum("atlas_hpp", r"enum class UiTextureTile", f"    CocoaBeans = {ui_tile} // COCOA")
    sub_one("sound", r"bool soundCategoryForBlock\(Block block, SoundCategory& category\) \{\n", after(SOUND))

    # --- atlas generator and its size
    def add_tiles(match, entries):
        body = add_comma_to_last_entry(match.group(1))
        return atlas_py_replace(match, body + entries)

    def atlas_py_replace(match, new_body):
        texts["atlas_py"] = (texts["atlas_py"][:match.start(1)] + new_body
                             + texts["atlas_py"][match.end(1):])

    atlas_py = texts["atlas_py"]
    ui_new = (f'    ({ui_tile}, "items/cocoa_beans.png", "Cocoa beans"),   # COCOA\n')
    block_new = "".join(f'    ({block_tile + i}, "blocks/cocoa_stage{i}.png", "Cocoa stage {i}"),   # COCOA\n'
                        for i in range(3))
    # UI first (it comes later in the file), so the positions of the block table stay valid
    ui_match2, _ = table_entries("PATCHED_UI_TILES")
    texts["atlas_py"] = (texts["atlas_py"][:ui_match2.start(1)]
                         + add_comma_to_last_entry(ui_match2.group(1)) + ui_new
                         + texts["atlas_py"][ui_match2.end(1):])
    block_match2, _ = table_entries("PATCHED_BLOCK_TILES")
    texts["atlas_py"] = (texts["atlas_py"][:block_match2.start(1)]
                         + add_comma_to_last_entry(block_match2.group(1)) + block_new
                         + texts["atlas_py"][block_match2.end(1):])
    # rows: raise them in both places when the new tiles do not fit
    for kind, py_name, cpp_name, last_tile, columns in (
            ("block", "BLOCK_ROWS", "BlockRows", block_tile + 2, 6),
            ("ui", "UI_ROWS", "UiRows", ui_tile, 6)):
        need = last_tile // columns + 1
        m_py = re.search(py_name + r"\s*=\s*(\d+)", texts["atlas_py"])
        m_cpp = re.search(r"constexpr int " + cpp_name + r" = (\d+);", texts["layout"])
        if not m_py or not m_cpp:
            errors.append(f"cannot read {py_name} / {cpp_name} (the atlas rows)")
            continue
        if int(m_py.group(1)) != int(m_cpp.group(1)):
            errors.append(f"{py_name} ({m_py.group(1)}) and {cpp_name} ({m_cpp.group(1)}) differ")
            continue
        if need > int(m_py.group(1)):
            texts["atlas_py"] = (texts["atlas_py"][:m_py.start(1)] + str(need)
                                 + texts["atlas_py"][m_py.end(1):])
            texts["layout"] = (texts["layout"][:m_cpp.start(1)] + str(need)
                               + texts["layout"][m_cpp.end(1):])
            print(f"note: {py_name} / {cpp_name} raised {m_py.group(1)} -> {need} for the new tiles")

    if errors:
        print("Nothing was changed. These places were not found (the file differs from what I know):")
        for error in errors:
            print("  -", error)
        sys.exit(1)

    for key, path in files.items():
        shutil.copy2(path, str(path) + ".bak_cocoa")
        text = texts[key].replace("\n", "\r\n") if crlf[key] else texts[key]
        path.write_bytes(text.encode("utf-8"))
        print("patched", path)
    print()
    print(f"block tiles {block_tile}..{block_tile + 2}, bean icon tile {ui_tile}, bean item {item_value and int(item_value.group(1)) - 1}")
    print("Next: regenerate the atlas and rebuild:")
    print("  python3 assets/textures/generate_atlas.py")
    print("  cmake -B build && cmake --build build --target mini_voxel")


if __name__ == "__main__":
    main()
