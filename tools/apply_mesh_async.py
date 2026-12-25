#!/usr/bin/env python3
"""MESH_ASYNC: chunk meshes are built by the worker threads, not by the main thread.

Chunk::rebuildMesh is split in three:
  makeMeshJob  (main thread)  copies the blocks around the chunk and its colours (~110 KB);
  buildMesh    (worker)       builds the vertices from that copy only: the code that
                              MESH_FAST made fast, unchanged, so the vertices are identical;
  applyMesh    (main thread)  uploads the finished vertices to OpenGL.
World::update queues jobs (a few per frame), uploads results (a few per frame) and ignores
a result that is older than the newest job of its chunk or whose chunk was unloaded.
Workers do meshing before generating chunks. Chunk::rebuildMesh still works (it runs the
three steps in a row), so tests keep working.

Also fixes a lighting race: a mesh reads light from the 8 chunks around it (the light grid is
4 blocks wide), but the first mesh only waited for the 4 side neighbours, so the corners were
lit as if a late diagonal chunk were air. It now waits for all 8 (when they are in range) and
a chunk that arrives wakes up the diagonal chunks that were waiting for it.

Usage: python3 tools/apply_mesh_async.py   (project root; apply_mesh_fast.py and
apply_worker_count.py first)
Idempotent; makes *.before_mesh_async backups first.
"""
import shutil
import sys
from pathlib import Path

MARK = "MESH_ASYNC"

# ---------------------------------------------------------------- Chunk.hpp
REGION_START = "    // MESH_FAST: texture of a block face, read from a table built once.\n"
REBUILD_START = "    template <typename BlockLookup>\n    void rebuildMesh(const BlockLookup& getWorldBlock) {\n"
REGION_END = "        upload(vertices, waterVertices);\n    }\n"
STEP1_START = "        // 1. Copy the surroundings once. Inside the chunk straight from the storage.\n"
STEP2_START = "        // 2. Sky light from above."

TYPES_AND_TINTS = """    // MESH_ASYNC: everything a mesh needs, copied out of the world, so a worker thread can
    // build it while the game keeps changing blocks.
    static constexpr int MeshBorder = 4;
    static constexpr int MeshSpan = Size + 2 * MeshBorder;
    struct MeshJob {
        int chunkX{0};
        int chunkZ{0};
        std::vector<Block> cache;   // MeshSpan x MeshSpan columns of Height blocks
        std::array<float, TintCells * 3> grassTint{};
        std::array<float, TintCells * 3> foliageTint{};
    };
    struct MeshData {
        std::vector<float> solid;
        std::vector<float> water;
    };

    // Same maths as faceCornerTint() / plantTint(), reading the colours of a MeshJob.
    static void faceCornerTintFrom(const std::array<float, TintCells * 3>& grassSource,
                                   const std::array<float, TintCells * 3>& foliageSource,
                                   Block block, int face, int corner, int localX, int localZ,
                                   float* out) {
        out[0] = out[1] = out[2] = 1.0f;
        out[3] = 0.0f;
        const bool grass = block == Block::Grass
            && face != static_cast<int>(BlockFace::Bottom);
        const bool foliage = block == Block::Leaves;
        if (!grass && !foliage) return;
        const std::array<float, TintCells * 3>& source = foliage ? foliageSource : grassSource;
        const int cornerX = localX + (FaceCornerOffsets[face][corner][0] > 0.5f ? 1 : 0);
        const int cornerZ = localZ + (FaceCornerOffsets[face][corner][2] > 0.5f ? 1 : 0);
        float sum[3] = {0.0f, 0.0f, 0.0f};
        for (int dz = -1; dz <= 0; ++dz) {
            for (int dx = -1; dx <= 0; ++dx) {
                const int at = tintIndex(cornerX + dx, cornerZ + dz);
                sum[0] += source[static_cast<std::size_t>(at)];
                sum[1] += source[static_cast<std::size_t>(at + 1)];
                sum[2] += source[static_cast<std::size_t>(at + 2)];
            }
        }
        out[0] = sum[0] * 0.25f;
        out[1] = sum[1] * 0.25f;
        out[2] = sum[2] * 0.25f;
        out[3] = (foliage || face == static_cast<int>(BlockFace::Top)) ? 1.0f : 2.0f;
    }

    static void plantTintFrom(const std::array<float, TintCells * 3>& grassSource,
                              Block block, int localX, int localZ, float* out) {
        out[0] = out[1] = out[2] = 1.0f;
        out[3] = 0.0f;
        if (block != Block::ShortGrass && block != Block::TallGrass
            && block != Block::TallGrassTop && block != Block::Fern
            && block != Block::LargeFern && block != Block::LargeFernTop) return;
        const int at = tintIndex(localX, localZ);
        out[0] = grassSource[static_cast<std::size_t>(at)];
        out[1] = grassSource[static_cast<std::size_t>(at + 1)];
        out[2] = grassSource[static_cast<std::size_t>(at + 2)];
        out[3] = 1.0f;
    }

"""

