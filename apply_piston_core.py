#!/usr/bin/env python3
"""REDSTONE_PISTON (part 1 of 3): piston + sticky piston blocks and their logic. No rendering/placement yet.
 * src/Chunk.hpp: appends PistonState0..+23 (facing x sticky x extended) and PistonHeadState0..+11 (facing x sticky)
   at the END of the Block enum and moves BlockCount to the last one (saved block ids stay valid).
 * redstone/BlockStates.hpp: helpers isPiston / isPistonHead / pistonBlock / pistonHeadBlock / pistonFacing ...
 * redstone/Redstone.hpp/.cpp: a piston that gets power waits 2 redstone ticks (0.1 s), then pushes up to 12 blocks
   (not obsidian/bedrock/portals/chests/furnaces/barrels/beds/doors/extended pistons; plants, fluids, signs,
   snow layers are destroyed). Without power it retracts; a sticky piston pulls the block in front of it.
   Blocked pistons retry once per second. A head without its piston disappears.
Facing: 0 down, 1 up, 2 north(-z), 3 south(+z), 4 west(-x), 5 east(+x).
Needs apply_redstone_solid_power.py applied first. Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_PISTON). Backups: *.before_redstone_piston"""
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name, folder=None):
    root = Path.cwd()
    hits = [h for h in root.rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and (folder is None or h.parent.name.lower() == folder)]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


def t_chunk(t):
    t = rep(t, "    RedstonePressurePlateStateLast = RedstonePressurePlateState0 + 255\n};",
            "    RedstonePressurePlateStateLast = RedstonePressurePlateState0 + 255,\n"
            f"    // {MARK}: facing(6) x sticky(2) x extended(2) = 24 states, then the heads: facing(6) x sticky(2) = 12\n"
            "    PistonState0,\n    PistonStateLast = PistonState0 + 23,\n"
            "    PistonHeadState0,\n    PistonHeadStateLast = PistonHeadState0 + 11\n};", "Chunk.hpp enum")
    t = rep(t, "static_cast<std::size_t>(Block::RedstonePressurePlateStateLast) + 1;",
            f"static_cast<std::size_t>(Block::PistonHeadStateLast) + 1;   // {MARK}",
            "Chunk.hpp BlockCount")
    return t


HELPERS = f'''
// {MARK}: pistons. facing: 0 down, 1 up, 2 north (-z), 3 south (+z), 4 west (-x), 5 east (+x).
inline bool isPiston(Block block) {{
    return block >= Block::PistonState0 && block <= Block::PistonStateLast;
}}
inline bool isPistonHead(Block block) {{
    return block >= Block::PistonHeadState0 && block <= Block::PistonHeadStateLast;
}}
inline Block pistonBlock(int facing, bool sticky, bool extended) {{
    return static_cast<Block>(static_cast<int>(Block::PistonState0)
        + ((facing % 6) * 2 + (sticky ? 1 : 0)) * 2 + (extended ? 1 : 0));
}}
inline Block pistonHeadBlock(int facing, bool sticky) {{
    return static_cast<Block>(static_cast<int>(Block::PistonHeadState0)
        + (facing % 6) * 2 + (sticky ? 1 : 0));
}}
inline int pistonFacing(Block block) {{
    if (isPiston(block)) return (static_cast<int>(block) - static_cast<int>(Block::PistonState0)) / 4;
    if (isPistonHead(block)) return (static_cast<int>(block) - static_cast<int>(Block::PistonHeadState0)) / 2;
    return 0;
}}
inline bool pistonSticky(Block block) {{
    if (isPiston(block)) return ((static_cast<int>(block) - static_cast<int>(Block::PistonState0)) / 2) % 2 != 0;
    if (isPistonHead(block)) return (static_cast<int>(block) - static_cast<int>(Block::PistonHeadState0)) % 2 != 0;
    return false;
}}
inline bool pistonExtended(Block block) {{
    return isPiston(block) && ((static_cast<int>(block) - static_cast<int>(Block::PistonState0)) & 1) != 0;
}}
inline void pistonDirection(int facing, int& dx, int& dy, int& dz) {{
    static constexpr int table[6][3] = {{{{0, -1, 0}}, {{0, 1, 0}}, {{0, 0, -1}}, {{0, 0, 1}}, {{-1, 0, 0}}, {{1, 0, 0}}}};
    const int index = facing < 0 ? 0 : facing > 5 ? 5 : facing;
    dx = table[index][0];
    dy = table[index][1];
    dz = table[index][2];
}}
'''


