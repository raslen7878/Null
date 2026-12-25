#!/usr/bin/env python3
"""Report Block enum entries without a matching block or item icon."""

from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parent.parent
BLOCK_HEADER = ROOT / "src" / "Chunk.hpp"
ICON_DIRS = (ROOT / "assets" / "textures" / "block_icons",
             ROOT / "assets" / "textures" / "items")


def snake_case(name: str) -> str:
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    name = re.sub(r"([A-Z])([A-Z][a-z])", r"\1_\2", name)
    return name.lower()


def enum_names() -> list[str]:
    text = BLOCK_HEADER.read_text(encoding="utf-8")
    match = re.search(r"enum\s+class\s+Block\b[^\{]*\{(.*?)\n\};", text, re.S)
    if not match:
        raise ValueError(f"Could not find enum class Block in {BLOCK_HEADER}")
    body = re.sub(r"/\*.*?\*/|//[^\n]*", "", match.group(1), flags=re.S)
    # Expand the small enum macros used for colored beds and wood/metal doors.
    lines = body.splitlines()
    definitions = {}
    cleaned = []
    index = 0
    while index < len(lines):
        definition = re.match(r"\s*#define\s+(\w+)\((\w+)\)\s*\\?\s*$", lines[index])
        if not definition:
            cleaned.append(lines[index])
            index += 1
            continue
        macro, parameter = definition.groups()
        parts = []
        index += 1
        while index < len(lines):
            line = lines[index].strip().removesuffix("\\").strip()
            parts.append(line)
            continued = lines[index].rstrip().endswith("\\")
            index += 1
            if not continued:
                break
        definitions[macro] = (parameter, " ".join(parts))

    expanded = []
    invocation = re.compile(r"\b(\w+)\((\w+)\)")
    for line in cleaned:
        line = re.sub(r"^\s*#undef\s+\w+.*$", "", line)

        def replace_macro(call):
            macro, argument = call.groups()
            if macro not in definitions:
                return call.group(0)
            parameter, template = definitions[macro]
            suffixes = re.findall(rf"\b{parameter}##([A-Za-z_]\w*)", template)
            return ", ".join(argument + suffix for suffix in suffixes)

        expanded.append(invocation.sub(replace_macro, line))
    body = "\n".join(expanded)
    names = []
    for entry in body.split(","):
        item = re.match(r"\s*([A-Za-z_]\w*)\b", entry)
        if item:
            names.append(item.group(1))
    return names


def icon_stems() -> set[str]:
    stems = set()
    for directory in ICON_DIRS:
        if directory.is_dir():
            stems.update(path.stem for path in directory.glob("*.png"))
    return stems


