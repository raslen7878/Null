#!/usr/bin/env python3
"""REDSTONE_SOLID_POWER: power through solid blocks (like Minecraft's "strongly powered" blocks).
 - a lever / pressed button powers the block it is attached to
 - a lit repeater powers the block in front of it
 - a lit redstone torch powers the block directly above it
 - a pressed plate powers the block directly under it
 A powered solid block then powers dust next to it (and the dust standing on it), a repeater whose input is
 that block, and redstone lamps next to it. The blocks around a block whose power changed are re-evaluated once
 (change is remembered per block, so there is no endless ping-pong between solid blocks).
Edits only redstone/Redstone.hpp and redstone/Redstone.cpp. Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_SOLID_POWER). Backups: *.before_redstone_solid_power"""
import sys
from pathlib import Path

MARK = "REDSTONE_SOLID_POWER"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name):
    root = Path.cwd()
    hits = [h for h in root.rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and h.parent.name.lower() == "redstone"]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates in a 'redstone' folder (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


def t_hpp(t):
    return rep(t, "    std::size_t deferredCount{0};\n",
               "    std::size_t deferredCount{0};\n"
               f"    // {MARK}: last known strong power of solid blocks (only non-zero entries)\n"
               "    std::unordered_map<BlockPosition, int, PositionHash> solidPower;\n", "hpp member")


HELPERS = f'''    // {MARK}
    bool readFailed = false;
    const auto strongPower = [&](const BlockPosition& solid) -> int {{
        constexpr int around[6][3] = {{{{-1,0,0}},{{1,0,0}},{{0,-1,0}},{{0,1,0}},{{0,0,-1}},{{0,0,1}}}};
        for (const auto& o : around) {{
            const BlockPosition src{{solid.x + o[0], solid.y + o[1], solid.z + o[2]}};
            Block sb = Block::Air;
            if (!readBlock(src, sb)) {{ readFailed = true; return 0; }}
            int sx = 0, sy = 0, sz = 0;
            if (isRedstoneLever(sb) && leverPowered(sb)) {{
                leverSupportOffset(sb, sx, sy, sz);
                if (BlockPosition{{src.x + sx, src.y + sy, src.z + sz}} == solid) return RedstoneSignalMax;
            }} else if (isRedstoneButton(sb) && buttonPressed(sb)) {{
                leverSupportOffset(leverBlock(buttonMount(sb), false), sx, sy, sz);
                if (BlockPosition{{src.x + sx, src.y + sy, src.z + sz}} == solid) return RedstoneSignalMax;
            }} else if (isRepeater(sb) && repeaterPowered(sb)) {{
                if (signalToward(sb, src, solid) > 0) return RedstoneSignalMax;
            }} else if (isRedstoneTorch(sb) && redstoneTorchLit(sb) && o[1] == -1) {{
                return RedstoneSignalMax;   // torch under the block
            }} else if (isRedstonePressurePlate(sb) && pressurePlateStrength(sb) > 0 && o[1] == 1) {{
                return RedstoneSignalMax;   // plate on top of the block
            }}
        }}
        return 0;
    }};
    const auto powerFrom = [&](const BlockPosition& neighborPosition, Block neighborBlock,
                               const BlockPosition& target) -> int {{
        const int direct = signalToward(neighborBlock, neighborPosition, target);   // e.g. a redstone block
        if (direct > 0) return direct;
        if (supportsRedstone(neighborBlock)) return strongPower(neighborPosition);
        return 0;
    }};
    if (supportsRedstone(current)) {{
        const int power = strongPower(position);
        if (!readFailed) {{
            const auto cached = solidPower.find(position);
            const int old = cached == solidPower.end() ? 0 : cached->second;
            if (power != old) {{
                if (power == 0) solidPower.erase(position);
                else solidPower[position] = power;
                notifyNeighbors(position);
            }}
        }}
    }}
'''


def t_cpp(t):
    t = rep(t, "    if (!readBlock(position, current)) return;\n\n    const auto recalculateTorch",
            "    if (!readBlock(position, current)) return;\n\n" + HELPERS + "\n    const auto recalculateTorch", "cpp helpers")
    t = rep(t, "                if (!isRedstoneDust(neighborBlock))\n"
               "                    strength = std::max(strength, signalToward(neighborBlock, neighbor, cell));\n"
               "            }\n",
            "                if (!isRedstoneDust(neighborBlock))\n"
            f"                    strength = std::max(strength, powerFrom(neighbor, neighborBlock, cell));   // {MARK}\n"
            "            }\n"
            "            {   // the block under the dust, when it is powered\n"
            "                Block under = Block::Air;\n"
            "                if (!readBlock({cell.x, cell.y - 1, cell.z}, under)) return;\n"
            "                if (supportsRedstone(under) && strongPower({cell.x, cell.y - 1, cell.z}) > 0)\n"
            "                    strength = RedstoneSignalMax;\n"
            "            }\n"
            "            if (readFailed) return;\n", "cpp dust")
    t = rep(t, "        const bool powered = signalToward(inputBlock, input, position) > 0;\n",
            f"        const bool powered = powerFrom(input, inputBlock, position) > 0;   // {MARK}\n"
            "        if (readFailed) return;\n", "cpp repeater")
    t = rep(t, "            if (signalToward(neighbor, {position.x + offset[0], position.y + offset[1],\n"
               "                                       position.z + offset[2]}, position) > 0) powered = true;\n"
               "        }\n",
            f"            if (powerFrom({{position.x + offset[0], position.y + offset[1],   // {MARK}\n"
            "                           position.z + offset[2]}, neighbor, position) > 0) powered = true;\n"
            "        }\n"
            "        if (readFailed) return;\n", "cpp lamp")
    return t


def main():
    hpp, cpp = locate("Redstone.hpp"), locate("Redstone.cpp")
    new = {}
    for path, fn in ((hpp, t_hpp), (cpp, t_cpp)):
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            new[path] = None
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if all(v is None for v in new.values()):
        print(f"{MARK}: already applied, nothing to do.")
        return
    if any(v is None for v in new.values()):
        die("Partly applied already - restore the *.before_redstone_solid_power files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_redstone_solid_power")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild with cbuild.")


main()
