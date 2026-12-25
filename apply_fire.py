#!/usr/bin/env python3
"""apply_fire.py - the Fire block, lit with Flint and Steel.  Needs apply_bed1.py first.

  * Block::Fire (id 87). Drawn like a plant (two crossed quads, full bright); no collision,
    punching it puts it out instantly, you can build over it.
  * Flint and Steel (right click on a block face): lights a fire in the free cell next to it.
    Needs solid ground under the cell or a flammable block next to it.
  * Fire life: a fire on bare ground burns out after 4-9 s. Next to flammable blocks
    (logs, leaves, short grass, ferns, dead bushes) it lasts, eats them (they turn into
    fire) and spreads. Max 300 fires at once.
  * Standing in fire burns you: 1 damage per second for 3 seconds after you leave it.
  * Fires are put out when you close the game (so none stay in the save).
  * fire.png is generated (16x16) if missing; replace it with your own any time.
Known limits: Flint and Steel has no durability (it is a plain item in your game); no fire
sound; water does not put fire out; chests / crafting tables do not burn (no item loss).

Run from the project root:
    python3 apply_fire.py --dry-run
    python3 apply_fire.py
Backups: <name>.before_fire.  Nothing is written unless ALL anchors are found.
"""
import argparse
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

TAG = "before_fire"


class Edit:
    def __init__(self, label, find, replace, marker, regex=False, append=False):
        self.label, self.find, self.replace = label, find, replace
        self.marker, self.regex, self.append = marker, regex, append


def lit(label, find, replace, marker):
    return Edit(label, find, replace, marker)


def rx(label, pattern, replace, marker):
    return Edit(label, pattern, replace, marker, regex=True)  # "@@" = matched text


def app(label, text, marker):
    return Edit(label, None, text, marker, append=True)


FIRE_HPP = '''

// FIRE: burning cells. Flint and Steel lights one; a fire burns out, or spreads to nearby
// leaves / logs / dry grass and eats them. All fires are put out when the game closes.
struct FireCell {
    int x;
    int y;
    int z;
    float age;
    float lifetime;
    float tickTimer;
};

class FireManager {
public:
    // Flint and Steel on the targeted face. True when a fire was lit.
    bool ignite(World& world, const BlockRayHit& hit);
    void update(World& world, float deltaTime);
    void extinguishAll(World& world);
    const std::vector<FireCell>& cells() const { return fires; }

private:
    std::vector<FireCell> fires;
    bool addFire(World& world, int x, int y, int z);
};
'''

