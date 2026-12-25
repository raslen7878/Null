#!/usr/bin/env python3
"""apply_lush_axolotls.py  --  LUSH_AXOLOTLS

Your natural axolotl spawn (main.cpp) only looked for clay pools within 3 blocks of the SURFACE and
only accepted pools with 2 blocks of water above the clay. The lush cave pools are underground and
1 block deep, so no axolotl could ever spawn in them. This patch changes only the findClayPool
lambda:
  * surface pools: as before (clay with 2 water blocks above, within 3 blocks of the surface),
  * underground pools: clay with 1 water block above, from 24 blocks below to 16 above the player.
Nothing else changes (timer, count limit, group size, variants, hunting, the Axolotl classes).
PassiveMobSpawnRules.hpp is not involved: it only lists the land animals of each biome.

    python3 apply_lush_axolotls.py [project_root]
Original is kept as main.cpp.before_lush_axolotls.
"""
import math
import os
import re
import shutil
import sys

ROOT = "."
for _arg in sys.argv[1:]:
    ROOT = _arg
SKIP_DIRS = {".git", "build", "cmake-build-debug", "cmake-build-release", "worlds",
             "node_modules", "__pycache__", ".venv", "venv"}
ERRORS = []
WARNINGS = []
PATCHERS = {}


PREFER = {"generate_atlas.py": "assets/textures"}   # the main atlas script (end/ and nether/ have their own)


def find(name):
    hits = []
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs
                   if d not in SKIP_DIRS and not d.startswith("build") and not d.startswith("cmake-build")]
        if name in files:
            hits.append(os.path.join(folder, name))
    if len(hits) > 1 and name in PREFER:
        preferred = [h for h in hits if PREFER[name] in h.replace("\\", "/")]
        if len(preferred) == 1:
            hits = preferred
    if len(hits) != 1:
        ERRORS.append(f"{name}: expected exactly one file under {ROOT}, found {len(hits)} {hits}")
        return None
    return hits[0]


class Patcher:
    def __init__(self, name):
        self.name = name
        self.path = find(name)
        self.text = ""
        self.crlf = False
        self.original = ""
        if self.path:
            raw = open(self.path, encoding="utf-8", newline="").read()
            self.crlf = "\r\n" in raw
            self.text = raw.replace("\r\n", "\n")
            self.original = self.text
        PATCHERS[name] = self

    def ok(self):
        return self.path is not None

    def fail(self, message):
        ERRORS.append(f"{self.name}: {message}")

    def warn(self, message):
        WARNINGS.append(f"{self.name}: {message}")

    def regex(self, pattern, replacement, what, flags=0, expect=1, optional=False):
        """Replace `pattern` (a regex). expect=None means 'at least one'."""
        if not self.ok():
            return 0
        new_text, count = re.subn(pattern, replacement, self.text, flags=flags)
        good = count >= 1 if expect is None else count == expect
        if not good:
            (self.warn if optional else self.fail)(
                f"could not find {what} (matched {count}, wanted {expect if expect is not None else '>=1'})")
            return 0
        self.text = new_text
        return count

    def append_enum(self, header_re, entries, what):
        """Append `entries` (list of (name, comment)) to an enum; returns the old enumerator names."""
        if not self.ok():
            return None
        m = re.search(r"(" + header_re + r"[^{;]*\{)(.*?)(\n[ \t]*\};)", self.text, re.S)
        if not m:
            self.fail(f"could not find the {what} enum")
            return None
        lines = m.group(2).split("\n")
        last = None
        for i in range(len(lines) - 1, -1, -1):
            if lines[i].split("//")[0].strip():
                last = i
                break
        if last is None:
            self.fail(f"the {what} enum looks empty")
            return None
        code, sep, comment = lines[last].partition("//")
        if not code.rstrip().endswith(","):
            lines[last] = code.rstrip() + "," + (("   //" + comment) if sep else "")
        names = [n.split("=")[0].strip()
                 for n in "\n".join(l.split("//")[0] for l in lines).replace("\n", " ").split(",")
                 if n.strip()]
        rendered = []
        for index, (name, comment_text) in enumerate(entries):
            comma = "," if index < len(entries) - 1 else ""
            note = f"   // {comment_text}" if comment_text else ""
            rendered.append(f"    {name}{comma}{note}")
        body = "\n".join(lines) + "\n" + "\n".join(rendered)
        self.text = self.text[:m.start(2)] + body + self.text[m.end(2):]
        return names


def done_marker(patcher, marker):
    return patcher.ok() and marker in patcher.text


def finish(marker_note):
    if WARNINGS:
        print("Warnings (optional parts that were skipped):")
        for line in WARNINGS:
            print("  -", line)
    if ERRORS:
        print("\nERRORS - nothing was written:")
        for line in ERRORS:
            print("  -", line)
        print("\nSend me the text around the place named above (or the whole file) and I will adapt the patch.")
        sys.exit(1)
    changed = 0
    for patcher in PATCHERS.values():
        if patcher.ok() and patcher.text != patcher.original:
            shutil.copyfile(patcher.path, patcher.path + marker_note)
            text = patcher.text.replace("\n", "\r\n") if patcher.crlf else patcher.text
            with open(patcher.path, "w", encoding="utf-8", newline="") as handle:
                handle.write(text)
            print("patched", patcher.path)
            changed += 1
    print(f"\n{changed} file(s) patched (originals saved as *{marker_note}).")


def function_open(signature_regex):
    """Regex for the start of a function body: the signature up to and including its '{\\n'."""
    return r"(" + signature_regex + r"\s*\{\n)"


MARK = "LUSH_AXOLOTLS"
main_cpp = Patcher("main.cpp")
if done_marker(main_cpp, MARK):
    print("The lush axolotl spawn is already applied. Nothing to do.")
    sys.exit(0)

NEW_BODY = """                    if (!world.isChunkLoadedAt(x, z)) return false;
                    const int surface = world.terrainHeightAt(x, z);
                    // LUSH_AXOLOTLS: look around the surface AND around the player's height, so the
                    // pools of the lush caves (deep underground, 1 block of water) are found too.
                    const int playerY = static_cast<int>(std::floor(axolotlPlayer.y));
                    const int top = std::max(surface + 3, playerY + 16);
                    const int bottom = std::max(1, std::min(surface - 3, playerY - 24));
                    for (int y = top; y >= bottom; --y) {
                        Block ground = Block::Air;
                        Block water1 = Block::Air;
                        Block water2 = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, y, z, ground) || ground != Block::Clay
                            || !world.tryGetBlockAtWorld(x, y + 1, z, water1) || !isWaterBlock(water1)) {
                            continue;
                        }
                        // Near the surface a pool needs 2 blocks of water (as before); underground
                        // (a lush cave pool) 1 is enough.
                        const bool nearSurface = y >= surface - 3;
                        if (nearSurface && !(world.tryGetBlockAtWorld(x, y + 2, z, water2)
                                             && isWaterBlock(water2))) {
                            continue;
                        }
                        poolY = y + 1;
                        return true;
                    }
                    return false;
"""
main_cpp.regex(r"(const auto findClayPool = \[&\]\(int x, int z, int& poolY\) \{\n)(.*?\n)([ \t]*\};\n)",
               lambda m: m.group(1) + NEW_BODY + m.group(3),
               "the findClayPool lambda in main.cpp", flags=re.S)

finish(".before_lush_axolotls")
print("Rebuild. In a lush cave with a clay pool, axolotls now appear within 14-36 blocks of you "
      "(a new one every 22-34 s, up to 6).")