def candidates(name: str):
    """Try the exact name, common inventory names, and names without state suffixes."""
    value = snake_case(name)
    value = re.sub(r"^(turtle_egg)\d+", r"\1", value)
    aliases = {
        "bamboo": "bamboo_block",
        "grass": "grass_block",
        "wood": "oak_log",
        "leaves": "oak_leaves",
        "snow": "snow_block",
        "wall_sign": "oak_sign",
        "trapped_chest": "chest",
        "dried_kelp_block": "dried_kelp",
        "mud_block": "mud",
        "brick_block": "bricks",
        "redstone_dust": "redstone",
        "redstone_lever": "lever",
        "redstone_repeater": "repeater",
        "redstone_torch": "redstone_torch",
        "lit_furnace": "furnace",
        "lit_blast_furnace": "blast_furnace",
        "lit_smoker": "smoker",
        "bed": "white_bed",
        "firefly_bush": "bush",
        "chiseld_polished_blackstone": "chiseled_polished_blackstone",
        "chiseled_copper_block": "chiseled_copper",
        "cracked_polished_black_stone_brick": "cracked_polished_blackstone_bricks",
        "cracked_stone_brick": "cracked_stone_bricks",
        "cut_copper_block": "cut_copper",
        "daylight_sensor": "daylight_detector",
        "exposed_chiseled_copper_block": "exposed_chiseled_copper",
        "exposed_copper_block": "exposed_copper",
        "exposed_cut_copper_block": "exposed_cut_copper",
        "fern": "large_fern",
        "fire": "fire",
        "moist_farmland": "farmland_moist",
        "mossy_stone_brick": "mossy_stone_bricks",
        "mud_brick": "mud_bricks",
        "nether_portal_x": "nether_portal",
        "nether_portal_z": "nether_portal",
        "oxidized_chiseled_copper_block": "oxidized_chiseled_copper",
        "oxidized_copper_block": "oxidized_copper",
        "oxidized_cut_copper_block": "oxidized_cut_copper",
        "potent_sulfer": "potent_sulfur",
        "red_popular_leaves": "red_poplar_leaves",
        "redstone_button": "stone_button",
        "redstone_comparator": "comparator",
        "redstone_pressure_plate": "stone_pressure_plate",
        "redstone_wall_dust": "redstone",
        "smiting_table": "smithing_table",
        "snow_layer": "snow",
        "snowy_grass": "grass_block_snow",
        "sould_sand": "soul_sand",
        "sulfer": "sulfur",
        "tall_seagrass": "seagrass",
        "tnt_flashing": "tnt",
        "weathered_chiseled_copper_block": "weathered_chiseled_copper",
        "weathered_copper_block": "weathered_copper",
        "weathered_cut_copper_block": "weathered_cut_copper",
    }
    if value.startswith("redstone_lever_"):
        yield "lever"
    if value in aliases:
        yield aliases[value]
    if "_wall_sign" in value:
        yield value.replace("_wall_sign", "_sign")
    yield value

    # The enum stores one generic bed state family; the icon pack names the
    # same inventory item by its color.
    if value.startswith("bed_foot_") or value.startswith("bed_head_"):
        for color in ("white", "orange", "magenta", "light_blue", "yellow", "lime", "pink",
                      "gray", "light_gray", "cyan", "purple", "blue", "brown", "green",
                      "red", "black"):
            yield f"{color}_bed"

    # Many enum members represent a state of one held block (direction, half,
    # open/lit state, crop stage, sign rotation). Try progressively shorter names.
    parts = value.split("_")
    while parts:
        last = parts[-1]
        if not (last in {
            "bottom", "top", "side", "north", "east", "south", "west", "up", "down",
            "closed", "open", "lit", "unlit", "powered", "unpowered", "foot", "head",
        } or re.fullmatch(r"(?:stage|state|level)\d+|state_last|\d+", last)):
            break
        parts.pop()
        if parts:
            yield "_".join(parts)


def base_block(name: str) -> str | None:
    # Standing-sign rotations and crop growth states are not separate items.
    if re.fullmatch(r"[A-Za-z]+Sign(?:[0-9]|1[0-5])", name):
        return None
    if re.fullmatch(
        r"(?:Wheat|Carrot|Potato|Beetroot|NetherWart)(?:Stage|State)\d+|"
        r"CocoaState(?:\d+|Last)|(?:Melon|Pumpkin)Stem\d+|SweetBerryBush\d+",
        name,
    ):
        return None

    value = snake_case(name)
    if value.startswith("redstone_lever_"):
        value = re.sub(r"_(?:floor|ceiling|wall|x|z)(?=_|$)", "", value)
    while True:
        shorter = re.sub(
            r"_(?:bottom|top|side|north|east|south|west|up|down|closed|open|lit|unlit|off|"
            r"powered|unpowered|foot|head|tilted|cracked|very|slightly|honey\d+|"
            r"state(?:\d+|_last)|stage\d+|level\d+|\d+)$",
            "",
            value,
        )
        if shorter == value:
            return value
        value = shorter


def main() -> int:
    try:
        names = enum_names()
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    icons = icon_stems()
    missing = {}
    non_inventory = re.compile(
        r"^(?:Air|(?:Wheat|Carrot|Potato|Beetroot)Stage\d+|"
        r"Water(?:Flow\d+|Fall)?|Lava(?:Flow\d+|Fall|Still)?|"
        r"RedstoneDust(?:Dot|Line\d*|\d+)?)$"
    )
    skipped = 0
    skipped = 0
    for name in names:
        base = base_block(name)
        if base is None:
            skipped += 1
            continue
        if non_inventory.fullmatch(name):
            skipped += 1
            continue
        if not any(candidate in icons for candidate in candidates(base)):
            missing.setdefault(base, base)

    print(f"Block enum entries checked: {len(names)}")
    print(f"Icons found in block_icons/items: {len(icons)}")
    print(f"Non-inventory/internal entries skipped: {skipped}")
    if missing:
        print(f"No matching icon ({len(missing)}):")
        for base in sorted(missing):
            display = "".join(part.capitalize() for part in base.split("_"))
            print(f"  {display}  ->  {base}.png")
    else:
        print("Every Block enum entry has a matching icon.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        pass
