#!/usr/bin/env python3
"""Bone meal on a cocoa pod: it ripens one stage. Run from the project root, after apply_cocoa.py."""
import pathlib
import re
import shutil
import sys

MARK = "COCOA_BONEMEAL"
PATH = pathlib.Path("src/BlockInteraction.cpp")
CHUNK = pathlib.Path("src/Chunk.hpp")

BRANCH = """        if (isCocoaBlock(hit.blockType)) { // COCOA_BONEMEAL: ripens a pod by one stage
            const int podStage = cocoaStage(hit.blockType);
            if (podStage >= 2)
                return false;
            if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,
                                       cocoaBlock(podStage + 1, cocoaFacing(hit.blockType))))
                return false;
            return inventory.remove(toolSlot, 1);
        }
"""


def main():
    for path in (PATH, CHUNK):
        if not path.is_file():
            sys.exit(f"Missing {path}: run this from the project root.")
    if "CocoaState0" not in CHUNK.read_text(encoding="utf-8"):
        sys.exit("Run apply_cocoa.py first (the cocoa blocks are missing from Chunk.hpp).")
    raw = PATH.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    if MARK in text:
        print("Already applied, nothing to do.")
        return
    pattern = r"[ \t]*if \(isBambooBlock\(hit\.blockType\)\) \{ // BAMBOO_FIX: bone meal makes bamboo grow"
    text, n = re.subn(pattern, lambda m: BRANCH + m.group(0), text)
    if n != 1:
        sys.exit(f"Cannot find the bamboo bone meal branch in {PATH} ({n} matches). Nothing was changed.")
    shutil.copy2(PATH, str(PATH) + ".bak_cocoa_bonemeal")
    PATH.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("patched", PATH)


if __name__ == "__main__":
    main()