FIRE_CPP = '''

// FIRE-BEGIN
namespace {

bool isFlammable(Block block) {
    return isLeavesBlock(block) || block == Block::Wood || block == Block::JungleLog
        || block == Block::AcaciaLog || block == Block::SpruceLog
        || block == Block::BirchLog || block == Block::CherryLog
        || block == Block::ShortGrass || block == Block::Fern
        || block == Block::DeadBush;
}

float fireRandom() {
    static thread_local std::mt19937 generator(std::random_device{}());
    return std::uniform_real_distribution<float>(0.0f, 1.0f)(generator);
}

constexpr int NeighbourOffsets[6][3] = {
    {-1, 0, 0}, {1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, -1}, {0, 0, 1}
};
constexpr std::size_t MaximumFires = 300;

bool touchesFlammable(const World& world, int x, int y, int z) {
    for (const auto& offset : NeighbourOffsets) {
        Block neighbour = Block::Air;
        if (world.tryGetBlockAtWorld(x + offset[0], y + offset[1], z + offset[2], neighbour)
            && isFlammable(neighbour)) {
            return true;
        }
    }
    return false;
}

}

bool FireManager::addFire(World& world, int x, int y, int z) {
    if (fires.size() >= MaximumFires) return false;
    Block here = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, here)) return false;
    const bool replaceable = here == Block::Air || here == Block::SnowLayer
        || isFlammable(here)
        || (isPlantBlock(here) && !isSeagrassBlock(here) && here != Block::Fire);
    if (!replaceable) return false;
    if (!world.setBlockAtWorld(x, y, z, Block::Fire)) return false;
    fires.push_back({x, y, z, 0.0f, 4.0f + 5.0f * fireRandom(), 0.0f});
    return true;
}

bool FireManager::ignite(World& world, const BlockRayHit& hit) {
    BlockPosition cell = hit.placement;
    if (isPlantBlock(hit.blockType) || hit.blockType == Block::SnowLayer) cell = hit.block;
    Block here = Block::Air;
    if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here)) return false;
    if (here != Block::Air && here != Block::SnowLayer
        && !(isPlantBlock(here) && !isSeagrassBlock(here) && here != Block::Fire)) {
        return false;
    }
    if (!world.isSolidAtBlock(cell.x, cell.y - 1, cell.z)
        && !touchesFlammable(world, cell.x, cell.y, cell.z)) {
        return false;
    }
    return addFire(world, cell.x, cell.y, cell.z);
}

void FireManager::update(World& world, float deltaTime) {
    const float dt = std::clamp(deltaTime, 0.0f, 0.1f);
    for (std::size_t i = 0; i < fires.size();) {
        FireCell cell = fires[i];   // a copy: addFire() below may reallocate the vector
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here) || here != Block::Fire) {
            fires[i] = fires.back();   // broken by the player, or its chunk is gone
            fires.pop_back();
            continue;
        }
        cell.age += dt;
        cell.tickTimer += dt;
        bool burnOut = false;
        if (cell.tickTimer >= 0.5f) {
            cell.tickTimer -= 0.5f;
            const bool fuel = touchesFlammable(world, cell.x, cell.y, cell.z);
            if (!fuel && !world.isSolidAtBlock(cell.x, cell.y - 1, cell.z)) {
                burnOut = true;   // nothing to burn on
            } else {
                if (fuel) {
                    cell.lifetime = std::max(cell.lifetime, cell.age + 2.0f);
                    for (const auto& offset : NeighbourOffsets) {
                        const int nx = cell.x + offset[0];
                        const int ny = cell.y + offset[1];
                        const int nz = cell.z + offset[2];
                        Block neighbour = Block::Air;
                        if (world.tryGetBlockAtWorld(nx, ny, nz, neighbour)
                            && isFlammable(neighbour) && fireRandom() < 0.25f) {
                            addFire(world, nx, ny, nz);   // the block burns up into fire
                        }
                    }
                }
                for (const auto& offset : NeighbourOffsets) {
                    const int nx = cell.x + offset[0];
                    const int ny = cell.y + offset[1];
                    const int nz = cell.z + offset[2];
                    Block neighbour = Block::Air;
                    if (world.tryGetBlockAtWorld(nx, ny, nz, neighbour)
                        && neighbour == Block::Air && touchesFlammable(world, nx, ny, nz)
                        && fireRandom() < 0.12f) {
                        addFire(world, nx, ny, nz);   // spreads to free cells next to fuel
                    }
                }
                if (cell.age >= cell.lifetime && !fuel) burnOut = true;
            }
        }
        if (burnOut) {
            world.setBlockAtWorld(cell.x, cell.y, cell.z, Block::Air);
            fires[i] = fires.back();
            fires.pop_back();
            continue;
        }
        fires[i] = cell;
        ++i;
    }
}

void FireManager::extinguishAll(World& world) {
    for (const FireCell& cell : fires) {
        Block here = Block::Air;
        if (world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here) && here == Block::Fire) {
            world.setBlockAtWorld(cell.x, cell.y, cell.z, Block::Air);
        }
    }
    fires.clear();
}
// FIRE-END
'''

FIRE_PER_FRAME = '''droppedItems.update(world, inventory, player.position(), deltaTime);
        // FIRE: burning, spreading, and burning the player.
        fires.update(world, deltaTime);
        if (fireDamageCooldown > 0.0f) fireDamageCooldown -= deltaTime;
        for (const FireCell& fireCell : fires.cells()) {
            if (player.intersectsBlock(fireCell.x, fireCell.y, fireCell.z)) {
                fireBurnTimer = 3.0f;
                break;
            }
        }
        if (fireBurnTimer > 0.0f) {
            fireBurnTimer -= deltaTime;
            if (fireDamageCooldown <= 0.0f
                && survival.damage(1.0f, armorProtectionPoints(inventory))) {
                soundManager.playGlobalSound(MobSound::PlayerHurt);
                survival.addExhaustion(0.1f);
                fireDamageCooldown = 1.0f;
            }
        }'''

