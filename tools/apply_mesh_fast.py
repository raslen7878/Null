#!/usr/bin/env python3
"""MESH_FAST: much faster Chunk::rebuildMesh with exactly the same vertices.

- every block read goes through ONE padded copy of the chunk and its surroundings
  (direct array indexing instead of a world lookup per read);
- the sky-light grid is only filled from the sky down to the first solid block, and the
  sideways light spreading only runs on the layers that can receive light;
- ambient occlusion and smooth light of a face corner read the same 4 cells once, by
  direct indexing; layers of solid rock whose neighbours are solid are skipped;
- the texture of a block face and its UV rectangle come from tables;
- a face's 60 floats are built in a local buffer and appended at once;
- vertex vectors are pre-sized and the upload no longer copies the vertex list;
- the chunk lookup of World::rebuildMesh uses shifts instead of divisions.
The produced vertices are bit-for-bit identical to the old code.

Usage: python3 tools/apply_mesh_fast.py   (project root; the SMOOTH/FLOOD/WATER/SEAGRASS
scripts must have been applied, which they are if the game shows water and seagrass)
Idempotent; makes *.before_mesh_fast backups first.
"""
import shutil
import sys
from pathlib import Path

MARK = "MESH_FAST"

START = "    template <typename BlockLookup>\n    void rebuildMesh(const BlockLookup& getWorldBlock) {\n"
END = "        upload(vertices, waterVertices);\n    }\n"

