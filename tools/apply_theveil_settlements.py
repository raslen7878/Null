#!/usr/bin/env python3
"""Adds camps on valley banks plus huts and watchtowers to The Veil.

Only existing blocks are used. Everything is derived from the world seed, per
56x56 cell, so every chunk rebuilds the same site and writes only its own
columns (no seams, nothing stored).
"""
import shutil
from pathlib import Path

ROOT = Path("custom/dimension/TheVeil")
WORLD = ROOT / "src" / "VeilWorld.cpp"
TESTS = ROOT / "tests"
CMAKE = ROOT / "CMakeLists.txt"
TAG = "before_veil_settlements"

SETTLEMENT_CODE = r'''// ---------------------------------------------------------------- camps and buildings
// Camps sit on the banks of the fracture valleys, huts and watchtowers stand on
// flat ground. One site per 56x56 cell at most, derived from the seed only.

enum class SiteKind { Camp, Hut, Tower };

constexpr int SettlementCell = 56;
constexpr int SettlementMargin = 9;
constexpr int GridHalf = 5;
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

bool inSiteRegion(SiteKind kind, int lx, int lz) {
    switch (kind) {
    case SiteKind::Camp: return lx * lx + lz * lz <= 16;
    case SiteKind::Hut: return std::abs(lx) <= 4 && std::abs(lz) <= 3;
    case SiteKind::Tower: return std::abs(lx) <= 3 && std::abs(lz) <= 3;
    }
    return false;
}

void scanSettlement(Settlement& site, std::uint64_t seed) {
    for (int lz = -GridHalf; lz <= GridHalf; ++lz) {
        for (int lx = -GridHalf; lx <= GridHalf; ++lx) {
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
    if (count == 0 || highest - lowest > 2 || lowest <= WaterLevel) return false;
    site.baseY = highest;
    return true;
}

Settlement findSettlement(int cellX, int cellZ, std::uint64_t seed,
                          const std::optional<SpawnPoint>& landmark) {
    Settlement none;
    const std::uint64_t roll = coordinateHash(seed, cellX, 0, cellZ, 0x53455454ULL);
    if (roll % 100U >= 55U) return none;
    const bool campFirst = (roll >> 8U) % 100U < 60U;

    for (int pass = 0; pass < 2; ++pass) {
        const bool wantCamp = (pass == 0) == campFirst;
        for (int attempt = 0; attempt < 16; ++attempt) {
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
                if (dx * dx + dz * dz < 24 * 24) continue;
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
                if (edge < 6.0f) continue;
                site.kind = (site.style >> 8U) % 100U < 35U ? SiteKind::Tower
                                                            : SiteKind::Hut;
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

void placeSettlement(Chunk& chunk, const Settlement& site, std::uint64_t seed) {
    const SiteKind kind = site.kind;
    const int base = site.baseY;

    const auto put = [&](int lx, int lz, int y, Block block) {
        int wx = 0;
        int wz = 0;
        siteToWorld(site, lx, lz, wx, wz);
        if (floorDivide(wx, Chunk::Size) != chunk.chunkX()
            || floorDivide(wz, Chunk::Size) != chunk.chunkZ()
            || y < 0 || y >= Chunk::Height) {
            return;
        }
        chunk.set(localCoordinate(wx), y, localCoordinate(wz), block);
    };
    const auto usable = [&](int lx, int lz) {
        return std::abs(lx) <= GridHalf && std::abs(lz) <= GridHalf
            && site.usable[lz + GridHalf][lx + GridHalf];
    };
    const auto groundAt = [&](int lx, int lz) {
        return site.ground[lz + GridHalf][lx + GridHalf];
    };
    const auto ok = [&](int lx, int lz) {
        return usable(lx, lz) && inSiteRegion(kind, lx, lz);
    };
    // 0..99, fixed per column and salt.
    const auto roll = [&](int lx, int lz, std::uint64_t salt) {
        int wx = 0;
        int wz = 0;
        siteToWorld(site, lx, lz, wx, wz);
        return static_cast<int>(coordinateHash(seed, wx, 0, wz, salt) % 100U);
    };

    // Level the ground (raise low columns) and clear the space above.
    const int clearTop = kind == SiteKind::Tower ? 11 : 7;
    for (int lz = -GridHalf; lz <= GridHalf; ++lz) {
        for (int lx = -GridHalf; lx <= GridHalf; ++lx) {
            if (!ok(lx, lz)) continue;
            const int g = groundAt(lx, lz);
            for (int y = g + 1; y <= base; ++y) {
                put(lx, lz, y, Block::BrokenVeilstone);
            }
            for (int y = std::max(base, g) + 1; y <= base + clearTop; ++y) {
                put(lx, lz, y, Block::Air);
            }
        }
    }

    if (kind == SiteKind::Camp) {
        // Stakes along the valley rim (placed first so the camp overrides them).
        for (int lz = -GridHalf; lz <= GridHalf; ++lz) {
            for (int lx = -GridHalf; lx <= GridHalf; ++lx) {
                if (!ok(lx, lz)) continue;
                const bool rim = !usable(lx + 1, lz) || !usable(lx - 1, lz)
                    || !usable(lx, lz + 1) || !usable(lx, lz - 1);
                if (!rim || roll(lx, lz, 0x5354414b45ULL) >= 62) continue;
                const int top = std::max(groundAt(lx, lz), base);
                put(lx, lz, top + 1, Block::VeilWood);
                if (roll(lx, lz, 0x5354414b46ULL) < 40) {
                    put(lx, lz, top + 2, Block::VeilWood);
                }
            }
        }

        // Fire pit: scorched ground and a broken ring of stones.
        if (ok(0, 1)) put(0, 1, base, Block::ScorchedVeilstone);
        constexpr int ringX[8] = {-1, 0, 1, -1, 1, -1, 0, 1};
        constexpr int ringZ[8] = {-1, -1, -1, 0, 0, 1, 1, 1};
        for (int i = 0; i < 8; ++i) {
            const int lx = ringX[i];
            const int lz = 1 + ringZ[i];
            if (!ok(lx, lz)) continue;
            if (ringX[i] == 0 || ringZ[i] == 0) {
                put(lx, lz, base, Block::ScorchedVeilstone);
            }
            if (roll(lx, lz, 0x52494e47ULL) < 72) {
                put(lx, lz, base + 1,
                    i % 2 == 0 ? Block::CrackedVeilstone : Block::Veilstone);
            }
        }

        // Log seats around the fire.
        constexpr int seatX[3] = {-3, 3, 1};
        constexpr int seatZ[3] = {1, 2, 3};
        for (int i = 0; i < 3; ++i) {
            if (ok(seatX[i], seatZ[i])
                && roll(seatX[i], seatZ[i], 0x53454154ULL) < 85) {
                put(seatX[i], seatZ[i], base + 1, Block::VeilWood);
            }
        }

        // Tent behind the fire: posts, leaf walls, torn leaf roof.
        for (int lz = -3; lz <= -1; ++lz) {
            for (int lx = -1; lx <= 1; ++lx) {
                if (!ok(lx, lz)) continue;
                put(lx, lz, base, Block::VeilGravel);
                const bool corner = lx != 0 && lz != -2;
                const bool wall = (lx == 0 && lz == -3) || (lx != 0 && lz == -2);
                if (corner) {
                    put(lx, lz, base + 1, Block::VeilWood);
                    if (roll(lx, lz, 0x504f5354ULL) < 88) {
                        put(lx, lz, base + 2, Block::VeilWood);
                    }
                } else if (wall) {
                    put(lx, lz, base + 1, Block::WitheredLeaves);
                    if (roll(lx, lz, 0x57414c4cULL) < 85) {
                        put(lx, lz, base + 2, Block::WitheredLeaves);
                    }
                }
                if (roll(lx, lz, 0x54454e54ULL) < 88) {
                    put(lx, lz, base + 3, Block::WitheredLeaves);
                }
            }
        }

        // A small supply pile.
        if (ok(3, -2)) {
            put(3, -2, base + 1, Block::ForgottenBricks);
            if (roll(3, -2, 0x43524154ULL) < 55) {
                put(3, -2, base + 2, Block::VeilWood);
            }
        }
        if (ok(3, -1)) put(3, -1, base + 1, Block::VeilWood);
        if (ok(-3, -2)) put(-3, -2, base + 1, Block::CrackedVeilstone);
    } else if (kind == SiteKind::Hut) {
        for (int lz = -2; lz <= 2; ++lz) {
            for (int lx = -3; lx <= 3; ++lx) {
                const bool wallX = std::abs(lx) == 3;
                const bool wallZ = std::abs(lz) == 2;
                const bool edge = wallX || wallZ;
                const bool corner = wallX && wallZ;
                put(lx, lz, base, edge ? Block::ForgottenBricks : Block::VeilGravel);
                if (edge) {
                    const bool door = lx == 0 && lz == 2;
                    const bool window = (wallX && lz == 0) || (lx == 0 && lz == -2);
                    if (!door && roll(lx, lz, 0x48555431ULL) < 92) {
                        put(lx, lz, base + 1, Block::ForgottenBricks);
                    }
                    if (!door && !window && roll(lx, lz, 0x48555432ULL) < 82) {
                        put(lx, lz, base + 2, Block::VeilWood);
                    }
                    if (door || roll(lx, lz, 0x48555433ULL) < 68) {
                        put(lx, lz, base + 3, Block::VeilWood);
                    }
                    if (corner && roll(lx, lz, 0x48555434ULL) < 62) {
                        put(lx, lz, base + 4, Block::VeilWood);
                    }
                } else if (roll(lx, lz, 0x52554242ULL) < 12) {
                    put(lx, lz, base + 1, Block::CrackedVeilstone);
                }
                if (!corner && roll(lx, lz, 0x524f4f46ULL) < 58) {
                    put(lx, lz, base + 4,
                        (lx + lz) % 2 == 0 ? Block::VeilWood
                                           : Block::CrackedVeilstone);
                }
            }
        }
        put(-2, -1, base + 1, Block::VeilWood);
        put(2, -1, base + 1, Block::ForgottenBricks);
        put(0, 3, base, Block::VeilGravel);
    } else {
        const auto step = [&](int lx, int lz, int height) {
            for (int dy = 1; dy < height; ++dy) {
                put(lx, lz, base + dy, Block::ForgottenBricks);
            }
            put(lx, lz, base + height, Block::VeilStair);
        };
        for (int lz = -2; lz <= 2; ++lz) {
            for (int lx = -2; lx <= 2; ++lx) {
                const bool edge = std::abs(lx) == 2 || std::abs(lz) == 2;
                const bool corner = std::abs(lx) == 2 && std::abs(lz) == 2;
                put(lx, lz, base, edge ? Block::ForgottenBricks : Block::VeilGravel);
                if (!edge) continue;
                const bool door = lx == 0 && lz == 2;
                const int height = 6 + roll(lx, lz, 0x544f5748ULL) % 3
                    + (corner ? 1 : 0);
                const int top = height
                    - ((!corner && (lx + lz) % 2 != 0) ? 1 : 0);
                for (int dy = 1; dy <= top; ++dy) {
                    if (door && dy <= 2) continue;
                    const bool cracked = roll(lx, lz, 0x544f5752ULL
                        + static_cast<std::uint64_t>(dy)) < 9;
                    put(lx, lz, base + dy,
                        cracked ? Block::CrackedVeilstone : Block::ForgottenBricks);
                }
                if (corner && roll(lx, lz, 0x54435250ULL) < 40) {
                    put(lx, lz, base + top + 1, Block::CrackedVeilstone);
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
            if (roll(deckX[i], deckZ[i], 0x4445434bULL) < 82) {
                put(deckX[i], deckZ[i], base + 5, Block::VeilWood);
            }
        }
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

    constexpr int Radius = 12;  // chunks around the plains spawn
    const int centerX = origin->x / Chunk::Size;
    const int centerZ = origin->z / Chunk::Size;
    int chunksWithWood = 0;
    long woodBlocks = 0;
    int firstX = 0;
    int firstZ = 0;
    bool haveFirst = false;

    for (int cz = centerZ - Radius; cz <= centerZ + Radius; ++cz) {
        for (int cx = centerX - Radius; cx <= centerX + Radius; ++cx) {
            Chunk chunk(cx, cz);
            World::generateChunkData(chunk, seed);
            int wood = 0;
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
                    }
                }
            }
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
                  << " chunks with wood, " << woodBlocks << " blocks).\n";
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


def backup(path):
    dst = path.with_name(path.name + "." + TAG)
    if not dst.exists():
        shutil.copy2(path, dst)


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"Anchor not found exactly once ({label}): {old.strip()!r}\n"
                         "VeilWorld.cpp changed since this script was written; "
                         "send me the file and I will adapt it.")
    return text.replace(old, new)


def main():
    if not WORLD.exists():
        raise SystemExit(f"Run from the project root. Missing {WORLD}")

    text = WORLD.read_text(encoding="utf-8")
    if "placeSettlements" in text:
        print("VeilWorld.cpp already patched.")
    else:
        backup(WORLD)
        text = replace_once(text, ANCHOR_FUNCTION,
                            SETTLEMENT_CODE + ANCHOR_FUNCTION, "function")
        text = replace_once(text, ANCHOR_CALL,
                            ANCHOR_CALL + "    placeSettlements(chunk, seed, blueVeinMountain);\n",
                            "call")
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
