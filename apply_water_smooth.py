#!/usr/bin/env python3
"""WATER_SMOOTH: Minecraft-style water surface.

What it changes
  * src/Chunk.hpp : the water part of Chunk::buildMesh. Every water cell used to be a
    flat box whose height depended only on its own flow level, so a poured bucket became
    a staircase with a dark side wall at every step. Now each of the 4 corners of the
    surface gets its own height (the average of the cells that share that corner, the
    same rule Minecraft uses), so neighbouring cells meet and the surface is a smooth
    slope. Side walls are only drawn towards air / plants, never between two water cells.
    The top of every water cell uses the still-water tile (one uniform animated texture).
  * src/Chunk.cpp : adds Chunk::addWaterFace (a face with a height per corner).

Safe to run more than once. Backups: <file>.before_water_smooth
Run it from the project root:   python3 apply_water_smooth.py
"""

import sys
from pathlib import Path

MARK = "WATER_SMOOTH"


def find_root():
    here = Path(__file__).resolve().parent
    for candidate in (here, here.parent, Path.cwd()):
        if (candidate / "src" / "Chunk.hpp").exists() and (candidate / "src" / "Chunk.cpp").exists():
            return candidate
    sys.exit("Could not find src/Chunk.hpp - run this script from the project root.")


NEW_WATER_BLOCK = """                    if (isAnyWater(block)) {
                        // WATER_SMOOTH: like Minecraft, every corner of the water surface has its
                        // own height: the average of the (up to) 4 cells that share the corner.
                        // Neighbouring water cells therefore meet without steps, and no side wall
                        // is drawn between two water cells. A cell with water above it (or next to
                        // such a cell at the corner) is full height there.
                        const auto wetCell = [](Block cell) {
                            return isAnyWater(cell) || isSeagrassBlock(cell);
                        };
                        const float sourceHeight = waterSurfaceHeight(Block::Water);
                        const auto cornerHeight = [&](int cornerX, int cornerZ) -> float {
                            float sum = 0.0f;
                            float weight = 0.0f;
                            for (int i = 0; i < 4; ++i) {
                                const int sharedX = cornerX - (i & 1);
                                const int sharedZ = cornerZ - ((i >> 1) & 1);
                                if (wetCell(blockAt(sharedX, y + 1, sharedZ))) return 1.0f;
                                const Block shared = blockAt(sharedX, y, sharedZ);
                                if (wetCell(shared)) {
                                    const float h = isAnyWater(shared)
                                        ? waterSurfaceHeight(shared) : sourceHeight;
                                    if (h >= 0.8f) { sum += h * 10.0f; weight += 10.0f; }
                                    else { sum += h; weight += 1.0f; }
                                } else if (!hidesFaces[static_cast<std::size_t>(
                                               static_cast<unsigned char>(shared))]) {
                                    weight += 1.0f;   // air or a plant: counts as height 0
                                }
                            }
                            return weight > 0.0f ? sum / weight : sourceHeight;
                        };
                        const float cornerHeights[4] = {
                            cornerHeight(worldX, worldZ), cornerHeight(worldX + 1, worldZ),
                            cornerHeight(worldX, worldZ + 1), cornerHeight(worldX + 1, worldZ + 1)};
                        for (int face = 0; face < 6; ++face) {
                            const Block neighbor = blockAt(
                                worldX + directions[face][0], y + directions[face][1],
                                worldZ + directions[face][2]);
                            const bool visible = neighbor == Block::Air
                                || (isPlantBlock(neighbor) && !isSeagrassBlock(neighbor))
                                || neighbor == Block::SnowLayer;
                            if (!visible) continue;
                            const bool flat = face == static_cast<int>(BlockFace::Top)
                                || face == static_cast<int>(BlockFace::Bottom);
                            addWaterFace(waterVertices, static_cast<float>(worldX),
                                         static_cast<float>(y), static_cast<float>(worldZ),
                                         face, flat ? TextureTile::Water : TextureTile::WaterFlow,
                                         blockFaceLight(static_cast<BlockFace>(face),
                                             columnSkyLight[static_cast<std::size_t>(y)]),
                                         cornerHeights);
                        }
                        continue;
                    }

"""

