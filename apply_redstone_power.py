#!/usr/bin/env python3
"""REDSTONE_POWER: strong/weak power through solid blocks + doors/trapdoors/fence gates
that react to redstone. Patches src/redstone/Redstone.cpp and src/redstone/Redstone.hpp.
Run from the project root. Atomic (nothing is written unless every anchor matches),
idempotent, and keeps *.before_redstone_power backups."""
import os, sys

CPP = "src/redstone/Redstone.cpp"
HPP = "src/redstone/Redstone.hpp"
MARK = "REDSTONE_POWER"

HELPERS = r'''// REDSTONE_POWER: strong / weak power through solid blocks, and what the doors need.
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
        if (!read(position, block)) ok = false;
        return block;
    }
};

struct ConductorPower {
    int strong{0};
    int weak{0};
};

bool isRelayConductor(Block block) {
    return Redstone::supportsRedstone(block) && !isRedstoneComponent(block);
}

bool isDustJoinSource(Block block) {
    return isRedstoneLever(block) || isRedstoneButton(block) || isRedstonePressurePlate(block)
        || isRedstoneTorch(block) || block == Block::RedstoneBlock;
}

// Does the dust at `dust` connect toward (dx, dz)? Other dust, a repeater lying on that axis,
// or any power source (lever, torch, button, plate, redstone block).
bool dustJoins(PowerReader& power, const BlockPosition& dust, int dx, int dz) {
    const Block next = power.at({dust.x + dx, dust.y, dust.z + dz});
    if (isRedstoneDust(next) || isDustJoinSource(next)) return true;
    if (isRepeater(next)) {
        const RepeaterFacing facing = repeaterFacing(next);
        const bool alongX = facing == RepeaterFacing::East || facing == RepeaterFacing::West;
        return alongX == (dx != 0);
    }
    return false;
}

// Dust feeds the block under it, and the blocks it points at. Dust without any connection
// points in all four directions, dust with one connection is a straight line.
bool dustPointsAt(PowerReader& power, const BlockPosition& dust, const BlockPosition& target) {
    if (target.x == dust.x && target.z == dust.z && target.y == dust.y - 1) return true;
    if (target.y != dust.y) return false;
    const int dx = target.x - dust.x;
    const int dz = target.z - dust.z;
    if (std::abs(dx) + std::abs(dz) != 1) return false;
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
    if (joined == 0) return true;
    if (joined == 1) return (dx == joinedX && dz == joinedZ) || (dx == -joinedX && dz == -joinedZ);
    return dustJoins(power, dust, dx, dz);
}

// What a (non solid) neighbour block delivers toward `target`.
int outputToward(PowerReader& power, Block block, const BlockPosition& source,
                 const BlockPosition& target) {
    if (isRedstoneDust(block)) {
        return dustStrength(block) > 0 && dustPointsAt(power, source, target)
            ? dustStrength(block) : 0;
    }
    return Redstone::signalToward(block, source, target);
}

BlockPosition repeaterOutput(Block repeater, const BlockPosition& at) {
    switch (repeaterFacing(repeater)) {
    case RepeaterFacing::North: return {at.x, at.y, at.z - 1};
    case RepeaterFacing::East: return {at.x + 1, at.y, at.z};
    case RepeaterFacing::South: return {at.x, at.y, at.z + 1};
    case RepeaterFacing::West: return {at.x - 1, at.y, at.z};
    }
    return at;
}

ConductorPower conductorPower(PowerReader& power, const BlockPosition& cell) {
    ConductorPower result;
    for (const auto& offset : NeighborOffsets) {
        const BlockPosition at{cell.x + offset[0], cell.y + offset[1], cell.z + offset[2]};
        const Block block = power.at(at);
        if (!power.ok) return result;
        int sx = 0, sy = 0, sz = 0;
        if (isRedstoneLever(block) && leverPowered(block)) {
            leverSupportOffset(block, sx, sy, sz);
            if (BlockPosition{at.x + sx, at.y + sy, at.z + sz} == cell) result.strong = 15;
        } else if (isRedstoneButton(block) && buttonPressed(block)) {
            leverSupportOffset(leverBlock(buttonMount(block), false), sx, sy, sz);
            if (BlockPosition{at.x + sx, at.y + sy, at.z + sz} == cell) result.strong = 15;
        } else if (isRedstoneTorch(block) && redstoneTorchLit(block)) {
            if (offset[1] == -1) result.strong = 15;   // a torch under the block
        } else if (isRepeater(block) && repeaterPowered(block)) {
            if (repeaterOutput(block, at) == cell) result.strong = 15;
        } else if (isRedstonePressurePlate(block)) {
            if (offset[1] == 1)
                result.strong = std::max(result.strong, pressurePlateStrength(block));
        } else if (isRedstoneDust(block) && dustStrength(block) > 0) {
            if (offset[1] == 1
                || (offset[1] == 0 && dustPointsAt(power, at, cell)))
                result.weak = std::max(result.weak, dustStrength(block));
        }
    }
    return result;
}

// Power that `neighbor` delivers into `target`: sources directly, solid blocks through
// strong/weak power. Dust passes allowWeak = false because it ignores weakly powered blocks.
int powerFromNeighbor(PowerReader& power, const BlockPosition& neighbor,
                      const BlockPosition& target, bool allowWeak) {
    const Block block = power.at(neighbor);
    if (!power.ok) return 0;
    if (isRelayConductor(block)) {
        const ConductorPower cp = conductorPower(power, neighbor);
        return std::max(cp.strong, allowWeak ? cp.weak : 0);
    }
    return outputToward(power, block, neighbor, target);
}

int powerInto(PowerReader& power, const BlockPosition& target, bool allowWeak) {
    int best = 0;
    for (const auto& offset : NeighborOffsets) {
        best = std::max(best, powerFromNeighbor(power,
            {target.x + offset[0], target.y + offset[1], target.z + offset[2]},
            target, allowWeak));
    }
    return best;
}

// Power of a block that carries a torch: what sits directly on / next to it.
int blockOwnPower(PowerReader& power, const BlockPosition& cell) {
    const Block block = power.at(cell);
    if (!power.ok) return 0;
    if (isRelayConductor(block)) {
        const ConductorPower cp = conductorPower(power, cell);
        return std::max(cp.strong, cp.weak);
    }
    return powerInto(power, cell, true);
}

bool isOpenable(Block block) {
    return isOakDoorBlock(block) || isOakTrapdoorBlock(block) || isFenceGateBlock(block);
}

bool isRelayConsumer(Block block) {
    return isRedstoneDust(block) || isRedstoneLamp(block) || isRepeater(block)
        || isOpenable(block);
}

// Strong power that solid neighbours deliver into a dust cell.
int strongInto(PowerReader& power, const BlockPosition& cell) {
    int best = 0;
    for (const auto& offset : NeighborOffsets) {
        const BlockPosition at{cell.x + offset[0], cell.y + offset[1], cell.z + offset[2]};
        const Block block = power.at(at);
        if (!power.ok) return 0;
        if (isRelayConductor(block)) best = std::max(best, conductorPower(power, at).strong);
    }
    return best;
}

'''
OPEN_BLOCK = r'''    PowerReader power{readBlock};   // REDSTONE_POWER

    // REDSTONE_POWER: doors, trapdoors and fence gates open when they get power and close when
    // it goes away. poweredOpenables remembers which ones were powered (in memory only).
    if (!isOpenable(current)) {
        if (!poweredOpenables.empty()) poweredOpenables.erase(position);
    } else if (isOakDoorBlock(current)) {
        const int lowerY = isOakDoorTop(current) ? position.y - 1 : position.y;
        const BlockPosition lowerPosition{position.x, lowerY, position.z};
        const BlockPosition upperPosition{position.x, lowerY + 1, position.z};
        Block lower = Block::Air;
        Block upper = Block::Air;
        if (!readBlock(lowerPosition, lower) || !readBlock(upperPosition, upper)) return;
        if (!isOakDoorBlock(lower) || isOakDoorTop(lower) || !isOakDoorBlock(upper)
            || !isOakDoorTop(upper) || oakDoorFacing(lower) != oakDoorFacing(upper)
            || isOakDoorOpen(lower) != isOakDoorOpen(upper)) return;
        const bool powered = powerInto(power, lowerPosition, true) > 0
            || powerInto(power, upperPosition, true) > 0;
        if (!power.ok) return;
        if (powered == (poweredOpenables.count(lowerPosition) > 0)) return;
        if (isOakDoorOpen(lower) != powered) {
            const int type = woodDoorType(lower);
            const int facing = oakDoorFacing(lower);
            if (!writeBlock(lowerPosition, makeWoodDoorBlock(type, false, facing, powered))) return;
            if (!writeBlock(upperPosition, makeWoodDoorBlock(type, true, facing, powered))) {
                writeBlock(lowerPosition, lower);
                return;
            }
        }
        if (powered) poweredOpenables.insert(lowerPosition);
        else poweredOpenables.erase(lowerPosition);
        return;
    } else {
        const bool powered = powerInto(power, position, true) > 0;
        if (!power.ok) return;
        if (powered == (poweredOpenables.count(position) > 0)) return;
        const bool open = isOakTrapdoorBlock(current) ? isOakTrapdoorOpen(current)
                                                      : isFenceGateOpen(current);
        if (open != powered) {
            const Block target = isOakTrapdoorBlock(current)
                ? makeWoodTrapdoorBlock(woodTrapdoorType(current), oakTrapdoorFacing(current), powered)
                : makeFenceGateBlock(fenceGateWoodType(current), fenceGateFacing(current), powered);
            if (!writeBlock(position, target)) return;
        }
        if (powered) poweredOpenables.insert(position);
        else poweredOpenables.erase(position);
        return;
    }
'''

