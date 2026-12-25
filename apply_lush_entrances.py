#!/usr/bin/env python3
"""apply_lush_entrances.py  --  LUSH_ENTRANCES

1. Bigger cave entrances: the hole at the surface of every big cave (lush, dripstone, ...) gets a
   wide funnel-shaped mouth (about twice as wide, 3x the area) that narrows into the tunnel.
2. Lush entrances look lush: the tunnel down to a lush chamber is covered in moss, carpet, grass,
   azaleas and hanging vines, and the ground around its mouth is a ring of moss with a few small
   azalea trees (the first place azalea leaves are generated).
New generator version (highest + 1): worlds made before keep their old entrances.
Not changed: the small round sinkholes (a separate entrance type, see the note after the run).

Run after apply_lush_caves.py (any other lush patch order is fine):
    python3 apply_lush_entrances.py [project_root]
Originals are kept as <file>.before_lush_entrances.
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


MARK = "LUSH_ENTRANCES"
ENTRANCE_CODE = r'''// ----- lush cave entrances (LUSH_ENTRANCES) -----------------------------------------------
//
// The tunnel from the surface down to a lush chamber looks lush as well: moss, carpet, grass,
// azaleas and hanging vines inside it, and at the surface a ring of moss around the mouth with
// a few small azalea trees. Everything is a function of (seed, position), so neighbouring
// chunks agree.
namespace LushEntrance {
constexpr float Rim = 3.0f;   // blocks around the tunnel that still get a little moss
}

struct LushEntranceStep {
    float x;
    float y;
    float z;
    float radius;
};

// Where the tunnel of `cave` is at t (0 = at the surface, 1 = at the chamber) and how wide it
// is there. KEEP IN STEP with carveGrandEntrance.
LushEntranceStep lushEntranceStep(std::uint64_t seed, const GrandCave& cave, float t,
                                  std::uint32_t generatorVersion) {
    const float spanX = cave.ex - cave.sx;
    const float spanZ = cave.ez - cave.sz;
    const float spanY = cave.ey - cave.sy;
    const float flat = std::sqrt(spanX * spanX + spanZ * spanZ);
    const float perpX = -spanZ / flat;
    const float perpZ = spanX / flat;
    const float sway = std::sin(t * 3.14159265f);
    const float side = perlin2(fieldSeed(seed, 154), t * 4.5f + cave.phase, cave.phase * 0.37f)
        * 9.0f * sway;
    const float bob = perlin2(fieldSeed(seed, 155), t * 6.0f + cave.phase, cave.phase * 0.53f)
        * 2.5f * sway;
    float radius = (1.9f + 1.8f * t)
        * (generatorVersion >= WorldSave::CaveExpansionGeneratorVersion ? 1.25f : 1.0f)
        + 0.5f * perlin2(fieldSeed(seed, 156), t * 7.0f + cave.phase, 1.7f);
    if (generatorVersion >= WorldSave::EntranceGeneratorVersion) {
        const float u = std::clamp(t / 0.20f, 0.0f, 1.0f);
        radius *= 1.0f + 1.15f * (1.0f - u * u * (3.0f - 2.0f * u));   // the wide mouth
    }
    return {cave.sx + spanX * t + perpX * side, cave.sy + spanY * t + bob,
            cave.sz + spanZ * t + perpZ * side, radius};
}

// The lush chamber of a grand-cave region, if it has one (the same tests as
// collectLushChambers).
bool lushEntranceCave(std::uint64_t seed, int regionX, int regionZ,
                      std::uint32_t generatorVersion, GrandCave& cave) {
    if ((seededHash(fieldSeed(seed, 150), regionX, 0, regionZ) & 0xffU) >= 85U) return false;
    if ((seededHash(fieldSeed(seed, 202), regionX, 2, regionZ) & 0xffU)
        < dripstoneTuning().chamberShareByte) {
        return false;   // a dripstone chamber
    }
    if ((seededHash(fieldSeed(seed, 300), regionX, 3, regionZ) & 0xffU)
        >= @@KEEP@@) {
        return false;
    }
    cave = grandCaveInRegion(seed, regionX, regionZ, generatorVersion);
    return cave.valid;
}

// Cells a small azalea tree may grow through: air and the little plants of the moss patches.
bool lushTreeRoom(Block block) {
    return block == Block::Air || block == Block::ShortGrass || block == Block::MossCarpet
        || block == Block::Azalea || block == Block::FloweringAzalea
        || block == Block::AzaleaLeaves || block == Block::FloweringAzaleaLeaves;
}

bool lushEntranceGround(Block block) {
    return block == Block::Grass || block == Block::CoarseDirt || block == Block::Podzol;
}

void decorateLushEntrances(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                           std::uint32_t generatorVersion) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const DripstoneTuningScope tuningScope(generatorVersion);
    const int reach = static_cast<int>(GrandMaxLength * 1.12f) + 70;
    const auto cellIndex = [](int localX, int y, int localZ) {
        return (static_cast<std::size_t>(localZ) * ChunkSize + static_cast<std::size_t>(localX))
                   * ChunkHeight + static_cast<std::size_t>(y);
    };

    // 1. Mark how close every cell is to a lush tunnel (0 = far, 255 = inside it).
    std::vector<std::uint8_t> strength;
    for (int regionZ = floorDiv(minZ - reach, GrandRegion);
         regionZ <= floorDiv(minZ + ChunkSize + reach, GrandRegion); ++regionZ) {
        for (int regionX = floorDiv(minX - reach, GrandRegion);
             regionX <= floorDiv(minX + ChunkSize + reach, GrandRegion); ++regionX) {
            GrandCave cave;
            if (!lushEntranceCave(seed, regionX, regionZ, generatorVersion, cave)) continue;
            const float pad = 30.0f;   // sway (9) + the widest part of the mouth + the rim
            if (std::max(cave.sx, cave.ex) + pad < static_cast<float>(minX)
                || std::min(cave.sx, cave.ex) - pad > static_cast<float>(minX + ChunkSize)
                || std::max(cave.sz, cave.ez) + pad < static_cast<float>(minZ)
                || std::min(cave.sz, cave.ez) - pad > static_cast<float>(minZ + ChunkSize)) {
                continue;
            }
            const float spanX = cave.ex - cave.sx;
            const float spanZ = cave.ez - cave.sz;
            const float spanY = cave.ey - cave.sy;
            const float flat = std::sqrt(spanX * spanX + spanZ * spanZ);
            const int steps = static_cast<int>(std::sqrt(flat * flat + spanY * spanY)) + 1;
            for (int i = 0; i <= steps; ++i) {
                const float t = static_cast<float>(i) / static_cast<float>(steps);
                const LushEntranceStep step = lushEntranceStep(seed, cave, t, generatorVersion);
                const float outer = step.radius + LushEntrance::Rim;
                const int fromX = std::max(0, static_cast<int>(std::floor(step.x - outer)) - minX);
                const int toX = std::min(ChunkSize - 1, static_cast<int>(std::ceil(step.x + outer)) - minX);
                const int fromZ = std::max(0, static_cast<int>(std::floor(step.z - outer)) - minZ);
                const int toZ = std::min(ChunkSize - 1, static_cast<int>(std::ceil(step.z + outer)) - minZ);
                if (fromX > toX || fromZ > toZ) continue;
                const int fromY = std::max(CaveFloor + 2, static_cast<int>(std::floor(step.y - outer)));
                const int toY = std::min(ChunkHeight - 3, static_cast<int>(std::ceil(step.y + outer)));
                if (fromY > toY) continue;
                if (strength.empty()) {
                    strength.assign(static_cast<std::size_t>(ChunkSize) * ChunkSize * ChunkHeight, 0);
                }
                for (int localZ = fromZ; localZ <= toZ; ++localZ) {
                    for (int localX = fromX; localX <= toX; ++localX) {
                        const float dx = static_cast<float>(minX + localX) - step.x;
                        const float dz = static_cast<float>(minZ + localZ) - step.z;
                        for (int y = fromY; y <= toY; ++y) {
                            const float dy = static_cast<float>(y) - step.y;
                            const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                            if (distance > outer) continue;
                            const float value = distance <= step.radius
                                ? 1.0f : 1.0f - (distance - step.radius) / LushEntrance::Rim;
                            std::uint8_t& cell = strength[cellIndex(localX, y, localZ)];
                            cell = std::max(cell, static_cast<std::uint8_t>(value * 255.0f));
                        }
                    }
                }
            }
        }
    }
    if (strength.empty()) return;

    // 2. Moss, carpet, plants and vines where the marks are.
    const std::uint64_t mossSalt = fieldSeed(seed, 302);
    const std::uint64_t plantSalt = fieldSeed(seed, 303);
    const std::uint64_t vineSalt = fieldSeed(seed, 306);
    const Perlin3Sampler patches(fieldSeed(seed, 305));
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            const int ground = grid.at(localX, localZ).height;
            const int top = std::min(ground, ChunkHeight - 4);
            for (int y = CaveFloor + 2; y <= top; ++y) {
                const std::uint8_t mark = strength[cellIndex(localX, y, localZ)];
                if (mark < 26) continue;   // about 0.1
                const float cellZone = static_cast<float>(mark) / 255.0f;
                const Block block = chunk.get(localX, y, localZ);
                const bool surface = y == ground;
                if (!(lushReplaceable(block) || (surface && lushEntranceGround(block)))) continue;
                const bool floorFace = chunk.get(localX, y + 1, localZ) == Block::Air;
                const bool ceilingFace = !surface && chunk.get(localX, y - 1, localZ) == Block::Air;
                if (floorFace) {
                    // Around the mouth the moss thins out with the distance from the tunnel.
                    const float patch = patches.sample(static_cast<float>(worldX) / 6.0f,
                                                       static_cast<float>(y) / 5.0f,
                                                       static_cast<float>(worldZ) / 6.0f);
                    const bool mossy = surface
                        ? hash01(mossSalt, worldX, y + 521, worldZ) < 1.15f * cellZone
                        : patch > -0.50f;
                    if (mossy) {
                        chunk.set(localX, y, localZ, Block::MossBlock);
                        decorateLushFloor(chunk, plantSalt, localX, y, localZ, worldX, worldZ,
                                          false, std::max(cellZone, 0.5f));
                    }
                } else if (ceilingFace) {
                    const bool rooted = hash01(mossSalt, worldX, y, worldZ) < 0.06f;
                    if (rooted) {
                        chunk.set(localX, y, localZ, Block::RootedDirt);
                        decorateLushCeiling(chunk, vineSalt, localX, y, localZ, worldX, worldZ,
                                            true, std::max(cellZone, 0.5f));
                    } else {
                        chunk.set(localX, y, localZ, Block::MossBlock);
                        decorateLushCeiling(chunk, vineSalt, localX, y, localZ, worldX, worldZ,
                                            false, std::max(cellZone, 0.5f));
                    }
                }
            }
        }
    }

    // 3. A few small azalea trees in the outer ring around the mouth. A tree is only built when
    //    its whole footprint is inside this chunk and free, so chunks never disagree.
    const std::uint64_t treeSalt = fieldSeed(seed, 307);
    for (int localZ = 2; localZ <= ChunkSize - 3; ++localZ) {
        for (int localX = 2; localX <= ChunkSize - 3; ++localX) {
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            const int ground = grid.at(localX, localZ).height;
            if (ground + 9 >= ChunkHeight || ground <= CaveFloor + 2) continue;
            const std::uint8_t mark = strength[cellIndex(localX, ground, localZ)];
            if (mark < 20 || mark > 230) continue;   // the outer ring only (0.08 .. 0.9)
            if (hash01(treeSalt, worldX, 0, worldZ) >= 0.14f) continue;
            if (chunk.get(localX, ground, localZ) != Block::MossBlock) continue;
            const std::uint32_t pick = seededHash(treeSalt, worldX, 977, worldZ);
            const int height = 3 + static_cast<int>(pick % 2U);
            const int crown = ground + height;
            bool free = true;
            for (int dy = 1; dy <= height && free; ++dy) {
                free = lushTreeRoom(chunk.get(localX, ground + dy, localZ));
            }
            for (int dy = -1; dy <= 2 && free; ++dy) {
                for (int dz = -2; dz <= 2 && free; ++dz) {
                    for (int dx = -2; dx <= 2 && free; ++dx) {
                        if (dx * dx + dy * dy + dz * dz > 5) continue;
                        free = lushTreeRoom(chunk.get(localX + dx, crown + dy, localZ + dz));
                    }
                }
            }
            if (!free) continue;
            chunk.set(localX, ground, localZ, Block::RootedDirt);
            for (int dy = 1; dy <= height; ++dy) chunk.set(localX, ground + dy, localZ, Block::Wood);
            for (int dy = -1; dy <= 2; ++dy) {
                for (int dz = -2; dz <= 2; ++dz) {
                    for (int dx = -2; dx <= 2; ++dx) {
                        if (dx * dx + dy * dy + dz * dz > 5) continue;
                        if (dx == 0 && dz == 0 && dy <= 0) continue;   // the trunk
                        const bool flowering = hash01(treeSalt ^ 0x9e3779b9ULL, worldX + dx,
                                                      crown + dy, worldZ + dz) < 0.30f;
                        chunk.set(localX + dx, crown + dy, localZ + dz,
                                  flowering ? Block::FloweringAzaleaLeaves : Block::AzaleaLeaves);
                    }
                }
            }
        }
    }
}

'''

world_cpp = Patcher("World.cpp")
if done_marker(world_cpp, MARK):
    print("Lush entrances are already applied. Nothing to do.")
    sys.exit(0)
world_save = Patcher("WorldSave.hpp")
if world_cpp.ok() and "void carveLushCaves(" not in world_cpp.text:
    world_cpp.fail("the lush cave code is missing (run apply_lush_caves.py first)")

# 1. a wide mouth: only the radius and the 'clear what stands above' range change, in new worlds only
world_cpp.regex(r"const float radius( = \(1\.9f \+ 1\.8f \* t\)[^;]*;\n)",
                lambda m: "float radius" + m.group(1)
                + "        if (generatorVersion >= WorldSave::EntranceGeneratorVersion) {   // LUSH_ENTRANCES\n"
                  "            // A wide funnel at the surface that narrows into the tunnel (t = 0 .. 0.2).\n"
                  "            const float u = std::clamp(t / 0.20f, 0.0f, 1.0f);\n"
                  "            radius *= 1.0f + 1.15f * (1.0f - u * u * (3.0f - 2.0f * u));\n"
                  "        }\n",
                "the tunnel radius in carveGrandEntrance()")
world_cpp.regex(r"carveBall\(chunk, grid, x, y, z, radius, t < 0\.08f\);",
                "carveBall(chunk, grid, x, y, z, radius,\n"
                "                  t < (generatorVersion >= WorldSave::EntranceGeneratorVersion ? 0.16f : 0.08f));",
                "the carveBall call in carveGrandEntrance()")

# 2. the lush entrance decoration
keep = ("LushCave::tuning(generatorVersion).chamberKeepByte" if "LushCave::tuning(" in world_cpp.text
        else "LushCave::ChamberKeepByte")
code = ENTRANCE_CODE.replace("@@KEEP@@", keep)
world_cpp.regex(r"^(void carveGeodes\()", lambda m: code + m.group(1), "carveGeodes()", flags=re.M)
world_cpp.regex(r"(    if \(generatorVersion >= WorldSave::LushCavesGeneratorVersion\) \{[^\n]*\n"
                r"        carveLushCaves\(chunk, seed, grid, generatorVersion\);\n    \}\n)",
                lambda m: m.group(1)
                + "    if (generatorVersion >= WorldSave::EntranceGeneratorVersion) {   // LUSH_ENTRANCES\n"
                  "        decorateLushEntrances(chunk, seed, grid, generatorVersion);\n    }\n",
                "the carveLushCaves call")

if world_save.ok():
    numbers = [int(n) for n in re.findall(r"static constexpr std::uint32_t \w+ = (\d+);", world_save.text)]
    new_version = max(numbers) + 1 if numbers else 63
    world_save.regex(r"([ \t]*)(static constexpr std::uint32_t )GeneratorVersion\s*=\s*\w+;",
                     lambda m: f"{m.group(1)}{m.group(2)}EntranceGeneratorVersion = {new_version}; // LUSH_ENTRANCES\n"
                               f"{m.group(1)}{m.group(2)}GeneratorVersion = EntranceGeneratorVersion;",
                     "the GeneratorVersion constant")

finish(".before_lush_entrances")
print("Make a NEW world to see the new entrances. The small round sinkholes are unchanged "
      "(their size is tied to the tree/plant keep-out code, so they need their own patch).")
