#!/usr/bin/env python3
# Lying oak/birch logs, horizontal fancy-oak branches and fallen trees (NEW worlds).
# Needs apply_fancy_oak.py first. Run from the project root.
import pathlib, re, sys

files = {}
def load(name):
    if name not in files:
        files[name] = pathlib.Path(name).read_text()
    return files[name]

def replace(name, old, new):
    if load(name).count(old) != 1:
        sys.exit(f"{name}: expected 1 match, found {load(name).count(old)}:\n{old}\nNothing was changed.")
    files[name] = files[name].replace(old, new)

S, W, H = "src/WorldSave.hpp", "src/World.cpp", "src/Chunk.hpp"
if "FancyOakGeneratorVersion" not in load(S):
    sys.exit("Run apply_fancy_oak.py first.")
if "LyingOakLogX" in load(H):
    sys.exit("Already applied.")

# New blocks go at the END of the enum, so saved worlds keep their block numbers.
replace(H, "    WallTorchWest,\n};", "    WallTorchWest,\n    LyingOakLogX, // LYING_LOGS: lying along x or z\n"
        "    LyingOakLogZ,\n    LyingBirchLogX,\n    LyingBirchLogZ,\n};")
replace(H, "static_cast<std::size_t>(Block::WallTorchWest) + 1;", "static_cast<std::size_t>(Block::LyingBirchLogZ) + 1;")
replace(H, "inline bool isLogBlock(Block block) {\n",
        """// LYING_LOGS
inline bool isLyingLog(Block block) {
    return block >= Block::LyingOakLogX && block <= Block::LyingBirchLogZ;
}
inline bool lyingAlongX(Block block) {
    return block == Block::LyingOakLogX || block == Block::LyingBirchLogX;
}
inline Block uprightLog(Block block) {
    return block == Block::LyingOakLogX || block == Block::LyingOakLogZ ? Block::Wood : Block::BirchLog;
}
// Whether the bark on this face has to be turned by 90 degrees.
inline bool rotateBark(Block block, int face) {
    if (!isLyingLog(block))
        return false;
    return lyingAlongX(block) ? face >= 2 : face < 2;
}

inline bool isLogBlock(Block block) {
    if (isLyingLog(block))
        return true;
""")
replace(H, "face, cachedTexture(block, face),\n                                    cornerLight, cornerTint);",
        "face, cachedTexture(block, face),\n                                    cornerLight, cornerTint, rotateBark(block, face));")
replace(H, "                        TextureTile tile, const float* cornerLight, const float (*cornerTint)[4]);\n    static void addLodFace",
        "                        TextureTile tile, const float* cornerLight, const float (*cornerTint)[4],\n"
        "                        bool turned = false);\n    static void addLodFace")

C = "src/Chunk.cpp"
replace(C, "TextureTile Chunk::textureForBlock(Block block, int face) {\n",
        """TextureTile Chunk::textureForBlock(Block block, int face) {
    if (isLyingLog(block)) { // LYING_LOGS: end grain at the two ends
        const bool end = lyingAlongX(block) ? face < 2 : face >= 4;
        return textureForBlock(uprightLog(block),
                               static_cast<int>(end ? BlockFace::Top : BlockFace::Left));
    }
""")
source = load(C)
start = source.index("void Chunk::addFace(")
stop = source.index("void Chunk::addLodFace(")
body = source[start:stop]
signature_end = body.index(") {\n")
body = body[:signature_end] + ", bool turned" + body[signature_end:]
old_uv = ("        out[3] = uvCorners[corner][0] == 0.0f ? uv.u0 : uv.u1;\n"
          "        out[4] = uvCorners[corner][1] == 0.0f ? uv.vBottom : uv.vTop;\n")
if body.count(old_uv) != 1:
    sys.exit(f"{C}: addFace texture code not found. Nothing was changed.")
body = body.replace(old_uv,
    "        out[3] = uvCorners[corner][turned ? 1 : 0] == 0.0f ? uv.u0 : uv.u1;\n"
    "        out[4] = uvCorners[corner][turned ? 0 : 1] == 0.0f ? uv.vBottom : uv.vTop;\n")
files[C] = source[:start] + body + source[stop:]

