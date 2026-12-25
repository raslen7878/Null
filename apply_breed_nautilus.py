#!/usr/bin/env python3
"""apply_breed_nautilus.py - BREED_NAUTILUS: nautiluses breed.

Feed two adult nautiluses a pufferfish or a seagrass (right click) -> hearts -> they swim to each
other, face each other, and a baby nautilus is born (it grows up in 20 minutes, like before).
Notes: a pufferfish on a WILD nautilus still tries to tame it, and on a hurt one it still heals it;
a healthy tamed one goes into love instead. A saddled nautilus no longer mounts you when you hold
pufferfish/seagrass (the click feeds it). The test key '.' also puts nautiluses in love.
Patches: src/entities/mobs/passive/nautilus/Nautilus.cpp (swims to the partner),
src/entities/core/Breeding.cpp (breedable + food + seagrass block), src/main.cpp (baby factory + mount check).
Idempotent (marker BREED_NAUTILUS), backups <file>.before_breed_nautilus, --dry-run supported.
Run from the project root after apply_breeding/apply_hay_bale, then: cbuild
"""
import shutil, sys
from pathlib import Path

MARK = "BREED_NAUTILUS"
DRY = "--dry-run" in sys.argv

def root():
    for c in (Path.cwd(), Path(__file__).resolve().parent):
        if (c / "src" / "main.cpp").exists():
            return c
    sys.exit("src/main.cpp not found - run from the project root.")

R = root()
files = {
    "Nautilus.cpp": R / "src/entities/mobs/passive/nautilus/Nautilus.cpp",
    "Breeding.cpp": R / "src/entities/core/Breeding.cpp",
    "main.cpp": R / "src/main.cpp",
}
for p in files.values():
    if not p.exists():
        sys.exit(f"{p} not found, nothing changed.")
text = {n: p.read_text(encoding="utf-8") for n, p in files.items()}
if all(MARK in t for t in text.values()):
    print("already applied (BREED_NAUTILUS).")
    sys.exit(0)

edits = {
    "Nautilus.cpp": [(
        "            } else if (playerHoldsFish && distanceToPlayer < FollowRange\n",
        f"            }} else if (hasMate && loveTimer > 0.0f) {{   // {MARK}: swim to the partner\n"
        "                const Vec3 toMate{matePosition.x - position.x, matePosition.y - position.y,\n"
        "                                  matePosition.z - position.z};\n"
        "                if (lengthOf(toMate) > 0.9f) {\n"
        "                    moveDirection = normalized(toMate);\n"
        "                    swimDirection = moveDirection;\n"
        "                    thrust = std::max(thrust, 0.5f);\n"
        "                    speed = FollowSpeed;\n"
        "                } else {\n"
        "                    speed = 0.0f;   // close enough: hold still, facing the partner\n"
        "                }\n"
        "            } else if (playerHoldsFish && distanceToPlayer < FollowRange\n")],
    "Breeding.cpp": [
        ("    case MobType::Llama: case MobType::Camel:   // HAY_BALE\n",
         "    case MobType::Llama: case MobType::Camel:   // HAY_BALE\n"
         f"    case MobType::Nautilus:   // {MARK}\n"),
        ("    case MobType::Horse: case MobType::Donkey: return item == CraftItem::GoldenCarrot;\n",
         "    case MobType::Horse: case MobType::Donkey: return item == CraftItem::GoldenCarrot;\n"
         f"    case MobType::Nautilus: return item == CraftItem::Pufferfish;   // {MARK}\n"),
        ("    if (block != Block::HayBlock || (type != MobType::Llama && type != MobType::Camel)\n"
         "        || animal.dying || animal.dead) {\n        return false;\n    }\n",
         f"    const bool hayFood = block == Block::HayBlock\n"
         "        && (type == MobType::Llama || type == MobType::Camel);\n"
         f"    const bool seagrassFood = block == Block::Seagrass && type == MobType::Nautilus;   // {MARK}\n"
         "    if (!(hayFood || seagrassFood) || animal.dying || animal.dead) {\n        return false;\n    }\n"),
    ],
    "main.cpp": [
        ("        default: return nullptr;\n        }\n    });\n",
         f"        case MobType::Nautilus: return std::make_unique<Nautilus>(position, true);   // {MARK}\n"
         "        default: return nullptr;\n        }\n    });\n"),
        ("            } else if (nautilus->isTamed() && nautilus->isSaddled() && !nautilus->isBaby()) {\n",
         "            } else if (nautilus->isTamed() && nautilus->isSaddled() && !nautilus->isBaby()\n"
         f"                       && !(nautilusHand.count > 0 && (nautilusHand.isCraftItem()   // {MARK}\n"
         "                            ? nautilusHand.craftItem == CraftItem::Pufferfish\n"
         "                            : nautilusHand.type == Block::Seagrass))) {\n"),
    ],
}
for name, lst in edits.items():
    for old, _ in lst:
        n = text[name].count(old)
        if n != 1:
            sys.exit(f"{name}: anchor found {n} times (expected 1), nothing changed:\n{old}")
for name, lst in edits.items():
    for old, new in lst:
        text[name] = text[name].replace(old, new)
if DRY:
    print("dry-run OK: 6 edits.")
    sys.exit(0)
for name, p in files.items():
    bak = Path(str(p) + ".before_breed_nautilus")
    if not bak.exists():
        shutil.copy(p, bak)
    p.write_text(text[name], encoding="utf-8")
print("done: nautiluses breed with pufferfish / seagrass. Rebuild: cbuild")
