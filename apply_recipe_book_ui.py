#!/usr/bin/env python3
"""Makes the recipe book look like Minecraft's.

Usage (from the project root):  python3 apply_recipe_book_ui.py
All edits are checked first; nothing is written if one of them does not match.
Backups: <file>.bookbak
"""
import re
import shutil
import sys
from pathlib import Path

MARKER = "RECIPE_BOOK_UI"
files = {}
errors = []


def load(name):
    if name not in files:
        files[name] = Path(name).read_text(encoding="utf-8")
    return files[name]


def loose(snippet):
    """Regex that matches the snippet whatever the line breaks and spaces are."""
    tokens = re.findall(r"\w+|[^\w\s]", snippet)
    return r"\s*".join(re.escape(t) for t in tokens)


def replace(name, start, new, end=None):
    """Replace `start` (or everything from `start` up to, not including, `end`)."""
    text = load(name)
    found = list(re.finditer(loose(start), text))
    if len(found) != 1:
        errors.append(f"{name}: found {len(found)} times: {start[:60]!r}")
        return
    begin, stop = found[0].start(), found[0].end()
    if end is not None:
        tail = re.compile(loose(end)).search(text, stop)
        if tail is None:
            errors.append(f"{name}: end not found: {end[:60]!r}")
            return
        stop = tail.start()
    files[name] = text[:begin] + new + text[stop:]


HPP = "src/RecipeBook.hpp"
BOOK = "src/RecipeBook.cpp"
UI = "src/InventoryUI.cpp"
TEST = "tests/InventoryTests.cpp"

for required in (HPP, BOOK, UI, TEST):
    if not Path(required).is_file():
        sys.exit(f"{required} not found: run the script from the project root.")
if MARKER in load(UI):
    print("Already applied, nothing to do.")
    sys.exit(0)

# ---- tabs ----
replace(HPP, "Materials = 3 };", """Materials = 3, Redstone = 4 };
// RECIPE_BOOK_UI: the tabs from top to bottom, in Minecraft's order.
constexpr int RecipeBookTabOrder[] = {0, 2, 1, 3, 4};""")
replace(HPP, "constexpr int RecipeBookTabCount = 4;", "constexpr int RecipeBookTabCount = 5;")

replace(BOOK, "RecipeTab recipeTabOf(CraftRecipeId id) {", r'''namespace {

bool isRedstoneRecipe(const CraftRecipe& recipe) { // RECIPE_BOOK_UI
    const Block b = recipe.outputBlock;
    if (b != Block::Air) {
        return redstone::isRedstoneLever(b) || redstone::isRedstoneLamp(b) ||
               redstone::isRepeater(b) || redstone::isRedstoneTorch(b) ||
               redstone::isRedstoneButton(b) || redstone::isRedstonePressurePlate(b) ||
               redstone::isPiston(b) || redstone::isHopper(b) || redstone::isNoteBlock(b) ||
               redstone::isDaylightSensor(b) || redstone::isObserver(b) ||
               redstone::isCrafter(b) || redstone::isDispenser(b) || redstone::isTargetBlock(b) ||
               redstone::isComparator(b) || redstone::isTrappedChest(b) ||
               redstone::isTripwireHook(b) || redstone::isCopperBulb(b) || isRailBlock(b) ||
               b == Block::Tnt || b == Block::RedstoneBlock;
    }
    const CraftItem item = recipe.outputItem;
    return item == CraftItem::RedstoneDust || item == CraftItem::Comparator ||
           item == CraftItem::Hopper || item == CraftItem::Minecart ||
           item == CraftItem::ChestMinecart;
}

} // namespace

RecipeTab recipeTabOf(CraftRecipeId id) {
    const CraftRecipe& recipe = craftRecipeDefinition(id);
    if (recipe.outputTool != ToolType::None || recipe.outputArmor != ArmorType::None)
        return RecipeTab::Tools;
    if (isRedstoneRecipe(recipe))
        return RecipeTab::Redstone;
    if (recipe.outputBlock != Block::Air)
        return RecipeTab::Building;
    switch (recipe.outputItem) {
    case CraftItem::Bow:
    case CraftItem::Arrow:
    case CraftItem::Shield:
    case CraftItem::FlintAndSteel:
    case CraftItem::Bucket:
    case CraftItem::Clock:
    case CraftItem::Compass:
    case CraftItem::EmptyMap:
    case CraftItem::Saddle:
        return RecipeTab::Tools;
    case CraftItem::WoodenPlanks:
    case CraftItem::JunglePlanks:
    case CraftItem::AcaciaPlanks:
    case CraftItem::BirchPlanks:
    case CraftItem::DarkOakPlanks:
    case CraftItem::CraftingTable:
    case CraftItem::Chest:
    case CraftItem::Furnace:
    case CraftItem::Bed:
    case CraftItem::OakDoor:
        return RecipeTab::Building;
    default:
        return RecipeTab::Materials;
    }
}

''', end="const char* recipeTabName(int tab) {")
replace(BOOK, 'case RecipeTab::Materials: return "Materials";',
        '''case RecipeTab::Materials:
        return "Materials";
    case RecipeTab::Redstone:
        return "Redstone";''')