JOB_HEAD = """    // MESH_ASYNC: step 1 of a mesh, on the main thread: copy the surroundings.
    template <typename BlockLookup>
    MeshJob makeMeshJob(const BlockLookup& getWorldBlock) const {
        MeshJob job;
        job.chunkX = x;
        job.chunkZ = z;
        job.grassTint = grassTint;
        job.foliageTint = foliageTint;
        job.cache.resize(static_cast<std::size_t>(MeshSpan) * MeshSpan * Height);
        const auto skyIndex = [](int lx, int cellY, int lz) {
            return static_cast<std::size_t>(
                ((lz + MeshBorder) * MeshSpan + (lx + MeshBorder)) * Height + cellY);
        };
"""
JOB_TAIL = """        return job;
    }

    // MESH_ASYNC: step 2, safe on any thread: builds the vertices from the copy only.
"""
SYNC_AND_APPLY = """
    // Builds and uploads in one go (tests, or when no worker thread is available).
    template <typename BlockLookup>
    void rebuildMesh(const BlockLookup& getWorldBlock) {
        const MeshJob job = makeMeshJob(getWorldBlock);
        MeshData data;
        buildMesh(job, data);
        upload(data.solid, data.water);
    }

    // MESH_ASYNC: step 3, main thread only (OpenGL).
    void applyMesh(MeshData&& data) {
        upload(data.solid, data.water);
    }
"""

BLOCK_AT_OLD = """        // Block at world coordinates: from the cache when inside it, else the real lookup.
        const auto blockAt = [&](int worldX, int cellY, int worldZ) -> Block {
            const int lx = worldX - x * Size;
            const int lz = worldZ - z * Size;
            if (cellY < 0 || cellY >= Height || lx < -LightBorder || lx >= Size + LightBorder
                || lz < -LightBorder || lz >= Size + LightBorder) {
                return getWorldBlock(worldX, cellY, worldZ);
            }
            return cache[skyIndex(lx, cellY, lz)];
        };
"""
BLOCK_AT_NEW = """        // Block at world coordinates: from the copy; outside it (above or below the world,
        // or far from the chunk) there is air.
        const auto blockAt = [&](int worldX, int cellY, int worldZ) -> Block {
            const int lx = worldX - job.chunkX * Size;
            const int lz = worldZ - job.chunkZ * Size;
            if (cellY < 0 || cellY >= Height || lx < -LightBorder || lx >= Size + LightBorder
                || lz < -LightBorder || lz >= Size + LightBorder) {
                return Block::Air;
            }
            return cache[skyIndex(lx, cellY, lz)];
        };
"""

