#!/usr/bin/env python3
"""apply_lush_glow_eat.py  --  LUSH_GLOW_EAT

Glow berries become food: 2 hunger points and 0.4 saturation (like sweet berries), eaten by holding
the use button like your other foods. Right-click rules, like Minecraft:
  * pointing at the underside of a block -> plant a cave vine (no eating),
  * pointing at a lit cave vine          -> pick its berries (no eating),
  * anywhere else                        -> eat them (if the hunger bar is not full).
Needs apply_lush_caves_phase2.py applied first.

    python3 apply_lush_glow_eat.py [project_root]
Originals are kept as <file>.before_lush_glow_eat.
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


MARK = "LUSH_GLOW_EAT"
survival_cpp = Patcher("SurvivalStats.cpp")
if done_marker(survival_cpp, MARK):
    print("Eating glow berries is already applied. Nothing to do.")
    sys.exit(0)
inventory_hpp = Patcher("Inventory.hpp")
if inventory_hpp.ok() and "GlowBerries" not in inventory_hpp.text:
    print("Run apply_lush_caves_phase2.py first (the glow berries item does not exist yet).")
    sys.exit(1)
main_cpp = Patcher("main.cpp")

survival_cpp.regex(r"(    case CraftItem::SweetBerries: return 0\.4f;\n)",
                   r"\g<1>    case CraftItem::GlowBerries: return 0.4f;   // LUSH_GLOW_EAT\n",
                   "the SweetBerries saturation line")
survival_cpp.regex(r"(    case CraftItem::SweetBerries: return 2;\n)",
                   r"\g<1>    case CraftItem::GlowBerries: return 2;   // LUSH_GLOW_EAT\n",
                   "the SweetBerries nutrition line")

main_cpp.regex(
    r"([ \t]*)const bool foodInHand = !plantingRootCrop && !harvestingSweetBerries && held\.isCraftItem\(\)\n"
    r"([ \t]*)&& foodNutrition\(held\.craftItem\) > 0;",
    lambda m: (m.group(1) + "// LUSH_GLOW_EAT: glow berries plant a cave vine on the underside of a block and are picked\n"
               + m.group(1) + "// off a lit vine; they are only eaten when neither is meant.\n"
               + m.group(1) + "const bool glowBerryAction = hasTarget\n"
               + m.group(1) + "    && ((held.isCraftItem() && held.craftItem == CraftItem::GlowBerries\n"
               + m.group(1) + "         && target.face == BlockFace::Bottom\n"
               + m.group(1) + "         && !isPlantBlock(target.blockType) && !isThinGroundCover(target.blockType))\n"
               + m.group(1) + "        || target.blockType == Block::CaveVinesLit\n"
               + m.group(1) + "        || target.blockType == Block::CaveVinesPlantLit);\n"
               + m.group(1) + "const bool foodInHand = !plantingRootCrop && !harvestingSweetBerries\n"
               + m.group(1) + "    && !glowBerryAction && held.isCraftItem()\n"
               + m.group(2) + "&& foodNutrition(held.craftItem) > 0;"),
    "the foodInHand test in main.cpp")

finish(".before_lush_glow_eat")
print("Rebuild and hold the use button with glow berries in hand (hunger bar not full) to eat them.")
