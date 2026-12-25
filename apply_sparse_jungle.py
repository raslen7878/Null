#!/usr/bin/env python3
"""apply_sparse_jungle.py  (SPARSE_JUNGLE)  - run AFTER apply_shore_biomes.py

Adds the Sparse Jungle biome: the drier, more open edges of jungles, with about a third of
the trees and more grass. It is a relabel of Jungle columns (heights and surface blocks do not
change), so jungles keep their shape; where it is "sparse" is decided by a smooth noise plus
how dry the climate is.

Changes: Biome.hpp/.cpp (new biome + profile), World.cpp (relabel, tints, plants, warm sea),
WorldSave (new generator version), main.cpp (fog/water atmosphere + F3 name),
and every other file that has a `case BiomeType::Jungle:` (pig / wolf variants ...) gets the
same label added so sparse jungles behave like jungles there.

Usage: python3 apply_sparse_jungle.py [project_root]       Backups: <file>.before_sparse
"""
import re
import sys
from pathlib import Path

TAG = "SPARSE_JUNGLE"
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
SKIP = {"__pycache__", ".git"}
STAGED = {}   # path -> new text; written only at the very end, when every edit succeeded


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def source_files():
    for path in ROOT.rglob("*"):
        if (path.suffix in (".cpp", ".hpp", ".h") and path.is_file() and not SKIP & set(path.parts)
                and ".before_" not in path.name
                and not any(p.startswith("build") for p in path.relative_to(ROOT).parts)):
            yield path


def find_one(name, must_contain):
    found = [p for p in source_files()
             if p.name == name and must_contain in p.read_text(encoding="utf-8", errors="ignore")]
    if not found:
        fail(f"{name} (containing '{must_contain}') not found under {ROOT}")
    if len(found) > 1:
        fail(f"several {name} found:\n  " + "\n  ".join(map(str, found)))
    return found[0]


def backup(path):
    target = path.with_name(path.name + ".before_sparse")
    if not target.exists():
        target.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")


def sub_once(text, pattern, replacement, label, flags=re.S):
    new, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        fail(f"anchor not found for: {label}")
    return new


# ----------------------------------------------------------------- Biome.hpp
hpp = find_one("Biome.hpp", "enum class BiomeType")
text = hpp.read_text(encoding="utf-8")
if TAG in text:
    print("Biome.hpp: already patched")
else:
    if "DeepLukewarmOcean" not in text:
        fail("Biome.hpp has no DeepLukewarmOcean: run apply_shore_biomes.py first")
    # appended after the LAST enumerator before the SnowyTundra alias (keeps saved IDs)
    text = sub_once(text, r"(\n\s*)(SnowyTundra = SnowyPlains)",
                    lambda m: m.group(1) + "// " + TAG + ": appended, order = profile table.\n"
                    "                       SparseJungle," + m.group(1) + m.group(2), "Biome.hpp enum")
    STAGED[hpp] = text
    print("Biome.hpp: patched")

# ----------------------------------------------------------------- Biome.cpp
cpp = find_one("Biome.cpp", "biomeProfile")
text = cpp.read_text(encoding="utf-8")
if TAG in text:
    print("Biome.cpp: already patched")
else:
    row = ("\n        // " + TAG + ": Sparse Jungle: a third of the jungle trees, mostly small ones\n"
           "        {0.004f, TreeKind::Giant, 0.016f, TreeKind::Oak, 2, 1,\n"
           "            Block::JungleLog, Block::JungleLeaves}")
    # the profile table ends with  }\n    };   : append the new row as its last element
    text = sub_once(
        text, r"(static const BiomeProfile Profiles\[\] = \{.*?\n\s*\{[^{}]*\})(\s*\n\s*\};)",
        lambda m: m.group(1) + "," + row + m.group(2), "Biome.cpp profile table")
    STAGED[cpp] = text
    print("Biome.cpp: patched")

# ----------------------------------------------------------------- World.cpp
world = find_one("World.cpp", "Column sampleColumn(")
text = world.read_text(encoding="utf-8")
if TAG in text:
    print("World.cpp: already patched")
else:
    if "SHORE_BIOMES" not in text:
        fail("World.cpp is missing SHORE_BIOMES: run apply_shore_biomes.py first")
    relabel = """    // SPARSE_JUNGLE: the drier, more open parts of a jungle. Only the label changes (terrain and
    // surface stay), the tree profile of the new biome has about a third of the trees.
    if (generatorVersion >= WorldSave::SparseJungleGeneratorVersion
        && column.biome == BiomeType::Jungle) {
        const float openness =
            0.7f * fbm2(fieldSeed(seed, 253), x / 130.0f, z / 130.0f, 2) + (0.30f - moisture);
        if (openness > 0.05f) column.biome = BiomeType::SparseJungle;
    }
"""
    text = sub_once(text, r"(\n)(    // SHORE_BIOMES: beaches, ordinary rivers and open oceans)",
                    lambda m: m.group(1) + relabel + m.group(2), "sparse jungle relabel")
    # every switch that knows Jungle (grass / foliage tint, plant density, ...) gets the same
    # label, whatever the exact values or the layout of the cases are
    if "case BiomeType::SparseJungle:" not in text:
        text, jungle_cases = re.subn(r"(\n([ \t]*))case BiomeType::Jungle:",
                                    lambda m: m.group(1) + "case BiomeType::Jungle:" + m.group(1)
                                    + "case BiomeType::SparseJungle:", text)
        if jungle_cases == 0:
            fail("World.cpp has no 'case BiomeType::Jungle:' to extend")
        print(f"World.cpp: SparseJungle label added to {jungle_cases} switch(es) that know Jungle")
    text = sub_once(
        text, r"(bool isWarmSea\(BiomeType biome\) \{\s*return biome == BiomeType::Desert \|\| biome == BiomeType::Jungle)",
        lambda m: m.group(1) + " || biome == BiomeType::SparseJungle", "isWarmSea")
    STAGED[world] = text
    print("World.cpp: patched")

