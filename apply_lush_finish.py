#!/usr/bin/env python3
"""apply_lush_finish.py  --  LUSH_FINISH

1. Deeper pools: the water pools of the lush caves are 1-3 blocks deep (deeper in the middle of a
   big pool) with a clay floor, instead of always 1 block. New generator version (highest + 1):
   worlds made before keep their shallow pools.
2. Axolotl groups of 4-6 like Minecraft (before 1-3), the natural cap goes from 6 to 12 and a
   group retries a few times, so a small pool still gets its whole group.
3. The F3 screen shows "Cave: Lush Caves" when moss, vines, roots and the like are all around you.

Run after apply_lush_caves.py (the axolotl part needs your axolotl spawn code in main.cpp):
    python3 apply_lush_finish.py [project_root]
Originals are kept as <file>.before_lush_finish.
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


MARK = "LUSH_FINISH"
world_cpp = Patcher("World.cpp")
if done_marker(world_cpp, MARK):
    print("The lush finish is already applied. Nothing to do.")
    sys.exit(0)
world_save = Patcher("WorldSave.hpp")
main_cpp = Patcher("main.cpp")
if world_cpp.ok() and "void carveLushCaves(" not in world_cpp.text:
    world_cpp.fail("the lush cave code is missing (run apply_lush_caves.py first)")

# ------------------------------------------------------------------ 1. deeper pools
OLD_POOL = (
    r"([ \t]*)const bool deep = poolNoise > 0\.42f && inside && y - 1 > CaveFloor\n"
    r"[ \t]*&& lushReplaceable\(chunk\.get\(localX, y - 1, localZ\)\)\n"
    r"[ \t]*&& chunk\.get\(localX - 1, y, localZ\) != Block::Air\n"
    r"[ \t]*&& chunk\.get\(localX \+ 1, y, localZ\) != Block::Air\n"
    r"[ \t]*&& chunk\.get\(localX, y, localZ - 1\) != Block::Air\n"
    r"[ \t]*&& chunk\.get\(localX, y, localZ \+ 1\) != Block::Air;\n"
    r"[ \t]*if \(deep\) \{\n"
    r"[ \t]*chunk\.set\(localX, y, localZ, Block::Water\);\n"
    r"[ \t]*chunk\.set\(localX, y - 1, localZ, Block::Clay\);\n")


def deeper_pool(m):
    i = m.group(1)
    return (
        f"{i}// LUSH_FINISH: in newer worlds a pool is up to 3 blocks deep, deepest in its middle.\n"
        f"{i}const int wanted = generatorVersion >= WorldSave::LushFinishGeneratorVersion\n"
        f"{i}    ? std::clamp(1 + static_cast<int>((poolNoise - 0.42f) / 0.05f), 1, 3) : 1;\n"
        f"{i}int depth = 0;\n"
        f"{i}if (poolNoise > 0.42f && inside) {{\n"
        f"{i}    // Every level needs rock under it (the next level or the clay) and walls around it.\n"
        f"{i}    for (int level = 0; level < wanted; ++level) {{\n"
        f"{i}        const int levelY = y - level;\n"
        f"{i}        if (levelY - 1 <= CaveFloor\n"
        f"{i}            || !lushReplaceable(chunk.get(localX, levelY - 1, localZ))\n"
        f"{i}            || chunk.get(localX - 1, levelY, localZ) == Block::Air\n"
        f"{i}            || chunk.get(localX + 1, levelY, localZ) == Block::Air\n"
        f"{i}            || chunk.get(localX, levelY, localZ - 1) == Block::Air\n"
        f"{i}            || chunk.get(localX, levelY, localZ + 1) == Block::Air) {{\n"
        f"{i}            break;\n"
        f"{i}        }}\n"
        f"{i}        depth = level + 1;\n"
        f"{i}    }}\n"
        f"{i}}}\n"
        f"{i}const bool deep = depth >= 1;\n"
        f"{i}if (deep) {{\n"
        f"{i}    for (int level = 0; level < depth; ++level) {{\n"
        f"{i}        chunk.set(localX, y - level, localZ, Block::Water);\n"
        f"{i}    }}\n"
        f"{i}    chunk.set(localX, y - depth, localZ, Block::Clay);\n")


world_cpp.regex(OLD_POOL, deeper_pool, "the pool code in carveLushCaves()")

if world_save.ok():
    numbers = [int(n) for n in re.findall(r"static constexpr std::uint32_t \w+ = (\d+);", world_save.text)]
    new_version = max(numbers) + 1 if numbers else 67
    world_save.regex(r"([ \t]*)(static constexpr std::uint32_t )GeneratorVersion\s*=\s*\w+;",
                     lambda m: f"{m.group(1)}{m.group(2)}LushFinishGeneratorVersion = {new_version}; // LUSH_FINISH\n"
                               f"{m.group(1)}{m.group(2)}GeneratorVersion = LushFinishGeneratorVersion;",
                     "the GeneratorVersion constant")

# ------------------------------------------------------------------ 2. axolotl groups
main_cpp.regex(r"constexpr int MaximumNaturalAxolotls = 6;",
               "constexpr int MaximumNaturalAxolotls = 12;   // LUSH_FINISH: room for groups of 4-6",
               "MaximumNaturalAxolotls")
main_cpp.regex(r"axolotlGroupSize\(1, 3\);", "axolotlGroupSize(4, 6);   // LUSH_FINISH: like Minecraft",
               "the axolotl group size")
main_cpp.regex(r"([ \t]*)for \(int member = 0; member < groupSize; \+\+member\) \{\n(?=[^\n]*\n[^\n]*axolotlOffset)",
               lambda m: f"{m.group(1)}int spawnedInGroup = 0;   // LUSH_FINISH: retry, so a small pool still gets its group\n"
                         f"{m.group(1)}for (int member = 0; member < groupSize * 4; ++member) {{\n",
               "the axolotl group loop")
main_cpp.regex(r"(std::bernoulli_distribution\(0\.05\)\(naturalMobSpawnRandom\)\)\);\n)([ \t]*)\+\+axolotlCount;\n",
               lambda m: m.group(1) + m.group(2) + "++axolotlCount;\n"
                         + m.group(2) + "if (++spawnedInGroup >= groupSize) break;\n",
               "the axolotl spawn")

# ------------------------------------------------------------------ 3. F3 line
F3 = """                // LUSH_FINISH: say so when the player is inside a lush cave (moss, vines, roots ... all around).
                {
                    const Vec3 here = player.position();
                    const int hereX = static_cast<int>(std::floor(here.x));
                    const int hereY = static_cast<int>(std::floor(here.y)) + 1;
                    const int hereZ = static_cast<int>(std::floor(here.z));
                    int lushBlocks = 0;
                    for (int dy = -3; dy <= 4; ++dy) {
                        for (int dz = -5; dz <= 5; ++dz) {
                            for (int dx = -5; dx <= 5; ++dx) {
                                Block nearby = Block::Air;
                                if (!world.tryGetBlockAtWorld(hereX + dx, hereY + dy, hereZ + dz, nearby)) continue;
                                if (nearby == Block::MossBlock || nearby == Block::MossCarpet
                                    || nearby == Block::RootedDirt || nearby == Block::HangingRoots
                                    || nearby == Block::SporeBlossom
                                    || (nearby >= Block::CaveVines && nearby <= Block::CaveVinesPlantLit)) {
                                    ++lushBlocks;
                                }
                            }
                        }
                    }
                    if (lushBlocks >= 12) debugLeft.push_back("Cave: Lush Caves");
                }
"""
main_cpp.regex(r"([ \t]*)(debugLeft\.push_back\(DebugOverlay::format\(\s*\"Seed: %llu\")",
               lambda m: F3 + m.group(1) + m.group(2), "the Seed line of the F3 screen")

finish(".before_lush_finish")
print("Rebuild. Deeper pools and the full axolotl groups need a NEW world; the F3 line works everywhere.")
