#!/usr/bin/env python3
"""Golden Apple and the Absorption effect.

  * Craft: an apple in the middle and 8 gold ingots around it (3x3).
  * Eat it (hold the right mouse button): 4 hunger, 9.6 saturation, Regeneration II for 5 s
    and Absorption I for 2 minutes. It can be eaten even with a full hunger bar.
  * Absorption = 4 extra golden hearts (2 hearts) that take damage before your health, never
    regenerate and disappear when the effect ends. They are drawn in a row above the
    normal hearts; the armor row moves one row up, like vanilla.
  * New item CraftItem::GoldenApple (icon assets/textures/items/golden_apple.png), new effect
    EffectType::Absorption (icon assets/textures/gui/absorption.png), the golden hearts are
    gui/goldheart_2.png (full) and gui/goldheart_1.png (half).
  * Poisonous Potato now poisons you 60% of the time instead of always (wiki), if you did
    not change that case yourself.

Like add_glowstone_dust.py, it does not depend on the lines around a change: it looks for
ONE reference line in each file and puts the new lines next to it. Item id, icon tile and the
new effect's slot in the POTION_FX table are computed from your own files.

Run it from the project root, then build:

    python3 add_golden_apple.py --dry-run
    python3 add_golden_apple.py

A file that already has the change is skipped. Backups: <name>.before_golden_apple
"""
import argparse
import os
import re
import shutil
import sys

SUFFIX = ".before_golden_apple"
ITEM = "GoldenApple"
TAG = "GOLDEN_APPLE"


def line_indent(line):
    return line[:len(line) - len(line.lstrip())]


def insert_after_line(text, pattern, make_new_line, flags=0):
    lines = text.split("\n")
    hits = [i for i, line in enumerate(lines) if re.search(pattern, line, flags)]
    if len(hits) != 1:
        return None, "reference line found %d times (needed once): %s" % (len(hits), pattern)
    lines.insert(hits[0] + 1, make_new_line(lines[hits[0]]))
    return "\n".join(lines), None


def insert_before_line(text, pattern, make_new_line):
    lines = text.split("\n")
    hits = [i for i, line in enumerate(lines) if re.search(pattern, line)]
    if len(hits) != 1:
        return None, "reference line found %d times (needed once): %s" % (len(hits), pattern)
    lines.insert(hits[0], make_new_line(lines[hits[0]]))
    return "\n".join(lines), None


def replace_text(text, old, new, expected=1):
    if text.count(old) != expected:
        return None, "text found %d times (needed %d): %s" % (text.count(old), expected, old.strip()[:70])
    return text.replace(old, new), None


def chain(text, *edits):
    notes = []
    for edit in edits:
        result, note = edit(text)
        if result is None:
            return None, note
        text = result
        if note:
            notes.append(note)
    return text, ", ".join(notes) if notes else None


# ---------------------------------------------------------------- item and icon
def edit_inventory_hpp(text):
    start = text.find("enum class CraftItem")
    if start < 0:
        return None, "enum class CraftItem not found"
    match = re.compile(r"^(\s*)Count\s*=\s*(\d+)\s*$", re.M).search(text, start)
    if not match:
        return None, "'Count = N' not found in the CraftItem enum"
    indent, number = match.group(1), int(match.group(2))
    new = "%s%s = %d,   // %s\n%sCount = %d" % (indent, ITEM, number, TAG, indent, number + 1)
    return text[:match.start()] + new + text[match.end():], "item id %d" % number


def edit_tile_enum(text):
    start = text.find("enum class UiTextureTile")
    if start < 0:
        return None, "enum class UiTextureTile not found"
    end = text.find("};", start)
    body = text[text.find("{", start) + 1:end]
    index = len([n for n in re.sub(r"//[^\n]*", "", body).split(",") if n.strip()])
    lines = text[:end].rstrip().split("\n")
    for position in range(len(lines) - 1, -1, -1):
        code = lines[position].split("//")[0].rstrip()
        if code.strip():
            if not code.endswith(","):
                lines[position] = code + "," + lines[position][len(code):]
            break
    lines.append("    %s   // %s: tile %d" % (ITEM, TAG, index))
    return "\n".join(lines) + "\n" + text[end:], "icon tile %d" % index