NEW_REBUILD = """    // MESH_FAST: texture of a block face, read from a table built once.
    static TextureTile cachedTexture(Block block, int face) {
        static const std::array<TextureTile, 256 * 6> table = [] {
            std::array<TextureTile, 256 * 6> result{};
            for (int id = 0; id < 256; ++id) {
                for (int faceIndex = 0; faceIndex < 6; ++faceIndex) {
                    result[static_cast<std::size_t>(id * 6 + faceIndex)] =
                        textureForBlock(static_cast<Block>(id), faceIndex);
                }
            }
            return result;
        }();
        return table[static_cast<std::size_t>(static_cast<unsigned char>(block)) * 6
                     + static_cast<std::size_t>(face)];
    }

    // MESH_FAST: openTable()[block] is true when light can pass the block sideways.
    static const std::array<bool, 256>& openTable() {
        static const std::array<bool, 256> table = [] {
            std::array<bool, 256> result{};
            for (int id = 0; id < 256; ++id) {
                result[static_cast<std::size_t>(id)] =
                    !occludesAmbientLight(static_cast<Block>(id));
            }
            return result;
        }();
        return table;
    }

    template <typename BlockLookup>
    void rebuildMesh(const BlockLookup& getWorldBlock) {
        std::vector<float> vertices;
        std::vector<float> waterVertices;   // WATER_GEN
        // MESH_FAST: reuse the size of the previous meshes to avoid regrowing the vectors.
        static thread_local std::size_t solidReserve = 0;
        static thread_local std::size_t waterReserve = 0;
        vertices.reserve(solidReserve);
        waterVertices.reserve(waterReserve);
        constexpr int directions[6][3] = {
            {-1, 0, 0}, {1, 0, 0}, {0, 1, 0},
            {0, -1, 0}, {0, 0, -1}, {0, 0, 1}
        };
        std::array<float, Height> columnSkyLight{};
        // SMOOTH_SKY_LIGHT / FLOOD_SKY_LIGHT: sky light for this chunk plus a LightBorder
        // wide margin; light spreads sideways (and into caves) losing LightFalloff per block.
        constexpr int LightBorder = 4;
        constexpr float LightFalloff = 0.12f;
        constexpr int LightSpan = Size + 2 * LightBorder;
        const std::size_t gridCells =
            static_cast<std::size_t>(LightSpan) * LightSpan * Height;
        // MESH_FAST: one padded copy of the blocks (cache) next to the light grid.
        static thread_local std::vector<Block> cache;
        static thread_local std::vector<float> skyGrid;
        cache.resize(gridCells);
        skyGrid.assign(gridCells, 0.0f);
        const auto skyIndex = [](int lx, int cellY, int lz) {
            return static_cast<std::size_t>(
                ((lz + LightBorder) * LightSpan + (lx + LightBorder)) * Height + cellY);
        };
        const std::array<bool, 256>& open = openTable();
        const auto isOpen = [&open](Block block) {
            return open[static_cast<std::size_t>(static_cast<unsigned char>(block))];
        };

        // 1. Copy the surroundings once. Inside the chunk straight from the storage.
        for (int lz = -LightBorder; lz < Size + LightBorder; ++lz) {
            for (int lx = -LightBorder; lx < Size + LightBorder; ++lx) {
                Block* column = &cache[skyIndex(lx, 0, lz)];
                if (lx >= 0 && lx < Size && lz >= 0 && lz < Size) {
                    for (int cellY = 0; cellY < Height; ++cellY) {
                        column[cellY] = blocks[static_cast<std::size_t>(index(lx, cellY, lz))];
                    }
                } else {
                    const int borderX = x * Size + lx;
                    const int borderZ = z * Size + lz;
                    for (int cellY = 0; cellY < Height; ++cellY) {
                        column[cellY] = getWorldBlock(borderX, cellY, borderZ);
                    }
                }
            }
        }

        // 2. Sky light from above. Below the first solid block it is 0 (the grid starts
        //    zeroed), so each column only runs from the sky down to that block.
        int lowestSource = Height;
        for (int lz = -LightBorder; lz < Size + LightBorder; ++lz) {
            for (int lx = -LightBorder; lx < Size + LightBorder; ++lx) {
                const Block* column = &cache[skyIndex(lx, 0, lz)];
                float* sky = &skyGrid[skyIndex(lx, 0, lz)];
                float incoming = 1.0f;
                for (int cellY = Height - 1; cellY >= 0 && incoming > 0.0f; --cellY) {
                    sky[cellY] = incoming;
                    if (isOpen(column[cellY]) && cellY < lowestSource) lowestSource = cellY;
                    incoming = skyLightAfterBlock(column[cellY], incoming);
                }
            }
        }

        // 3. Light spreading sideways. It can move down by one layer per pass, so the
        //    layers below (lowestSource - LightBorder) never receive any light.
        {
            const int floodStart = std::max(0, lowestSource - LightBorder - 1);
            const std::size_t strideX = Height;
            const std::size_t strideZ = static_cast<std::size_t>(LightSpan) * Height;
            for (int pass = 0; pass < LightBorder; ++pass) {
                for (int lz = -LightBorder + 1; lz < Size + LightBorder - 1; ++lz) {
                    for (int lx = -LightBorder + 1; lx < Size + LightBorder - 1; ++lx) {
                        for (int cellY = floodStart; cellY < Height; ++cellY) {
                            const std::size_t at = skyIndex(lx, cellY, lz);
                            if (!isOpen(cache[at]) || skyGrid[at] >= 1.0f) continue;
                            float best = skyGrid[at];
                            const std::size_t around[4] = {
                                at - strideX, at + strideX, at - strideZ, at + strideZ};
                            for (const std::size_t n : around) {
                                if (isOpen(cache[n]) && skyGrid[n] - LightFalloff > best) {
                                    best = skyGrid[n] - LightFalloff;
                                }
                            }
                            if (cellY > 0 && isOpen(cache[at - 1])
                                && skyGrid[at - 1] - LightFalloff > best) {
                                best = skyGrid[at - 1] - LightFalloff;
                            }
                            if (cellY + 1 < Height && isOpen(cache[at + 1])
                                && skyGrid[at + 1] - LightFalloff > best) {
                                best = skyGrid[at + 1] - LightFalloff;
                            }
                            skyGrid[at] = best;
                        }
                    }
                }
            }
        }

        // MESH_FAST: cache index step of one block in each direction (x, y, z).
        const std::ptrdiff_t axisStep[3] = {
            static_cast<std::ptrdiff_t>(Height), 1,
            static_cast<std::ptrdiff_t>(LightSpan) * Height};
        const std::ptrdiff_t faceStep[6] = {-axisStep[0], axisStep[0], axisStep[1],
                                            -axisStep[1], -axisStep[2], axisStep[2]};
        // For each face corner: the cell in front of it and the 3 cells that touch the
        // corner (two sides and the diagonal), as steps in the cache.
        struct CornerDelta {
            std::ptrdiff_t center;
            std::ptrdiff_t sideA;
            std::ptrdiff_t sideB;
            std::ptrdiff_t diagonal;
        };
        static const std::array<CornerDelta, 24> cornerDeltas = [&] {
            std::array<CornerDelta, 24> result{};
            for (int face = 0; face < 6; ++face) {
                for (int corner = 0; corner < 4; ++corner) {
                    const int axis = face / 2;
                    const int tangentA = (axis + 1) % 3;
                    const int tangentB = (axis + 2) % 3;
                    const std::ptrdiff_t directionA =
                        FaceCornerOffsets[face][corner][tangentA] > 0.5f ? 1 : -1;
                    const std::ptrdiff_t directionB =
                        FaceCornerOffsets[face][corner][tangentB] > 0.5f ? 1 : -1;
                    const std::ptrdiff_t stepA = directionA * axisStep[tangentA];
                    const std::ptrdiff_t stepB = directionB * axisStep[tangentB];
                    result[static_cast<std::size_t>(face * 4 + corner)] = {
                        faceStep[face], faceStep[face] + stepA, faceStep[face] + stepB,
                        faceStep[face] + stepA + stepB};
                }
            }
            return result;
        }();
        // MESH_FAST: how many layers from the bottom are blocks that hide the faces of their
        // neighbours, for every column of the chunk and its 1-block ring.
        static const std::array<bool, 256> hidesFaces = [] {
            std::array<bool, 256> result{};
            for (int id = 0; id < 256; ++id) {
                const Block other = static_cast<Block>(id);
                result[static_cast<std::size_t>(id)] = !(other == Block::Air
                    || isPlantBlock(other) || other == Block::Water
                    || other == Block::Glass || other == Block::SnowLayer);
            }
            return result;
        }();
        constexpr int PrefixSpan = Size + 2;
        std::array<int, PrefixSpan * PrefixSpan> solidPrefix{};
        for (int lz = -1; lz <= Size; ++lz) {
            for (int lx = -1; lx <= Size; ++lx) {
                const Block* column = &cache[skyIndex(lx, 0, lz)];
                int layers = 0;
                while (layers < Height
                       && hidesFaces[static_cast<std::size_t>(
                              static_cast<unsigned char>(column[layers]))]) {
                    ++layers;
                }
                solidPrefix[static_cast<std::size_t>((lz + 1) * PrefixSpan + (lx + 1))] = layers;
            }
        }
        const auto prefixAt = [&solidPrefix](int lx, int lz) {
            return solidPrefix[static_cast<std::size_t>((lz + 1) * PrefixSpan + (lx + 1))];
        };

        // Block at world coordinates: from the cache when inside it, else the real lookup.
        const auto blockAt = [&](int worldX, int cellY, int worldZ) -> Block {
            const int lx = worldX - x * Size;
            const int lz = worldZ - z * Size;
            if (cellY < 0 || cellY >= Height || lx < -LightBorder || lx >= Size + LightBorder
                || lz < -LightBorder || lz >= Size + LightBorder) {
                return getWorldBlock(worldX, cellY, worldZ);
            }
            return cache[skyIndex(lx, cellY, lz)];
        };
        const auto skyAt = [&](int lx, int cellY, int lz) -> float {
            if (cellY >= Height) return 1.0f;
            if (cellY < 0) return 0.0f;
            constexpr int lowest = -LightBorder;
            constexpr int highest = Size + LightBorder - 1;
            lx = lx < lowest ? lowest : (lx > highest ? highest : lx);
            lz = lz < lowest ? lowest : (lz > highest ? highest : lz);
            return skyGrid[skyIndex(lx, cellY, lz)];
        };
        // Average the sky light of the 4 cells in front of a face corner,
        // ignoring cells that are solid.
        const auto smoothSky = [&](int face, int corner, int lx, int cellY, int lz) {
            constexpr int faceNormals[6][3] = {
                {-1, 0, 0}, {1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, -1}, {0, 0, 1}
            };
            const int axis = face / 2;
            const int tA = (axis + 1) % 3;
            const int tB = (axis + 2) % 3;
            const int base[3] = {lx + faceNormals[face][0], cellY + faceNormals[face][1],
                                 lz + faceNormals[face][2]};
            const int dA = FaceCornerOffsets[face][corner][tA] > 0.5f ? 1 : -1;
            const int dB = FaceCornerOffsets[face][corner][tB] > 0.5f ? 1 : -1;
            float sum = 0.0f;
            int count = 0;
            for (int a = 0; a <= 1; ++a) {
                for (int b = 0; b <= 1; ++b) {
                    int c[3] = {base[0], base[1], base[2]};
                    c[tA] += a * dA;
                    c[tB] += b * dB;
                    const bool center = (a == 0 && b == 0);
                    if (center || !occludesAmbientLight(blockAt(
                            x * Size + c[0], c[1], z * Size + c[2]))) {
                        sum += skyAt(c[0], c[1], c[2]);
                        ++count;
                    }
                }
            }
            return sum / static_cast<float>(count);
        };

        for (int localZ = 0; localZ < Size; ++localZ) {
            for (int localX = 0; localX < Size; ++localX) {
                const int worldX = x * Size + localX;
                const int worldZ = z * Size + localZ;
                const Block* column = &cache[skyIndex(localX, 0, localZ)];
                // Light that enters each cell from above (zero below the first solid block).
                {
                    float incomingLight = 1.0f;
                    int cellY = Height - 1;
                    for (; cellY >= 0 && incomingLight > 0.0f; --cellY) {
                        columnSkyLight[static_cast<std::size_t>(cellY)] = incomingLight;
                        incomingLight = skyLightAfterBlock(column[cellY], incomingLight);
                    }
                    for (; cellY >= 0; --cellY) {
                        columnSkyLight[static_cast<std::size_t>(cellY)] = 0.0f;
                    }
                }
                int topCell = Height - 1;
                while (topCell >= 0 && column[topCell] == Block::Air) --topCell;
                // Layers 1 .. minPrefix-2 are solid rock whose 6 neighbours are solid: no faces.
                const int minPrefix = std::min({prefixAt(localX, localZ),
                                                prefixAt(localX - 1, localZ),
                                                prefixAt(localX + 1, localZ),
                                                prefixAt(localX, localZ - 1),
                                                prefixAt(localX, localZ + 1)});
                const int skipTo = std::max(1, minPrefix - 1);
                const std::size_t columnBase = skyIndex(localX, 0, localZ);
                for (int y = 0; y <= topCell; ++y) {
                    if (y == 1 && skipTo > 1) {
                        y = skipTo;
                        if (y > topCell) break;
                    }
                    const Block block = column[y];
                    if (block == Block::Air) continue;
                    if (isPlantBlock(block)) {
                        float tint[4];
                        plantTint(block, localX, localZ, tint);
                        addPlant(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                 blockFaceLight(BlockFace::Top,
                                     columnSkyLight[static_cast<std::size_t>(y)]),
                                 tint);
                        continue;
                    }

                    if (block == Block::Water) {
                        // WATER_GEN: translucent faces go to their own vertex list.
                        const bool covered =
                            blockAt(worldX, y + 1, worldZ) == Block::Water;
                        const float waterHeight = covered ? 1.0f : 14.0f / 16.0f;
                        for (int face = 0; face < 6; ++face) {
                            const Block neighbor = blockAt(
                                worldX + directions[face][0], y + directions[face][1],
                                worldZ + directions[face][2]);
                            if (!(neighbor == Block::Air
                                  || (isPlantBlock(neighbor) && !isSeagrassBlock(neighbor))
                                  || neighbor == Block::SnowLayer)) continue;   // SEAGRASS
                            addLayerFace(waterVertices, static_cast<float>(worldX),
                                         static_cast<float>(y), static_cast<float>(worldZ),
                                         face, TextureTile::Water,
                                         blockFaceLight(static_cast<BlockFace>(face),
                                             columnSkyLight[static_cast<std::size_t>(y)]),
                                         waterHeight);
                        }
                        continue;
                    }

                    if (block == Block::SnowLayer) {
                        // BIOME_SNOW_LAYER: a thin box; the cell above it is empty air.
                        const auto seeThrough = [](Block other) {
                            return other == Block::Air || isPlantBlock(other)
                                || other == Block::Glass;
                        };
                        for (int face = 0; face < 6; ++face) {
                            const Block neighbor = blockAt(
                                worldX + directions[face][0], y + directions[face][1],
                                worldZ + directions[face][2]);
                            const bool visible = face == static_cast<int>(BlockFace::Top)
                                ? (seeThrough(neighbor) || isLeavesBlock(neighbor)
                                   || neighbor == Block::SnowLayer)
                                : seeThrough(neighbor);
                            if (!visible) continue;
                            addLayerFace(vertices, static_cast<float>(worldX),
                                         static_cast<float>(y), static_cast<float>(worldZ),
                                         face, cachedTexture(block, face),
                                         blockFaceLight(static_cast<BlockFace>(face),
                                             columnSkyLight[static_cast<std::size_t>(y)]),
                                         SnowLayerHeight);
                        }
                        continue;
                    }

                    // Regular block. Away from the top and bottom layers the neighbours and the
                    // light are read straight from the cache.
                    const bool nearEdge = y < 1 || y > Height - 2;
                    const std::ptrdiff_t here = static_cast<std::ptrdiff_t>(columnBase)
                        + static_cast<std::ptrdiff_t>(y);
                    for (int face = 0; face < 6; ++face) {
                        const Block neighbor = nearEdge
                            ? blockAt(worldX + directions[face][0], y + directions[face][1],
                                      worldZ + directions[face][2])
                            : cache[static_cast<std::size_t>(here + faceStep[face])];
                        // Glass is see-through: the faces behind it must be drawn.
                        if (neighbor == Block::Air || isPlantBlock(neighbor)
                            || neighbor == Block::Water   // WATER_GEN
                            || (neighbor == Block::Glass && block != Block::Glass)
                            || (neighbor == Block::SnowLayer
                                && face != static_cast<int>(BlockFace::Top))) {
                            float cornerLight[4];
                            if (nearEdge) {
                                for (int corner = 0; corner < 4; ++corner) {
                                    cornerLight[corner] = blockFaceLight(
                                        static_cast<BlockFace>(face),
                                        smoothSky(face, corner, localX, y, localZ))
                                        * cornerOcclusion(blockAt, worldX, y,
                                                          worldZ, face, corner);
                                }
                            } else {
                                // Same maths as smoothSky() and cornerOcclusion(), sharing the
                                // 3 neighbouring cells of each corner.
                                constexpr float Levels[4] = {0.50f, 0.68f, 0.84f, 1.0f};
                                for (int corner = 0; corner < 4; ++corner) {
                                    const CornerDelta& delta = cornerDeltas[
                                        static_cast<std::size_t>(face * 4 + corner)];
                                    const std::size_t sideA =
                                        static_cast<std::size_t>(here + delta.sideA);
                                    const std::size_t sideB =
                                        static_cast<std::size_t>(here + delta.sideB);
                                    const std::size_t diagonal =
                                        static_cast<std::size_t>(here + delta.diagonal);
                                    const bool solidA = !isOpen(cache[sideA]);
                                    const bool solidB = !isOpen(cache[sideB]);
                                    const bool solidDiagonal = !isOpen(cache[diagonal]);
                                    float sum = skyGrid[static_cast<std::size_t>(
                                        here + delta.center)];
                                    int count = 1;
                                    if (!solidB) { sum += skyGrid[sideB]; ++count; }
                                    if (!solidA) { sum += skyGrid[sideA]; ++count; }
                                    if (!solidDiagonal) { sum += skyGrid[diagonal]; ++count; }
                                    const int level = (solidA && solidB) ? 0
                                        : 3 - (static_cast<int>(solidA) + static_cast<int>(solidB)
                                               + static_cast<int>(solidDiagonal));
                                    cornerLight[corner] = blockFaceLight(
                                        static_cast<BlockFace>(face),
                                        sum / static_cast<float>(count)) * Levels[level];
                                }
                            }
                            float cornerTint[4][4];
                            for (int corner = 0; corner < 4; ++corner) {
                                faceCornerTint(block, face, corner, localX, localZ,
                                               cornerTint[corner]);
                            }
                            addFace(vertices, static_cast<float>(worldX), static_cast<float>(y),
                                    static_cast<float>(worldZ), face,
                                    cachedTexture(block, face), cornerLight, cornerTint);
                        }
                    }
                }
            }
        }
        solidReserve = std::max(solidReserve, vertices.size());
        waterReserve = std::max(waterReserve, waterVertices.size());
        upload(vertices, waterVertices);
    }
"""

