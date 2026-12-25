#!/usr/bin/env python3
"""MOOSHROOM: Mooshrooms on Mushroom Fields islands (Overworld only).

A Mooshroom is a Cow with a different skin, so this reuses Cow / CowModel instead of adding a
second mob system:
  * CowModel::Variant gets MooshroomRed and MooshroomBrown (skins that are already in
    assets/textures/entity/cow/: mooshroom_red / mooshroom_brown, adult and baby).
  * CowModel::variantForBiome(MushroomFields) returns MooshroomRed.
  * PassiveMobSpawnRules::weight(): a Mushroom Fields island spawns ONLY cows (so only
    Mooshrooms); other biomes are not changed.
  * src/main.cpp: the passive spawn code accepts Mycelium as ground (it only accepted
    Grass / SnowyGrass / Podzol). Only species with a weight in the biome can use it.
Drops, sounds, AI and the saved MobType are the normal Cow's (a Mooshroom is a MobType::Cow).

Not included (follow-ups): the mushrooms on its back, shearing it into a cow, mushroom stew,
and natural brown Mooshrooms (the brown skin is loaded and ready).

Needs apply_mushroom_fields.py to have been applied first (BiomeType::MushroomFields).

Usage (project root):
    python3 apply_mooshroom.py --dry-run
    python3 apply_mooshroom.py
    python3 apply_mooshroom.py --revert
Backups: <file>.before_mooshroom.   Then rebuild:  cmake --build build
Nothing is written unless EVERY edit point is found exactly once.
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = "MOOSHROOM"
SUFFIX = ".before_mooshroom"
COW_DIR = "src/entities/mobs/passive/cow"
SKINS = ("mooshroom_red.png", "mooshroom_brown.png", "mooshroom_red_baby.png", "mooshroom_brown_baby.png")


class PatchError(Exception):
    pass


def once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise PatchError("%s: expected exactly 1 match, found %d" % (label, n))
    return text.replace(old, new, 1)


def in_region(text, start_marker, end_marker, old, new, label):
    """Replace `old` (which must occur exactly once) inside [start_marker, end_marker)."""
    if text.count(start_marker) != 1:
        raise PatchError("%s: region start found %d times" % (label, text.count(start_marker)))
    start = text.index(start_marker)
    end = text.find(end_marker, start)
    if end < 0:
        raise PatchError("%s: region end not found" % label)
    region = text[start:end]
    if region.count(old) != 1:
        raise PatchError("%s: expected exactly 1 match in the region, found %d" % (label, region.count(old)))
    return text[:start] + region.replace(old, new, 1) + text[end:]


def edit_cow_model_hpp(t):
    return once(t, "enum class Variant { Temperate, Warm, Cold, Count };",
                "enum class Variant { Temperate, Warm, Cold,\n"
                "                     MooshroomRed, MooshroomBrown,   // MOOSHROOM\n"
                "                     Count };", "Variant enum")


def edit_cow_model_cpp(t):
    t = once(t,
        '        "assets/textures/entity/cow/cow_cold.png"\n    }};',
        '        "assets/textures/entity/cow/cow_cold.png",\n'
        '        "assets/textures/entity/cow/mooshroom_red.png",   // MOOSHROOM\n'
        '        "assets/textures/entity/cow/mooshroom_brown.png"\n    }};', "adult skin list")
    t = once(t,
        '        "assets/textures/entity/cow/cow_cold_baby.png"\n    }};',
        '        "assets/textures/entity/cow/cow_cold_baby.png",\n'
        '        "assets/textures/entity/cow/mooshroom_red_baby.png",   // MOOSHROOM\n'
        '        "assets/textures/entity/cow/mooshroom_brown_baby.png"\n    }};', "baby skin list")
    t = once(t,
        "    default:\n        return Variant::Temperate;\n    }\n}",
        "    case BiomeType::MushroomFields:   // MOOSHROOM\n        return Variant::MooshroomRed;\n"
        "    default:\n        return Variant::Temperate;\n    }\n}", "variantForBiome")
    return t


def edit_spawn_rules(t):
    return once(t,
        "inline int weight(Species species, BiomeType biome) {\n    switch (species) {",
        "inline int weight(Species species, BiomeType biome) {\n"
        "    // MOOSHROOM: a Mushroom Fields island only has Mooshrooms (cows with the red skin).\n"
        "    if (biome == BiomeType::MushroomFields) return species == Species::Cow ? 8 : 0;\n"
        "    switch (species) {", "weight() head")


def edit_main_cpp(t):
    t = in_region(t,
        "const int cowBaseWeight =",
        "std::discrete_distribution<int> speciesDistribution{",
        "&& ground != Block::Podzol)",
        "&& ground != Block::Podzol\n"
        "                            && ground != Block::Mycelium)   // MOOSHROOM",
        "passive spawn ground (group centre)")
    t = in_region(t,
        "selectedSpecies, memberBiome) == 0) continue;",
        "const Vec3 spawnPosition{",
        "&& memberGround != Block::Podzol)",
        "&& memberGround != Block::Podzol\n"
        "                                    && memberGround != Block::Mycelium)   // MOOSHROOM",
        "passive spawn ground (group member)")
    return t


EDITS = [
    (COW_DIR + "/CowModel.hpp", edit_cow_model_hpp),
    (COW_DIR + "/CowModel.cpp", edit_cow_model_cpp),
    ("src/entities/mobs/PassiveMobSpawnRules.hpp", edit_spawn_rules),
    ("src/main.cpp", edit_main_cpp),
]


def find_root():
    for candidate in (Path.cwd(), Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent):
        if (candidate / "src" / "main.cpp").exists():
            return candidate
    sys.exit("Run from the project root (src/main.cpp not found).")


def plan(root):
    errors, jobs = [], []
    biome = root / "src" / "biomes" / "Biome.hpp"
    if not biome.exists() or "MushroomFields" not in biome.read_text(encoding="utf-8"):
        errors.append("BiomeType::MushroomFields not found: apply apply_mushroom_fields.py first")
    skins = root / "assets" / "textures" / "entity" / "cow"
    missing = [name for name in SKINS if not (skins / name).exists()]
    if missing:
        errors.append("missing skins in assets/textures/entity/cow: " + ", ".join(missing))
    for rel, fn in EDITS:
        path = root / rel
        if not path.exists():
            errors.append("%s: file not found" % rel)
            continue
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            continue
        try:
            jobs.append((path, old, fn(old)))
        except PatchError as error:
            errors.append("%s: %s" % (rel, error))
    if errors:
        raise PatchError("%d problem(s) found:\n  - %s\n\nSend me the files named above "
                         "(the current versions from your project)." % (len(errors), "\n  - ".join(errors)))
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()
    root = find_root()

    if args.revert:
        restored = 0
        for rel, _ in EDITS:
            path = root / rel
            backup = path.with_name(path.name + SUFFIX)
            if backup.exists():
                shutil.copy2(backup, path)
                backup.unlink()
                restored += 1
                print("restored", rel)
        print("revert done (%d files restored)" % restored)
        return 0

    try:
        jobs = plan(root)
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1
    if not jobs:
        print("Already applied, nothing to do.")
        return 0
    if args.dry_run:
        print("All %d edit points were found exactly once. Nothing was written." % len(jobs))
        return 0
    for path, old, new in jobs:
        backup = path.with_name(path.name + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(new, encoding="utf-8")
        print("patched", path.relative_to(root))
    print("\nDone. Rebuild:  cmake --build build")
    print("Mooshrooms spawn on Mycelium in Mushroom Fields (new worlds only).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
