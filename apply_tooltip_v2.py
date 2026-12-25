#!/usr/bin/env python3
"""
apply_tooltip_v2.py   (run after apply_enchanting_ui_v2.py)

Item tooltips like the game:
  * the name of an enchanted tool / armor is aqua, an enchanted book's name is yellow
    (also the item name above the hotbar)
  * every enchantment is on its own gray line (Unbreaking III, Efficiency V, Mending ...),
    then the durability line
How: addText / textWidth understand '\\n' (new line, 10 GUI px) and a colour marker
(char 0x01 + one letter: b aqua, e yellow, d light purple, c red, 7 gray, f white), so
all the tooltip code of every screen keeps working unchanged.

Usage: python apply_tooltip_v2.py [path/to/src] [--dry-run]
Backups: *.bak_tooltip_v2. Safe to run twice.
"""
import re
import shutil
import sys
from pathlib import Path

MARKER = "ENCHANT_TOOLTIP_V2"


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"[FAIL] {label}: expected 1 match, found {count}")
    return text.replace(old, new, 1)


# --------------------------------------------------------------------------- header
def patch_hpp(text):
    if MARKER in text:
        return text
    return replace_once(
        text,
        "    float textWidth(const std::string& text, float scale) const;\n",
        "    float textWidth(const std::string& text, float scale) const;\n"
        "    // ENCHANT_TOOLTIP_V2: one line of plain text (addText / textWidth split lines and colours)\n"
        "    void addTextLine(float x, float y, const char* text, float scale,\n"
        "                     float red, float green, float blue, bool shadow);\n"
        "    float textWidthLine(const std::string& text, float scale) const;\n",
        "InventoryUI.hpp declarations")


# --------------------------------------------------------------------------- cpp
HELPERS = r'''// ENCHANT_TOOLTIP_V2: tooltips like the game. Text may hold '\n' (new line) and a colour
// marker: the char 0x01 followed by one letter (b aqua, e yellow, d light purple, c red,
// 7 gray, f white) that colours the rest of its line.
std::string tooltipColorPrefix(char code) {
    return std::string(1, '\x01') + code;
}

bool tooltipColor(char code, float& red, float& green, float& blue) {
    switch (code) {
    case 'b': red = 0.333f; green = 1.0f; blue = 1.0f; return true;
    case 'e': red = 1.0f; green = 1.0f; blue = 0.333f; return true;
    case 'd': red = 1.0f; green = 0.333f; blue = 1.0f; return true;
    case 'c': red = 1.0f; green = 0.333f; blue = 0.333f; return true;
    case '7': red = 0.667f; green = 0.667f; blue = 0.667f; return true;
    case 'f': red = 1.0f; green = 1.0f; blue = 1.0f; return true;
    default: return false;
    }
}

// Number of lines of a tooltip text (0 for an empty text).
int tooltipLineCount(const std::string& text) {
    if (text.empty()) return 0;
    return 1 + static_cast<int>(std::count(text.begin(), text.end(), '\n'));
}

// The name shown in a tooltip: aqua when the item is enchanted, yellow for an enchanted book.
std::string tooltipItemName(const ItemStack& item) {
    std::string name = itemDisplayName(item);
    if (name.empty()) return name;
    if (item.isCraftItem() && item.craftItem == CraftItem::EnchantedBook) {
        return tooltipColorPrefix('e') + name;
    }
    if (stackHasEnchantments(item)) return tooltipColorPrefix('b') + name;
    return name;
}

// Enchantments (one gray line each), then the durability: the lines under the item name.
std::string durabilityTooltip(const ItemStack& item) {
    int maximum = 0;
    bool hasDurability = false;
    if (item.isTool()) {
        const ToolDefinition* definition = toolDefinition(item.tool);
        maximum = definition != nullptr ? definition->maximumDurability : 0;
        hasDurability = true;
    } else if (item.isArmor()) {
        maximum = armorMaximumDurability(item.armor);
        hasDurability = true;
    } else if (item.isCraftItem() && item.craftItem == CraftItem::FlintAndSteel) {
        maximum = 64;
        hasDurability = true;
    } else if (item.isCraftItem() && item.craftItem == CraftItem::Bow) {   // BOW_BAR
        maximum = 384;
        hasDurability = true;
    }

    std::string result;
    const auto addLine = [&result](const std::string& line) {
        if (!result.empty()) result += '\n';
        result += line;
    };
    static constexpr const char* Roman[] = {"", "I", "II", "III", "IV", "V"};
    const auto enchantment = [&addLine](const char* name, int level) {
        if (level <= 0) return;
        addLine(std::string(name) + ' ' + Roman[std::min(level, 5)]);
    };
    enchantment("Unbreaking", item.unbreakingLevel);
    enchantment("Efficiency", item.efficiencyLevel);
    if (item.mending) addLine("Mending");
    static constexpr const char* EnchantmentNames[] = {
        "Fortune", "Silk Touch", "Sharpness", "Protection", "Power",
        "Fire Aspect", "Knockback"
    };
    for (std::size_t index = 0; index < item.extraEnchantments.size(); ++index) {
        enchantment(EnchantmentNames[index], item.extraEnchantments[index]);
    }
    if (hasDurability) {
        addLine("Durability: " + std::to_string(item.durability)
                + "/" + std::to_string(maximum));
    }
    return result;
}
'''