replace("src/Inventory.cpp", "bool Inventory::isValidBlock(Block type) {\n",
        "bool Inventory::isValidBlock(Block type) {\n    if (isLyingLog(type))\n        return true; // LYING_LOGS: breakable\n")
replace("src/Tools.cpp", "    case Block::BirchLog:\n",
        "    case Block::BirchLog:\n    case Block::LyingOakLogX:\n    case Block::LyingOakLogZ:\n"
        "    case Block::LyingBirchLogX:\n    case Block::LyingBirchLogZ:\n")
B = "src/BlockInteraction.cpp"
replace(B, "        : isBellBlock(actual)                    ? Block::BellState0  // BELL\n",
        "        : isBellBlock(actual)                    ? Block::BellState0  // BELL\n"
        "        : isLyingLog(actual)                     ? uprightLog(actual) // LYING_LOGS\n")
replace(B, "        isStrippedLogBlock(hit.blockType)) {\n",
        "        isStrippedLogBlock(hit.blockType) || isLyingLog(hit.blockType)) {\n")

save = load(S)
current = re.search(r"    static constexpr std::uint32_t GeneratorVersion = (\w+);[^\n]*\n", save)
number = current and re.search(r"\b" + current.group(1) + r" = (\d+);", save)
if not number:
    sys.exit(f"{S}: GeneratorVersion not found. Nothing was changed.")
files[S] = save.replace(current.group(0),
    f"    static constexpr std::uint32_t LyingLogGeneratorVersion = {int(number.group(1)) + 1}; // LYING_LOGS\n"
    "    static constexpr std::uint32_t GeneratorVersion = LyingLogGeneratorVersion;\n")

# Fancy oak branches lie down.
replace(W, "                    if (here == Block::Air || (block == logBlock && here == leavesBlock))\n",
        "                    if (here == Block::Air || (isLogBlock(block) && here == leavesBlock))\n")
replace(W, "                        put(x, y, z, logBlock);\n                    }\n                    blob(x, y, z);\n",
        "                        put(x, y, z,\n"
        "                            generatorVersion < WorldSave::LyingLogGeneratorVersion ? logBlock\n"
        "                            : dir[0] != 0 ? Block::LyingOakLogX\n"
        "                                          : Block::LyingOakLogZ);\n"
        "                    }\n                    blob(x, y, z);\n")

FALLEN = r'''            // FALLEN_TREES: now and then a stump, a gap and the trunk lying beside it.
            if (generatorVersion >= WorldSave::LyingLogGeneratorVersion &&
                hasVanillaTrees(column.biome) &&
                (kind == TreeKind::Oak || kind == TreeKind::Birch)) {
                const std::uint32_t pick = seededHash(fieldSeed(seed, 342), worldX, 0, worldZ);
                const bool birch = kind == TreeKind::Birch;
                if (pick % 10000U < (birch ? 25U : 125U)) {
                    constexpr int dirs[4][2] = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}};
                    const int* dir = dirs[(pick >> 16U) & 3U];
                    const Block trunk = birch ? Block::BirchLog : Block::Wood;
                    const Block lying =
                        dir[0] != 0 ? (birch ? Block::LyingBirchLogX : Block::LyingOakLogX)
                                    : (birch ? Block::LyingBirchLogZ : Block::LyingOakLogZ);
                    const int end = 4 + static_cast<int>((pick >> 20U) & 1U); // 3 or 4 logs
                    for (int step = 0; step <= end; ++step) {
                        if (step == 1)
                            continue; // the gap after the stump
                        const int localX = worldX + dir[0] * step - minX;
                        const int localZ = worldZ + dir[1] * step - minZ;
                        if (!inside(localX, surface + 1, localZ) ||
                            grid.at(localX, localZ).height != surface)
                            continue;
                        const Block here = chunk.get(localX, surface + 1, localZ);
                        if (here == Block::Air || here == Block::ShortGrass)
                            chunk.set(localX, surface + 1, localZ, step == 0 ? trunk : lying);
                    }
                    continue;
                }
            }

'''
anchor = "            // FANCY_OAK: a tall trunk"
replace(W, anchor, FALLEN + anchor)

for name, text in files.items():
    path = pathlib.Path(name)
    path.with_name(path.name + ".before_lying_logs").write_text(path.read_text())
    path.write_text(text)
    print("patched", name)