ADDFACE_EDITS = [
    ("    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(tileIndex);\n"
     "    constexpr float uvCorners[4][2] = {\n"
     "        {0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}\n"
     "    };\n\n"
     "    for (int corner : order) {\n"
     "        vertices.insert(vertices.end(), {\n"
     "            x + offsets[face][corner][0],\n"
     "            y + offsets[face][corner][1],\n"
     "            z + offsets[face][corner][2],\n"
     "            uvCorners[corner][0] == 0.0f ? uv.u0 : uv.u1,\n"
     "            uvCorners[corner][1] == 0.0f ? uv.vBottom : uv.vTop,\n"
     "            cornerLight[corner],\n"
     "            cornerTint[corner][0], cornerTint[corner][1],\n"
     "            cornerTint[corner][2], cornerTint[corner][3]\n"
     "        });\n"
     "    }\n"
     "}\n",
     "    // MESH_FAST: UV rectangles come from a table built once.\n"
     "    constexpr int TileCount = TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows;\n"
     "    static const std::array<AtlasUvRect, TileCount> uvTable = [] {\n"
     "        std::array<AtlasUvRect, TileCount> table{};\n"
     "        for (int index = 0; index < TileCount; ++index) {\n"
     "            table[static_cast<std::size_t>(index)] = TextureAtlasLayout::blockTileUv(index);\n"
     "        }\n"
     "        return table;\n"
     "    }();\n"
     "    const AtlasUvRect uv = (tileIndex >= 0 && tileIndex < TileCount)\n"
     "        ? uvTable[static_cast<std::size_t>(tileIndex)]\n"
     "        : TextureAtlasLayout::blockTileUv(tileIndex);\n"
     "    constexpr float uvCorners[4][2] = {\n"
     "        {0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}\n"
     "    };\n\n"
     "    // The 6 vertices are built in a local buffer and appended at once.\n"
     "    float buffer[60];\n"
     "    float* out = buffer;\n"
     "    for (int corner : order) {\n"
     "        out[0] = x + offsets[face][corner][0];\n"
     "        out[1] = y + offsets[face][corner][1];\n"
     "        out[2] = z + offsets[face][corner][2];\n"
     "        out[3] = uvCorners[corner][0] == 0.0f ? uv.u0 : uv.u1;\n"
     "        out[4] = uvCorners[corner][1] == 0.0f ? uv.vBottom : uv.vTop;\n"
     "        out[5] = cornerLight[corner];\n"
     "        out[6] = cornerTint[corner][0];\n"
     "        out[7] = cornerTint[corner][1];\n"
     "        out[8] = cornerTint[corner][2];\n"
     "        out[9] = cornerTint[corner][3];\n"
     "        out += 10;\n"
     "    }\n"
     "    vertices.insert(vertices.end(), buffer, buffer + 60);\n"
     "}\n"),
]