# ---------------------------------------------------------------- the Absorption effect
def edit_status_effects(text):
    start = text.find("enum class EffectType")
    if start < 0:
        return None, "enum class EffectType not found"
    match = re.compile(r"^(\s*)Count\s*$", re.M).search(text, start)
    if not match:
        return None, "'Count' not found in the EffectType enum"
    indent = match.group(1)
    text = text[:match.start()] + indent + "Absorption,\n" + indent + "Count" + text[match.end():]
    return insert_before_line(
        text, r'^\s*default: return \{"", true\};',
        lambda a: line_indent(a) + 'case EffectType::Absorption: return {"Absorption", true};')


def edit_main_table(text):
    """POTION_FX: one more effect type, one more colour row."""
    pattern = re.compile(r"(static_assert\(StatusEffects::TypeCount == )(\d+)(,)")
    match = pattern.search(text)
    if not match:
        return None, "the POTION_FX static_assert on StatusEffects::TypeCount was not found"
    count = int(match.group(2))
    text = pattern.sub(lambda m: m.group(1) + str(count + 1) + m.group(3), text, count=1)
    text, error = replace_text(text, "EffectColors[%d][3]" % count, "EffectColors[%d][3]" % (count + 1))
    if text is None:
        return None, error
    start = text.find("EffectColors[%d][3]" % (count + 1))
    close = re.compile(r"\n[ \t]*\};").search(text, start)
    rows = text[start:close.start()].rstrip().split("\n")
    row_indent = line_indent(rows[-1])
    new_row = "\n%s{0.15f, 0.32f, 0.65f},   // Absorption" % row_indent
    return text[:close.start()] + new_row + text[close.start():], None


# ---------------------------------------------------------------- survival rules
def edit_survival_cpp(text):
    steps = [
        lambda t: insert_after_line(t, r"case CraftItem::SpiderEye: return 3\.2f;",
                                    lambda a: line_indent(a) + "case CraftItem::GoldenApple: return 9.6f;   // GOLDEN_APPLE"),
        lambda t: insert_after_line(t, r"case CraftItem::SpiderEye: return 2;",
                                    lambda a: line_indent(a) + "case CraftItem::GoldenApple: return 4;   // GOLDEN_APPLE"),
        lambda t: insert_before_line(t, r"^bool SurvivalStats::damage\(float amount, int armorPoints\) \{",
                                     lambda a: "// GOLDEN_APPLE: foods that can be eaten even with a full hunger bar.\n"
                                               "bool foodAlwaysEdible(CraftItem food) {\n"
                                               "    return food == CraftItem::GoldenApple;\n"
                                               "}\n"),
        lambda t: replace_text(
            t, "    currentHealth = std::max(0.0f, currentHealth - applied);\n",
            "    // ABSORPTION: the extra golden hearts take the damage first.\n"
            "    const float soaked = std::min(currentAbsorption, applied);\n"
            "    currentAbsorption -= soaked;\n"
            "    currentHealth = std::max(0.0f, currentHealth - (applied - soaked));\n", expected=2),
        lambda t: replace_text(
            t, "if (nutrition <= 0 || currentHunger >= MaximumHunger) return false;",
            "if (nutrition <= 0 || (currentHunger >= MaximumHunger && !foodAlwaysEdible(food))) return false;"),
        lambda t: replace_text(
            t, "    starvationTimer = 0.0f;\n    return true;\n}\n\nfloat SurvivalStats::heal(",
            "    starvationTimer = 0.0f;\n"
            "    if (food == CraftItem::GoldenApple) {   // ABSORPTION I: 4 extra health\n"
            "        currentAbsorption = std::max(currentAbsorption, 4.0f);\n"
            "    }\n    return true;\n}\n\nfloat SurvivalStats::heal("),
        lambda t: replace_text(
            t, "if (slot >= Inventory::SlotCount || currentHunger >= MaximumHunger) return false;",
            "if (slot >= Inventory::SlotCount) return false;"),
        lambda t: insert_after_line(t, r"const CraftItem food = stack\.craftItem;",
                                    lambda a: line_indent(a) + "if (currentHunger >= MaximumHunger && !foodAlwaysEdible(food)) return false;"),
    ]
    return chain(text, *steps)