WRAPPERS = r'''// ENCHANT_TOOLTIP_V2: '\n' starts a new line 10 GUI px lower; a colour marker (see
// tooltipColor) recolours the rest of its line. Plain text takes the single-line path.
void InventoryUI::addText(float x, float y, const char* text, float scale,
                          float red, float green, float blue, bool shadow) {
    if (text == nullptr) return;
    float lineY = y;
    const char* cursor = text;
    while (true) {
        const char* end = cursor;
        while (*end != '\0' && *end != '\n') ++end;
        const char* begin = cursor;
        float lineRed = red;
        float lineGreen = green;
        float lineBlue = blue;
        if (end - begin >= 2 && *begin == '\x01') {
            tooltipColor(begin[1], lineRed, lineGreen, lineBlue);
            begin += 2;
        }
        if (end > begin) {
            const std::string line(begin, end);
            addTextLine(x, lineY, line.c_str(), scale, lineRed, lineGreen, lineBlue, shadow);
        }
        if (*end == '\0') break;
        cursor = end + 1;
        lineY += 10.0f * scale;
    }
}

float InventoryUI::textWidth(const std::string& text, float scale) const {
    float widest = 0.0f;
    std::size_t from = 0;
    while (true) {
        const std::size_t end = text.find('\n', from);
        std::string line = text.substr(from, end == std::string::npos ? std::string::npos : end - from);
        if (line.size() >= 2 && line[0] == '\x01') line.erase(0, 2);
        widest = std::max(widest, textWidthLine(line, scale));
        if (end == std::string::npos) break;
        from = end + 1;
    }
    return widest;
}

'''


