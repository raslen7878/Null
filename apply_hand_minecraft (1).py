#!/usr/bin/env python3
"""apply_hand_minecraft.py - first-person hand like Minecraft.

1. Held items and blocks use Minecraft's own first-person transform (the arm offset
   0.56 / -0.52 / -0.72 plus the item display transform: rotation 0,-90,25, translation
   1.13,3.2,1.13, scale 0.68 for flat items; rotation 0,45,0, scale 0.4 for blocks).
   The swing and the equip animation keep Minecraft's formulas.
2. Flat items (tools, food, ingots...) get real thickness: one cube per opaque icon pixel,
   1/16 thick, instead of 5 stacked flat layers.
3. Eating like Minecraft: hold the right mouse button for 1.6 s with food in hand. The food
   goes up to the mouth and bobs with every bite, with a bite sound every 0.2 s. The food is
   consumed at the end. Nothing happens when the hunger bar is full.

Files: src/HandRenderer.hpp and src/main.cpp (backups: *.before_hand_mc).

Run from the project root:
    python3 apply_hand_minecraft.py
    python3 apply_hand_minecraft.py --no-eat     (keep instant eating, only change the hand)
    python3 apply_hand_minecraft.py --undo
If you already ran apply_held_voxel.py, run  python3 apply_held_voxel.py --undo  first.
"""
import argparse
import shutil
import sys
from pathlib import Path

HAND_MARKER = "HAND_MC"
EAT_MARKER = "HOLD_TO_EAT"
OLD_MARKER = "HELD_VOXEL"

# ---------------------------------------------------------------- HandRenderer.hpp
HAND_EDITS = []

HAND_EDITS.append(("include",
    "#include <string>\n#include <vector>\n",
    "#include <string>\n#include <unordered_map>\n#include <vector>\n"))

HAND_EDITS.append(("clear()",
    "        program = 0;\n    }\n",
    "        program = 0;\n"
    "        // HAND_MC\n"
    "        handVoxelCache.clear();\n"
    "        handAtlasPixels.clear();\n"
    "        handAtlasWidth = 0;\n"
    "        handAtlasHeight = 0;\n"
    "        handVoxelAtlas = 0;\n"
    "    }\n"))

FRAME_ANCHOR = "        bool blocking{false};         // shield raised (right mouse held)\n"
HAND_EDITS.append(("Frame",
    FRAME_ANCHOR,
    FRAME_ANCHOR
    + "        float eatProgress{-1.0f};     // HAND_MC: -1 = not eating, else 0..1 of the eating time\n"))

HAND_EDITS.append(("buildCall signature",
    "                          bool hasShieldTexture = false, float blockAmount = 0.0f) {\n",
    "                          bool hasShieldTexture = false, float blockAmount = 0.0f,\n"
    "                          float eatProgress = -1.0f) {\n"))

HAND_EDITS.append(("draw() call",
    "        const Call call = buildCall(held, swingProgress, equipProgress, skinTexture != 0,\n"
    "                                    skinW, skinH, slimArm, shieldTexture != 0, blockBlend);\n",
    "        Call call = buildCall(held, swingProgress, equipProgress, skinTexture != 0,\n"
    "                              skinW, skinH, slimArm, shieldTexture != 0, blockBlend,\n"
    "                              frame.eatProgress);\n"))

SWAP_ANCHOR = "        glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);\n"
HAND_EDITS.append(("draw() voxel swap",
    SWAP_ANCHOR,
    SWAP_ANCHOR
    + "        // HAND_MC: replace the layered flat sprite by a real extruded model.\n"
    + "        if (call.kind == Kind::Sprite) {\n"
    + "            if (const std::vector<float>* voxel = handVoxelFor(uiTileForItem(held), uiAtlas)) {\n"
    + "                call.vertices = *voxel;\n"
    + "            }\n"
    + "        }\n"))

HAND_EDITS.append(("wool block model",
    "            appendHeldWoolBlock(call.vertices, uiTile);\n"
    "            call.model = swingShift\n"
    "                * translationMatrix({Pose::BlockX, Pose::BlockY, Pose::BlockZ}) * swingTurn\n"
    "                * handRotationY(-38.0f) * rotationXMatrix(8.0f)\n"
    "                * handScale(Pose::BlockSize, Pose::BlockSize, Pose::BlockSize);\n",
    "            appendHeldWoolBlock(call.vertices, uiTile);\n"
    "            call.model = minecraftHeldModel(swingShift, swingTurn, lift, eatProgress, true);\n"))