BUILD_EDITS = [
    ("    template <typename BlockLookup>\n    void rebuildMesh(const BlockLookup& getWorldBlock) {\n"
     "        std::vector<float> vertices;\n        std::vector<float> waterVertices;   // WATER_GEN\n",
     "    static void buildMesh(const MeshJob& job, MeshData& out) {\n"
     "        std::vector<float>& vertices = out.solid;\n"
     "        std::vector<float>& waterVertices = out.water;   // WATER_GEN\n"
     "        vertices.clear();\n        waterVertices.clear();\n"),
    ("        constexpr int LightBorder = 4;\n", "        constexpr int LightBorder = MeshBorder;\n"),
    ("        static thread_local std::vector<Block> cache;\n"
     "        static thread_local std::vector<float> skyGrid;\n"
     "        cache.resize(gridCells);\n"
     "        skyGrid.assign(gridCells, 0.0f);\n",
     "        const std::vector<Block>& cache = job.cache;\n"
     "        static thread_local std::vector<float> skyGrid;\n"
     "        skyGrid.assign(gridCells, 0.0f);\n"),
    (BLOCK_AT_OLD, BLOCK_AT_NEW),
    ("                            x * Size + c[0], c[1], z * Size + c[2]))) {\n",
     "                            job.chunkX * Size + c[0], c[1], job.chunkZ * Size + c[2]))) {\n"),
    ("                const int worldX = x * Size + localX;\n                const int worldZ = z * Size + localZ;\n",
     "                const int worldX = job.chunkX * Size + localX;\n"
     "                const int worldZ = job.chunkZ * Size + localZ;\n"),
    ("                        plantTint(block, localX, localZ, tint);\n",
     "                        plantTintFrom(job.grassTint, block, localX, localZ, tint);\n"),
    ("                                faceCornerTint(block, face, corner, localX, localZ,\n"
     "                                               cornerTint[corner]);\n",
     "                                faceCornerTintFrom(job.grassTint, job.foliageTint, block,\n"
     "                                                   face, corner, localX, localZ,\n"
     "                                                   cornerTint[corner]);\n"),
    ("        waterReserve = std::max(waterReserve, waterVertices.size());\n        upload(vertices, waterVertices);\n    }\n",
     "        waterReserve = std::max(waterReserve, waterVertices.size());\n    }\n"),
]


def build_chunk_region(old_region):
    """Turns the MESH_FAST rebuildMesh into makeMeshJob + buildMesh + rebuildMesh + applyMesh."""
    helpers_end = old_region.index(REBUILD_START)
    helpers = old_region[:helpers_end]                # cachedTexture() and openTable()
    rebuild = old_region[helpers_end:]
    step1 = rebuild.index(STEP1_START)
    step2 = rebuild.index(STEP2_START)
    head, copy_step, rest = rebuild[:step1], rebuild[step1:step2], rebuild[step2:]
    copy_step = (copy_step.replace("LightBorder", "MeshBorder")
                 .replace("&cache[skyIndex(", "&job.cache[skyIndex("))
    build = head.rstrip("\n") + "\n\n" + rest
    for old, new in BUILD_EDITS:
        if build.count(old) != 1:
            raise ValueError("expected exactly one: " + old.strip()[:60])
        build = build.replace(old, new, 1)
    return (TYPES_AND_TINTS + helpers + JOB_HEAD + copy_step.rstrip("\n") + "\n"
            + JOB_TAIL + build + SYNC_AND_APPLY)


INCLUDE_OLD = "#include <array>\n#include <vector>\n"
INCLUDE_NEW = "#include <algorithm>   // MESH_ASYNC: std::min / std::max below\n#include <array>\n#include <vector>\n"

# ---------------------------------------------------------------- World.hpp / World.cpp
HPP_EDITS = [
    ("    bool meshCenterValid{false};\n",
     "    bool meshCenterValid{false};\n"
     "    // MESH_ASYNC\n"
     "    struct MeshTask {\n        ChunkPos position;\n        std::uint64_t sequence;\n        Chunk::MeshJob job;\n    };\n"
     "    struct MeshResult {\n        ChunkPos position;\n        std::uint64_t sequence;\n        Chunk::MeshData data;\n    };\n"
     "    std::deque<MeshTask> meshTasks;        // guarded by generationMutex\n"
     "    std::deque<MeshResult> meshResults;    // guarded by generationMutex\n"
     "    std::unordered_map<ChunkPos, std::uint64_t, ChunkPosHash> meshSequence;   // main thread\n"
     "    std::uint64_t nextMeshSequence{1};\n"),
    ("    void rebuildMesh(Chunk& chunk) const;\n",
     "    void rebuildMesh(Chunk& chunk) const;\n"
     "    Chunk::MeshJob makeMeshJob(const Chunk& chunk) const;   // MESH_ASYNC\n"),
]