def patch_cpp(text):
    if MARKER in text:
        return text
    # 1) helpers replace the old durabilityTooltip
    start = text.find("std::string durabilityTooltip(const ItemStack& item) {")
    if start < 0 or text.count("std::string durabilityTooltip(const ItemStack& item) {") != 1:
        raise SystemExit("[FAIL] durabilityTooltip not found exactly once")
    end = text.find("\n}\n", start)
    text = text[:start] + HELPERS.rstrip("\n") + "\n" + text[end + 3:]

    # 2) addText / textWidth become the multi-line wrappers
    text = replace_once(
        text,
        "void InventoryUI::addText(float x, float y, const char* text, float scale,\n"
        "                          float red, float green, float blue, bool shadow) {\n"
        "    if (text == nullptr) return;\n"
        "    if (assets != nullptr && assets->hasFont()) {\n",
        WRAPPERS
        + "void InventoryUI::addTextLine(float x, float y, const char* text, float scale,\n"
        "                              float red, float green, float blue, bool shadow) {\n"
        "    if (text == nullptr) return;\n"
        "    if (assets != nullptr && assets->hasFont()) {\n",
        "addText definition")
    # textWidth wrapper is already inside WRAPPERS; rename the old definition
    text = replace_once(
        text,
        "float InventoryUI::textWidth(const std::string& text, float scale) const {\n"
        "    if (assets == nullptr || !assets->hasFont()) {\n",
        "float InventoryUI::textWidthLine(const std::string& text, float scale) const {\n"
        "    if (assets == nullptr || !assets->hasFont()) {\n",
        "textWidth definition")

    # 3) every tooltip: height by line count, name through tooltipItemName
    box_old = "(second.empty() ? 1.0f : 2.0f) * lineAdvance"
    boxes = text.count(box_old)
    if boxes == 0:
        raise SystemExit("[FAIL] tooltip box height expression not found")
    text = text.replace(box_old, "static_cast<float>(1 + tooltipLineCount(second)) * lineAdvance")
    text, names = re.subn(r"\bfirst = itemDisplayName\(hovered\);", "first = tooltipItemName(hovered);", text)
    text, names2 = re.subn(r"const std::string name = itemDisplayName\(hovered\);",
                           "const std::string name = tooltipItemName(hovered);", text)

    # 4) the item name above the hotbar
    text = replace_once(
        text,
        "        const char* label = inventory.selectedStack().empty()\n"
        "            ? nullptr : itemDisplayName(inventory.selectedStack());\n",
        "        const std::string labelText = inventory.selectedStack().empty()\n"
        "            ? std::string() : tooltipItemName(inventory.selectedStack());   // ENCHANT_TOOLTIP_V2\n"
        "        const char* label = labelText.empty() ? nullptr : labelText.c_str();\n",
        "hotbar label")

    # 5) the tooltip of the enchanting screen (enchanting_ui_v2)
    old_item = ("            tooltipLines.push_back({itemDisplayName(tooltipItem), 1.0f, 1.0f, 1.0f});\n"
                "            const std::string second = durabilityTooltip(tooltipItem);\n"
                "            if (!second.empty()) tooltipLines.push_back({second, 1.0f, 1.0f, 1.0f});\n")
    new_item = ("            tooltipLines.push_back({tooltipItemName(tooltipItem), 1.0f, 1.0f, 1.0f});\n"
                "            const std::string rest = durabilityTooltip(tooltipItem);\n"
                "            for (std::size_t from = 0; !rest.empty() && from <= rest.size();) {\n"
                "                const std::size_t lineEnd = rest.find('\\n', from);\n"
                "                tooltipLines.push_back({rest.substr(from, lineEnd == std::string::npos\n"
                "                    ? std::string::npos : lineEnd - from), 0.667f, 0.667f, 0.667f});\n"
                "                if (lineEnd == std::string::npos) break;\n"
                "                from = lineEnd + 1;\n"
                "            }\n")
    enchant_screen = old_item in text
    if enchant_screen:
        text = text.replace(old_item, new_item, 1)
    print(f"  tooltips: {boxes} boxes, {names + names2} names recoloured, "
          f"enchanting screen {'patched' if enchant_screen else 'not found (skipped)'}")
    return text


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    src = Path(args[0]) if args else Path("src")
    jobs = [("InventoryUI.hpp", patch_hpp), ("InventoryUI.cpp", patch_cpp)]
    results = {}
    for name, fn in jobs:
        path = src / name
        if not path.is_file():
            raise SystemExit(f"[FAIL] not found: {path}")
        original = path.read_text(encoding="utf-8")
        patched = fn(original)
        if patched == original:
            print(f"[skip] {name}: already patched")
        else:
            results[path] = (original, patched)
    for path, (original, patched) in results.items():
        if dry:
            print(f"[dry-run] {path.name}: OK")
            continue
        shutil.copyfile(path, str(path) + ".bak_tooltip_v2")
        path.write_text(patched, encoding="utf-8")
        print(f"[ok] patched {path}")


if __name__ == "__main__":
    main()