HAND_EDITS.append(("block model",
    "            appendHeldBlock(call.vertices, block);\n"
    "            call.model = swingShift\n"
    "                * translationMatrix({Pose::BlockX, Pose::BlockY, Pose::BlockZ}) * swingTurn\n"
    "                * handRotationY(-38.0f) * rotationXMatrix(8.0f)\n"
    "                * handScale(Pose::BlockSize, Pose::BlockSize, Pose::BlockSize);\n",
    "            appendHeldBlock(call.vertices, block);\n"
    "            call.model = minecraftHeldModel(swingShift, swingTurn, lift, eatProgress, true);\n"))

HAND_EDITS.append(("sprite model",
    "            appendHeldSprite(call.vertices, uiTile);\n"
    "            call.model = swingShift\n"
    "                * translationMatrix({Pose::SpriteX, Pose::SpriteY, Pose::SpriteZ}) * swingTurn\n"
    "                * handRotationY(-12.0f) * rotationZMatrix(-28.0f) * rotationXMatrix(6.0f)\n"
    "                * handScale(Pose::SpriteSize, Pose::SpriteSize, Pose::SpriteSize);\n",
    "            appendHeldSprite(call.vertices, uiTile);\n"
    "            call.model = minecraftHeldModel(swingShift, swingTurn, lift, eatProgress, false);\n"))