UPDATE_START = "    // Mesh budget: at least one chunk per frame, then stop after about 4 ms.\n"
UPDATE_END = "        rebuildMesh(*chunk);\n        builtOne = true;\n    }\n"
UPDATE_NEW = """    // MESH_ASYNC: finished meshes are uploaded here (OpenGL); new meshes are built by the
    // worker threads from a copy of the blocks around the chunk.
    {
        constexpr int MaxUploadsPerFrame = 3;
        const auto uploadStart = std::chrono::steady_clock::now();
        for (int uploaded = 0; uploaded < MaxUploadsPerFrame;) {
            MeshResult result;
            {
                std::lock_guard<std::mutex> lock(generationMutex);
                if (meshResults.empty()) break;
                result = std::move(meshResults.front());
                meshResults.pop_front();
            }
            Chunk* chunk = findChunk(result.position.x, result.position.z);
            const auto newest = meshSequence.find(result.position);
            // A result is stale when its chunk is gone or a newer job was queued for it.
            if (chunk == nullptr || newest == meshSequence.end()
                || newest->second != result.sequence) {
                continue;
            }
            chunk->applyMesh(std::move(result.data));
            ++uploaded;
            if (std::chrono::steady_clock::now() - uploadStart
                    > std::chrono::milliseconds(4)) {
                break;
            }
        }
    }
    {
        constexpr std::size_t MaxQueuedMeshTasks = 6;
        constexpr int MaxJobsPerFrame = 3;
        const auto jobStart = std::chrono::steady_clock::now();
        int created = 0;
        while (!meshQueue.empty() && created < MaxJobsPerFrame) {
            if (created > 0 && std::chrono::steady_clock::now() - jobStart
                    > std::chrono::milliseconds(3)) {
                break;
            }
            {
                std::lock_guard<std::mutex> lock(generationMutex);
                if (meshTasks.size() >= MaxQueuedMeshTasks) break;
            }
            const ChunkPos pos = meshQueue.front();
            meshQueue.pop_front();
            dirtyMeshes.erase(pos);
            Chunk* chunk = findChunk(pos.x, pos.z);
            if (chunk == nullptr) continue;
            // A chunk that was never meshed waits until its in-range neighbours exist,
            // otherwise it would get a wall of useless faces and be rebuilt right away.
            if (chunk->vao == 0 && !neighborsReady(pos)) continue;
            MeshTask task{pos, nextMeshSequence++, makeMeshJob(*chunk)};
            meshSequence[pos] = task.sequence;
            {
                std::lock_guard<std::mutex> lock(generationMutex);
                meshTasks.push_back(std::move(task));
            }
            generationCondition.notify_one();
            ++created;
        }
    }
"""

MAKE_JOB = """Chunk::MeshJob World::makeMeshJob(const Chunk& chunk) const {
    // MESH_ASYNC: look up the 3x3 chunks around once; the lookup only runs on the main thread.
    const Chunk* around[3][3];
    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            around[dz + 1][dx + 1] = (dx == 0 && dz == 0)
                ? &chunk : findChunk(chunk.x + dx, chunk.z + dz);
        }
    }
    const int baseX = (chunk.x - 1) * Chunk::Size;
    const int baseZ = (chunk.z - 1) * Chunk::Size;
    static_assert(Chunk::Size == 16, "the lookup below assumes 16-block chunks");
    return chunk.makeMeshJob([&around, baseX, baseZ](int worldX, int y, int worldZ) -> Block {
        const int relativeX = worldX - baseX;
        const int relativeZ = worldZ - baseZ;
        const int offsetX = relativeX >> 4;
        const int offsetZ = relativeZ >> 4;
        if (offsetX < 0 || offsetX > 2 || offsetZ < 0 || offsetZ > 2) return Block::Air;
        const Chunk* other = around[offsetZ][offsetX];
        if (other == nullptr) return Block::Air;
        return other->get(relativeX & 15, y, relativeZ & 15);
    });
}

void World::rebuildMesh(Chunk& chunk) const {
"""

