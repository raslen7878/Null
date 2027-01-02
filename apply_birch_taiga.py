#!/usr/bin/env python3
# Minecraft tree counts for birch forest and taiga (NEW worlds). Run from the project root.
import pathlib, re, sys

S, W = "src/WorldSave.hpp", "src/World.cpp"
save = pathlib.Path(S).read_text()
world = pathlib.Path(W).read_text()
if "BirchTaigaGeneratorVersion" in save:
    sys.exit("Already applied.")
current = re.search(r"    static constexpr std::uint32_t GeneratorVersion = (\w+);[^\n]*\n", save)
number = current and re.search(r"\b" + current.group(1) + r" = (\d+);", save)
if not number or "LyingLogGeneratorVersion" not in save:
    sys.exit("Run apply_lying_logs.py first.")
new_save = save.replace(current.group(0),
    f"    static constexpr std::uint32_t BirchTaigaGeneratorVersion = {int(number.group(1)) + 1}; // BIRCH_TAIGA\n"
    "    static constexpr std::uint32_t GeneratorVersion = BirchTaigaGeneratorVersion;\n")

def replace(old, new, count=1):
    global world
    if world.count(old) != count:
        sys.exit(f"{W}: expected {count} match, found {world.count(old)}:\n{old}\nNothing was changed.")
    world = world.replace(old, new)

calls = world.count("hasVanillaTrees(column.biome)")
replace("hasVanillaTrees(column.biome)", "hasVanillaTrees(column.biome, generatorVersion)", calls)
replace("bool hasVanillaTrees(BiomeType biome) {\n    return ",
        "bool hasVanillaTrees(BiomeType biome, std::uint32_t generatorVersion) {\n"
        "    if (generatorVersion >= WorldSave::BirchTaigaGeneratorVersion && // BIRCH_TAIGA\n"
        "        (biome == BiomeType::BirchForest || biome == BiomeType::Taiga))\n"
        "        return true;\n"
        "    return ")
replace("    const int tries = biome == BiomeType::Forest         ? 10 + extra\n",
        "    const bool dense = biome == BiomeType::Forest || biome == BiomeType::BirchForest ||\n"
        "                       biome == BiomeType::Taiga;\n"
        "    const int tries = dense                              ? 10 + extra\n")
replace("        const bool birch = biome != BiomeType::Plains && random(5) == 0;\n",
        "        const bool taiga = biome == BiomeType::Taiga;\n"
        "        const bool birch = biome == BiomeType::BirchForest ||\n"
        "                           (biome != BiomeType::Plains && !taiga && random(5) == 0);\n"
        "        const bool pine = taiga && random(3) == 0;\n")
replace("            return birch ? TreeKind::Birch : TreeKind::Oak;\n",
        "            return taiga   ? (pine ? TreeKind::Pine : TreeKind::Spruce)\n"
        "                   : birch ? TreeKind::Birch\n"
        "                           : TreeKind::Oak;\n")
replace("        if (column.top != Block::Grass || nearSinkhole(seed, worldX, worldZ, 2.0f))\n",
        "        if ((column.top != Block::Grass && column.top != Block::Podzol) ||\n"
        "            nearSinkhole(seed, worldX, worldZ, 2.0f))\n")
replace("if (pick % 10000U < (birch ? 25U : 125U)) {",
        "if (pick % 10000U <\n"
        "                    (birch && column.biome != BiomeType::BirchForest ? 25U : 125U)) {")

for name, text in ((S, new_save), (W, world)):
    path = pathlib.Path(name)
    path.with_name(path.name + ".before_birch_taiga").write_text(path.read_text())
    path.write_text(text)
    print("patched", name)
