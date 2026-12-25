#!/usr/bin/env python3
"""WORLD_PROFILE: timers for world generation and meshing (off unless MINI_VOXEL_PROFILE is set).

Run the game with  MINI_VOXEL_PROFILE=1 ./build/mini_voxel  and every 40 generated chunks it
prints, to stderr, the average milliseconds each phase takes per chunk, plus the average mesh
time. It also reports any World::update call that takes more than 8 ms (a visible hitch).
With the variable unset the timers do nothing.

Usage: python3 tools/apply_world_profile.py   (project root)
Idempotent; makes src/World.cpp.before_world_profile first.
"""
import shutil
import sys
from pathlib import Path

CPP = Path("src/World.cpp")
BACKUP = Path("src/World.cpp.before_world_profile")
MARK = "WORLD_PROFILE"

PROFILE_BLOCK = """#include <array>
#include <string>

// WORLD_PROFILE: set MINI_VOXEL_PROFILE=1 to see where chunk generation time goes.
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>

namespace profile {

enum Phase { Columns, Tints, Terrain, Trees, Bushes, Boulders, Cacti, Ores, Caves,
             Sinkholes, Plants, Seagrass, Snow, Total, PhaseCount };
constexpr const char* PhaseNames[PhaseCount] = {
    "columns", "tints", "terrain", "trees", "bushes", "boulders", "cacti", "ores",
    "caves", "sinkholes", "plants", "seagrass", "snow", "TOTAL"};

struct State {
    std::atomic<long long> micros[PhaseCount]{};
    std::atomic<int> chunks{0};
    std::atomic<long long> meshMicros{0};
    std::atomic<int> meshes{0};
    const bool enabled = std::getenv("MINI_VOXEL_PROFILE") != nullptr;
};

inline State& state() {
    static State instance;
    return instance;
}

using Clock = std::chrono::steady_clock;

inline long long microsSince(Clock::time_point start) {
    return std::chrono::duration_cast<std::chrono::microseconds>(Clock::now() - start).count();
}

class Timer {
public:
    explicit Timer(Phase phaseToTime) : phase(phaseToTime), active(state().enabled) {
        if (active) start = Clock::now();
    }
    ~Timer() {
        if (active) state().micros[phase] += microsSince(start);
    }
private:
    Phase phase;
    bool active;
    Clock::time_point start{};
};

class MeshTimer {
public:
    MeshTimer() : active(state().enabled) { if (active) start = Clock::now(); }
    ~MeshTimer() {
        if (!active) return;
        state().meshMicros += microsSince(start);
        ++state().meshes;
    }
private:
    bool active;
    Clock::time_point start{};
};

// One per generated chunk: adds the total time and prints the summary every 40 chunks.
class ChunkScope {
public:
    ChunkScope() : active(state().enabled) { if (active) start = Clock::now(); }
    ~ChunkScope() {
        if (!active) return;
        State& s = state();
        s.micros[Total] += microsSince(start);
        const int count = ++s.chunks;
        if (count % 40 != 0) return;
        std::fprintf(stderr, "[profile] %d chunks, average ms per chunk:", count);
        for (int i = 0; i < PhaseCount; ++i) {
            std::fprintf(stderr, " %s %.2f |", PhaseNames[i],
                         static_cast<double>(s.micros[i].load()) / count / 1000.0);
        }
        const int meshes = s.meshes.load();
        std::fprintf(stderr, " mesh %.2f ms x %d\\n",
                     meshes > 0 ? static_cast<double>(s.meshMicros.load()) / meshes / 1000.0 : 0.0,
                     meshes);
    }
private:
    bool active;
    Clock::time_point start{};
};

// Prints a line when World::update (main thread) takes long enough to be felt.
class UpdateSpike {
public:
    UpdateSpike() : active(state().enabled) { if (active) start = Clock::now(); }
    ~UpdateSpike() {
        if (!active) return;
        const double ms = static_cast<double>(microsSince(start)) / 1000.0;
        if (ms > 8.0) std::fprintf(stderr, "[profile] World::update took %.1f ms\\n", ms);
    }
private:
    bool active;
    Clock::time_point start{};
};

}
"""

