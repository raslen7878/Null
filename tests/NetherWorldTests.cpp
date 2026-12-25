#include "NetherWorld.hpp"
#include "NetherTextureAtlas.hpp"

#include <iostream>

namespace {

bool expect(bool condition, const char* message) {
    if (!condition) std::cerr << "FAIL: " << message << '\n';
    return condition;
}

}

int main() {
    bool passed = true;
    nether::World world(937);
    nether::Chunk first(0, 0);
    nether::Chunk repeated(0, 0);
    nether::Chunk otherSeed(0, 0);

    nether::World::generateChunkData(first, world.seed());
    nether::World::generateChunkData(repeated, world.seed());
    nether::World::generateChunkData(otherSeed, world.seed() + 1);

    bool differsBySeed = false;
    for (int y = 0; y < nether::Chunk::Height; ++y) {
        for (int z = 0; z < nether::Chunk::Size; ++z) {
            for (int x = 0; x < nether::Chunk::Size; ++x) {
                const nether::Block block = first.get(x, y, z);
                passed &= expect(block == repeated.get(x, y, z),
                                 "the same seed generates identical Nether chunks");
                differsBySeed = differsBySeed
                    || block != otherSeed.get(x, y, z);
                if (y == 0 || y == nether::Chunk::Height - 1) {
                    passed &= expect(block == nether::Block::Bedrock,
                                     "Nether chunks have a bedrock floor and ceiling");
                }
            }
        }
    }
    passed &= expect(differsBySeed, "different seeds generate different caves");

    long airInCavern = 0;
    long cavernBlocks = 0;
    long lavaBlocks = 0;
    long solidAboveLava = 0;
    long columnsAboveLava = 0;
    bool foundQuartz = false;
    bool foundGold = false;
    bool foundGlowstone = false;
    bool foundSoul = false;
    bool foundGravel = false;
    bool foundValley = false;
    bool foundWastes = false;
    bool valleyHasGlowstoneOrGravel = false;
    bool foundDeltas = false;
    bool foundBasalt = false;
    bool foundBlackstone = false;
    bool foundWastesBlackstone = false;
    bool foundDebris = false;
    bool debrisOutOfRange = false;
    bool foundMagma = false;
    bool magmaOutOfRange = false;
    bool basaltOutsideDeltas = false;
    bool deltasHaveOtherBiomeBlocks = false;
    long deltaSurfaces = 0;
    long deltaShellSurfaces = 0;
    bool foundWarped = false;
    bool foundStem = false;
    bool foundWart = false;
    bool foundShroomlight = false;
    bool foundFungus = false;
    bool foundRoots = false;
    bool foundSprouts = false;
    bool foundVineTip = false;
    bool nyliumOutsideWarped = false;
    bool plantOnWrongGround = false;
    bool stemOnNothing = false;
    long warpedSurfaces = 0;
    long warpedNyliumSurfaces = 0;
    long valleySurfaces = 0;
    long valleySoilSurfaces = 0;
    bool airBelowLavaSea = false;
    bool lavaAboveSea = false;
    bool glowstoneHangsFromCeiling = true;
    for (int chunkZ = -3; chunkZ <= 3; ++chunkZ) {
        for (int chunkX = -3; chunkX <= 3; ++chunkX) {
            nether::Chunk sample(chunkX, chunkZ);
            nether::World::generateChunkData(sample, world.seed());
            for (int z = 0; z < nether::Chunk::Size; ++z) {
                for (int x = 0; x < nether::Chunk::Size; ++x) {
                    const bool valley = nether::World::biomeAt(
                        chunkX * nether::Chunk::Size + x,
                        chunkZ * nether::Chunk::Size + z, world.seed())
                        == nether::Biome::SoulSandValley;
                    const bool deltas = nether::World::biomeAt(
                        chunkX * nether::Chunk::Size + x,
                        chunkZ * nether::Chunk::Size + z, world.seed())
                        == nether::Biome::BasaltDeltas;
                    const bool warpedColumn = nether::World::biomeAt(
                        chunkX * nether::Chunk::Size + x,
                        chunkZ * nether::Chunk::Size + z, world.seed())
                        == nether::Biome::WarpedForest;
                    const bool wastesColumn = nether::World::biomeAt(
                        chunkX * nether::Chunk::Size + x,
                        chunkZ * nether::Chunk::Size + z, world.seed())
                        == nether::Biome::NetherWastes;
                    foundValley = foundValley || valley;
                    foundDeltas = foundDeltas || deltas;
                    foundWarped = foundWarped || warpedColumn;
                    foundWastes = foundWastes || (!valley && !deltas && !warpedColumn);
                    for (int y = 0; y < nether::Chunk::Height; ++y) {
                        const nether::Block block = sample.get(x, y, z);
                        foundGravel = foundGravel || block == nether::Block::Gravel;
                        foundStem = foundStem || block == nether::Block::WarpedStem;
                        foundWart = foundWart || block == nether::Block::WarpedWartBlock;
                        foundShroomlight = foundShroomlight
                            || block == nether::Block::Shroomlight;
                        foundFungus = foundFungus || block == nether::Block::WarpedFungus;
                        foundRoots = foundRoots || block == nether::Block::WarpedRoots;
                        foundSprouts = foundSprouts
                            || block == nether::Block::NetherSprouts;
                        foundVineTip = foundVineTip
                            || block == nether::Block::TwistingVines;
                        if (block == nether::Block::WarpedNylium && !warpedColumn) {
                            nyliumOutsideWarped = true;
                        }
                        if (nether::isPlant(block) && block != nether::Block::SoulFire) {
                            const nether::Block below = sample.get(x, y - 1, z);
                            if (below != nether::Block::WarpedNylium
                                && below != nether::Block::CrimsonNylium
                                && below != nether::Block::TwistingVinesPlant) {
                                plantOnWrongGround = true;
                            }
                        }
                        if (block == nether::Block::WarpedStem) {
                            // A stem always stands on the ground or on more stem.
                            const nether::Block below = sample.get(x, y - 1, z);
                            if (y > 0 && below != nether::Block::WarpedStem
                                && !nether::isSolidBlock(below)) {
                                stemOnNothing = true;
                            }
                        }
                        if (warpedColumn && y > nether::World::LavaSeaLevel
                            && (block == nether::Block::WarpedNylium
                                || block == nether::Block::Netherrack)
                            && (sample.get(x, y + 1, z) == nether::Block::Air
                                || nether::isPlant(sample.get(x, y + 1, z)))) {
                            ++warpedSurfaces;
                            if (block == nether::Block::WarpedNylium) ++warpedNyliumSurfaces;
                        }
                        foundBasalt = foundBasalt || block == nether::Block::Basalt;
                        foundBlackstone = foundBlackstone
                            || block == nether::Block::Blackstone;
                        if (!deltas && block == nether::Block::Basalt) {
                            basaltOutsideDeltas = true;
                        }
                        if (block == nether::Block::Blackstone && wastesColumn) {
                            foundWastesBlackstone = true;
                        }
                        if (block == nether::Block::AncientDebris) {
                            foundDebris = true;
                            if (y < 8 || y > 24) debrisOutOfRange = true;
                        }
                        if (block == nether::Block::MagmaBlock) {
                            foundMagma = true;
                            if (y < nether::World::LavaSeaLevel - 4
                                || y > nether::World::LavaSeaLevel + 2) {
                                magmaOutOfRange = true;
                            }
                        }
                        if (deltas && (block == nether::Block::Glowstone
                                       || block == nether::Block::Gravel
                                       || block == nether::Block::SoulSand
                                       || block == nether::Block::SoulSoil)) {
                            deltasHaveOtherBiomeBlocks = true;
                        }
                        if (deltas && y > nether::World::LavaSeaLevel
                            && nether::isSolidBlock(block)
                            && block != nether::Block::Bedrock
                            && block != nether::Block::NetherBricks   // fortress floors are not terrain
                            && sample.get(x, y + 1, z) == nether::Block::Air) {
                            ++deltaSurfaces;
                            if (block == nether::Block::Basalt
                                || block == nether::Block::Blackstone) {
                                ++deltaShellSurfaces;
                            }
                        }
                        if (valley && (block == nether::Block::Glowstone
                                       || block == nether::Block::Gravel)) {
                            valleyHasGlowstoneOrGravel = true;
                        }
                        if (valley && y > nether::World::LavaSeaLevel
                            && nether::isSolidBlock(block)
                            && block != nether::Block::Bedrock
                            && sample.get(x, y + 1, z) == nether::Block::Air) {
                            ++valleySurfaces;
                            if (block == nether::Block::SoulSand
                                || block == nether::Block::SoulSoil) {
                                ++valleySoilSurfaces;
                            }
                        }
                        foundQuartz = foundQuartz
                            || block == nether::Block::NetherQuartzOre;
                        foundGold = foundGold
                            || block == nether::Block::NetherGoldOre;
                        foundGlowstone = foundGlowstone
                            || block == nether::Block::Glowstone;
                        foundSoul = foundSoul || block == nether::Block::SoulSand
                            || block == nether::Block::SoulSoil;
                        if (block == nether::Block::Lava) {
                            ++lavaBlocks;
                            lavaAboveSea = lavaAboveSea
                                || y > nether::World::LavaSeaLevel;
                        }
                        if (y <= nether::World::LavaSeaLevel
                            && block == nether::Block::Air) {
                            airBelowLavaSea = true;
                        }
                        if (y >= 50 && y <= 90) {
                            ++cavernBlocks;
                            if (block == nether::Block::Air) ++airInCavern;
                        }
                        if (block == nether::Block::Glowstone) {
                            // A hanging column always ends at the ceiling.
                            int above = y;
                            while (above < nether::Chunk::Height
                                   && sample.get(x, above, z) == nether::Block::Glowstone) {
                                ++above;
                            }
                            glowstoneHangsFromCeiling = glowstoneHangsFromCeiling
                                && nether::isSolidBlock(sample.get(x, above, z));
                        }
                    }
                    ++columnsAboveLava;
                    if (nether::isSolidBlock(
                            sample.get(x, nether::World::LavaSeaLevel + 1, z))) {
                        ++solidAboveLava;
                    }
                }
            }
        }
    }
    passed &= expect(foundQuartz, "Nether terrain includes quartz ore");
    passed &= expect(foundGold, "Nether terrain includes nether gold ore");
    passed &= expect(foundGlowstone, "Nether ceilings grow glowstone");
    passed &= expect(foundSoul, "Nether floors have soul sand or soul soil patches");
    passed &= expect(foundGravel, "Nether Wastes floors have gravel patches");
    passed &= expect(foundValley && foundWastes,
                     "both the Nether Wastes and Soul Sand Valley biomes generate");
    passed &= expect(!valleyHasGlowstoneOrGravel,
                     "Soul Sand Valleys have no glowstone or gravel");
    passed &= expect(valleySurfaces > 0
                     && valleySoilSurfaces * 100 / valleySurfaces >= 85,
                     "Soul Sand Valley floors are soul sand and soul soil");
    passed &= expect(foundDeltas && foundBasalt && foundBlackstone,
                     "Basalt Deltas generate basalt and blackstone");
    passed &= expect(!basaltOutsideDeltas,
                     "basalt only appears inside Basalt Deltas");
    passed &= expect(foundWastesBlackstone,
                     "the Nether Wastes have blobs of blackstone");
    passed &= expect(foundDebris && !debrisOutOfRange,
                     "ancient debris generates only deep below the lava sea");
    passed &= expect(foundMagma && !magmaOutOfRange,
                     "magma blocks form along the lava shores");
    passed &= expect(!deltasHaveOtherBiomeBlocks,
                     "Basalt Deltas have no glowstone, gravel or soul blocks");
    passed &= expect(deltaSurfaces > 0 && deltaShellSurfaces * 100 / deltaSurfaces >= 90,
                     "Basalt Deltas surfaces are basalt and blackstone");
    passed &= expect(foundWarped && foundStem && foundWart && foundShroomlight,
                     "Warped Forests grow huge fungi: stems, wart blocks and shroomlights");
    passed &= expect(foundFungus && foundRoots && foundSprouts && foundVineTip,
                     "Warped Forest floors have fungi, roots, sprouts and twisting vines");
    passed &= expect(!nyliumOutsideWarped,
                     "warped nylium only covers the ground inside Warped Forests");
    passed &= expect(!plantOnWrongGround,
                     "plants only grow on warped nylium or on their own vine");
    passed &= expect(!stemOnNothing, "warped fungus stems never float");
    passed &= expect(warpedSurfaces > 0 && warpedNyliumSurfaces * 100 / warpedSurfaces >= 90,
                     "Warped Forest ground is warped nylium");
    passed &= expect(glowstoneHangsFromCeiling,
                     "glowstone hangs from solid ceilings");
    passed &= expect(lavaBlocks > 0, "the Nether has a lava sea");
    passed &= expect(!lavaAboveSea, "lava never sits above the lava sea level");
    passed &= expect(!airBelowLavaSea,
                     "air below the lava sea level is always filled with lava");
    passed &= expect(airInCavern * 100 / cavernBlocks >= 55,
                     "the middle of the Nether is a huge open cavern");
    passed &= expect(solidAboveLava * 100 / columnsAboveLava >= 15
                     && solidAboveLava * 100 / columnsAboveLava <= 85,
                     "the lava sea level leaves both land and lava");

    const nether::SpawnPoint spawn = nether::World::findSpawnPoint(world.seed());
    const int spawnChunkX = spawn.x >= 0 ? spawn.x / 16 : (spawn.x - 15) / 16;
    const int spawnChunkZ = spawn.z >= 0 ? spawn.z / 16 : (spawn.z - 15) / 16;
    nether::Chunk spawnChunk(spawnChunkX, spawnChunkZ);
    nether::World::generateChunkData(spawnChunk, world.seed());
    const int spawnLocalX = spawn.x - spawnChunkX * 16;
    const int spawnLocalZ = spawn.z - spawnChunkZ * 16;
    passed &= expect(spawn.y > nether::World::LavaSeaLevel
                     && nether::isSolidBlock(
                         spawnChunk.get(spawnLocalX, spawn.y - 1, spawnLocalZ))
                     && spawnChunk.get(spawnLocalX, spawn.y, spawnLocalZ)
                         == nether::Block::Air
                     && spawnChunk.get(spawnLocalX, spawn.y + 1, spawnLocalZ)
                         == nether::Block::Air,
                     "the Nether spawn point is safe solid ground above the lava");

    int checkedColumns = 0;
    for (int z = 0; z < nether::Chunk::Size; ++z) {
        for (int x = 0; x < nether::Chunk::Size; ++x) {
            const int surface = nether::World::floorHeightAt(x, z, world.seed());
            if (surface <= nether::World::LavaSeaLevel) continue;
            ++checkedColumns;
            passed &= expect(nether::isSolidBlock(first.get(x, surface, z)),
                             "floorHeightAt agrees with the generated terrain");
        }
    }
    passed &= expect(checkedColumns > 0, "some columns of the first chunk have land");

    passed &= expect(first.get(-1, 0, 0) == nether::Block::Air
                     && !first.set(0, nether::Chunk::Height, 0,
                                   nether::Block::Netherrack),
                     "out-of-bounds Nether chunk access is safe");
    passed &= expect(nether::isPlant(nether::Block::WarpedRoots)
                     && !nether::isSolidBlock(nether::Block::WarpedRoots)
                     && nether::isTargetable(nether::Block::WarpedRoots)
                     && !nether::isTargetable(nether::Block::Lava)
                     && !nether::isTargetable(nether::Block::Air)
                     && nether::isSolidBlock(nether::Block::WarpedStem)
                     && nether::emitsLight(nether::Block::Shroomlight),
                     "plants are passable and mineable, shroomlight glows");
    passed &= expect(nether::isLiquid(nether::Block::Lava)
                     && !nether::isSolidBlock(nether::Block::Lava)
                     && !nether::isSolidBlock(nether::Block::Air)
                     && nether::isSolidBlock(nether::Block::Netherrack)
                     && nether::emitsLight(nether::Block::Glowstone)
                     && nether::emitsLight(nether::Block::Lava)
                     && !nether::emitsLight(nether::Block::Netherrack),
                     "block properties distinguish solids, liquids and light sources");
    passed &= expect(nether::textureForBlock(nether::Block::Netherrack)
                         == nether::TextureTile::Netherrack
                     && nether::textureForBlock(nether::Block::NetherQuartzOre)
                         == nether::TextureTile::NetherQuartzOre
                     && nether::textureForBlock(nether::Block::SoulSand)
                         == nether::TextureTile::SoulSand
                     && nether::textureForBlock(nether::Block::Bedrock)
                         == nether::TextureTile::Bedrock
                     && nether::textureForBlock(nether::Block::SoulSoil)
                         == nether::TextureTile::SoulSoil
                     && nether::textureForBlock(nether::Block::Glowstone)
                         == nether::TextureTile::Glowstone
                     && nether::textureForBlock(nether::Block::NetherGoldOre)
                         == nether::TextureTile::NetherGoldOre
                     && nether::textureForBlock(nether::Block::Lava)
                         == nether::TextureTile::Lava
                     && nether::textureForBlock(nether::Block::Gravel)
                         == nether::TextureTile::Gravel
                     && nether::textureForBlock(nether::Block::Basalt)
                         == nether::TextureTile::BasaltSide
                     && nether::textureForBlock(nether::Block::Blackstone)
                         == nether::TextureTile::Blackstone
                     && nether::textureForBlockFace(nether::Block::Basalt, 2)
                         == nether::TextureTile::BasaltTop
                     && nether::textureForBlockFace(nether::Block::Basalt, 3)
                         == nether::TextureTile::BasaltTop
                     && nether::textureForBlockFace(nether::Block::Basalt, 0)
                         == nether::TextureTile::BasaltSide
                     && nether::textureForBlockFace(nether::Block::Blackstone, 2)
                         == nether::TextureTile::BlackstoneTop
                     && nether::textureForBlockFace(nether::Block::Netherrack, 2)
                         == nether::TextureTile::Netherrack
                     && nether::textureForBlockFace(nether::Block::WarpedNylium, 2)
                         == nether::TextureTile::WarpedNyliumTop
                     && nether::textureForBlockFace(nether::Block::WarpedNylium, 3)
                         == nether::TextureTile::Netherrack
                     && nether::textureForBlockFace(nether::Block::WarpedNylium, 0)
                         == nether::TextureTile::WarpedNyliumSide
                     && nether::textureForBlockFace(nether::Block::WarpedStem, 2)
                         == nether::TextureTile::WarpedStemTop
                     && nether::textureForBlockFace(nether::Block::WarpedStem, 5)
                         == nether::TextureTile::WarpedStem
                     && nether::textureForBlock(nether::Block::Shroomlight)
                         == nether::TextureTile::Shroomlight
                     && nether::textureForBlock(nether::Block::TwistingVines)
                         == nether::TextureTile::TwistingVines
                     && nether::textureForBlock(nether::Block::TwistingVinesPlant)
                         == nether::TextureTile::TwistingVinesPlant
                     && nether::textureForBlock(nether::Block::Air)
                         == nether::TextureTile::None
                     && nether::destroyStageTexture(0)
                         == nether::TextureTile::DestroyStage0
                     && nether::destroyStageTexture(9)
                         == nether::TextureTile::DestroyStage9
                     && nether::destroyStageTexture(10)
                         == nether::TextureTile::None,
                     "Nether blocks and destruction progress map to their texture atlas tiles");
    passed &= expect(spawnChunk.set(spawnLocalX, spawn.y - 1, spawnLocalZ,
                                    nether::Block::Air)
                     && spawnChunk.get(spawnLocalX, spawn.y - 1, spawnLocalZ)
                         == nether::Block::Air,
                     "a mined Nether block becomes air in its chunk data");
    {
        bool validAtmosphere = true;
        bool warpedFogIsBlue = true;
        bool wastesFogIsRed = true;
        bool sawBlue = false;
        bool sawRed = false;
        for (int worldZ = -300; worldZ <= 300; worldZ += 6) {
            for (int worldX = -300; worldX <= 300; worldX += 6) {
                const nether::Atmosphere atmosphere =
                    nether::World::atmosphereAt(worldX, worldZ, world.seed());
                const float channels[] = {atmosphere.fog.r, atmosphere.fog.g,
                                          atmosphere.fog.b, atmosphere.valley,
                                          atmosphere.deltas, atmosphere.warped};
                for (float channel : channels) {
                    validAtmosphere = validAtmosphere && channel >= 0.0f && channel <= 1.0f;
                }
                const nether::Biome biome =
                    nether::World::biomeAt(worldX, worldZ, world.seed());
                if (biome == nether::Biome::WarpedForest && atmosphere.warped > 0.9f) {
                    sawBlue = true;
                    warpedFogIsBlue = warpedFogIsBlue
                        && atmosphere.fog.b > atmosphere.fog.r + 0.1f;
                }
                if (biome == nether::Biome::NetherWastes
                    && atmosphere.valley + atmosphere.deltas + atmosphere.warped < 0.05f) {
                    sawRed = true;
                    wastesFogIsRed = wastesFogIsRed
                        && atmosphere.fog.r > atmosphere.fog.b + 0.1f;
                }
            }
        }
        passed &= expect(validAtmosphere, "fog colours and particle weights stay within 0..1");
        passed &= expect(sawBlue && warpedFogIsBlue, "the Warped Forest fog is blue");
        passed &= expect(sawRed && wastesFogIsRed, "the Nether Wastes fog is red");
    }
    {
        // Crimson Forest: find a spot deep inside one, generate the area around it.
        int crimsonX = 0;
        int crimsonZ = 0;
        bool foundCrimsonSpot = false;
        for (int worldZ = -400; worldZ <= 400 && !foundCrimsonSpot; worldZ += 8) {
            for (int worldX = -400; worldX <= 400 && !foundCrimsonSpot; worldX += 8) {
                bool deep = true;
                for (int offset = -16; offset <= 16 && deep; offset += 8) {
                    deep = nether::World::biomeAt(worldX + offset, worldZ, world.seed())
                            == nether::Biome::CrimsonForest
                        && nether::World::biomeAt(worldX, worldZ + offset, world.seed())
                            == nether::Biome::CrimsonForest;
                }
                if (deep) {
                    crimsonX = worldX;
                    crimsonZ = worldZ;
                    foundCrimsonSpot = true;
                }
            }
        }
        passed &= expect(foundCrimsonSpot, "the world has a Crimson Forest");
        if (foundCrimsonSpot) {
            const int centerChunkX = crimsonX >= 0 ? crimsonX / 16 : (crimsonX - 15) / 16;
            const int centerChunkZ = crimsonZ >= 0 ? crimsonZ / 16 : (crimsonZ - 15) / 16;
            bool crimsonStem = false;
            bool crimsonCap = false;
            bool crimsonRoots = false;
            bool crimsonFungus = false;
            bool wrongGround = false;
            bool warpedStuffInCrimson = false;
            long surfaces = 0;
            long nylium = 0;
            for (int chunkZ = centerChunkZ - 2; chunkZ <= centerChunkZ + 2; ++chunkZ) {
                for (int chunkX = centerChunkX - 2; chunkX <= centerChunkX + 2; ++chunkX) {
                    nether::Chunk sample(chunkX, chunkZ);
                    nether::World::generateChunkData(sample, world.seed());
                    for (int z = 0; z < nether::Chunk::Size; ++z) {
                        for (int x = 0; x < nether::Chunk::Size; ++x) {
                            const bool crimsonColumn = nether::World::biomeAt(
                                chunkX * nether::Chunk::Size + x,
                                chunkZ * nether::Chunk::Size + z, world.seed())
                                == nether::Biome::CrimsonForest;
                            for (int y = 1; y < nether::Chunk::Height - 1; ++y) {
                                const nether::Block block = sample.get(x, y, z);
                                crimsonStem = crimsonStem
                                    || block == nether::Block::CrimsonStem;
                                crimsonCap = crimsonCap
                                    || block == nether::Block::NetherWartBlock;
                                crimsonRoots = crimsonRoots
                                    || block == nether::Block::CrimsonRoots;
                                crimsonFungus = crimsonFungus
                                    || block == nether::Block::CrimsonFungus;
                                if ((block == nether::Block::CrimsonRoots
                                     || block == nether::Block::CrimsonFungus)
                                    && sample.get(x, y - 1, z)
                                        != nether::Block::CrimsonNylium) {
                                    wrongGround = true;
                                }
                                if (crimsonColumn
                                    && y > nether::World::LavaSeaLevel
                                    && (block == nether::Block::WarpedNylium
                                        || block == nether::Block::Glowstone)) {
                                    warpedStuffInCrimson = true;
                                }
                                if (crimsonColumn && y > nether::World::LavaSeaLevel
                                    && (block == nether::Block::CrimsonNylium
                                        || block == nether::Block::Netherrack)
                                    && (sample.get(x, y + 1, z) == nether::Block::Air
                                        || nether::isPlant(sample.get(x, y + 1, z)))) {
                                    ++surfaces;
                                    if (block == nether::Block::CrimsonNylium) ++nylium;
                                }
                            }
                        }
                    }
                }
            }
            passed &= expect(crimsonStem && crimsonCap,
                             "Crimson Forests grow huge crimson fungi with nether wart caps");
            passed &= expect(crimsonRoots && crimsonFungus,
                             "Crimson Forest floors have roots and fungi");
            passed &= expect(!wrongGround, "crimson plants only grow on crimson nylium");
            passed &= expect(!warpedStuffInCrimson,
                             "no warped nylium or glowstone inside a Crimson Forest");
            passed &= expect(surfaces > 0 && nylium * 100 / surfaces >= 90,
                             "Crimson Forest ground is crimson nylium");
            const nether::Atmosphere crimsonAir =
                nether::World::atmosphereAt(crimsonX, crimsonZ, world.seed());
            passed &= expect(crimsonAir.crimson > 0.5f
                             && crimsonAir.fog.r > crimsonAir.fog.b + 0.1f
                             && crimsonAir.fog.r > crimsonAir.fog.g + 0.1f,
                             "the Crimson Forest fog is deep red");
        }
        passed &= expect(nether::isPlant(nether::Block::CrimsonRoots)
                         && nether::isPlant(nether::Block::CrimsonFungus)
                         && nether::isSolidBlock(nether::Block::CrimsonStem)
                         && nether::isSolidBlock(nether::Block::NetherWartBlock)
                         && nether::textureForBlockFace(nether::Block::CrimsonNylium, 2)
                             == nether::TextureTile::CrimsonNyliumTop
                         && nether::textureForBlockFace(nether::Block::CrimsonNylium, 3)
                             == nether::TextureTile::Netherrack
                         && nether::textureForBlockFace(nether::Block::CrimsonStem, 3)
                             == nether::TextureTile::CrimsonStemTop
                         && nether::textureForBlock(nether::Block::NetherWartBlock)
                             == nether::TextureTile::NetherWartBlock,
                         "crimson blocks map to their textures and properties");
    }
    passed &= expect(nether::isSolidBlock(nether::Block::AncientDebris)
                     && nether::isSolidBlock(nether::Block::MagmaBlock)
                     && nether::emitsLight(nether::Block::MagmaBlock)
                     && nether::textureForBlock(nether::Block::MagmaBlock)
                         == nether::TextureTile::Magma
                     && nether::textureForBlockFace(nether::Block::AncientDebris, 0)
                         == nether::TextureTile::AncientDebrisSide
                     && nether::textureForBlockFace(nether::Block::AncientDebris, 2)
                         == nether::TextureTile::AncientDebrisTop
                     && nether::textureForBlockFace(nether::Block::AncientDebris, 3)
                         == nether::TextureTile::AncientDebrisTop
                     && nether::breakDurationFor(nether::Block::AncientDebris)
                         > nether::breakDurationFor(nether::Block::Netherrack)
                     && nether::breakDurationFor(nether::Block::WarpedRoots) == 0.0f,
                     "ancient debris and magma map to their textures and properties");
    passed &= expect(nether::isSolidBlock(nether::Block::BoneBlock)
                     && nether::isSolidBlock(nether::Block::BoneBlockX)
                     && nether::isSolidBlock(nether::Block::BoneBlockZ)
                     && nether::textureForBlock(nether::Block::BoneBlock)
                         == nether::TextureTile::BoneBlockSide
                     && nether::textureForBlockFace(nether::Block::BoneBlock, 0)
                         == nether::TextureTile::BoneBlockSide
                     && nether::textureForBlockFace(nether::Block::BoneBlock, 2)
                         == nether::TextureTile::BoneBlockTop
                     && nether::textureForBlockFace(nether::Block::BoneBlock, 3)
                         == nether::TextureTile::BoneBlockTop
                     && nether::textureForBlockFace(nether::Block::BoneBlockX, 0)
                         == nether::TextureTile::BoneBlockTop
                     && nether::textureForBlockFace(nether::Block::BoneBlockX, 1)
                         == nether::TextureTile::BoneBlockTop
                     && nether::textureForBlockFace(nether::Block::BoneBlockX, 2)
                         == nether::TextureTile::BoneBlockSide
                     && nether::textureForBlockFace(nether::Block::BoneBlockZ, 4)
                         == nether::TextureTile::BoneBlockTop
                     && nether::textureForBlockFace(nether::Block::BoneBlockZ, 5)
                         == nether::TextureTile::BoneBlockTop
                     && nether::textureForBlockFace(nether::Block::BoneBlockZ, 0)
                         == nether::TextureTile::BoneBlockSide,
                     "bone blocks map to their textures, with the axis ends on the top texture");
    {
        // Soul Sand Valleys grow bone-block fossils. A fossil is at most about one
        // 40x40 area wide, so some chunks within 16 chunks of the origin have bones.
        int boneBlocks = 0;
        for (int chunkZ = -16; chunkZ <= 16; ++chunkZ) {
            for (int chunkX = -16; chunkX <= 16; ++chunkX) {
                nether::Chunk chunk(chunkX, chunkZ);
                nether::World::generateChunkData(chunk, world.seed());
                for (int y = 0; y < nether::Chunk::Height; ++y) {
                    for (int z = 0; z < nether::Chunk::Size; ++z) {
                        for (int x = 0; x < nether::Chunk::Size; ++x) {
                            const nether::Block block = chunk.get(x, y, z);
                            boneBlocks += block == nether::Block::BoneBlock
                                || block == nether::Block::BoneBlockX
                                || block == nether::Block::BoneBlockZ;
                        }
                    }
                }
            }
        }
        passed &= expect(boneBlocks > 0, "Soul Sand Valleys grow bone-block fossils");
    }
    passed &= expect(nether::isPlant(nether::Block::SoulFire)
                     && !nether::isSolidBlock(nether::Block::SoulFire)
                     && nether::isTargetable(nether::Block::SoulFire)
                     && nether::emitsLight(nether::Block::SoulFire)
                     && nether::breakDurationFor(nether::Block::SoulFire) == 0.0f
                     && nether::textureForBlock(nether::Block::SoulFire)
                         == nether::TextureTile::SoulFire
                     && nether::textureForBlockFace(nether::Block::SoulFire, 2)
                         == nether::TextureTile::SoulFire,
                     "soul fire is a light-emitting plant with its own texture");
    {
        // Soul fire only stands on soul sand or soul soil, and the valleys have some.
        int flames = 0;
        bool onSoul = true;
        for (int chunkZ = -8; chunkZ <= 8; ++chunkZ) {
            for (int chunkX = -8; chunkX <= 8; ++chunkX) {
                nether::Chunk chunk(chunkX, chunkZ);
                nether::World::generateChunkData(chunk, world.seed());
                for (int y = 1; y < nether::Chunk::Height; ++y) {
                    for (int z = 0; z < nether::Chunk::Size; ++z) {
                        for (int x = 0; x < nether::Chunk::Size; ++x) {
                            if (chunk.get(x, y, z) != nether::Block::SoulFire) continue;
                            ++flames;
                            const nether::Block below = chunk.get(x, y - 1, z);
                            onSoul = onSoul && (below == nether::Block::SoulSand
                                                || below == nether::Block::SoulSoil);
                        }
                    }
                }
            }
        }
        passed &= expect(flames > 0, "Soul Sand Valleys have soul fire");
        passed &= expect(onSoul, "soul fire stands only on soul sand or soul soil");
    }
    passed &= expect(nether::SoulFireFrameCount >= 1
                     && nether::SoulFireFramesPerSecond > 0.0f
                     && nether::TextureTile::SoulFire == nether::TextureTile::SoulFireFrame0
                     && nether::SoulFireFrameBase
                         == static_cast<int>(nether::TextureTile::SoulFire)
                     && nether::SoulFireFrameBase + nether::SoulFireFrameCount
                         == static_cast<int>(nether::TextureTile::Count),
                     "soul fire frames are consecutive tiles at the end of the atlas");
    passed &= expect(nether::isSolidBlock(nether::Block::BlazeSpawner)
                     && nether::isTargetable(nether::Block::BlazeSpawner)
                     && nether::breakDurationFor(nether::Block::BlazeSpawner) > 0.9f
                     && nether::textureForBlock(nether::Block::BlazeSpawner)
                         == nether::TextureTile::SpawnerCage
                     && nether::textureForBlockFace(nether::Block::BlazeSpawner, 2)
                         == nether::TextureTile::SpawnerCage,
                     "the blaze spawner is a solid block with the cage texture");
    passed &= expect(nether::emitsLight(nether::Block::BlazeSpawner),
                     "the blaze spawner cage emits light");
    return passed ? 0 : 1;
}
