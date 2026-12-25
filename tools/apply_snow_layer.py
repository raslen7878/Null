#!/usr/bin/env python3
"""apply_snow_layer.py - adds the single Snow Layer block (2/16 of a block high).

Run AFTER apply_biomes_v9.py and apply_biomes_v9_blocks.py, from the project root:

    python3 tools/apply_snow_layer.py --dry-run
    python3 tools/apply_snow_layer.py
    python3 tools/apply_snow_layer.py --revert

Behaviour (the same as one layer of snow in Minecraft)
  * Block::SnowLayer (id 74) is drawn as a box 0.125 high, using the snow texture.
  * It covers the snowy grass of SnowyTundra and SnowyTaiga (generator version 9).
  * It has NO collision: players, mobs and items walk "through" it and stand on
    the ground block below. This is deliberate - with this engine's whole-block
    collision a 0.125 step everywhere would stop you walking without jumping.
  * It IS targetable: the ray only hits the lowest 2/16 of the cell, the outline
    is 2/16 high, it breaks instantly (like a plant) and a block placed on it
    replaces it.
  * It disappears when the block under it is broken.
  * It does not block mob spawning, shadows or ambient light.
"""

import argparse
import shutil
import sys
from pathlib import Path

MARKER = "BIOME_SNOW_LAYER"
BACKUP_SUFFIX = ".before_snow_layer"


class PatchError(Exception):
    pass


