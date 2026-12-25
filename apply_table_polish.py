#!/usr/bin/env python3
"""
apply_table_polish.py   (run after the other apply_*enchant* scripts)

  * Shift+click on a stack of the inventory while the enchanting table is open: lapis goes to
    the lapis slot (up to 64), a tool / armor / book / bow goes to the item slot (one at a time)
    when that slot is free. Anything else moves inside the inventory as before.
  * Shift+click on a table slot sends its stack back to the inventory (the old code could never
    run: it looked for an inventory slot under a cursor that was over the table).
  * Closing the screen gives the items of the table back to the player (what does not fit in the
    inventory is dropped), like the game. Before they stayed inside the table.
  * Enchanted items lying on the ground glow: the world shader got a glint pass (same maths as
    the inventory and the hand), DroppedItems::draw draws it over enchanted voxel items, and main
    passes uiAssets.enchantedGlintItem.

Usage: python apply_table_polish.py [src] [--dry-run]     Backups: *.bak_table_polish. Safe to run twice.
"""
import shutil
import sys
from pathlib import Path


import re

# The code is matched token by token, so it does not matter how the file is formatted
# (line breaks, indentation, `&&` at the start or the end of a line, `else` on its own line).
_GAP = r"(?:\s|//[^\n]*\n)*"
_GAP_REQUIRED = r"(?:\s|//[^\n]*\n)+"
_TOKEN = re.compile(r'[A-Za-z_]\w*|\d[\w.]*|"(?:\\.|[^"\\])*"|[^\s\w]')


def _pattern(anchor):
    anchor = re.sub(r"//[^\n]*", "", anchor)
    tokens = _TOKEN.findall(anchor)
    parts = []
    for index, token in enumerate(tokens):
        if index:
            previous = tokens[index - 1]
            word_before = previous[-1].isalnum() or previous[-1] == "_"
            word_after = token[0].isalnum() or token[0] == "_"
            parts.append(_GAP_REQUIRED if word_before and word_after else _GAP)
        parts.append(re.escape(token))
    return "".join(parts)


def _regex(anchor):
    return re.compile(r"(?m)^[ \t]*" + _pattern(anchor))


def find_one(text, anchor, label, start=0):
    matches = list(_regex(anchor).finditer(text, start))
    if len(matches) != 1:
        raise SystemExit(f"[FAIL] {label}: expected 1 match, found {len(matches)}")
    return matches[0]


def replace_once(text, old, new, label):
    match = find_one(text, old, label)
    if new.endswith("\n") and text[match.end():match.end() + 1] == "\n":
        new = new[:-1]
    return text[:match.start()] + new + text[match.end():]


def insert_before(text, anchor, new, label):
    match = find_one(text, anchor, label)
    return text[:match.start()] + new + text[match.start():]


# ------------------------------------------------------------------ main.cpp
SHIFT_START = (
    "if (shiftDown && carried.empty()) {"
    "    const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight, cursorX, cursorY, true, false);"
    "    if (slot >= 0) {"
    "        const std::size_t index = static_cast<std::size_t>(slot);"
    "        const ItemStack stack = inventory.slot(index);"
    "        if (accepted(stack)")
SHIFT_END = (
    "} else if (carried.empty()) {"
    "    if (leftClicked) placeCarried(target, carried);"
    "    else splitCarried(target, carried);"
    "} else if (accepted(carried)")

SHIFT_TABLE_NEW = (
    "                        if (shiftDown && carried.empty()) {\n"
    "                            // ENCHANT_SHIFT: shift-click on a table slot sends its stack back\n"
    "                            // to the inventory (what does not fit stays in the slot).\n"
    "                            if (!target.empty()) {\n"
    "                                ItemStack moving = target;\n"
    "                                insertStack(inventory, moving);\n"
    "                                target = moving;\n"
    "                            }\n")

