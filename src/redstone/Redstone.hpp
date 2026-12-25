#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>
#include <functional>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#include "../Chunk.hpp"
#include "BlockStates.hpp"

namespace redstone {

struct BlockPosition {
    int x{0};
    int y{0};
    int z{0};

    bool operator==(const BlockPosition& other) const {
        return x == other.x && y == other.y && z == other.z;
    }
};

struct ChunkPosition {
    int x{0};
    int z{0};

    bool operator==(const ChunkPosition& other) const {
        return x == other.x && z == other.z;
    }
};

// REDSTONE_NOTE_DAYLIGHT: a note block that just got a signal (read by the game, which plays the
// sound) REDSTONE_PISTON_SOUND: a piston that just extended (extend = true) or retracted.
struct PistonEvent {
    BlockPosition position;
    bool extend{false};
    int facing{0}; // REDSTONE_PISTON_PUSH: 0 down 1 up 2 north 3 south 4 west 5 east
    int pushed{0}; // cells covered by the head and the pushed blocks
    Block destroyed{
        Block::Air}; // REDSTONE_PISTON_DROPS: what the push destroyed at the end of the line
    BlockPosition destroyedAt{};
};

// REDSTONE_DISPENSER_FIRE: a dispenser / dropper that just got a signal.
struct DispenseEvent {
    BlockPosition position;
    int facing{0}; // 0 -x, 1 +x, 2 up, 3 down, 4 -z, 5 +z
    bool dropper{false};
    bool crafter{false}; // CRAFTER: craft instead of throwing an item out
};

struct NoteEvent {
    BlockPosition position;
    int note{0};
};

class Redstone {
  public:
    static constexpr double TickRate = 20.0;
    static constexpr double TickDuration = 1.0 / TickRate;
    static constexpr std::size_t DefaultTickBudget = 5;
    static constexpr std::size_t DefaultNeighborBudget = 4096;

    using ChunkLoaded = std::function<bool(int chunkX, int chunkZ)>;
    using NeighborUpdate = std::function<void(const BlockPosition&)>;
    using BoundaryCellRelevant = std::function<bool(const BlockPosition&)>;
    using BlockReader = std::function<bool(const BlockPosition&, Block&)>;
    using BlockWriter = std::function<bool(const BlockPosition&, Block)>;
    using ScheduledUpdate = std::function<bool(const BlockPosition&, Block expected, Block target)>;
    using ComparatorInput = std::function<int(const BlockPosition&, Block)>;

    // Advances fixed 20 Hz ticks. Excess time remains accumulated when the per-call
    // tick budget is reached, so a delayed frame cannot silently discard simulation time.
    std::size_t advance(double deltaTime, const ChunkLoaded& chunkLoaded,
                        const NeighborUpdate& processNeighbor,
                        std::size_t tickBudget = DefaultTickBudget,
                        std::size_t neighborBudget = DefaultNeighborBudget,
                        const ScheduledUpdate& processScheduled = {});

    // Queues the six adjacent cells in a stable order. Notifications are iterative and
    // deduplicated; processing a notification never recursively processes its neighbors.
    void notifyBlockChanged(const BlockPosition& changed);
    void notifyBlockAndNeighbors(const BlockPosition& changed);
    void notifyNeighbors(const BlockPosition& position);

    // Positions held because their chunks were unavailable are retried when that chunk
    // becomes available. The newly loaded chunk's boundary cells are also reconciled.
    void onChunkLoaded(int chunkX, int chunkZ, int chunkHeight,
                       const BoundaryCellRelevant& boundaryCellRelevant);

    // Evaluates one queued cell. World access is supplied by callbacks to keep this
    // subsystem independent from World and to preserve unloaded-versus-air semantics.
    void processNeighbor(const BlockPosition& position, const BlockReader& readBlock,
                         const BlockWriter& writeBlock,
                         const std::function<int(const BlockPosition&, Block)>& entityCount = {},
                         const ComparatorInput& comparatorInput = {});
    void scheduleBlockUpdate(const BlockPosition& position, std::uint64_t delayTicks,
                             Block expected, Block target);
    static bool supportsRedstone(Block block);
    static LeverMount leverMountForSupportFace(int blockFace);
    static int signalStrength(Block block);
    static int signalToward(Block block, const BlockPosition& source, const BlockPosition& target);

