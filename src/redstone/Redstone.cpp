#include "Redstone.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdlib>
#include <limits>

namespace redstone {
namespace {

constexpr int ChunkSize = 16;
constexpr int NeighborOffsets[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, -1, 0},
                                       {0, 1, 0},  {0, 0, -1}, {0, 0, 1}};
constexpr int TorchNeighborOffsetsForPiston[6][3] = { // REDSTONE_PISTON
    {-1, 0, 0}, {1, 0, 0}, {0, -1, 0}, {0, 1, 0}, {0, 0, -1}, {0, 0, 1}};
constexpr int DustNeighborOffsets[4][3] = {{-1, 0, 0}, {1, 0, 0}, {0, 0, -1}, {0, 0, 1}};

// REDSTONE_WEAK_DOORS: weak power (dust on / pointing at a solid block) and openable blocks.
// A solid block (stone, planks...) can be powered in two ways:
//   strong: a lever / button stuck on it, a lit torch under it, a repeater pointing into it,
//           a pressure plate on top of it. A strongly powered block powers everything around it.
//   weak:   redstone dust lying on it or pointing at it. A weakly powered block only powers
//           lamps, doors, repeaters and torches, never other dust.
struct PowerReader {
    const Redstone::BlockReader& read;
    bool ok{true};
    Block at(const BlockPosition& position) {
        Block block = Block::Air;
        if (!read(position, block))
            ok = false;
        return block;
    }
};

struct ConductorPower {
    int strong{0};
    int weak{0};
};

bool isDustJoinSource(Block block) {
    return isRedstoneLever(block) || isRedstoneButton(block) || isRedstonePressurePlate(block) ||
           isRedstoneTorch(block) || isComparator(block) || block == Block::RedstoneBlock;
}

// Does the dust at `dust` connect toward (dx, dz)? Other dust, a repeater lying on that axis,
// or any power source (lever, torch, button, plate, redstone block).
bool dustJoins(PowerReader& power, const BlockPosition& dust, int dx, int dz) {
    const Block next = power.at({dust.x + dx, dust.y, dust.z + dz});
    if (isRedstoneDust(next) || isDustJoinSource(next))
        return true;
    if (isRepeater(next) || isComparator(next)) {
        const RepeaterFacing facing =
            isRepeater(next) ? repeaterFacing(next) : comparatorFacing(next);
        const bool alongX = facing == RepeaterFacing::East || facing == RepeaterFacing::West;
        return alongX == (dx != 0);
    }
    return false;
}

// Dust feeds the block under it, and the blocks it points at. Dust without any connection
// points in all four directions, dust with one connection is a straight line.
bool dustPointsAt(PowerReader& power, const BlockPosition& dust, const BlockPosition& target) {
    if (target.x == dust.x && target.z == dust.z && target.y == dust.y - 1)
        return true;
    if (target.y != dust.y)
        return false;
    const int dx = target.x - dust.x;
    const int dz = target.z - dust.z;
    if (std::abs(dx) + std::abs(dz) != 1)
        return false;
    int joined = 0;
    int joinedX = 0;
    int joinedZ = 0;
    for (const auto& offset : DustNeighborOffsets) {
        if (dustJoins(power, dust, offset[0], offset[2])) {
            ++joined;
            joinedX = offset[0];
            joinedZ = offset[2];
        }
    }
    if (joined == 0)
        return true;
    if (joined == 1)
        return (dx == joinedX && dz == joinedZ) || (dx == -joinedX && dz == -joinedZ);
    return dustJoins(power, dust, dx, dz);
}

// Dust can climb one block when the adjacent side cell is solid, or step down into
// a lower cell when that side is open. Treat these diagonals as wire-to-wire links
// for signal reach and decay, not just as a rendering connection.
void dustNeighbors(PowerReader& power, const BlockPosition& cell,
                   std::vector<BlockPosition>& result) {
    const bool wall = isWallDust(power.at(cell));
    for (const auto& offset : NeighborOffsets) {
        const BlockPosition adjacent{cell.x + offset[0], cell.y + offset[1], cell.z + offset[2]};
        const Block adjacentBlock = power.at(adjacent);
        if (isRedstoneDust(adjacentBlock) && (wall || isWallDust(adjacentBlock)))
            result.push_back(adjacent);
    }
    if (wall)
        return;
    for (const auto& offset : DustNeighborOffsets) {
        const BlockPosition side{cell.x + offset[0], cell.y, cell.z + offset[2]};
        const Block sideBlock = power.at(side);
        if (isRedstoneDust(sideBlock)) {
            result.push_back(side);
            continue;
        }
        const BlockPosition step = Redstone::supportsRedstone(sideBlock)
                                       ? BlockPosition{side.x, side.y + 1, side.z}
                                       : BlockPosition{side.x, side.y - 1, side.z};
        if (step.y < 0 || step.y >= Chunk::Height)
            continue;
        if (isRedstoneDust(power.at(step)))
            result.push_back(step);
    }
}

BlockPosition repeaterOutput(Block repeater, const BlockPosition& at) {
    switch (repeaterFacing(repeater)) {
    case RepeaterFacing::North:
        return {at.x, at.y, at.z - 1};
    case RepeaterFacing::East:
        return {at.x + 1, at.y, at.z};
    case RepeaterFacing::South:
        return {at.x, at.y, at.z + 1};
    case RepeaterFacing::West:
        return {at.x - 1, at.y, at.z};
    }
    return at;
}

ConductorPower conductorPower(PowerReader& power, const BlockPosition& cell) {
    ConductorPower result;
    for (const auto& offset : NeighborOffsets) {
        const BlockPosition at{cell.x + offset[0], cell.y + offset[1], cell.z + offset[2]};
        const Block block = power.at(at);
        if (!power.ok)
            return result;
        int sx = 0, sy = 0, sz = 0;
        if (isRedstoneLever(block) && leverPowered(block)) {
            leverSupportOffset(block, sx, sy, sz);
            if (BlockPosition{at.x + sx, at.y + sy, at.z + sz} == cell)
                result.strong = 15;
        } else if (isRedstoneButton(block) && buttonPressed(block)) {
            leverSupportOffset(leverBlock(buttonMount(block), false), sx, sy, sz);
            if (BlockPosition{at.x + sx, at.y + sy, at.z + sz} == cell)
                result.strong = 15;
        } else if (isRedstoneTorch(block) && redstoneTorchLit(block)) {
            if (offset[1] == -1)
                result.strong = 15; // a torch under the block
        } else if (isRepeater(block) && repeaterPowered(block)) {
            if (repeaterOutput(block, at) == cell)
                result.strong = 15;
        } else if (isComparator(block) && comparatorOutput(block) > 0) {
            const RepeaterFacing facing = comparatorFacing(block);
            const BlockPosition output{
                at.x + (facing == RepeaterFacing::East) - (facing == RepeaterFacing::West), at.y,
                at.z + (facing == RepeaterFacing::South) - (facing == RepeaterFacing::North)};
            if (output == cell)
                result.strong = 15;
        } else if (isRedstonePressurePlate(block)) {
            if (offset[1] == 1)
                result.strong = std::max(result.strong, pressurePlateStrength(block));
        } else if (isRedstoneDust(block) && dustStrength(block) > 0) {
            if (isWallDust(block)) {
                result.weak = std::max(result.weak, dustStrength(block));
            } else if (offset[1] == 1 || (offset[1] == 0 && dustPointsAt(power, at, cell)))
                result.weak = std::max(result.weak, dustStrength(block));
        }
    }
    return result;
}

bool isOpenable(Block block) {
    return isOakDoorBlock(block) || isOakTrapdoorBlock(block) || isFenceGateBlock(block);
}

std::size_t combineHash(std::size_t seed, std::size_t value) {
    return seed ^ (value + static_cast<std::size_t>(0x9e3779b9U) + (seed << 6U) + (seed >> 2U));
}

} // namespace

std::size_t Redstone::PositionHash::operator()(const BlockPosition& position) const {
    std::size_t hash = std::hash<int>{}(position.x);
    hash = combineHash(hash, std::hash<int>{}(position.y));
    return combineHash(hash, std::hash<int>{}(position.z));
}

std::size_t Redstone::ChunkHash::operator()(const ChunkPosition& position) const {
    return combineHash(std::hash<int>{}(position.x), std::hash<int>{}(position.z));
}

int Redstone::floorDivide(int value, int divisor) {
    const int quotient = value / divisor;
    const int remainder = value % divisor;
    return remainder < 0 ? quotient - 1 : quotient;
}

