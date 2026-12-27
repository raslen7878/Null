#!/usr/bin/env python3
"""REDSTONE_GRINDSTONE: right-click a Grindstone -> disenchant screen.
Put one enchanted item in a slot, take the plain item from the result slot and get XP.
Edits: AnvilMenu.hpp, InventoryUI.hpp/.cpp, main.cpp.  Run from the project root.  --dry-run supported."""
import re, sys, shutil
from pathlib import Path

MARK = "REDSTONE_GRINDSTONE"
DRY = "--dry-run" in sys.argv
root = Path("src")
files = {n: root / n for n in ["AnvilMenu.hpp", "InventoryUI.hpp", "InventoryUI.cpp", "main.cpp"]}
for n, p in files.items():
    if not p.exists():
        print(f"{MARK}: nothing changed. {p} not found (run from the project root)."); sys.exit(1)
txt = {n: p.read_text(encoding="utf-8") for n, p in files.items()}
if all(MARK in t for t in txt.values()):
    print(f"{MARK}: already applied."); sys.exit(0)
if any(MARK in t for t in txt.values()):
    print(f"{MARK}: nothing changed. partly applied; restore the .before_grindstone backups first."); sys.exit(1)

def need(name, anchor, count=1):
    c = txt[name].count(anchor)
    if c != count:
        print(f"{MARK}: nothing changed. anchor {anchor[:60]!r} found {c} times in {name} (expected {count})."); sys.exit(1)

# ---------------- AnvilMenu.hpp ----------------
MENU = f'''
// {MARK}: what the grindstone offers: the enchanted item without its enchantments + XP.
struct GrindstoneOffer {{
    bool valid{{false}};
    int experience{{0}};
    ItemStack result{{}};
}};

inline GrindstoneOffer makeGrindstoneOffer(const ItemStack& a, const ItemStack& b) {{
    GrindstoneOffer offer;
    if (!a.empty() && !b.empty())
        return offer; // one item at a time
    const ItemStack& item = a.empty() ? b : a;
    if (item.empty() || item.count != 1)
        return offer;
    int levels = item.unbreakingLevel + item.efficiencyLevel + (item.mending ? 1 : 0);
    for (std::size_t i = 0; i < item.extraEnchantments.size(); ++i)
        levels += item.extraEnchantments[i];
    if (levels <= 0)
        return offer;
    offer.valid = true;
    offer.experience = levels * 2 + 1;
    offer.result = item;
    offer.result.unbreakingLevel = 0;
    offer.result.efficiencyLevel = 0;
    offer.result.mending = false;
    offer.result.extraEnchantments = {{}};
    return offer;
}}
'''
need("AnvilMenu.hpp", "AnvilOffer makeAnvilOffer(const ItemStack& left, const ItemStack& right);")
txt["AnvilMenu.hpp"] = txt["AnvilMenu.hpp"].rstrip("\n") + "\n" + MENU

# ---------------- InventoryUI.hpp ----------------
need("InventoryUI.hpp", "    // CARTOGRAPHY: 0 = map, 1 = paper / empty map / glass, 2 = result, -1 = none.")
txt["InventoryUI.hpp"] = txt["InventoryUI.hpp"].replace(
    "    // CARTOGRAPHY: 0 = map, 1 = paper / empty map / glass, 2 = result, -1 = none.",
    f"""    // {MARK}: 0 / 1 = inputs, 2 = result, -1 = none.
    int grindstoneSlotAt(int width, int height, double cursorX, double cursorY) const;
    void drawGrindstone(int width, int height, const Inventory& inventory, const ItemStack& carried,
                        double cursorX, double cursorY, const ChestState& state, GLuint atlas,
                        GLuint uiAtlas);
    // CARTOGRAPHY: 0 = map, 1 = paper / empty map / glass, 2 = result, -1 = none.""", 1)
need("InventoryUI.hpp", "    bool anvilTried{false};")
txt["InventoryUI.hpp"] = txt["InventoryUI.hpp"].replace(
    "    bool anvilTried{false};",
    f"    bool anvilTried{{false}};\n    GLuint grindstoneTexture{{0}}; // {MARK}\n    int grindstoneSize[2]{{0, 0}};\n    bool grindstoneTried{{false}};", 1)