DECLARATION = """    // WATER_SMOOTH: a face of a water cell with its own height at each of the 4 corners
    // (cornerHeights = {x0z0, x1z0, x0z1, x1z1}).
    static void addWaterFace(std::vector<float>& vertices, float x, float y, float z,
                             int face, TextureTile tile, float light,
                             const float* cornerHeights);
"""

NEW_FUNCTION = """
// WATER_SMOOTH: one face of a water cell. The top vertices of the cell sit at the height of
// their corner; side faces only show the matching slice of the texture.
void Chunk::addWaterFace(std::vector<float>& vertices, float x, float y, float z,
                         int face, TextureTile tile, float light,
                         const float* cornerHeights) {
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
        const float offsetX = offsets[face][corner][0];
        const float offsetY = offsets[face][corner][1];
        const float offsetZ = offsets[face][corner][2];
        const float cornerHeight = cornerHeights[(offsetZ > 0.5f ? 2 : 0)
                                                 + (offsetX > 0.5f ? 1 : 0)];
        float v = uvCorners[corner][1] == 0.0f ? uv.vBottom : uv.vTop;
        if (side && uvCorners[corner][1] != 0.0f) {
            v = uv.vBottom + (uv.vTop - uv.vBottom) * cornerHeight;
        }
        vertices.insert(vertices.end(), {
            x + offsetX,
            y + (offsetY > 0.5f ? cornerHeight : 0.0f),
            z + offsetZ,
            uvCorners[corner][0] == 0.0f ? uv.u0 : uv.u1,
            v,
            light,
            1.0f, 1.0f, 1.0f, 0.0f
        });
    }
}
"""


class PatchError(Exception):
    pass


def patch_header(text):
    if "addWaterFace" in text:
        return None   # already applied

    comment = "// WATER_GEN / WATER_FLOW: translucent faces go to their own vertex"
    c = text.find(comment)
    if c < 0:
        raise PatchError("Chunk.hpp: the water meshing block was not found (already edited?)")
    start = text.rfind("if (isAnyWater(block)) {", 0, c)
    if start < 0:
        raise PatchError("Chunk.hpp: start of the water block not found")
    start = text.rfind("\n", 0, start) + 1

    snow_comment = "// BIOME_SNOW_LAYER: a thin box; the cell above it is empty air."
    m = text.find(snow_comment, c)
    if m < 0:
        raise PatchError("Chunk.hpp: end of the water block not found")
    end = text.rfind("if (block == Block::SnowLayer) {", 0, m)
    if end < 0 or end < c:
        raise PatchError("Chunk.hpp: end of the water block not found")
    end = text.rfind("\n", 0, end) + 1

    text = text[:start] + NEW_WATER_BLOCK + text[end:]

    anchor = ("    static void addLayerFace(std::vector<float>& vertices, float x, float y, float z,\n"
              "                             int face, TextureTile tile, float light, float height);\n")
    a = text.find(anchor)
    if a < 0:
        raise PatchError("Chunk.hpp: the addLayerFace declaration was not found")
    a += len(anchor)
    return text[:a] + DECLARATION + text[a:]


def patch_source(text):
    if "Chunk::addWaterFace" in text:
        return None
    return text.rstrip("\n") + "\n" + NEW_FUNCTION


def main():
    root = find_root()
    header_path = root / "src" / "Chunk.hpp"
    source_path = root / "src" / "Chunk.cpp"
    header = header_path.read_text(encoding="utf-8")
    source = source_path.read_text(encoding="utf-8")

    try:
        new_header = patch_header(header)
        new_source = patch_source(source)
    except PatchError as error:
        sys.exit(f"{MARK}: nothing was changed. {error}")

    if new_header is None and new_source is None:
        print(f"{MARK}: already applied, nothing to do.")
        return

    for path, original, updated in ((header_path, header, new_header),
                                    (source_path, source, new_source)):
        if updated is None:
            continue
        backup = path.with_name(path.name + ".before_water_smooth")
        if not backup.exists():
            backup.write_text(original, encoding="utf-8")
        path.write_text(updated, encoding="utf-8")
        print(f"{MARK}: patched {path.relative_to(root)} (backup: {backup.name})")

    print("Now rebuild:  cmake --build build   (then pour water with the bucket again)")


if __name__ == "__main__":
    main()
