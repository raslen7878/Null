#!/usr/bin/env python3
"""Chunk streaming: no more full reload when you cross a chunk border, and your
changes to the world stay.

Run from the project root:

    python3 apply_nether_streaming.py            # apply
    python3 apply_nether_streaming.py --restore  # undo

Before: every time you crossed a chunk border the game threw away all 81 chunks,
generated them again and rebuilt every mesh (a quarter of a second of freeze), and
the blocks you had broken came back because the world was generated from scratch.
Breaking a block also rebuilt all 81 meshes.

Now:
  * only the chunks that left the view distance are unloaded, only the new ones are
    generated, two per frame, nearest first (the first load at start is done at once);
  * a chunk you changed is kept in memory when it goes out of range, and comes back
    with your changes. (This is memory only: nothing is written to disk yet, so the
    changes are gone when you close the game.)
  * new chunks and their neighbours get new meshes, a few per frame;
  * breaking a block rebuilds only its chunk, plus the neighbour on the other side
    when the block was on a chunk border.
Only nether/NetherGame.cpp changes (backup: NetherGame.cpp.before_nether_streaming).
Works with or without apply_nether_plantfix2.py.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "nether" / "NetherGame.cpp"
BACKUP = TARGET.with_name(TARGET.name + ".before_nether_streaming")

PATCHES = [
    (r'''#include <cstdlib>
''',
     r'''#include <cstdlib>
#include <deque>
#include <unordered_set>
'''),
    (r'''    std::unique_ptr<nether::Chunk> data;
    GLuint vao{0};''',
     r'''    std::unique_ptr<nether::Chunk> data;
    bool edited{false};  // changed by the player: kept in memory when unloaded
    GLuint vao{0};'''),
    (r'''    float footstepDistance = 0.0f;
''',
     r'''    float footstepDistance = 0.0f;
    // Chunk streaming state.
    constexpr int ChunksPerFrame = 2;
    constexpr int MeshesPerFrame = 4;
    std::unordered_map<ChunkPosition, std::unique_ptr<nether::Chunk>, ChunkPositionHash>
        editedChunks;
    std::vector<ChunkPosition> pendingChunks;
    std::deque<ChunkPosition> meshQueue;
    std::unordered_set<ChunkPosition, ChunkPositionHash> meshQueued;
    bool initialLoad = true;
    const auto queueMesh = [&](ChunkPosition position) {
        if (meshQueued.insert(position).second) meshQueue.push_back(position);
    };
'''),
    (r'''        if (centerX != lastChunkX || centerZ != lastChunkZ) {
            for (auto& entry : chunks) {
                if (entry.second.vbo != 0) glDeleteBuffers(1, &entry.second.vbo);
                if (entry.second.vao != 0) glDeleteVertexArrays(1, &entry.second.vao);
            }
            chunks.clear();
            for (int z = centerZ - ViewDistanceChunks; z <= centerZ + ViewDistanceChunks; ++z) {
                for (int x = centerX - ViewDistanceChunks; x <= centerX + ViewDistanceChunks; ++x) {
                    RenderChunk chunk;
                    chunk.data = std::make_unique<nether::Chunk>(x, z);
                    nether::World::generateChunkData(*chunk.data, Seed);
                    chunks.emplace(ChunkPosition{x, z}, std::move(chunk));
                }
            }
            for (auto& entry : chunks) {
                const auto vertices = buildChunkVertices(chunks, entry.first.x, entry.first.z);
                if (!uploadChunk(entry.second, vertices)) {
                    std::cerr << "Could not upload Nether chunk mesh\n";
                    failed = true;
                    break;
                }
            }
            lastChunkX = centerX;
            lastChunkZ = centerZ;
        }
''',
     r'''        if (centerX != lastChunkX || centerZ != lastChunkZ) {
            // Unload the chunks that are now out of range. Chunks the player changed
            // are kept in memory (editedChunks) so the changes are still there when
            // the chunk comes back into range.
            for (auto it = chunks.begin(); it != chunks.end();) {
                const bool inRange =
                    std::abs(it->first.x - centerX) <= ViewDistanceChunks
                    && std::abs(it->first.z - centerZ) <= ViewDistanceChunks;
                if (inRange) {
                    ++it;
                    continue;
                }
                if (it->second.vbo != 0) glDeleteBuffers(1, &it->second.vbo);
                if (it->second.vao != 0) glDeleteVertexArrays(1, &it->second.vao);
                if (it->second.edited) editedChunks[it->first] = std::move(it->second.data);
                it = chunks.erase(it);
            }
            // Queue the chunks that are missing, nearest first.
            pendingChunks.clear();
            for (int z = centerZ - ViewDistanceChunks; z <= centerZ + ViewDistanceChunks; ++z) {
                for (int x = centerX - ViewDistanceChunks; x <= centerX + ViewDistanceChunks; ++x) {
                    if (chunks.find({x, z}) == chunks.end()) pendingChunks.push_back({x, z});
                }
            }
            std::sort(pendingChunks.begin(), pendingChunks.end(),
                      [&](const ChunkPosition& first, const ChunkPosition& second) {
                          const int firstDistance = (first.x - centerX) * (first.x - centerX)
                              + (first.z - centerZ) * (first.z - centerZ);
                          const int secondDistance = (second.x - centerX) * (second.x - centerX)
                              + (second.z - centerZ) * (second.z - centerZ);
                          return firstDistance < secondDistance;
                      });
            lastChunkX = centerX;
            lastChunkZ = centerZ;
        }
        {
            // Stream chunks in a few per frame instead of rebuilding the whole map.
            // The very first load is done in one go so the player does not start
            // standing in the void.
            int chunkBudget = initialLoad ? static_cast<int>(pendingChunks.size())
                                          : ChunksPerFrame;
            while (chunkBudget-- > 0 && !pendingChunks.empty()) {
                const ChunkPosition position = pendingChunks.front();
                pendingChunks.erase(pendingChunks.begin());
                if (std::abs(position.x - lastChunkX) > ViewDistanceChunks
                    || std::abs(position.z - lastChunkZ) > ViewDistanceChunks
                    || chunks.find(position) != chunks.end()) {
                    continue;  // the player moved on, or it is already loaded
                }
                RenderChunk chunk;
                const auto edited = editedChunks.find(position);
                if (edited != editedChunks.end()) {
                    chunk.data = std::move(edited->second);
                    chunk.edited = true;
                    editedChunks.erase(edited);
                } else {
                    chunk.data = std::make_unique<nether::Chunk>(position.x, position.z);
                    nether::World::generateChunkData(*chunk.data, Seed);
                }
                chunks.emplace(position, std::move(chunk));
                // The new chunk and its four neighbours need a new mesh: faces on
                // their shared border were drawn or hidden without knowing each other.
                queueMesh(position);
                queueMesh({position.x - 1, position.z});
                queueMesh({position.x + 1, position.z});
                queueMesh({position.x, position.z - 1});
                queueMesh({position.x, position.z + 1});
            }
            int meshBudget = initialLoad ? static_cast<int>(meshQueue.size()) : MeshesPerFrame;
            while (meshBudget-- > 0 && !meshQueue.empty()) {
                const ChunkPosition position = meshQueue.front();
                meshQueue.pop_front();
                meshQueued.erase(position);
                const auto found = chunks.find(position);
                if (found == chunks.end()) continue;
                const auto vertices = buildChunkVertices(chunks, position.x, position.z);
                if (!uploadChunk(found->second, vertices)) {
                    std::cerr << "Could not upload Nether chunk mesh\n";
                    failed = true;
                    break;
                }
            }
            initialLoad = false;
        }
'''),
    (r'''                        for (auto& entry : chunks) {
                            const auto vertices = buildChunkVertices(
                                chunks, entry.first.x, entry.first.z);
                            if (!uploadChunk(entry.second, vertices)) {
                                std::cerr << "Could not update Nether chunk after mining\n";
                                failed = true;
                                break;
                            }
                        }
''',
     r'''                        // Rebuild only the chunk that changed, and the neighbour on the
                        // other side when the broken block was on a chunk border.
                        chunkIt->second.edited = true;
                        const ChunkPosition affected[5] = {
                            {chunkX, chunkZ}, {chunkX - 1, chunkZ}, {chunkX + 1, chunkZ},
                            {chunkX, chunkZ - 1}, {chunkX, chunkZ + 1}};
                        for (int index = 0; index < 5; ++index) {
                            if (index == 1 && localX != 0) continue;
                            if (index == 2 && localX != nether::Chunk::Size - 1) continue;
                            if (index == 3 && localZ != 0) continue;
                            if (index == 4 && localZ != nether::Chunk::Size - 1) continue;
                            const auto target = chunks.find(affected[index]);
                            if (target == chunks.end()) continue;
                            const auto vertices = buildChunkVertices(
                                chunks, affected[index].x, affected[index].z);
                            if (!uploadChunk(target->second, vertices)) {
                                std::cerr << "Could not update Nether chunk after mining\n";
                                failed = true;
                                break;
                            }
                        }
'''),
    (r'''        for (const auto& entry : chunks) {
            glBindVertexArray(entry.second.vao);
            glDrawArrays(GL_TRIANGLES, 0, entry.second.vertexCount);
        }
''',
     r'''        for (const auto& entry : chunks) {
            if (entry.second.vertexCount == 0) continue;  // not meshed yet
            glBindVertexArray(entry.second.vao);
            glDrawArrays(GL_TRIANGLES, 0, entry.second.vertexCount);
        }
'''),
]


def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def main():
    if "--restore" in sys.argv:
        if BACKUP.is_file():
            TARGET.write_bytes(BACKUP.read_bytes())
            BACKUP.unlink()
            print("restored nether/NetherGame.cpp")
        else:
            print("nothing to restore")
        return
    if not TARGET.is_file():
        fail("run this script from the project root (the folder with nether/)")
    text = TARGET.read_text()
    if "editedChunks" in text:
        print("Nothing to do: already applied.")
        return
    if BACKUP.exists():
        fail("a backup from an earlier run exists. Use --restore first.")
    for index, (old, new) in enumerate(PATCHES, 1):
        if text.count(old) != 1:
            fail(f"patch {index} matched {text.count(old)} times (expected 1). "
                 "Send me nether/NetherGame.cpp.\n--- looking for:\n" + old[:300])
        text = text.replace(old, new)
    BACKUP.write_bytes(TARGET.read_bytes())
    TARGET.write_text(text)
    print("updated nether/NetherGame.cpp")
    print("Rebuild and run. To undo: python3 apply_nether_streaming.py --restore")


if __name__ == "__main__":
    main()