MEMBER_ANCHOR = "    static std::uint32_t itemKey(const ItemStack& stack) {\n"
MEMBERS = r'''    // HAND_MC: Minecraft's first-person item transform (ItemInHandRenderer + the item's
    // display transform). Units are blocks, camera space; the item is centred on the origin.
    static Mat4 minecraftHeldModel(const Mat4& swingShift, const Mat4& swingTurn, float lift,
                                   float eatProgress, bool cube) {
        const Mat4 display = cube
            ? handRotationY(45.0f) * handScale(0.4f, 0.4f, 0.4f)
            : translationMatrix({1.13f / 16.0f, 3.2f / 16.0f, 1.13f / 16.0f})
                * handRotationY(-90.0f) * handRotationZ(25.0f)
                * handScale(0.68f, 0.68f, 0.68f);
        if (eatProgress >= 0.0f) {
            // Eating: no swing, the item travels to the mouth instead.
            return eatTransform(eatProgress)
                * translationMatrix({0.56f, -0.52f + lift, -0.72f}) * display;
        }
        return swingShift * translationMatrix({0.56f, -0.52f, -0.72f}) * swingTurn * display;
    }

    // Minecraft's applyEatTransform. `elapsed` is the eaten fraction 0..1 of 32 ticks.
    static Mat4 eatTransform(float elapsed) {
        constexpr float Pi = 3.14159265f;
        const float remaining = 1.0f - std::clamp(elapsed, 0.0f, 1.0f);
        const float ticks = remaining * 32.0f + 1.0f;   // remaining ticks + 1
        const float fraction = std::min(1.0f, ticks / 32.0f);
        const float bob = fraction < 0.8f ? std::abs(std::cos(ticks / 4.0f * Pi) * 0.1f) : 0.0f;
        const float travel = 1.0f - std::pow(fraction, 27.0f);
        return translationMatrix({0.0f, bob, 0.0f})
            * translationMatrix({travel * 0.6f, travel * -0.5f, 0.0f})
            * handRotationY(travel * 90.0f) * handRotationX(travel * 10.0f)
            * handRotationZ(travel * 30.0f);
    }

    // HAND_MC: one cube per opaque icon pixel, cached per icon tile.
    std::unordered_map<int, std::vector<float>> handVoxelCache;
    GLuint handVoxelAtlas{0};
    std::vector<unsigned char> handAtlasPixels;
    int handAtlasWidth{0};
    int handAtlasHeight{0};

    // HAND_MC-GEOMETRY-BEGIN
    // Not mirrored: the transform above turns the front face towards the camera.
    static std::vector<float> buildHandVoxel(const unsigned char* rgba, int atlasWidth,
                                             int atlasHeight, const AtlasUvRect& uv) {
        std::vector<float> out;
        constexpr float eps = 1e-3f;
        const float vMin = std::min(uv.vTop, uv.vBottom);
        const float vMax = std::max(uv.vTop, uv.vBottom);
        const int left = static_cast<int>(std::floor(uv.u0 * static_cast<float>(atlasWidth) + eps));
        const int right = static_cast<int>(std::ceil(uv.u1 * static_cast<float>(atlasWidth) - eps));
        const int top = static_cast<int>(std::floor(vMin * static_cast<float>(atlasHeight) + eps));
        const int bottom = static_cast<int>(std::ceil(vMax * static_cast<float>(atlasHeight) - eps));
        const int width = right - left;
        const int height = bottom - top;
        if (rgba == nullptr || width < 1 || height < 1 || width > 256 || height > 256
            || left < 0 || top < 0 || right > atlasWidth || bottom > atlasHeight) {
            return out;
        }
        const auto opaque = [&](int column, int row) {
            if (column < 0 || row < 0 || column >= width || row >= height) return false;
            return rgba[(static_cast<std::size_t>(top + row) * atlasWidth
                         + static_cast<std::size_t>(left + column)) * 4 + 3] >= 128;
        };
        const float unit = 1.0f / static_cast<float>(std::max(width, height));
        const float t = 0.5f / 16.0f;  // half thickness: the slab is 1/16 of the item thick
        const float tint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        const auto quad = [&](const float (&corner)[4][3], float u, float v, float shade) {
            for (int index : order) pushVertex(out, corner[index], u, v, tint, shade);
        };
        for (int row = 0; row < height; ++row) {
            for (int column = 0; column < width; ++column) {
                if (!opaque(column, row)) continue;
                const float u = (static_cast<float>(left + column) + 0.5f)
                    / static_cast<float>(atlasWidth);
                const float v = (static_cast<float>(top + row) + 0.5f)
                    / static_cast<float>(atlasHeight);
                const float x0 = (static_cast<float>(column) - static_cast<float>(width) * 0.5f) * unit;
                const float x1 = x0 + unit;
                const float y1 = (static_cast<float>(height) * 0.5f - static_cast<float>(row)) * unit;
                const float y0 = y1 - unit;
                const float front[4][3] = {{x0, y0, t}, {x1, y0, t}, {x1, y1, t}, {x0, y1, t}};
                const float back[4][3] = {{x1, y0, -t}, {x0, y0, -t}, {x0, y1, -t}, {x1, y1, -t}};
                quad(front, u, v, 1.0f);
                quad(back, u, v, 0.85f);
                if (!opaque(column - 1, row)) {
                    const float side[4][3] = {{x0, y0, -t}, {x0, y0, t}, {x0, y1, t}, {x0, y1, -t}};
                    quad(side, u, v, 0.8f);
                }
                if (!opaque(column + 1, row)) {
                    const float side[4][3] = {{x1, y0, t}, {x1, y0, -t}, {x1, y1, -t}, {x1, y1, t}};
                    quad(side, u, v, 0.8f);
                }
                if (!opaque(column, row - 1)) {
                    const float side[4][3] = {{x0, y1, t}, {x1, y1, t}, {x1, y1, -t}, {x0, y1, -t}};
                    quad(side, u, v, 0.95f);
                }
                if (!opaque(column, row + 1)) {
                    const float side[4][3] = {{x0, y0, -t}, {x1, y0, -t}, {x1, y0, t}, {x0, y0, t}};
                    quad(side, u, v, 0.7f);
                }
            }
        }
        return out;
    }
    // HAND_MC-GEOMETRY-END

    // Reads the UI atlas back once, then builds (and caches) the model of one icon tile.
    // Returns nullptr when anything is missing: the caller keeps the flat layers.
    const std::vector<float>* handVoxelFor(int uiTile, GLuint atlas) {
        if (atlas == 0 || uiTile < 0) return nullptr;
        if (atlas != handVoxelAtlas) {
            handVoxelCache.clear();
            handAtlasPixels.clear();
            handAtlasWidth = 0;
            handAtlasHeight = 0;
            handVoxelAtlas = atlas;
            glBindTexture(GL_TEXTURE_2D, atlas);
            GLint width = 0;
            GLint height = 0;
            glGetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_WIDTH, &width);
            glGetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_HEIGHT, &height);
            if (width > 0 && height > 0 && width <= 8192 && height <= 8192) {
                std::vector<unsigned char> pixels(
                    static_cast<std::size_t>(width) * static_cast<std::size_t>(height) * 4);
                GLint previousAlignment = 4;
                glGetIntegerv(GL_PACK_ALIGNMENT, &previousAlignment);
                glPixelStorei(GL_PACK_ALIGNMENT, 1);
                glGetTexImage(GL_TEXTURE_2D, 0, GL_RGBA, GL_UNSIGNED_BYTE, pixels.data());
                glPixelStorei(GL_PACK_ALIGNMENT, previousAlignment);
                if (glGetError() == GL_NO_ERROR) {
                    handAtlasPixels = std::move(pixels);
                    handAtlasWidth = width;
                    handAtlasHeight = height;
                }
            }
        }
        if (handAtlasPixels.empty()) return nullptr;
        auto found = handVoxelCache.find(uiTile);
        if (found == handVoxelCache.end()) {
            found = handVoxelCache.emplace(
                uiTile, buildHandVoxel(handAtlasPixels.data(), handAtlasWidth,
                                       handAtlasHeight,
                                       TextureAtlasLayout::uiTileUv(uiTile))).first;
        }
        return found->second.empty() ? nullptr : &found->second;
    }

'''
HAND_EDITS.append(("members", MEMBER_ANCHOR, MEMBERS + MEMBER_ANCHOR))