class Patch:
    def __init__(self, path):
        self.path = Path(path)
        if not self.path.exists():
            raise PatchError(f"file not found: {self.path}")
        self.original = self.path.read_text(encoding="utf-8")
        self.text = self.original

    def replace(self, old, new, label, expected=1):
        count = self.text.count(old)
        if count != expected:
            raise PatchError(f"{self.path.name}: anchor '{label}' found {count} "
                             f"times (expected {expected})")
        self.text = self.text.replace(old, new)

    def write(self):
        backup = self.path.with_name(self.path.name + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(self.path, backup)
        self.path.write_text(self.text, encoding="utf-8")


# ---------------------------------------------------------------------------
# Chunk.hpp / Chunk.cpp : the block, its shape, its light behaviour
# ---------------------------------------------------------------------------

LAYER_MESH = '''                    if (block == Block::SnowLayer) {
                        // BIOME_SNOW_LAYER: a thin box; the cell above it is empty air.
                        const auto seeThrough = [](Block other) {
                            return other == Block::Air || isPlantBlock(other)
                                || other == Block::Glass;
                        };
                        for (int face = 0; face < 6; ++face) {
                            const Block neighbor = getWorldBlock(
                                worldX + directions[face][0], y + directions[face][1],
                                worldZ + directions[face][2]);
                            const bool visible = face == static_cast<int>(BlockFace::Top)
                                ? (seeThrough(neighbor) || isLeavesBlock(neighbor)
                                   || neighbor == Block::SnowLayer)
                                : seeThrough(neighbor);
                            if (!visible) continue;
                            addLayerFace(vertices, static_cast<float>(worldX),
                                         static_cast<float>(y), static_cast<float>(worldZ),
                                         face, textureForBlock(block, face),
                                         blockFaceLight(static_cast<BlockFace>(face),
                                             columnSkyLight[static_cast<std::size_t>(y)]),
                                         SnowLayerHeight);
                        }
                        continue;
                    }

'''


def patch_chunk_hpp(s):
    s.replace("    Sunflower = 72, SunflowerTop = 73\n};",
              "    Sunflower = 72, SunflowerTop = 73,\n"
              "    // BIOME_SNOW_LAYER: one layer of snow, 2/16 high, no collision.\n"
              "    SnowLayer = 74\n};", "Block enum tail")
    s.replace("    if (block == Block::Air || isPlantBlock(block)) return incomingLight;",
              "    if (block == Block::Air || isPlantBlock(block) || block == Block::SnowLayer) {\n"
              "        return incomingLight;\n    }", "skyLightAfterBlock")
    s.replace("        return block != Block::Air && block != Block::Glass && !isPlantBlock(block)\n"
              "            && !isLeavesBlock(block);",
              "        return block != Block::Air && block != Block::Glass && !isPlantBlock(block)\n"
              "            && !isLeavesBlock(block) && block != Block::SnowLayer;",
              "occludesAmbientLight")
    s.replace(
        "                    for (int face = 0; face < 6; ++face) {\n"
        "                        const Block neighbor = getWorldBlock(worldX + directions[face][0],",
        LAYER_MESH +
        "                    for (int face = 0; face < 6; ++face) {\n"
        "                        const Block neighbor = getWorldBlock(worldX + directions[face][0],",
        "mesh loop")
    # A full block next to a layer still shows its side (the layer is only 2/16 high),
    # but the layer covers the top of the block it sits on completely.
    s.replace(
        "                        if (neighbor == Block::Air || isPlantBlock(neighbor)\n"
        "                            || (neighbor == Block::Glass && block != Block::Glass)) {",
        "                        if (neighbor == Block::Air || isPlantBlock(neighbor)\n"
        "                            || (neighbor == Block::Glass && block != Block::Glass)\n"
        "                            || (neighbor == Block::SnowLayer\n"
        "                                && face != static_cast<int>(BlockFace::Top))) {",
        "full block next to layer")
    s.replace(
        "    static void addPlant(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
        "                         TextureTile tile, float light, const float* tint);\n",
        "    static void addPlant(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
        "                         TextureTile tile, float light, const float* tint);\n"
        "    static constexpr float SnowLayerHeight = 2.0f / 16.0f;\n"
        "    static void addLayerFace(std::vector<float>& vertices, float x, float y, float z,\n"
        "                             int face, TextureTile tile, float light, float height);\n",
        "private declarations")


def patch_chunk_cpp(s):
    s.replace("    if (block == Block::SunflowerTop) return TextureTile::SunflowerTop;\n"
              "    return TextureTile::Leaves;",
              "    if (block == Block::SunflowerTop) return TextureTile::SunflowerTop;\n"
              "    if (block == Block::SnowLayer) return TextureTile::SnowBlock;   // BIOME_SNOW_LAYER\n"
              "    return TextureTile::Leaves;", "textureForBlock")
    s.replace(
        "void Chunk::upload(const std::vector<float>& vertices) {",
        '''// BIOME_SNOW_LAYER: one face of a box that is only `height` tall.
void Chunk::addLayerFace(std::vector<float>& vertices, float x, float y, float z,
                         int face, TextureTile tile, float light, float height) {
    constexpr float offsets[6][4][3] = {
        {{0,0,0},{0,1,0},{0,1,1},{0,0,1}},
        {{1,0,1},{1,1,1},{1,1,0},{1,0,0}},
        {{0,1,1},{0,1,0},{1,1,0},{1,1,1}},
        {{0,0,0},{0,0,1},{1,0,1},{1,0,0}},
        {{1,0,0},{1,1,0},{0,1,0},{0,0,0}},
        {{0,0,1},{0,1,1},{1,1,1},{1,0,1}}
    };
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float uvCorners[4][2] = {
        {0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}
    };
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    const bool side = face != static_cast<int>(BlockFace::Top)
        && face != static_cast<int>(BlockFace::Bottom);
    for (int corner : order) {
        float v = uvCorners[corner][1] == 0.0f ? uv.vBottom : uv.vTop;
        // Side faces only show the bottom slice of the texture.
        if (side && uvCorners[corner][1] != 0.0f) {
            v = uv.vBottom + (uv.vTop - uv.vBottom) * height;
        }
        vertices.insert(vertices.end(), {
            x + offsets[face][corner][0],
            y + offsets[face][corner][1] * height,
            z + offsets[face][corner][2],
            uvCorners[corner][0] == 0.0f ? uv.u0 : uv.u1,
            v,
            light,
            1.0f, 1.0f, 1.0f, 0.0f
        });
    }
}

void Chunk::upload(const std::vector<float>& vertices) {''', "addLayerFace")


# ---------------------------------------------------------------------------
# World.cpp / WorldSave.cpp : no collision, generation, saving
# ---------------------------------------------------------------------------

def patch_world_cpp(s):
    s.replace("        && !isPlantBlock(block);\n}\n\nbool World::tryGetBlockAtWorld",
              "        && !isPlantBlock(block) && block != Block::SnowLayer;   // BIOME_SNOW_LAYER\n"
              "}\n\nbool World::tryGetBlockAtWorld", "isSolidAtBlock")
    s.replace(
        "void World::generateChunkData(Chunk& chunk, std::uint64_t seed,\n"
        "                              std::uint32_t generatorVersion) {",
        '''namespace {

// BIOME_SNOW_LAYER: a layer of snow on every snowy-grass column of the snowy biomes.
// Runs last, so it never covers a tree, a boulder or a cave opening.
void placeSnowLayers(Chunk& chunk, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (column.biome != BiomeType::SnowyTundra
                && column.biome != BiomeType::SnowyTaiga) continue;
            if (column.top != Block::SnowyGrass) continue;
            const int y = column.height + 1;
            if (y >= ChunkHeight) continue;
            if (chunk.get(localX, y - 1, localZ) != Block::SnowyGrass) continue;
            if (chunk.get(localX, y, localZ) != Block::Air) continue;
            chunk.set(localX, y, localZ, Block::SnowLayer);
        }
    }
}

}

void World::generateChunkData(Chunk& chunk, std::uint64_t seed,
                              std::uint32_t generatorVersion) {''', "snow layer pass")
    s.replace(
        "        placePlants(chunk, seed, grid, generatorVersion);\n    }\n}\n\nvoid World::update",
        "        placePlants(chunk, seed, grid, generatorVersion);\n    }\n"
        "    if (generatorVersion >= WorldSave::BiomeExpansion2GeneratorVersion) {\n"
        "        placeSnowLayers(chunk, grid);\n    }\n}\n\nvoid World::update",
        "snow layer call")


def patch_worldsave_cpp(s):
    s.replace("    static_cast<std::uint8_t>(Block::SunflowerTop);",
              "    static_cast<std::uint8_t>(Block::SnowLayer);", "MaximumBlockId")


# ---------------------------------------------------------------------------
# Targeting: raycast, outline, building
# ---------------------------------------------------------------------------

def patch_raycast(s):
    s.replace(
        "int sign(float value) {\n    return value > 0.0f ? 1 : value < 0.0f ? -1 : 0;\n}\n",
        '''int sign(float value) {
    return value > 0.0f ? 1 : value < 0.0f ? -1 : 0;
}

// BIOME_SNOW_LAYER: does the ray touch the lowest 2/16 of this cell between the
// distances `entry` and `exit` (where it is inside the cell)?
bool hitsSnowLayer(Vec3 origin, Vec3 direction, int voxelY, float entry, float exit,
                   BlockFace entryFace, float& hitDistance, BlockFace& hitFace) {
    constexpr float LayerHeight = 2.0f / 16.0f;
    const float bottom = static_cast<float>(voxelY);
    const float top = bottom + LayerHeight;
    float enter = entry;
    float leave = exit;
    BlockFace face = entryFace;
    if (direction.y == 0.0f) {
        if (origin.y < bottom || origin.y > top) return false;
    } else {
        const float atBottom = (bottom - origin.y) / direction.y;
        const float atTop = (top - origin.y) / direction.y;
        const float nearT = std::min(atBottom, atTop);
        const float farT = std::max(atBottom, atTop);
        if (nearT > enter) {
            enter = nearT;
            face = direction.y > 0.0f ? BlockFace::Bottom : BlockFace::Top;
        }
        leave = std::min(leave, farT);
    }
    if (enter > leave) return false;
    hitDistance = std::max(enter, 0.0f);
    hitFace = face;
    return true;
}
''', "hitsSnowLayer")
    s.replace(
        "        if (block != Block::Air) {\n"
        "            if (!enteredVoxel) return false;\n"
        "            hit = {{voxelX, voxelY, voxelZ}, previous, enteredFace, block, distance};\n"
        "            return true;\n        }\n",
        "        if (block == Block::SnowLayer) {\n"
        "            // Only the thin slab can be hit; the air above it is see-through.\n"
        "            float layerDistance = 0.0f;\n"
        "            BlockFace layerFace = enteredFace;\n"
        "            const float exitDistance = std::min({nextX, nextY, nextZ});\n"
        "            if (enteredVoxel\n"
        "                && hitsSnowLayer(origin, direction, voxelY, distance, exitDistance,\n"
        "                                 enteredFace, layerDistance, layerFace)) {\n"
        "                hit = {{voxelX, voxelY, voxelZ}, previous, layerFace, block,\n"
        "                       layerDistance};\n"
        "                return true;\n"
        "            }\n"
        "        } else if (block != Block::Air) {\n"
        "            if (!enteredVoxel) return false;\n"
        "            hit = {{voxelX, voxelY, voxelZ}, previous, enteredFace, block, distance};\n"
        "            return true;\n        }\n", "raycast hit")


def patch_outline_hpp(s):
    s.replace("    void draw(const BlockPosition& block, const Mat4& projection, const Mat4& view) const;",
              "    // `height` < 1 draws a flat box (snow layer).\n"
              "    void draw(const BlockPosition& block, const Mat4& projection, const Mat4& view,\n"
              "              float height = 1.0f) const;", "outline declaration")


def patch_outline_cpp(s):
    s.replace("void BlockOutline::draw(const BlockPosition& block, const Mat4& projection, const Mat4& view) const {",
              "void BlockOutline::draw(const BlockPosition& block, const Mat4& projection, const Mat4& view,\n"
              "                        float height) const {", "outline definition")
    s.replace("    const Mat4 model = Mat4::translationYaw(\n"
              "        {static_cast<float>(block.x), static_cast<float>(block.y), static_cast<float>(block.z)}, 0.0f);",
              "    Mat4 model = Mat4::translationYaw(\n"
              "        {static_cast<float>(block.x), static_cast<float>(block.y), static_cast<float>(block.z)}, 0.0f);\n"
              "    model.value[5] *= height;   // BIOME_SNOW_LAYER: scale the box vertically",
              "outline model")


def patch_main(s):
    s.replace("            if (!inventoryOpen && hasTarget) outline.draw(target.block, projection, view);",
              "            if (!inventoryOpen && hasTarget) {\n"
              "                outline.draw(target.block, projection, view,\n"
              "                             target.blockType == Block::SnowLayer ? 2.0f / 16.0f : 1.0f);\n"
              "            }", "outline call")
    s.replace("                const BlockPosition& buildCell = isPlantBlock(target.blockType)\n"
              "                    ? target.block : target.placement;",
              "                const BlockPosition& buildCell = (isPlantBlock(target.blockType)\n"
              "                    || target.blockType == Block::SnowLayer)\n"
              "                    ? target.block : target.placement;", "build cell")
    # A layer of snow must not stop mobs from spawning on snowy ground.
    s.replace("lowerSpace != Block::Air",
              "(lowerSpace != Block::Air && lowerSpace != Block::SnowLayer)",
              "spawn checks", expected=4)


def patch_block_interaction(s):
    s.replace(
        "// Removes the plant in this cell together with the other half of a tall plant.\n",
        '''// BIOME_SNOW_LAYER: a layer of snow cannot hang in the air.
void clearSnowLayer(World& world, int x, int y, int z) {
    Block block = Block::Air;
    if (world.tryGetBlockAtWorld(x, y, z, block) && block == Block::SnowLayer) {
        world.setBlockAtWorld(x, y, z, Block::Air);
    }
}

// Removes the plant in this cell together with the other half of a tall plant.
''', "clearSnowLayer helper")
    s.replace(
        "    Block actual = Block::Air;\n"
        "    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)\n"
        "        && isPlantBlock(actual)) {",
        "    Block actual = Block::Air;\n"
        "    // BIOME_SNOW_LAYER: breaks instantly and leaves nothing behind.\n"
        "    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)\n"
        "        && actual == Block::SnowLayer) {\n"
        "        world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air);\n"
        "        particles.spawnBurst(Block::Snow, {static_cast<float>(hit.block.x),\n"
        "                                           static_cast<float>(hit.block.y),\n"
        "                                           static_cast<float>(hit.block.z)});\n"
        "        return true;\n"
        "    }\n"
        "    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)\n"
        "        && isPlantBlock(actual)) {", "break snow layer")
    s.replace(
        "    // A plant cannot hang in the air once the block under it is gone.\n"
        "    clearPlantCell(world, hit.block.x, hit.block.y + 1, hit.block.z);\n",
        "    // A plant cannot hang in the air once the block under it is gone.\n"
        "    clearPlantCell(world, hit.block.x, hit.block.y + 1, hit.block.z);\n"
        "    clearSnowLayer(world, hit.block.x, hit.block.y + 1, hit.block.z);\n",
        "clear layer above")
    s.replace("    if (isPlantBlock(hit.blockType)) placeAt = hit.block;",
              "    if (isPlantBlock(hit.blockType) || hit.blockType == Block::SnowLayer) {\n"
              "        placeAt = hit.block;\n    }", "place over layer")
    s.replace("        || (destination != Block::Air && !isPlantBlock(destination))) {",
              "        || (destination != Block::Air && !isPlantBlock(destination)\n"
              "            && destination != Block::SnowLayer)) {", "destination check")


# ---------------------------------------------------------------------------
# Small things: items, mining speed, sound
# ---------------------------------------------------------------------------

def patch_dropped_items(s):
    s.replace("                if (!world.tryGetBlockAtWorld(x, y, z, block) || block != Block::Air) {",
              "                if (!world.tryGetBlockAtWorld(x, y, z, block)\n"
              "                    || (block != Block::Air && block != Block::SnowLayer)) {",
              "item collision")


def patch_tools(s):
    s.replace("    if (isPlantBlock(block)) return 0.03f;",
              "    if (isPlantBlock(block) || block == Block::SnowLayer) return 0.03f;",
              "snow layer mining time")


def patch_sound(s):
    s.replace("    case Block::Snow:\n    case Block::SnowyGrass:\n",
              "    case Block::Snow:\n    case Block::SnowyGrass:\n    case Block::SnowLayer:\n",
              "snow layer sound")


# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()
    src = args.root.resolve() / "src"

    targets = [
        (src / "Chunk.hpp", patch_chunk_hpp),
        (src / "Chunk.cpp", patch_chunk_cpp),
        (src / "World.cpp", patch_world_cpp),
        (src / "WorldSave.cpp", patch_worldsave_cpp),
        (src / "BlockRaycast.cpp", patch_raycast),
        (src / "BlockOutline.hpp", patch_outline_hpp),
        (src / "BlockOutline.cpp", patch_outline_cpp),
        (src / "main.cpp", patch_main),
        (src / "BlockInteraction.cpp", patch_block_interaction),
        (src / "DroppedItems.cpp", patch_dropped_items),
        (src / "Tools.cpp", patch_tools),
        (src / "SoundManager.cpp", patch_sound),
    ]

    if args.revert:
        count = 0
        for path, _fn in targets:
            backup = path.with_name(path.name + BACKUP_SUFFIX)
            if backup.exists():
                shutil.copy2(backup, path)
                print(f"restored {path.relative_to(args.root.resolve())}")
                count += 1
        print(f"{count} file(s) restored.")
        return 0

    try:
        chunk_text = (src / "Chunk.hpp").read_text(encoding="utf-8")
        if MARKER in chunk_text:
            print(f"{MARKER} is already applied - nothing to do.")
            return 0
        if "SunflowerTop = 73" not in chunk_text:
            raise PatchError("run apply_biomes_v9.py first")
        if "BIOME_EXPANSION_V9_BLOCKS" not in (src / "Inventory.cpp").read_text(encoding="utf-8"):
            raise PatchError("run apply_biomes_v9_blocks.py first")
        patches = []
        for path, fn in targets:
            patch = Patch(path)
            fn(patch)
            patches.append(patch)
    except PatchError as error:
        print(f"ERROR: {error}\nNothing was written.")
        return 1

    if args.dry_run:
        for patch in patches:
            print(f"ok (dry run): {patch.path.name}")
        print("\nAll patches apply cleanly. Nothing was written.")
        return 0

    for patch in patches:
        patch.write()
        print(f"patched {patch.path.relative_to(args.root.resolve())}")
    print(f"\nDone. Backups end in {BACKUP_SUFFIX}. No new texture needed (uses snow.png). "
          "Rebuild the game.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
