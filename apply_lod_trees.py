#!/usr/bin/env python3
"""Trees in the far (simplified) chunks: a leaf layer up to 5 blocks thick (sides drawn one block at
a time, so the leaf picture is not stretched), the underside of the leaves, the ground under the
tree and a thin trunk. Before, the canopy was one floating leaf plate with nothing under it.
This replaces buildSimplifiedMesh in Chunk.hpp as a whole, and includes the LOD light.

Run from the project root:  python3 apply_lod_trees.py          (apply)
                            python3 apply_lod_trees.py --undo   (restore)
"""
import re
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("Chunk.hpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/Chunk.hpp not found).")
path = found[0]
backup = Path(str(path) + ".before_lod_trees")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

text = path.read_text(encoding="utf-8")
if "LOD_TREES" in text:
    sys.exit("Already applied.")
pattern = re.compile(
    r"    static void buildSimplifiedMesh\(const MeshJob& job, MeshData& out\) \{\n.*?\n(?=    static constexpr int index\(int localX, int y, int localZ\) \{)",
    re.S)
text, count = pattern.subn(lambda m: r'''    static void buildSimplifiedMesh(const MeshJob& job, MeshData& out) {
        constexpr int LodStep = 2;
        constexpr int SurfaceSpan = MeshSpan;
        struct Surface {
            int height{0};
            Block block{Block::Air};
            // LOD_TREES: when the top is a tree canopy, what is under it
            bool canopy{false};
            int leafBottom{0};     // y of the lowest cell of the top leaf layer
            int groundHeight{0};   // top of the ground under the canopy (0: none found)
            Block groundBlock{Block::Air};
            bool trunk{false};     // a log stands right under the leaves
            Block trunkBlock{Block::Air};
            int localX{0};
            int localZ{0};
        };
        std::array<Surface, SurfaceSpan * SurfaceSpan> surfaces{};
        const auto cacheIndex = [](int localX, int y, int localZ) {
            return static_cast<std::size_t>(
                ((localZ + MeshBorder) * MeshSpan + localX + MeshBorder) * Height + y);
        };
        const auto surfaceIndex = [](int localX, int localZ) {
            return static_cast<std::size_t>((localZ + MeshBorder) * MeshSpan + localX + MeshBorder);
        };
        const auto passesLight = [](Block block) {
            return block == Block::Air || isPlantBlock(block) || block == Block::SnowLayer ||
                   isTurtleEgg(block); // TURTLE_EGGS
        };
        for (int localZ = -MeshBorder; localZ < Size + MeshBorder; ++localZ) {
            for (int localX = -MeshBorder; localX < Size + MeshBorder; ++localX) {
                Surface& surface = surfaces[surfaceIndex(localX, localZ)];
                for (int y = Height - 1; y >= 0; --y) {
                    const Block block = job.cache[cacheIndex(localX, y, localZ)];
                    if (passesLight(block))
                        continue;
                    surface.height = y + 1;
                    surface.block = block;
                    surface.localX = localX;
                    surface.localZ = localZ;
                    if (isLeavesBlock(block)) { // LOD_TREES: the leaf layer, the trunk and the ground
                        int bottom = y;
                        while (bottom > 0 && y - bottom < 4 &&
                               isLeavesBlock(job.cache[cacheIndex(localX, bottom - 1, localZ)])) {
                            --bottom;
                        }
                        surface.canopy = true;
                        surface.leafBottom = bottom;
                        for (int scan = bottom - 1; scan >= 0; --scan) {
                            const Block under = job.cache[cacheIndex(localX, scan, localZ)];
                            if (scan == bottom - 1 && isLogBlock(under)) {
                                surface.trunk = true;
                                surface.trunkBlock = under;
                            }
                            if (passesLight(under) || isLeavesBlock(under) || isLogBlock(under))
                                continue;
                            surface.groundHeight = scan + 1;
                            surface.groundBlock = under;
                            break;
                        }
                    }
                    break;
                }
            }
        }

        const auto groupSurface = [&surfaces, &surfaceIndex](int localX, int localZ) {
            Surface highest;
            for (int dz = 0; dz < LodStep; ++dz) {
                for (int dx = 0; dx < LodStep; ++dx) {
                    const Surface& surface = surfaces[surfaceIndex(localX + dx, localZ + dz)];
                    if (surface.height > highest.height)
                        highest = surface;
                }
            }
            return highest;
        };
        constexpr float topLight[6] = {0.82f, 0.82f, 0.95f, 0.82f, 0.82f, 0.82f};
        constexpr int faces[4] = {static_cast<int>(BlockFace::Left),
                                  static_cast<int>(BlockFace::Right),
                                  static_cast<int>(BlockFace::Back),
                                  static_cast<int>(BlockFace::Front)};
        constexpr int offsets[4][2] = {{-LodStep, 0}, {LodStep, 0}, {0, -LodStep}, {0, LodStep}};
        for (int localZ = 0; localZ < Size; localZ += LodStep) {
            for (int localX = 0; localX < Size; localX += LodStep) {
                const Surface surface = groupSurface(localX, localZ);
                if (surface.height == 0)
                    continue;
                const float worldX = static_cast<float>(job.chunkX * Size + localX);
                const float worldZ = static_cast<float>(job.chunkZ * Size + localZ);
                const int topY = surface.height;
                const int topFace = static_cast<int>(BlockFace::Top);
                // LOD_LIGHT: the light of the air above this group of columns
                float lodSky = 1.0f;
                float lodBlock = 0.0f;
                if (job.skyLight.size() == job.cache.size() &&
                    job.blockLight.size() == job.cache.size()) {
                    int bestSky = 0;
                    int bestBlock = 0;
                    const int lightY = std::min(topY, Height - 1);
                    for (int dz = 0; dz < LodStep; ++dz) {
                        for (int dx = 0; dx < LodStep; ++dx) {
                            const std::size_t at = cacheIndex(localX + dx, lightY, localZ + dz);
                            bestSky = std::max(bestSky, static_cast<int>(job.skyLight[at]));
                            bestBlock = std::max(bestBlock, static_cast<int>(job.blockLight[at]));
                        }
                    }
                    lodSky = static_cast<float>(bestSky) / 15.0f;
                    lodBlock = 8.0f * static_cast<float>(bestBlock);
                }
                const auto lodLight = [&](int face) {
                    constexpr float CaveFloor = 0.05f;
                    return topLight[face] * (CaveFloor + (1.0f - CaveFloor) * lodSky) + lodBlock;
                };
                const auto addBlockFace = [&](Block faceBlock, int face, float faceY,
                                              float faceHeight) {
                    std::vector<float>& target = faceBlock == Block::Water ? out.water : out.solid;
                    float tint[4][4] = {{1.0f, 1.0f, 1.0f, 0.0f},
                                        {1.0f, 1.0f, 1.0f, 0.0f},
                                        {1.0f, 1.0f, 1.0f, 0.0f},
                                        {1.0f, 1.0f, 1.0f, 0.0f}};
                    const bool grass = faceBlock == Block::Grass;
                    const bool foliage =
                        isLeavesBlock(faceBlock) && faceBlock != Block::PaleOakLeaves &&
                        faceBlock != Block::AzaleaLeaves &&
                        faceBlock !=
                            Block::FloweringAzaleaLeaves /* LUSH_CAVES: untinted */; // PALE_GARDEN
                    if (grass || foliage) {
                        const auto& source = foliage ? job.foliageTint : job.grassTint;
                        float average[3] = {0.0f, 0.0f, 0.0f};
                        for (int dz = 0; dz < LodStep; ++dz) {
                            for (int dx = 0; dx < LodStep; ++dx) {
                                const std::size_t at =
                                    static_cast<std::size_t>(tintIndex(localX + dx, localZ + dz));
                                for (int channel = 0; channel < 3; ++channel) {
                                    average[channel] += source[at + channel] * 0.25f;
                                }
                            }
                        }
                        const float tintMode = foliage || face == topFace ? 1.0f : 2.0f;
                        for (auto& corner : tint) {
                            corner[0] = average[0];
                            corner[1] = average[1];
                            corner[2] = average[2];
                            corner[3] = tintMode;
                        }
                    }
                    addLodFace(target, worldX, faceY, worldZ, face, cachedTexture(faceBlock, face),
                               LodStep, faceHeight, LodStep, lodLight(face), tint);
                };
                const auto addSurfaceFace = [&](int face, float faceY, float faceHeight) {
                    addBlockFace(surface.block, face, faceY, faceHeight);
                };
                // WATER_COLOR: far water sits at the same 14/16 height as the near water
                const bool lodWater = surface.block == Block::Water;
                const float lodWaterDrop =
                    lodWater ? 1.0f - waterSurfaceHeight(Block::Water) : 0.0f;
                addSurfaceFace(topFace, static_cast<float>(topY - 1), 1.0f - lodWaterDrop);

                const bool canopy = surface.canopy && isLeavesBlock(surface.block);
                if (canopy) {
                    // LOD_TREES: the underside of the leaves, the ground and the trunk below them
                    addSurfaceFace(static_cast<int>(BlockFace::Bottom),
                                   static_cast<float>(surface.leafBottom), 1.0f);
                    if (surface.groundHeight > 0 && surface.groundHeight < surface.leafBottom) {
                        addBlockFace(surface.groundBlock, topFace,
                                     static_cast<float>(surface.groundHeight - 1), 1.0f);
                        if (surface.trunk) {
                            const float trunkX =
                                static_cast<float>(job.chunkX * Size + surface.localX);
                            const float trunkZ =
                                static_cast<float>(job.chunkZ * Size + surface.localZ);
                            const float trunkHeight =
                                static_cast<float>(surface.leafBottom - surface.groundHeight);
                            const float white[4][4] = {{1.0f, 1.0f, 1.0f, 0.0f},
                                                       {1.0f, 1.0f, 1.0f, 0.0f},
                                                       {1.0f, 1.0f, 1.0f, 0.0f},
                                                       {1.0f, 1.0f, 1.0f, 0.0f}};
                            for (int side = 0; side < 4; ++side) {
                                addLodFace(out.solid, trunkX,
                                           static_cast<float>(surface.groundHeight), trunkZ,
                                           faces[side], cachedTexture(surface.trunkBlock, faces[side]),
                                           1.0f, trunkHeight, 1.0f, lodLight(faces[side]), white);
                            }
                        }
                    }
                }
                for (int side = 0; side < 4; ++side) {
                    const Surface neighbor =
                        groupSurface(localX + offsets[side][0], localZ + offsets[side][1]);
                    if (neighbor.height >= topY)
                        continue;
                    const int face = faces[side];
                    if (canopy) {
                        // one layer at a time, so the leaf texture is not stretched
                        for (int layer = std::max(surface.leafBottom, neighbor.height);
                             layer < topY; ++layer) {
                            addSurfaceFace(face, static_cast<float>(layer), 1.0f);
                        }
                    } else if (isLeavesBlock(surface.block)) {
                        // A tall LOD cliff can end in a leaf block. Stretching its cutout texture
                        // from the ground to the canopy turns the whole tree edge into a sheer,
                        // striped leaf curtain. Keep only the actual top leaf layer on the side.
                        addSurfaceFace(face, static_cast<float>(topY - 1), 1.0f);
                    } else {
                        addSurfaceFace(face, static_cast<float>(neighbor.height),
                                       static_cast<float>(topY - neighbor.height) - lodWaterDrop);
                    }
                }
            }
        }
    }

''', text)
if count != 1:
    sys.exit("buildSimplifiedMesh was not found as expected. Nothing was changed.")
shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print("patched", path)
