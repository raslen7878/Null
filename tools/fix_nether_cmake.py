#!/usr/bin/env python3
"""Fixes the mini_nether link errors (undefined reference to EntityRegistry,
NetherMobRenderer, NetherEntityManager, TextureCache ...).

mini_nether is built from a hand-written source list in the root CMakeLists.txt
that never got the nether/entities/*.cpp files. This adds them with a glob
(like mini_voxel already does for src/entities).

Usage (from the project root):
    python3 tools/fix_nether_cmake.py
Backup: CMakeLists.txt.before_nether_entities
"""

import sys
from pathlib import Path

ANCHOR = "    add_dependencies(mini_nether nether_texture_atlas)\n"
ADDITION = (
    "    file(GLOB_RECURSE NETHER_ENTITY_SOURCES CONFIGURE_DEPENDS\n"
    "         \"${CMAKE_SOURCE_DIR}/nether/entities/*.cpp\")\n"
    "    target_sources(mini_nether PRIVATE ${NETHER_ENTITY_SOURCES})\n"
)


def main():
    here = Path(__file__).resolve().parent
    root = next((c for c in (Path.cwd(), here, here.parent)
                 if (c / "CMakeLists.txt").exists() and (c / "nether").is_dir()), None)
    if root is None:
        sys.exit("ERROR: run this from the project root (where CMakeLists.txt is).")

    path = root / "CMakeLists.txt"
    text = path.read_text(encoding="utf-8")
    if "NETHER_ENTITY_SOURCES" in text:
        print("skip  CMakeLists.txt (already patched)")
        return
    if text.count(ANCHOR) != 1:
        sys.exit("NOTHING WRITTEN: could not find the "
                 "'add_dependencies(mini_nether nether_texture_atlas)' line "
                 f"exactly once (found {text.count(ANCHOR)}). Send me this output.")
    if not list((root / "nether" / "entities").glob("*.cpp")):
        sys.exit("NOTHING WRITTEN: no .cpp files in nether/entities/.")

    backup = path.with_name("CMakeLists.txt.before_nether_entities")
    if not backup.exists():
        backup.write_bytes(path.read_bytes())
    path.write_text(text.replace(ANCHOR, ADDITION + ANCHOR), encoding="utf-8")
    print("patched CMakeLists.txt")
    print("Now rebuild:  ninja -C build -k 0")


if __name__ == "__main__":
    main()
