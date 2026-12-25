#!/usr/bin/env python3
"""Camps on valley banks plus many kinds of buildings for The Veil (v2).

Kinds: camp, hut, tower, longhouse, well, shrine, stone circle, graveyard,
crypt, gate, fort. Only existing blocks are used. Everything is derived from
the world seed per 56x56 cell, so every chunk rebuilds the same site and writes
only its own columns.

Safe to run whether or not the first version (camps, huts, towers) was applied:
an earlier block is replaced, otherwise the code is inserted.
"""
import shutil
from pathlib import Path

ROOT = Path("custom/dimension/TheVeil")
WORLD = ROOT / "src" / "VeilWorld.cpp"
TESTS = ROOT / "tests"
CMAKE = ROOT / "CMakeLists.txt"
TAG = "before_veil_settlements_v2"

START_MARK = "// ---------------------------------------------------------------- camps and buildings"
SETTLEMENT_CODE = r'''// ---------------------------------------------------------------- camps and buildings
// Camps sit on the banks of the fracture valleys; the other sites stand on flat
// ground. At most one site per 56x56 cell, derived from the seed only, so every
// chunk rebuilds the same site and writes just its own columns.

enum class SiteKind {
    Camp, Hut, Tower, Longhouse, Well, Shrine, StoneCircle,
    Graveyard, Crypt, Gate, Fort
};

constexpr int SettlementCell = 56;
constexpr int SettlementMargin = 10;
constexpr int GridHalf = 7;
constexpr int GridSize = GridHalf * 2 + 1;
constexpr float ValleyEdge = 2.9f;
constexpr int DirX[4] = {0, 1, 0, -1};
constexpr int DirZ[4] = {1, 0, -1, 0};

struct Settlement {
    bool found{false};
    SiteKind kind{SiteKind::Camp};
    int x{0};
    int z{0};
    int baseY{0};
    int dirX{0};   // local +z points this way (camps: toward the valley)
    int dirZ{1};
    std::uint64_t style{0};
    int ground[GridSize][GridSize]{};
    bool usable[GridSize][GridSize]{};   // plains land, not inside a valley cut
};

// Local (lx right, lz forward) to world.
void siteToWorld(const Settlement& site, int lx, int lz, int& wx, int& wz) {
    wx = site.x + site.dirZ * lx + site.dirX * lz;
    wz = site.z - site.dirX * lx + site.dirZ * lz;
}

// Every column a site may touch. Must contain the whole footprint.
bool inSiteRegion(SiteKind kind, int lx, int lz) {
    const int ax = std::abs(lx);
    const int az = std::abs(lz);
    switch (kind) {
    case SiteKind::Camp: return lx * lx + lz * lz <= 16;
    case SiteKind::Hut: return ax <= 4 && az <= 3;
    case SiteKind::Tower: return ax <= 3 && az <= 3;
    case SiteKind::Longhouse: return ax <= 6 && az <= 3;
    case SiteKind::Well: return ax <= 3 && az <= 3;
    case SiteKind::Shrine: return ax <= 4 && az <= 4;
    case SiteKind::StoneCircle: return lx * lx + lz * lz <= 25;
    case SiteKind::Graveyard: return ax <= 5 && az <= 4;
    case SiteKind::Crypt: return ax <= 4 && az <= 4;
    case SiteKind::Gate: return ax <= 5 && az <= 2;
    case SiteKind::Fort: return ax <= 6 && az <= 6;
    }
    return false;
}

int siteClearTop(SiteKind kind) {
    switch (kind) {
    case SiteKind::Tower: return 11;
    case SiteKind::Longhouse:
    case SiteKind::Gate:
    case SiteKind::Fort: return 9;
    default: return 7;
    }
}

void scanSettlement(Settlement& site, std::uint64_t seed) {
    for (int lz = -GridHalf; lz <= GridHalf; ++lz) {
        for (int lx = -GridHalf; lx <= GridHalf; ++lx) {
            // Camps also need to know which neighbours are valley.
            if (site.kind != SiteKind::Camp && !inSiteRegion(site.kind, lx, lz)) {
                continue;
            }
            int wx = 0;
            int wz = 0;
            siteToWorld(site, lx, lz, wx, wz);
            const bool ok = World::isLandAt(wx, wz, seed)
                && rawBiomeAt(wx, wz, seed) == Biome::FracturedPlains
                && fractureDistance(wx, wz, seed) >= ValleyEdge;
            site.usable[lz + GridHalf][lx + GridHalf] = ok;
            site.ground[lz + GridHalf][lx + GridHalf] = ok
                ? heightForBiome(wx, wz, seed, Biome::FracturedPlains) : 0;
        }
    }
}

// Flat enough and dry? Sets baseY (the highest ground in the core).
bool settleSite(Settlement& site) {
    int lowest = 1000;
    int highest = -1000;
    int count = 0;
    for (int lz = -GridHalf; lz <= GridHalf; ++lz) {
        for (int lx = -GridHalf; lx <= GridHalf; ++lx) {
            if (!inSiteRegion(site.kind, lx, lz)) continue;
            if (site.kind == SiteKind::Camp && lx * lx + lz * lz > 12) continue;
            if (!site.usable[lz + GridHalf][lx + GridHalf]) {
                if (site.kind != SiteKind::Camp) return false;
                continue;
            }
            const int g = site.ground[lz + GridHalf][lx + GridHalf];
            lowest = std::min(lowest, g);
            highest = std::max(highest, g);
            ++count;
        }
    }
    if (site.kind == SiteKind::Camp && count < 24) return false;
    if (count == 0 || highest - lowest > 2 || lowest <= WaterLevel + 3) return false;
    site.baseY = highest;
    return true;
}

SiteKind pickBuildingKind(std::uint64_t style) {
    const unsigned pick = static_cast<unsigned>((style >> 8U) % 100U);
    if (pick < 16U) return SiteKind::Hut;
    if (pick < 26U) return SiteKind::Tower;
    if (pick < 38U) return SiteKind::Longhouse;
    if (pick < 48U) return SiteKind::Well;
    if (pick < 58U) return SiteKind::Shrine;
    if (pick < 66U) return SiteKind::StoneCircle;
    if (pick < 74U) return SiteKind::Graveyard;
    if (pick < 82U) return SiteKind::Crypt;
    if (pick < 90U) return SiteKind::Gate;
    return SiteKind::Fort;
}

Settlement findSettlement(int cellX, int cellZ, std::uint64_t seed,
                          const std::optional<SpawnPoint>& landmark) {
    Settlement none;
    const std::uint64_t roll = coordinateHash(seed, cellX, 0, cellZ, 0x53455454ULL);
    if (roll % 100U >= 58U) return none;
    const bool campFirst = (roll >> 8U) % 100U < 35U;

    for (int pass = 0; pass < 2; ++pass) {
        const bool wantCamp = (pass == 0) == campFirst;
        for (int attempt = 0; attempt < 20; ++attempt) {
            const std::uint64_t h = coordinateHash(
                seed, cellX, attempt + pass * 32, cellZ, 0x5349544543414e44ULL);
            const int x = cellX * SettlementCell + SettlementMargin
                + static_cast<int>((h >> 8U)
                    % static_cast<unsigned>(SettlementCell - 2 * SettlementMargin));
            const int z = cellZ * SettlementCell + SettlementMargin
                + static_cast<int>((h >> 24U)
                    % static_cast<unsigned>(SettlementCell - 2 * SettlementMargin));
            if (!World::isLandAt(x, z, seed)
                || rawBiomeAt(x, z, seed) != Biome::FracturedPlains) {
                continue;
            }
            if (landmark) {
                const int dx = x - landmark->x;
                const int dz = z - landmark->z;
                if (dx * dx + dz * dz < 26 * 26) continue;
            }

            Settlement site;
            site.x = x;
            site.z = z;
            site.style = coordinateHash(seed, x, 0, z, 0x5354594c45ULL);
            const float edge = fractureDistance(x, z, seed);
            if (wantCamp) {
                if (edge < 3.3f || edge > 6.5f) continue;
                float best = edge;
                int bestDirection = -1;
                for (int d = 0; d < 4; ++d) {
                    const float sample = fractureDistance(
                        x + DirX[d] * 4, z + DirZ[d] * 4, seed);
                    if (sample < best) {
                        best = sample;
                        bestDirection = d;
                    }
                }
                if (bestDirection < 0) continue;
                site.kind = SiteKind::Camp;
                site.dirX = DirX[bestDirection];
                site.dirZ = DirZ[bestDirection];
            } else {
                if (edge < 7.0f) continue;
                site.kind = pickBuildingKind(site.style);
                const int d = static_cast<int>((site.style >> 16U) % 4U);
                site.dirX = DirX[d];
                site.dirZ = DirZ[d];
            }
            scanSettlement(site, seed);
            if (!settleSite(site)) continue;
            site.found = true;
            return site;
        }
    }
    return none;
}

// Writes one site into one chunk. All coordinates are local to the site.
struct SiteBuilder {
    Chunk& chunk;
    const Settlement& site;
    std::uint64_t seed;
    int base;

    SiteBuilder(Chunk& c, const Settlement& s, std::uint64_t worldSeed)
        : chunk(c), site(s), seed(worldSeed), base(s.baseY) {}

    void put(int lx, int lz, int y, Block block) const {
        int wx = 0;
        int wz = 0;
        siteToWorld(site, lx, lz, wx, wz);
        if (floorDivide(wx, Chunk::Size) != chunk.chunkX()
            || floorDivide(wz, Chunk::Size) != chunk.chunkZ()
            || y < 0 || y >= Chunk::Height) {
            return;
        }
        chunk.set(localCoordinate(wx), y, localCoordinate(wz), block);
    }
    void column(int lx, int lz, int y0, int y1, Block block) const {
        for (int y = y0; y <= y1; ++y) put(lx, lz, y, block);
    }
    bool usable(int lx, int lz) const {
        return std::abs(lx) <= GridHalf && std::abs(lz) <= GridHalf
            && site.usable[lz + GridHalf][lx + GridHalf];
    }
    int groundAt(int lx, int lz) const {
        return site.ground[lz + GridHalf][lx + GridHalf];
    }
    bool ok(int lx, int lz) const {
        return usable(lx, lz) && inSiteRegion(site.kind, lx, lz);
    }
    // 0..99, fixed per column and salt.
    int roll(int lx, int lz, std::uint64_t salt) const {
        int wx = 0;
        int wz = 0;
        siteToWorld(site, lx, lz, wx, wz);
        return static_cast<int>(coordinateHash(seed, wx, 0, wz, salt) % 100U);
    }
};

void buildCamp(const SiteBuilder& b) {
    const int base = b.base;
    // Stakes along the valley rim (first, so the camp overrides them).
    for (int lz = -GridHalf; lz <= GridHalf; ++lz) {
        for (int lx = -GridHalf; lx <= GridHalf; ++lx) {
            if (!b.ok(lx, lz)) continue;
            const bool rim = !b.usable(lx + 1, lz) || !b.usable(lx - 1, lz)
                || !b.usable(lx, lz + 1) || !b.usable(lx, lz - 1);
            if (!rim || b.roll(lx, lz, 0x5354414b45ULL) >= 62) continue;
            const int top = std::max(b.groundAt(lx, lz), base);
            b.put(lx, lz, top + 1, Block::VeilWood);
            if (b.roll(lx, lz, 0x5354414b46ULL) < 40) {
                b.put(lx, lz, top + 2, Block::VeilWood);
            }
        }
    }

    // Fire pit: scorched ground and a broken ring of stones.
    if (b.ok(0, 1)) b.put(0, 1, base, Block::ScorchedVeilstone);
    constexpr int ringX[8] = {-1, 0, 1, -1, 1, -1, 0, 1};
    constexpr int ringZ[8] = {-1, -1, -1, 0, 0, 1, 1, 1};
    for (int i = 0; i < 8; ++i) {
        const int lx = ringX[i];
        const int lz = 1 + ringZ[i];
        if (!b.ok(lx, lz)) continue;
        if (ringX[i] == 0 || ringZ[i] == 0) {
            b.put(lx, lz, base, Block::ScorchedVeilstone);
        }
        if (b.roll(lx, lz, 0x52494e47ULL) < 72) {
            b.put(lx, lz, base + 1,
                  i % 2 == 0 ? Block::CrackedVeilstone : Block::Veilstone);
        }
    }

    // Log seats around the fire.
    constexpr int seatX[3] = {-3, 3, 1};
    constexpr int seatZ[3] = {1, 2, 3};
    for (int i = 0; i < 3; ++i) {
        if (b.ok(seatX[i], seatZ[i])
            && b.roll(seatX[i], seatZ[i], 0x53454154ULL) < 85) {
            b.put(seatX[i], seatZ[i], base + 1, Block::VeilWood);
        }
    }

    // Tent behind the fire: posts, leaf walls, torn leaf roof.
    for (int lz = -3; lz <= -1; ++lz) {
        for (int lx = -1; lx <= 1; ++lx) {
            if (!b.ok(lx, lz)) continue;
            b.put(lx, lz, base, Block::VeilGravel);
            const bool corner = lx != 0 && lz != -2;
            const bool wall = (lx == 0 && lz == -3) || (lx != 0 && lz == -2);
            if (corner) {
                b.put(lx, lz, base + 1, Block::VeilWood);
                if (b.roll(lx, lz, 0x504f5354ULL) < 88) {
                    b.put(lx, lz, base + 2, Block::VeilWood);
                }
            } else if (wall) {
                b.put(lx, lz, base + 1, Block::WitheredLeaves);
                if (b.roll(lx, lz, 0x57414c4cULL) < 85) {
                    b.put(lx, lz, base + 2, Block::WitheredLeaves);
                }
            }
            if (b.roll(lx, lz, 0x54454e54ULL) < 88) {
                b.put(lx, lz, base + 3, Block::WitheredLeaves);
            }
        }
    }

    // A small supply pile.
    if (b.ok(3, -2)) {
        b.put(3, -2, base + 1, Block::ForgottenBricks);
        if (b.roll(3, -2, 0x43524154ULL) < 55) {
            b.put(3, -2, base + 2, Block::VeilWood);
        }
    }
    if (b.ok(3, -1)) b.put(3, -1, base + 1, Block::VeilWood);
    if (b.ok(-3, -2)) b.put(-3, -2, base + 1, Block::CrackedVeilstone);
}

// 7x5 cabin: brick base, rotten timber walls, collapsed roof.
void buildHut(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -2; lz <= 2; ++lz) {
        for (int lx = -3; lx <= 3; ++lx) {
            const bool wallX = std::abs(lx) == 3;
            const bool wallZ = std::abs(lz) == 2;
            const bool edge = wallX || wallZ;
            const bool corner = wallX && wallZ;
            b.put(lx, lz, base, edge ? Block::ForgottenBricks : Block::VeilGravel);
            if (edge) {
                const bool door = lx == 0 && lz == 2;
                const bool window = (wallX && lz == 0) || (lx == 0 && lz == -2);
                if (!door && b.roll(lx, lz, 0x48555431ULL) < 92) {
                    b.put(lx, lz, base + 1, Block::ForgottenBricks);
                }
                if (!door && !window && b.roll(lx, lz, 0x48555432ULL) < 82) {
                    b.put(lx, lz, base + 2, Block::VeilWood);
                }
                if (door || b.roll(lx, lz, 0x48555433ULL) < 68) {
                    b.put(lx, lz, base + 3, Block::VeilWood);
                }
                if (corner && b.roll(lx, lz, 0x48555434ULL) < 62) {
                    b.put(lx, lz, base + 4, Block::VeilWood);
                }
            } else if (b.roll(lx, lz, 0x52554242ULL) < 12) {
                b.put(lx, lz, base + 1, Block::CrackedVeilstone);
            }
            if (!corner && b.roll(lx, lz, 0x524f4f46ULL) < 58) {
                b.put(lx, lz, base + 4,
                      (lx + lz) % 2 == 0 ? Block::VeilWood
                                         : Block::CrackedVeilstone);
            }
        }
    }
    b.put(-2, -1, base + 1, Block::VeilWood);
    b.put(2, -1, base + 1, Block::ForgottenBricks);
    b.put(0, 3, base, Block::VeilGravel);
}

// 5x5 tower with an inner stair up to a timber platform.
void buildTower(const SiteBuilder& b) {
    const int base = b.base;
    const auto step = [&](int lx, int lz, int height) {
        b.column(lx, lz, base + 1, base + height - 1, Block::ForgottenBricks);
        b.put(lx, lz, base + height, Block::VeilStair);
    };
    for (int lz = -2; lz <= 2; ++lz) {
        for (int lx = -2; lx <= 2; ++lx) {
            const bool edge = std::abs(lx) == 2 || std::abs(lz) == 2;
            const bool corner = std::abs(lx) == 2 && std::abs(lz) == 2;
            b.put(lx, lz, base, edge ? Block::ForgottenBricks : Block::VeilGravel);
            if (!edge) continue;
            const bool door = lx == 0 && lz == 2;
            const int height = 6 + b.roll(lx, lz, 0x544f5748ULL) % 3
                + (corner ? 1 : 0);
            const int top = height - ((!corner && (lx + lz) % 2 != 0) ? 1 : 0);
            for (int dy = 1; dy <= top; ++dy) {
                if (door && dy <= 2) continue;
                const bool cracked = b.roll(lx, lz, 0x544f5752ULL
                    + static_cast<std::uint64_t>(dy)) < 9;
                b.put(lx, lz, base + dy,
                      cracked ? Block::CrackedVeilstone : Block::ForgottenBricks);
            }
            if (corner && b.roll(lx, lz, 0x54435250ULL) < 40) {
                b.put(lx, lz, base + top + 1, Block::CrackedVeilstone);
            }
        }
    }
    step(-1, 1, 1);
    step(-1, 0, 2);
    step(-1, -1, 3);
    step(0, -1, 4);
    step(1, -1, 5);
    constexpr int deckX[4] = {1, 0, 1, 0};
    constexpr int deckZ[4] = {0, 0, 1, 1};
    for (int i = 0; i < 4; ++i) {
        if (b.roll(deckX[i], deckZ[i], 0x4445434bULL) < 82) {
            b.put(deckX[i], deckZ[i], base + 5, Block::VeilWood);
        }
    }
}

// 11x5 hall with pillars and a gabled roof that has partly fallen in.
void buildLonghouse(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -2; lz <= 2; ++lz) {
        for (int lx = -5; lx <= 5; ++lx) {
            const bool wallX = std::abs(lx) == 5;
            const bool wallZ = std::abs(lz) == 2;
            const bool edge = wallX || wallZ;
            const bool corner = wallX && wallZ;
            b.put(lx, lz, base, edge ? Block::ForgottenBricks : Block::VeilGravel);
            if (edge) {
                const bool door = (lz == 2 && lx == 0) || (lz == -2 && lx == 3);
                const bool window = (wallZ && (lx == -3 || lx == 3 || lx == -1))
                    || (wallX && lz == 0);
                if (!door && b.roll(lx, lz, 0x4c4f4e31ULL) < 94) {
                    b.put(lx, lz, base + 1, Block::ForgottenBricks);
                }
                if (!door && !window && b.roll(lx, lz, 0x4c4f4e32ULL) < 84) {
                    b.put(lx, lz, base + 2, Block::VeilWood);
                }
                if (door || b.roll(lx, lz, 0x4c4f4e33ULL) < 72) {
                    b.put(lx, lz, base + 3, Block::VeilWood);
                }
                if (corner && b.roll(lx, lz, 0x4c4f4e34ULL) < 60) {
                    b.put(lx, lz, base + 4, Block::VeilWood);
                }
            } else if (lz == 0 && (lx == -3 || lx == 0 || lx == 3)) {
                if (b.roll(lx, lz, 0x4c4f4e35ULL) < 88) {
                    b.column(lx, lz, base + 1, base + 4, Block::VeilWood);
                }
            } else if (b.roll(lx, lz, 0x4c4f4e36ULL) < 10) {
                b.put(lx, lz, base + 1, Block::CrackedVeilstone);
            }
            const int roofY = base + 4 + (2 - std::abs(lz));
            if (b.roll(lx, lz, 0x4c4f4e37ULL) < 62) {
                b.put(lx, lz, roofY,
                      lz == 0 ? Block::VeilWood
                              : ((lx + lz) % 2 == 0 ? Block::VeilWood
                                                    : Block::CrackedVeilstone));
            }
        }
    }
    b.put(0, 3, base, Block::VeilGravel);
    b.put(3, -3, base, Block::VeilGravel);
}

// Dry stone well with a timber frame; the shaft holds a little pale water.
void buildWell(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -2; lz <= 2; ++lz) {
        for (int lx = -2; lx <= 2; ++lx) {
            const int ring = std::max(std::abs(lx), std::abs(lz));
            if (ring == 2 && b.roll(lx, lz, 0x57454c32ULL) < 55) {
                b.put(lx, lz, base, Block::VeilGravel);
            } else if (ring == 1 && b.roll(lx, lz, 0x57454c31ULL) < 96) {
                b.put(lx, lz, base + 1, Block::ForgottenBricks);
                if (b.roll(lx, lz, 0x57454c33ULL) < 25) {
                    b.put(lx, lz, base + 2, Block::CrackedVeilstone);
                }
            }
        }
    }
    b.put(0, 0, base, Block::Air);
    b.put(0, 0, base - 1, Block::PaleVeilWater);
    b.put(0, 0, base - 2, Block::PaleVeilWater);
    b.put(0, 0, base - 3, Block::VeilGravel);
    for (int side = -1; side <= 1; side += 2) {
        b.column(side, 0, base + 2, base + 4, Block::VeilWood);
    }
    for (int lx = -1; lx <= 1; ++lx) {
        if (b.roll(lx, 0, 0x57454c34ULL) < 90) {
            b.put(lx, 0, base + 5, Block::VeilWood);
        }
    }
}

// Seal altar on a dais between four broken pillars.
void buildShrine(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -3; lz <= 3; ++lz) {
        for (int lx = -3; lx <= 3; ++lx) {
            const int ring = std::max(std::abs(lx), std::abs(lz));
            if (ring == 3) {
                if (b.roll(lx, lz, 0x53484e31ULL) < 55) {
                    b.put(lx, lz, base, Block::ScorchedVeilstone);
                }
            } else {
                b.put(lx, lz, base,
                      b.roll(lx, lz, 0x53484e32ULL) < 40 ? Block::Veilstone
                                                         : Block::CrackedVeilstone);
            }
        }
    }
    for (int lz = -1; lz <= 1; ++lz) {
        for (int lx = -1; lx <= 1; ++lx) b.put(lx, lz, base + 1, Block::Veilstone);
    }
    b.put(0, 0, base + 2, Block::Veilstone);
    b.put(0, 0, base + 3, Block::VeilSeal);
    for (int lz = -2; lz <= 2; lz += 4) {
        for (int lx = -2; lx <= 2; lx += 4) {
            const int height = 2 + b.roll(lx, lz, 0x53484e33ULL) % 3;
            b.column(lx, lz, base + 1, base + height - 1, Block::Veilstone);
            b.put(lx, lz, base + height, Block::CrackedVeilstone);
        }
    }
    b.put(0, 2, base + 1, Block::VeilStair);
}

// Ring of leaning standing stones around a seal.
void buildStoneCircle(const SiteBuilder& b) {
    const int base = b.base;
    constexpr int stoneX[8] = {4, 3, 0, -3, -4, -3, 0, 3};
    constexpr int stoneZ[8] = {0, 3, 4, 3, 0, -3, -4, -3};
    for (int i = 0; i < 8; ++i) {
        const int lx = stoneX[i];
        const int lz = stoneZ[i];
        if (b.roll(lx, lz, 0x43495231ULL) < 12) {
            b.put(lx, lz, base + 1, Block::CrackedVeilstone);  // fallen stone
            continue;
        }
        const int height = 3 + b.roll(lx, lz, 0x43495232ULL) % 3;
        b.column(lx, lz, base + 1, base + height - 1, Block::Veilstone);
        b.put(lx, lz, base + height,
              b.roll(lx, lz, 0x43495233ULL) < 50 ? Block::CrackedVeilstone
                                                 : Block::Veilstone);
    }
    b.put(0, 0, base, Block::VeilSeal);
    constexpr int nearX[4] = {1, -1, 0, 0};
    constexpr int nearZ[4] = {0, 0, 1, -1};
    for (int i = 0; i < 4; ++i) {
        if (b.roll(nearX[i], nearZ[i], 0x43495234ULL) < 70) {
            b.put(nearX[i], nearZ[i], base, Block::ScorchedVeilstone);
        }
    }
    b.put(1, -2, base + 1, Block::CrackedVeilstone);
}

// Walled burial ground: crooked headstones and a broken wooden gate.
void buildGraveyard(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -4; lz <= 4; ++lz) {
        for (int lx = -5; lx <= 5; ++lx) {
            const bool wall = std::abs(lx) == 5 || lz == -4;
            if (!wall) continue;
            if (b.roll(lx, lz, 0x47524131ULL) < 86) {
                b.put(lx, lz, base + 1, Block::ForgottenBricks);
                if (b.roll(lx, lz, 0x47524132ULL) < 40) {
                    b.put(lx, lz, base + 2, Block::CrackedVeilstone);
                }
            }
        }
    }
    for (int lz = -2; lz <= 2; lz += 2) {
        for (int lx = -3; lx <= 3; lx += 2) {
            if (lz == 2 && std::abs(lx) != 3) continue;
            if (b.roll(lx, lz, 0x47524133ULL) >= 80) continue;
            b.put(lx, lz, base, Block::ScorchedVeilstone);
            const int height = 1 + b.roll(lx, lz, 0x47524134ULL) % 2;
            b.column(lx, lz + 1, base + 1, base + height,
                     b.roll(lx, lz, 0x47524135ULL) < 40 ? Block::Veilstone
                                                       : Block::CrackedVeilstone);
        }
    }
    for (int side = -1; side <= 1; side += 2) {
        b.column(side, 4, base + 1, base + 3, Block::VeilWood);
    }
    if (b.roll(0, 4, 0x47524136ULL) < 70) b.put(0, 4, base + 3, Block::VeilWood);
    b.put(0, 3, base, Block::VeilGravel);
}

// Burial mound with a stair sunk into the ground and a small chamber beneath.
void buildCrypt(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -3; lz <= 3; ++lz) {
        for (int lx = -3; lx <= 3; ++lx) {
            if (lx == 0 && lz >= 1) continue;  // the stair trench
            const int height = 4 - std::max(std::abs(lx), std::abs(lz));
            for (int dy = 1; dy <= height; ++dy) {
                b.put(lx, lz, base + dy,
                      b.roll(lx, lz, 0x43525950ULL + static_cast<std::uint64_t>(dy)) < 35
                          ? Block::Veilstone : Block::CrackedVeilstone);
            }
        }
    }
    // Chamber: floor at base-3, three blocks of air above it.
    for (int lz = -2; lz <= 0; ++lz) {
        for (int lx = -1; lx <= 1; ++lx) {
            b.put(lx, lz, base - 3, Block::VeilGravel);
            b.column(lx, lz, base - 2, base, Block::Air);
        }
    }
    // Stair down: each step one block lower.
    b.put(0, 3, base, Block::Air);
    b.put(0, 3, base - 1, Block::VeilStair);
    b.column(0, 2, base - 1, base, Block::Air);
    b.put(0, 2, base - 2, Block::VeilStair);
    b.column(0, 1, base - 2, base, Block::Air);
    b.put(0, 1, base - 3, Block::VeilStair);
    b.put(0, 1, base + 2, Block::CrackedVeilstone);  // arch over the stair
    for (int side = -1; side <= 1; side += 2) {
        b.column(side, 3, base + 1, base + 2, Block::VeilWood);
    }
    b.put(0, -1, base - 3, Block::VeilSeal);
    b.put(0, -2, base - 2, Block::Veilstone);
    b.put(0, -2, base - 1, Block::CrackedVeilstone);
}

// Freestanding broken archway with short wall stubs.
void buildGate(const SiteBuilder& b) {
    const int base = b.base;
    for (int side = -1; side <= 1; side += 2) {
        const int pillar = 6 + b.roll(side * 3, 0, 0x47415431ULL) % 2;
        b.column(side * 3, 0, base + 1, base + pillar, Block::ForgottenBricks);
        b.put(side * 3, 0, base + pillar + 1, Block::CrackedVeilstone);
        for (int lx = 4; lx <= 5; ++lx) {
            const int height = 1 + b.roll(side * lx, 0, 0x47415432ULL) % 3;
            b.column(side * lx, 0, base + 1, base + height, Block::ForgottenBricks);
        }
    }
    for (int lx = -2; lx <= 2; ++lx) {
        if (b.roll(lx, 0, 0x47415433ULL) < 72) {
            b.put(lx, 0, base + 7,
                  lx == 0 ? Block::CrackedVeilstone : Block::ForgottenBricks);
        }
    }
    for (int lz = -1; lz <= 1; ++lz) {
        for (int lx = -2; lx <= 2; ++lx) {
            if (b.roll(lx, lz, 0x47415434ULL) < 70) {
                b.put(lx, lz, base, Block::VeilGravel);
            }
        }
    }
    for (int side = -1; side <= 1; side += 2) {
        if (b.roll(side * 2, 1, 0x47415435ULL) < 45) {
            b.put(side * 2, 1, base + 1, Block::CrackedVeilstone);
        }
    }
}

// Walled courtyard with corner posts, a gate gap and a small altar keep.
void buildFort(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -5; lz <= 5; ++lz) {
        for (int lx = -5; lx <= 5; ++lx) {
            const bool wallX = std::abs(lx) == 5;
            const bool wallZ = std::abs(lz) == 5;
            if (!wallX && !wallZ) {
                if (b.roll(lx, lz, 0x464f5231ULL) < 40) {
                    b.put(lx, lz, base, Block::VeilGravel);
                }
                continue;
            }
            const bool corner = wallX && wallZ;
            const bool gate = lz == 5 && std::abs(lx) <= 1;
            if (gate) continue;
            if (corner) {
                const int height = 5 + b.roll(lx, lz, 0x464f5232ULL) % 2;
                b.column(lx, lz, base + 1, base + height, Block::ForgottenBricks);
                b.put(lx, lz, base + height + 1, Block::CrackedVeilstone);
                continue;
            }
            if (b.roll(lx, lz, 0x464f5233ULL) < 12) continue;  // breach
            const int height = 2 + b.roll(lx, lz, 0x464f5234ULL) % 2;
            for (int dy = 1; dy <= height; ++dy) {
                b.put(lx, lz, base + dy,
                      b.roll(lx, lz, 0x464f5235ULL + static_cast<std::uint64_t>(dy)) < 15
                          ? Block::CrackedVeilstone : Block::ForgottenBricks);
            }
        }
    }
    for (int side = -1; side <= 1; side += 2) {
        b.column(side * 2, 5, base + 1, base + 4, Block::VeilWood);
    }
    for (int lz = -1; lz <= 1; ++lz) {
        for (int lx = -1; lx <= 1; ++lx) b.put(lx, lz, base + 1, Block::ForgottenBricks);
    }
    b.put(0, 0, base + 2, Block::ForgottenBricks);
    b.put(0, 0, base + 3, Block::VeilSeal);
    b.put(3, 2, base, Block::ScorchedVeilstone);
    b.put(-3, -3, base + 1, Block::VeilWood);
    if (b.roll(-3, -2, 0x464f5236ULL) < 70) b.put(-3, -2, base + 1, Block::VeilWood);
    b.put(0, 3, base, Block::VeilGravel);
}

void placeSettlement(Chunk& chunk, const Settlement& site, std::uint64_t seed) {
    const SiteBuilder b(chunk, site, seed);
    const int clearTop = siteClearTop(site.kind);

    // Level the ground (raise low columns) and clear the space above.
    for (int lz = -GridHalf; lz <= GridHalf; ++lz) {
        for (int lx = -GridHalf; lx <= GridHalf; ++lx) {
            if (!b.ok(lx, lz)) continue;
            const int g = b.groundAt(lx, lz);
            for (int y = g + 1; y <= b.base; ++y) {
                b.put(lx, lz, y, Block::BrokenVeilstone);
            }
            for (int y = std::max(b.base, g) + 1; y <= b.base + clearTop; ++y) {
                b.put(lx, lz, y, Block::Air);
            }
        }
    }

    switch (site.kind) {
    case SiteKind::Camp: buildCamp(b); break;
    case SiteKind::Hut: buildHut(b); break;
    case SiteKind::Tower: buildTower(b); break;
    case SiteKind::Longhouse: buildLonghouse(b); break;
    case SiteKind::Well: buildWell(b); break;
    case SiteKind::Shrine: buildShrine(b); break;
    case SiteKind::StoneCircle: buildStoneCircle(b); break;
    case SiteKind::Graveyard: buildGraveyard(b); break;
    case SiteKind::Crypt: buildCrypt(b); break;
    case SiteKind::Gate: buildGate(b); break;
    case SiteKind::Fort: buildFort(b); break;
    }
}

void placeSettlements(Chunk& chunk, std::uint64_t seed,
                      const std::optional<SpawnPoint>& landmark) {
    const int startX = chunk.chunkX() * Chunk::Size;
    const int startZ = chunk.chunkZ() * Chunk::Size;
    const int firstCellX = floorDivide(startX, SettlementCell);
    const int lastCellX = floorDivide(startX + Chunk::Size - 1, SettlementCell);
    const int firstCellZ = floorDivide(startZ, SettlementCell);
    const int lastCellZ = floorDivide(startZ + Chunk::Size - 1, SettlementCell);
    for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
        for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
            const Settlement site = findSettlement(cellX, cellZ, seed, landmark);
            if (site.found) placeSettlement(chunk, site, seed);
        }
    }
}

'''

