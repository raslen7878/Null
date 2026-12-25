#!/usr/bin/env python3
"""Chest minecart: item, recipe, model, 27-slot screen, drops.

Needs the minecart scripts (jump, model, rail_icons, wobble) and apply_stems.py.
Run from the project root:  python3 apply_chest_minecart.py          (apply)
                            python3 apply_chest_minecart.py --undo   (restore)
Then:                       python3 assets/textures/generate_atlas.py   and rebuild.
"""
import re
import shutil
import sys
from pathlib import Path

SUFFIX = ".before_chest_minecart"
MARK = "CHEST_MINECART"
NAMES = ["Inventory.hpp", "Inventory.cpp", "DroppedItems.cpp", "HandRenderer.hpp",
         "InventoryUI.cpp", "Crafting.cpp", "Minecart.hpp", "Minecart.cpp",
         "main.cpp", "generate_atlas.py"]


def one(name):
    root = "assets" if name.endswith(".py") else "src"
    found = list(Path(root).rglob(name))
    if len(found) != 1:
        sys.exit(f"Run from the project root ({name}: {len(found)} found).")
    return found[0]


paths = {n: one(n) for n in NAMES}

if "--undo" in sys.argv:
    for p in paths.values():
        backup = Path(str(p) + SUFFIX)
        if backup.is_file():
            shutil.move(backup, p)
            p.touch()
            print("restored", p)
    sys.exit()

if not Path("assets/textures/items/chest_minecart.png").is_file():
    sys.exit("Put chest_minecart.png in assets/textures/items/ first.")
text = {n: p.read_text(encoding="utf-8") for n, p in paths.items()}
if any(MARK in t for t in text.values()):
    sys.exit("Already applied.")


def sub(name, pattern, make, flags=re.S):
    text[name], count = re.subn(pattern, make, text[name], count=0, flags=flags)
    if count != 1:
        sys.exit(f"{name}: {count} matches for {pattern!r}. Nothing was changed.")


def before(name, anchor, new):
    sub(name, re.escape(anchor), lambda m: new + m.group(0))


def after(name, anchor, new):
    sub(name, re.escape(anchor), lambda m: m.group(0) + new)


before("Inventory.hpp", "    Count = 213\n", "    ChestMinecart = 213,   // CHEST_MINECART\n")
sub("Inventory.hpp", r"    Count = 213\n", lambda m: "    Count = 214\n")
before("Inventory.cpp", "    case CraftItem::Minecart:\n",
       '    case CraftItem::ChestMinecart:   // CHEST_MINECART\n'
       '        return "Minecart with Chest";\n')
before("DroppedItems.cpp", "    case CraftItem::Minecart:\n",
       "    case CraftItem::ChestMinecart:   // CHEST_MINECART\n        return 320;\n")
before("HandRenderer.hpp", "            case CraftItem::Minecart:\n",
       "            case CraftItem::ChestMinecart:   // CHEST_MINECART\n                return 320;\n")
before("InventoryUI.cpp", "    if (item == CraftItem::Minecart) {\n",
       "    if (item == CraftItem::ChestMinecart) {   // CHEST_MINECART\n"
       "        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(320);\n"
       "        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true,\n"
       "                r.u0, r.vTop, r.u1, r.vBottom);\n"
       "        return;\n"
       "    }\n")
before("Crafting.cpp", '        addExtraItem("Sugar from Honey"',
       '        addExtraItem("Minecart with Chest",   // CHEST_MINECART\n'
       '                     {itemIngredient(CraftItem::Minecart), blockIngredient(Block::Chest)},\n'
       '                     2, 1, {{1, 2, 0, 0, 0, 0, 0, 0, 0}}, CraftItem::ChestMinecart, 1, true);\n')
before("generate_atlas.py", '    (311, "items/beetroot.png"',
       '    (320, "items/chest_minecart.png", "Chest minecart"),   # CHEST_MINECART\n')

# --- the cart itself
include = re.search(r'#include "([^"]*\bChest\.hpp)"', text["main.cpp"])
if not include:
    sys.exit("Chest.hpp include not found in main.cpp. Nothing was changed.")
before("Minecart.hpp", "class SkinModel;\n",
       f'#include "{include.group(1)}"   // CHEST_MINECART\n\n')
after("Minecart.hpp", "const SkinModel* get();\n", "const SkinModel* chest();\n")
after("Minecart.hpp", "    void onHurt(bool died) override;\n",
      "    bool hasChest{false};\n    ChestState cargo{};\n")

after("Minecart.cpp", "std::unique_ptr<SkinModel> model;\n",
      "std::unique_ptr<SkinModel> chestModel;   // CHEST_MINECART\n")
before("Minecart.cpp", "    return model != nullptr;\n}",
       '    chestModel = std::make_unique<SkinModel>(\n'
       '        "assets/textures/entity/chest/normal.png",\n'
       '        std::vector<ModelPart>{part({0, 0, 0}, {-7, 3, -7}, {7, 13, 7}, 0, 19),\n'
       '                               part({0, 0, 0}, {-7, 13, -7}, {7, 18, 7}, 0, 0)},\n'
       '        1.0f / 16.0f);\n'
       '    if (!chestModel->isValid())\n'
       '        chestModel.reset();\n')
