#pragma once

#include "Chunk.hpp"
#include "LightEngine.hpp" // LIGHT_ENGINE
#include "LightRules.hpp"
#include "WorldSave.hpp"
#include "redstone/Redstone.hpp"

#include <array>
#include <condition_variable>
#include <deque>
#include <exception>
#include <filesystem>
#include <functional>
#include <memory>
#include <mutex>
#include <thread>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

enum class BiomeType;

class World {
  public:
    static constexpr int RenderRadius = 4;
    // WATER_FLOW: called (on the main thread) after every successful setBlockAtWorld.
    std::function<void(int, int, int)> onBlockChanged;

    explicit World(std::filesystem::path saveDirectory = "worlds/default",
                   std::uint64_t requestedSeed = 1337);
    ~World();

    World(const World&) = delete;
    World& operator=(const World&) = delete;

    void update(int playerWorldX, int playerWorldZ);
    void updateRedstone(
        double deltaTime, const std::vector<redstone::BlockPosition>& entityProbeCells = {},
        const std::function<int(const redstone::BlockPosition&, Block)>& entityCount = {},
        const redstone::Redstone::ComparatorInput& comparatorInput = {});
    bool activateRedstoneButton(int worldX, int blockY, int worldZ);
    bool cycleRedstoneRepeater(int worldX, int blockY, int worldZ);
    // REDSTONE_NOTE_DAYLIGHT
    void setRedstoneSunLevel(int level) {
        redstone.setSunLevel(level);
    }
    std::vector<redstone::NoteEvent> takeRedstoneNotes() {
        return redstone.takeNoteEvents();
    }
    std::vector<redstone::DispenseEvent> takeRedstoneDispenses() {
        return redstone.takeDispenseEvents();
    } // REDSTONE_DISPENSER_FIRE
    // REDSTONE_OBSERVER_TARGET: an arrow (or anything else) hit a target block; power 1..15 for
    // holdTicks ticks
    bool hitRedstoneTarget(int worldX, int blockY, int worldZ, int power, int holdTicks);
    std::vector<redstone::PistonEvent> takeRedstonePistons() {
        return redstone.takePistonEvents();
    } // REDSTONE_PISTON_SOUND
    void updateCopperOxidation(float deltaTime);
    void draw() const;
    void drawWater() const;                       // WATER_GEN
    void drawWater(const Frustum& frustum) const; // FRUSTUM_CULL
    // Draws only the chunks whose bounding box touches the view frustum.
    void draw(const Frustum& frustum) const;
    // CAVE_CULL: where the camera is (call before draw(frustum)); it decides which cave
    // faces and which surface faces are drawn.
    void setViewer(float x, float y, float z) const {
        viewerX = x;
        viewerY = y;
        viewerZ = z;
        viewerKnown = true;
    }
    mutable float viewerX{0.0f};
    mutable float viewerY{0.0f};
    mutable float viewerZ{0.0f};
    mutable bool viewerKnown{false};
    // DRAW_STATS: filled by draw(frustum), shown on the F3 screen.
    mutable int drawnChunkCount{0};
    mutable int loadedChunkCount{0};
    mutable long long drawnVertexCount{0};
    void clear();
    bool isChunkLoadedAt(int worldX, int worldZ) const;
    bool isSolidAtBlock(int worldX, int blockY, int worldZ) const;
    bool tryGetBlockAtWorld(int worldX, int blockY, int worldZ, Block& block) const;
    std::array<float, 4> breakParticleTint(Block block, int worldX, int worldZ) const;
    bool setBlockAtWorld(int worldX, int blockY, int worldZ, Block block);
    // Temporary visual edits update chunk meshes but are not written to world saves.
    bool setTransientBlockAtWorld(int worldX, int blockY, int worldZ, Block block);
    std::uint64_t seed() const {
        return worldSeed;
    }
    int terrainHeightAt(int worldX, int worldZ) const;
    BiomeType biomeAtWorld(int worldX, int worldZ) const;
    // LUSH_TELEPORT: the nearest lush chamber (see World.cpp).
    // STRUCTURE_TELEPORT: the nearest site of a structure ("desert_well" or "pillager_outpost").
    // outX / outZ = the middle of the structure, outY = the ground there.
    bool findNearestStructure(const char* kind, int fromX, int fromZ, int minDistance,
                              int searchRadius, const std::vector<std::pair<int, int>>& visited,
                              int& outX, int& outY, int& outZ) const;
    // OUTPOST_PILLAGERS: every site of a structure kind whose tower is within `radius` blocks of
    // (centerX, centerZ), as {tower x, tower z, tower top floor y, ground y, half the width}.
    std::string structureLootTable(int x, int y, int z) const; // LOOT
    void findStructuresNear(const char* kind, int centerX, int centerZ, int radius,
                            std::vector<std::array<int, 5>>& out) const;
    bool findNearestLushCave(int fromX, int fromZ, int minDistance, int searchRadius,
                             const std::vector<std::pair<int, int>>& visited, int& outX, int& outY,
                             int& outZ) const;
    bool riverAtWorld(int worldX, int worldZ) const;
    static void generateChunkData(Chunk& chunk, std::uint64_t seed,
                                  std::uint32_t generatorVersion = WorldSave::GeneratorVersion);

