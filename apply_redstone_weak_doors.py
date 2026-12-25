#!/usr/bin/env python3
"""REDSTONE_WEAK_DOORS: (1) weak power: dust on top of / pointing at a solid block powers the
lamps, repeaters, pistons, torches and doors next to that block (never other dust);
(2) doors, trapdoors and fence gates react to redstone.
Builds on the REDSTONE_SOLID_POWER version of src/redstone/Redstone.cpp/.hpp.
Run from the project root. Atomic, idempotent, backups *.before_weak_doors."""
import os, sys

CPP, HPP, MARK = "src/redstone/Redstone.cpp", "src/redstone/Redstone.hpp", "REDSTONE_WEAK_DOORS"
HELPERS = r'''// REDSTONE_WEAK_DOORS: weak power (dust on / pointing at a solid block) and openable blocks.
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

bool isOpenable(Block block) {
    return isOakDoorBlock(block) || isOakTrapdoorBlock(block) || isFenceGateBlock(block);
}

'''
DOOR = r'''    // REDSTONE_WEAK_DOORS: doors, trapdoors and fence gates open when they get power and
    // close when it goes away. poweredOpenables remembers (in memory only) which ones were
    // powered at the last check, so a player can still open / close them by hand.
    if (!isOpenable(current)) {
        if (!poweredOpenables.empty()) poweredOpenables.erase(position);
    } else {
        const auto receivesPower = [&](const BlockPosition& cell) -> bool {
            for (const auto& o : NeighborOffsets) {
                const BlockPosition np{cell.x + o[0], cell.y + o[1], cell.z + o[2]};
                Block nb = Block::Air;
                if (!readBlock(np, nb)) { readFailed = true; return false; }
                if (powerFromAny(np, nb, cell) > 0) return true;
            }
            return false;
        };
        if (isOakDoorBlock(current)) {
            const int lowerY = isOakDoorTop(current) ? position.y - 1 : position.y;
            const BlockPosition lowerPosition{position.x, lowerY, position.z};
            const BlockPosition upperPosition{position.x, lowerY + 1, position.z};
            Block lower = Block::Air;
            Block upper = Block::Air;
            if (!readBlock(lowerPosition, lower) || !readBlock(upperPosition, upper)) return;
            if (!isOakDoorBlock(lower) || isOakDoorTop(lower) || !isOakDoorBlock(upper)
                || !isOakDoorTop(upper) || oakDoorFacing(lower) != oakDoorFacing(upper)
                || isOakDoorOpen(lower) != isOakDoorOpen(upper)) return;
            const bool powered = receivesPower(lowerPosition) || receivesPower(upperPosition);
            if (readFailed) return;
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
        }
        const bool powered = receivesPower(position);
        if (readFailed) return;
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

def read(p):
    with open(p, "r", encoding="utf-8", newline="") as f: return f.read()

def main():
    problems = [f"{p}: file not found (run from the project root)" for p in (CPP, HPP) if not os.path.exists(p)]
    if problems:
        print("Nothing was changed. Problems:"); [print(" -", x) for x in problems]; return 1
    cpp, hpp = read(CPP), read(HPP)
    if MARK in cpp and MARK in hpp:
        print("Already applied, nothing to do."); return 0
    crlf = "\r\n" in cpp
    cpp, hpp = cpp.replace("\r\n", "\n"), hpp.replace("\r\n", "\n")
    if "REDSTONE_SOLID_POWER" not in cpp:
        print("Nothing was changed. Problems:\n - Redstone.cpp has no REDSTONE_SOLID_POWER (apply the solid power script first)"); return 1

    def sub(text, name, old, new):
        n = text.count(old)
        if n != 1:
            problems.append(f"{name}: anchor found {n} times (expected 1)"); return text
        return text.replace(old, new, 1)

    hpp = sub(hpp, "hpp member",
        "    std::unordered_map<BlockPosition, int, PositionHash> solidPower;\n",
        "    std::unordered_map<BlockPosition, int, PositionHash> solidPower;\n"
        "    // REDSTONE_WEAK_DOORS: doors / trapdoors / gates that were powered at the last check\n"
        "    // (in memory only: empty again after the game restarts)\n"
        "    std::unordered_set<BlockPosition, PositionHash> poweredOpenables;\n")

    cpp = sub(cpp, "include", "#include <array>\n", "#include <array>\n#include <cstdlib>\n")
    cpp = sub(cpp, "helpers", "std::size_t combineHash(std::size_t seed, std::size_t value) {",
              HELPERS + "std::size_t combineHash(std::size_t seed, std::size_t value) {")

    cpp = sub(cpp, "solid cache",
"""        if (supportsRedstone(neighborBlock)) return strongPower(neighborPosition);
        return 0;
    };
    if (supportsRedstone(current)) {
        const int power = strongPower(position);
""",
"""        if (supportsRedstone(neighborBlock)) return strongPower(neighborPosition);
        return 0;
    };
    // REDSTONE_WEAK_DOORS: dust on top of / pointing at a solid block powers it weakly
    PowerReader weakReader{readBlock};
    const auto weakSolid = [&](const BlockPosition& solid) -> int {
        const int weak = conductorPower(weakReader, solid).weak;
        if (!weakReader.ok) readFailed = true;
        return weak > 0 ? 1 : 0;
    };
    // like powerFrom, but a weakly powered block counts too (not used by dust)
    const auto powerFromAny = [&](const BlockPosition& neighborPosition, Block neighborBlock,
                                  const BlockPosition& target) -> int {
        const int strong = powerFrom(neighborPosition, neighborBlock, target);
        if (strong > 0) return strong;
        if (supportsRedstone(neighborBlock) && weakSolid(neighborPosition) > 0)
            return RedstoneSignalMax;
        return 0;
    };
    if (supportsRedstone(current)) {
        const int power = strongPower(position) + 16 * weakSolid(position);
""")

    cpp = sub(cpp, "torch weak", "        const bool shouldLight = !supportPowered;\n",
"""        if (!supportPowered && weakSolid(supportPosition) > 0) supportPowered = true;   // REDSTONE_WEAK_DOORS
        if (readFailed) return;
        const bool shouldLight = !supportPowered;
""")

    cpp = sub(cpp, "doors", "    const auto recalculateTorch = [&]", DOOR + "    const auto recalculateTorch = [&]")

    cpp = sub(cpp, "repeater", "const bool powered = powerFrom(input, inputBlock, position) > 0;",
              "const bool powered = powerFromAny(input, inputBlock, position) > 0;")
    cpp = sub(cpp, "piston", "if (powerFrom(np, nb, position) > 0) powered = true;",
              "if (powerFromAny(np, nb, position) > 0) powered = true;")
    cpp = sub(cpp, "lamp", "            if (powerFrom({position.x + offset[0], position.y + offset[1],   // REDSTONE_SOLID_POWER",
              "            if (powerFromAny({position.x + offset[0], position.y + offset[1],   // REDSTONE_SOLID_POWER")

    if problems:
        print("Nothing was changed. Problems:"); [print(" -", x) for x in problems]; return 1
    for p, t in ((CPP, cpp), (HPP, hpp)):
        bak = p + ".before_weak_doors"
        if not os.path.exists(bak):
            with open(bak, "w", encoding="utf-8", newline="") as f: f.write(read(p))
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(t.replace("\n", "\r\n") if crlf else t)
    print("Done: weak power + redstone doors applied to", CPP, "and", HPP)
    return 0

if __name__ == "__main__":
    sys.exit(main())