# ---------------------------------------------------------------- main.cpp
MAIN_EDITS = []

TIMER_ANCHOR = "    float fireBurnTimer = 0.0f;\n"
MAIN_EDITS.append(("eat state", TIMER_ANCHOR,
    TIMER_ANCHOR
    + "    // HOLD_TO_EAT: hold the right mouse button with food in hand, like Minecraft.\n"
    + "    constexpr float EatSeconds = 1.6f;       // 32 ticks\n"
    + "    constexpr float EatFirstBiteSeconds = 0.35f;\n"
    + "    constexpr float EatBiteInterval = 0.2f;  // a bite every 4 ticks\n"
    + "    float eatTimer = -1.0f;                  // seconds eaten so far, -1 = not eating\n"
    + "    float eatBiteTimer = 0.0f;\n"
    + "    std::size_t eatSlot = 0;\n"))

OLD_EAT = (
    "        bool ateFood = false;\n"
    "        if (!inventoryOpen && !craftingOpen && !worldMouseBlockedUntilRelease\n"
    "            && rightClicked) {\n"
    "            const std::size_t selected = Inventory::MainSlotCount + inventory.selectedHotbar();\n"
    "            const ItemStack& held = inventory.slot(selected);\n"
    "            const bool plantingRootCrop = hasTarget\n"
    "                && isFarmlandBlock(target.blockType)\n"
    "                && held.isCraftItem()\n"
    "                && (held.craftItem == CraftItem::Carrot\n"
    "                    || held.craftItem == CraftItem::Potato);\n"
    "            if (!plantingRootCrop && held.isCraftItem()\n"
    "                && foodNutrition(held.craftItem) > 0) {\n"
    "                ateFood = survival.consumeFood(inventory, selected);\n"
    "                if (ateFood) soundManager.playGlobalSound(MobSound::PlayerEat);\n"
    "            }\n"
    "        }\n")
NEW_EAT = (
    "        bool ateFood = false;\n"
    "        // HOLD_TO_EAT: hold the right mouse button for EatSeconds, a bite every 0.2 s.\n"
    "        {\n"
    "            const std::size_t selected = Inventory::MainSlotCount + inventory.selectedHotbar();\n"
    "            const ItemStack& held = inventory.slot(selected);\n"
    "            const bool plantingRootCrop = hasTarget\n"
    "                && isFarmlandBlock(target.blockType)\n"
    "                && held.isCraftItem()\n"
    "                && (held.craftItem == CraftItem::Carrot\n"
    "                    || held.craftItem == CraftItem::Potato);\n"
    "            const bool foodInHand = !plantingRootCrop && held.isCraftItem()\n"
    "                && foodNutrition(held.craftItem) > 0;\n"
    "            bool canEat = false;\n"
    "            if (foodInHand && rightMouseDown && !inventoryOpen && !craftingOpen\n"
    "                && !worldMouseBlockedUntilRelease) {\n"
    "                // Ask a copy whether this food can be eaten now (hunger bar not full).\n"
    "                SurvivalStats probe = survival;\n"
    "                Inventory probeInventory = inventory;\n"
    "                canEat = probe.consumeFood(probeInventory, selected);\n"
    "            }\n"
    "            if (eatTimer >= 0.0f && (!canEat || selected != eatSlot)) {\n"
    "                eatTimer = -1.0f;  // released, switched slot, or the hunger bar is full\n"
    "            }\n"
    "            if (canEat && eatTimer < 0.0f && rightClicked) {\n"
    "                eatTimer = 0.0f;\n"
    "                eatSlot = selected;\n"
    "                eatBiteTimer = EatFirstBiteSeconds;\n"
    "                ateFood = true;  // this click starts eating: no other right-click action\n"
    "            } else if (canEat && eatTimer >= 0.0f) {\n"
    "                eatTimer += deltaTime;\n"
    "                eatBiteTimer -= deltaTime;\n"
    "                if (eatTimer >= EatSeconds) {\n"
    "                    ateFood = survival.consumeFood(inventory, selected);\n"
    "                    eatTimer = -1.0f;\n"
    "                } else if (eatBiteTimer <= 0.0f) {\n"
    "                    soundManager.playGlobalSound(MobSound::PlayerEat);\n"
    "                    eatBiteTimer += EatBiteInterval;\n"
    "                }\n"
    "            }\n"
    "        }\n")