def edit_survival_hpp(text):
    return chain(
        text,
        lambda t: insert_after_line(
            t, r"^\s*float saturation\(\) const",
            lambda a: line_indent(a) + "// ABSORPTION: extra golden hearts; they take damage before health does.\n"
                      + line_indent(a) + "float absorption() const { return currentAbsorption; }\n"
                      + line_indent(a) + "void setAbsorption(float amount) { currentAbsorption = amount > 0.0f ? amount : 0.0f; }"),
        lambda t: insert_after_line(
            t, r"^\s*float currentSaturation\{",
            lambda a: line_indent(a) + "float currentAbsorption{0.0f};   // ABSORPTION"),
        lambda t: insert_after_line(
            t, r"^int foodNutrition\(CraftItem food\);",
            lambda a: "// Foods that can be eaten even with a full hunger bar (the golden apple).\nbool foodAlwaysEdible(CraftItem food);"))


def edit_food_effects(text):
    def poisonous_potato(t):
        old = "    case CraftItem::PoisonousPotato:\n        effects.add(EffectType::Poison, 5.0f, 0);\n"
        new = "    case CraftItem::PoisonousPotato:   // wiki: 60% chance\n        if (roll() < 0.6f) effects.add(EffectType::Poison, 5.0f, 0);\n"
        return (t.replace(old, new, 1), None) if old in t else (t, None)   # optional
    return chain(
        text,
        lambda t: insert_before_line(
            t, r"^\s*default:\s*$",
            lambda a: "    case CraftItem::GoldenApple:   // GOLDEN_APPLE\n"
                      "        effects.add(EffectType::Regeneration, 5.0f, 1);   // Regeneration II\n"
                      "        effects.add(EffectType::Absorption, 120.0f, 0);   // Absorption I\n"
                      "        break;"),
        poisonous_potato)


# ---------------------------------------------------------------- recipe
def edit_crafting_hpp(text):
    start = text.find("enum class CraftRecipeId")
    if start < 0:
        return None, "enum class CraftRecipeId not found"
    match = re.compile(r"^(\s*)Count\s*$", re.M).search(text, start)
    if not match:
        return None, "'Count' not found in the CraftRecipeId enum"
    return (text[:match.start()] + "    GoldenApple,   // GOLDEN_APPLE\n" + match.group(1) + "Count"
            + text[match.end():]), None


def append_to_array(text, declaration, entry):
    start = text.find(declaration)
    if start < 0:
        return None, "array '%s' not found" % declaration
    close = text.find("\n}};", start)
    if close < 0:
        return None, "end of array '%s' not found" % declaration
    before = text[:close].rstrip()
    if not before.endswith(","):
        before += ","
    return before + "\n" + entry + text[close:], None


def edit_crafting_cpp(text):
    ring = "{Block::Air, CraftItem::GoldIngot, 1}"
    recipe = ("    // GOLDEN_APPLE: an apple surrounded by eight gold ingots.\n"
              "    {CraftRecipeId::GoldenApple, \"Golden Apple\",\n"
              "     {Block::Air, CraftItem::GoldIngot, 8},\n"
              "     {Block::Air, CraftItem::Apple, 1}, CraftItem::GoldenApple,\n"
              "     ToolType::None, 1}")
    pattern = ("    // GOLDEN_APPLE: gold ingots surround one apple.\n"
               "    {3, 3, false, true,\n"
               "     {%s, %s, %s,\n"
               "      %s, {Block::Air, CraftItem::Apple, 1}, %s,\n"
               "      %s, %s, %s}}" % ((ring,) * 8))
    return chain(
        text,
        lambda t: append_to_array(t, "Recipes{{", recipe),
        lambda t: append_to_array(t, "Patterns{{", pattern))


# ---------------------------------------------------------------- icons, HUD, main
def edit_ui_assets_hpp(text):
    return insert_after_line(
        text, r"^\s*GLuint nauseaEffectIcon\{0\};",
        lambda a: line_indent(a) + "GLuint absorptionEffectIcon{0};      // gui/absorption.png\n"
                  + line_indent(a) + "GLuint absorptionHeartFull{0};      // gui/goldheart_2.png\n"
                  + line_indent(a) + "GLuint absorptionHeartHalf{0};      // gui/goldheart_1.png")