WORKER_OLD = """        ChunkPos pos{};
        {
            std::unique_lock<std::mutex> lock(generationMutex);
            generationCondition.wait(lock, [this] { return stopping || !generationQueue.empty(); });
            if (stopping) return;
            pos = generationQueue.front();
            generationQueue.pop_front();
        }
"""
WORKER_NEW = """        ChunkPos pos{};
        MeshTask meshTask{};
        bool haveMeshTask = false;
        {
            std::unique_lock<std::mutex> lock(generationMutex);
            generationCondition.wait(lock, [this] {
                return stopping || !meshTasks.empty() || !generationQueue.empty();
            });
            if (stopping) return;
            // MESH_ASYNC: meshes first (they are on screen), chunk generation after.
            if (!meshTasks.empty()) {
                meshTask = std::move(meshTasks.front());
                meshTasks.pop_front();
                haveMeshTask = true;
            } else {
                pos = generationQueue.front();
                generationQueue.pop_front();
            }
        }
        if (haveMeshTask) {
            MeshResult result;
            result.position = meshTask.position;
            result.sequence = meshTask.sequence;
            try {
%(timer)s                Chunk::buildMesh(meshTask.job, result.data);
            } catch (...) {
                continue;   // the chunk keeps its previous mesh
            }
            {
                std::lock_guard<std::mutex> lock(generationMutex);
                meshResults.push_back(std::move(result));
            }
            continue;
        }
"""

NEIGHBOURS_OLD = (
    "    constexpr int offsets[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};\n"
    "    for (const auto& offset : offsets) {\n"
    "        const ChunkPos other{pos.x + offset[0], pos.z + offset[1]};\n")
NEIGHBOURS_NEW = (
    "    // MESH_ASYNC: the light grid reads 4 blocks around the chunk, so the diagonal\n"
    "    // chunks matter as much as the side ones.\n"
    "    constexpr int offsets[8][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1},\n"
    "                                   {-1, -1}, {1, -1}, {-1, 1}, {1, 1}};\n"
    "    for (const auto& offset : offsets) {\n"
    "        const ChunkPos other{pos.x + offset[0], pos.z + offset[1]};\n")
ARRIVAL_OLD = (
    "        chunks.emplace(pos, std::move(completed.chunk));\n"
    "        queueMesh(pos);\n"
    "        for (const auto& offset : neighborOffsets) {\n"
    "            queueMesh({pos.x + offset[0], pos.z + offset[1]});\n"
    "        }\n")
ARRIVAL_NEW = ARRIVAL_OLD + (
    "        // MESH_ASYNC: diagonal chunks that were waiting for this one can be meshed now.\n"
    "        for (int diagonalZ = -1; diagonalZ <= 1; diagonalZ += 2) {\n"
    "            for (int diagonalX = -1; diagonalX <= 1; diagonalX += 2) {\n"
    "                const ChunkPos corner{pos.x + diagonalX, pos.z + diagonalZ};\n"
    "                const Chunk* waiting = findChunk(corner.x, corner.z);\n"
    "                if (waiting != nullptr && waiting->vao == 0) queueMesh(corner);\n"
    "            }\n"
    "        }\n")

CPP_SIMPLE = [
    (NEIGHBOURS_OLD, NEIGHBOURS_NEW),
    (ARRIVAL_OLD, ARRIVAL_NEW),
    ("        stopping = true;\n        generationQueue.clear();\n",
     "        stopping = true;\n        generationQueue.clear();\n        meshTasks.clear();   // MESH_ASYNC\n"),
    ("        completedChunks.clear();\n        scheduledChunks.clear();\n    }\n    for (const ChunkPos& pos : modifiedChunks)",
     "        completedChunks.clear();\n        scheduledChunks.clear();\n        meshResults.clear();   // MESH_ASYNC\n    }\n    for (const ChunkPos& pos : modifiedChunks)"),
    ("                it = chunks.erase(it);\n",
     "                meshSequence.erase(it->first);   // MESH_ASYNC\n                it = chunks.erase(it);\n"),
    ("void World::rebuildMesh(Chunk& chunk) const {\n", MAKE_JOB),
    (WORKER_OLD, None),   # filled in main(): depends on the profiling timers being present
]