MAIN_EDITS.append(("eating block", OLD_EAT, NEW_EAT))

BLOCKING_ANCHOR = "                handFrame.blocking = shieldReady;\n"
MAIN_EDITS.append(("hand frame eat", BLOCKING_ANCHOR,
    BLOCKING_ANCHOR
    + "                handFrame.eatProgress = eatTimer >= 0.0f ? eatTimer / EatSeconds : -1.0f;  // HOLD_TO_EAT\n"))

SWING_ANCHOR = "                handFrame.swingNow = rightClicked && !handBusy && !shieldReady;\n"
MAIN_EDITS.append(("hand frame swing", SWING_ANCHOR,
    "                handFrame.swingNow = rightClicked && !handBusy && !shieldReady\n"
    "                    && eatTimer < 0.0f;  // HOLD_TO_EAT: eating has its own animation\n"))


def check(text, edits, label):
    for name, anchor, _ in edits:
        if text.count(anchor) != 1:
            print(f"NOTHING CHANGED: the anchor '{name}' was not found exactly once in "
                  f"{label}. Send me {label}.")
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--no-eat", action="store_true")
    parser.add_argument("--undo", action="store_true")
    args = parser.parse_args()
    src = args.root.resolve() / "src"
    hand = src / "HandRenderer.hpp"
    main_cpp = src / "main.cpp"
    hand_backup = src / "HandRenderer.hpp.before_hand_mc"
    main_backup = src / "main.cpp.before_hand_mc"

    if args.undo:
        if not hand_backup.exists() and not main_backup.exists():
            print("Nothing to undo: no backup found.")
            return 1
        for backup, target in ((hand_backup, hand), (main_backup, main_cpp)):
            if backup.exists():
                shutil.copy2(backup, target)
                print(target.name, "restored from", backup.name)
        return 0

    if not hand.exists() or not main_cpp.exists():
        print("src/HandRenderer.hpp or src/main.cpp not found (run from the project root)")
        return 1
    hand_text = hand.read_text(encoding="utf-8")
    main_text = main_cpp.read_text(encoding="utf-8")
    hand_done = HAND_MARKER in hand_text
    main_done = EAT_MARKER in main_text
    if args.no_eat:
        main_done = True   # main.cpp is not touched with --no-eat
    if hand_done and main_done:
        print("Already applied (use --undo first).")
        return 0
    # Each file is patched on its own, so running the script again repairs a half-applied state
    # (for example HandRenderer.hpp restored from a backup while main.cpp keeps its edits).
    if not hand_done and OLD_MARKER in hand_text:
        print("apply_held_voxel.py is already applied. Run  python3 apply_held_voxel.py "
              "--undo  first, then run this script again.")
        return 1
    if not hand_done and not check(hand_text, HAND_EDITS, "src/HandRenderer.hpp"):
        return 1
    if not main_done and not check(main_text, MAIN_EDITS, "src/main.cpp"):
        return 1

    if not hand_done:
        for _, anchor, new in HAND_EDITS:
            hand_text = hand_text.replace(anchor, new)
        if not hand_backup.exists():
            shutil.copy2(hand, hand_backup)
        hand.write_text(hand_text, encoding="utf-8")
        print("HandRenderer.hpp patched")
    if not main_done:
        for _, anchor, new in MAIN_EDITS:
            main_text = main_text.replace(anchor, new)
        if not main_backup.exists():
            shutil.copy2(main_cpp, main_backup)
        main_cpp.write_text(main_text, encoding="utf-8")
        print("main.cpp patched")
    print("Done" + (" (hand only, instant eating kept)" if args.no_eat else "")
          + ". Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