  private:
    struct ChunkPos {
        int x;
        int z;

        bool operator==(const ChunkPos& other) const {
            return x == other.x && z == other.z;
        }
    };

    struct ChunkPosHash {
        std::size_t operator()(const ChunkPos& pos) const;
    };

    using ChunkMap = std::unordered_map<ChunkPos, std::unique_ptr<Chunk>, ChunkPosHash>;
    using BlockOverrides = std::unordered_map<std::size_t, Block>;
    using SaveEdits = std::vector<WorldSave::BlockEdit>;
    struct GeneratedChunk {
        ChunkPos position;
        std::unique_ptr<Chunk> chunk;
        std::exception_ptr error;
    };
    struct SaveJob {
        ChunkPos position;
        SaveEdits edits;
    };

  public:
    // PARTICLE_LIGHT: light levels 0..15 of a block cell (main thread only)
    int skyLightAt(int x, int y, int z) const { return lightEngine.skyLight(x, y, z); }
    int blockLightAt(int x, int y, int z) const { return lightEngine.blockLight(x, y, z); }

  private:
    // LIGHT_ENGINE: 15-level sky and block light, kept per chunk (main thread only).
    mutable LightEngine lightEngine{
        Chunk::Height,
        LightEngine::Rules{[this](int x, int y, int z) {
                               return static_cast<int>(lightrules::opacity(lightBlock(x, y, z)));
                           },
                           [this](int x, int y, int z) {
                               return static_cast<int>(lightrules::emission(lightBlock(x, y, z)));
                           }}};
    mutable const Chunk* lightCacheChunk{nullptr};
    mutable int lightCacheX{0};
    mutable int lightCacheZ{0};
    Block lightBlock(int worldX, int y, int worldZ) const;
    void fillMeshLight(Chunk::MeshJob& job) const;
    void flushLightDirty();

    ChunkMap chunks;
    std::unordered_map<ChunkPos, BlockOverrides, ChunkPosHash> blockOverrides;
    std::unordered_set<ChunkPos, ChunkPosHash> modifiedChunks;
    std::mutex generationMutex;
    std::condition_variable generationCondition;
    std::deque<ChunkPos> generationQueue;
    bool preferMeshTask{false}; // keep new chunk generation moving while meshes are rebuilt
    std::deque<GeneratedChunk> completedChunks;
    std::unordered_set<ChunkPos, ChunkPosHash> scheduledChunks;
    std::vector<std::thread> workers; // WORKER_COUNT: sized in the constructor
    bool stopping{false};
    bool cleared{false};
    std::uint64_t worldSeed{1337};
    std::uint32_t worldGeneratorVersion{WorldSave::GeneratorVersion};
    WorldSave saveStore;
    redstone::Redstone redstone;
    std::vector<redstone::BlockPosition> previousRedstoneEntityCells;
    std::mutex saveMutex;
    std::condition_variable saveCondition;
    std::deque<ChunkPos> saveQueue;
    std::unordered_map<ChunkPos, SaveEdits, ChunkPosHash> pendingSaves;
    std::thread saveWorker;
    bool saveStopping{false};
    std::deque<ChunkPos> meshQueue;
    // SLICED_UPLOAD: the chunk whose mesh is being copied to the GPU (at most one at a time).
    struct UploadEntry {
        ChunkPos position;
        std::uint64_t sequence;
    };
    std::deque<UploadEntry> uploadQueue;
    std::unordered_set<ChunkPos, ChunkPosHash> dirtyMeshes;
    // WORLD_PERF
    int meshCenterX{0};
    int meshCenterZ{0};
    bool meshCenterValid{false};
    // MESH_ASYNC
    struct MeshTask {
        ChunkPos position;
        std::uint64_t sequence;
        Chunk::MeshJob job;
        bool simplified;
    };
    struct MeshResult {
        ChunkPos position;
        std::uint64_t sequence;
        Chunk::MeshData data;
        bool simplified;
    };
    std::deque<MeshTask> meshTasks;     // guarded by generationMutex
    std::deque<MeshResult> meshResults; // guarded by generationMutex
    std::unordered_map<ChunkPos, std::uint64_t, ChunkPosHash> meshSequence; // main thread
    std::uint64_t nextMeshSequence{1};
    float copperOxidationAccumulator{0.0f};
    std::size_t copperOxidationChunkCursor{0};

    static int floorDivide(int value, int divisor);
    static bool chunkVisible(const Chunk& chunk, const Frustum& frustum); // FRUSTUM_CULL
    static bool insideRenderDistance(const ChunkPos& pos, int centerX, int centerZ);
    static bool usesSimplifiedMesh(const ChunkPos& pos, int centerX, int centerZ);

    void workerLoop();
    void saveLoop();
    void queueChunkSave(const ChunkPos& pos);
    void queueMesh(const ChunkPos& pos);
    Chunk* findChunk(int chunkX, int chunkZ) const;
    Block getBlock(int worldX, int y, int worldZ) const;
    void rebuildMesh(Chunk& chunk) const;
    Chunk::MeshJob makeMeshJob(const Chunk& chunk) const; // MESH_ASYNC
    bool neighborsReady(const ChunkPos& pos) const;
};