def t_states(t):
    return rep(t, "inline bool isRedstonePlaceableItem(Block block) {", HELPERS.lstrip("\n") + "\ninline bool isRedstonePlaceableItem(Block block) {",
               "BlockStates.hpp anchor")


def t_hpp(t):
    return rep(t, "    std::size_t deferredCount{0};\n",
               "    std::size_t deferredCount{0};\n"
               f"    // {MARK}: pistons waiting for their 2-tick delay (or their next retry)\n"
               "    std::unordered_map<BlockPosition, std::uint64_t, PositionHash> pistonDue;\n", "Redstone.hpp member")


PISTON = f'''    // {MARK}
    if (isPistonHead(current)) {{
        int hx = 0, hy = 0, hz = 0;
        pistonDirection(pistonFacing(current), hx, hy, hz);
        Block baseBlock = Block::Air;
        if (!readBlock({{position.x - hx, position.y - hy, position.z - hz}}, baseBlock)) return;
        if (!(isPiston(baseBlock) && pistonExtended(baseBlock)
              && pistonFacing(baseBlock) == pistonFacing(current))) {{
            writeBlock(position, Block::Air);
        }}
        return;
    }}
    if (isPiston(current)) {{
        const int facing = pistonFacing(current);
        const bool sticky = pistonSticky(current);
        const bool extended = pistonExtended(current);
        int dx = 0, dy = 0, dz = 0;
        pistonDirection(facing, dx, dy, dz);
        const auto immovable = [](Block b) {{
            return b == Block::Bedrock || b == Block::Obsidian || b == Block::NetherPortalX
                || b == Block::NetherPortalZ || b == Block::Chest || isFurnaceLikeBlock(b)
                || isBarrelBlock(b) || b == Block::BrewingStand || b == Block::Lectern
                || isBedBlock(b) || isOakDoorBlock(b) || isMetalDoorBlock(b)
                || isPistonHead(b) || (isPiston(b) && pistonExtended(b));
        }};
        const auto replaceable = [](Block b) {{   // pushed into: destroyed
            return b == Block::Air || isPlantBlock(b) || isAnyWater(b) || isAnyLava(b)
                || isThinGroundCover(b) || isSignBlock(b);
        }};
        bool powered = false;
        for (const auto& o : TorchNeighborOffsetsForPiston) {{
            if (o[0] == dx && o[1] == dy && o[2] == dz) continue;   // the face the head comes out of
            const BlockPosition np{{position.x + o[0], position.y + o[1], position.z + o[2]}};
            Block nb = Block::Air;
            if (!readBlock(np, nb)) return;
            if (powerFrom(np, nb, position) > 0) powered = true;
        }}
        if (readFailed) return;
        if (powered == extended) {{
            pistonDue.erase(position);
        }} else {{
            const auto due = pistonDue.find(position);
            if (due == pistonDue.end()) {{
                pistonDue[position] = ticks + 2;
            }} else if (ticks >= due->second) {{
                const BlockPosition front{{position.x + dx, position.y + dy, position.z + dz}};
                if (powered) {{
                    // collect the line of blocks to push (at most 12)
                    std::vector<Block> line;
                    bool possible = true;
                    BlockPosition cell = front;
                    for (int i = 0; i <= 12 && possible; ++i) {{
                        Block b = Block::Air;
                        if (!readBlock(cell, b) || immovable(b)) {{ possible = false; break; }}
                        if (replaceable(b)) break;
                        if (i == 12) {{ possible = false; break; }}
                        line.push_back(b);
                        cell = {{cell.x + dx, cell.y + dy, cell.z + dz}};
                    }}
                    if (possible) {{
                        for (std::size_t k = line.size(); k-- > 0;) {{
                            writeBlock({{front.x + dx * static_cast<int>(k + 1),
                                        front.y + dy * static_cast<int>(k + 1),
                                        front.z + dz * static_cast<int>(k + 1)}}, line[k]);
                        }}
                        writeBlock(front, pistonHeadBlock(facing, sticky));
                        writeBlock(position, pistonBlock(facing, sticky, true));
                        pistonDue.erase(position);
                    }} else {{
                        due->second = ticks + 20;   // blocked: try again in one second
                    }}
                }} else {{
                    Block frontBlock = Block::Air;
                    if (!readBlock(front, frontBlock)) return;
                    if (isPistonHead(frontBlock) && pistonFacing(frontBlock) == facing) {{
                        writeBlock(front, Block::Air);
                        if (sticky) {{
                            const BlockPosition behind{{front.x + dx, front.y + dy, front.z + dz}};
                            Block pulled = Block::Air;
                            if (readBlock(behind, pulled) && pulled != Block::Air
                                && !immovable(pulled) && !replaceable(pulled)) {{
                                writeBlock(front, pulled);
                                writeBlock(behind, Block::Air);
                            }}
                        }}
                    }}
                    writeBlock(position, pistonBlock(facing, sticky, false));
                    pistonDue.erase(position);
                }}
            }}
        }}
    }}

'''


