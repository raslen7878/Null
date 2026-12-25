#!/usr/bin/env python3
"""apply_lush_fixes.py  --  LUSH_FIXES

1. The azalea bush has collision, like in Minecraft: a leafy top (half a block high, full width)
   and a thin stem. You can't walk through it any more; jump onto it or around it, and you stand
   on its top. (Player.cpp; needs apply_lush_plate.py applied first.)
2. The tropical fish cap in the lush pools is a hard limit: a new group is only as big as the room
   left under 14 fish near the player (before, a second group could push the count past 14).

    python3 apply_lush_fixes.py [project_root]
Originals are kept as <file>.before_lush_fixes.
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


MARK = "LUSH_FIXES"
player_cpp = Patcher("Player.cpp")
if done_marker(player_cpp, MARK):
    print("The lush fixes are already applied. Nothing to do.")
    sys.exit(0)
if player_cpp.ok() and "LUSH_PLATE" not in player_cpp.text:
    print("Run apply_lush_plate.py first (Player.cpp has no big dripleaf plate yet).")
    sys.exit(1)
main_cpp = Patcher("main.cpp")
if main_cpp.ok() and "LUSH_EXTRAS: tropical fish" not in main_cpp.text:
    print("Run apply_lush_extras.py first (main.cpp has no lush fish spawn yet).")
    sys.exit(1)

# 1. azalea collision: two boxes, the same kind of box the plate and the doors already use
player_cpp.regex(
    r"(int boardBoxesAt\(const World& world, int x, int y, int z, SolidBox\* boxes\) \{\n(?:.*?\n)*?)"
    r"(    if \(!isShapedBlock\(block\)\) return 0;\n)",
    lambda m: m.group(1)
    + "    if (block == Block::Azalea || block == Block::FloweringAzalea) {   // LUSH_FIXES: leafy top + stem\n"
      "        boxes[0] = {static_cast<float>(x), static_cast<float>(x + 1),\n"
      "                    static_cast<float>(y) + 0.5f, static_cast<float>(y + 1),\n"
      "                    static_cast<float>(z), static_cast<float>(z + 1)};\n"
      "        boxes[1] = {static_cast<float>(x) + 0.375f, static_cast<float>(x) + 0.625f,\n"
      "                    static_cast<float>(y), static_cast<float>(y) + 0.5f,\n"
      "                    static_cast<float>(z) + 0.375f, static_cast<float>(z) + 0.625f};\n"
      "        return 2;\n"
      "    }\n"
    + m.group(2),
    "boardBoxesAt()")

# 2. a hard fish cap
main_cpp.regex(r"(            if \(nearbyFish < 14\) \{\n)",
               r"\g<1>                const int groupLimit = std::min(8, 14 - nearbyFish);   // LUSH_FIXES: a hard cap\n",
               "the nearbyFish test")
main_cpp.regex(r"for \(int member = 0; member < 24 && spawned < 8; \+\+member\) \{",
               "for (int member = 0; member < 24 && spawned < groupLimit; ++member) {",
               "the lush fish group loop")

finish(".before_lush_fixes")
print("Rebuild. Azaleas now block you; jump onto one to stand on it.")
