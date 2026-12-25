#!/usr/bin/env python3
"""apply_lush_sinkholes.py  --  LUSH_SINKHOLES

Bigger sinkholes (the small round entrances of ordinary caves): the hole is 1.7x wider (about
8-12 blocks across at the surface instead of 5-7). The tree / plant keep-out zone grows with it and
looks further for neighbouring sinkholes, so no tree is left floating at the rim.
New generator version (highest + 1): worlds made before keep their small sinkholes.

    python3 apply_lush_sinkholes.py [project_root]
Originals are kept as <file>.before_lush_sinkholes.  Make a NEW world to see it.
Tune the size with SinkholeBigScale in World.cpp (1.7 now).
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


MARK = "LUSH_SINKHOLES"
world_cpp = Patcher("World.cpp")
if done_marker(world_cpp, MARK):
    print("Bigger sinkholes are already applied. Nothing to do.")
    sys.exit(0)
world_save = Patcher("WorldSave.hpp")

SCOPE = """// LUSH_SINKHOLES: how big a sinkhole is depends on the generator version, and sinkholeInRegion(),
// nearSinkhole() (trees and plants keep out of a sinkhole) and carveSinkholes() must agree. The
// version of the chunk that is being generated on this thread is kept here (set at the top of
// World::generateChunkData), so none of the many callers needs a new parameter.
constexpr float SinkholeBigScale = 1.7f;
thread_local std::uint32_t sinkholeGeneratorVersion = 0;

struct SinkholeVersionScope {
    std::uint32_t previous;
    explicit SinkholeVersionScope(std::uint32_t version) : previous(sinkholeGeneratorVersion) {
        sinkholeGeneratorVersion = version;
    }
    ~SinkholeVersionScope() { sinkholeGeneratorVersion = previous; }
    SinkholeVersionScope(const SinkholeVersionScope&) = delete;
    SinkholeVersionScope& operator=(const SinkholeVersionScope&) = delete;
};

inline bool bigSinkholes() {
    return sinkholeGeneratorVersion >= WorldSave::BigSinkholeGeneratorVersion;
}

"""
world_cpp.regex(r"^(Sinkhole sinkholeInRegion\()", lambda m: SCOPE + m.group(1),
                "sinkholeInRegion()", flags=re.M)
world_cpp.regex(r"(    sinkhole\.radius = 2\.4f \+ static_cast<float>\(\(h >> 20U\) & 7U\) \* 0\.18f;\n)",
                lambda m: m.group(1) + "    if (bigSinkholes()) sinkhole.radius *= SinkholeBigScale;   // LUSH_SINKHOLES\n",
                "the sinkhole radius line")


def rewrite_function(patcher, signature_regex, header_line, replacements, what):
    """Edit only inside one function: replacements = [(old, new)], each must occur at least once."""
    if not patcher.ok():
        return
    m = re.search(r"(" + signature_regex + r"\{\n)(.*?\n\}\n)", patcher.text, re.S)
    if not m:
        patcher.fail(f"could not find {what}")
        return
    body = m.group(2)
    for old, new in replacements:
        if old not in body:
            patcher.fail(f"in {what}: could not find '{old}'")
            return
        body = body.replace(old, new)
    patcher.text = patcher.text[:m.start()] + m.group(1) + header_line + body + patcher.text[m.end():]


rewrite_function(
    world_cpp, r"bool nearSinkhole\(std::uint64_t seed, int worldX, int worldZ, float padding\) ",
    "    const int look = bigSinkholes() ? 12 : 6;   // LUSH_SINKHOLES: look further for big ones\n",
    [("worldZ - 6", "worldZ - look"), ("worldZ + 6", "worldZ + look"),
     ("worldX - 6", "worldX - look"), ("worldX + 6", "worldX + look")], "nearSinkhole()")
rewrite_function(
    world_cpp, r"void carveSinkholes\(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\s*std::uint32_t generatorVersion\) ",
    "    const int window = bigSinkholes() ? 7 : 5;   // LUSH_SINKHOLES: how far from its middle a sinkhole is carved\n",
    [("floorDiv(minZ - 6, SinkholeRegion)", "floorDiv(minZ - window - 1, SinkholeRegion)"),
     ("floorDiv(minZ + ChunkSize + 5, SinkholeRegion)", "floorDiv(minZ + ChunkSize + window, SinkholeRegion)"),
     ("floorDiv(minX - 6, SinkholeRegion)", "floorDiv(minX - window - 1, SinkholeRegion)"),
     ("floorDiv(minX + ChunkSize + 5, SinkholeRegion)", "floorDiv(minX + ChunkSize + window, SinkholeRegion)"),
     ("worldZ = sinkhole.z - 5; worldZ <= sinkhole.z + 5;", "worldZ = sinkhole.z - window; worldZ <= sinkhole.z + window;"),
     ("worldX = sinkhole.x - 5; worldX <= sinkhole.x + 5;", "worldX = sinkhole.x - window; worldX <= sinkhole.x + window;")],
    "carveSinkholes()")
world_cpp.regex(r"(void World::generateChunkData\(Chunk& chunk, std::uint64_t seed,\s*std::uint32_t generatorVersion\) \{\n)",
                lambda m: m.group(1) + "    const SinkholeVersionScope sinkholeScope(generatorVersion);   // LUSH_SINKHOLES\n",
                "World::generateChunkData()")

if world_save.ok():
    numbers = [int(n) for n in re.findall(r"static constexpr std::uint32_t \w+ = (\d+);", world_save.text)]
    new_version = max(numbers) + 1 if numbers else 64
    world_save.regex(r"([ \t]*)(static constexpr std::uint32_t )GeneratorVersion\s*=\s*\w+;",
                     lambda m: f"{m.group(1)}{m.group(2)}BigSinkholeGeneratorVersion = {new_version}; // LUSH_SINKHOLES\n"
                               f"{m.group(1)}{m.group(2)}GeneratorVersion = BigSinkholeGeneratorVersion;",
                     "the GeneratorVersion constant")

finish(".before_lush_sinkholes")
print("Make a NEW world to see the bigger sinkholes.")
