#!/usr/bin/env python3
"""apply_villager_items.py: Rabbit Hide, Pumpkin Pie, Rabbit Stew and Clock (for trading).

Run from the project root. Icons: assets/textures/items/<name>.png (clock: clock.png).
The items can be traded, carried and dropped; the food cannot be eaten yet. Every changed
file first gets a copy <file>.before_villager_items; nothing is written if an anchor is
missing. Safe to run twice.
"""
import os, re, shutil, sys

ITEMS = [("RabbitHide", "Rabbit Hide", "rabbit_hide"), ("PumpkinPie", "Pumpkin Pie", "pumpkin_pie"),
         ("RabbitStew", "Rabbit Stew", "rabbit_stew"), ("Clock", "Clock", "clock")]
texts, errors = {}, []

def load(path):
    if path not in texts:
        if not os.path.exists(path):
            errors.append("missing file: " + path)
            return None
        with open(path, encoding="utf-8", newline="") as f:
            texts[path] = f.read().replace("\r\n", "\n")
    return texts[path]

def edit(path, pattern, make, done):
    text = load(path)
    if text is None or done in text:
        return
    found = list(re.finditer(pattern, text, re.M))
    if len(found) != 1:
        errors.append("%s: %r found %d times (expected 1)" % (path, pattern, len(found)))
        return
    m = found[0]
    texts[path] = text[:m.start()] + make(m) + text[m.end():]

def enum_values(text, header):
    body = re.search(header + r"[^{;]*\{(.*?)^[ \t]*\};", text, re.S | re.M)
    value, out = -1, {}
    for item in re.sub(r"//[^\n]*", "", body.group(1)).split(","):
        name, sep, number = item.strip().partition("=")
        if not name:
            continue
        number = number.strip()
        value = (int(number) if number.isdigit() else out[number]) if sep else value + 1
        out[name.strip()] = value
    return out

def main():
    if not os.path.isdir("src"):
        sys.exit("Run this script from the project root.")

    path = "src/Inventory.hpp"
    text = load(path)
    if text is not None and "RabbitHide" not in text:
        m = re.search(r"^([ \t]*)Count\s*=\s*(\d+)", text[text.find("enum class CraftItem"):], re.M)
        offset = text.find("enum class CraftItem")
        count = int(m.group(2))
        if count + len(ITEMS) > 255:
            errors.append("CraftItem is full (it is a single byte)")
        new = "".join("    %s = %d,\n" % (n, count + i) for i, (n, _, _) in enumerate(ITEMS))
        new += "    Count = %d" % (count + len(ITEMS))
        texts[path] = text[:offset + m.start()] + new + text[offset + m.end():]

    edit("src/Inventory.cpp", r"^[ \t]*case CraftItem::Paper:",
         lambda m: "".join('    case CraftItem::%s:\n        return "%s";\n' % (n, d)
                           for n, d, _ in ITEMS) + m.group(0), "CraftItem::RabbitHide")

    ui = "src/InventoryUI.cpp"
    text = load(ui)
    if text is not None and "CraftItem::RabbitHide" not in text:
        edit(ui, r"item == CraftItem::Paper\b(?!\s*\?)",
             lambda m: m.group(0) + "".join(" || item == CraftItem::%s" % n for n, _, _ in ITEMS),
             "\0")
        edit(ui, r"^([ \t]*): item == CraftItem::Paper\b",
             lambda m: "".join("%s: item == CraftItem::%s ? UiTextureTile::%s\n" % (m.group(1), n, n)
                               for n, _, _ in ITEMS) + m.group(0), "\0")

    for path in ("src/HandRenderer.hpp", "src/DroppedItems.cpp"):
        edit(path, r"^[ \t]*case CraftItem::Paper:",
             lambda m: "".join("    case CraftItem::%s:\n        return static_cast<int>(UiTextureTile::%s);\n"
                               % (n, n) for n, _, _ in ITEMS) + m.group(0), "CraftItem::RabbitHide")

    path = "src/TextureAtlas.hpp"
    text = load(path)
    if text is not None and "RabbitHide" not in text:
        header = r"enum class UiTextureTile"
        values = enum_values(text, header)
        first_icon = 342
        if os.path.exists("generate_atlas.py"):
            found = re.search(r"BLOCK_ICON_FIRST_UI_TILE\s*=\s*(\d+)",
                              open("generate_atlas.py", encoding="utf-8").read())
            first_icon = int(found.group(1)) if found else first_icon
        next_tile = max(v for n, v in values.items() if n != "Count") + 1
        if next_tile + len(ITEMS) > first_icon:
            errors.append("no free UI tiles: %d used, block icons start at %d" % (next_tile, first_icon))
        else:
            start = re.search(header + r"[^{;]*\{", text)
            end = re.compile(r"^[ \t]*\};", re.M).search(text, start.end())
            body = text[start.end():end.start()].rstrip()
            tail = ""
            count = re.search(r"\n[ \t]*Count\b[^\n]*$", body)
            if count:
                body, tail = body[:count.start()].rstrip(), body[count.start():]
            lines = body.split("\n")
            code, sep, comment = lines[-1].partition("//")
            if not code.rstrip().endswith(","):
                lines[-1] = code.rstrip() + "," + ("  " + sep + comment if sep else "")
            add = "".join("\n    %s," % n for n, _, _ in ITEMS)
            texts[path] = text[:start.end()] + "\n".join(lines) + add + tail + "\n" + text[end.start():]

    load_code = "".join('''    // VILLAGER_ITEMS: a missing icon only blanks that tile.
    {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / "%s.png";
        if (!loadPngRgba(iconPath.string(), icon)
            || !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::%s),
                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                              TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture " << iconPath << "\\n";
        }
    }
''' % (f, n) for n, _, f in ITEMS)
    edit("src/TextureAtlas.cpp", r"^[ \t]*// CARTOGRAPHY_TABLE: a missing icon",
         lambda m: load_code + m.group(0), "VILLAGER_ITEMS")

    if errors:
        print("Nothing was changed. Problems:")
        for e in errors:
            print("  - " + e)
        return 1
    changed = 0
    for path, text in texts.items():
        with open(path, encoding="utf-8", newline="") as f:
            raw = f.read()
        if "\r\n" in raw:
            text = text.replace("\n", "\r\n")
        if raw == text:
            continue
        if not os.path.exists(path + ".before_villager_items"):
            shutil.copy2(path, path + ".before_villager_items")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print("changed " + path)
        changed += 1
    for _, _, name in ITEMS:
        if not os.path.exists("assets/textures/items/%s.png" % name):
            print("note: add assets/textures/items/%s.png (the icon is blank without it)" % name)
    print("Villager items applied." if changed else "Already applied.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