IGNITE = '''if (inventory.selectedStack().isCraftItem()
                    && inventory.selectedStack().craftItem == CraftItem::FlintAndSteel) {
                    // FIRE: Flint and Steel lights the targeted face.
                    if (fires.ignite(world, target)) soundManager.playBreak(Block::Stone);
                } else {
                    placeSelectedBlock(world, inventory, target, intersects);
                }'''

FIRE_ART = [
    "................",
    ".......O........",
    ".......OO.......",
    "......ROO...O...",
    "..O...ROOO..OO..",
    "..OO..ROOYO.OO..",
    "..OOR.OOYYOROO..",
    ".ROOO.OOYYOOOOR.",
    ".ROOOOOYYYYOOOR.",
    ".ROOOOYYYWYYOOR.",
    "RROOOYYYWWYYYOOR",
    "RROOYYYWWWWYYOOR",
    "RROOYYWWWWWWYOOR",
    "RRROYYWWWWWWYORR",
    ".RROOYYWWWWYYOR.",
    "..RRROOYYYYOORR.",
]
FIRE_PALETTE = {
    ".": (0, 0, 0, 0),
    "R": (0xB5, 0x2A, 0x0A, 255),
    "O": (0xF0, 0x6A, 0x10, 255),
    "Y": (0xFF, 0xC8, 0x30, 255),
    "W": (0xFF, 0xF0, 0xA0, 255),
}

EDITS = {
    "src/Chunk.hpp": [
        rx("Block id", r"BedHeadWest = 86\s*\n\};",
           "BedHeadWest = 86,\n    // FIRE: drawn like a plant (see isPlantBlock)\n    Fire = 87\n};",
           "Fire = 87"),
        rx("texture tile", r"BedBottom\s*\n\};", "BedBottom,\n    Fire\n};", "BedBottom,\n    Fire"),
        rx("fire counts as a plant",
           r"\(block >= Block::LargeFern && block <= Block::SunflowerTop\)\s*\n\s*\|\| isSeagrassBlock\(block\);",
           "(block >= Block::LargeFern && block <= Block::SunflowerTop)\n"
           "        || block == Block::Fire\n"
           "        || isSeagrassBlock(block);", "|| block == Block::Fire"),
        rx("fire is always bright",
           r"addPlant\(vertices, worldX, y, worldZ, cachedTexture\(block, 0\),\s*blockFaceLight\(BlockFace::Top,\s*columnSkyLight\[static_cast<std::size_t>\(y\)\]\),\s*tint\);",
           "addPlant(vertices, worldX, y, worldZ, cachedTexture(block, 0),\n"
           "                                 block == Block::Fire ? 1.0f\n"
           "                                     : blockFaceLight(BlockFace::Top,\n"
           "                                           columnSkyLight[static_cast<std::size_t>(y)]),\n"
           "                                 tint);", "block == Block::Fire ? 1.0f"),
    ],
    "src/Chunk.cpp": [
        lit("fire tile", "if (isBedBlock(block)) return bedFaceTile(block, face);",
            "if (block == Block::Fire) return TextureTile::Fire;   // FIRE\n"
            "    if (isBedBlock(block)) return bedFaceTile(block, face);",
            "return TextureTile::Fire;"),
    ],
    "src/WorldSave.cpp": [
        rx("max block id", r"static_cast<std::uint8_t>\(Block::BedHeadWest\);",
           "static_cast<std::uint8_t>(Block::Fire);", "static_cast<std::uint8_t>(Block::Fire);"),
    ],
    "assets/textures/generate_atlas.py": [
        rx("fire tile", r'\("blocks/bed_down\.png", "Bed bottom"\),\s*\n\)',
           '("blocks/bed_down.png", "Bed bottom"),\n    ("blocks/fire.png", "Fire"),\n)',
           '("blocks/fire.png", "Fire")'),
    ],
    "src/BlockInteraction.hpp": [
        app("FireManager", FIRE_HPP, "class FireManager {"),
    ],
    "src/BlockInteraction.cpp": [
        lit("include algorithm", "#include <cmath>", "#include <algorithm>\n#include <cmath>",
            "#include <algorithm>"),
        app("FireManager code", FIRE_CPP, "// FIRE-BEGIN"),
    ],
    "src/main.cpp": [
        lit("fire state", "float cactusDamageCooldown = 0.0f;",
            "float cactusDamageCooldown = 0.0f;\n"
            "    FireManager fires;               // FIRE\n"
            "    float fireBurnTimer = 0.0f;\n"
            "    float fireDamageCooldown = 0.0f;", "FireManager fires;"),
        lit("fire update", "droppedItems.update(world, inventory, player.position(), deltaTime);",
            FIRE_PER_FRAME, "fires.update(world, deltaTime);"),
        lit("light the fire", "placeSelectedBlock(world, inventory, target, intersects);",
            IGNITE, "fires.ignite(world, target)"),
        rx("put fires out on exit", r"world\.clear\(\);\s*\n\s*droppedItemsError\.clear\(\);",
           "fires.extinguishAll(world);   // FIRE: do not leave fires in the save\n"
           "    world.clear();\n    droppedItemsError.clear();", "fires.extinguishAll(world);"),
    ],
}