SHIFT_INVENTORY_OLD = "if (shiftStoneIntoInput) {"
SHIFT_INVENTORY_NEW = r'''                        // ENCHANT_SHIFT: shift-click on a stack of the inventory while the enchanting
                        // table is open: lapis to the lapis slot, one enchantable item to the item slot.
                        bool shiftedIntoTable = false;
                        if (enchantingScreen && shiftDown && carried.empty() && !stack.empty()) {
                            const bool isLapis = stack.isCraftItem()
                                && stack.craftItem == CraftItem::LapisLazuli;
                            const bool enchantable = stack.isTool() || stack.isArmor()
                                || (stack.isCraftItem() && (stack.craftItem == CraftItem::Book
                                    || stack.craftItem == CraftItem::Bow));
                            ItemStack& tableSlot = table.slots[isLapis ? 1 : 0];
                            int amount = 0;
                            if (isLapis && (tableSlot.empty() || (tableSlot.isCraftItem()
                                    && tableSlot.craftItem == CraftItem::LapisLazuli))) {
                                amount = std::min(stack.count,
                                    static_cast<int>(Inventory::MaximumStackSize)
                                        - (tableSlot.empty() ? 0 : tableSlot.count));
                            } else if (!isLapis && enchantable && tableSlot.empty()) {
                                amount = 1;
                            }
                            if (amount > 0) {
                                if (tableSlot.empty()) {
                                    tableSlot = stack;
                                    tableSlot.count = amount;
                                } else tableSlot.count += amount;
                                ItemStack remainder = stack;
                                remainder.count -= amount;
                                if (remainder.count <= 0) remainder = {};
                                inventory.setSlot(index, remainder);
                                shiftedIntoTable = true;
                            }
                        }
                        if (shiftedIntoTable) {
                            // done: the stack moved into the table
                        } else if (shiftStoneIntoInput) {
'''

CLOSE_OLD = "inventoryOpen = false; craftingOpen = false; if (nautilusScreen != nullptr) {"
CLOSE_NEW = r'''        if (enchantingScreen && stonecutterOpen) {   // ENCHANT_CLOSE: the table gives its items back
            ChestState& tableState = chests.open(stonecutterX, stonecutterY, stonecutterZ);
            for (std::size_t slot = 0; slot < 2; ++slot) {
                ItemStack moving = tableState.slots[slot];
                tableState.slots[slot] = {};
                if (moving.empty()) continue;
                if (!insertStack(inventory, moving)) dropStack(moving);   // the rest is thrown
            }
        }
'''

DRAW_NETHER_OLD = "droppedItems.draw(program, projection, view, textureAtlas, uiAtlas, true);"
DRAW_NETHER_NEW = ("                    droppedItems.draw(program, projection, view, textureAtlas, uiAtlas, true,\n"
                   "                                      uiAssets.enchantedGlintItem);   // ENCHANT_ITEM_GLINT\n")
DRAW_OLD = "droppedItems.draw(program, projection, view, textureAtlas, uiAtlas);"
DRAW_NEW = ("            droppedItems.draw(program, projection, view, textureAtlas, uiAtlas, false,\n"
            "                              uiAssets.enchantedGlintItem);   // ENCHANT_ITEM_GLINT\n")

SHADER_UNIFORM_OLD = "uniform sampler2D textureAtlas; uniform sampler2D stonecutterSawTexture;"
SHADER_UNIFORM_NEW = ("uniform sampler2D textureAtlas;\n"
                      "uniform sampler2D glintTexture;   // ENCHANT_ITEM_GLINT\n"
                      "uniform int glintPass;\n"
                      "uniform float glintTime;\n"
                      "uniform sampler2D stonecutterSawTexture;\n")
SHADER_MAIN_OLD = ("vec4 texel = texture(textureAtlas, fragmentTextureCoordinates);"
                   "if (texel.a < 0.5) discard;"
                   "bool animatedStonecutterSaw = fragmentTint.a > 2.5;")