UPLOAD_EDITS = [
    ("    std::vector<float> vertices = solid;\n", ""),
    ("    vertices.insert(vertices.end(), water.begin(), water.end());\n", ""),
    ("    glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),\n"
     "                 vertices.empty() ? nullptr : vertices.data(), GL_STATIC_DRAW);\n",
     "    // MESH_FAST: solid and water vertices go straight into one buffer (no copy).\n"
     "    glBufferData(GL_ARRAY_BUFFER,\n"
     "                 static_cast<GLsizeiptr>((solid.size() + water.size()) * sizeof(float)),\n"
     "                 nullptr, GL_STATIC_DRAW);\n"
     "    if (!solid.empty()) {\n"
     "        glBufferSubData(GL_ARRAY_BUFFER, 0,\n"
     "                        static_cast<GLsizeiptr>(solid.size() * sizeof(float)), solid.data());\n"
     "    }\n"
     "    if (!water.empty()) {\n"
     "        glBufferSubData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(solid.size() * sizeof(float)),\n"
     "                        static_cast<GLsizeiptr>(water.size() * sizeof(float)), water.data());\n"
     "    }\n"),
]

LOOKUP_OLD = """        const int offsetX = floorDivide(worldX - baseX, Chunk::Size);
        const int offsetZ = floorDivide(worldZ - baseZ, Chunk::Size);
        if (offsetX < 0 || offsetX > 2 || offsetZ < 0 || offsetZ > 2) return Block::Air;
        const Chunk* other = around[offsetZ][offsetX];
        if (other == nullptr) return Block::Air;
        return other->get(worldX - (baseX + offsetX * Chunk::Size), y,
                          worldZ - (baseZ + offsetZ * Chunk::Size));
"""
LOOKUP_NEW = """        // MESH_FAST: Chunk::Size is 16, so a shift is a floor division by 16 and a mask is
        // the matching remainder (also for negative offsets).
        static_assert(Chunk::Size == 16, "the lookup below assumes 16-block chunks");
        const int relativeX = worldX - baseX;
        const int relativeZ = worldZ - baseZ;
        const int offsetX = relativeX >> 4;
        const int offsetZ = relativeZ >> 4;
        if (offsetX < 0 || offsetX > 2 || offsetZ < 0 || offsetZ > 2) return Block::Air;
        const Chunk* other = around[offsetZ][offsetX];
        if (other == nullptr) return Block::Air;
        return other->get(relativeX & 15, y, relativeZ & 15);
"""


