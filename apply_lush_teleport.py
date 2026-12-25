#!/usr/bin/env python3
"""apply_lush_teleport.py  --  LUSH_TELEPORT

Press F9 to teleport to the nearest lush cave (press again for the next one).
You land on a moss floor inside the chamber. Needs apply_lush_caves.py applied first, and a
world made after that (older worlds have no lush caves, F9 then says so).

    python3 apply_lush_teleport.py [project_root]
Originals are kept as <file>.before_lush_teleport.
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


MARK = "LUSH_TELEPORT"
TP_CODE = r'''// ----- LUSH_TELEPORT -------------------------------------------------------------------
// The same three tests as collectLushChambers (keep them in step): the lush chamber of a
// grand-cave region, if the region has one.
static bool lushChamberInRegion(std::uint64_t seed, int regionX, int regionZ,
                                std::uint32_t generatorVersion, GrandCave& cave) {
    if ((seededHash(fieldSeed(seed, 150), regionX, 0, regionZ) & 0xffU) >= 85U) return false;
    if ((seededHash(fieldSeed(seed, 202), regionX, 2, regionZ) & 0xffU)
        < dripstoneTuning().chamberShareByte) {
        return false;   // a dripstone chamber
    }
    if ((seededHash(fieldSeed(seed, 300), regionX, 3, regionZ) & 0xffU)
        >= LushCave::ChamberKeepByte) {
        return false;
    }
    cave = grandCaveInRegion(seed, regionX, regionZ, generatorVersion);
    return cave.valid;
}

// The nearest lush chamber that is at least `minDistance` blocks away and not near a place in
// `visited`. (outX, outZ) is the middle of the chamber and outY the height of its floor there.
// Worlds made before lush caves existed have none, so this returns false for them.
bool World::findNearestLushCave(int fromX, int fromZ, int minDistance, int searchRadius,
                                const std::vector<std::pair<int, int>>& visited,
                                int& outX, int& outY, int& outZ) const {
    if (worldGeneratorVersion < WorldSave::LushCavesGeneratorVersion) return false;
    const DripstoneTuningScope tuningScope(worldGeneratorVersion);
    const int originRegionX = floorDiv(fromX, GrandRegion);
    const int originRegionZ = floorDiv(fromZ, GrandRegion);
    const int maxRing = searchRadius / GrandRegion + 1;
    bool found = false;
    double bestDistance = 1.0e30;
    for (int ring = 0; ring <= maxRing; ++ring) {
        if (found && static_cast<double>((ring - 1) * GrandRegion) > bestDistance) break;
        for (int regionZ = originRegionZ - ring; regionZ <= originRegionZ + ring; ++regionZ) {
            for (int regionX = originRegionX - ring; regionX <= originRegionX + ring; ++regionX) {
                if (std::max(std::abs(regionX - originRegionX),
                             std::abs(regionZ - originRegionZ)) != ring) {
                    continue;
                }
                GrandCave cave;
                if (!lushChamberInRegion(worldSeed, regionX, regionZ, worldGeneratorVersion, cave)) {
                    continue;
                }
                const int centerX = static_cast<int>(std::lround(cave.cx));
                const int centerZ = static_cast<int>(std::lround(cave.cz));
                const double dx = static_cast<double>(centerX - fromX);
                const double dz = static_cast<double>(centerZ - fromZ);
                const double distance = std::sqrt(dx * dx + dz * dz);
                if (distance < static_cast<double>(minDistance)
                    || distance > static_cast<double>(searchRadius)) {
                    continue;
                }
                bool seen = false;
                for (const std::pair<int, int>& old : visited) {
                    const int ox = centerX - old.first;
                    const int oz = centerZ - old.second;
                    if (ox * ox + oz * oz < 64 * 64) {
                        seen = true;
                        break;
                    }
                }
                if (seen || distance >= bestDistance) continue;
                bestDistance = distance;
                outX = centerX;
                outZ = centerZ;
                outY = static_cast<int>(std::floor(cave.cy - cave.ry));
                found = true;
            }
        }
    }
    return found;
}

'''

world_save = Patcher("WorldSave.hpp")
if not done_marker(world_save, "LushCavesGeneratorVersion"):
    print("Run apply_lush_caves.py first (lush caves are not applied yet).")
    sys.exit(1)
world_hpp = Patcher("World.hpp")
if done_marker(world_hpp, MARK):
    print("The lush teleport is already applied. Nothing to do.")
    sys.exit(0)
world_cpp = Patcher("World.cpp")
main_cpp = Patcher("main.cpp")

# ------------------------------------------------------------------ World.hpp / World.cpp
world_hpp.regex(r"(\n    BiomeType biomeAtWorld\(int worldX, int worldZ\) const;)",
                r"""\g<1>
    // LUSH_TELEPORT: the nearest lush chamber (see World.cpp).
    bool findNearestLushCave(int fromX, int fromZ, int minDistance, int searchRadius,
                             const std::vector<std::pair<int, int>>& visited,
                             int& outX, int& outY, int& outZ) const;""",
                "BiomeType biomeAtWorld() in World.hpp")
if "#include <utility>" not in world_hpp.text:
    world_hpp.regex(r"(#include <unordered_set>\n)", r"\g<1>#include <utility>\n",
                    "the <unordered_set> include", optional=True)
if "void carveLushCaves(" not in world_cpp.text:
    world_cpp.fail("the lush cave code is missing (run apply_lush_caves.py first)")
world_cpp.regex(r"^(void World::generateChunkData\()", lambda m: TP_CODE + m.group(1),
                "World::generateChunkData()", flags=re.M)

# ------------------------------------------------------------------ main.cpp
main_cpp.regex(r"(\n    std::vector<std::pair<int, int>> paleGardenVisited;[^\n]*\n)",
               r"""\g<1>    // LUSH_TELEPORT
    bool lushCaveKeyWasDown = false;
    std::vector<std::pair<int, int>> lushCaveVisited;   // lush caves already visited by the key
    struct LushTeleportTarget {
        bool active{false};
        int x{0};
        int y{0};      // floor height of the chamber at (x, z)
        int z{0};
        float waited{0.0f};
    };
    LushTeleportTarget lushTeleport;