SHADER_MAIN_NEW = ("    vec4 texel = texture(textureAtlas, fragmentTextureCoordinates);\n"
                   "    if (texel.a < 0.5) discard;\n"
                   "    if (glintPass != 0) {\n"
                   "        // ENCHANT_ITEM_GLINT: the whole glint texture is added over the item (one glint\n"
                   "        // texel per item pixel, turned by 10 degrees, scrolling), same as the inventory.\n"
                   "        vec2 itemPixel = fragmentTextureCoordinates * vec2(textureSize(textureAtlas, 0));\n"
                   "        vec2 glintUv = itemPixel / 128.0;\n"
                   "        glintUv = vec2(0.98480775 * glintUv.x - 0.17364818 * glintUv.y,\n"
                   "                       0.17364818 * glintUv.x + 0.98480775 * glintUv.y);\n"
                   "        float glintTicks = glintTime * 4000.0;\n"
                   "        glintUv += vec2(-mod(glintTicks, 110000.0) / 110000.0, mod(glintTicks, 30000.0) / 30000.0);\n"
                   "        fragmentColor = vec4(texture(glintTexture, fract(glintUv)).rgb, 0.8);\n"
                   "        return;\n"
                   "    }\n"
                   "    bool animatedStonecutterSaw = fragmentTint.a > 2.5;\n")


def patch_main(text):
    done = [("ENCHANT_SHIFT", "ENCHANT_SHIFT" in text), ("ENCHANT_CLOSE", "ENCHANT_CLOSE" in text),
            ("ENCHANT_ITEM_GLINT", "ENCHANT_ITEM_GLINT" in text)]
    if "ENCHANT_SHIFT" not in text:
        start = find_one(text, SHIFT_START, "table shift block start")
        end = _regex(SHIFT_END).search(text, start.end())
        if end is None:
            raise SystemExit("[FAIL] table shift block end not found")
        text = text[:start.start()] + SHIFT_TABLE_NEW + text[end.start():]
        text = replace_once(text, SHIFT_INVENTORY_OLD, SHIFT_INVENTORY_NEW, "inventory shift")
    if "ENCHANT_CLOSE" not in text:
        text = insert_before(text, CLOSE_OLD, CLOSE_NEW, "closeScreens")
    if "ENCHANT_ITEM_GLINT" not in text:
        text = replace_once(text, DRAW_NETHER_OLD, DRAW_NETHER_NEW, "nether dropped items draw")
        text = replace_once(text, DRAW_OLD, DRAW_NEW, "dropped items draw")
        text = replace_once(text, SHADER_UNIFORM_OLD, SHADER_UNIFORM_NEW, "shader uniforms")
        text = replace_once(text, SHADER_MAIN_OLD, SHADER_MAIN_NEW, "shader glint branch")
    return text


# ------------------------------------------------------------------ DroppedItems
def patch_dropped_hpp(text):
    if "glintTexture" in text:
        return text
    return replace_once(
        text,
        "void draw(GLuint program, const Mat4& projection, const Mat4& view,"
        " GLuint blockAtlas, GLuint uiAtlas, bool netherDimension = false) const;",
        "    // ENCHANT_ITEM_GLINT: glintTexture = enchanted_glint_item.png (0 = no glint)\n"
        "    void draw(GLuint program, const Mat4& projection, const Mat4& view,\n"
        "              GLuint blockAtlas, GLuint uiAtlas, bool netherDimension = false,\n"
        "              GLuint glintTexture = 0) const;\n", "DroppedItems.hpp draw")


GLINT_SETUP = r'''    // ENCHANT_ITEM_GLINT: the world shader draws the glint when glintPass is 1.
    const GLint glintPassLocation = glGetUniformLocation(program, "glintPass");
    const bool glintReady = glintTexture != 0 && glintPassLocation >= 0;
    GLint previousDepthFunction = GL_LESS;
    GLint previousBlendSource = GL_SRC_ALPHA;
    GLint previousBlendDestination = GL_ONE_MINUS_SRC_ALPHA;
    GLint previousBlendSourceAlpha = GL_ONE;
    GLint previousBlendDestinationAlpha = GL_ONE_MINUS_SRC_ALPHA;
    GLboolean blendWasEnabled = GL_FALSE;
    if (glintReady) {
        glUniform1i(glGetUniformLocation(program, "glintTexture"), 1);
        const float glintSeconds = std::fmod(static_cast<float>(
            std::chrono::duration<double>(
                std::chrono::steady_clock::now().time_since_epoch()).count()), 4096.0f);
        glUniform1f(glGetUniformLocation(program, "glintTime"), glintSeconds);
        glGetIntegerv(GL_DEPTH_FUNC, &previousDepthFunction);
        glGetIntegerv(GL_BLEND_SRC_RGB, &previousBlendSource);
        glGetIntegerv(GL_BLEND_DST_RGB, &previousBlendDestination);
        glGetIntegerv(GL_BLEND_SRC_ALPHA, &previousBlendSourceAlpha);
        glGetIntegerv(GL_BLEND_DST_ALPHA, &previousBlendDestinationAlpha);
        blendWasEnabled = glIsEnabled(GL_BLEND);
    }
    const auto enchantedItem = [](const DroppedItem& item) {
        return item.efficiencyLevel != 0 || item.unbreakingLevel != 0 || item.mending
            || item.craftItem == CraftItem::EnchantedBook
            || std::any_of(item.extraEnchantments.begin(), item.extraEnchantments.end(),
                           [](std::uint8_t level) { return level != 0; });
    };
'''

