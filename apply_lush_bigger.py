#!/usr/bin/env python3
"""apply_lush_bigger.py  --  LUSH_BIGGER

Makes the lush caves bigger:
  * the wide lush zones are larger (scale 150 -> 230) and start earlier (threshold 0.28 -> 0.13),
  * EVERY chamber that is not a dripstone chamber becomes lush (before: about 6 in 10 of them),
  * lush chambers are looked for further out (reach 70 -> 110),
  * moss covers more of the walls, floors and ceilings.
It is a NEW generator version (highest + 1): worlds made before keep their old, smaller lush
caves, so no chunk borders break. Make a new world to see it. All numbers are in one place,
LushCave::tuning() in World.cpp, if you want it bigger or smaller.

Run after apply_lush_caves.py (and apply_lush_teleport.py if you use it):
    python3 apply_lush_bigger.py [project_root]
Originals are kept as <file>.before_lush_bigger.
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


MARK = "LUSH_BIGGER"
world_cpp = Patcher("World.cpp")
if done_marker(world_cpp, MARK):
    print("Bigger lush caves are already applied. Nothing to do.")
    sys.exit(0)
world_save = Patcher("WorldSave.hpp")
if world_cpp.ok() and "LushCave::ChamberKeepByte" not in world_cpp.text:
    world_cpp.fail("the lush cave code is missing (run apply_lush_caves.py first)")

TUNING = """constexpr int MaxFree = 6;                // how many free cells above/below a cell we look at

// LUSH_BIGGER: the numbers that decide how big the lush caves are. Newer worlds use the big
// set, older worlds keep the small one so their chunks still match. Change the big set to taste:
//   zoneScale      bigger = wider lush zones          zoneThreshold  lower = zones start earlier
//   zoneRamp       bigger = softer zone edges         chamberKeepByte 256 = every chamber, 0 = none
//   reach          how far a chamber's lush area can matter   mossBase/mossSlope: lower = more moss
struct Tuning {
    float zoneScale;
    float zoneThreshold;
    float zoneRamp;
    std::uint32_t chamberKeepByte;
    int reach;
    float mossBase;
    float mossSlope;
};
inline Tuning tuning(std::uint32_t generatorVersion) {
    if (generatorVersion >= WorldSave::BigLushCavesGeneratorVersion) {
        return {230.0f, 0.13f, 0.18f, 256U, 110, 0.30f, 0.80f};
    }
    return {ZoneScale, ZoneThreshold, ZoneRamp, ChamberKeepByte, Reach, 0.45f, 0.65f};
}
"""
world_cpp.regex(r"constexpr int MaxFree = 6;[^\n]*\n", lambda m: TUNING, "the LushCave constants")
world_cpp.regex(r"const int reach = LushCave::Reach;",
                "const int reach = LushCave::tuning(generatorVersion).reach;", "the chamber reach")
world_cpp.regex(r">= LushCave::ChamberKeepByte",
                ">= LushCave::tuning(generatorVersion).chamberKeepByte",
                "the chamber keep test (collectLushChambers and the teleport helper)", expect=None)
world_cpp.regex(r"(    const DripstoneChambers chambers = collectLushChambers\(seed, minX, minZ, generatorVersion\);\n)",
                r"\g<1>    const LushCave::Tuning lush = LushCave::tuning(generatorVersion);   // LUSH_BIGGER\n",
                "the collectLushChambers call in carveLushCaves()")
for old, new in (("LushCave::ZoneScale", "lush.zoneScale"), ("LushCave::ZoneThreshold", "lush.zoneThreshold"),
                 ("LushCave::ZoneRamp", "lush.zoneRamp")):
    world_cpp.regex(re.escape(old), new, f"{old} in carveLushCaves()", expect=None)
world_cpp.regex(r"const bool mossy = patch > 0\.45f - 0\.65f \* cellZone;",
                "const bool mossy = patch > lush.mossBase - lush.mossSlope * cellZone;",
                "the moss coverage test")

if world_save.ok():
    numbers = [int(n) for n in re.findall(r"static constexpr std::uint32_t \w+ = (\d+);", world_save.text)]
    new_version = max(numbers) + 1 if numbers else 62
    world_save.regex(r"([ \t]*)(static constexpr std::uint32_t )GeneratorVersion\s*=\s*\w+;",
                     lambda m: f"{m.group(1)}{m.group(2)}BigLushCavesGeneratorVersion = {new_version}; // LUSH_BIGGER\n"
                               f"{m.group(1)}{m.group(2)}GeneratorVersion = BigLushCavesGeneratorVersion;",
                     "the GeneratorVersion constant")

finish(".before_lush_bigger")
print("Make a NEW world to see the bigger lush caves (F9 finds them if you applied the teleport).")
