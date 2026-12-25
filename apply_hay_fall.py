#!/usr/bin/env python3
"""HAY_FALL: landing on a hay bale takes 80% less fall damage (like Minecraft).

Needs apply_hay_bale.py applied first. Patches src/main.cpp (the landing damage code).
Idempotent (marker HAY_FALL). Backup main.cpp.before_hay_fall. --dry-run only checks.
Run from the project root, then: cmake --build build
"""
import sys
from pathlib import Path

MARK = "HAY_FALL"
ANCHOR = ("            if (landingDistance > 3.0f) {\n"
          "                const float fallDamage = (landingDistance - 3.0f) * landingDamageScale;\n")
CODE = ("            if (landingDistance > 3.0f) {   // HAY_FALL: a hay bale absorbs 80% of the fall\n"
        "                Block landedOn = Block::Air;\n"
        "                if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(player.position().x)),\n"
        "                                             static_cast<int>(std::floor(player.position().y - 0.05f)),\n"
        "                                             static_cast<int>(std::floor(player.position().z)), landedOn)\n"
        "                    && landedOn == Block::HayBlock) {\n"
        "                    landingDamageScale *= 0.2f;\n"
        "                }\n"
        "            }\n")


def main():
    root = None
    for c in (Path.cwd(), Path(__file__).resolve().parent):
        if (c / "src" / "main.cpp").exists():
            root = c
            break
    if root is None:
        sys.exit("src/main.cpp not found - run this from the project root.")
    path = root / "src" / "main.cpp"
    text = path.read_text(encoding="utf-8")
    if MARK in text:
        print("  src/main.cpp: already patched")
        return
    if "HAY_BALE" not in text:
        sys.exit(f"{MARK}: nothing changed. Apply apply_hay_bale.py first.")
    if text.count(ANCHOR) != 1:
        sys.exit(f"{MARK}: nothing changed. Fall damage anchor found {text.count(ANCHOR)} times "
                 "(expected 1). The file was edited? Send me main.cpp.")
    if "--dry-run" in sys.argv:
        print(f"{MARK}: dry run OK - src/main.cpp would be patched.")
        return
    backup = path.with_name("main.cpp.before_hay_fall")
    if not backup.exists():
        backup.write_text(text, encoding="utf-8")
    path.write_text(text.replace(ANCHOR, CODE + ANCHOR, 1), encoding="utf-8")
    print(f"  src/main.cpp: patched\n{MARK}: done. Rebuild: cmake --build build")


main()
