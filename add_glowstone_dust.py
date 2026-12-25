#!/usr/bin/env python3
"""Adds the item Glowstone Dust (icon: assets/textures/items/glowstone_dust.png).

It is only an item for now (no recipe, no drop): it is meant for potion upgrades and
for the Nether later. MINI_VOXEL_KIT=1 tops it up so you can see it in the game.

Unlike the other patch scripts, this one does not depend on the lines around a change.
It looks for ONE reference line in each file (the line of an item added earlier, the
Spider Eye) and inserts the new line next to it; the item id and the icon tile are
computed from your own enum, so it keeps working while your files evolve.

Run it from the project root, then build:

    python3 add_glowstone_dust.py --dry-run
    python3 add_glowstone_dust.py

A file that already has GlowstoneDust is skipped, so it is safe to run twice.
Backups: <name>.before_glowstone
"""
import argparse
import os
import re
import shutil
import sys

SUFFIX = ".before_glowstone"
ITEM = "GlowstoneDust"


def line_indent(line):
    return line[:len(line) - len(line.lstrip())]


def insert_after_line(text, pattern, make_new_line):
    """Inserts make_new_line(anchor_line) after the single line matching `pattern`."""
    lines = text.split("\n")
    hits = [i for i, line in enumerate(lines) if re.search(pattern, line)]
    if len(hits) != 1:
        return None, "reference line found %d times (needed once): %s" % (len(hits), pattern)
    anchor = lines[hits[0]]
    lines.insert(hits[0] + 1, make_new_line(anchor))
    return "\n".join(lines), None


def edit_inventory_hpp(text):
    start = text.find("enum class CraftItem")
    if start < 0:
        return None, "enum class CraftItem not found"
    match = re.compile(r"^(\s*)Count\s*=\s*(\d+)\s*$", re.M).search(text, start)
    if not match:
        return None, "'Count = N' not found in the CraftItem enum"
    indent, number = match.group(1), int(match.group(2))
    new = "%s%s = %d,   // GLOWSTONE_DUST\n%sCount = %d" % (
        indent, ITEM, number, indent, number + 1)
    return text[:match.start()] + new + text[match.end():], "item id %d" % number


def edit_tile_enum(text):
    start = text.find("enum class UiTextureTile")
    if start < 0:
        return None, "enum class UiTextureTile not found"
    end = text.find("};", start)
    body = text[text.find("{", start) + 1:end]
    cleaned = re.sub(r"//[^\n]*", "", body)
    index = len([n for n in cleaned.split(",") if n.strip()])
    lines = text[:end].rstrip().split("\n")
    # the last enumerator needs a comma before ours (a comment may follow it)
    for position in range(len(lines) - 1, -1, -1):
        code = lines[position].split("//")[0].rstrip()
        if code.strip():
            if not code.endswith(","):
                comment = lines[position][len(code):]
                lines[position] = code + "," + comment
            break
    lines.append("    %s   // GLOWSTONE_DUST: tile %d" % (ITEM, index))
    return "\n".join(lines) + "\n" + text[end:], "icon tile %d" % index


def edit_main_kit(text):
    old = "CraftItem::RabbitFoot, CraftItem::Pufferfish}) {"
    if text.count(old) != 1:
        return None, "the MINI_VOXEL_KIT list was not found (skipped, optional)"
    new = ("CraftItem::RabbitFoot, CraftItem::Pufferfish,\n"
           "                                      CraftItem::GlowstoneDust}) {")
    return text.replace(old, new, 1), None