def edit_ui_assets_cpp(text):
    return chain(
        text,
        lambda t: insert_after_line(
            t, r'directory \+ "/gui/nausea\.png"\}\);',
            lambda a: '    assets.absorptionEffectIcon = loadFirstTexture("absorption.png", {\n'
                      '        directory + "/gui/absorption.png"});\n'
                      '    assets.absorptionHeartFull = loadFirstTexture("goldheart_2.png", {\n'
                      '        directory + "/gui/goldheart_2.png"});\n'
                      '    assets.absorptionHeartHalf = loadFirstTexture("goldheart_1.png", {\n'
                      '        directory + "/gui/goldheart_1.png"});'),
        lambda t: replace_text(
            t, "assets.heartFull, assets.heartHalf,",
            "assets.absorptionEffectIcon, assets.absorptionHeartFull, assets.absorptionHeartHalf,\n"
            "                               assets.heartFull, assets.heartHalf,"))


def edit_inventory_ui(text):
    absorption_row = (
        "    if (survival.absorption() > 0.0f) {   // ABSORPTION: golden hearts above the health row\n"
        "        drawBar(healthX, armorY, survival.absorption(),\n"
        "                assets == nullptr ? 0 : assets->absorptionHeartFull,\n"
        "                assets == nullptr ? 0 : assets->absorptionHeartHalf,\n"
        "                assets == nullptr ? 0 : assets->heartEmpty,\n"
        "                std::array<GLuint, 3>{}, 0.95f, 0.78f, 0.10f, 0, 0, false, nullptr, true);\n"
        "    }")
    return chain(
        text,
        lambda t: insert_after_line(
            t, r"^\s*\|\| item == CraftItem::SpiderEye\s*$",
            lambda a: line_indent(a) + "|| item == CraftItem::GoldenApple   // GOLDEN_APPLE"),
        lambda t: insert_after_line(
            t, r"^\s*: item == CraftItem::SpiderEye \? UiTextureTile::SpiderEye\s*$",
            lambda a: line_indent(a) + ": item == CraftItem::GoldenApple ? UiTextureTile::GoldenApple   // GOLDEN_APPLE"),
        lambda t: insert_after_line(
            t, r"case EffectType::Nausea: return assets\.nauseaEffectIcon;",
            lambda a: line_indent(a) + "case EffectType::Absorption: return assets.absorptionEffectIcon;"),
        # the heart bar: a flag that skips the empty hearts, and the container only under real ones
        lambda t: replace_text(
            t, "const std::array<float, 10>* yOffsets = nullptr) {",
            "const std::array<float, 10>* yOffsets = nullptr,\n                             bool skipEmpty = false) {"),
        lambda t: replace_text(
            t, "            if (emptyTexture != 0) {\n                appendQuad(containerVertices,",
            "            if (emptyTexture != 0 && !(skipEmpty && kind == 2)) {\n                appendQuad(containerVertices,"),
        lambda t: replace_text(
            t, "if (kind == 2 && emptyTexture != 0) continue;",
            "if (kind == 2 && (emptyTexture != 0 || skipEmpty)) continue;"),
        # the golden row sits where the armor row was; the armor moves one row up
        lambda t: insert_after_line(
            t, r"^\s*const float armorY = rowY - iconSize - unit;",
            lambda a: line_indent(a) + "const float armorRowY = armorY - (survival.absorption() > 0.0f ? iconSize + unit : 0.0f);   // ABSORPTION"),
        lambda t: replace_text(
            t, "drawBar(healthX, armorY, static_cast<float>(std::clamp(armorPoints, 0, 20)),",
            "drawBar(healthX, armorRowY, static_cast<float>(std::clamp(armorPoints, 0, 20)),"),
        lambda t: insert_after_line(t, r"^\s*false, &heartOffsets\);", lambda a: absorption_row))


def edit_main(text):
    def kit(t):
        for old in ("CraftItem::GlowstoneDust}) {",
                    "CraftItem::RabbitFoot, CraftItem::Pufferfish}) {"):
            if t.count(old) == 1:
                head = old[:-len("}) {")]
                return t.replace(old, head + ",\n                                      CraftItem::GoldenApple}) {", 1), None
        return t, None   # optional

    return chain(
        text,
        lambda t: insert_after_line(
            t, r"^\s*statusEffects\.update\(deltaTime\);\s*$",
            lambda a: line_indent(a) + "if (!statusEffects.active(EffectType::Absorption)) {   // ABSORPTION\n"
                      + line_indent(a) + "    survival.setAbsorption(0.0f);   // the extra hearts go with the effect\n"
                      + line_indent(a) + "}"),
        edit_main_table,
        kit)