def read(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()

def main():
    problems, out = [], {}
    for p in (CPP, HPP):
        if not os.path.exists(p):
            problems.append(f"{p}: file not found (run from the project root)")
    if problems:
        print("Nothing was changed. Problems:"); [print(" -", x) for x in problems]; return 1
    cpp, hpp = read(CPP), read(HPP)
    if MARK in cpp and MARK in hpp:
        print("Already applied, nothing to do."); return 0
    crlf = "\r\n" in cpp
    if crlf:
        cpp = cpp.replace("\r\n", "\n"); hpp = hpp.replace("\r\n", "\n")

    def sub(text, name, old, new):
        n = text.count(old)
        if n != 1:
            problems.append(f"{name}: anchor found {n} times (expected 1)")
            return text
        return text.replace(old, new, 1)

    # ---- header ----
    hpp = sub(hpp, "hpp members",
        "    std::unordered_set<BlockPosition, PositionHash> queued;\n",
        "    std::unordered_set<BlockPosition, PositionHash> queued;\n"
        "    // REDSTONE_POWER: doors / trapdoors / gates that were powered at the last check.\n"
        "    // In memory only: it is empty again after the game restarts.\n"
        "    std::unordered_set<BlockPosition, PositionHash> poweredOpenables;\n")
    hpp = sub(hpp, "hpp isScheduled",
        "    void enqueue(const BlockPosition& position);\n",
        "    void enqueue(const BlockPosition& position);\n"
        "    bool isScheduled(const BlockPosition& position, Block target) const;   // REDSTONE_POWER\n")

    # ---- cpp ----
    cpp = sub(cpp, "include", "#include <array>\n", "#include <array>\n#include <cstdlib>\n")
    cpp = sub(cpp, "helpers", "std::size_t combineHash(std::size_t seed, std::size_t value) {",
              HELPERS + "std::size_t combineHash(std::size_t seed, std::size_t value) {")

    cpp = sub(cpp, "isScheduled def", "void Redstone::onChunkLoaded(int chunkX,",
        "bool Redstone::isScheduled(const BlockPosition& position, Block target) const {   // REDSTONE_POWER\n"
        "    for (const ScheduledBlock& task : scheduled)\n"
        "        if (task.position == position && task.target == target) return true;\n"
        "    return false;\n}\n\n"
        "void Redstone::onChunkLoaded(int chunkX,")

    cpp = sub(cpp, "open block", "    if (!readBlock(position, current)) return;\n\n    const auto recalculateTorch",
              "    if (!readBlock(position, current)) return;\n\n" + OPEN_BLOCK + "\n    const auto recalculateTorch")

    cpp = sub(cpp, "torch support",
"""        bool supportPowered = false;
        constexpr int offsets[6][3] = {{-1,0,0},{1,0,0},{0,-1,0},{0,1,0},{0,0,-1},{0,0,1}};
        const BlockPosition supportPosition{torchPosition.x + sx, torchPosition.y + sy,
                                            torchPosition.z + sz};
        for (const auto& offset : offsets) {
            const BlockPosition source{supportPosition.x + offset[0],
                                       supportPosition.y + offset[1],
                                       supportPosition.z + offset[2]};
            Block sourceBlock = Block::Air;
            if (!readBlock(source, sourceBlock)) return;
            if (signalToward(sourceBlock, source, supportPosition) > 0) supportPowered = true;
        }
        const bool shouldLight = !supportPowered;
        if (shouldLight != redstoneTorchLit(torch)) {
            scheduleBlockUpdate(torchPosition, 1, torch,
                redstoneTorchBlock(redstoneTorchMount(torch), shouldLight));
        }
""",
"""        const BlockPosition supportPosition{torchPosition.x + sx, torchPosition.y + sy,
                                            torchPosition.z + sz};
        const bool supportPowered = blockOwnPower(power, supportPosition) > 0;   // REDSTONE_POWER
        if (!power.ok) return;
        const bool shouldLight = !supportPowered;
        if (shouldLight != redstoneTorchLit(torch)) {
            const Block torchTarget = redstoneTorchBlock(redstoneTorchMount(torch), shouldLight);
            if (!isScheduled(torchPosition, torchTarget))
                scheduleBlockUpdate(torchPosition, 1, torch, torchTarget);
        }
""")

    cpp = sub(cpp, "dust sources",
"""                if (!isRedstoneDust(neighborBlock))
                    strength = std::max(strength, signalToward(neighborBlock, neighbor, cell));
            }
            if (strength > 0) strengths[cell] = RedstoneSignalMax;
""",
"""                if (!isRedstoneDust(neighborBlock))
                    strength = std::max(strength, outputToward(power, neighborBlock, neighbor, cell));
            }
            strength = std::max(strength, strongInto(power, cell));   // REDSTONE_POWER
            if (!power.ok) return;
            if (strength > 0) strengths[cell] = RedstoneSignalMax;
""")

    cpp = sub(cpp, "repeater",
"""        const bool powered = signalToward(inputBlock, input, position) > 0;
        if (powered != repeaterPowered(current)) {
            const Block target = repeaterBlock(facing, repeaterDelay(current), powered);
            scheduleBlockUpdate(position, static_cast<std::uint64_t>(repeaterDelay(current) * 2),
                               current, target);
        }
""",
"""        const bool powered = powerFromNeighbor(power, input, position, true) > 0;   // REDSTONE_POWER
        if (!power.ok) return;
        if (powered != repeaterPowered(current)) {
            const Block target = repeaterBlock(facing, repeaterDelay(current), powered);
            if (!isScheduled(position, target))
                scheduleBlockUpdate(position, static_cast<std::uint64_t>(repeaterDelay(current) * 2),
                                   current, target);
        }
""")

    cpp = sub(cpp, "lamp",
"""    if (isRedstoneLamp(current)) {
        bool powered = false;
        constexpr int AllNeighborOffsets[6][3] = {
            {-1,0,0},{1,0,0},{0,-1,0},{0,1,0},{0,0,-1},{0,0,1}
        };
        for (const auto& offset : AllNeighborOffsets) {
            Block neighbor = Block::Air;
            if (!readBlock({position.x + offset[0], position.y + offset[1],
                            position.z + offset[2]}, neighbor)) return;
            if (signalToward(neighbor, {position.x + offset[0], position.y + offset[1],
                                       position.z + offset[2]}, position) > 0) powered = true;
        }
        const Block next = powered ? Block::RedstoneLampLit : Block::RedstoneLamp;
        if (next != current) writeBlock(position, next);
    }
}
""",
"""    if (isRedstoneLamp(current)) {
        const bool powered = powerInto(power, position, true) > 0;   // REDSTONE_POWER
        if (!power.ok) return;
        const Block next = powered ? Block::RedstoneLampLit : Block::RedstoneLamp;
        if (next != current) writeBlock(position, next);
        return;
    }

    // REDSTONE_POWER: a solid block may have gained or lost power. Its power reaches the dust,
    // lamps, repeaters and doors around it, which are not neighbours of whatever changed.
    // Only these consumers are queued (never other solid blocks), so this cannot loop.
    if (isRelayConductor(current)) {
        for (const auto& offset : NeighborOffsets) {
            const BlockPosition next{position.x + offset[0], position.y + offset[1],
                                     position.z + offset[2]};
            Block neighbor = Block::Air;
            if (readBlock(next, neighbor) && isRelayConsumer(neighbor)) enqueue(next);
        }
    }
}
""")

    if problems:
        print("Nothing was changed. Problems:"); [print(" -", x) for x in problems]; return 1
    for p, t in ((CPP, cpp), (HPP, hpp)):
        bak = p + ".before_redstone_power"
        if not os.path.exists(bak):
            with open(bak, "w", encoding="utf-8", newline="") as f: f.write(read(p))
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(t.replace("\n", "\r\n") if crlf else t)
    print("Done: strong/weak power + redstone doors applied to", CPP, "and", HPP)
    return 0

if __name__ == "__main__":
    sys.exit(main())