def apply_edit(text, edit):
    if edit.marker in text:
        return text, "skipped"
    if edit.append:
        return text.rstrip("\n") + "\n" + edit.replace, "applied"
    if edit.regex:
        if len(re.findall(edit.find, text)) != 1:
            return text, "missing"
        return re.sub(edit.find, lambda m: edit.replace.replace("@@", m.group(0)), text), "applied"
    if text.count(edit.find) != 1:
        return text, "missing"
    return text.replace(edit.find, edit.replace), "applied"


def make_fire_png(textures, dry_run):
    target = textures / "blocks" / "fire.png"
    if target.exists():
        print(f"  fire.png exists, keeping it: {target}")
        return
    if dry_run:
        print(f"  [dry-run] would create {target}")
        return
    spec = importlib.util.spec_from_file_location("generate_atlas", textures / "generate_atlas.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = []
    for line in FIRE_ART:
        assert len(line) == 16, line
        row = bytearray()
        for ch in line:
            row.extend(FIRE_PALETTE[ch])
        rows.append(row)
    module.write_png(target, rows, 16)
    print(f"  created {target} (16x16, replace it with your own any time)")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-atlas", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()

    new_contents, problems = {}, []
    chunk = root / "src/Chunk.hpp"
    if chunk.exists() and "BedHeadWest" not in chunk.read_text(encoding="utf-8"):
        problems.append("src/Chunk.hpp has no bed blocks - run apply_bed1.py first")
    print("Checking anchors...")
    for relative, edits in EDITS.items():
        path = root / relative
        if not path.exists():
            problems.append(f"{relative}: file not found")
            continue
        text = original = path.read_text(encoding="utf-8")
        for edit in edits:
            text, status = apply_edit(text, edit)
            print(f"  {status:8} {relative}: {edit.label}")
            if status == "missing":
                problems.append(f"{relative}: anchor '{edit.label}' not found exactly once")
        if text != original:
            new_contents[path] = text

    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        print("\nSend me the files named above (current version) and I will fix the anchors.")
        return 1

    textures = root / "assets" / "textures"
    make_fire_png(textures, args.dry_run)
    if args.dry_run:
        print(f"\nDry run OK: {len(new_contents)} file(s) would be changed.")
        return 0

    for path, text in new_contents.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(root)}")

    if not args.no_atlas:
        atlas = textures / "atlas.png"
        backup = atlas.with_name("atlas.png." + TAG)
        if atlas.exists() and not backup.exists():
            shutil.copy2(atlas, backup)
        print("Regenerating atlases...")
        if subprocess.run([sys.executable, "generate_atlas.py"], cwd=textures).returncode != 0:
            print("generate_atlas.py failed (message above). The C++ edits are already applied.")
            return 1

    print("\nDone. Rebuild:  cmake --build build")
    print("Test: craft Flint and Steel (iron ingot + flint), right click a block: a fire appears.")
    print("      Light a tree: it burns and spreads. Walk into fire: you take damage.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
