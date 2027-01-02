#!/usr/bin/env python3
# Minecraft-like flower patches for plains and forest (NEW worlds). Run from the project root.
import pathlib, sys

files = {}
def replace(name, old, new):
    text = files.get(name) or pathlib.Path(name).read_text()
    if text.count(old) != 1:
        sys.exit(f"{name}: expected 1 match, found {text.count(old)}:\n{old}\nNothing was changed.")
    files[name] = text.replace(old, new)

S, W = "src/WorldSave.hpp", "src/World.cpp"
if "VanillaFlowerGeneratorVersion" in pathlib.Path(S).read_text():
    sys.exit("Already applied.")

replace(S, "    static constexpr std::uint32_t GeneratorVersion = VanillaOreGeneratorVersion;\n",
        "    static constexpr std::uint32_t VanillaFlowerGeneratorVersion = 80; // VANILLA_FLOWERS\n"
        "    static constexpr std::uint32_t GeneratorVersion = VanillaFlowerGeneratorVersion;\n")

FUNCTION = r'''// VANILLA_FLOWERS: rare, crowded patches, from Minecraft's flower_plains,
// flower_default and forest_flowers placed features.
void placeVanillaFlowers(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const std::uint64_t salt = fieldSeed(seed, 330);
    for (int cz = chunk.z - 1; cz <= chunk.z + 1; ++cz) {
        for (int cx = chunk.x - 1; cx <= chunk.x + 1; ++cx) {
            int draw = 0;
            const auto random = [&](int count) { // 0 .. count-1
                return static_cast<int>(seededHash(salt, cx, draw++, cz) %
                                        static_cast<std::uint32_t>(count));
            };
            // One patch: `tries` spots around a random origin, denser in the middle.
            const auto patch = [&](BiomeType biome, int tries, int spread, auto&& flowerAt) {
                const int originX = cx * ChunkSize + random(ChunkSize);
                const int originZ = cz * ChunkSize + random(ChunkSize);
                for (int i = 0; i < tries; ++i) {
                    const int worldX = originX + random(spread + 1) - random(spread + 1);
                    const int worldZ = originZ + random(spread + 1) - random(spread + 1);
                    const Block flower = flowerAt(worldX, worldZ);
                    const int x = worldX - chunk.x * ChunkSize;
                    const int z = worldZ - chunk.z * ChunkSize;
                    if (x < 0 || x >= ChunkSize || z < 0 || z >= ChunkSize)
                        continue;
                    const Column& column = grid.at(x, z);
                    const int y = column.height + 1;
                    if (column.biome != biome || y + 1 >= ChunkHeight ||
                        chunk.get(x, column.height, z) != Block::Grass)
                        continue;
                    const Block here = chunk.get(x, y, z);
                    if (here != Block::Air && here != Block::ShortGrass)
                        continue;
                    if (!isTallFlower(flower)) {
                        chunk.set(x, y, z, flower);
                    } else if (chunk.get(x, y + 1, z) == Block::Air) {
                        chunk.set(x, y, z, flower);
                        chunk.set(x, y + 1, z,
                                  static_cast<Block>(static_cast<unsigned char>(flower) + 1U));
                    }
                }
            };

            // Plains: 4 or 15 chances of 1/32 each.
            const float density = perlin2(salt, cx * 16 / 200.0f, cz * 16 / 200.0f);
            const int chances = density < -0.4f ? 4 : 15;
            for (int i = 0; i < chances; ++i) {
                if (random(32) != 0)
                    continue;
                patch(BiomeType::Plains, 64, 6, [&](int x, int z) {
                    static constexpr Block Tulips[4] = {Block::OrangeTulip, Block::RedTulip,
                                                        Block::PinkTulip, Block::WhiteTulip};
                    static constexpr Block Common[4] = {Block::Poppy, Block::AzureBluet,
                                                        Block::OxeyeDaisy, Block::Cornflower};
                    const int pick = random(12);
                    if (perlin2(salt + 1, x / 200.0f, z / 200.0f) < -0.4f)
                        return Tulips[pick % 4];
                    return pick < 4 ? Common[pick] : Block::Dandelion;
                });
            }
            // Forest: poppies and dandelions.
            if (random(32) == 0)
                patch(BiomeType::Forest, 64, 7, [&](int, int) {
                    return random(3) == 0 ? Block::Dandelion : Block::Poppy;
                });
            // Forest: a rare bed of one tall flower.
            if (random(35) == 0) {
                static constexpr Block Tall[3] = {Block::Lilac, Block::RoseBush, Block::Peony};
                const Block kind = Tall[random(3)];
                patch(BiomeType::Forest, 96, 7, [&](int, int) { return kind; });
            }
        }
    }
}

'''
anchor = "// Runs after caves and sinkholes, so a plant only ever stands on a block that\n"
replace(W, anchor, FUNCTION + anchor)
replace(W, "            if (density.flowers > 0.0f && flowerRoll",
        "            const bool patches = // VANILLA_FLOWERS: placed by placeVanillaFlowers\n"
        "                generatorVersion >= WorldSave::VanillaFlowerGeneratorVersion &&\n"
        "                (column.biome == BiomeType::Plains || column.biome == BiomeType::Forest);\n"
        "            if (!patches && density.flowers > 0.0f && flowerRoll")

text = files[W]
call = "placePlants(chunk, seed, grid, generatorVersion);"
lines = text.split("\n")
found = [i for i, line in enumerate(lines) if line.strip() == call]
if len(found) != 1:
    sys.exit(f"{W}: call to placePlants not found. Nothing was changed.")
indent = lines[found[0]][: len(lines[found[0]]) - len(lines[found[0]].lstrip())]
lines[found[0] + 1:found[0] + 1] = [
    indent + "if (generatorVersion >= WorldSave::VanillaFlowerGeneratorVersion)",
    indent + "    placeVanillaFlowers(chunk, seed, grid);"]
files[W] = "\n".join(lines)

for name, text in files.items():
    path = pathlib.Path(name)
    path.with_name(path.name + ".before_flowers").write_text(path.read_text())
    path.write_text(text)
    print("patched", name)