# ---- layout: the tabs stick out on the left of the book ----
replace(UI, "(static_cast<float>(width) - 8.0f) / 325.0f", "(static_cast<float>(width) - 8.0f) / 385.0f")
replace(UI, "return bookGuiRect(layout, 6.0f + 34.0f * static_cast<float>(index), 3.0f, 33.0f, 22.0f);",
        "return bookGuiRect(layout, -30.0f, 6.0f + 28.0f * static_cast<float>(index), 31.0f, 27.0f);")
replace(UI, "return bookGuiRect(layout, 7.0f, 28.0f, 96.0f, 14.0f);",
        "return bookGuiRect(layout, 22.0f, 14.0f, 82.0f, 14.0f);")
replace(UI, "return bookGuiRect(layout, 110.0f, 27.0f, 26.0f, 16.0f);",
        "return bookGuiRect(layout, 110.0f, 13.0f, 26.0f, 16.0f);")
# a click on a tab must not count as "outside the window" (that would drop the carried item)
replace(UI, "(recipeBookOpen && layout.book.contains(x, y))",
        """(recipeBookOpen && (layout.book.contains(x, y) ||
                              (x >= layout.book.x - 30.0f * layout.s && x < layout.book.x &&
                               y >= layout.book.y &&
                               y < layout.book.y + layout.book.height)))""")
replace(UI, """.contains(static_cast<float>(cursorX), static_cast<float>(cursorY))) {
            return tab;""", """.contains(static_cast<float>(cursorX), static_cast<float>(cursorY))) {
            return RecipeBookTabOrder[tab];""")

# ---- icons and tooltips: block recipes used to show an empty slot ----
replace(UI, "std::string recipeSummary(const CraftRecipe& recipe) {",
        r'''// RECIPE_BOOK_UI: what a recipe makes, as a stack (tools, armor, items and blocks).
ItemStack recipeOutputStack(const CraftRecipe& recipe) {
    if (recipe.outputTool != ToolType::None) {
        const ToolDefinition* definition = toolDefinition(recipe.outputTool);
        return {Block::Air, 1, recipe.outputTool,
                definition != nullptr ? definition->maximumDurability : 1};
    }
    if (recipe.outputArmor != ArmorType::None)
        return {Block::Air, 1, ToolType::None, 0, CraftItem::None, recipe.outputArmor};
    if (recipe.outputItem != CraftItem::None)
        return {Block::Air, 1, ToolType::None, 0, recipe.outputItem};
    return {recipe.outputBlock, 1};
}

''', end="GLuint compile(GLenum type, const char* source) {")
replace(UI, "ItemStack icon{}; if (recipe.outputTool != ToolType::None) {",
        "const ItemStack icon = recipeOutputStack(recipe);\n\n            ",
        end="flatIcon(r, 18.0f * s, icon);")
replace(UI, """first = hoveredRecipe.displayName;
        second = recipeSummary(hoveredRecipe);
        if (!recipeIsCraftable(inventory, id, gridSize)) {
            second += craftRecipeFitsGrid(id, gridSize) ? " Missing items" : " Needs 3x3 grid";
        }""", """// like Minecraft: the name of the item, then what is needed
        first = tooltipItemName(recipeOutputStack(hoveredRecipe));
        if (!recipeIsCraftable(inventory, id, gridSize)) {
            second = craftRecipeFitsGrid(id, gridSize) ? "Missing items" : "Needs 3x3 grid";
        }""")

