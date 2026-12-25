#!/usr/bin/env python3
import re
import sys
from pathlib import Path

STATE_KEYWORDS = (
    "Door",
    "Trapdoor",
    "BedFoot",
    "BedHead",
    "FenceGate",
    "Sign",
    "WallSign",
    "Stage",
    "Stem",
    "WaterFlow",
    "LavaFlow",
    "TurtleEgg",
    "ComposterLevel",
    "ComposterReady",
    "BeeNestHoney",
    "RedstoneDust",
    "RedstoneLever",
    "RepeaterState",
    "TorchState",
    "ButtonState",
    "PressurePlateState",
    "PistonState",
    "PistonHeadState",
    "HopperState",
    "NoteBlockState",
    "DaylightSensorState",
    "ObserverState",
    "TargetState",
    "DispenserState",
    "ComparatorState",
    "WallDustState",
    "TripwireHookState",
    "TripwireState",
    "CopperBulbTile",
    "CopperBulbState",
    "RailState",
    "PoweredRailState",
    "DetectorRailState",
    "ActivatorRailState",
    "CrafterState",
    "ShapeState",
)

def categorize_name(name: str) -> str:
    if "Door" in name or "Trapdoor" in name:
        return "doors_trapdoors"
    if "BedFoot" in name or "BedHead" in name:
        return "beds"
    if "Sign" in name:
        return "signs"
    if "FenceGate" in name:
        return "fence_gates"
    if (
        name.startswith("Redstone")
        or "Repeater" in name
        or "TorchState" in name
        or "ButtonState" in name
        or "PressurePlateState" in name
        or "Piston" in name
        or "HopperState" in name
        or "NoteBlockState" in name
        or "DaylightSensorState" in name
        or "ObserverState" in name
        or "TargetState" in name
        or "DispenserState" in name
        or "ComparatorState" in name
        or "WallDustState" in name
        or "Tripwire" in name
        or "CopperBulb" in name
        or "CrafterState" in name
        or "RailState" in name
    ):
        return "redstone_states"
    if "Stage" in name or "Stem" in name or "TurtleEgg" in name or "Composter" in name or "BeeNestHoney" in name:
        return "growth_fill_states"
    if "WaterFlow" in name or "LavaFlow" in name or "ShapeState" in name:
        return "flow_shape_states"
    return "base_blocks"

def extract_enum_block(text: str) -> str:
    m = re.search(r"enum\s+class\s+Block\b[^{]*\{(.*?)\n\};", text, re.S)
    if not m:
        raise ValueError("Could not find enum class Block")
    body = m.group(1)
    # Remove single-line comments and macro lines (#define / #undef)
    lines = []
    for line in body.splitlines():
        code = re.sub(r"//.*", "", line).strip()
        if not code or code.startswith("#") or code.endswith("\\"):
            continue
        lines.append(code)
    return "\n".join(lines)

def main() -> None:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "Chunk.hpp")
    text = path.read_text(encoding="utf-8", errors="replace")
    body = extract_enum_block(text)

    # Split top-level comma items outside parentheses
    items = []
    buf = []
    depth = 0
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            items.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if "".join(buf).strip():
        items.append("".join(buf).strip())

    counts = {
        "base_blocks": 0,
        "doors_trapdoors": 0,
        "beds": 0,
        "signs": 0,
        "fence_gates": 0,
        "redstone_states": 0,
        "growth_fill_states": 0,
        "flow_shape_states": 0,
    }
    range_notes = []

    for raw in items:
        if "=" in raw:
            lhs, rhs = [p.strip() for p in raw.split("=", 1)]
            name = lhs
            # Handle explicit range spans like FooLast = Foo0 + 31
            span_match = re.search(r"\+\s*(\d+)\s*$", rhs)
            if span_match and name.endswith("Last"):
                extra = int(span_match.group(1))
                cat = categorize_name(name)
                counts[cat] += extra
                range_notes.append(f"{name}: +{extra} ({cat})")
                continue
        else:
            name = raw.strip()

        if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name):
            continue
        cat = categorize_name(name)
        counts[cat] += 1

    state_total = sum(v for k, v in counts.items() if k != "base_blocks")
    base_total = counts["base_blocks"]
    approx_total = base_total + state_total

    print(f"File: {path}")
    for k, v in counts.items():
        print(f"  {k:22s}: {v}")
    print("-" * 40)
    print(f"  state_entries_total   : {state_total}")
    print(f"  approx_enum_total     : {approx_total}")
    print(f"  range_spans_added     : {len(range_notes)}")

if __name__ == "__main__":
    main()