TEST_CPP = r'''#include "VeilWorld.hpp"

#include <cstdint>
#include <iostream>

using namespace veil_dim;

namespace {
int failures = 0;
void check(bool ok, const char* what) {
    if (!ok) {
        std::cerr << "FAIL: " << what << '\n';
        ++failures;
    }
}
}  // namespace

int main() {
    const std::uint64_t seed = 1337;
    const auto origin = World::findSpawnPointInBiome(Biome::FracturedPlains, seed);
    check(origin.has_value(), "the seed has a Fractured Plains area");
    if (!origin) return 1;

    constexpr int Radius = 24;  // chunks around the plains spawn
    const int centerX = origin->x / Chunk::Size;
    const int centerZ = origin->z / Chunk::Size;
    int chunksWithWood = 0;
    int sealChunks = 0;
    long woodBlocks = 0;
    int firstX = 0;
    int firstZ = 0;
    bool haveFirst = false;

    for (int cz = centerZ - Radius; cz <= centerZ + Radius; ++cz) {
        for (int cx = centerX - Radius; cx <= centerX + Radius; ++cx) {
            Chunk chunk(cx, cz);
            World::generateChunkData(chunk, seed);
            int wood = 0;
            bool seal = false;
            for (int z = 0; z < Chunk::Size; ++z) {
                for (int x = 0; x < Chunk::Size; ++x) {
                    // Veil Wood only comes from trees (forest) or from camps
                    // and buildings, so inside the plains it marks a site.
                    if (World::biomeAt(cx * Chunk::Size + x, cz * Chunk::Size + z, seed)
                        != Biome::FracturedPlains) {
                        continue;
                    }
                    for (int y = 30; y < 100; ++y) {
                        if (chunk.get(x, y, z) == Block::VeilWood) ++wood;
                        if (chunk.get(x, y, z) == Block::VeilSeal) seal = true;
                    }
                }
            }
            if (seal) ++sealChunks;
            if (wood > 0) {
                ++chunksWithWood;
                woodBlocks += wood;
                if (!haveFirst) {
                    haveFirst = true;
                    firstX = cx;
                    firstZ = cz;
                }
            }
        }
    }
    check(chunksWithWood >= 3, "camps or buildings appear in the plains");
    check(sealChunks >= 1, "altars, circles, crypts or forts appear (Veil Seal)");
    if (haveFirst) {
        Chunk a(firstX, firstZ);
        Chunk b(firstX, firstZ);
        World::generateChunkData(a, seed);
        World::generateChunkData(b, seed);
        bool same = true;
        for (int y = 0; y < Chunk::Height && same; ++y)
            for (int z = 0; z < Chunk::Size && same; ++z)
                for (int x = 0; x < Chunk::Size; ++x)
                    if (a.get(x, y, z) != b.get(x, y, z)) { same = false; break; }
        check(same, "a chunk with a site generates identically every time");
    }
    if (failures == 0) {
        std::cout << "Settlement tests passed (" << chunksWithWood
                  << " chunks with wood, " << woodBlocks << " blocks, " << sealChunks
                  << " with seals).\n";
    }
    return failures == 0 ? 0 : 1;
}
'''