# ---- drawing the tabs and the search magnifier ----
replace(UI, "const ToolDefinition* pickaxe = toolDefinition(ToolType::WoodenPickaxe);",
        r'''const auto toolStack = [](ToolType type) {
            const ToolDefinition* definition = toolDefinition(type);
            return ItemStack{Block::Air, 1, type,
                             definition != nullptr ? definition->maximumDurability : 1};
        };
        const auto itemStack = [](CraftItem item) {
            return ItemStack{Block::Air, 1, ToolType::None, 0, item};
        };
        // one or two icons per tab, like Minecraft
        const ItemStack tabIcons[RecipeBookTabCount][2] = {
            {itemStack(CraftItem::Compass), {}},                                     // all
            {ItemStack{Block::BrickBlock, 1}, {}},                                   // building
            {toolStack(ToolType::IronPickaxe), toolStack(ToolType::IronSword)},      // equipment
            {itemStack(CraftItem::LavaBucket), itemStack(CraftItem::Apple)},         // misc
            {itemStack(CraftItem::RedstoneDust), {}}};                               // redstone
        for (int position = 0; position < RecipeBookTabCount; ++position) {
            const int tab = RecipeBookTabOrder[position];
            Rect r = tabRect(layout, position);
            const bool selected = recipeBook.tab == tab;
            if (selected) { // sticks out and joins the book
                r.x -= 2.0f * s;
                r.width += 5.0f * s;
            }
            const float shade = selected ? 0.776f : (hoverTab == tab ? 0.66f : 0.545f);
            const float right = selected ? 0.0f : s;
            addQuad(r.x, r.y, r.width, r.height, 0.0f, 0.0f, 0.0f, 1.0f, false);
            addQuad(r.x + s, r.y + s, r.width - s - right, r.height - 2.0f * s, shade, shade,
                    shade, 1.0f, false);
            addQuad(r.x + s, r.y + s, r.width - s - right, s, 1.0f, 1.0f, 1.0f, 0.75f, false);
            addQuad(r.x + s, r.y + s, s, r.height - 2.0f * s, 1.0f, 1.0f, 1.0f, 0.75f, false);
            addQuad(r.x + s, r.y + r.height - 2.0f * s, r.width - s - right, s, 0.0f, 0.0f, 0.0f,
                    0.35f, false);
            const Rect face = tabRect(layout, position);
            if (tabIcons[tab][1].empty()) {
                flatIcon(face, 18.0f * s, tabIcons[tab][0]);
            } else {
                Rect half = face;
                half.width = face.width * 0.5f;
                half.x += s;
                flatIcon(half, 14.0f * s, tabIcons[tab][0]);
                half.x += half.width - 2.0f * s;
                flatIcon(half, 14.0f * s, tabIcons[tab][1]);
            }
        }

        { // magnifier left of the search box
            const Rect r = searchRect(layout);
            const float x = r.x - 12.0f * s;
            const float y = r.y + 3.0f * s;
            const auto pixel = [&](float px, float py, float w, float h) {
                addQuad(x + px * s, y + py * s, w * s, h * s, 0.22f, 0.22f, 0.22f, 1.0f, false);
            };
            pixel(1, 0, 4, 1);
            pixel(1, 5, 4, 1);
            pixel(0, 1, 1, 4);
            pixel(5, 1, 1, 4);
            pixel(5, 5, 2, 2);
            pixel(7, 7, 2, 2);
        }

        ''', end="{ const Rect r = searchRect(layout); addQuad(r.x, r.y, r.width, r.height, 0.63f")

# ---- tests: the tabs moved ----
replace(TEST, """ui.recipeTabAt(960, 540, 200.0, 132.0, true) == 0
                     && ui.recipeTabAt(960, 540, 268.0, 132.0, true) == 1
                     && ui.recipeTabAt(960, 540, 404.0, 132.0, true) == 3
                     && ui.recipeTabAt(960, 540, 200.0, 132.0, false) == -1""",
        """ui.recipeTabAt(960, 540, 125.0, 142.0, true) == 0
                     && ui.recipeTabAt(960, 540, 125.0, 198.0, true) == 2
                     && ui.recipeTabAt(960, 540, 125.0, 254.0, true) == 1
                     && ui.recipeTabAt(960, 540, 125.0, 142.0, false) == -1""")
replace(TEST, "ui.recipeSearchBoxAt(960, 540, 265.0, 174.0, true)",
        "ui.recipeSearchBoxAt(960, 540, 265.0, 146.0, true)")
replace(TEST, "ui.recipeFilterButtonAt(960, 540, 401.0, 174.0, true)",
        "ui.recipeFilterButtonAt(960, 540, 401.0, 146.0, true)")
replace(TEST, "!ui.recipeFilterButtonAt(960, 540, 401.0, 174.0, false)",
        "!ui.recipeFilterButtonAt(960, 540, 401.0, 146.0, false)")
replace(TEST, "!ui.panelContains(960, 540, 100.0, 300.0, true)",
        "!ui.panelContains(960, 540, 80.0, 300.0, true)")

if errors:
    sys.exit("Nothing changed:\n  " + "\n  ".join(errors))
for name, text in files.items():
    shutil.copy2(name, name + ".bookbak")
    Path(name).write_text(text, encoding="utf-8")
print("Done: " + ", ".join(files))
