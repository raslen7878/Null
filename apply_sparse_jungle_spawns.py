#!/usr/bin/env python3
"""apply_sparse_jungle_spawns.py  (SPARSE_JUNGLE_SPAWNS)

Makes the passive spawn weights of Sparse Jungle match the Minecraft Wiki (Java):
  warm chicken 20, sheep 12, warm pig 10, warm cow 8, rusty wolf 8 (group 2-4).
Your file already lists SparseJungle for cow / chicken / pig / sheep; missing: the chicken
weight (20 here, 10 elsewhere) and the wolf (weight 8, group 2-4).

Usage: python3 apply_sparse_jungle_spawns.py [project_root]    Backup: *.before_sparse_spawns
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
hits = [p for p in root.rglob("PassiveMobSpawnRules.hpp")
        if ".before_" not in p.name and "build" not in p.relative_to(root).parts[0]]
if len(hits) != 1:
    sys.exit(f"PassiveMobSpawnRules.hpp: expected 1 file, found {len(hits)}")
path = hits[0]
text = path.read_text(encoding="utf-8")
if "SPARSE_JUNGLE_SPAWNS" in text:
    print("already patched")
    sys.exit(0)


def sub_once(pattern, replacement, label):
    global text
    text, count = re.subn(pattern, replacement, text, count=1, flags=re.S)
    if count != 1:
        sys.exit(f"ERROR: anchor not found for: {label}")


sub_once(r"return species == Species::Cow \? 8 : 10;",
         "if (species == Species::Cow) return 8;\n"
         "            // SPARSE_JUNGLE_SPAWNS: wiki weight of the warm chicken in a sparse jungle\n"
         "            return biome == BiomeType::SparseJungle ? 20 : 10;",
         "chicken weight")
sub_once(r"return \(biome == BiomeType::Forest \|\| biome == BiomeType::OldGrowthPineTaiga\) \? 8 : 0;",
         "return (biome == BiomeType::Forest || biome == BiomeType::OldGrowthPineTaiga\n"
         "            || biome == BiomeType::SparseJungle) ? 8 : 0;   // SPARSE_JUNGLE_SPAWNS",
         "wolf weight")
sub_once(r"(case Species::Wolf:\s*)return \{4, 6\};",
         r"\1return biome == BiomeType::SparseJungle ? GroupSize{2, 4} : GroupSize{4, 6};",
         "wolf group size")
backup = path.with_name(path.name + ".before_sparse_spawns")
if not backup.exists():
    backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(text, encoding="utf-8")
print("patched", path)
