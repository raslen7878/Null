#!/usr/bin/env python3
"""
fix_explosion_build.py - fixes "undefined reference to createExplosion".

Run from the project root (the folder that contains src/):

    python3 fix_explosion_build.py

Why: CMakeLists.txt lists the top-level src/*.cpp files by hand, so the new
src/Explosion.cpp was never compiled. Everything under src/entities is collected
automatically, so this moves the file to src/entities/core/Explosion.cpp.
Nothing else changes (the #include lines still work). The creeper revert
list (.creeper_backup/created.txt) is updated, so `apply_creeper.py --revert`
still removes the file.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(".")
OLD = ROOT / "src" / "Explosion.cpp"
NEW = ROOT / "src" / "entities" / "core" / "Explosion.cpp"
MANIFEST = ROOT / ".creeper_backup" / "created.txt"


def main():
    if NEW.exists() and not OLD.exists():
        print("Already fixed: src/entities/core/Explosion.cpp is in place.")
        return 0
    if not OLD.exists():
        print("src/Explosion.cpp not found - run this from the project root, "
              "after apply_creeper.py.")
        return 1
    if NEW.exists():
        print("Both src/Explosion.cpp and src/entities/core/Explosion.cpp exist - "
              "nothing changed. Delete the one you do not want.")
        return 1
    NEW.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(OLD), str(NEW))
    print(f"moved     {OLD} -> {NEW}")
    if MANIFEST.exists():
        text = MANIFEST.read_text(encoding="utf-8")
        fixed = text.replace(str(OLD), str(NEW))
        if fixed != text:
            MANIFEST.write_text(fixed, encoding="utf-8")
            print(f"updated   {MANIFEST}")
    print("\nDone. Rebuild (the glob is re-checked by cmake on every build).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