GLINT_PASS = r'''                glDrawArrays(GL_TRIANGLES, 0, voxel->count);
                if (glintReady && enchantedItem(item)) {   // ENCHANT_ITEM_GLINT: same model, glint on top
                    glUniform1i(glintPassLocation, 1);
                    glActiveTexture(GL_TEXTURE1);
                    glBindTexture(GL_TEXTURE_2D, glintTexture);
                    glActiveTexture(GL_TEXTURE0);
                    glEnable(GL_BLEND);
                    glBlendFunc(GL_SRC_ALPHA, GL_ONE);
                    glDepthFunc(GL_LEQUAL);
                    glDrawArrays(GL_TRIANGLES, 0, voxel->count);
                    glDepthFunc(static_cast<GLenum>(previousDepthFunction));
                    glBlendFuncSeparate(static_cast<GLenum>(previousBlendSource),
                                        static_cast<GLenum>(previousBlendDestination),
                                        static_cast<GLenum>(previousBlendSourceAlpha),
                                        static_cast<GLenum>(previousBlendDestinationAlpha));
                    if (!blendWasEnabled) glDisable(GL_BLEND);
                    glUniform1i(glintPassLocation, 0);
                }
'''


def patch_dropped_cpp(text):
    if "ENCHANT_ITEM_GLINT" in text:
        return text
    text = insert_before(text, "#include <cmath>", "#include <chrono>\n", "include chrono")
    text = replace_once(
        text,
        "void DroppedItems::draw(GLuint program, const Mat4& projection, const Mat4& view,"
        " GLuint blockAtlas, GLuint uiAtlas, bool netherDimension) const {"
        " if (dropped.empty()) return; glUseProgram(program);",
        "void DroppedItems::draw(GLuint program, const Mat4& projection, const Mat4& view,\n"
        "                        GLuint blockAtlas, GLuint uiAtlas, bool netherDimension,\n"
        "                        GLuint glintTexture) const {\n"
        "    if (dropped.empty()) return;\n"
        "    glUseProgram(program);\n" + GLINT_SETUP, "DroppedItems.cpp signature")
    return replace_once(
        text,
        "glDrawArrays(GL_TRIANGLES, 0, voxel->count); } continue;",
        GLINT_PASS + "            }\n            continue;\n", "DroppedItems.cpp voxel loop")


def find_unique(src, name):
    matches = [p for p in src.rglob(name) if p.is_file()]
    if len(matches) != 1:
        raise SystemExit(f"[FAIL] expected exactly one {name} under {src}, found {len(matches)}")
    return matches[0]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    src = Path(args[0]) if args else Path("src")
    jobs = [("main.cpp", patch_main), ("DroppedItems.hpp", patch_dropped_hpp),
            ("DroppedItems.cpp", patch_dropped_cpp)]
    results = {}
    for name, fn in jobs:
        path = find_unique(src, name)
        original = path.read_text(encoding="utf-8")
        patched = fn(original)
        if patched == original:
            print(f"[skip] {name}: already patched")
        else:
            results[path] = (original, patched)
    for path, (original, patched) in results.items():
        if dry:
            print(f"[dry-run] {path}: OK")
            continue
        shutil.copyfile(path, str(path) + ".bak_table_polish")
        path.write_text(patched, encoding="utf-8")
        print(f"[ok] patched {path}")
    if results and not dry:
        print("Done. Rebuild. Try: shift-click lapis / a tool into the table, close the screen with items in it,\n"
              "and drop an enchanted tool on the ground.")


if __name__ == "__main__":
    main()
