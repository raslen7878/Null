#!/usr/bin/env python3
"""apply_fix_keys.py - Y was bound to three things (Mangrove teleport, breeding test,
brown mooshroom). Keeps Y for the Mangrove teleport, moves the breeding test to '.' (PERIOD)
and the brown mooshroom to ',' (COMMA). Idempotent. Run from the project root.
Usage: python apply_fix_keys.py [--dry-run]"""
import os, shutil, sys

MARK = "KEY_FIX"
DRY = "--dry-run" in sys.argv
PATH = "src/main.cpp"
if not os.path.exists(PATH):
    PATH = "main.cpp"
if not os.path.exists(PATH):
    sys.exit("main.cpp not found - run from the project root.")

s = open(PATH, encoding="utf-8").read()
if MARK in s:
    print("already applied (KEY_FIX).")
    sys.exit(0)

edits = [
    ("        // BREEDING: Y = every adult breedable animal within 12 blocks falls in love.\n",
     "        // BREEDING: . (period) = every adult breedable animal within 12 blocks falls in love.   // KEY_FIX\n"),
    ("const bool breedKeyDown = glfwGetKey(window, GLFW_KEY_Y) == GLFW_PRESS;",
     "const bool breedKeyDown = glfwGetKey(window, GLFW_KEY_PERIOD) == GLFW_PRESS;"),
    ("const bool spawnBrownMooshroomKeyDown = glfwGetKey(window, GLFW_KEY_Y) == GLFW_PRESS;",
     "const bool spawnBrownMooshroomKeyDown = glfwGetKey(window, GLFW_KEY_COMMA) == GLFW_PRESS;   // KEY_FIX"),
]
for old, _ in edits:
    n = s.count(old)
    if n != 1:
        sys.exit("anchor found %d times (expected 1), nothing changed:\n%s" % (n, old.strip()))
for old, new in edits:
    s = s.replace(old, new)
if DRY:
    print("dry-run OK: 3 edits would be applied to", PATH)
    sys.exit(0)
bak = PATH + ".before_keyfix"
if not os.path.exists(bak):
    shutil.copy(PATH, bak)
open(PATH, "w", encoding="utf-8").write(s)
print("done. Y = Mangrove teleport, . = breeding test, , = brown mooshroom. Rebuild: cbuild")