def t_cpp(t):
    if "REDSTONE_SOLID_POWER" not in t:
        raise ValueError("apply_redstone_solid_power.py must be applied first")
    # fix for apply_redstone_solid_power.py: a solid source (redstone block) must still power its neighbours
    t = rep(t, "        if (supportsRedstone(neighborBlock)) return strongPower(neighborPosition);\n"
               "        return signalToward(neighborBlock, neighborPosition, target);\n",
            "        const int direct = signalToward(neighborBlock, neighborPosition, target);   // e.g. a redstone block\n"
            "        if (direct > 0) return direct;\n"
            "        if (supportsRedstone(neighborBlock)) return strongPower(neighborPosition);\n"
            "        return 0;\n", "cpp powerFrom fix") if "const int direct = signalToward" not in t else t
    t = rep(t, "constexpr int DustNeighborOffsets[4][3] = {",
            f"constexpr int TorchNeighborOffsetsForPiston[6][3] = {{   // {MARK}\n"
            "    {-1, 0, 0}, {1, 0, 0}, {0, -1, 0}, {0, 1, 0}, {0, 0, -1}, {0, 0, 1}\n};\n"
            "constexpr int DustNeighborOffsets[4][3] = {", "cpp offsets")
    t = rep(t, "    std::size_t scheduledWork = 0;\n",
            f"    // {MARK}: wake up pistons whose delay is over\n"
            "    for (const auto& waiting : pistonDue) {\n"
            "        if (waiting.second <= ticks) enqueue(waiting.first);\n"
            "    }\n"
            "    std::size_t scheduledWork = 0;\n", "cpp processTick")
    t = rep(t, "    // A source adjacent to a torch's supporting block queues that support position,\n",
            PISTON + "    // A source adjacent to a torch's supporting block queues that support position,\n", "cpp piston branch")
    return t


def main():
    chunk = locate("Chunk.hpp", "src")
    states = locate("BlockStates.hpp", "redstone")
    hpp = locate("Redstone.hpp", "redstone")
    cpp = locate("Redstone.cpp", "redstone")
    plan = [(chunk, t_chunk), (states, t_states), (hpp, t_hpp), (cpp, t_cpp)]
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        die("Partly applied already - restore the *.before_redstone_piston files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_redstone_piston")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'} (part 1: blocks + logic). Rebuild with cbuild.")


main()
