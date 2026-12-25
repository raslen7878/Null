#!/usr/bin/env python3
"""BREED_PAUSE: two animals in love stay face to face for 2.5 seconds before the baby is born
(frog: before the mother becomes pregnant). Needs apply_frog_breed.py applied first.

Patched: src/entities/core/Breeding.cpp, src/entities/core/Entity.hpp (meetTimer).
Change the pause with MeetSeconds in Breeding.cpp.
Idempotent (marker BREED_PAUSE). Backups <file>.before_breed_pause. --dry-run only checks.
Run from the project root, then: cmake --build build
"""
import sys
from pathlib import Path

MARK = "BREED_PAUSE"
BACKUP = ".before_breed_pause"

EDITS = {
    "src/entities/core/Breeding.cpp": [
        ("    constexpr float FacingTolerance = 45.0f;",
         "    constexpr float MeetSeconds = 2.5f;   // BREED_PAUSE: how long they look at each other\n"
         "    constexpr float FacingTolerance = 45.0f;"),
        ("        entity->breedCooldown = std::max(0.0f, entity->breedCooldown - deltaTime);\n",
         "        entity->breedCooldown = std::max(0.0f, entity->breedCooldown - deltaTime);\n"
         "        if (entity->loveTimer <= 0.0f) entity->meetTimer = 0.0f;\n"),
        ("        if (distance <= MeetDistance && facing) {\n",
         "        const bool meeting = distance <= MeetDistance && facing;\n"
         "        entity->meetTimer = meeting ? entity->meetTimer + deltaTime : 0.0f;\n"
         "        if (meeting && entity->meetTimer >= MeetSeconds) {\n"),
        ("            entity->loveTimer = partner->loveTimer = 0.0f;\n",
         "            entity->loveTimer = partner->loveTimer = 0.0f;\n"
         "            entity->meetTimer = partner->meetTimer = 0.0f;\n"),
        ("        } else if (distance > 1.0f) {\n", "        } else if (!meeting && distance > 1.0f) {\n")],
    "src/entities/core/Entity.hpp": [
        ("    bool hasMate{false};\n", "    bool hasMate{false};\n    float meetTimer{0.0f};   // BREED_PAUSE\n")],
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
            sys.exit(f"{MARK}: nothing changed. {rel} is missing.")
        text = path.read_text(encoding="utf-8")
        if rel.endswith("Entity.hpp") and "FROG_BREED" not in text:
            sys.exit(f"{MARK}: nothing changed. Apply apply_frog_breed.py first.")
        if MARK in text:
            print(f"  {rel}: already patched")
            continue
        for anchor, _ in edits:
            n = text.count(anchor)
            if n != 1:
                sys.exit(f"{MARK}: nothing changed. {rel}: anchor found {n} times (expected 1):\n"
                         f"{anchor[:160]!r}\nThe file was edited? Send it to me.")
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
