#!/usr/bin/env python3
"""apply_breed_polar.py - BREED_POLAR: polar bears breed.

Feed two adult polar bears raw cod or raw salmon (right click) -> hearts -> a cub is born
(Breeding handles pairing, pause, cooldown). Feeding a cub with fish speeds up its growth.
Patches: src/entities/core/Breeding.cpp (isBreedable + food) and src/main.cpp (baby factory).
Requires apply_breeding / apply_breed_equines / apply_hay_bale to be applied first.
Idempotent (marker BREED_POLAR), backups <file>.before_breed_polar, --dry-run supported.
Run from the project root, then: cbuild
"""
import shutil, sys
from pathlib import Path

MARK = "BREED_POLAR"
DRY = "--dry-run" in sys.argv

def root():
    for c in (Path.cwd(), Path(__file__).resolve().parent):
        if (c / "src" / "main.cpp").exists():
            return c
    sys.exit("src/main.cpp not found - run from the project root.")

R = root()
files = {"Breeding.cpp": R / "src/entities/core/Breeding.cpp", "main.cpp": R / "src/main.cpp"}
for name, p in files.items():
    if not p.exists():
        sys.exit(f"{p} not found, nothing changed.")
text = {n: p.read_text(encoding="utf-8") for n, p in files.items()}

if MARK in text["Breeding.cpp"] and MARK in text["main.cpp"]:
    print("already applied (BREED_POLAR).")
    sys.exit(0)

edits = {
    "Breeding.cpp": [
        ("    case MobType::Llama: case MobType::Camel:   // HAY_BALE\n        return true;\n",
         "    case MobType::Llama: case MobType::Camel:   // HAY_BALE\n"
         f"    case MobType::PolarBear:   // {MARK}\n        return true;\n"),
        ("    case MobType::Horse: case MobType::Donkey: return item == CraftItem::GoldenCarrot;\n",
         "    case MobType::Horse: case MobType::Donkey: return item == CraftItem::GoldenCarrot;\n"
         f"    case MobType::PolarBear:   // {MARK}\n"
         "        return item == CraftItem::RawCod || item == CraftItem::RawSalmon;\n"),
    ],
    "main.cpp": [
        ("        default: return nullptr;\n        }\n    });\n",
         f"        case MobType::PolarBear: return std::make_unique<PolarBear>(position, true);   // {MARK}\n"
         "        default: return nullptr;\n        }\n    });\n"),
    ],
}
for name, lst in edits.items():
    for old, _ in lst:
        n = text[name].count(old)
        if n != 1:
            sys.exit(f"{name}: anchor found {n} times (expected 1), nothing changed:\n{old}")
if "PolarBear.hpp" not in text["main.cpp"]:
    sys.exit("main.cpp does not include PolarBear.hpp (apply_polar_bear.py missing), nothing changed.")
for name, lst in edits.items():
    for old, new in lst:
        text[name] = text[name].replace(old, new)
if DRY:
    print("dry-run OK: 3 edits.")
    sys.exit(0)
for name, p in files.items():
    bak = Path(str(p) + ".before_breed_polar")
    if not bak.exists():
        shutil.copy(p, bak)
    p.write_text(text[name], encoding="utf-8")
print("done: polar bears breed with raw cod / raw salmon. Rebuild: cbuild")