CMAKE_APPEND = '''
add_executable(the_veil_settlement_tests tests/VeilSettlementTests.cpp)
target_link_libraries(the_veil_settlement_tests PRIVATE the_veil)
target_compile_options(the_veil_settlement_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_settlement_tests COMMAND the_veil_settlement_tests)
'''


ANCHOR_FUNCTION = "void placeScatteredBlueOutcrops(Chunk& chunk, std::uint64_t seed,"
ANCHOR_CALL = "    placeScatteredBlueOutcrops(chunk, seed, blueVeinMountain);\n"
CALL_LINE = "    placeSettlements(chunk, seed, blueVeinMountain);\n"


def backup(path):
    dst = path.with_name(path.name + "." + TAG)
    if not dst.exists():
        shutil.copy2(path, dst)


def fail(label, what):
    raise SystemExit(f"Anchor not found exactly once ({label}): {what!r}\n"
                     "VeilWorld.cpp changed since this script was written; "
                     "send me the file and I will adapt it.")


def main():
    if not WORLD.exists():
        raise SystemExit(f"Run from the project root. Missing {WORLD}")

    text = WORLD.read_text(encoding="utf-8")
    backup(WORLD)
    if text.count(ANCHOR_FUNCTION) != 1:
        fail("function", ANCHOR_FUNCTION)
    if START_MARK in text:
        if text.count(START_MARK) != 1:
            fail("old settlement block", START_MARK)
        begin = text.index(START_MARK)
        end = text.index(ANCHOR_FUNCTION)
        text = text[:begin] + SETTLEMENT_CODE + text[end:]
        print("Replaced the earlier settlement code.")
    else:
        text = text.replace(ANCHOR_FUNCTION, SETTLEMENT_CODE + ANCHOR_FUNCTION)
        print("Inserted the settlement code.")
    if CALL_LINE not in text:
        if text.count(ANCHOR_CALL) != 1:
            fail("call", ANCHOR_CALL)
        text = text.replace(ANCHOR_CALL, ANCHOR_CALL + CALL_LINE)
    WORLD.write_text(text, encoding="utf-8")

    TESTS.mkdir(exist_ok=True)
    (TESTS / "VeilSettlementTests.cpp").write_text(TEST_CPP, encoding="utf-8")
    cmake = CMAKE.read_text(encoding="utf-8")
    if "the_veil_settlement_tests" not in cmake:
        backup(CMAKE)
        CMAKE.write_text(cmake.rstrip("\n") + "\n" + CMAKE_APPEND, encoding="utf-8")

    print("Done. Rebuild and run the viewer.")


if __name__ == "__main__":
    main()
