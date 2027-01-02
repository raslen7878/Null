#!/usr/bin/env python3
# Bee nest rates like Minecraft, plains included (NEW worlds). Run from the project root.
import pathlib, re, sys

S, W = "src/WorldSave.hpp", "src/World.cpp"
save = pathlib.Path(S).read_text()
world = pathlib.Path(W).read_text()
if "BeeNestRateGeneratorVersion" in save:
    sys.exit("Already applied.")

current = re.search(r"    static constexpr std::uint32_t GeneratorVersion = (\w+);[^\n]*\n", save)
number = current and re.search(r"\b" + current.group(1) + r" = (\d+);", save)
if not number:
    sys.exit(f"{S}: GeneratorVersion not found. Nothing was changed.")
new_save = save.replace(current.group(0),
    f"    static constexpr std::uint32_t BeeNestRateGeneratorVersion = {int(number.group(1)) + 1}; // BEE_RATES\n"
    "    static constexpr std::uint32_t GeneratorVersion = BeeNestRateGeneratorVersion;\n")

def replace(old, new):
    global world
    if world.count(old) != 1:
        sys.exit(f"{W}: expected 1 match, found {world.count(old)}:\n{old}\nNothing was changed.")
    world = world.replace(old, new)

replace("void placeBeeNest(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {\n",
        "void placeBeeNest(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
        "                  std::uint32_t generatorVersion) {\n")
start = world.index("    if ((biome != BiomeType::Forest && biome != BiomeType::FlowerForest &&\n") \
    if "    if ((biome != BiomeType::Forest && biome != BiomeType::FlowerForest &&\n" in world else -1
end_text = "    constexpr int Directions[4][2] = {{0, 1}, {1, 0}, {0, -1}, {-1, 0}};\n    for (int y = 2;"
end = world.find(end_text, start)
if start < 0 or end < 0:
    sys.exit(f"{W}: bee nest code not found. Nothing was changed.")
world = world[:start] + '''    // BEE_RATES: the chance that a chunk with a trunk gets a nest.
    const bool newRates = generatorVersion >= WorldSave::BeeNestRateGeneratorVersion;
    float chance = 0.0f;
    if (biome == BiomeType::FlowerForest)
        chance = newRates ? 0.13f : 0.20f;
    else if (biome == BiomeType::Forest)
        chance = newRates ? 0.02f : 0.05f;
    else if (biome == BiomeType::BirchForest || biome == BiomeType::OldGrowthBirchForest)
        chance = 0.05f;
    else if (biome == BiomeType::Plains && newRates)
        chance = 0.05f;
    if (coordinateRandom(seed, centerX, centerZ, BeeNestSalt) >= chance)
        return;
''' + world[end:]
replace("        placeBeeNest(chunk, seed, grid);\n",
        "        placeBeeNest(chunk, seed, grid, generatorVersion);\n")

for name, text in ((S, new_save), (W, world)):
    path = pathlib.Path(name)
    path.with_name(path.name + ".before_bee_nests").write_text(path.read_text())
    path.write_text(text)
    print("patched", name)
