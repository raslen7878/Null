#!/usr/bin/env python3
"""BREED_EQUINES: horses and donkeys breed with a golden carrot (a foal is born, with a random
coat for a horse). Needs apply_breeding.py (and apply_frog_breed.py) applied first.

Patched: src/entities/core/Breeding.cpp (who breeds, which food), src/main.cpp (baby factory).
Idempotent (marker BREED_EQUINES). Backups <file>.before_breed_equines. --dry-run only checks.
Run from the project root, then: cmake --build build
"""
import sys
from pathlib import Path

MARK = "BREED_EQUINES"
BACKUP = ".before_breed_equines"

FOAL = """            return std::make_unique<Rabbit>(position, true, RabbitModel::variantForBiome(biome, 0.5f));
        case MobType::Horse: {   // BREED_EQUINES: a foal with a random coat
            static std::mt19937 foalRandom{std::random_device{}()};
            std::uniform_int_distribution<int> coat(0, static_cast<int>(HorseModel::Variant::Count) - 1);
            return std::make_unique<Horse>(position, true,
                                           static_cast<HorseModel::Variant>(coat(foalRandom)));
        }
        case MobType::Donkey: return std::make_unique<Donkey>(position, true);
"""

EDITS = {
    "src/entities/core/Breeding.cpp": [
        ("    case MobType::Chicken: case MobType::Fox: case MobType::Rabbit: case MobType::Frog:\n",
         "    case MobType::Chicken: case MobType::Fox: case MobType::Rabbit: case MobType::Frog:\n"
         "    case MobType::Horse: case MobType::Donkey:   // BREED_EQUINES\n"),
        ("    case MobType::Frog: return item == CraftItem::SlimeBall;\n",
         "    case MobType::Frog: return item == CraftItem::SlimeBall;\n"
         "    case MobType::Horse: case MobType::Donkey: return item == CraftItem::GoldenCarrot;\n")],
    "src/main.cpp": [
        ("            return std::make_unique<Rabbit>(position, true, RabbitModel::variantForBiome(biome, 0.5f));\n",
         FOAL)],
}


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "main.cpp").exists():
            return c
    sys.exit("src/main.cpp not found - run this from the project root.")


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    plan = []
    for rel, edits in EDITS.items():
        path = root / rel
        if not path.exists():
            sys.exit(f"{MARK}: nothing changed. {rel} is missing - apply apply_breeding.py first.")
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            print(f"  {rel}: already patched")
            continue
        for anchor, _ in edits:
            n = text.count(anchor)
            if n != 1:
                sys.exit(f"{MARK}: nothing changed. {rel}: anchor found {n} times (expected 1):\n"
                         f"{anchor[:160]!r}\nApply apply_breeding.py / apply_frog_breed.py first, "
                         "or send me the file.")
        new = text
        for anchor, repl in edits:
            new = new.replace(anchor, repl, 1)
        plan.append((path, text, new))
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched.")
        return
    for path, old, new in plan:
        bak = path.with_name(path.name + BACKUP)
        if not bak.exists():
            bak.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Rebuild: cmake --build build")


main()
