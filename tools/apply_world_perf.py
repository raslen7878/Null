#!/usr/bin/env python3
"""WORLD_PERF: cheaper chunk loading and meshing in World.

- circular load area (corners were fully inside the fog)
- mesh a new chunk only once its in-range neighbours are loaded
- no pointless remesh when a far chunk is unloaded
- neighbour chunk pointers fetched once per mesh (no hash lookup per block)
- up to 3 chunks integrated per frame, meshes limited by a 4 ms budget
- generation queue re-sorted only when the player changes chunk

Usage: python3 tools/apply_world_perf.py   (project root)
"""
import shutil
import sys
from pathlib import Path

CPP = Path("src/World.cpp")
HPP = Path("src/World.hpp")
MARK = "WORLD_PERF"

NEW_UPDATE = """void World::update(int playerWorldX, int playerWorldZ) {
    // WORLD_PERF
    const int centerX = floorDivide(playerWorldX, Chunk::Size);
    const int centerZ = floorDivide(playerWorldZ, Chunk::Size);
    const bool centerMoved = !meshCenterValid || centerX != meshCenterX
        || centerZ != meshCenterZ;
    meshCenterValid = true;
    meshCenterX = centerX;
    meshCenterZ = centerZ;

    if (centerMoved) {
        // Far chunks are simply dropped; their neighbours need no remesh because
        // the hole is out of sight (inside the fog).
        for (auto it = chunks.begin(); it != chunks.end();) {
            if (!insideRenderDistance(it->first, centerX, centerZ)) {
                it = chunks.erase(it);
            } else {
                ++it;
            }
        }
    }

    constexpr int neighborOffsets[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
    constexpr int MaxIntegratedPerFrame = 3;
    for (int integrated = 0; integrated < MaxIntegratedPerFrame; ++integrated) {
        GeneratedChunk completed;
        bool haveCompleted = false;
        {
            std::lock_guard<std::mutex> lock(generationMutex);
            while (!completedChunks.empty()) {
                completed = std::move(completedChunks.front());
                completedChunks.pop_front();
                scheduledChunks.erase(completed.position);
                if (insideRenderDistance(completed.position, centerX, centerZ)) {
                    haveCompleted = true;
                    break;
                }
            }
        }
        if (!haveCompleted) break;
        if (completed.error) std::rethrow_exception(completed.error);

        const ChunkPos pos = completed.position;
        auto overrides = blockOverrides.find(pos);
        if (overrides == blockOverrides.end()) {
            std::vector<WorldSave::BlockEdit> savedEdits;
            std::string loadError;
            if (!saveStore.loadChunkEdits(pos.x, pos.z, savedEdits, loadError)) {
                std::cerr << "Could not load saved edits for chunk " << pos.x << ','
                          << pos.z << ": " << loadError << '\\n';
            } else if (!savedEdits.empty()) {
                auto& chunkEdits = blockOverrides[pos];
                for (const WorldSave::BlockEdit& edit : savedEdits) {
                    chunkEdits.emplace(edit.index, static_cast<Block>(edit.block));
                }
                overrides = blockOverrides.find(pos);
            }
        }
        if (overrides != blockOverrides.end()) {
            for (const auto& overrideEntry : overrides->second) {
                const std::size_t index = overrideEntry.first;
                const int localX = static_cast<int>(index % Chunk::Size);
                const int localZ = static_cast<int>((index / Chunk::Size) % Chunk::Size);
                const int blockY = static_cast<int>(index / (Chunk::Size * Chunk::Size));
                completed.chunk->set(localX, blockY, localZ, overrideEntry.second);
            }
        }
        chunks.emplace(pos, std::move(completed.chunk));
        queueMesh(pos);
        for (const auto& offset : neighborOffsets) {
            queueMesh({pos.x + offset[0], pos.z + offset[1]});
        }
    }

    if (centerMoved) {
        std::vector<ChunkPos> desired;
        desired.reserve(static_cast<std::size_t>((RenderRadius * 2 + 1) * (RenderRadius * 2 + 1)));
        for (int z = centerZ - RenderRadius; z <= centerZ + RenderRadius; ++z) {
            for (int x = centerX - RenderRadius; x <= centerX + RenderRadius; ++x) {
                const ChunkPos pos{x, z};
                if (insideRenderDistance(pos, centerX, centerZ)
                    && chunks.find(pos) == chunks.end()) {
                    desired.push_back(pos);
                }
            }
        }
        std::sort(desired.begin(), desired.end(),
                  [centerX, centerZ](const ChunkPos& left, const ChunkPos& right) {
            const int leftDistance = (left.x - centerX) * (left.x - centerX)
                + (left.z - centerZ) * (left.z - centerZ);
            const int rightDistance = (right.x - centerX) * (right.x - centerX)
                + (right.z - centerZ) * (right.z - centerZ);
            return leftDistance < rightDistance;
        });
        {
            std::lock_guard<std::mutex> lock(generationMutex);
            // Rebuild the queue so the chunks nearest to the new position go first.
            // Chunks already being generated stay in scheduledChunks and are skipped.
            for (const ChunkPos& queued : generationQueue) scheduledChunks.erase(queued);
            generationQueue.clear();
            for (const ChunkPos& pos : desired) {
                if (scheduledChunks.insert(pos).second) generationQueue.push_back(pos);
            }
        }
        generationCondition.notify_all();
        // Chunks that were waiting for a neighbour that never arrived get another try.
        for (const auto& entry : chunks) {
            if (entry.second->vao == 0) queueMesh(entry.first);
        }
    }

    // Mesh budget: at least one chunk per frame, then stop after about 4 ms.
    const auto meshStart = std::chrono::steady_clock::now();
    bool builtOne = false;
    while (!meshQueue.empty()) {
        if (builtOne && std::chrono::steady_clock::now() - meshStart
                > std::chrono::milliseconds(4)) {
            break;
        }
        const ChunkPos pos = meshQueue.front();
        meshQueue.pop_front();
        dirtyMeshes.erase(pos);
        Chunk* chunk = findChunk(pos.x, pos.z);
        if (chunk == nullptr) continue;
        // A chunk that was never meshed waits until its in-range neighbours exist,
        // otherwise it would get a wall of useless faces and be rebuilt right away.
        if (chunk->vao == 0 && !neighborsReady(pos)) continue;
        rebuildMesh(*chunk);
        builtOne = true;
    }
}

"""

