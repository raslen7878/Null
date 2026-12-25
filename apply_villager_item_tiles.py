#!/usr/bin/env python3
"""apply_villager_item_tiles.py

Run from the project root (after apply_villager_trading.py, which added the two items):

    python3 apply_villager_item_tiles.py            # apply
    python3 apply_villager_item_tiles.py --revert   # restore the .tilesbak files

Why: DroppedItems only accepts a craft item that has a UI atlas tile (validItem needs
craftItemTile(item) >= 0), so an emerald or a beetroot could not be thrown. This adds both
as real tiles of the UI atlas:

  * src/TextureAtlas.hpp   UiTextureTile::Emerald / ::Beetroot are appended to the enum, with the
                           next two free numbers (computed from the enum, checked against the
                           atlas size in TextureAtlasLayout.hpp),
  * src/TextureAtlas.cpp   assets/textures/items/emerald.png and beetroot.png are copied into
                           those tiles when the atlas is built (like the carrot or the bread),
  * src/DroppedItems.cpp   craftItemTile() maps the two items to their tiles.

The icons in the inventory and in the trading screen keep working the way they do now.
"""
import re
import shutil
import sys
from pathlib import Path

F_ATLAS_HPP = Path("src/TextureAtlas.hpp")
F_ATLAS_CPP = Path("src/TextureAtlas.cpp")
F_LAYOUT = Path("src/TextureAtlasLayout.hpp")
F_DROPPED = Path("src/DroppedItems.cpp")
BAK = ".tilesbak"
NEW_NAMES = ("Emerald", "Beetroot")
SENTINELS = {"Count", "COUNT", "TileCount", "UiTileCount", "UiTextureTileCount", "Last", "Max",
             "Total", "End", "NumTiles"}
FAILURES = []


class EnumError(Exception):
    pass


# ---- the same whitespace-tolerant anchor matching as the other scripts ---------------------
def _flex_regex(old):
    tokens = re.findall(r"\w+|[^\w\s]", old)
    parts = []
    for index, token in enumerate(tokens):
        if index:
            both_words = re.match(r"\w", tokens[index - 1]) and re.match(r"\w", token)
            parts.append(r"\s+" if both_words else r"\s*")
        parts.append(re.escape(token))
    return re.compile("".join(parts))


def rep(text, old, new, what):
    """Exact text first, then ignoring whitespace; a miss is recorded, not fatal. A comment
    directly above an anchor stays attached when text is inserted before the anchor."""
    if text.count(old) == 1:
        start = text.index(old)
        end = start + len(old)
    else:
        matches = list(_flex_regex(old).finditer(text))
        if len(matches) != 1:
            first = next((line.strip() for line in old.splitlines() if line.strip()), old)
            FAILURES.append((what, first, len(matches)))
            return text
        start, end = matches[0].start(), matches[0].end()
        probe = start
        while probe > 0 and text[probe - 1] in " \t":
            probe -= 1
        if probe == 0 or text[probe - 1] == "\n":
            start = probe
        if old.endswith("\n"):
            tail = re.match(r"[ \t]*\n", text[end:])
            if tail:
                end += tail.end()
    if new.startswith(old):
        return text[:end] + new[len(old):] + text[end:]
    if new.endswith(old):
        at = start
        if at == 0 or text[at - 1] == "\n":
            while at > 0:
                line_start = text.rfind("\n", 0, at - 1) + 1
                if not text[line_start:at].lstrip().startswith("//"):
                    break
                at = line_start
        return text[:at] + new[:-len(old)] + text[at:]
    return text[:start] + new + text[end:]


# ---- reading the UiTextureTile enum --------------------------------------------------------
def mask_comments(text):
    """The text with comments (and string literals) blanked out, same length and line breaks."""
    out = list(text)
    i = 0
    while i < len(text):
        two = text[i:i + 2]
        if two == "//":
            while i < len(text) and text[i] != "\n":
                out[i] = " "
                i += 1
        elif two == "/*":
            while i < len(text) and text[i:i + 2] != "*/":
                if text[i] != "\n":
                    out[i] = " "
                i += 1
            for j in (i, i + 1):
                if j < len(text):
                    out[j] = " "
            i += 2
        else:
            i += 1
    return "".join(out)