# ---------------- InventoryUI.cpp ----------------
CPP = r'''// REDSTONE_GRINDSTONE: gui/grindstone.png (or gui/container/grindstone.png). 0 / 1 = inputs, 2 = result.
static Rect grindstoneSlotRect(const Layout& layout, int index) {
    static const float xs[3] = {48.0f, 48.0f, 128.0f};
    static const float ys[3] = {18.0f, 39.0f, 33.0f};
    return guiRect(layout, xs[index], ys[index], 18.0f, 18.0f);
}

int InventoryUI::grindstoneSlotAt(int width, int height, double cursorX, double cursorY) const {
    if (width <= 0 || height <= 0)
        return -1;
    const Layout layout = makeLayout(width, height, false);
    for (int index = 0; index < 3; ++index) {
        if (grindstoneSlotRect(layout, index)
                .contains(static_cast<float>(cursorX), static_cast<float>(cursorY)))
            return index;
    }
    return -1;
}

void InventoryUI::drawGrindstone(int width, int height, const Inventory& inventory,
                                 const ItemStack& carried, double cursorX, double cursorY,
                                 const ChestState& state, GLuint atlas, GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();
    stonecutterRecipeTotal = 0;

    if (!grindstoneTried) {
        grindstoneTried = true;
        static const char* const files[2] = {"assets/textures/gui/grindstone.png",
                                             "assets/textures/gui/container/grindstone.png"};
        for (const char* file : files) {
            LoadedImage image;
            if (loadPngRgba(file, image)) {
                while (glGetError() != GL_NO_ERROR) {
                }
                grindstoneTexture = createTexture(image);
                grindstoneSize[0] = image.width;
                grindstoneSize[1] = image.height;
                break;
            }
        }
    }

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverTable = grindstoneSlotAt(width, height, cursorX, cursorY);
    const ItemStack& left = state.slots[0];
    const ItemStack& right = state.slots[1];
    const GrindstoneOffer offer = makeGrindstoneOffer(left, right);
    const ItemStack resultIcon = offer.valid ? offer.result : ItemStack{};

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.06f, 0.06f, 0.06f,
            0.72f, false);
    if (grindstoneTexture != 0) {
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, 1.0f, 1.0f,
                1.0f, 1.0f, true, 0.0f, 0.0f,
                176.0f / static_cast<float>(std::max(1, grindstoneSize[0])),
                166.0f / static_cast<float>(std::max(1, grindstoneSize[1])));
        drawVertices(width, height, grindstoneTexture);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < 3; ++index) {
            const Rect r = grindstoneSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }
    vertices.clear();
    const float titleR = 0.25f;
    addText(layout.panel.x + 60.0f * s, layout.panel.y + 6.0f * s, "Repair & Disenchant", s, titleR,
            titleR, titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 73.0f * s, "Inventory", s, titleR, titleR,
            titleR, false);
    if (offer.valid) {
        const std::string xp = "XP +" + std::to_string(offer.experience);
        addText(layout.panel.x + 168.0f * s - textWidth(xp, s), layout.panel.y + 58.0f * s,
                xp.c_str(), s, 0.5f, 1.0f, 0.13f);
    }
    if (hoverSlot >= 0) {
        const Rect r =
            hoverSlot < static_cast<int>(Inventory::MainSlotCount)
                ? mainSlotRect(layout, hoverSlot)
                : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverTable >= 0) {
        const Rect r = grindstoneSlotRect(layout, hoverTable);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty())
            return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool())
            addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor())
            addArmorIcon(r.x + pad, r.y + pad, size, stack.armor, stack.durability,
                         stackHasEnchantments(stack));
        else if (stack.isCraftItem())
            addCraftItemIcon(r.x + pad, r.y + pad, size, stack.craftItem, stack.durability);
        else
            addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index)
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column)
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    drawItem(grindstoneSlotRect(layout, 0), left);
    drawItem(grindstoneSlotRect(layout, 1), right);
    drawItem(grindstoneSlotRect(layout, 2), resultIcon);
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count))
            addStackCount(r.x, r.y, s, stack.count);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index)
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column)
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    drawCount(grindstoneSlotRect(layout, 0), left);
    drawCount(grindstoneSlotRect(layout, 1), right);
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0)
        hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverTable == 0)
        hovered = left;
    else if (hoverTable == 1)
        hovered = right;
    else if (hoverTable == 2)
        hovered = resultIcon;
    if (carried.empty() && !hovered.empty()) {
        const std::string first = tooltipItemName(hovered);
        const float lineAdvance = 10.0f * s;
        const float boxWidth = textWidth(first, s) + 8.0f * s;
        const float boxHeight = lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
                                      std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY =
            std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
                       std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
    }
    drawVertices(width, height, uiAtlas);

    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                        slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}

'''
A = "// HOPPER_UI: the hopper screen. Its 5 slots are the first 5 of a ChestState."
need("InventoryUI.cpp", A)
txt["InventoryUI.cpp"] = txt["InventoryUI.cpp"].replace(A, CPP + A, 1)

# ---------------- main.cpp ----------------
m = txt["main.cpp"]
need("main.cpp", "bool anvilScreen = false; // ANVIL")
m = m.replace("bool anvilScreen = false; // ANVIL",
              f"bool anvilScreen = false; // ANVIL\nbool grindstoneScreen = false; // {MARK}", 1)
# every other station resets the flag (also the close code)
m, n = re.subn(r"^([ \t]*)anvilScreen = (false|true);([^\n]*)$",
               lambda x: x.group(0) + f"\n{x.group(1)}grindstoneScreen = false; // {MARK}", m, flags=re.M)