after("Minecart.cpp", "void shutdown() {\n    model.reset();\n",
      "    chestModel.reset();\n")
after("Minecart.cpp", "const SkinModel* get() {\n    return model.get();\n}\n",
      "const SkinModel* chest() {\n    return chestModel.get();\n}\n")
sub("Minecart.cpp", r"    if \(died\)\n        pendingDrops\.push_back\(.*?\);\n", lambda m:
    "    if (died) {\n"
    "        pendingDrops.push_back(ItemStack{Block::Air, 1, ToolType::None, 0,\n"
    "            hasChest ? CraftItem::ChestMinecart : CraftItem::Minecart});\n"
    "        for (const ItemStack& stack : cargo.slots)\n"
    "            if (!stack.empty())\n"
    "                pendingDrops.push_back(stack);\n"
    "        cargo = {};\n"
    "    }\n")
after("Minecart.cpp", "turns.data(), nullptr, slopePitch);\n",
      "    if (const SkinModel* box = MinecartModel::chest(); hasChest && box) {\n"
      "        constexpr std::array<float, 2> still{};\n"
      "        box->draw(shaderProgram, position, yaw, still.data(), still.size(), 0.0f, roll,\n"
      "                  nullptr, nullptr, slopePitch);\n"
      "    }\n")

# --- main.cpp
after("main.cpp", "Minecart* riddenMinecart = nullptr; // MINECART_RIDE\n",
      "    Minecart* openCart = nullptr;   // CHEST_MINECART: whose chest is on screen\n"
      "    constexpr int CartChestY = -1000;   // a chest slot no real block can use\n")
before("main.cpp", "        chestOpen = false;\n        hopperScreenOpen = false; // HOPPER_UI\n",
       "        if (openCart != nullptr) {   // CHEST_MINECART\n"
       "            ChestState& shown = chests.open(0, CartChestY, 0);\n"
       "            for (const auto& entity : entityManager.entities())\n"
       "                if (entity.get() == openCart && !entity->dying && !entity->dead)\n"
       "                    openCart->cargo = shown;\n"
       "            shown = {};\n"
       "            chests.release(0, CartChestY, 0, inventory);\n"
       "            openCart = nullptr;\n"
       "        }\n")
before("main.cpp", "        if (riddenMinecart != nullptr) {\n            bool cartStillThere",
       "        if (openCart != nullptr) {   // CHEST_MINECART: keep the cart up to date\n"
       "            bool alive = false;\n"
       "            for (const auto& entity : entityManager.entities())\n"
       "                if (entity.get() == openCart && !entity->dying && !entity->dead)\n"
       "                    alive = true;\n"
       "            if (alive)\n"
       "                openCart->cargo = chests.open(0, CartChestY, 0);\n"
       "            else\n"
       "                closeScreens();\n"
       "        }\n")
sub("main.cpp", r"(            riddenNautilus == nullptr\) \{\n)"
                r"(            riddenMinecart = static_cast<Minecart\*>\(meleeTarget\);\n"
                r"            player\.setRiding\(true\);\n)", lambda m:
    m.group(1) +
    "            if (static_cast<Minecart*>(meleeTarget)->hasChest) {   // CHEST_MINECART\n"
    "                openCart = static_cast<Minecart*>(meleeTarget);\n"
    "                chestX = 0;\n                chestY = CartChestY;\n                chestZ = 0;\n"
    "                chests.open(chestX, chestY, chestZ) = openCart->cargo;\n"
    "                barrelBlockOpened = false;\n"
    "                chestOpen = true;\n"
    "                craftingOpen = true;\n"
    "                craftingGridSize = 3;\n"
    "                recipeBook.close();\n"
    "                soundManager.playGlobalSound(MobSound::ChestOpen);\n"
    "                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);\n"
    "                firstMouse = true;\n"
    "            } else {\n" +
    m.group(2) + "            }\n")
sub("main.cpp", r"inventory\.selectedStack\(\)\.craftItem == CraftItem::Minecart\) \{", lambda m:
    "(inventory.selectedStack().craftItem == CraftItem::Minecart ||\n"
    "                         inventory.selectedStack().craftItem == CraftItem::ChestMinecart)) {")
sub("main.cpp", r"entityManager\.spawn\(std::make_unique<Minecart>\((.*?)\)\);\n(\s*)inventory", lambda m:
    f"auto cart = std::make_unique<Minecart>({m.group(1)});\n"
    "                            cart->hasChest =\n"
    "                                inventory.selectedStack().craftItem == CraftItem::ChestMinecart;\n"
    "                            entityManager.spawn(std::move(cart));\n"
    f"{m.group(2)}inventory")
before("main.cpp", "        std::string chestSaveError;\n",
       "        if (openCart != nullptr) {   // CHEST_MINECART: don't save the screen's copy\n"
       "            chests.open(0, CartChestY, 0) = {};\n"
       "            chests.release(0, CartChestY, 0, inventory);\n"
       "        }\n")

for n, p in paths.items():
    shutil.copy2(p, str(p) + SUFFIX)
    p.write_text(text[n], encoding="utf-8")
    print("patched", p)
print("Now run: python3 assets/textures/generate_atlas.py  then rebuild.")