def main():
    hpp, cpp, world = Path("src/Chunk.hpp"), Path("src/Chunk.cpp"), Path("src/World.cpp")
    for path in (hpp, cpp, world):
        if not path.exists():
            print("ERROR: missing", path, "(run from the project root)")
            return 1
    hpp_text, cpp_text, world_text = hpp.read_text(), cpp.read_text(), world.read_text()
    if MARK in hpp_text:
        print("Already applied, nothing to do.")
        return 0
    if hpp_text.count(START) != 1 or hpp_text.count(END) != 1:
        print("ERROR: rebuildMesh anchors not found exactly once in Chunk.hpp")
        return 1
    for old, _ in UPLOAD_EDITS + ADDFACE_EDITS:
        if cpp_text.count(old) != 1:
            print("ERROR: upload anchor not found exactly once in Chunk.cpp:", old.strip()[:60])
            return 1
    for needed in ("FLOOD_SKY_LIGHT", "SMOOTH_SKY_LIGHT", "WATER_GEN", "SEAGRASS"):
        if needed not in hpp_text:
            print("ERROR: Chunk.hpp lacks", needed, "- apply the earlier scripts first")
            return 1
    lookup_ok = world_text.count(LOOKUP_OLD) == 1
    begin = hpp_text.index(START)
    finish = hpp_text.index(END) + len(END)
    if finish <= begin:
        print("ERROR: anchors in the wrong order")
        return 1
    for path in (hpp, cpp) + ((world,) if lookup_ok else ()):
        backup = Path(str(path) + ".before_mesh_fast")
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)
    hpp.write_text(hpp_text[:begin] + NEW_REBUILD + hpp_text[finish:])
    for old, new in UPLOAD_EDITS + ADDFACE_EDITS:
        cpp_text = cpp_text.replace(old, new, 1)
    cpp.write_text(cpp_text)
    if lookup_ok:
        world.write_text(world_text.replace(LOOKUP_OLD, LOOKUP_NEW, 1))
    else:
        print("note: the chunk lookup in World.cpp was not found; skipped (the gain is a little smaller)")
    for path in (hpp, cpp):
        if MARK not in path.read_text():
            for other in (hpp, cpp, world):
                backup = Path(str(other) + ".before_mesh_fast")
                if backup.exists():
                    shutil.copy2(backup, other)
            print("ERROR: verification failed, backups restored")
            return 1
    print("Fast meshing applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