def run(root, dry_run):
    steps = [
        ("src/Inventory.hpp", [edit_inventory_hpp]),
        ("src/Inventory.cpp", [lambda t: insert_after_line(
            t, r"case CraftItem::SpiderEye: return \"Spider Eye\"",
            lambda a: line_indent(a) + 'case CraftItem::GlowstoneDust: return "Glowstone Dust";   // GLOWSTONE_DUST')]),
        ("src/TextureAtlas.hpp", [edit_tile_enum]),
        ("src/TextureAtlas.cpp", [
            lambda t: insert_after_line(
                t, r"Fermented spider eye tiles must fit the UI atlas",
                lambda a: "static_assert(static_cast<int>(UiTextureTile::GlowstoneDust)\n"
                          "                  < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,\n"
                          '              "Glowstone dust tile must fit the UI atlas (raise UiRows first)");'),
            lambda t: insert_after_line(
                t, r"UiTextureTile::SpiderEye\), \"spider_eye\.png\"",
                lambda a: line_indent(a) + '{static_cast<int>(UiTextureTile::GlowstoneDust), "glowstone_dust.png"},   // GLOWSTONE_DUST')]),
        ("src/DroppedItems.cpp", [
            lambda t: insert_after_line(
                t, r"case CraftItem::SpiderEye: return static_cast<int>\(UiTextureTile::SpiderEye\)",
                lambda a: line_indent(a) + "case CraftItem::GlowstoneDust: return static_cast<int>(UiTextureTile::GlowstoneDust);   // GLOWSTONE_DUST"),
            lambda t: insert_after_line(
                t, r"\{CraftItem::SpiderEye, \{\"spider_eye\"\}\},",
                lambda a: line_indent(a) + '{CraftItem::GlowstoneDust, {"glowstone_dust"}},')]),
        ("src/HandRenderer.hpp", [lambda t: insert_after_line(
            t, r"case CraftItem::SpiderEye: return static_cast<int>\(UiTextureTile::SpiderEye\)",
            lambda a: line_indent(a) + "case CraftItem::GlowstoneDust: return static_cast<int>(UiTextureTile::GlowstoneDust);   // GLOWSTONE_DUST")]),
        ("src/InventoryUI.cpp", [
            lambda t: insert_after_line(
                t, r"^\s*\|\| item == CraftItem::SpiderEye\s*$",
                lambda a: line_indent(a) + "|| item == CraftItem::GlowstoneDust   // GLOWSTONE_DUST"),
            lambda t: insert_after_line(
                t, r"^\s*: item == CraftItem::SpiderEye \? UiTextureTile::SpiderEye\s*$",
                lambda a: line_indent(a) + ": item == CraftItem::GlowstoneDust ? UiTextureTile::GlowstoneDust   // GLOWSTONE_DUST")]),
    ]
    steps.append(("src/main.cpp", [edit_main_kit]))   # optional: only the test kit

    problems = 0
    changed = 0
    for path, edits in steps:
        full = os.path.join(root, path)
        if not os.path.isfile(full):
            print("[MISSING ] %s" % path)
            problems += 1
            continue
        with open(full, encoding="utf-8", newline="") as handle:
            text = handle.read()
        if ITEM in text:
            print("[done    ] %s: already has %s" % (path, ITEM))
            continue
        crlf = "\r\n" in text
        if crlf:
            text = text.replace("\r\n", "\n")
        notes = []
        failed = None
        for edit in edits:
            result, note = edit(text)
            if result is None:
                failed = note or "edit failed"
                break
            text = result
            if note:
                notes.append(note)
        if failed:
            tag = "[skipped ]" if path == "src/main.cpp" else "[CONFLICT]"
            print("%s %s: %s" % (tag, path, failed))
            if tag == "[CONFLICT]":
                problems += 1
            continue
        if crlf:
            text = text.replace("\n", "\r\n")
        if dry_run:
            print("[would   ] %s %s" % (path, ("(" + ", ".join(notes) + ")") if notes else ""))
            continue
        backup = full + SUFFIX
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        with open(full, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
        print("[patched ] %s %s" % (path, ("(" + ", ".join(notes) + ")") if notes else ""))
        changed += 1
    return changed, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=".", help="project root (default: current folder)")
    parser.add_argument("--dry-run", action="store_true", help="change nothing, only report")
    args = parser.parse_args()
    root = os.path.abspath(args.root)
    if not os.path.isfile(os.path.join(root, "src", "main.cpp")):
        sys.exit("src/main.cpp not found: run this from the project root or pass --root.")
    changed, problems = run(root, args.dry_run)
    print()
    if args.dry_run:
        print("Dry run finished: nothing was changed.")
    else:
        print("%d file(s) changed. Backups end with %s" % (changed, SUFFIX))
    if problems:
        print("%d file(s) need attention (see above); send me those lines." % problems)
        sys.exit(1)
    print("Now run your build (cbuild).")


if __name__ == "__main__":
    main()