ChunkPosition Redstone::chunkOf(const BlockPosition& position) {
    return {floorDivide(position.x, ChunkSize), floorDivide(position.z, ChunkSize)};
}

void Redstone::enqueue(const BlockPosition& position) {
    if (queued.insert(position).second)
        queue.push_back(position);
}

void Redstone::notifyBlockChanged(const BlockPosition& changed) {
    notifyNeighbors(changed);
}

void Redstone::notifyBlockAndNeighbors(const BlockPosition& changed) {
    enqueue(changed);
    notifyNeighbors(changed);
}

void Redstone::notifyNeighbors(const BlockPosition& position) {
    for (const auto& offset : NeighborOffsets) {
        enqueue({position.x + offset[0], position.y + offset[1], position.z + offset[2]});
    }
    // A changed side block can create or break a one-block stair connection between dust.
    for (const auto& offset : DustNeighborOffsets) {
        enqueue({position.x + offset[0], position.y + 1, position.z + offset[2]});
        enqueue({position.x + offset[0], position.y - 1, position.z + offset[2]});
    }
}

std::size_t Redstone::advance(double deltaTime, const ChunkLoaded& chunkLoaded,
                              const NeighborUpdate& processNeighbor, std::size_t tickBudget,
                              std::size_t neighborBudget, const ScheduledUpdate& processScheduled) {
    if (!std::isfinite(deltaTime) || deltaTime < 0.0 || tickBudget == 0)
        return 0;

    // Saturate rather than overflowing if a caller supplies an extreme finite delta.
    const double maximum = std::numeric_limits<double>::max() / 4.0;
    accumulator = deltaTime > maximum - accumulator ? maximum : accumulator + deltaTime;

    std::size_t advanced = 0;
    while (accumulator >= TickDuration && advanced < tickBudget) {
        accumulator -= TickDuration;
        ++ticks;
        ++advanced;
        processTick(chunkLoaded, processNeighbor, processScheduled, neighborBudget);
    }
    return advanced;
}

void Redstone::processTick(const ChunkLoaded& chunkLoaded, const NeighborUpdate& processNeighbor,
                           const ScheduledUpdate& processScheduled, std::size_t neighborBudget) {
    // REDSTONE_PISTON: wake up pistons whose delay is over
    for (const auto& waiting : pistonDue) {
        if (waiting.second <= ticks)
            enqueue(waiting.first);
    }
    // REDSTONE_COMPARATOR: container contents are external to the world block array.
    // Recheck loaded comparators each redstone tick so inventory changes are observed.
    for (const BlockPosition& comparator : comparators) {
        const ChunkPosition chunk = chunkOf(comparator);
        if (!chunkLoaded || chunkLoaded(chunk.x, chunk.z))
            enqueue(comparator);
    }
    // TRIPWIRE: hooks look along their string again (a string may have been broken)
    if (!tripwireHooks.empty() && ticks % 10 == 0) {
        for (const BlockPosition& hook : tripwireHooks) {
            const ChunkPosition chunk = chunkOf(hook);
            if (!chunkLoaded || chunkLoaded(chunk.x, chunk.z))
                enqueue(hook);
        }
    }
    // REDSTONE_NOTE_DAYLIGHT: daylight sensors look at the sky again every 2 seconds (a roof may
    // have changed)
    if (!daylightSensors.empty() && ticks % 40 == 0) {
        for (const BlockPosition& sensor : daylightSensors)
            enqueue(sensor);
    }
    // REDSTONE_LOCK_BURNOUT: a burnt-out torch looks at its support again after it has cooled down
    for (auto burnt = burntTorches.begin(); burnt != burntTorches.end();) {
        if (burnt->second <= ticks) {
            enqueue(burnt->first);
            burnt = burntTorches.erase(burnt);
        } else {
            ++burnt;
        }
    }
    if (!torchToggles.empty() && ticks % 200 == 0) { // forget old switch counts
        for (auto entry = torchToggles.begin(); entry != torchToggles.end();) {
            if (entry->second.empty() || ticks - entry->second.back() > 60)
                entry = torchToggles.erase(entry);
            else
                ++entry;
        }
    }
    std::size_t scheduledWork = 0;
    std::vector<ScheduledBlock> remaining;
    remaining.reserve(scheduled.size());
    for (const ScheduledBlock& task : scheduled) {
        if (task.dueTick > ticks || scheduledWork >= neighborBudget || !processScheduled) {
            remaining.push_back(task);
            continue;
        }
        const ChunkPosition chunk = chunkOf(task.position);
        if (chunkLoaded && !chunkLoaded(chunk.x, chunk.z)) {
            remaining.push_back(task);
            continue;
        }
        ++scheduledWork;
        if (processScheduled && !processScheduled(task.position, task.expected, task.target))
            remaining.push_back(task);
    }
    scheduled.swap(remaining);

    const std::size_t count = std::min(neighborBudget - scheduledWork, queue.size());
    for (std::size_t processed = 0; processed < count; ++processed) {
        const BlockPosition position = queue.front();
        queue.pop_front();
        queued.erase(position);

        const ChunkPosition chunk = chunkOf(position);
        if (chunkLoaded && !chunkLoaded(chunk.x, chunk.z)) {
            auto& positions = deferred[chunk];
            if (positions.insert(position).second)
                ++deferredCount;
            continue;
        }
        if (processNeighbor)
            processNeighbor(position);
    }
}

void Redstone::scheduleBlockUpdate(const BlockPosition& position, std::uint64_t delayTicks,
                                   Block expected, Block target) {
    scheduled.erase(
        std::remove_if(scheduled.begin(), scheduled.end(),
                       [&](const ScheduledBlock& task) { return task.position == position; }),
        scheduled.end());
    ScheduledBlock task{position, ticks + std::max<std::uint64_t>(1, delayTicks),
                        nextScheduleSequence++, expected, target};
    const auto insertAt = std::upper_bound(
        scheduled.begin(), scheduled.end(), task,
        [](const ScheduledBlock& left, const ScheduledBlock& right) {
            return left.dueTick < right.dueTick ||
                   (left.dueTick == right.dueTick && left.sequence < right.sequence);
        });
    scheduled.insert(insertAt, task);
}

void Redstone::onChunkLoaded(int chunkX, int chunkZ, int chunkHeight,
                             const BoundaryCellRelevant& boundaryCellRelevant) {
    const ChunkPosition chunk{chunkX, chunkZ};
    const auto pending = deferred.find(chunk);
    if (pending != deferred.end()) {
        // Unordered-set iteration would make processing order unstable. Sort the small
        // deferred batch into world-coordinate order before appending it to the FIFO.
        std::vector<BlockPosition> positions(pending->second.begin(), pending->second.end());
        std::sort(positions.begin(), positions.end(),
                  [](const BlockPosition& a, const BlockPosition& b) {
                      if (a.x != b.x)
                          return a.x < b.x;
                      if (a.y != b.y)
                          return a.y < b.y;
                      return a.z < b.z;
                  });
        deferredCount -= positions.size();
        deferred.erase(pending);
        for (const BlockPosition& position : positions)
            enqueue(position);
    }

    const int minX = chunkX * ChunkSize;
    const int minZ = chunkZ * ChunkSize;
    // Scan only boundary cells that can participate in Redstone. This keeps chunk
    // integration cheap even though chunks are tall; relevant cells and their neighbors
    // are queued so existing circuits reconnect when either side of an edge loads.
    for (int y = 0; y < std::max(0, chunkHeight); ++y) {
        for (int offset = 0; offset < ChunkSize; ++offset) {
            const int worldZ = minZ + offset;
            const BlockPosition west{minX, y, worldZ};
            const BlockPosition east{minX + ChunkSize - 1, y, worldZ};
            const BlockPosition westOutside{minX - 1, y, worldZ};
            const BlockPosition eastOutside{minX + ChunkSize, y, worldZ};
            if (boundaryCellRelevant &&
                (boundaryCellRelevant(west) || boundaryCellRelevant(westOutside))) {
                enqueue(west);
                enqueue(westOutside);
                notifyNeighbors(west);
            }
            if (boundaryCellRelevant &&
                (boundaryCellRelevant(east) || boundaryCellRelevant(eastOutside))) {
                enqueue(east);
                enqueue(eastOutside);
                notifyNeighbors(east);
            }
        }
        for (int offset = 0; offset < ChunkSize; ++offset) {
            const int worldX = minX + offset;
            const BlockPosition north{worldX, y, minZ};
            const BlockPosition south{worldX, y, minZ + ChunkSize - 1};
            const BlockPosition northOutside{worldX, y, minZ - 1};
            const BlockPosition southOutside{worldX, y, minZ + ChunkSize};
            if (boundaryCellRelevant &&
                (boundaryCellRelevant(north) || boundaryCellRelevant(northOutside))) {
                enqueue(north);
                enqueue(northOutside);
                notifyNeighbors(north);
            }
            if (boundaryCellRelevant &&
                (boundaryCellRelevant(south) || boundaryCellRelevant(southOutside))) {
                enqueue(south);
                enqueue(southOutside);
                notifyNeighbors(south);
            }
        }
    }
}

