#include "redstone/Redstone.hpp"

#include <cassert>
#include <cmath>
#include <limits>
#include <utility>
#include <vector>

namespace {

using redstone::BlockPosition;

void tickTimingAndAccumulation() {
    redstone::Redstone engine;
    const auto loaded = [](int, int) { return true; };
    int processed = 0;

    assert(engine.advance(0.024, loaded, [&](const BlockPosition&) { ++processed; }) == 0);
    assert(engine.totalTicks() == 0);
    assert(engine.advance(0.026, loaded, [&](const BlockPosition&) { ++processed; }) == 1);
    assert(engine.totalTicks() == 1);

    // A delayed frame produces several fixed ticks, while the per-call cap keeps a
    // very long stall from monopolizing one rendered frame. The backlog is retained.
    assert(engine.advance(0.16, loaded, [&](const BlockPosition&) { ++processed; }, 2) == 2);
    assert(engine.totalTicks() == 3);
    assert(engine.accumulatedTime() >= redstone::Redstone::TickDuration);
    assert(engine.advance(0.0, loaded, [&](const BlockPosition&) { ++processed; }, 4) == 1);
    assert(engine.totalTicks() == 4);

    assert(engine.advance(-1.0, loaded, {}) == 0);
    assert(engine.advance(std::numeric_limits<double>::quiet_NaN(), loaded, {}) == 0);
    assert(engine.advance(std::numeric_limits<double>::infinity(), loaded, {}) == 0);
    assert(processed == 0);
}

void notificationGenerationAndDeduplication() {
    redstone::Redstone engine;
    const BlockPosition changed{4, 8, 12};
    engine.notifyBlockChanged(changed);
    engine.notifyBlockChanged(changed);
    assert(engine.queuedNeighborCount() == 6);

    std::vector<BlockPosition> visited;
    engine.advance(redstone::Redstone::TickDuration,
                   [](int, int) { return true; },
                   [&](const BlockPosition& position) { visited.push_back(position); });
    assert(visited.size() == 6);
    assert((visited[0] == BlockPosition{3, 8, 12}));
    assert((visited[1] == BlockPosition{5, 8, 12}));
    assert((visited[2] == BlockPosition{4, 7, 12}));
    assert((visited[3] == BlockPosition{4, 9, 12}));
    assert((visited[4] == BlockPosition{4, 8, 11}));
    assert((visited[5] == BlockPosition{4, 8, 13}));
    assert(engine.queuedNeighborCount() == 0);
}

void processingBudgetPreservesWork() {
    redstone::Redstone engine;
    engine.notifyNeighbors({0, 10, 0});
    int processed = 0;
    const auto loaded = [](int, int) { return true; };
    const auto callback = [&](const BlockPosition&) { ++processed; };

    engine.advance(redstone::Redstone::TickDuration, loaded, callback, 1, 2);
    assert(processed == 2);
    assert(engine.queuedNeighborCount() == 4);
    engine.advance(redstone::Redstone::TickDuration, loaded, callback, 1, 2);
    assert(processed == 4);
    assert(engine.queuedNeighborCount() == 2);
    engine.advance(redstone::Redstone::TickDuration, loaded, callback, 1, 2);
    assert(processed == 6);
    assert(engine.queuedNeighborCount() == 0);
}

void unloadedPositionsAreDeferredAndReconciled() {
    redstone::Redstone engine;
    engine.notifyNeighbors({0, 6, 0});
    int processed = 0;
    engine.advance(redstone::Redstone::TickDuration,
                   [](int, int) { return false; },
                   [&](const BlockPosition&) { ++processed; });
    assert(processed == 0);
    assert(engine.queuedNeighborCount() == 0);
    assert(engine.deferredNeighborCount() == 6);

    engine.onChunkLoaded(0, 0, 8, [](const BlockPosition&) { return true; });
    assert(engine.queuedNeighborCount() > 0);
    engine.advance(redstone::Redstone::TickDuration,
                   [](int, int) { return true; },
                   [&](const BlockPosition&) { ++processed; }, 1, 4096);
    assert(processed > 0);
    // The west neighbor (x=-1) and north neighbor (z=-1) belong to adjacent
    // negative-coordinate chunks; loading chunk (0,0) must preserve both.
    assert(engine.deferredNeighborCount() == 2);
}

void chunkBoundaryCoordinatesAndNegativeChunks() {
    redstone::Redstone engine;
    engine.notifyBlockChanged({15, 20, -1});
    std::vector<BlockPosition> visited;
    engine.advance(redstone::Redstone::TickDuration,
                   [](int, int) { return true; },
                   [&](const BlockPosition& position) { visited.push_back(position); });
    assert(visited.size() == 6);
    // x=16 crosses into chunk 1; z=-2 stays in chunk -1 (floor division).
    assert((visited[1] == BlockPosition{16, 20, -1}));
    assert((visited[4] == BlockPosition{15, 20, -2}));

    redstone::Redstone boundary;
    boundary.onChunkLoaded(1, -1, 1, [](const BlockPosition&) { return true; });
    bool sawLoadedEdge = false;
    bool sawNeighboringChunk = false;
    boundary.advance(redstone::Redstone::TickDuration,
                     [](int, int) { return true; },
                     [&](const BlockPosition& position) {
                         if (position.x == 16 && position.z == -16) sawLoadedEdge = true;
                         if (position.x == 15 && position.z == -16) sawNeighboringChunk = true;
                     }, 1, 4096);
    assert(sawLoadedEdge);
    assert(sawNeighboringChunk);
}

void redstoneStatesAndSignalPropagation() {
    using namespace redstone;
    assert(Redstone::signalStrength(Block::RedstoneBlock) == 15);
    const Block lever = leverBlock(LeverMount::FloorX, false);
    assert(Redstone::signalStrength(lever) == 0);
    const Block onLever = toggleLever(lever);
    assert(leverPowered(onLever) && Redstone::signalStrength(onLever) == 15);
    assert(leverMount(onLever) == LeverMount::FloorX);
    assert(Redstone::leverMountForSupportFace(2) == LeverMount::FloorX);
    assert(Redstone::leverMountForSupportFace(3) == LeverMount::CeilingX);
    assert(Redstone::leverMountForSupportFace(4) == LeverMount::WallSouth);
    assert(Redstone::leverMountForSupportFace(5) == LeverMount::WallNorth);
    assert(Redstone::leverMountForSupportFace(0) == LeverMount::WallEast);
    assert(Redstone::leverMountForSupportFace(1) == LeverMount::WallWest);

    Redstone engine;
    std::vector<std::pair<BlockPosition, Block>> world;
    const auto put = [&](BlockPosition position, Block block) {
        for (auto& cell : world) {
            if (cell.first == position) { cell.second = block; return; }
        }
        world.emplace_back(position, block);
    };
    const auto read = [&](const BlockPosition& position, Block& block) {
        block = Block::Air;
        for (const auto& cell : world) if (cell.first == position) block = cell.second;
        return true; // this fixture models a fully loaded test region
    };
    const auto write = [&](const BlockPosition& position, Block block) {
        put(position, block);
        return true;
    };
    put({-1, 0, 0}, Block::RedstoneBlock);
    put({4, 0, 0}, Block::RedstoneLamp);
    for (int x = 0; x < 4; ++x) {
        put({x, -1, 0}, Block::Stone);
        put({x, 0, 0}, dustBlock(0));
    }
    put({1, -1, 1}, Block::Stone);
    put({1, 0, 1}, dustBlock(0)); // a branch off the powered line
    engine.processNeighbor({0, 0, 0}, read, write);
    for (int x = 0; x < 4; ++x) engine.processNeighbor({x, 0, 0}, read, write);
    Block signal = Block::Air;
    assert(read({0, 0, 0}, signal) && dustStrength(signal) == 15);
    assert(read({1, 0, 0}, signal) && dustStrength(signal) == 14);
    assert(read({2, 0, 0}, signal) && dustStrength(signal) == 13);
    assert(read({1, 0, 1}, signal) && dustStrength(signal) == 13);
    engine.processNeighbor({4, 0, 0}, read, write);
    assert(read({4, 0, 0}, signal) && signal == Block::RedstoneLampLit);
    put({-1, 0, 0}, Block::Air);
    engine.processNeighbor({0, 0, 0}, read, write);
    assert(read({0, 0, 0}, signal) && dustStrength(signal) == 0);
    engine.processNeighbor({4, 0, 0}, read, write);
    assert(read({4, 0, 0}, signal) && signal == Block::RedstoneLamp);
    put({3, -1, 0}, Block::Air);
    engine.processNeighbor({3, 0, 0}, read, write);
    assert(read({3, 0, 0}, signal) && signal == Block::Air);

    bool wroteUnavailable = false;
    engine.processNeighbor({0, 0, 0},
        [](const BlockPosition&, Block&) { return false; },
        [&](const BlockPosition&, Block) { wroteUnavailable = true; return true; });
    assert(!wroteUnavailable);
    assert(Redstone::supportsRedstone(Block::Stone));
    assert(!Redstone::supportsRedstone(Block::Air));
}

void repeaterTorchButtonsAndPressurePlateStates() {
    using namespace redstone;
    const BlockPosition source{4, 2, 7};
    const Block repeater = repeaterBlock(RepeaterFacing::East, 3, true);
    assert(Redstone::signalStrength(repeater) == 15);
    assert(Redstone::signalToward(repeater, source, {5, 2, 7}) == 15);
    assert(Redstone::signalToward(repeater, source, {3, 2, 7}) == 0);
    assert(repeaterDelay(cycleRepeaterDelay(repeater)) == 4);
    assert(repeaterDelay(cycleRepeaterDelay(repeaterBlock(RepeaterFacing::North, 4, false))) == 1);

    const Block oakButton = redstoneButtonBlock(ButtonVariant::Oak, LeverMount::WallNorth, false);
    const Block pressedOakButton = redstoneButtonBlock(ButtonVariant::Oak, LeverMount::WallNorth, true);
    const Block stoneButton = redstoneButtonBlock(ButtonVariant::Stone, LeverMount::FloorX, true);
    assert(isRedstoneWoodButton(buttonVariant(oakButton)));
    assert(!isRedstoneWoodButton(buttonVariant(stoneButton)));
    assert(Redstone::signalStrength(pressedOakButton) == 15);
    assert(buttonMount(pressedOakButton) == LeverMount::WallNorth);

    Redstone engine;
    Block stored = redstoneTorchBlock(TorchMount::Floor, true);
    engine.scheduleBlockUpdate(source, 2, stored, redstoneTorchBlock(TorchMount::Floor, false));
    std::vector<std::pair<BlockPosition, Block>> applied;
    const auto loaded = [](int, int) { return true; };
    const auto apply = [&](const BlockPosition& p, Block expected, Block target) {
        if (!(p == source) || stored != expected) return false;
        stored = target;
        applied.emplace_back(p, target);
        return true;
    };
    const auto noNeighbor = [](const BlockPosition&) {};
    engine.advance(Redstone::TickDuration, loaded, noNeighbor, 4, 16, apply);
    assert(applied.empty());
    engine.advance(Redstone::TickDuration, loaded, noNeighbor, 4, 16, apply);
    assert(applied.size() == 1 && !redstoneTorchLit(stored));

    // A later pending transition is cancelled by a changed expected block state.
    engine.scheduleBlockUpdate(source, 1, stored, redstoneTorchBlock(TorchMount::Floor, true));
    stored = Block::Stone;
    engine.advance(Redstone::TickDuration, loaded, noNeighbor, 4, 16, apply);
    assert(applied.size() == 1);

    assert(pressurePlateStrength(pressurePlateBlock(PressurePlateVariant::Oak, 15)) == 15);
    assert(pressurePlateStrength(pressurePlateBlock(PressurePlateVariant::LightWeighted, 3)) == 3);
    assert(pressurePlateStrength(pressurePlateBlock(PressurePlateVariant::HeavyWeighted, 2)) == 2);
    assert(isRedstonePlaceableItem(redstoneButtonBlock(ButtonVariant::Cherry,
                                                       LeverMount::FloorX, false)));
    assert(isRedstonePlaceableItem(pressurePlateBlock(PressurePlateVariant::HeavyWeighted, 0)));
}

} // namespace

int main() {
    tickTimingAndAccumulation();
    notificationGenerationAndDeduplication();
    processingBudgetPreservesWork();
    unloadedPositionsAreDeferredAndReconciled();
    chunkBoundaryCoordinatesAndNegativeChunks();
    redstoneStatesAndSignalPropagation();
    repeaterTorchButtonsAndPressurePlateStates();
    return 0;
}
