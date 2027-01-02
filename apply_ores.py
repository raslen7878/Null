#!/usr/bin/env python3
# Minecraft-like ores for NEW worlds. Copy VanillaOres.hpp to src/ first, run from the project root.
import pathlib, sys

files = {}
def replace(name, old, new):
    text = files.get(name) or pathlib.Path(name).read_text()
    if text.count(old) != 1:
        sys.exit(f"{name}: expected 1 match, found {text.count(old)}:\n{old}\nNothing was changed.")
    files[name] = text.replace(old, new)

if not pathlib.Path("src/VanillaOres.hpp").exists():
    sys.exit("Copy VanillaOres.hpp to src/ first.")
if "VanillaOreGeneratorVersion" in pathlib.Path("src/WorldSave.hpp").read_text():
    sys.exit("Already applied.")

replace("src/WorldSave.hpp",
        "    static constexpr std::uint32_t GeneratorVersion = VillageSpacingGeneratorVersion;\n",
        "    static constexpr std::uint32_t VanillaOreGeneratorVersion = 79; // VANILLA_ORES\n"
        "    static constexpr std::uint32_t GeneratorVersion = VanillaOreGeneratorVersion;\n")

W = "src/World.cpp"
replace(W, "void placeUnderground(Chunk& chunk,", "void placeUnderground(Chunk& chunk,")
replace(W, "        placeVeins(chunk, seed, grid, Veins[i], generatorVersion);\n",
        "        // VANILLA_ORES: new worlds keep only the gravel pockets (salt 73) of this list.\n"
        "        if (generatorVersion >= WorldSave::VanillaOreGeneratorVersion && Veins[i].salt != 73)\n"
        "            continue;\n"
        "        placeVeins(chunk, seed, grid, Veins[i], generatorVersion);\n")
replace(W, "    placeBedrock(chunk, seed);\n",
        "    if (generatorVersion >= WorldSave::VanillaOreGeneratorVersion)\n"
        "        vanillaores::place(chunk, seed, SeaY);\n"
        "    placeBedrock(chunk, seed);\n")
first = pathlib.Path(W).read_text().split("#include", 1)
if len(first) != 2:
    sys.exit("src/World.cpp: no include found.")
files[W] = files[W].replace("#include", '#include "VanillaOres.hpp"\n#include', 1)

for name, text in files.items():
    path = pathlib.Path(name)
    path.with_name(path.name + ".before_ores").write_text(path.read_text())
    path.write_text(text)
    print("patched", name)