// REDSTONE_NOTE_DAYLIGHT
void Redstone::setSunLevel(int level) {
    level = std::max(0, std::min(15, level));
    if (level == sunLevel)
        return;
    sunLevel = level;
    for (const BlockPosition& sensor : daylightSensors)
        enqueue(sensor);
}

void Redstone::registerDaylightSensor(const BlockPosition& position) {
    if (daylightSensors.insert(position).second)
        enqueue(position);
}

std::vector<PistonEvent> Redstone::takePistonEvents() { // REDSTONE_PISTON_SOUND
    std::vector<PistonEvent> events;
    events.swap(pistonEvents);
    return events;
}

std::vector<DispenseEvent> Redstone::takeDispenseEvents() { // REDSTONE_DISPENSER_FIRE
    std::vector<DispenseEvent> events;
    events.swap(dispenseEvents);
    return events;
}

std::vector<NoteEvent> Redstone::takeNoteEvents() {
    std::vector<NoteEvent> events;
    events.swap(noteEvents);
    return events;
}

// REDSTONE_OBSERVER_TARGET
void Redstone::registerWatcher(Block block, const BlockPosition& position) {
    if (isDaylightSensor(block))
        registerDaylightSensor(position);
    else if (isObserver(block))
        enqueue(position);
    else if (isTripwireHook(block)) {
        tripwireHooks.insert(position);
        enqueue(position);
    } // TRIPWIRE
    else if (isComparator(block)) {
        comparators.insert(position);
        enqueue(position);
    }
    // TRAPPED_CHEST: nobody has it open after a reload, so it must not keep powering
    else if (block == Block::TrappedChestOpen)
        scheduleBlockUpdate(position, 2, block, Block::TrappedChest);
}

bool Redstone::hasScheduled(const BlockPosition& position) const {
    return std::any_of(scheduled.begin(), scheduled.end(),
                       [&](const ScheduledBlock& task) { return task.position == position; });
}

bool Redstone::supportsRedstone(Block block) {
    return Chunk::occludesAmbientLight(block) && !isShapedPartial(block);
}

LeverMount Redstone::leverMountForSupportFace(int blockFace) {
    return supportFaceMount(blockFace);
}

int Redstone::signalStrength(Block block) {
    if (isRailBlock(block) && railKind(block) == RailKind::Detector && railPowered(block))
        return RedstoneSignalMax; // RAILS
    if (block == Block::RedstoneBlock)
        return RedstoneSignalMax;
    if (block == Block::TrappedChestOpen)
        return RedstoneSignalMax; // TRAPPED_CHEST
    if (isRedstoneLever(block) && leverPowered(block))
        return RedstoneSignalMax;
    if (isRepeater(block) && repeaterPowered(block))
        return RedstoneSignalMax;
    if (isRedstoneTorch(block) && redstoneTorchLit(block))
        return RedstoneSignalMax;
    if (isRedstoneButton(block) && buttonPressed(block))
        return RedstoneSignalMax;
    if (isRedstonePressurePlate(block))
        return pressurePlateStrength(block);
    if (isTripwireHook(block) && tripwireHookPowered(block))
        return RedstoneSignalMax; // TRIPWIRE
    if (isDaylightSensor(block))
        return daylightSensorPower(block); // REDSTONE_NOTE_DAYLIGHT
    if (isTargetBlock(block))
        return targetPower(block); // REDSTONE_OBSERVER_TARGET
    if (isComparator(block))
        return comparatorOutput(block); // REDSTONE_COMPARATOR
    return isRedstoneDust(block) ? dustStrength(block) : 0;
}

int Redstone::signalToward(Block block, const BlockPosition& source, const BlockPosition& target) {
    if (isRepeater(block)) {
        const BlockPosition output = repeaterFacing(block) == RepeaterFacing::North
                                         ? BlockPosition{source.x, source.y, source.z - 1}
                                     : repeaterFacing(block) == RepeaterFacing::East
                                         ? BlockPosition{source.x + 1, source.y, source.z}
                                     : repeaterFacing(block) == RepeaterFacing::South
                                         ? BlockPosition{source.x, source.y, source.z + 1}
                                         : BlockPosition{source.x - 1, source.y, source.z};
        return output == target ? signalStrength(block) : 0;
    }
    if (isComparator(block)) {
        const RepeaterFacing facing = comparatorFacing(block);
        const BlockPosition output =
            facing == RepeaterFacing::North   ? BlockPosition{source.x, source.y, source.z - 1}
            : facing == RepeaterFacing::East  ? BlockPosition{source.x + 1, source.y, source.z}
            : facing == RepeaterFacing::South ? BlockPosition{source.x, source.y, source.z + 1}
                                              : BlockPosition{source.x - 1, source.y, source.z};
        return output == target ? comparatorOutput(block) : 0;
    }
    if (isObserver(
            block)) { // REDSTONE_OBSERVER_TARGET: only the cell behind the observer gets the signal
        if (!observerPowered(block))
            return 0;
        int dx = 0, dy = 0, dz = 0;
        observerDirection(observerFacing(block), dx, dy, dz);
        return target == BlockPosition{source.x - dx, source.y - dy, source.z - dz}
                   ? RedstoneSignalMax
                   : 0;
    }
    if (isTripwireHook(block)) { // TRIPWIRE: everything except the wall it sits on
        if (!tripwireHookPowered(block))
            return 0;
        int dx = 0, dz = 0;
        tripwireDirection(tripwireHookFacing(block), dx, dz);
        return target == BlockPosition{source.x - dx, source.y, source.z - dz} ? 0
                                                                               : RedstoneSignalMax;
    }
    if (isRedstoneTorch(block)) {
        int sx = 0, sy = 0, sz = 0;
        const TorchMount mount = redstoneTorchMount(block);
        switch (mount) {
        case TorchMount::Floor:
            sy = -1;
            break;
        case TorchMount::WallNorth:
            sz = -1;
            break;
        case TorchMount::WallEast:
            sx = 1;
            break;
        case TorchMount::WallSouth:
            sz = 1;
            break;
        case TorchMount::WallWest:
            sx = -1;
            break;
        }
        if (target == BlockPosition{source.x + sx, source.y + sy, source.z + sz})
            return 0;
    }
    return signalStrength(block);
}