    // REDSTONE_NOTE_DAYLIGHT
    void setSunLevel(int level); // 0..15, how bright the sky is (daylight sensors)
    void registerDaylightSensor(const BlockPosition& position);
    std::vector<NoteEvent> takeNoteEvents();
    std::vector<DispenseEvent> takeDispenseEvents(); // REDSTONE_DISPENSER_FIRE
    // REDSTONE_OBSERVER_TARGET: called for every saved block of a freshly loaded chunk (wakes
    // observers / sensors)
    void registerWatcher(Block block, const BlockPosition& position);
    std::vector<PistonEvent> takePistonEvents(); // REDSTONE_PISTON_SOUND
    std::size_t queuedNeighborCount() const {
        return queue.size();
    }
    std::size_t deferredNeighborCount() const {
        return deferredCount;
    }
    double accumulatedTime() const {
        return accumulator;
    }
    std::uint64_t totalTicks() const {
        return ticks;
    }

  private:
    struct PositionHash {
        std::size_t operator()(const BlockPosition& position) const;
    };
    struct ChunkHash {
        std::size_t operator()(const ChunkPosition& position) const;
    };

    std::deque<BlockPosition> queue;
    std::unordered_set<BlockPosition, PositionHash> queued;
    std::unordered_map<ChunkPosition, std::unordered_set<BlockPosition, PositionHash>, ChunkHash>
        deferred;
    std::size_t deferredCount{0};
    // REDSTONE_NOTE_DAYLIGHT
    int sunLevel{0};
    std::unordered_set<BlockPosition, PositionHash> daylightSensors;
    std::unordered_set<BlockPosition, PositionHash> comparators;
    std::unordered_set<BlockPosition, PositionHash>
        tripwireHooks; // TRIPWIRE: re-checked twice a second
    std::vector<NoteEvent> noteEvents;
    std::vector<DispenseEvent> dispenseEvents; // REDSTONE_DISPENSER_FIRE
    // REDSTONE_OBSERVER_TARGET: the block each observer saw last time (memory only)
    std::unordered_map<BlockPosition, Block, PositionHash> observerSeen;
    bool hasScheduled(const BlockPosition& position) const;
    std::vector<PistonEvent> pistonEvents; // REDSTONE_PISTON_SOUND
    // REDSTONE_PISTON: pistons waiting for their 2-tick delay (or their next retry)
    std::unordered_map<BlockPosition, std::uint64_t, PositionHash> pistonDue;
    // REDSTONE_LOCK_BURNOUT: recent switch times of each torch, and torches that burnt out (until
    // which tick)
    std::unordered_map<BlockPosition, std::deque<std::uint64_t>, PositionHash> torchToggles;
    std::unordered_map<BlockPosition, std::uint64_t, PositionHash> burntTorches;
    // REDSTONE_SOLID_POWER: last known strong power of solid blocks (only non-zero entries)
    std::unordered_map<BlockPosition, int, PositionHash> solidPower;
    // REDSTONE_WEAK_DOORS: doors / trapdoors / gates that were powered at the last check
    // (in memory only: empty again after the game restarts)
    std::unordered_set<BlockPosition, PositionHash> poweredOpenables;
    struct ScheduledBlock {
        BlockPosition position;
        std::uint64_t dueTick{0};
        std::uint64_t sequence{0};
        Block expected{Block::Air};
        Block target{Block::Air};
    };
    std::vector<ScheduledBlock> scheduled;
    std::uint64_t nextScheduleSequence{0};
    double accumulator{0.0};
    std::uint64_t ticks{0};

    static int floorDivide(int value, int divisor);
    static ChunkPosition chunkOf(const BlockPosition& position);
    void enqueue(const BlockPosition& position);
    void processTick(const ChunkLoaded& chunkLoaded, const NeighborUpdate& processNeighbor,
                     const ScheduledUpdate& processScheduled, std::size_t neighborBudget);
};

} // namespace redstone
