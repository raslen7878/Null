#!/usr/bin/env python3
# Minecraft tree counts for plains, forest and flower forest (NEW worlds). Run from the project root.
import pathlib, re, sys

S, W = "src/WorldSave.hpp", "src/World.cpp"
save = pathlib.Path(S).read_text()
world = pathlib.Path(W).read_text()
if "VanillaTreeGeneratorVersion" in save:
    sys.exit("Already applied.")

current = re.search(r"    static constexpr std::uint32_t GeneratorVersion = (\w+);[^\n]*\n", save)
if current is None:
    sys.exit(f"{S}: GeneratorVersion not found. Nothing was changed.")
number = re.search(r"\b" + current.group(1) + r" = (\d+);", save)
if number is None:
    sys.exit(f"{S}: number of {current.group(1)} not found. Nothing was changed.")
new_save = save.replace(current.group(0),
    f"    static constexpr std::uint32_t VanillaTreeGeneratorVersion = {int(number.group(1)) + 1}; // VANILLA_TREES\n"
    "    static constexpr std::uint32_t GeneratorVersion = VanillaTreeGeneratorVersion;\n")

FUNCTION = r'''// VANILLA_TREES: Minecraft tries a number of spots in every chunk (plains: 1 tree
// in 1 chunk of 20; forest: 10 or 11; flower forest: 6 or 7).
bool hasVanillaTrees(BiomeType biome) {
    return biome == BiomeType::Plains || biome == BiomeType::Forest ||
           biome == BiomeType::FlowerForest;
}

TreeKind vanillaTreeAt(std::uint64_t seed, int worldX, int worldZ, BiomeType biome) {
    const std::uint64_t salt = fieldSeed(seed, 340);
    const int chunkX = floorDiv(worldX, ChunkSize);
    const int chunkZ = floorDiv(worldZ, ChunkSize);
    int draw = 0;
    const auto random = [&](int count) { // 0 .. count-1
        return static_cast<int>(seededHash(salt, chunkX, draw++, chunkZ) %
                                static_cast<std::uint32_t>(count));
    };
    const int extra = random(10) == 0 ? 1 : 0;
    const int tries = biome == BiomeType::Forest         ? 10 + extra
                      : biome == BiomeType::FlowerForest ? 6 + extra
                                                         : (random(20) == 0 ? 1 : 0);
    std::array<std::pair<int, int>, 11> earlier{};
    for (int i = 0; i < tries; ++i) {
        const int x = chunkX * ChunkSize + random(ChunkSize);
        const int z = chunkZ * ChunkSize + random(ChunkSize);
        const bool birch = biome != BiomeType::Plains && random(5) == 0;
        bool blocked = false; // no trunks side by side
        for (int j = 0; j < i; ++j) {
            const auto& other = earlier[static_cast<std::size_t>(j)];
            blocked = blocked || (std::abs(other.first - x) <= 1 && std::abs(other.second - z) <= 1);
        }
        earlier[static_cast<std::size_t>(i)] = {x, z};
        if (x == worldX && z == worldZ && !blocked)
            return birch ? TreeKind::Birch : TreeKind::Oak;
    }
    return TreeKind::None;
}

'''

def replace(old, new):
    global world
    if world.count(old) != 1:
        sys.exit(f"{W}: expected 1 match, found {world.count(old)}:\n{old}\nNothing was changed.")
    world = world.replace(old, new)

head = "TreeKind treeKindAt(std::uint64_t seed, int worldX, int worldZ, const Column& column,\n"
replace(head, FUNCTION + head)
replace("    const float roll = coordinateRandom(seed, worldX, worldZ, TreeSalt);\n    TreeKind kind = TreeKind::None;\n",
        "    if (generatorVersion >= WorldSave::VanillaTreeGeneratorVersion &&\n"
        "        hasVanillaTrees(column.biome)) { // VANILLA_TREES\n"
        "        if (column.top != Block::Grass || nearSinkhole(seed, worldX, worldZ, 2.0f))\n"
        "            return TreeKind::None;\n"
        "        return vanillaTreeAt(seed, worldX, worldZ, column.biome);\n"
        "    }\n\n"
        "    const float roll = coordinateRandom(seed, worldX, worldZ, TreeSalt);\n    TreeKind kind = TreeKind::None;\n")
replace("            if (kind == TreeKind::Dead) {\n",
        "            if (generatorVersion >= WorldSave::VanillaTreeGeneratorVersion &&\n"
        "                hasVanillaTrees(column.biome) && kind == TreeKind::Oak) {\n"
        "                logBlock = Block::Wood; // VANILLA_TREES\n"
        "                leavesBlock = Block::Leaves;\n"
        "            }\n\n"
        "            if (kind == TreeKind::Dead) {\n")

for name, text in ((S, new_save), (W, world)):
    path = pathlib.Path(name)
    path.with_name(path.name + ".before_trees").write_text(path.read_text())
    path.write_text(text)
    print("patched", name)