def build_steps():
    def with_item(extra):
        return extra

    def item_edit(function):
        return function

    return [
        ("src/Inventory.hpp", edit_inventory_hpp, ITEM),
        ("src/Inventory.cpp", lambda t: insert_after_line(
            t, r"case CraftItem::SpiderEye: return \"Spider Eye\"",
            lambda a: line_indent(a) + 'case CraftItem::GoldenApple: return "Golden Apple";   // GOLDEN_APPLE'), ITEM),
        ("src/TextureAtlas.hpp", edit_tile_enum, ITEM),
        ("src/TextureAtlas.cpp", lambda t: chain(
            t,
            lambda x: insert_after_line(
                x, r"Fermented spider eye tiles must fit the UI atlas",
                lambda a: "static_assert(static_cast<int>(UiTextureTile::GoldenApple)\n"
                          "                  < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,\n"
                          '              "Golden apple tile must fit the UI atlas (raise UiRows first)");'),
            lambda x: insert_after_line(
                x, r"UiTextureTile::SpiderEye\), \"spider_eye\.png\"",
                lambda a: line_indent(a) + '{static_cast<int>(UiTextureTile::GoldenApple), "golden_apple.png"},   // GOLDEN_APPLE')), ITEM),
        ("src/DroppedItems.cpp", lambda t: chain(
            t,
            lambda x: insert_after_line(
                x, r"case CraftItem::SpiderEye: return static_cast<int>\(UiTextureTile::SpiderEye\)",
                lambda a: line_indent(a) + "case CraftItem::GoldenApple: return static_cast<int>(UiTextureTile::GoldenApple);   // GOLDEN_APPLE"),
            lambda x: insert_after_line(
                x, r"\{CraftItem::SpiderEye, \{\"spider_eye\"\}\},",
                lambda a: line_indent(a) + '{CraftItem::GoldenApple, {"golden_apple"}},')), ITEM),
        ("src/HandRenderer.hpp", lambda t: insert_after_line(
            t, r"case CraftItem::SpiderEye: return static_cast<int>\(UiTextureTile::SpiderEye\)",
            lambda a: line_indent(a) + "case CraftItem::GoldenApple: return static_cast<int>(UiTextureTile::GoldenApple);   // GOLDEN_APPLE"), ITEM),
        ("src/InventoryUI.cpp", edit_inventory_ui, ITEM),
        ("src/StatusEffects.hpp", edit_status_effects, "Absorption"),
        ("src/UiAssets.hpp", edit_ui_assets_hpp, "absorptionEffectIcon"),
        ("src/UiAssets.cpp", edit_ui_assets_cpp, "absorptionEffectIcon"),
        ("src/SurvivalStats.hpp", edit_survival_hpp, "currentAbsorption"),
        ("src/SurvivalStats.cpp", edit_survival_cpp, "currentAbsorption"),
        ("src/FoodEffects.hpp", edit_food_effects, ITEM),
        ("src/Crafting.hpp", edit_crafting_hpp, ITEM),
        ("src/Crafting.cpp", edit_crafting_cpp, ITEM),
        ("src/main.cpp", edit_main, "Absorption"),
    ]


def run(root, dry_run):
    problems = 0
    changed = 0
    for path, edit, marker in build_steps():
        full = os.path.join(root, path)
        if not os.path.isfile(full):
            print("[MISSING ] %s" % path)
            problems += 1
            continue
        with open(full, encoding="utf-8", newline="") as handle:
            text = handle.read()
        if marker in text:
            print("[done    ] %s: already has %s" % (path, marker))
            continue
        crlf = "\r\n" in text
        if crlf:
            text = text.replace("\r\n", "\n")
        result, note = edit(text)
        if result is None:
            print("[CONFLICT] %s: %s" % (path, note))
            problems += 1
            continue
        if crlf:
            result = result.replace("\n", "\r\n")
        detail = " (%s)" % note if note else ""
        if dry_run:
            print("[would   ] %s%s" % (path, detail))
            continue
        backup = full + SUFFIX
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        with open(full, "w", encoding="utf-8", newline="") as handle:
            handle.write(result)
        print("[patched ] %s%s" % (path, detail))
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