# (anchor, phase, optional)
CALLS = [
    ("    fillBiomeTints(chunk, grid);\n", "Tints", False),
    ("    generateTerrain(chunk, seed, grid, generatorVersion);\n", "Terrain", False),
    ("    placeTrees(chunk, seed, grid, generatorVersion);\n", "Trees", False),
    ("    placeBushes(chunk, seed, grid, generatorVersion);\n", "Bushes", False),
    ("        placeBoulders(chunk, seed, grid);\n", "Boulders", False),
    ("        placeCacti(chunk, seed, grid);\n", "Cacti", False),
    ("    placeUnderground(chunk, seed, grid);\n", "Ores", False),
    ("    carveCaves(chunk, seed, grid);\n", "Caves", False),
    ("    carveSinkholes(chunk, seed, grid, generatorVersion);\n", "Sinkholes", False),
    ("        placePlants(chunk, seed, grid, generatorVersion);\n", "Plants", False),
    ("        placeSeagrass(chunk, seed, grid);\n", "Seagrass", True),
    ("        placeSnowLayers(chunk, grid);\n", "Snow", False),
]

GRID_OLD = "    const ColumnGrid grid(seed, chunk.x, chunk.z, generatorVersion);\n"
GRID_NEW = """    profile::ChunkScope chunkScope;   // WORLD_PROFILE
    const ColumnGrid grid = [&] {
        profile::Timer timer(profile::Columns);
        return ColumnGrid(seed, chunk.x, chunk.z, generatorVersion);
    }();
"""

INCLUDES_OLD = "#include <array>\n#include <string>\n"
MESH_OLD = "void World::rebuildMesh(Chunk& chunk) const {\n"
UPDATE_OLD = "void World::update(int playerWorldX, int playerWorldZ) {\n"


def main():
    if not CPP.exists():
        print("ERROR: run from the project root")
        return 1
    text = CPP.read_text()
    if MARK in text:
        print("Already applied, nothing to do.")
        return 0
    required = [INCLUDES_OLD, GRID_OLD, MESH_OLD, UPDATE_OLD]
    for anchor in required + [c[0] for c in CALLS if not c[2]]:
        if text.count(anchor) != 1:
            print("ERROR: anchor not found exactly once:", anchor.strip()[:70])
            return 1
    for anchor, _, optional in CALLS:
        if optional and text.count(anchor) > 1:
            print("ERROR: optional anchor found more than once:", anchor.strip()[:70])
            return 1
    if not BACKUP.exists():
        shutil.copy2(CPP, BACKUP)
        print("Backup:", BACKUP)
    text = text.replace(INCLUDES_OLD, PROFILE_BLOCK, 1)
    text = text.replace(GRID_OLD, GRID_NEW, 1)
    for anchor, phase, _ in CALLS:
        if text.count(anchor) == 1:
            statement = anchor.strip()
            indent = anchor[:len(anchor) - len(anchor.lstrip())]
            text = text.replace(
                anchor,
                "%s{ profile::Timer timer(profile::%s); %s }\n" % (indent, phase, statement), 1)
    text = text.replace(MESH_OLD, MESH_OLD + "    profile::MeshTimer meshTimer;   // WORLD_PROFILE\n", 1)
    text = text.replace(UPDATE_OLD, UPDATE_OLD + "    profile::UpdateSpike updateSpike;   // WORLD_PROFILE\n", 1)
    CPP.write_text(text)
    if MARK not in CPP.read_text():
        shutil.copy2(BACKUP, CPP)
        print("ERROR: verification failed, backup restored")
        return 1
    print("Profiling timers added. Run with MINI_VOXEL_PROFILE=1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