def eval_expression(expr, values):
    expr = re.sub(r"static_cast\s*<[^>]*>", "", expr)
    tokens = re.findall(r"0[xX][0-9a-fA-F]+|\d+|[A-Za-z_]\w*|[()+\-]", expr)
    if "".join(tokens) != re.sub(r"\s+", "", expr):
        raise EnumError(f"cannot read the value expression {expr.strip()!r}")
    pieces = []
    for token in tokens:
        if re.match(r"[A-Za-z_]", token):
            if token not in values:
                raise EnumError(f"the value expression {expr.strip()!r} uses {token!r}, "
                                "which is not an earlier enumerator")
            pieces.append(str(values[token]))
        else:
            pieces.append(token)
    return int(eval("".join(pieces), {"__builtins__": {}}, {}))


def read_enum(text, name="UiTextureTile"):
    """-> (entries [(name, value, start, end)], open_brace_end, close_brace_index)"""
    masked = mask_comments(text)
    head = re.search(r"enum\s+class\s+" + name + r"\b[^{;]*\{", masked)
    if not head:
        raise EnumError(f"enum class {name} not found")
    body_start = head.end()
    depth = 1
    pos = body_start
    while pos < len(masked) and depth:
        depth += (masked[pos] == "{") - (masked[pos] == "}")
        pos += 1
    close = pos - 1
    entries = []
    values = {}
    current = -1
    index = body_start
    for chunk in masked[body_start:close].split(","):
        stripped = chunk.strip()
        start = index + (len(chunk) - len(chunk.lstrip()))
        index += len(chunk) + 1
        if not stripped:
            continue
        match = re.fullmatch(r"([A-Za-z_]\w*)(?:\s*=\s*(.+))?", stripped, re.S)
        if not match:
            raise EnumError(f"cannot read the enumerator {stripped!r}")
        ident, expr = match.group(1), match.group(2)
        current = eval_expression(expr, values) if expr else current + 1
        values[ident] = current
        entries.append((ident, current, start, start + len(stripped)))
    return entries, body_start, close


def patch_atlas_hpp(text):
    entries, body_start, close = read_enum(text)
    by_name = {name: value for name, value, _, _ in entries}
    missing = [name for name in NEW_NAMES if name not in by_name]
    if not missing:
        return text, by_name
    last = entries[-1]
    sentinel = last[0] in SENTINELS
    real = [e for e in entries if not (sentinel and e is last)]
    highest = max(value for _, value, _, _ in real)
    layout = F_LAYOUT.read_text(encoding="utf-8")
    columns = re.search(r"constexpr\s+int\s+UiColumns\s*=\s*(\d+)", layout)
    rows = re.search(r"constexpr\s+int\s+UiRows\s*=\s*(\d+)", layout)
    if not columns or not rows:
        raise EnumError("UiColumns / UiRows not found in TextureAtlasLayout.hpp")
    capacity = int(columns.group(1)) * int(rows.group(1))
    top = highest + len(missing)
    if top >= capacity:
        raise EnumError(f"the UI atlas is full: the next free tiles would be {highest + 1}.."
                        f"{top} but it has {capacity} tiles. Raise UiRows in "
                        "TextureAtlasLayout.hpp and regenerate the atlas with generate_atlas.py")
    block = "".join(
        f"    {name} = {highest + 1 + i},   // VILLAGER_TRADES: assets/textures/items/"
        f"{name.lower()}.png\n" for i, name in enumerate(missing))
    if sentinel:                       # new tiles go before Count / Last ...
        at = text.rfind("\n", 0, last[2]) + 1
        patched = text[:at] + block + text[at:]
    else:                              # before the closing brace of the enum
        at = text.rfind("\n", 0, close) + 1
        before = mask_comments(text[:at]).rstrip()
        comma = "" if before.endswith(",") else ","
        if comma:                      # the last enumerator had no trailing comma
            cut = len(before)
            patched = text[:cut] + comma + text[cut:at] + block + text[at:]
        else:
            patched = text[:at] + block + text[at:]
    for i, name in enumerate(missing):
        by_name[name] = highest + 1 + i
    print(f"  UiTextureTile: highest tile is {highest}; "
          + ", ".join(f"{n} = {by_name[n]}" for n in missing) + f" (atlas capacity {capacity})")
    return patched, by_name