def main():
    hpp, cpp = Path("src/Chunk.hpp"), Path("src/Chunk.cpp")
    whpp, wcpp = Path("src/World.hpp"), Path("src/World.cpp")
    for path in (hpp, whpp, wcpp):
        if not path.exists():
            print("ERROR: missing", path, "(run from the project root)")
            return 1
    chunk_text, whpp_text, wcpp_text = hpp.read_text(), whpp.read_text(), wcpp.read_text()
    if MARK in chunk_text:
        print("Already applied, nothing to do.")
        return 0
    for needed, text, name in (("MESH_FAST", chunk_text, "Chunk.hpp (apply_mesh_fast.py)"),
                               ("WORKER_COUNT", whpp_text, "World.hpp (apply_worker_count.py)")):
        if needed not in text:
            print("ERROR: run the script that adds", needed, "first:", name)
            return 1
    if chunk_text.count(REGION_START) != 1 or chunk_text.count(REGION_END) != 1:
        print("ERROR: MESH_FAST rebuildMesh not found exactly once in Chunk.hpp")
        return 1
    begin = chunk_text.index(REGION_START)
    finish = chunk_text.index(REGION_END) + len(REGION_END)
    try:
        new_region = build_chunk_region(chunk_text[begin:finish])
    except ValueError as error:
        print("ERROR: Chunk.hpp does not look like the MESH_FAST output:", error)
        return 1

    timer = ("                profile::MeshTimer meshTimer;   // WORLD_PROFILE\n"
             if "profile::MeshTimer" in wcpp_text else "")
    edits = [(old, new if new is not None else WORKER_NEW % {"timer": timer})
             for old, new in CPP_SIMPLE]
    for old, _ in edits:
        if wcpp_text.count(old) != 1:
            print("ERROR: anchor not found exactly once in World.cpp:", old.strip()[:60])
            return 1
    start = wcpp_text.find(UPDATE_START)
    stop = wcpp_text.find(UPDATE_END)
    if start < 0 or stop < start or wcpp_text.count(UPDATE_START) != 1:
        print("ERROR: the mesh loop of World::update was not found")
        return 1
    for old, _ in HPP_EDITS:
        if whpp_text.count(old) != 1:
            print("ERROR: anchor not found exactly once in World.hpp:", old.strip()[:60])
            return 1

    for path in (hpp, whpp, wcpp):
        backup = Path(str(path) + ".before_mesh_async")
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)
    new_chunk = chunk_text[:begin] + new_region + chunk_text[finish:]
    if "#include <algorithm>" not in new_chunk:
        if new_chunk.count(INCLUDE_OLD) != 1:
            print("ERROR: include block of Chunk.hpp not found")
            return 1
        new_chunk = new_chunk.replace(INCLUDE_OLD, INCLUDE_NEW, 1)
    hpp.write_text(new_chunk)
    whpp_new = whpp_text
    for old, new in HPP_EDITS:
        whpp_new = whpp_new.replace(old, new, 1)
    whpp.write_text(whpp_new)
    wcpp_new = wcpp_text[:start] + UPDATE_NEW + wcpp_text[stop + len(UPDATE_END):]
    for old, new in edits:
        wcpp_new = wcpp_new.replace(old, new, 1)
    wcpp.write_text(wcpp_new)

    for path in (hpp, whpp, wcpp):
        if MARK not in path.read_text():
            for other in (hpp, whpp, wcpp):
                shutil.copy2(str(other) + ".before_mesh_async", other)
            print("ERROR: verification failed, backups restored")
            return 1
    print("Meshing now runs in the worker threads.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
