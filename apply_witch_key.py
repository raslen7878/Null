#!/usr/bin/env python3
"""REDSTONE_WITCH_KEY: the witch spawns with Z. Removes the frog key (Z) and the tadpole/frogspawn key (I).
The witch takes the key the frog had (read from main.cpp). The slime key (X) stays.  Run from the project root.   Options: --dry-run"""
import re, shutil, sys
from pathlib import Path

MARK = "REDSTONE_WITCH_KEY"
DRY = "--dry-run" in sys.argv

def stop(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)

p = Path("src/main.cpp")
if not p.exists():
    stop("src/main.cpp not found (run from the project root).")
t = p.read_text()
if MARK in t:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "REDSTONE_WITCH" not in t:
    stop("apply_witch.py has not been applied.")

# 1) the frog key block (whatever key it is on)
frog = re.compile(
    r"[ \t]*const bool spawnFrogKeyDown\s*=\s*glfwGetKey\(window,\s*(GLFW_KEY_\w+)\)\s*==\s*GLFW_PRESS;"
    r".*?spawnFrogKeyWasDown\s*=\s*spawnFrogKeyDown;[ \t]*\n", re.S)
m = frog.findall(t)
if len(m) != 1:
    stop(f"anchor 'frog key block' found {len(m)} times (expected 1).")
frog_key = m[0]
t = frog.sub("", t)
t = re.sub(r"[ \t]*static bool spawnFrogKeyWasDown\s*=\s*false;[ \t]*\n", "", t, count=1)

# 2) the tadpole / frogspawn key block (I), with its comment
tad = re.compile(
    r"(?:[ \t]*//[^\n]*TADPOLE:[^\n]*\n(?:[ \t]*//[^\n]*\n)*)?"
    r"[ \t]*static bool spawnTadpoleKeyWasDown\s*=\s*false;"
    r".*?spawnTadpoleKeyWasDown\s*=\s*spawnTadpoleKeyDown;[ \t]*\n", re.S)
m = tad.findall(t)
if len(m) != 1:
    stop(f"anchor 'tadpole key block (I)' found {len(m)} times (expected 1).")
t = tad.sub("", t)

# 3) the witch moves from ' to Z, and spawns in front of the player like the other previews
old = "glfwGetKey(window, GLFW_KEY_APOSTROPHE)"
if t.count(old) != 1:
    stop(f"anchor 'witch key (apostrophe)' found {t.count(old)} times (expected 1).")
t = t.replace(old, "glfwGetKey(window, " + frog_key + ")")
t = t.replace("the ' key spawns a witch ahead of the camera", f"the frog key spawns a witch ahead of the camera ({MARK})")
t = re.sub(r"Z = frog \(Shift warm, Ctrl cold\)", "frog key = witch", t)

if DRY:
    print(f"[dry-run] would remove the frog and tadpole (I) keys and move the witch to {frog_key}")
    sys.exit(0)
shutil.copy(p, p.with_name("main.cpp.before_witch_key"))
p.write_text(t)
print(f"{MARK}: done. {frog_key} = witch, X = slime (unchanged); the frog and tadpole keys are removed.")
print("Natural frogs, tadpoles and frogspawn still exist. Next: cbuild.")