# ---- TextureAtlas.cpp: copy the two icons into their tiles ------------------------------------
ICON_ANCHOR = "    constexpr const char* extraPotionIcons[] = {\n"
ICON_BLOCK = """    // VILLAGER_TRADES: emerald and beetroot item icons, by enum index. A missing file only
    // leaves its tile empty.
    {
        struct TradeItemIcon {
            int tile;
            const char* file;
        };
        const TradeItemIcon tradeItemIcons[] = {
            {static_cast<int>(UiTextureTile::Emerald), "emerald.png"},
            {static_cast<int>(UiTextureTile::Beetroot), "beetroot.png"},
        };
        for (const TradeItemIcon& entry : tradeItemIcons) {
            LoadedImage icon;
            const std::filesystem::path iconPath = directory / "items" / entry.file;
            if (!loadPngRgba(iconPath.string(), icon) ||
                !copyAtlasTile(atlas, icon, entry.tile, TextureAtlasLayout::UiTileSize,
                               TextureAtlasLayout::UiPadding, TextureAtlasLayout::UiColumns)) {
                std::cerr << "Could not add trade item texture '" << iconPath << "'\\n";
            }
        }
    }
"""


def patch_atlas_cpp(text):
    return rep(text, ICON_ANCHOR, ICON_BLOCK + ICON_ANCHOR, "TextureAtlas.cpp icon loading")


# ---- DroppedItems.cpp: craftItemTile ---------------------------------------------------------------
TILE_ANCHOR = ("    case CraftItem::None:\n    case CraftItem::CraftingTable:\n"
               "    case CraftItem::Chest:\n    case CraftItem::Furnace:\n"
               "    case CraftItem::Count:\n        return -1;\n")
TILE_CASES = """    case CraftItem::Emerald: // VILLAGER_TRADES
        return static_cast<int>(UiTextureTile::Emerald);
    case CraftItem::Beetroot:
        return static_cast<int>(UiTextureTile::Beetroot);
"""


def patch_dropped(text):
    return rep(text, TILE_ANCHOR, TILE_CASES + TILE_ANCHOR, "DroppedItems.cpp craftItemTile")


EDITS = ((F_ATLAS_CPP, patch_atlas_cpp), (F_DROPPED, patch_dropped))
ALL = (F_ATLAS_HPP, F_ATLAS_CPP, F_DROPPED)


def read(path):
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(path, text, crlf):
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def revert():
    for f in ALL:
        bak = f.with_suffix(f.suffix + BAK)
        if bak.exists():
            shutil.copy2(bak, f)
            print(f"restored {f}")
        else:
            print(f"no backup for {f}")


def main():
    if "--revert" in sys.argv:
        return revert()
    for f in ALL + (F_LAYOUT,):
        if not f.exists():
            raise SystemExit(f"{f} not found - run from the project root")
    if "Emerald" not in Path("src/Inventory.hpp").read_text(encoding="utf-8"):
        raise SystemExit("Run apply_villager_trading.py first (it adds CraftItem::Emerald).")
    if "UiTextureTile::Emerald" in F_DROPPED.read_text(encoding="utf-8"):
        return print("already patched")

    patched = {}
    hpp, hpp_crlf = read(F_ATLAS_HPP)
    try:
        patched[F_ATLAS_HPP] = (patch_atlas_hpp(hpp)[0], hpp_crlf)
    except EnumError as error:
        raise SystemExit(f"Nothing was changed. {F_ATLAS_HPP}: {error}.\n"
                         "Send me src/TextureAtlas.hpp and I will adapt the script.")
    for f, fn in EDITS:
        text, crlf = read(f)
        before = len(FAILURES)
        patched[f] = (fn(text), crlf)
        for entry in FAILURES[before:]:
            FAILURES[FAILURES.index(entry)] = (f,) + entry
    if FAILURES:
        lines = ["Nothing was changed. These places were not found (the file differs from the "
                 "version this script was written for):"]
        for f, what, first, found in FAILURES:
            lines.append(f"  - {f}  [{what}]  looking for: {first!r}  (found {found} times)")
        lines.append("Send me those files and I will adapt the script.")
        raise SystemExit("\n".join(lines))
    for f, (text, crlf) in patched.items():
        bak = f.with_suffix(f.suffix + BAK)
        if not bak.exists():
            shutil.copy2(f, bak)
        write(f, text, crlf)
        print(f"patched {f}")
    print("""
Test: have an emerald (the ` key) and throw it: it must fall on the ground as an emerald and
can be picked up again. Make sure assets/textures/items/emerald.png and beetroot.png exist.""")


if __name__ == "__main__":
    main()