NEW_REBUILD = """bool World::neighborsReady(const ChunkPos& pos) const {
    // WORLD_PERF
    constexpr int offsets[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
    for (const auto& offset : offsets) {
        const ChunkPos other{pos.x + offset[0], pos.z + offset[1]};
        if (findChunk(other.x, other.z) != nullptr) continue;
        if (insideRenderDistance(other, meshCenterX, meshCenterZ)) return false;
    }
    return true;
}

void World::rebuildMesh(Chunk& chunk) const {
    // WORLD_PERF: look up the 3x3 chunks around once, not once per block.
    const Chunk* around[3][3];
    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            around[dz + 1][dx + 1] = (dx == 0 && dz == 0)
                ? &chunk : findChunk(chunk.x + dx, chunk.z + dz);
        }
    }
    const int baseX = (chunk.x - 1) * Chunk::Size;
    const int baseZ = (chunk.z - 1) * Chunk::Size;
    chunk.rebuildMesh([&around, baseX, baseZ](int worldX, int y, int worldZ) -> Block {
        const int offsetX = floorDivide(worldX - baseX, Chunk::Size);
        const int offsetZ = floorDivide(worldZ - baseZ, Chunk::Size);
        if (offsetX < 0 || offsetX > 2 || offsetZ < 0 || offsetZ > 2) return Block::Air;
        const Chunk* other = around[offsetZ][offsetX];
        if (other == nullptr) return Block::Air;
        return other->get(worldX - (baseX + offsetX * Chunk::Size), y,
                          worldZ - (baseZ + offsetZ * Chunk::Size));
    });
}
"""

OLD_INSIDE = """bool World::insideRenderDistance(const ChunkPos& pos, int centerX, int centerZ) {
    return std::abs(pos.x - centerX) <= RenderRadius
        && std::abs(pos.z - centerZ) <= RenderRadius;
}"""
NEW_INSIDE = """bool World::insideRenderDistance(const ChunkPos& pos, int centerX, int centerZ) {
    // WORLD_PERF: round load area; the square's corners lie beyond the fog.
    const int dx = pos.x - centerX;
    const int dz = pos.z - centerZ;
    return dx * dx + dz * dz <= RenderRadius * RenderRadius + RenderRadius;
}"""


def fail(message):
    print("ERROR:", message)
    return 1


def main():
    if not CPP.exists() or not HPP.exists():
        return fail("run from the project root")
    cpp = CPP.read_text()
    hpp = HPP.read_text()
    if MARK in cpp or MARK in hpp:
        print("Already applied, nothing to do.")
        return 0

    start = cpp.find("void World::update(int playerWorldX, int playerWorldZ) {")
    end = cpp.find("void World::draw() const {")
    rebuild = cpp.find("void World::rebuildMesh(Chunk& chunk) const {")
    if min(start, end, rebuild) < 0 or not (start < end < rebuild):
        return fail("update()/draw()/rebuildMesh() anchors not found")
    if cpp.count(OLD_INSIDE) != 1:
        return fail("insideRenderDistance body not found exactly once")
    if cpp.count("#include <algorithm>\n") != 1:
        return fail("include anchor not found")

    members = "    std::unordered_set<ChunkPos, ChunkPosHash> dirtyMeshes;\n"
    decl = "    void rebuildMesh(Chunk& chunk) const;\n"
    if hpp.count(members) != 1 or hpp.count(decl) != 1:
        return fail("World.hpp anchors not found exactly once")

    for path in (CPP, HPP):
        backup = Path(str(path) + ".before_world_perf")
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)

    cpp = cpp[:start] + NEW_UPDATE + cpp[end:rebuild] + NEW_REBUILD
    cpp = cpp.replace(OLD_INSIDE, NEW_INSIDE, 1)
    cpp = cpp.replace("#include <algorithm>\n",
                      "#include <algorithm>\n#include <chrono>\n", 1)
    hpp = hpp.replace(members, members
        + "    // WORLD_PERF\n    int meshCenterX{0};\n    int meshCenterZ{0};\n"
        + "    bool meshCenterValid{false};\n", 1)
    hpp = hpp.replace(decl, decl
        + "    bool neighborsReady(const ChunkPos& pos) const;\n", 1)
    CPP.write_text(cpp)
    HPP.write_text(hpp)

    if MARK not in CPP.read_text() or MARK not in HPP.read_text():
        shutil.copy2(str(CPP) + ".before_world_perf", CPP)
        shutil.copy2(str(HPP) + ".before_world_perf", HPP)
        return fail("verification failed, backups restored")
    print("World performance patch applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