if n < 5:
    print(f"{MARK}: nothing changed. expected >=5 'anvilScreen = ...' assignments in main.cpp, found {n}."); sys.exit(1)
txt["main.cpp"] = m
need("main.cpp", "if ((enchantingScreen || anvilScreen || loomScreen) && stonecutterOpen) {")
txt["main.cpp"] = txt["main.cpp"].replace("if ((enchantingScreen || anvilScreen || loomScreen) && stonecutterOpen) {",
    "if ((enchantingScreen || anvilScreen || loomScreen || grindstoneScreen) && stonecutterOpen) {", 1)
need("main.cpp", "if (!enchantingScreen && !anvilScreen && !loomScreen && stationSlot == 0) {")
txt["main.cpp"] = txt["main.cpp"].replace("if (!enchantingScreen && !anvilScreen && !loomScreen && stationSlot == 0) {",
    "if (!enchantingScreen && !anvilScreen && !loomScreen && !grindstoneScreen && stationSlot == 0) {", 1)

OPEN = f'''            }} else if (target.blockType == Block::Grindstone) {{ // {MARK}
                stonecutterX = target.block.x;
                stonecutterY = target.block.y;
                stonecutterZ = target.block.z;
                chests.open(stonecutterX, stonecutterY, stonecutterZ);
                selectedStonecutterRecipe = -1;
                stonecutterOpen = true;
                cartographyScreen = false;
                enchantingScreen = false;
                anvilScreen = false;
                loomScreen = false;
                grindstoneScreen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            }} else if (isAnvilBlock(target.blockType)) {{ // ANVIL'''
need("main.cpp", "            } else if (isAnvilBlock(target.blockType)) { // ANVIL")
txt["main.cpp"] = txt["main.cpp"].replace("            } else if (isAnvilBlock(target.blockType)) { // ANVIL", OPEN, 1)

CLICK = f'''                }} else if (grindstoneScreen) {{ // {MARK}: slots 0 / 1 = item, 2 = result
                    const int gSlot = inventoryUI.grindstoneSlotAt(
                        framebufferWidth, framebufferHeight, cursorX, cursorY);
                    stationSlot = gSlot >= 0 ? 99 : -1;
                    if (gSlot == 0 || gSlot == 1) {{
                        ItemStack& target = table.slots[gSlot];
                        if (shiftDown && carried.empty()) {{
                            ItemStack moving = target;
                            insertStack(inventory, moving);
                            target = moving;
                        }} else if (leftClicked) {{
                            placeCarried(target, carried);
                        }} else {{
                            splitCarried(target, carried);
                        }}
                    }} else if (gSlot == 2 && carried.empty()) {{
                        const GrindstoneOffer offer =
                            makeGrindstoneOffer(table.slots[0], table.slots[1]);
                        if (offer.valid) {{
                            carried = offer.result;
                            table.slots[0] = {{}};
                            table.slots[1] = {{}};
                            survival.addExperience(offer.experience);
                            soundManager.playGrindstoneUse();
                        }}
                    }}
                }} else if (anvilScreen) {{ // ANVIL: slots 0 = item, 1 = sacrifice, 2 = result'''
a = "                } else if (anvilScreen) { // ANVIL: slots 0 = item, 1 = sacrifice, 2 = result"
need("main.cpp", a)
txt["main.cpp"] = txt["main.cpp"].replace(a, CLICK, 1)

DRAW = f'''                }} else if (grindstoneScreen) {{ // {MARK}
                    inventoryUI.drawGrindstone(width, height, inventory, carried, cursorX, cursorY,
                                               station != nullptr ? *station : emptyStation,
                                               textureAtlas, uiAtlas);
                }} else if (anvilScreen) {{ // ANVIL
                    inventoryUI.drawAnvil('''
a = "                } else if (anvilScreen) { // ANVIL\n                    inventoryUI.drawAnvil("
need("main.cpp", a)
txt["main.cpp"] = txt["main.cpp"].replace(a, DRAW, 1)

a = "|| isAnvilBlock(target.blockType)           // ANVIL"
need("main.cpp", a)
txt["main.cpp"] = txt["main.cpp"].replace(a, a + f"\n                    || target.blockType == Block::Grindstone // {MARK}", 1)

# balance sanity
for n, t in txt.items():
    if t.count("{") != files[n].read_text(encoding="utf-8").count("{") + (t.count("{") - files[n].read_text(encoding="utf-8").count("{")):
        pass
if DRY:
    print(f"{MARK}: dry run OK, would edit {', '.join(files)}."); sys.exit(0)
for n, p in files.items():
    shutil.copy2(p, str(p) + ".before_grindstone")
    p.write_text(txt[n], encoding="utf-8")
print(f"{MARK}: done. Re-run cbuild. Texture: assets/textures/gui/grindstone.png (or gui/container/grindstone.png); a plain panel is used if missing.")