""", "the paleGardenVisited declaration")
main_cpp.regex(r"(        paleGardenKeyWasDown = paleGardenKeyDown;\n)",
               r"""\g<1>        // LUSH_TELEPORT: F9 = the nearest lush cave, press again for the next one.
        constexpr int LushCaveTeleportKey = GLFW_KEY_F9;
        const bool lushCaveKeyDown = glfwGetKey(window, LushCaveTeleportKey) == GLFW_PRESS;
        if (lushCaveKeyDown && !lushCaveKeyWasDown
            && !inventoryOpen && !craftingOpen && sleepTimer < 0.0f) {
            clearBiomePreview();
            const Vec3 here = player.position();
            const int hereX = static_cast<int>(std::floor(here.x));
            const int hereZ = static_cast<int>(std::floor(here.z));
            int targetX = 0;
            int targetY = 0;
            int targetZ = 0;
            bool found = world.findNearestLushCave(hereX, hereZ, 96, 6144, lushCaveVisited,
                                                   targetX, targetY, targetZ);
            if (!found && !lushCaveVisited.empty()) {   // all of them visited: start again
                lushCaveVisited.clear();
                found = world.findNearestLushCave(hereX, hereZ, 96, 6144, lushCaveVisited,
                                                  targetX, targetY, targetZ);
            }
            if (found) {
                lushCaveVisited.emplace_back(targetX, targetZ);
                lushTeleport = LushTeleportTarget{true, targetX, targetY, targetZ, 0.0f};
                // Go to the middle of the chamber now so its chunks load; the player stays still
                // until they have (see the chunk check below), then lands on a moss floor.
                player.teleport({static_cast<float>(targetX) + 0.5f,
                                 static_cast<float>(targetY + 6),
                                 static_cast<float>(targetZ) + 0.5f});
                player.syncCamera(camera);
                std::cout << "Teleporting to a lush cave...\n";
            } else {
                std::cerr << "No lush cave found within 6144 blocks "
                             "(lush caves only exist in worlds made after the lush cave patch)\n";
            }
        }
        lushCaveKeyWasDown = lushCaveKeyDown;
""", "the Pale Garden key block")
main_cpp.regex(r"(\n        bool playerUpdated = false;\n)",
               r"""
        // LUSH_TELEPORT: when the chunks of the chamber are loaded, stand on its moss floor.
        if (lushTeleport.active) {
            lushTeleport.waited += deltaTime;
            if (lushTeleport.waited > 30.0f) {
                lushTeleport.active = false;   // the chunks never loaded: give up
            } else if (world.isChunkLoadedAt(lushTeleport.x, lushTeleport.z)) {
                int bestX = lushTeleport.x;
                int bestY = -1;
                int bestZ = lushTeleport.z;
                int bestScore = 1 << 30;
                bool bestMoss = false;
                for (int dz = -14; dz <= 14; ++dz) {
                    for (int dx = -14; dx <= 14; ++dx) {
                        const int wx = lushTeleport.x + dx;
                        const int wz = lushTeleport.z + dz;
                        if (!world.isChunkLoadedAt(wx, wz)) continue;
                        for (int y = lushTeleport.y + 20; y >= lushTeleport.y - 4; --y) {
                            Block floor = Block::Air;
                            Block above = Block::Air;
                            Block head = Block::Air;
                            if (!world.tryGetBlockAtWorld(wx, y, wz, floor)
                                || !world.tryGetBlockAtWorld(wx, y + 1, wz, above)
                                || !world.tryGetBlockAtWorld(wx, y + 2, wz, head)) {
                                continue;
                            }
                            if (!world.isSolidAtBlock(wx, y, wz) || isAnyWater(floor)
                                || world.isSolidAtBlock(wx, y + 1, wz)
                                || world.isSolidAtBlock(wx, y + 2, wz)
                                || isAnyWater(above) || isAnyWater(head)) {
                                continue;
                            }
                            const bool moss = floor == Block::MossBlock;
                            const int score = dx * dx + dz * dz;
                            if ((moss && !bestMoss) || (moss == bestMoss && score < bestScore)) {
                                bestMoss = moss;
                                bestScore = score;
                                bestX = wx;
                                bestY = y;
                                bestZ = wz;
                            }
                            break;   // the highest floor of this column is enough
                        }
                    }
                }
                if (bestY >= 0) {
                    player.teleport({static_cast<float>(bestX) + 0.5f,
                                     static_cast<float>(bestY + 1),
                                     static_cast<float>(bestZ) + 0.5f});
                    player.syncCamera(camera);
                    std::cout << "Arrived in a lush cave\n";
                } else {
                    std::cerr << "Lush cave reached, but no safe floor was found near its middle\n";
                }
                lushTeleport.active = false;
            }
        }
        bool playerUpdated = false;
""", "'bool playerUpdated = false;' in main.cpp")

finish(".before_lush_teleport")
print("Rebuild the game, make a NEW world (or open one made after the lush cave patch), press F9.")