# -------------------------------------------------------------- WorldSave.hpp
save = None
for path in source_files():
    if re.search(r"ShoreBiomesGeneratorVersion\s*=\s*\d+", path.read_text(encoding="utf-8", errors="ignore")):
        save = path
        break
if save is None:
    fail("could not find ShoreBiomesGeneratorVersion (run apply_shore_biomes.py first)")
text = save.read_text(encoding="utf-8")
if "SparseJungleGeneratorVersion" in text:
    print(f"{save.name}: already patched")
else:
    definitions = list(re.finditer(
        r"^([ \t]*)((?:[\w:]+[ \t]+)*?)(\w+GeneratorVersion)([ \t]*=[ \t]*)(\d+)([ \t]*;[^\n]*)$",
        text, flags=re.M))
    top = max(definitions, key=lambda m: int(m.group(5)))
    new_number = int(top.group(5)) + 1
    new_line = f"{top.group(1)}{top.group(2)}SparseJungleGeneratorVersion{top.group(4)}{new_number}; // {TAG}"
    text = text[:top.end()] + "\n" + new_line + text[top.end():]
    current = re.search(
        r"^([ \t]*(?:[\w:]+[ \t]+)*?(?:Current|Latest|Newest)\w*[ \t]*=[ \t]*)([^;\n]+)(;)", text, flags=re.M)
    moved = False
    if current:
        rhs = current.group(2).strip()
        if rhs == top.group(3) or rhs == top.group(5) or rhs.endswith("::" + top.group(3)):
            text = text[:current.start(2)] + "SparseJungleGeneratorVersion" + text[current.end(2):]
            moved = True
    STAGED[save] = text
    print(f"{save.name}: added SparseJungleGeneratorVersion = {new_number}")
    if not moved:
        print("  WARNING: set the 'current generator version' constant to SparseJungleGeneratorVersion")
        print("  by hand, otherwise NEW worlds will not use it.")

# --------------------------------------------- main.cpp (atmosphere + F3 name)
main = find_one("main.cpp", "BIOME_ATMOSPHERE")
text = main.read_text(encoding="utf-8")
if "SparseJungle" in text:
    print("main.cpp: already patched")
else:
    text = sub_once(
        text, r"(case BiomeType::Jungle:)(\s+return \{\{0\.93f)",
        lambda m: m.group(1) + "\n                case BiomeType::SparseJungle:" + m.group(2),
        "atmosphere")
    text = sub_once(
        text, r'(case BiomeType::Jungle: biomeName = "Jungle"; break;)',
        lambda m: m.group(1) + '\n                    case BiomeType::SparseJungle: biomeName = "Sparse Jungle"; break;',
        "F3 biome name")
    STAGED[main] = text
    print("main.cpp: patched")

# ---------------------------- every other `case BiomeType::Jungle:` (pig, wolf, ...)
skipped = {"World.cpp", "Biome.cpp", "main.cpp"}
for path in source_files():
    if path.name in skipped:
        continue
    text = path.read_text(encoding="utf-8", errors="ignore")
    if "case BiomeType::Jungle:" not in text or "SparseJungle" in text:
        continue
    text = re.sub(r"(\n([ \t]*))case BiomeType::Jungle:",
                  lambda m: m.group(1) + "case BiomeType::Jungle:" + m.group(1) + "case BiomeType::SparseJungle:",
                  text)
    STAGED[path] = text
    print(f"{path.name}: SparseJungle label added next to Jungle")

# report the places that compare with == (cannot be patched safely)
for path in source_files():
    if path.name == "World.cpp":
        continue   # World.cpp was reviewed by hand: legacy-only and firefly rules need no change
    for number, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").split("\n"), 1):
        if "== BiomeType::Jungle" in line and TAG not in line:
            print(f"  review: {path.name}:{number}: {line.strip()[:90]}")

for staged_path, staged_text in STAGED.items():
    backup(staged_path)
    staged_path.write_text(staged_text, encoding="utf-8")
print(f"\n{len(STAGED)} file(s) written.")
print("Done. Rebuild and create a NEW world (old worlds keep their biomes).")
