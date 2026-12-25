#include "VeilWorld.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <set>
#include <string>
#include <utility>
#include <vector>

namespace {

bool expect(bool condition, const char* message) {
    if (!condition) std::cerr << "FAIL: " << message << '\n';
    return condition;
}

}

int main() {
    bool passed = true;

    passed &= expect(veil_dim::World::isWithinBounds(-500000, -500000)
                     && veil_dim::World::isWithinBounds(499999, 499999)
                     && !veil_dim::World::isWithinBounds(500000, 0)
                     && !veil_dim::World::isWithinBounds(-500001, 0),
                     "world spans exactly one million blocks on each horizontal axis");
    passed &= expect(!veil_dim::World::isLandAt(500000, 0, 1337)
                     && veil_dim::World::biomeAt(500000, 0, 1337)
                         == veil_dim::Biome::OpenOcean,
                     "coordinates beyond the world edge are empty ocean");

    veil_dim::Chunk bounds(0, 0);
    passed &= expect(bounds.get(-1, 0, 0) == veil_dim::Block::Air
                     && bounds.get(0, veil_dim::Chunk::Height, 0)
                         == veil_dim::Block::Air,
                     "out-of-range chunk reads return air");
    passed &= expect(!bounds.set(veil_dim::Chunk::Size, 0, 0,
                                 veil_dim::Block::Veilstone),
                     "out-of-range chunk writes are rejected");

    veil_dim::Chunk first(-2, 3);
    veil_dim::Chunk second(-2, 3);
    veil_dim::World::generateChunkData(first, 77);
    veil_dim::World::generateChunkData(second, 77);
    bool deterministic = true;
    bool hasTerrain = false;
    bool hasLetterBlock = false;
    for (int y = 0; y < veil_dim::Chunk::Height; ++y) {
        for (int z = 0; z < veil_dim::Chunk::Size; ++z) {
            for (int x = 0; x < veil_dim::Chunk::Size; ++x) {
                const auto block = first.get(x, y, z);
                deterministic = deterministic && block == second.get(x, y, z);
                hasTerrain = hasTerrain || veil_dim::isSolidBlock(block);
                hasLetterBlock = hasLetterBlock || veil_dim::isEchoStone(block);
            }
        }
    }
    passed &= expect(deterministic, "same seed and coordinates generate identical chunks");
    passed &= expect(hasTerrain, "generated chunk contains solid terrain");
    passed &= expect(!hasLetterBlock,
                     "Echo Stone letters are not placed before puzzle design");

    int ancientRuinMarkers = 0;
    int treeRootBlocks = 0;
    for (int regionZ = -3; regionZ <= 3; ++regionZ) {
        for (int regionX = -3; regionX <= 3; ++regionX) {
            veil_dim::Chunk region(regionX * 8, regionZ * 8);
            veil_dim::World::generateChunkData(region, 1337);
            for (int y = 0; y < veil_dim::Chunk::Height; ++y) {
                for (int z = 0; z < veil_dim::Chunk::Size; ++z) {
                    for (int x = 0; x < veil_dim::Chunk::Size; ++x) {
                        ancientRuinMarkers += region.get(x, y, z)
                            == veil_dim::Block::VeilStair ? 1 : 0;
                        treeRootBlocks += region.get(x, y, z)
                            == veil_dim::Block::VeilRoots ? 1 : 0;
                    }
                }
            }
        }
    }
    passed &= expect(ancientRuinMarkers > 0,
                     "seeded world generates recognizable ancient ruin landmarks");
    passed &= expect(treeRootBlocks > 0,
                     "withered forest trees generate visible Veil Roots at their bases");

    int sampledWater = 0;
    int sampledColumns = 0;
    for (int chunkZ : {-12000, -64, 64, 12000}) {
        for (int chunkX : {-12000, -64, 64, 12000}) {
            veil_dim::Chunk distant(chunkX, chunkZ);
            veil_dim::World::generateChunkData(distant, 1337);
            for (int z = 0; z < veil_dim::Chunk::Size; ++z) {
                for (int x = 0; x < veil_dim::Chunk::Size; ++x) {
                    sampledWater += distant.get(x, veil_dim::World::PaleWaterLevel, z)
                        == veil_dim::Block::PaleVeilWater ? 1 : 0;
                    ++sampledColumns;
                }
            }
        }
    }
    passed &= expect(sampledWater < sampledColumns / 5,
                     "distant chunks use the same rare-water generation rules");

    std::array<bool, 7> foundBiomes{};
    int landSamples = 0;
    int legacyLandSamples = 0;
    int totalSamples = 0;
    std::array<int, 3> surfaceMaterialCounts{};
    int minimumLandHeight = veil_dim::World::SurfaceMax;
    int maximumLandHeight = veil_dim::World::SurfaceMin;
    int minimumPlainsHeight = veil_dim::World::SurfaceMax;
    int maximumPlainsHeight = veil_dim::World::SurfaceMin;
    int minimumPlainGroundHeight = veil_dim::World::SurfaceMax;
    int maximumPlainGroundHeight = veil_dim::World::SurfaceMin;
    std::vector<std::pair<int, int>> fracturedPlainsChunks;
    for (int z = -4000; z <= 4000; z += 16) {
        for (int x = -4000; x <= 4000; x += 16) {
            const auto biome = veil_dim::World::biomeAt(x, z, 1337);
            foundBiomes[static_cast<std::size_t>(biome)] = true;
            if (veil_dim::World::isLandAt(x, z, 1337)) {
                ++landSamples;
                const int surface = veil_dim::World::surfaceHeightAt(x, z, 1337);
                if (biome == veil_dim::Biome::FracturedPlains) {
                    minimumPlainsHeight = std::min(minimumPlainsHeight, surface);
                    maximumPlainsHeight = std::max(maximumPlainsHeight, surface);
                    const auto plainsMaterial =
                        veil_dim::World::surfaceMaterialAt(x, z, 1337);
                    if (plainsMaterial != veil_dim::Block::BlueVeinStone
                        && plainsMaterial != veil_dim::Block::FracturedVeilstone) {
                        minimumPlainGroundHeight = std::min(
                            minimumPlainGroundHeight, surface);
                        maximumPlainGroundHeight = std::max(
                            maximumPlainGroundHeight, surface);
                    }
                    if (fracturedPlainsChunks.size() < 24) {
                        fracturedPlainsChunks.emplace_back(x / veil_dim::Chunk::Size,
                                                           z / veil_dim::Chunk::Size);
                    }
                } else {
                    minimumLandHeight = std::min(minimumLandHeight, surface);
                    maximumLandHeight = std::max(maximumLandHeight, surface);
                    ++legacyLandSamples;
                    const auto material =
                        veil_dim::World::surfaceMaterialAt(x, z, 1337);
                    if (material == veil_dim::Block::Veilstone) {
                        ++surfaceMaterialCounts[0];
                    } else if (material == veil_dim::Block::CrackedVeilstone) {
                        ++surfaceMaterialCounts[1];
                    } else if (material == veil_dim::Block::HollowMossStone) {
                        ++surfaceMaterialCounts[2];
                    }
                }
            }
            ++totalSamples;
        }
    }
    const float landRatio = static_cast<float>(landSamples)
        / static_cast<float>(totalSamples);
    passed &= expect(std::all_of(foundBiomes.begin(), foundBiomes.end(),
                                 [](bool found) { return found; }),
                     "world seed contains ocean and all six land biomes");
    passed &= expect(landRatio > 0.95f,
                     "land overwhelmingly dominates the world");
    passed &= expect(maximumLandHeight - minimumLandHeight >= 35
                     && maximumLandHeight >= 95,
                     "land has deep valleys and high, jagged mountain peaks");
    const float veilstoneShare = static_cast<float>(surfaceMaterialCounts[0])
        / static_cast<float>(legacyLandSamples);
    passed &= expect(veilstoneShare > 0.50f,
                     "Veilstone is the dominant natural surface material");
    passed &= expect(surfaceMaterialCounts[1] > legacyLandSamples / 20
                     && surfaceMaterialCounts[2] > legacyLandSamples / 20,
                     "cracked stone and hollow moss both form substantial surface patches");
    passed &= expect(maximumPlainsHeight - minimumPlainsHeight >= 10
                     && maximumPlainsHeight - minimumPlainsHeight < 36,
                     "Fractured Plains have small hills and deep but narrow fissures");
    passed &= expect(maximumPlainGroundHeight >= 69
                     && maximumPlainGroundHeight <= 82
                     && maximumPlainGroundHeight - minimumPlainGroundHeight < 24,
                     "Fractured Plains have scattered low mountains without broad rugged terrain");

    bool foundBlueVein = false;
    for (const auto& [chunkX, chunkZ] : fracturedPlainsChunks) {
        veil_dim::Chunk plains(chunkX, chunkZ);
        veil_dim::World::generateChunkData(plains, 1337);
        for (int y = 0; y < veil_dim::Chunk::Height && !foundBlueVein; ++y) {
            for (int z = 0; z < veil_dim::Chunk::Size && !foundBlueVein; ++z) {
                for (int x = 0; x < veil_dim::Chunk::Size; ++x) {
                    if (plains.get(x, y, z) == veil_dim::Block::BlueVeinStone) {
                        foundBlueVein = true;
                        break;
                    }
                }
            }
        }
        if (foundBlueVein) break;
    }
    passed &= expect(foundBlueVein,
                     "Fractured Plains generate blue-vein blocks inside their fissures");
    const auto plainsSpawn = veil_dim::World::findSpawnPointInBiome(
        veil_dim::Biome::FracturedPlains, 1337);
    passed &= expect(plainsSpawn.has_value()
                     && veil_dim::World::biomeAt(
                            plainsSpawn->x, plainsSpawn->z, 1337)
                         == veil_dim::Biome::FracturedPlains
                     && plainsSpawn->y > veil_dim::World::PaleWaterLevel,
                     "preview can find a safe dry spawn inside Fractured Plains");
    const auto blueMountain = veil_dim::World::findBlueVeinMountain(1337);
    passed &= expect(blueMountain.has_value()
                     && veil_dim::World::biomeAt(
                            blueMountain->x, blueMountain->z, 1337)
                         == veil_dim::Biome::FracturedPlains,
                     "world seed has a blue-vein mountain landmark in Fractured Plains");
    if (blueMountain) {
        const auto chunkCoordinate = [](int coordinate) {
            const int size = veil_dim::Chunk::Size;
            return coordinate >= 0 ? coordinate / size
                : (coordinate - size + 1) / size;
        };
        int echoStoneCount = 0;
        int mountainBlueBlocks = 0;
        for (int chunkZ = chunkCoordinate(blueMountain->z - 8);
             chunkZ <= chunkCoordinate(blueMountain->z + 8); ++chunkZ) {
            for (int chunkX = chunkCoordinate(blueMountain->x - 8);
                 chunkX <= chunkCoordinate(blueMountain->x + 8); ++chunkX) {
                veil_dim::Chunk mountain(chunkX, chunkZ);
                veil_dim::World::generateChunkData(mountain, 1337);
                for (int y = 0; y < veil_dim::Chunk::Height; ++y) {
                    for (int z = 0; z < veil_dim::Chunk::Size; ++z) {
                        for (int x = 0; x < veil_dim::Chunk::Size; ++x) {
                            const auto block = mountain.get(x, y, z);
                            echoStoneCount += veil_dim::isEchoStone(block) ? 1 : 0;
                            mountainBlueBlocks += block == veil_dim::Block::BlueVeinStone
                                ? 1 : 0;
                        }
                    }
                }
            }
        }
        const int centerChunkX = chunkCoordinate(blueMountain->x);
        const int centerChunkZ = chunkCoordinate(blueMountain->z);
        veil_dim::Chunk mountainCenter(centerChunkX, centerChunkZ);
        veil_dim::World::generateChunkData(mountainCenter, 1337);
        const int localX = blueMountain->x - centerChunkX * veil_dim::Chunk::Size;
        const int localZ = blueMountain->z - centerChunkZ * veil_dim::Chunk::Size;
        passed &= expect(echoStoneCount == 1
                         && mountainCenter.get(
                                localX, blueMountain->y + 3, localZ)
                             == veil_dim::Block::EchoStoneT,
                         "the mountain contains exactly one Echo Stone T block at its core");
        passed &= expect(mountainBlueBlocks > 40,
                         "the mountain is built primarily from glowing Blue Vein Stone");
    }
    if (plainsSpawn && blueMountain) {
        const auto chunkCoordinate = [](int coordinate) {
            const int size = veil_dim::Chunk::Size;
            return coordinate >= 0 ? coordinate / size
                : (coordinate - size + 1) / size;
        };
        const float pathX = static_cast<float>(blueMountain->x - plainsSpawn->x);
        const float pathZ = static_cast<float>(blueMountain->z - plainsSpawn->z);
        const float pathLength = std::hypot(pathX, pathZ);
        std::set<std::pair<int, int>> routeChunks;
        for (float distance = 0.0f; distance <= pathLength; distance += 6.0f) {
            const float ratio = pathLength > 0.0f ? distance / pathLength : 0.0f;
            const int x = static_cast<int>(std::lround(
                static_cast<float>(plainsSpawn->x) + pathX * ratio));
            const int z = static_cast<int>(std::lround(
                static_cast<float>(plainsSpawn->z) + pathZ * ratio));
            for (int dz = -2; dz <= 2; dz += 2) {
                for (int dx = -2; dx <= 2; dx += 2) {
                    routeChunks.emplace(chunkCoordinate(x + dx),
                                        chunkCoordinate(z + dz));
                }
            }
        }

        int trailMarks = 0;
        for (const auto& [chunkX, chunkZ] : routeChunks) {
            veil_dim::Chunk trailChunk(chunkX, chunkZ);
            veil_dim::World::generateChunkData(trailChunk, 1337);
            for (int y = 0; y < veil_dim::Chunk::Height; ++y) {
                for (int z = 0; z < veil_dim::Chunk::Size; ++z) {
                    for (int x = 0; x < veil_dim::Chunk::Size; ++x) {
                        if (trailChunk.get(x, y, z)
                            != veil_dim::Block::AncientFootprints) {
                            continue;
                        }
                        const float worldX = static_cast<float>(
                            chunkX * veil_dim::Chunk::Size + x);
                        const float worldZ = static_cast<float>(
                            chunkZ * veil_dim::Chunk::Size + z);
                        const float projection = ((worldX - plainsSpawn->x) * pathX
                            + (worldZ - plainsSpawn->z) * pathZ) / pathLength;
                        const float crossTrack = std::fabs(
                            (worldX - plainsSpawn->x) * pathZ
                            - (worldZ - plainsSpawn->z) * pathX) / pathLength;
                        trailMarks += projection > 0.0f
                            && projection < pathLength - 12.0f
                            && crossTrack < 2.0f ? 1 : 0;
                    }
                }
            }
        }
        passed &= expect(trailMarks >= 2,
                         "Ancient Footprints form a trail toward the blue mountain");

        int raisedBlueOutcrops = 0;
        const int centerChunkX = chunkCoordinate(plainsSpawn->x);
        const int centerChunkZ = chunkCoordinate(plainsSpawn->z);
        for (int chunkZ = centerChunkZ - 4; chunkZ <= centerChunkZ + 4; ++chunkZ) {
            for (int chunkX = centerChunkX - 4;
                 chunkX <= centerChunkX + 4; ++chunkX) {
                veil_dim::Chunk outcropChunk(chunkX, chunkZ);
                veil_dim::World::generateChunkData(outcropChunk, 1337);
                for (int z = 0; z < veil_dim::Chunk::Size; ++z) {
                    for (int x = 0; x < veil_dim::Chunk::Size; ++x) {
                        const int worldX = chunkX * veil_dim::Chunk::Size + x;
                        const int worldZ = chunkZ * veil_dim::Chunk::Size + z;
                        const int surface = veil_dim::World::surfaceHeightAt(
                            worldX, worldZ, 1337);
                        if (veil_dim::World::biomeAt(worldX, worldZ, 1337)
                            != veil_dim::Biome::FracturedPlains) {
                            continue;
                        }
                        const int dx = worldX - blueMountain->x;
                        const int dz = worldZ - blueMountain->z;
                        if (dx * dx + dz * dz < 15 * 15) continue;
                        for (int y = surface + 1;
                             y <= surface + 3 && y < veil_dim::Chunk::Height; ++y) {
                            raisedBlueOutcrops += outcropChunk.get(x, y, z)
                                == veil_dim::Block::BlueVeinStone ? 1 : 0;
                        }
                    }
                }
            }
        }
        passed &= expect(raisedBlueOutcrops > 0,
                         "scattered blue outcrops rise above the plains surface");
    }
    passed &= expect(veil_dim::isEmissive(veil_dim::Block::BlueVeinStone)
                     && veil_dim::isFracturedPlainsBlock(
                         veil_dim::Block::AncientFootprints)
                     && veil_dim::textureFile(veil_dim::Block::BlueVeinStone)
                         == std::string("Blue_Vein_Stone.png"),
                     "Fractured Plains textures and blue emissive material are registered");

    const auto spawn = veil_dim::World::findSpawnPoint(1337);
    const auto spawnBiome = veil_dim::World::biomeAt(spawn.x, spawn.z, 1337);
    passed &= expect(spawnBiome != veil_dim::Biome::OpenOcean
                     && spawnBiome != veil_dim::Biome::HollowMarsh
                     && spawn.y > veil_dim::World::PaleWaterLevel,
                     "spawn is placed on dry ground outside the marsh");
    int spawnNeighborhoodLand = 0;
    for (int z = -16; z <= 16; z += 4) {
        for (int x = -16; x <= 16; x += 4) {
            spawnNeighborhoodLand += veil_dim::World::isLandAt(
                spawn.x + x, spawn.z + z, 1337) ? 1 : 0;
        }
    }
    passed &= expect(spawnNeighborhoodLand >= 70,
                     "spawn starts well inside a broad island, far from shoreline");

    const auto sky = veil_dim::World::skyColor();
    passed &= expect(std::isfinite(sky.r) && std::isfinite(sky.g)
                     && std::isfinite(sky.b) && sky.r < 0.3f
                     && sky.b > sky.g,
                     "sky uses a dim, muted violet palette");
    passed &= expect(veil_dim::textureFile(veil_dim::Block::EchoStoneT)
                         == std::string("Echo_Stone_T.png"),
                     "Echo Stone blocks resolve to their provided texture");
    return passed ? 0 : 1;
}