void Redstone::processNeighbor(const BlockPosition& position, const BlockReader& readBlock,
                               const BlockWriter& writeBlock,
                               const std::function<int(const BlockPosition&, Block)>& entityCount,
                               const ComparatorInput& comparatorInput) {
    if (!readBlock || !writeBlock)
        return;
    Block current = Block::Air;
    if (!readBlock(position, current))
        return;
    if (!isComparator(current))
        comparators.erase(position);
    else
        comparators.insert(position);
    if (!isTripwireHook(current))
        tripwireHooks.erase(position); // TRIPWIRE
    else
        tripwireHooks.insert(position);

    // REDSTONE_SOLID_POWER
    bool readFailed = false;
    const auto strongPower = [&](const BlockPosition& solid) -> int {
        constexpr int around[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, -1, 0},
                                      {0, 1, 0},  {0, 0, -1}, {0, 0, 1}};
        for (const auto& o : around) {
            const BlockPosition src{solid.x + o[0], solid.y + o[1], solid.z + o[2]};
            Block sb = Block::Air;
            if (!readBlock(src, sb)) {
                readFailed = true;
                return 0;
            }
            int sx = 0, sy = 0, sz = 0;
            if (isRedstoneLever(sb) && leverPowered(sb)) {
                leverSupportOffset(sb, sx, sy, sz);
                if (BlockPosition{src.x + sx, src.y + sy, src.z + sz} == solid)
                    return RedstoneSignalMax;
            } else if (isRedstoneButton(sb) && buttonPressed(sb)) {
                leverSupportOffset(leverBlock(buttonMount(sb), false), sx, sy, sz);
                if (BlockPosition{src.x + sx, src.y + sy, src.z + sz} == solid)
                    return RedstoneSignalMax;
            } else if (isRepeater(sb) && repeaterPowered(sb)) {
                if (signalToward(sb, src, solid) > 0)
                    return RedstoneSignalMax;
            } else if (isObserver(sb) && observerPowered(sb)) { // REDSTONE_OBSERVER_TARGET
                if (signalToward(sb, src, solid) > 0)
                    return RedstoneSignalMax;
            } else if (isRedstoneTorch(sb) && redstoneTorchLit(sb) && o[1] == -1) {
                return RedstoneSignalMax; // torch under the block
            } else if (isRedstonePressurePlate(sb) && pressurePlateStrength(sb) > 0 && o[1] == 1) {
                return RedstoneSignalMax; // plate on top of the block
            }
        }
        return 0;
    };
    const auto powerFrom = [&](const BlockPosition& neighborPosition, Block neighborBlock,
                               const BlockPosition& target) -> int {
        const int direct =
            signalToward(neighborBlock, neighborPosition, target); // e.g. a redstone block
        if (direct > 0)
            return direct;
        if (supportsRedstone(neighborBlock))
            return strongPower(neighborPosition);
        return 0;
    };
    // REDSTONE_WEAK_DOORS: dust on top of / pointing at a solid block powers it weakly
    PowerReader weakReader{readBlock};
    const auto weakSolid = [&](const BlockPosition& solid) -> int {
        const int weak = conductorPower(weakReader, solid).weak;
        if (!weakReader.ok)
            readFailed = true;
        return weak > 0 ? 1 : 0;
    };
    // like powerFrom, but a weakly powered block counts too (not used by dust)
    const auto powerFromAny = [&](const BlockPosition& neighborPosition, Block neighborBlock,
                                  const BlockPosition& target) -> int {
        const int strong = powerFrom(neighborPosition, neighborBlock, target);
        if (strong > 0)
            return strong;
        if (supportsRedstone(neighborBlock) && weakSolid(neighborPosition) > 0)
            return RedstoneSignalMax;
        return 0;
    };
    // RAILS: recompute the track layout after a neighboring block/rail changes.
    if (isRailBlock(current)) {
        Block support = Block::Air;
        if (!readBlock({position.x, position.y - 1, position.z}, support))
            return;
        if (!supportsRedstone(support)) {
            writeBlock(position, Block::Air);
            return;
        }
        const auto neighborRail = [&](int dx, int dz, int& rise) {
            Block candidate = Block::Air;
            if (readBlock({position.x + dx, position.y + 1, position.z + dz}, candidate) &&
                isRailBlock(candidate)) {
                rise = 1;
                return true;
            }
            if (readBlock({position.x + dx, position.y, position.z + dz}, candidate) &&
                isRailBlock(candidate)) {
                rise = 0;
                return true;
            }
            if (readBlock({position.x + dx, position.y - 1, position.z + dz}, candidate) &&
                isRailBlock(candidate)) {
                rise = -1;
                return true;
            }
            rise = 0;
            return false;
        };
        int riseN = 0, riseE = 0, riseS = 0, riseW = 0;
        const bool north = neighborRail(0, -1, riseN);
        const bool east = neighborRail(1, 0, riseE);
        const bool south = neighborRail(0, 1, riseS);
        const bool west = neighborRail(-1, 0, riseW);
        int shape = north || south ? 0 : 1;
        if (!(north || east || south || west))
            shape = railShape(current);
        if (railKind(current) == RailKind::Normal) {
            if (south && east && !north && !west)
                shape = 6;
            else if (south && west && !north && !east)
                shape = 7;
            else if (north && west && !south && !east)
                shape = 8;
            else if (north && east && !south && !west)
                shape = 9;
        }
        if (riseN > 0)
            shape = 4;
        else if (riseS > 0)
            shape = 5;
        else if (riseE > 0)
            shape = 2;
        else if (riseW > 0)
            shape = 3;
        const Block shaped = railBlock(railKind(current), shape, railPowered(current));
        if (shaped != current) {
            writeBlock(position, shaped);
            current = shaped;
        }
    }
    if (isRailBlock(current) && railKind(current) == RailKind::Detector) {
        const bool occupied = entityCount && entityCount(position, current) > 0;
        if (occupied != railPowered(current))
            writeBlock(position, railBlock(RailKind::Detector, railShape(current), occupied));
        return;
    }
    // RAILS: powered rails take a direct redstone signal from adjacent blocks.
    if (isRailBlock(current) &&
        (railKind(current) == RailKind::Powered || railKind(current) == RailKind::Activator)) {
        bool powered = false;
        std::vector<std::pair<BlockPosition, int>> frontier;
        std::unordered_set<BlockPosition, PositionHash> visited;
        visited.insert(position);
        for (const auto& offset : NeighborOffsets) {
            const BlockPosition neighborPosition{position.x + offset[0], position.y + offset[1],
                                                 position.z + offset[2]};
            Block neighbor = Block::Air;
            if (!readBlock(neighborPosition, neighbor))
                return;
            if (powerFromAny(neighborPosition, neighbor, position) > 0) {
                powered = true;
                break;
            }
            if (railKind(current) == RailKind::Powered && isRailBlock(neighbor) &&
                railKind(neighbor) == RailKind::Powered && railPowered(neighbor) &&
                visited.insert(neighborPosition).second)
                frontier.push_back({neighborPosition, 1});
        }
        for (std::size_t cursor = 0;
             railKind(current) == RailKind::Powered && !powered && cursor < frontier.size();
             ++cursor) {
            const auto node = frontier[cursor];
            for (const auto& offset : NeighborOffsets) {
                const BlockPosition next{node.first.x + offset[0], node.first.y + offset[1],
                                         node.first.z + offset[2]};
                Block block = Block::Air;
                if (!readBlock(next, block))
                    return;
                if (powerFromAny(next, block, node.first) > 0) {
                    powered = true;
                    break;
                }
                if (node.second < 8 && isRailBlock(block) && railKind(block) == RailKind::Powered &&
                    railPowered(block) && visited.insert(next).second)
                    frontier.push_back({next, node.second + 1});
            }
        }
        if (readFailed)
            return;
        if (powered != railPowered(current))
            writeBlock(position, railBlock(railKind(current), railShape(current), powered));
        return;
    }
    if (supportsRedstone(current)) {
        const int power = strongPower(position) + 16 * weakSolid(position);
        if (!readFailed) {
            const auto cached = solidPower.find(position);
            const int old = cached == solidPower.end() ? 0 : cached->second;
            if (power != old) {
                if (power == 0)
                    solidPower.erase(position);
                else
                    solidPower[position] = power;
                notifyNeighbors(position);
            }
        }
    }

    // REDSTONE_WEAK_DOORS: doors, trapdoors and fence gates open when they get power and
    // close when it goes away. poweredOpenables remembers (in memory only) which ones were
    // powered at the last check, so a player can still open / close them by hand.
    if (!isOpenable(current)) {
        if (!poweredOpenables.empty())
            poweredOpenables.erase(position);
    } else {
        const auto receivesPower = [&](const BlockPosition& cell) -> bool {
            for (const auto& o : NeighborOffsets) {
                const BlockPosition np{cell.x + o[0], cell.y + o[1], cell.z + o[2]};
                Block nb = Block::Air;
                if (!readBlock(np, nb)) {
                    readFailed = true;
                    return false;
                }
                if (powerFromAny(np, nb, cell) > 0)
                    return true;
            }
            return false;
        };
        if (isOakDoorBlock(current)) {
            const int lowerY = isOakDoorTop(current) ? position.y - 1 : position.y;
            const BlockPosition lowerPosition{position.x, lowerY, position.z};
            const BlockPosition upperPosition{position.x, lowerY + 1, position.z};
            Block lower = Block::Air;
            Block upper = Block::Air;
            if (!readBlock(lowerPosition, lower) || !readBlock(upperPosition, upper))
                return;
            if (!isOakDoorBlock(lower) || isOakDoorTop(lower) || !isOakDoorBlock(upper) ||
                !isOakDoorTop(upper) || oakDoorFacing(lower) != oakDoorFacing(upper) ||
                isOakDoorOpen(lower) != isOakDoorOpen(upper))
                return;
            const bool powered = receivesPower(lowerPosition) || receivesPower(upperPosition);
            if (readFailed)
                return;
            if (powered == (poweredOpenables.count(lowerPosition) > 0))
                return;
            if (isOakDoorOpen(lower) != powered) {
                const int type = woodDoorType(lower);
                const int facing = oakDoorFacing(lower);
                if (!writeBlock(lowerPosition, makeWoodDoorBlock(type, false, facing, powered)))
                    return;
                if (!writeBlock(upperPosition, makeWoodDoorBlock(type, true, facing, powered))) {
                    writeBlock(lowerPosition, lower);
                    return;
                }
            }
            if (powered)
                poweredOpenables.insert(lowerPosition);
            else
                poweredOpenables.erase(lowerPosition);
            return;
        }
        const bool powered = receivesPower(position);
        if (readFailed)
            return;
        if (powered == (poweredOpenables.count(position) > 0))
            return;
        const bool open =
            isOakTrapdoorBlock(current) ? isOakTrapdoorOpen(current) : isFenceGateOpen(current);
        if (open != powered) {
            const Block target = isOakTrapdoorBlock(current)
                                     ? makeWoodTrapdoorBlock(woodTrapdoorType(current),
                                                             oakTrapdoorFacing(current), powered)
                                     : makeFenceGateBlock(fenceGateWoodType(current),
                                                          fenceGateFacing(current), powered);
            if (!writeBlock(position, target))
                return;
        }
        if (powered)
            poweredOpenables.insert(position);
        else
            poweredOpenables.erase(position);
        return;
    }

    const auto recalculateTorch = [&](const BlockPosition& torchPosition, Block torch) {
        int sx = 0, sy = 0, sz = 0;
        switch (redstoneTorchMount(torch)) {
        case TorchMount::Floor:
            sy = -1;
            break;
        case TorchMount::WallNorth:
            sz = -1;
            break;
        case TorchMount::WallEast:
            sx = 1;
            break;
        case TorchMount::WallSouth:
            sz = 1;
            break;
        case TorchMount::WallWest:
            sx = -1;
            break;
        }
        Block support = Block::Air;
        if (!readBlock({torchPosition.x + sx, torchPosition.y + sy, torchPosition.z + sz}, support))
            return;
        if (!supportsRedstone(support)) {
            writeBlock(torchPosition, Block::Air);
            return;
        }
        bool supportPowered = false;
        constexpr int offsets[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, -1, 0},
                                       {0, 1, 0},  {0, 0, -1}, {0, 0, 1}};
        const BlockPosition supportPosition{torchPosition.x + sx, torchPosition.y + sy,
                                            torchPosition.z + sz};
        for (const auto& offset : offsets) {
            const BlockPosition source{supportPosition.x + offset[0], supportPosition.y + offset[1],
                                       supportPosition.z + offset[2]};
            Block sourceBlock = Block::Air;
            if (!readBlock(source, sourceBlock))
                return;
            if (signalToward(sourceBlock, source, supportPosition) > 0)
                supportPowered = true;
        }
        if (!supportPowered && weakSolid(supportPosition) > 0)
            supportPowered = true; // REDSTONE_WEAK_DOORS
        if (readFailed)
            return;
        const bool shouldLight = !supportPowered;
        const Block unlitTorch = redstoneTorchBlock(redstoneTorchMount(torch), false);
        if (burntTorches.count(torchPosition) !=
            0) { // REDSTONE_LOCK_BURNOUT: burnt out, stays dark while it cools down
            if (redstoneTorchLit(torch))
                scheduleBlockUpdate(torchPosition, 1, torch, unlitTorch);
            return;
        }
        if (shouldLight != redstoneTorchLit(torch)) {
            auto& toggles = torchToggles[torchPosition];
            while (!toggles.empty() && ticks - toggles.front() > 60)
                toggles.pop_front();
            if (toggles.size() >= 8) { // switching too fast: it burns out for 8 seconds
                toggles.clear();
                burntTorches[torchPosition] = ticks + 160;
                if (redstoneTorchLit(torch))
                    scheduleBlockUpdate(torchPosition, 1, torch, unlitTorch);
                return;
            }
            toggles.push_back(ticks);
            scheduleBlockUpdate(torchPosition, 1, torch,
                                redstoneTorchBlock(redstoneTorchMount(torch), shouldLight));
        }
    };

    int supportX = 0;
    int supportY = 0;
    int supportZ = 0;
    if (isRedstoneDust(current)) {
        Block currentSupport = Block::Air;
        BlockPosition supportPosition{position.x, position.y - 1, position.z};
        if (isWallDust(current)) {
            const DustMount mount = dustMount(current);
            supportPosition = {
                position.x + (mount == DustMount::East) - (mount == DustMount::West), position.y,
                position.z + (mount == DustMount::South) - (mount == DustMount::North)};
        }
        if (!readBlock(supportPosition, currentSupport))
            return;
        if (!supportsRedstone(currentSupport)) {
            writeBlock(position, Block::Air);
            return;
        }

        // Recompute the connected dust component from its non-dust power sources. This
        // avoids stale strength sustaining a closed loop after a source is removed.
        std::deque<BlockPosition> cells{position};
        std::unordered_set<BlockPosition, PositionHash> visited{position};
        std::unordered_map<BlockPosition, int, PositionHash> strengths;
        std::vector<BlockPosition> component;
        while (!cells.empty()) {
            const BlockPosition cell = cells.front();
            cells.pop_front();
            Block cellBlock = Block::Air;
            if (!readBlock(cell, cellBlock))
                return;
            if (!isRedstoneDust(cellBlock))
                continue;
            Block support = Block::Air;
            BlockPosition supportAt{cell.x, cell.y - 1, cell.z};
            if (isWallDust(cellBlock)) {
                const DustMount mount = dustMount(cellBlock);
                supportAt = {cell.x + (mount == DustMount::East) - (mount == DustMount::West),
                             cell.y,
                             cell.z + (mount == DustMount::South) - (mount == DustMount::North)};
            }
            if (!readBlock(supportAt, support))
                return;
            if (!supportsRedstone(support))
                continue;
            component.push_back(cell);
            std::vector<BlockPosition> neighbors;
            PowerReader neighborReader{readBlock};
            dustNeighbors(neighborReader, cell, neighbors);
            if (!neighborReader.ok)
                return;
            for (const BlockPosition& next : neighbors)
                if (visited.insert(next).second)
                    cells.push_back(next);
        }
        for (const BlockPosition& cell : component) {
            int strength = 0;
            for (const auto& offset : NeighborOffsets) {
                BlockPosition neighbor{cell.x + offset[0], cell.y + offset[1], cell.z + offset[2]};
                if (neighbor.y < 0 || neighbor.y >= Chunk::Height)
                    continue;
                Block neighborBlock = Block::Air;
                if (!readBlock(neighbor, neighborBlock))
                    return;
                if (!isRedstoneDust(neighborBlock))
                    strength = std::max(
                        strength, powerFrom(neighbor, neighborBlock, cell)); // REDSTONE_SOLID_POWER
            }
            { // the supporting block, when it is powered
                Block dust = Block::Air;
                if (!readBlock(cell, dust))
                    return;
                BlockPosition supportAt{cell.x, cell.y - 1, cell.z};
                if (isWallDust(dust)) {
                    const DustMount mount = dustMount(dust);
                    supportAt = {
                        cell.x + (mount == DustMount::East) - (mount == DustMount::West), cell.y,
                        cell.z + (mount == DustMount::South) - (mount == DustMount::North)};
                }
                Block under = Block::Air;
                if (!readBlock(supportAt, under))
                    return;
                if (supportsRedstone(under) && strongPower(supportAt) > 0)
                    strength = RedstoneSignalMax;
                // REDSTONE_OBSERVER_TARGET: an observer supporting the dust and pointing at it, or
                // a powered target
                if ((isObserver(under) && signalToward(under, supportAt, cell) > 0) ||
                    (isTargetBlock(under) && targetPower(under) > 0))
                    strength = RedstoneSignalMax;
            }
            if (readFailed)
                return;
            if (strength > 0)
                strengths[cell] = RedstoneSignalMax;
        }
        // Multi-source breadth-first relaxation, with one strength lost per dust cell.
        for (int strength = RedstoneSignalMax; strength > 1; --strength) {
            for (const BlockPosition& cell : component) {
                const auto found = strengths.find(cell);
                if (found == strengths.end() || found->second != strength)
                    continue;
                std::vector<BlockPosition> neighbors;
                PowerReader neighborReader{readBlock};
                dustNeighbors(neighborReader, cell, neighbors);
                if (!neighborReader.ok)
                    return;
                for (const BlockPosition& neighbor : neighbors)
                    strengths[neighbor] = std::max(strengths[neighbor], strength - 1);
            }
        }
        for (const BlockPosition& cell : component) {
            const auto found = strengths.find(cell);
            Block old = Block::Air;
            if (!readBlock(cell, old))
                return;
            const Block next = dustBlockLike(old, found == strengths.end() ? 0 : found->second);
            if (old != next)
                writeBlock(cell, next);
        }
        return;
    }

    if (isRedstoneLever(current)) {
        leverSupportOffset(current, supportX, supportY, supportZ);
        Block support = Block::Air;
        if (!readBlock({position.x + supportX, position.y + supportY, position.z + supportZ},
                       support))
            return;
        if (!supportsRedstone(support))
            writeBlock(position, Block::Air);
        return;
    }

    if (isRepeater(current)) {
        Block support = Block::Air;
        if (!readBlock({position.x, position.y - 1, position.z}, support))
            return;
        if (!supportsRedstone(support)) {
            writeBlock(position, Block::Air);
            return;
        }
        const RepeaterFacing facing = repeaterFacing(current);
        const int dx = facing == RepeaterFacing::East ? 1 : facing == RepeaterFacing::West ? -1 : 0;
        const int dz = facing == RepeaterFacing::South   ? 1
                       : facing == RepeaterFacing::North ? -1
                                                         : 0;
        const BlockPosition input{position.x - dx, position.y, position.z - dz};
        Block inputBlock = Block::Air;
        if (!readBlock(input, inputBlock))
            return;
        const bool powered = powerFromAny(input, inputBlock, position) > 0; // REDSTONE_SOLID_POWER
        if (readFailed)
            return;
        // REDSTONE_LOCK_BURNOUT: a powered repeater pointing into the side of this one locks it (it
        // keeps its output)
        const int sideStepX[2] = {dz, -dz};
        const int sideStepZ[2] = {dx, -dx};
        for (int side = 0; side < 2; ++side) {
            const BlockPosition sidePosition{position.x + sideStepX[side], position.y,
                                             position.z + sideStepZ[side]};
            Block sideBlock = Block::Air;
            if (!readBlock(sidePosition, sideBlock))
                return;
            if ((isRepeater(sideBlock) && repeaterPowered(sideBlock) &&
                 repeaterOutput(sideBlock, sidePosition) == position) ||
                (isComparator(sideBlock) && comparatorOutput(sideBlock) > 0 &&
                 signalToward(sideBlock, sidePosition, position) > 0))
                return;
        }
        if (powered != repeaterPowered(current)) {
            const Block target = repeaterBlock(facing, repeaterDelay(current), powered);
            scheduleBlockUpdate(position, static_cast<std::uint64_t>(repeaterDelay(current) * 2),
                                current, target);
        }
        return;
    }

    if (isComparator(current)) {
        Block support = Block::Air;
        if (!readBlock({position.x, position.y - 1, position.z}, support))
            return;
        if (!supportsRedstone(support)) {
            writeBlock(position, Block::Air);
            return;
        }
        const RepeaterFacing facing = comparatorFacing(current);
        int dx = facing == RepeaterFacing::East ? 1 : facing == RepeaterFacing::West ? -1 : 0;
        int dz = facing == RepeaterFacing::South ? 1 : facing == RepeaterFacing::North ? -1 : 0;
        const BlockPosition rear{position.x - dx, position.y, position.z - dz};
        const BlockPosition left{position.x - dz, position.y, position.z + dx};
        const BlockPosition right{position.x + dz, position.y, position.z - dx};
        Block rearBlock = Block::Air;
        Block leftBlock = Block::Air;
        Block rightBlock = Block::Air;
        if (!readBlock(rear, rearBlock) || !readBlock(left, leftBlock) ||
            !readBlock(right, rightBlock))
            return;
        int rearSignal = std::max(signalToward(rearBlock, rear, position),
                                  powerFromAny(rear, rearBlock, position));
        if (comparatorInput)
            rearSignal = std::max(rearSignal, comparatorInput(rear, rearBlock));
        if (supportsRedstone(rearBlock) && comparatorInput) {
            const BlockPosition containerPosition{rear.x - dx, rear.y, rear.z - dz};
            Block container = Block::Air;
            if (!readBlock(containerPosition, container))
                return;
            rearSignal = std::max(rearSignal, comparatorInput(containerPosition, container));
        }
        const int sideSignal = std::max(signalToward(leftBlock, left, position),
                                        signalToward(rightBlock, right, position));
        if (readFailed)
            return;
        rearSignal = std::clamp(rearSignal, 0, RedstoneSignalMax);
        const int output = comparatorMode(current) == ComparatorMode::Compare
                               ? (sideSignal <= rearSignal ? rearSignal : 0)
                               : std::max(0, rearSignal - sideSignal);
        const Block target = comparatorBlock(facing, comparatorMode(current), output);
        if (target != current && !hasScheduled(position))
            scheduleBlockUpdate(position, 2, current, target);
        return;
    }

    if (isRedstoneTorch(current)) {
        recalculateTorch(position, current);
        return;
    }

    // REDSTONE_NOTE_DAYLIGHT: daylight sensor
    if (!daylightSensors.empty() && !isDaylightSensor(current))
        daylightSensors.erase(position);
    if (isDaylightSensor(current)) {
        daylightSensors.insert(position);
        bool covered = false;
        for (int dy = 1; dy <= 48 && !covered; ++dy) {
            Block above = Block::Air;
            if (!readBlock({position.x, position.y + dy, position.z}, above))
                break;
            covered = Chunk::occludesAmbientLight(above);
        }
        const int sky = covered ? 0 : sunLevel;
        const bool inverted = daylightSensorInverted(current);
        const Block updated = daylightSensorBlock(inverted, inverted ? 15 - sky : sky);
        if (updated != current)
            writeBlock(position, updated);
        return;
    }

    // REDSTONE_NOTE_DAYLIGHT: note block - plays once when it gets a signal
    if (isNoteBlock(current)) {
        bool noteTriggered = false;
        for (const auto& o : NeighborOffsets) {
            const BlockPosition np{position.x + o[0], position.y + o[1], position.z + o[2]};
            Block nb = Block::Air;
            if (!readBlock(np, nb))
                return;
            if (powerFromAny(np, nb, position) > 0)
                noteTriggered = true;
        }
        if (readFailed)
            return;
        if (noteTriggered != noteBlockPowered(current)) {
            Block aboveNote = Block::Air; // REDSTONE_NOTE_AIR: a block on top mutes it
            const bool airAbove = readBlock({position.x, position.y + 1, position.z}, aboveNote) &&
                                  aboveNote == Block::Air;
            if (writeBlock(position, noteBlockBlock(noteBlockNote(current), noteTriggered)) &&
                noteTriggered && airAbove && noteEvents.size() < 256) {
                noteEvents.push_back({position, noteBlockNote(current)});
            }
        }
        return;
    }

    // REDSTONE_OBSERVER_TARGET: observer - a short pulse out of its back when the block in front of
    // it changes
    if (!observerSeen.empty() && !isObserver(current))
        observerSeen.erase(position);
    if (isObserver(current)) {
        const int observerFace = observerFacing(current);
        int odx = 0, ody = 0, odz = 0;
        observerDirection(observerFace, odx, ody, odz);
        Block watched = Block::Air;
        if (readBlock({position.x + odx, position.y + ody, position.z + odz}, watched)) {
            if (observerPowered(current)) {
                // the pulse ends by itself (after a reload the schedule is gone, so make a new one)
                if (!hasScheduled(position))
                    scheduleBlockUpdate(position, 2, current, observerBlock(observerFace, false));
            } else {
                const auto seen = observerSeen.find(position);
                if (seen == observerSeen.end()) {
                    observerSeen[position] = watched; // first look: only remember
                } else if (seen->second != watched) {
                    seen->second = watched;
                    const Block pulse = observerBlock(observerFace, true);
                    if (writeBlock(position, pulse))
                        scheduleBlockUpdate(position, 2, pulse, current);
                }
            }
        }
    }

    // REDSTONE_OBSERVER_TARGET: target block - a hit powers it for a while
    // (World::hitRedstoneTarget schedules the end; after a reload the schedule is gone, so a
    // powered target is given 8 more ticks)
    if (isTargetBlock(current) && targetPower(current) > 0 && !hasScheduled(position))
        scheduleBlockUpdate(position, 8, current, targetBlock(0));

    // REDSTONE_DISPENSER_FIRE: fires once when the signal arrives (rising edge), `triggered`
    // remembers it
    if (isDispenser(current)) {
        bool powered = false;
        for (const auto& o : TorchNeighborOffsetsForPiston) {
            const BlockPosition np{position.x + o[0], position.y + o[1], position.z + o[2]};
            Block nb = Block::Air;
            if (!readBlock(np, nb))
                return;
            if (powerFrom(np, nb, position) > 0)
                powered = true;
        }
        if (readFailed)
            return;
        const bool dropper = dispenserIsDropper(current);
        const bool crafter = isCrafter(current); // CRAFTER
        const int facing = dispenserFacing(current);
        const bool triggered = dispenserTriggered(current);
        if (powered && !triggered) {
            writeBlock(position, crafter ? crafterBlock(facing, true)
                                         : dispenserBlock(dropper, facing, true));
            if (dispenseEvents.size() < 256)
                dispenseEvents.push_back({position, facing, dropper, crafter});
        } else if (!powered && triggered) {
            writeBlock(position, crafter ? crafterBlock(facing, false)
                                         : dispenserBlock(dropper, facing, false));
        }
        return;
    }
    // REDSTONE_PISTON
    if (isPistonHead(current)) {
        int hx = 0, hy = 0, hz = 0;
        pistonDirection(pistonFacing(current), hx, hy, hz);
        Block baseBlock = Block::Air;
        if (!readBlock({position.x - hx, position.y - hy, position.z - hz}, baseBlock))
            return;
        if (!(isPiston(baseBlock) && pistonExtended(baseBlock) &&
              pistonFacing(baseBlock) == pistonFacing(current))) {
            writeBlock(position, Block::Air);
        }
        return;
    }
    if (isPiston(current)) {
        const int facing = pistonFacing(current);
        const bool sticky = pistonSticky(current);
        const bool extended = pistonExtended(current);
        int dx = 0, dy = 0, dz = 0;
        pistonDirection(facing, dx, dy, dz);
        const auto immovable = [](Block b) {
            return b == Block::Bedrock || b == Block::Obsidian || b == Block::NetherPortalX ||
                   b == Block::NetherPortalZ || b == Block::Chest || isFurnaceLikeBlock(b) ||
                   isBarrelBlock(b) || b == Block::BrewingStand || b == Block::Lectern ||
                   isBedBlock(b) || isOakDoorBlock(b) || isMetalDoorBlock(b) || isPistonHead(b) ||
                   (isPiston(b) && pistonExtended(b));
        };
        const auto replaceable = [](Block b) { // pushed into: destroyed
            return b == Block::Air || isPlantBlock(b) || isAnyWater(b) || isAnyLava(b) ||
                   isThinGroundCover(b) || isSignBlock(b);
        };
        // REDSTONE_PISTON_SLIME: slime blocks stick to everything around them
        // HONEY_BLOCK: honey sticks like slime; stickTogether() already keeps two different
        // sticky blocks (slime and honey) apart
        const auto isStickyBlock = [](Block b) {
            return b == Block::SlimeBlock || b == Block::HoneyBlock;
        };
        const auto stickTogether = [&](Block a, Block b) {
            return !(isStickyBlock(a) && isStickyBlock(b)) || a == b;
        };
        bool powered = false;
        for (const auto& o : TorchNeighborOffsetsForPiston) {
            if (o[0] == dx && o[1] == dy && o[2] == dz)
                continue; // the face the head comes out of
            const BlockPosition np{position.x + o[0], position.y + o[1], position.z + o[2]};
            Block nb = Block::Air;
            if (!readBlock(np, nb))
                return;
            if (powerFromAny(np, nb, position) > 0)
                powered = true;
        }
        if (readFailed)
            return;
        // REDSTONE_PISTON_PLACE: an extended piston must have its own head in front of it
        if (extended) {
            Block headCheck = Block::Air;
            if (!readBlock({position.x + dx, position.y + dy, position.z + dz}, headCheck))
                return;
            if (!(isPistonHead(headCheck) && pistonFacing(headCheck) == facing)) {
                writeBlock(position, pistonBlock(facing, sticky, false));
                pistonDue.erase(position);
                return;
            }
        }
        if (powered == extended) {
            pistonDue.erase(position);
        } else {
            const auto due = pistonDue.find(position);
            if (due == pistonDue.end()) {
                pistonDue[position] = ticks + 2;
            } else if (ticks >= due->second) {
                const BlockPosition front{position.x + dx, position.y + dy, position.z + dz};
                if (powered) {
                    // REDSTONE_PISTON_SLIME: collect the blocks to push: the line in front, plus
                    // whatever slime drags along (max 12)
                    std::vector<BlockPosition> moving;
                    std::unordered_set<BlockPosition, PositionHash> inMoving;
                    std::unordered_map<BlockPosition, Block, PositionHash> movingBlock;
                    std::function<int(const BlockPosition&)> addPush =
                        [&](const BlockPosition& cell) -> int {
                        if (inMoving.count(cell) != 0)
                            return 0;
                        Block b = Block::Air;
                        if (!readBlock(cell, b))
                            return 2;
                        if (b == Block::Air || replaceable(b))
                            return 0;
                        if (immovable(b) || cell == position || moving.size() >= 12)
                            return 1;
                        moving.push_back(cell);
                        inMoving.insert(cell);
                        movingBlock[cell] = b;
                        const BlockPosition ahead{cell.x + dx, cell.y + dy, cell.z + dz};
                        if (const int result = addPush(ahead))
                            return result;
                        if (isStickyBlock(b)) {
                            for (const auto& o : TorchNeighborOffsetsForPiston) {
                                const BlockPosition n{cell.x + o[0], cell.y + o[1], cell.z + o[2]};
                                if (n == position || n == ahead)
                                    continue;
                                Block nb = Block::Air;
                                if (!readBlock(n, nb))
                                    return 2;
                                if (nb == Block::Air || replaceable(nb) || !stickTogether(b, nb))
                                    continue;
                                if (const int result = addPush(n))
                                    return result;
                            }
                        }
                        return 0;
                    };
                    const int pushResult = addPush(front);
                    if (pushResult == 2)
                        return; // part of it is not loaded: try again later
                    if (pushResult == 0) {
                        std::sort(moving.begin(), moving.end(),
                                  [&](const BlockPosition& a, const BlockPosition& b) {
                                      return a.x * dx + a.y * dy + a.z * dz >
                                             b.x * dx + b.y * dy + b.z * dz;
                                  });
                        for (const BlockPosition& cell : moving)
                            writeBlock({cell.x + dx, cell.y + dy, cell.z + dz}, movingBlock[cell]);
                        for (const BlockPosition& cell : moving) {
                            if (inMoving.count({cell.x - dx, cell.y - dy, cell.z - dz}) == 0)
                                writeBlock(cell, Block::Air); // nobody moved into this cell
                        }
                        writeBlock(front, pistonHeadBlock(facing, sticky));
                        writeBlock(position, pistonBlock(facing, sticky, true));
                        pistonDue.erase(position);
                    } else {
                        due->second = ticks + 20; // blocked: try again in one second
                    }
                } else {
                    Block frontBlock = Block::Air;
                    if (!readBlock(front, frontBlock))
                        return;
                    if (isPistonHead(frontBlock) && pistonFacing(frontBlock) == facing) {
                        writeBlock(front, Block::Air);
                        if (sticky) {
                            // REDSTONE_PISTON_SLIME: pull the block in front, and what a slime
                            // block among them holds
                            const BlockPosition behind{front.x + dx, front.y + dy, front.z + dz};
                            Block start = Block::Air;
                            if (!readBlock(behind, start))
                                return;
                            std::vector<BlockPosition> pulling;
                            std::unordered_set<BlockPosition, PositionHash> inPulling;
                            std::unordered_map<BlockPosition, Block, PositionHash> pullBlock;
                            std::deque<BlockPosition> open;
                            bool pullOk = start != Block::Air && !replaceable(start);
                            if (pullOk) {
                                pulling.push_back(behind);
                                inPulling.insert(behind);
                                pullBlock[behind] = start;
                                open.push_back(behind);
                            }
                            while (pullOk && !open.empty()) {
                                const BlockPosition cell = open.front();
                                open.pop_front();
                                const Block b = pullBlock[cell];
                                if (immovable(b)) {
                                    pullOk = false;
                                    break;
                                }
                                if (!isStickyBlock(b))
                                    continue;
                                for (const auto& o : TorchNeighborOffsetsForPiston) {
                                    const BlockPosition n{cell.x + o[0], cell.y + o[1],
                                                          cell.z + o[2]};
                                    if (n == front || n == position || inPulling.count(n) != 0)
                                        continue;
                                    Block nb = Block::Air;
                                    if (!readBlock(n, nb))
                                        return;
                                    if (nb == Block::Air || replaceable(nb) ||
                                        !stickTogether(b, nb))
                                        continue;
                                    if (pulling.size() >= 12) {
                                        pullOk = false;
                                        break;
                                    }
                                    pulling.push_back(n);
                                    inPulling.insert(n);
                                    pullBlock[n] = nb;
                                    open.push_back(n);
                                }
                            }
                            for (std::size_t k = 0; pullOk && k < pulling.size();
                                 ++k) { // every block needs room
                                const BlockPosition dest{pulling[k].x - dx, pulling[k].y - dy,
                                                         pulling[k].z - dz};
                                if (dest == front || inPulling.count(dest) != 0)
                                    continue;
                                Block db = Block::Air;
                                if (!readBlock(dest, db))
                                    return;
                                if (!(db == Block::Air || replaceable(db)))
                                    pullOk = false;
                            }
                            if (pullOk) {
                                std::sort(pulling.begin(), pulling.end(),
                                          [&](const BlockPosition& a, const BlockPosition& b) {
                                              return a.x * dx + a.y * dy + a.z * dz <
                                                     b.x * dx + b.y * dy + b.z * dz;
                                          });
                                for (const BlockPosition& cell : pulling)
                                    writeBlock({cell.x - dx, cell.y - dy, cell.z - dz},
                                               pullBlock[cell]);
                                for (const BlockPosition& cell : pulling) {
                                    if (inPulling.count({cell.x + dx, cell.y + dy, cell.z + dz}) ==
                                        0)
                                        writeBlock(cell, Block::Air);
                                }
                            }
                        }
                    }
                    writeBlock(position, pistonBlock(facing, sticky, false));
                    if (pistonEvents.size() < 256)
                        pistonEvents.push_back(
                            {position, false, facing, 0}); // REDSTONE_PISTON_SOUND
                    pistonDue.erase(position);
                }
            }
        }
    }

    // A source adjacent to a torch's supporting block queues that support position,
    // rather than the torch two cells away. Recheck torches attached to this cell.
    constexpr int TorchNeighborOffsets[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, -1, 0},
                                                {0, 1, 0},  {0, 0, -1}, {0, 0, 1}};
    for (const auto& offset : TorchNeighborOffsets) {
        const BlockPosition torchPosition{position.x + offset[0], position.y + offset[1],
                                          position.z + offset[2]};
        Block torch = Block::Air;
        if (!readBlock(torchPosition, torch) || !isRedstoneTorch(torch))
            continue;
        int sx = 0, sy = 0, sz = 0;
        switch (redstoneTorchMount(torch)) {
        case TorchMount::Floor:
            sy = -1;
            break;
        case TorchMount::WallNorth:
            sz = -1;
            break;
        case TorchMount::WallEast:
            sx = 1;
            break;
        case TorchMount::WallSouth:
            sz = 1;
            break;
        case TorchMount::WallWest:
            sx = -1;
            break;
        }
        if (BlockPosition{torchPosition.x + sx, torchPosition.y + sy, torchPosition.z + sz} ==
            position)
            recalculateTorch(torchPosition, torch);
    }

    if (isRedstoneButton(current)) {
        leverSupportOffset(leverBlock(buttonMount(current), false), supportX, supportY, supportZ);
        Block support = Block::Air;
        if (!readBlock({position.x + supportX, position.y + supportY, position.z + supportZ},
                       support))
            return;
        if (!supportsRedstone(support))
            writeBlock(position, Block::Air);
        return;
    }

    // TRIPWIRE: a hook sits on the side of a block and looks along the string. Two hooks that face
    // each other with only strings between them (up to 40 blocks) are attached; while something
    // touches one of those strings both hooks are powered.
    if (isTripwireHook(current)) {
        const int facing = tripwireHookFacing(current);
        int dx = 0, dz = 0;
        tripwireDirection(facing, dx, dz);
        Block wall = Block::Air;
        if (!readBlock({position.x - dx, position.y, position.z - dz}, wall))
            return;
        if (!supportsRedstone(wall)) {
            writeBlock(position, Block::Air);
            return;
        }
        bool connected = false;
        bool touched = false;
        BlockPosition partner{};
        for (int step = 1; step <= 40; ++step) {
            const BlockPosition probe{position.x + dx * step, position.y, position.z + dz * step};
            Block between = Block::Air;
            if (!readBlock(probe, between))
                return;
            if (isTripwire(between) && tripwireAxis(between) == tripwireHookAxis(facing)) {
                if (tripwirePowered(between))
                    touched = true;
                continue;
            }
            if (isTripwireHook(between) && tripwireHookFacing(between) == (facing + 2) % 4) {
                connected = true;
                partner = probe;
            }
            break;
        }
        const Block target = tripwireHookBlock(facing, connected, connected && touched);
        if (target != current) {
            writeBlock(position, target);
            if (connected)
                enqueue(partner);
        }
        return;
    }
    if (isTripwire(current)) {
        const int axis = tripwireAxis(current);
        const int count = entityCount ? std::max(0, entityCount(position, current)) : 0;
        const Block target = tripwireBlock(axis, count > 0);
        if (target != current)
            writeBlock(position, target);
        // wake the hooks at both ends of this string (they decide whether they are attached /
        // powered)
        const int dx = axis == 0 ? 1 : 0;
        const int dz = axis == 0 ? 0 : 1;
        for (int side = -1; side <= 1; side += 2) {
            for (int step = 1; step <= 41; ++step) {
                const BlockPosition probe{position.x + dx * step * side, position.y,
                                          position.z + dz * step * side};
                Block between = Block::Air;
                if (!readBlock(probe, between))
                    break;
                if (isTripwire(between) && tripwireAxis(between) == axis)
                    continue;
                if (isTripwireHook(between))
                    enqueue(probe);
                break;
            }
        }
        return;
    }

    if (isRedstonePressurePlate(current)) {
        Block support = Block::Air;
        if (!readBlock({position.x, position.y - 1, position.z}, support))
            return;
        if (!supportsRedstone(support)) {
            writeBlock(position, Block::Air);
            return;
        }
        const int count = entityCount ? std::max(0, entityCount(position, current)) : 0;
        const PressurePlateVariant variant = pressurePlateVariant(current);
        int strength = 0;
        if (count > 0) {
            if (variant == PressurePlateVariant::LightWeighted)
                strength = std::min(15, count);
            else if (variant == PressurePlateVariant::HeavyWeighted)
                strength = std::min(15, (count + 9) / 10);
            else
                strength = 15;
        }
        const Block target = pressurePlateBlock(variant, strength);
        if (target != current)
            writeBlock(position, target);
        return;
    }

    if (isCopperBulb(current)) { // COPPER_BULB: every NEW signal switches the light
        constexpr int bulbSides[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, -1, 0},
                                         {0, 1, 0},  {0, 0, -1}, {0, 0, 1}};
        bool bulbPowered = false;
        bool bulbUnknown = false;
        for (const auto& side : bulbSides) {
            const BlockPosition neighbor{position.x + side[0], position.y + side[1],
                                         position.z + side[2]};
            Block neighborBlock = Block::Air;
            if (!readBlock(neighbor, neighborBlock)) {
                bulbUnknown = true;
                break;
            }
            if (powerFromAny(neighbor, neighborBlock, position) > 0) {
                bulbPowered = true;
                break;
            }
        }
        if (bulbUnknown)
            return;
        const bool wasPowered = copperBulbPowered(current);
        if (bulbPowered != wasPowered) {
            const bool lit =
                (bulbPowered && !wasPowered) ? !copperBulbLit(current) : copperBulbLit(current);
            writeBlock(position, copperBulbBlock(copperBulbOxidation(current), lit, bulbPowered));
        }
        return;
    }
    if (isRedstoneLamp(current)) {
        bool powered = false;
        constexpr int AllNeighborOffsets[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, -1, 0},
                                                  {0, 1, 0},  {0, 0, -1}, {0, 0, 1}};
        for (const auto& offset : AllNeighborOffsets) {
            Block neighbor = Block::Air;
            if (!readBlock({position.x + offset[0], position.y + offset[1], position.z + offset[2]},
                           neighbor))
                return;
            if (powerFromAny({position.x + offset[0],
                              position.y + offset[1], // REDSTONE_SOLID_POWER
                              position.z + offset[2]},
                             neighbor, position) > 0)
                powered = true;
        }
        if (readFailed)
            return;
        const Block next = powered ? Block::RedstoneLampLit : Block::RedstoneLamp;
        if (next != current)
            writeBlock(position, next);
    }
}

} // namespace redstone

// REDSTONE_PISTON_PUSH
