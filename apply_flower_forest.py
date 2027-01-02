#!/usr/bin/env python3
# Minecraft-like flower forest (NEW worlds). Needs apply_flowers.py first. Run from the project root.
import pathlib, sys

files = {}
def replace(name, old, new):
    text = files.get(name) or pathlib.Path(name).read_text()
    if text.count(old) != 1:
        sys.exit(f"{name}: expected 1 match, found {text.count(old)}:\n{old}\nNothing was changed.")
    files[name] = text.replace(old, new)

S, W = "src/WorldSave.hpp", "src/World.cpp"
if "VanillaFlowerGeneratorVersion" not in pathlib.Path(S).read_text():
    sys.exit("Run apply_flowers.py first.")
if "FlowerForestGeneratorVersion" in pathlib.Path(S).read_text():
    sys.exit("Already applied.")

replace(S, "    static constexpr std::uint32_t GeneratorVersion = VanillaFlowerGeneratorVersion;\n",
        "    static constexpr std::uint32_t FlowerForestGeneratorVersion = 81; // VANILLA_FLOWER_FOREST\n"
        "    static constexpr std::uint32_t GeneratorVersion = FlowerForestGeneratorVersion;\n")

replace(W, "void placeVanillaFlowers(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {\n",
        "void placeVanillaFlowers(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
        "                         std::uint32_t generatorVersion) {\n")
replace(W, "placeVanillaFlowers(chunk, seed, grid);", "placeVanillaFlowers(chunk, seed, grid, generatorVersion);")
replace(W, "                (column.biome == BiomeType::Plains || column.biome == BiomeType::Forest);\n",
        "                (column.biome == BiomeType::Plains || column.biome == BiomeType::Forest ||\n"
        "                 (column.biome == BiomeType::FlowerForest &&\n"
        "                  generatorVersion >= WorldSave::FlowerForestGeneratorVersion));\n")
replace(W, "            // Forest: poppies and dandelions.\n",
        r'''            // VANILLA_FLOWER_FOREST
            if (generatorVersion >= WorldSave::FlowerForestGeneratorVersion) {
                // Three chances of 1/2: a slow noise picks the kind, so colours form bands.
                for (int i = 0; i < 3; ++i) {
                    if (random(2) != 0)
                        continue;
                    patch(BiomeType::FlowerForest, 96, 6, [&](int x, int z) {
                        static constexpr Block Kinds[11] = {
                            Block::Dandelion,  Block::Poppy,      Block::Allium,
                            Block::AzureBluet, Block::RedTulip,   Block::OrangeTulip,
                            Block::WhiteTulip, Block::PinkTulip,  Block::OxeyeDaisy,
                            Block::Cornflower, Block::LilyOfTheValley};
                        const float noise = perlin2(salt + 2, x / 48.0f, z / 48.0f);
                        const float t = std::clamp(noise * 0.9f + 0.5f, 0.0f, 0.999f);
                        return Kinds[static_cast<int>(t * 11.0f)];
                    });
                }
                // Tall flowers: 1 chunk in 7, up to three beds.
                if (random(7) == 0) {
                    const int beds = std::max(0, random(5) - 1);
                    for (int i = 0; i < beds; ++i) {
                        static constexpr Block Tall[3] = {Block::Lilac, Block::RoseBush,
                                                          Block::Peony};
                        const Block kind = Tall[random(3)];
                        patch(BiomeType::FlowerForest, 96, 7, [&](int, int) { return kind; });
                    }
                }
            }
            // Forest: poppies and dandelions.
''')

for name, text in files.items():
    path = pathlib.Path(name)
    path.with_name(path.name + ".before_flower_forest").write_text(path.read_text())
    path.write_text(text)
    print("patched", name)
