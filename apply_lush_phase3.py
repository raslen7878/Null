#!/usr/bin/env python3
"""apply_lush_phase3.py  --  LUSH_PHASE3

1. Big dripleaf that tilts. The leaf is now a solid platform (its plate is drawn at the top of the
   block, so you stand right on it). Stand on it for 0.6 s and it tilts down (a passable, lowered
   leaf, so you fall); a few seconds after you are gone it springs back. Tilting is temporary and
   never saved. New block BigDripleafTilted.
   Limit: your collision works on whole blocks, so the empty space UNDER the plate also blocks you
   (you jump onto a leaf like onto a block); a thin plate would need changes in Player.cpp.
2. Cave vines grow: each vine tip near you slowly gets longer (up to 25 cells), new tips sometimes
   carry glow berries, and glow berries you plant keep growing too.
3. More grass in the lush caves: the moss floors get 40% grass and ferns (before 12%); a little
   grass on the clay rims too. New generator version (highest + 1), so older worlds are unchanged.
   Big dripleaf also becomes an item you can pick up and place.

Run after apply_lush_caves.py (and the other lush patches you use):
    python3 apply_lush_phase3.py [project_root]
Originals are kept as <file>.before_lush_phase3.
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


MARK = "LUSH_PHASE3"
CLASS_DECL = r'''// LUSH_PHASE3: lush plants that change while the game runs (big dripleaf tilting, cave vines growing).
class LushPlantManager {
public:
    // Once per frame. `feet` is the player's position (his feet).
    void update(World& world, Vec3 feet, float deltaTime);

    static constexpr float TiltDelay = 0.6f;        // seconds on a leaf before it tilts
    static constexpr float ResetDelay = 3.0f;       // seconds a tilted leaf stays down
    static constexpr float GrowthInterval = 3.0f;   // seconds between two looks at the vines
    static constexpr float GrowthChance = 0.12f;    // chance that a vine tip grows at one look
    static constexpr float BerryChance = 0.11f;     // chance that a new tip carries glow berries
    static constexpr int GrowthRadius = 16;         // vines this close to the player grow
    static constexpr int MaxVineLength = 25;

private:
    struct Leaf {
        int x;
        int y;
        int z;
        float timer;
        bool tilted;
    };
    std::vector<Leaf> leaves;
    float growthTimer{0.0f};
    std::mt19937 random{std::random_device{}()};

    void updateLeaves(World& world, Vec3 feet, float deltaTime);
    void growVines(World& world, int centerX, int centerY, int centerZ);
};
'''
MANAGER_CODE = r'''
// ----- LUSH_PHASE3: lush plants that change while the game runs -------------------------------
//  * Big dripleaf: stand on a leaf for TiltDelay seconds and it tilts down (it becomes a passable,
//    lowered leaf, so you fall). A few seconds after you are gone it springs back. Tilting is a
//    temporary edit: it is never saved, a reloaded world has every leaf up again.
//  * Cave vines grow longer, slowly, up to MaxVineLength cells; new tips sometimes carry berries.
void LushPlantManager::update(World& world, Vec3 feet, float deltaTime) {
    updateLeaves(world, feet, deltaTime);
    growthTimer += deltaTime;
    if (growthTimer >= GrowthInterval) {
        growthTimer = 0.0f;
        growVines(world, static_cast<int>(std::floor(feet.x)), static_cast<int>(std::floor(feet.y)),
                  static_cast<int>(std::floor(feet.z)));
    }
}

void LushPlantManager::updateLeaves(World& world, Vec3 feet, float deltaTime) {
    const int footX = static_cast<int>(std::floor(feet.x));
    const int footZ = static_cast<int>(std::floor(feet.z));
    const int under = static_cast<int>(std::floor(feet.y - 0.05f));
    Block below = Block::Air;
    // The plate is the top of its cell, so a player standing on it has his feet at y + 1.
    const bool onLeaf = world.tryGetBlockAtWorld(footX, under, footZ, below)
        && below == Block::BigDripleaf
        && feet.y - static_cast<float>(under + 1) < 0.25f;
    if (onLeaf && leaves.size() < 64) {
        bool known = false;
        for (const Leaf& leaf : leaves) {
            if (leaf.x == footX && leaf.y == under && leaf.z == footZ) {
                known = true;
                break;
            }
        }
        if (!known) leaves.push_back(Leaf{footX, under, footZ, 0.0f, false});
    }
    for (std::size_t i = 0; i < leaves.size();) {
        Leaf& leaf = leaves[i];
        Block block = Block::Air;
        bool remove = !world.tryGetBlockAtWorld(leaf.x, leaf.y, leaf.z, block);
        if (!remove) {
            const bool playerOn = onLeaf && leaf.x == footX && leaf.y == under && leaf.z == footZ;
            if (!leaf.tilted) {
                if (block != Block::BigDripleaf || !playerOn) {
                    remove = true;   // broken, or the player stepped off in time
                } else {
                    leaf.timer += deltaTime;
                    if (leaf.timer >= TiltDelay) {
                        world.setTransientBlockAtWorld(leaf.x, leaf.y, leaf.z,
                                                       Block::BigDripleafTilted);
                        leaf.tilted = true;
                        leaf.timer = 0.0f;
                    }
                }
            } else if (block != Block::BigDripleafTilted) {
                remove = true;
            } else {
                leaf.timer += deltaTime;
                const bool playerInside = footX == leaf.x && footZ == leaf.z
                    && feet.y > static_cast<float>(leaf.y) - 0.5f
                    && feet.y < static_cast<float>(leaf.y) + 1.5f;
                if (leaf.timer >= ResetDelay && !playerInside) {
                    world.setTransientBlockAtWorld(leaf.x, leaf.y, leaf.z, Block::BigDripleaf);
                    remove = true;
                }
            }
        }
        if (remove) {
            leaves.erase(leaves.begin() + static_cast<std::ptrdiff_t>(i));
        } else {
            ++i;
        }
    }
}

void LushPlantManager::growVines(World& world, int centerX, int centerY, int centerZ) {
    std::uniform_real_distribution<float> unit(0.0f, 1.0f);
    for (int y = centerY - GrowthRadius; y <= centerY + GrowthRadius; ++y) {
        for (int z = centerZ - GrowthRadius; z <= centerZ + GrowthRadius; ++z) {
            for (int x = centerX - GrowthRadius; x <= centerX + GrowthRadius; ++x) {
                Block tip = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, tip)
                    || (tip != Block::CaveVines && tip != Block::CaveVinesLit)) {
                    continue;
                }
                if (unit(random) >= GrowthChance) continue;
                Block below = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y - 1, z, below) || below != Block::Air) continue;
                int length = 1;   // the tip itself, then the body cells above it
                for (int up = y + 1; up <= y + MaxVineLength; ++up) {
                    Block body = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, up, z, body)
                        || (body != Block::CaveVinesPlant && body != Block::CaveVinesPlantLit)) {
                        break;
                    }
                    ++length;
                }
                if (length >= MaxVineLength) continue;
                world.setBlockAtWorld(x, y, z, tip == Block::CaveVinesLit ? Block::CaveVinesPlantLit
                                                                          : Block::CaveVinesPlant);
                world.setBlockAtWorld(x, y - 1, z,
                                      unit(random) < BerryChance ? Block::CaveVinesLit
                                                                 : Block::CaveVines);
            }
        }
    }
}
'''

chunk_hpp = Patcher("Chunk.hpp")
if not done_marker(chunk_hpp, "LUSH_CAVES"):
    print("Run apply_lush_caves.py first (the lush blocks do not exist yet).")
    sys.exit(1)
if done_marker(chunk_hpp, MARK):
    print("Lush phase 3 is already applied. Nothing to do.")
    sys.exit(0)
chunk_cpp = Patcher("Chunk.cpp")
world_cpp = Patcher("World.cpp")
world_save = Patcher("WorldSave.hpp")
tools_cpp = Patcher("Tools.cpp")
inventory_cpp = Patcher("Inventory.cpp")
sound_cpp = Patcher("SoundManager.cpp")
interaction_hpp = Patcher("BlockInteraction.hpp")
interaction_cpp = Patcher("BlockInteraction.cpp")
main_cpp = Patcher("main.cpp")


def rewrite_function(patcher, signature_regex, replacements, what):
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
            patcher.fail(f"in {what}: could not find '{old.strip()[:70]}'")
            return
        body = body.replace(old, new)
    patcher.text = patcher.text[:m.start()] + m.group(1) + body + patcher.text[m.end():]


# ------------------------------------------------------------------ Chunk.hpp / Chunk.cpp
chunk_hpp.append_enum(r"enum class Block\b", [("BigDripleafTilted", "LUSH_PHASE3: a big dripleaf leaf that has tilted down (passable)")],
                      "Block")
chunk_hpp.regex(r"(BlockCount\s*=\s*static_cast<std::size_t>\(Block::)\w+(\)\s*\+\s*1;)",
                r"\g<1>BigDripleafTilted\g<2>", "the BlockCount definition")
chunk_hpp.regex(r"block == Block::MossCarpet \|\| block == Block::BigDripleaf(   // LUSH_CAVES)",
                r"block == Block::MossCarpet || block == Block::BigDripleaf\n        || block == Block::BigDripleafTilted\g<1>",
                "isThinGroundCover()")
# the stable leaf is a plate at the TOP of its cell (thin ground cover is drawn at the bottom)
chunk_hpp.regex(r"(addLayerFace\(vertices, static_cast<float>\(worldX\),\s*)static_cast<float>\(y\)(, static_cast<float>\(worldZ\),)",
                r"\g<1>static_cast<float>(y) + (block == Block::BigDripleaf ? 1.0f - LeafLitterHeight : 0.0f) /* LUSH_PHASE3 */\g<2>",
                "the thin ground cover mesh call")
chunk_cpp.regex(r"(    case Block::BigDripleaf: return TextureTile::BigDripleafTop;\n)",
                r"\g<1>    case Block::BigDripleafTilted: return TextureTile::BigDripleafTop;   // LUSH_PHASE3\n",
                "the BigDripleaf texture case")

# ------------------------------------------------------------------ World.cpp
world_cpp.regex(r"(&& !isPlantBlock\(block\)) && !isThinGroundCover\(block\)\n",
                r"\g<1> && (!isThinGroundCover(block) || block == Block::BigDripleaf)   // LUSH_PHASE3: a leaf can be stood on\n",
                "World::isSolidAtBlock()")
world_cpp.regex(r"(int worldX, int worldZ, bool clay, float zone)\) \{",
                r"\g<1>,\n                       bool moreGrass = false) {",
                "the decorateLushFloor signature")
rewrite_function(
    world_cpp, r"void decorateLushFloor\(Chunk& chunk, std::uint64_t plantSalt, int localX, int y, int localZ,\s*int worldX, int worldZ, bool clay, float zone,\s*bool moreGrass = false\) ",
    [("    const float scaled = roll / std::max(zone, 0.25f);\n",
      "    const float scaled = roll / std::max(zone, 0.25f);\n"
      "    // LUSH_PHASE3: with moreGrass the moss floor is grassier (carpet 34% -> 26%, grass 12% -> 40%).\n"
      "    const float carpetEnd = moreGrass ? 0.26f : 0.34f;\n"
      "    const float grassEnd = moreGrass ? 0.66f : 0.46f;\n"
      "    const float shift = grassEnd - 0.46f;   // everything after the grass moves along\n"),
     ("scaled < 0.34f", "scaled < carpetEnd"),
     ("scaled < 0.46f", "scaled < grassEnd"),
     ("scaled < 0.485f", "scaled < 0.485f + shift"),
     ("scaled < 0.50f", "scaled < 0.50f + shift"),
     ("scaled < 0.515f && free >= 4", "scaled < 0.515f + shift && free >= 4"),
     ("chunk.set(localX, y + 1, localZ, Block::ShortGrass);",
      "chunk.set(localX, y + 1, localZ,\n                  (moreGrass && pick % 4U == 0U) ? Block::Fern : Block::ShortGrass);"),
     ("            chunk.set(localX, y + stem + 1, localZ, Block::BigDripleaf);\n        }\n        return;\n    }",
      "            chunk.set(localX, y + stem + 1, localZ, Block::BigDripleaf);\n"
      "        } else if (moreGrass && roll < 0.45f) {\n"
      "            chunk.set(localX, y + 1, localZ, Block::ShortGrass);   // LUSH_PHASE3\n"
      "        }\n        return;\n    }")],
    "decorateLushFloor()")
world_cpp.regex(r"(decorateLushFloor\(chunk, plantSalt, localX, y, localZ, worldX, worldZ,\s+(?:true|false), [^;]*?)\);",
                lambda m: m.group(1) + ",\n                                          generatorVersion >= WorldSave::LushPhase3GeneratorVersion);",
                "the decorateLushFloor calls", expect=None)

if world_save.ok():
    numbers = [int(n) for n in re.findall(r"static constexpr std::uint32_t \w+ = (\d+);", world_save.text)]
    new_version = max(numbers) + 1 if numbers else 66
    world_save.regex(r"([ \t]*)(static constexpr std::uint32_t )GeneratorVersion\s*=\s*\w+;",
                     lambda m: f"{m.group(1)}{m.group(2)}LushPhase3GeneratorVersion = {new_version}; // LUSH_PHASE3\n"
                               f"{m.group(1)}{m.group(2)}GeneratorVersion = LushPhase3GeneratorVersion;",
                     "the GeneratorVersion constant")

# ------------------------------------------------------------------ hardness, names, items, sounds
tools_cpp.regex(r"block == Block::MossCarpet \|\| block == Block::BigDripleaf\) return 0\.1f;",
                "block == Block::MossCarpet || block == Block::BigDripleaf\n        || block == Block::BigDripleafTilted) return 0.1f;",
                "the moss carpet hardness line")
inventory_cpp.regex(r"\|\| type == Block::SporeBlossom\) \{",
                    "|| type == Block::SporeBlossom || type == Block::BigDripleaf) {   // LUSH_PHASE3",
                    "the lush items in Inventory::isValidBlock()")
inventory_cpp.regex(r"(    case Block::BigDripleaf:\n)(    case Block::BigDripleafStem: return \"Big Dripleaf\";)",
                    r"\g<1>    case Block::BigDripleafTilted:\n\g<2>", "the Big Dripleaf name")
sound_cpp.regex(r"(    case Block::BigDripleafStem:\n)", r"\g<1>    case Block::BigDripleafTilted:\n",
                "the dripleaf sound cases")

# ------------------------------------------------------------------ the manager
if interaction_hpp.ok():
    if "#include <random>" not in interaction_hpp.text:
        interaction_hpp.regex(r"(#include <functional>\n)", r"\g<1>#include <random>\n#include <vector>\n",
                              "the <functional> include")
    interaction_hpp.text = interaction_hpp.text.rstrip("\n") + "\n\n" + CLASS_DECL
if interaction_cpp.ok():
    interaction_cpp.text = interaction_cpp.text.rstrip("\n") + "\n" + MANAGER_CODE
main_cpp.regex(r"(    DripstoneManager dripstone;\n)", r"\g<1>    LushPlantManager lushPlants;   // LUSH_PHASE3\n",
               "the DripstoneManager declaration in main.cpp")
main_cpp.regex(r"(        dripstone\.update\(world,[^;]*;\n)",
               r"\g<1>        lushPlants.update(world, player.position(), deltaTime);   // LUSH_PHASE3\n",
               "the dripstone.update call in main.cpp")

finish(".before_lush_phase3")
print("Rebuild. Dripleaf and vines work in any world; the extra grass needs a NEW world.")
