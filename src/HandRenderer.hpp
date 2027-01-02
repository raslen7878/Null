#pragma once

// First-person hand: the player's arm (Steve skin) when the selected slot is
// empty, otherwise the held block as a small cube or the held item as a thick
// sprite. Includes the swing animation and the "raise" when switching slots.
//
// Header only. All the tunable numbers are in HandRenderer::Pose below.

#include "BannerShape.hpp"  // BANNER
#include "BlockIconMap.hpp" // BELL
#include "BoatTypes.hpp"
#include "Chunk.hpp"
#include "CompassIcon.hpp" // COMPASS
#include "FenceIcons.hpp"  // WOOD_FENCE_ITEMS
#include "Inventory.hpp"
#include "Math.hpp"
#include "ShapedShape.hpp" // SHAPED_BLOCKS
#include "SignIcons.hpp"   // WOOD_SIGN_ITEMS
#include "TextureAtlas.hpp"
#include "TextureAtlasLayout.hpp"

#include <GL/glew.h>

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string>
#include <unordered_map>
#include <vector>

inline Mat4 handRotationY(float degrees) {
    const float radians = degrees * 0.01745329251994329577f;
    const float c = std::cos(radians);
    const float s = std::sin(radians);
    Mat4 result{};
    result.value = {c, 0.0f, -s, 0.0f, 0.0f, 1.0f, 0.0f, 0.0f,
                    s, 0.0f, c,  0.0f, 0.0f, 0.0f, 0.0f, 1.0f};
    return result;
}

inline Mat4 handScale(float x, float y, float z) {
    Mat4 result = Mat4::identity();
    result.value[0] = x;
    result.value[5] = y;
    result.value[10] = z;
    return result;
}

inline Mat4 handRotationX(float degrees) {
    const float radians = degrees * 0.01745329251994329577f;
    const float c = std::cos(radians);
    const float s = std::sin(radians);
    Mat4 result{};
    result.value = {1.0f, 0.0f, 0.0f, 0.0f, 0.0f, c,    s,    0.0f,
                    0.0f, -s,   c,    0.0f, 0.0f, 0.0f, 0.0f, 1.0f};
    return result;
}

inline Mat4 handRotationZ(float degrees) {
    const float radians = degrees * 0.01745329251994329577f;
    const float c = std::cos(radians);
    const float s = std::sin(radians);
    Mat4 result{};
    result.value = {c,    s,    0.0f, 0.0f, -s,   c,    0.0f, 0.0f,
                    0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f};
    return result;
}

class HandRenderer {
  public:
    // ---- tuning (camera space: +x right, +y up, the camera looks down -z) ----
    struct Pose {
        // Bare arm: Minecraft's own numbers (blocks, camera space).
        static constexpr float ArmShiftX = 0.64000005f;  // right
        static constexpr float ArmShiftY = -0.6f;        // down
        static constexpr float ArmShiftZ = -0.71999997f; // forward
        static constexpr float ArmSwingYaw = 70.0f;      // sideways sweep when hitting
        static constexpr float ArmSwingRoll = -20.0f;    // twist when hitting
        // Held block.
        static constexpr float BlockSize = 0.40f;
        static constexpr float BlockX = 0.72f;
        static constexpr float BlockY = -0.40f;
        static constexpr float BlockZ = -0.95f;
        // Held item sprite.
        static constexpr float SpriteSize = 0.62f;
        static constexpr float SpriteX = 0.70f;
        static constexpr float SpriteY = -0.34f;
        static constexpr float SpriteZ = -0.90f;
        // Animation.
        static constexpr float SwingSeconds = 0.30f;
        static constexpr float EquipSeconds = 0.25f;
    };

    struct Frame {
        float deltaTime{0.016f};
        float aspect{1.0f};
        float fieldOfView{1.22173f}; // vertical, radians
        float light{1.0f};           // 0..1, how bright the hand is lit
        bool swingHeld{false};       // attack / mine button held
        bool swingNow{false};        // one-shot swing (placing, using)
        bool blocking{false};        // shield raised (right mouse held)
        float eatProgress{-1.0f};    // HAND_MC: -1 = not eating, else 0..1 of the eating time
        Mat4 bob{Mat4::identity()};  // same view-bobbing matrix the world uses
    };

    enum class Kind {
        None,
        Arm,
        Block,
        Sprite,
        Shield,
        WoolBlock,
        Trident
    }; // REDSTONE_TRIDENT_HAND

    // Everything needed to draw one frame; pure data, no OpenGL.
    struct Call {
        Kind kind{Kind::None};
        std::vector<float> vertices; // 10 floats: pos3 uv2 tint4 shade1
        Mat4 model{Mat4::identity()};
    };

    bool initialize(const std::string& skinPath) {
        clear();
        program = createProgram();
        if (program == 0)
            return false;
        glGenVertexArrays(1, &vao);
        glGenBuffers(1, &vbo);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        constexpr GLsizei stride = 10 * sizeof(float);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(5 * sizeof(float)));
        glEnableVertexAttribArray(2);
        glVertexAttribPointer(3, 1, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(9 * sizeof(float)));
        glEnableVertexAttribArray(3);
        glBindVertexArray(0);

        // The given path first, then the usual places of the default skins.
        const std::string candidates[] = {skinPath,
                                          "assets/textures/entity/player/steve.png",
                                          "assets/textures/entity/player/wide/steve.png",
                                          "assets/textures/entity/steve.png",
                                          "assets/textures/entity/player/slim/alex.png",
                                          "assets/textures/entity/alex.png"};
        LoadedImage image;
        std::string usedPath;
        for (const std::string& candidate : candidates) {
            if (candidate.empty())
                continue;
            if (loadPngRgba(candidate, image)) {
                usedPath = candidate;
                break;
            }
        }
        if (!usedPath.empty()) {
            skinTexture = createTexture(image);
            skinWidth = static_cast<float>(image.width);
            skinHeight = static_cast<float>(image.height);
            slimArm = looksSlim(usedPath);
        }
        LoadedImage shield;
        if (loadPngRgba("assets/textures/items/shield_base_nopattern.png", shield) &&
            shield.width == 64 && shield.height == 64) {
            shieldTexture = createTexture(shield);
        }
        LoadedImage tridentImage; // REDSTONE_TRIDENT_HAND
        if (loadPngRgba("assets/textures/entity/trident/trident.png", tridentImage) &&
            tridentImage.width == 32 && tridentImage.height == 32) {
            tridentTexture = createTexture(tridentImage);
            TridentTextureReady = tridentTexture != 0;
        }
        if (const char* forcedSlim = std::getenv("MINI_VOXEL_SLIM_ARM")) {
            slimArm = forcedSlim[0] == '1';
        }
        if (skinTexture == 0) {
            std::cerr << "Warning: player skin '" << skinPath
                      << "' not found; the hand uses plain colours\n";
        }
        return vao != 0 && vbo != 0;
    }

    void clear() {
        if (skinTexture != 0)
            glDeleteTextures(1, &skinTexture);
        if (shieldTexture != 0)
            glDeleteTextures(1, &shieldTexture);
        if (tridentTexture != 0) // REDSTONE_TRIDENT_HAND
            glDeleteTextures(1, &tridentTexture);
        if (vbo != 0)
            glDeleteBuffers(1, &vbo);
        if (vao != 0)
            glDeleteVertexArrays(1, &vao);
        if (program != 0)
            glDeleteProgram(program);
        skinTexture = 0;
        shieldTexture = 0;
        tridentTexture = 0; // REDSTONE_TRIDENT_HAND
        TridentTextureReady = false;
        vbo = 0;
        vao = 0;
        program = 0;
        // HAND_MC
        handVoxelCache.clear();
        handAtlasPixels.clear();
        handAtlasWidth = 0;
        handAtlasHeight = 0;
        handVoxelAtlas = 0;
    }

    bool isReady() const {
        return program != 0 && vao != 0 && vbo != 0;
    }

    // SHIELD_IN_HAND: the shield in the third-person avatar's hand (world pass, nothing is
    // cleared). armModel = model matrix of the right arm (PlayerAvatar::rightArmModel). The plate
    // (12 x 22 pixels like Minecraft's) hangs in front of the hand, which is 1 px in, 10 px down
    // the arm and 2 px forward; tiltDegrees keeps it upright when the arm is raised
    // (PlayerAvatar::shieldTilt).
    void drawWorldShield(const Mat4& projection, const Mat4& view, const Mat4& armModel,
                         float tiltDegrees, float light) {
        if (!isReady() || shieldTexture == 0)
            return;
        std::vector<float> vertices;
        appendHeldShield(vertices);
        const Mat4 model =
            armModel * translationMatrix({-1.0f / 16.0f, -10.0f / 16.0f, 2.0f / 16.0f}) *
            rotationXMatrix(tiltDegrees) * translationMatrix({0.0f, 0.0f, 3.5f / 16.0f}) *
            handScale(1.375f, 1.375f, 1.375f);
        const Mat4 mvp = projection * view * model;
        GLint previousProgram = 0;
        GLint previousVao = 0;
        GLint previousArrayBuffer = 0;
        GLint previousTexture = 0;
        GLint previousActiveTexture = 0;
        const GLboolean previousCull = glIsEnabled(GL_CULL_FACE);
        glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
        glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
        glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousArrayBuffer);
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glUseProgram(program);
        glUniformMatrix4fv(glGetUniformLocation(program, "mvp"), 1, GL_FALSE, mvp.value.data());
        glUniform1f(glGetUniformLocation(program, "light"), light);
        glUniform1i(glGetUniformLocation(program, "tex"), 0);
        glUniform1i(glGetUniformLocation(program, "glintPass"), 0);
        glDisable(GL_CULL_FACE);
        glBindTexture(GL_TEXTURE_2D, shieldTexture);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                     vertices.data(), GL_STREAM_DRAW);
        glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(vertices.size() / 10));
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActiveTexture));
        glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousArrayBuffer));
        glBindVertexArray(static_cast<GLuint>(previousVao));
        glUseProgram(static_cast<GLuint>(previousProgram));
        if (previousCull == GL_TRUE)
            glEnable(GL_CULL_FACE);
    }

    void draw(const ItemStack& held, GLuint blockAtlas, GLuint uiAtlas, const Frame& frame,
              GLuint glintTexture = 0) {
        advanceAnimation(held, frame);
        blockBlend +=
            ((frame.blocking ? 1.0f : 0.0f) - blockBlend) * std::min(1.0f, frame.deltaTime * 14.0f);
        if (!isReady())
            return;
        const float skinW = skinTexture != 0 ? skinWidth : 64.0f;
        const float skinH = skinTexture != 0 ? skinHeight : 64.0f;
        Call call = buildCall(held, swingProgress, equipProgress, skinTexture != 0, skinW, skinH,
                              slimArm, shieldTexture != 0, blockBlend, frame.eatProgress);
        if (call.kind == Kind::None || call.vertices.empty())
            return;

        GLint previousProgram = 0;
        GLint previousVao = 0;
        GLint previousArrayBuffer = 0;
        GLint previousTexture = 0;
        GLint previousTexture1 = 0;
        GLint previousActiveTexture = 0;
        GLint previousDepthFunction = GL_LESS;
        GLint previousBlendSourceRgb = GL_ONE;
        GLint previousBlendDestinationRgb = GL_ZERO;
        GLint previousBlendSourceAlpha = GL_ONE;
        GLint previousBlendDestinationAlpha = GL_ZERO;
        GLboolean previousDepthMask = GL_TRUE;
        const GLboolean previousDepthTest = glIsEnabled(GL_DEPTH_TEST);
        const GLboolean previousCull = glIsEnabled(GL_CULL_FACE);
        const GLboolean previousBlend = glIsEnabled(GL_BLEND);
        glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
        glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
        glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousArrayBuffer);
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glActiveTexture(GL_TEXTURE1);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture1);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_DEPTH_FUNC, &previousDepthFunction);
        glGetIntegerv(GL_BLEND_SRC_RGB, &previousBlendSourceRgb);
        glGetIntegerv(GL_BLEND_DST_RGB, &previousBlendDestinationRgb);
        glGetIntegerv(GL_BLEND_SRC_ALPHA, &previousBlendSourceAlpha);
        glGetIntegerv(GL_BLEND_DST_ALPHA, &previousBlendDestinationAlpha);
        glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);
        // HAND_MC: replace the layered flat sprite by a real extruded model.
        if (call.kind == Kind::Sprite) {
            if (const std::vector<float>* voxel = handVoxelFor(uiTileForItem(held), uiAtlas)) {
                call.vertices = *voxel;
            }
        }

        // The hand never sinks into walls: it gets its own depth range.
        glClear(GL_DEPTH_BUFFER_BIT);
        glEnable(GL_DEPTH_TEST);
        glDepthMask(GL_TRUE);
        glDisable(GL_CULL_FACE);
        glDisable(GL_BLEND);

        const Mat4 projection = Mat4::perspective(frame.fieldOfView, frame.aspect, 0.05f, 20.0f);
        const Mat4 mvp = projection * frame.bob * call.model;
        glUseProgram(program);
        glUniformMatrix4fv(glGetUniformLocation(program, "mvp"), 1, GL_FALSE, mvp.value.data());
        glUniform1f(glGetUniformLocation(program, "light"), frame.light);
        glUniform1i(glGetUniformLocation(program, "tex"), 0);
        glUniform1i(glGetUniformLocation(program, "glintTex"), 1);
        glUniform1i(glGetUniformLocation(program, "glintPass"), 0);
        GLuint texture = blockAtlas;
        if (call.kind == Kind::Arm && skinTexture != 0)
            texture = skinTexture;
        else if (call.kind == Kind::Sprite || call.kind == Kind::WoolBlock)
            texture = uiAtlas;
        else if (call.kind == Kind::Shield)
            texture = shieldTexture;
        else if (call.kind == Kind::Trident) // REDSTONE_TRIDENT_HAND
            texture = tridentTexture;
        glBindTexture(GL_TEXTURE_2D, texture);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(call.vertices.size() * sizeof(float)),
                     call.vertices.data(), GL_STREAM_DRAW);
        glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(call.vertices.size() / 10));

        const bool enchanted =
            held.efficiencyLevel != 0 || held.unbreakingLevel != 0 || held.mending ||
            std::any_of(held.extraEnchantments.begin(), held.extraEnchantments.end(),
                        [](std::uint8_t level) { return level != 0; }) ||
            (held.isCraftItem() && held.craftItem == CraftItem::EnchantedBook);
        if (enchanted && glintTexture != 0 && texture == uiAtlas && call.kind == Kind::Sprite) {
            glActiveTexture(GL_TEXTURE1);
            glBindTexture(GL_TEXTURE_2D, glintTexture);
            glActiveTexture(GL_TEXTURE0);
            glUniform1i(glGetUniformLocation(program, "glintPass"), 1);
            const float glintTime = std::fmod(
                static_cast<float>(std::chrono::duration<double>(
                                       std::chrono::steady_clock::now().time_since_epoch())
                                       .count()),
                4096.0f);
            glUniform1f(glGetUniformLocation(program, "glintTime"), glintTime);
            glEnable(GL_BLEND);
            glBlendFunc(GL_SRC_ALPHA, GL_ONE); // ENCHANT_GLINT_V2: additive
            glDepthFunc(GL_LEQUAL);
            glDepthMask(GL_FALSE);
            glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(call.vertices.size() / 10));
            glDepthMask(previousDepthMask);
            glDepthFunc(static_cast<GLenum>(previousDepthFunction));
            glBlendFuncSeparate(static_cast<GLenum>(previousBlendSourceRgb),
                                static_cast<GLenum>(previousBlendDestinationRgb),
                                static_cast<GLenum>(previousBlendSourceAlpha),
                                static_cast<GLenum>(previousBlendDestinationAlpha));
            if (previousBlend == GL_FALSE)
                glDisable(GL_BLEND);
        }

        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(GL_TEXTURE1);
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture1));
        glActiveTexture(static_cast<GLenum>(previousActiveTexture));
        glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousArrayBuffer));
        glBindVertexArray(static_cast<GLuint>(previousVao));
        glUseProgram(static_cast<GLuint>(previousProgram));
        glDepthMask(previousDepthMask);
        if (previousDepthTest == GL_FALSE)
            glDisable(GL_DEPTH_TEST);
        if (previousCull == GL_TRUE)
            glEnable(GL_CULL_FACE);
        if (previousBlend == GL_TRUE)
            glEnable(GL_BLEND);
    }

    // ---- geometry (no OpenGL, so it can be unit tested) ----------------------

    static Block blockForItem(const ItemStack& stack) {
        if (stack.isCraftItem()) {
            if (stack.craftItem == CraftItem::CraftingTable)
                return Block::CraftingTable;
            if (stack.craftItem == CraftItem::Furnace)
                return Block::Furnace;
            if (stack.craftItem == CraftItem::Chest)
                return Block::Chest;
            if (stack.craftItem == CraftItem::Bed)
                return Block::BedFootNorth;
            if (isDyedBedItem(stack.craftItem)) {
                return makeDyedBedBlock(bedItemColor(stack.craftItem), false, 0);
            }
            // Placeable plank items are blocks in the hand, not flat sprites.
            // Keep every plank kind consistent: Wood / Jungle / Acacia / Birch / Dark Oak.
            if (stack.craftItem == CraftItem::WoodenPlanks)
                return Block::OakPlanks;
            if (stack.craftItem == CraftItem::JunglePlanks)
                return Block::Wood;
            if (stack.craftItem == CraftItem::AcaciaPlanks)
                return Block::Wood;
            if (stack.craftItem == CraftItem::BirchPlanks)
                return Block::BirchPlanks;
            if (stack.craftItem == CraftItem::DarkOakPlanks)
                return Block::DarkOakPlanks;
            if (isExtraPlanksItem(stack.craftItem))
                return planksBlockOf(stack.craftItem); // WOOD_DOORS
            if (stack.craftItem == CraftItem::FlowerPot)
                return Block::FlowerPot;
            // DOOR_ITEMS: the oak door is held as the flat item (no block here).
            return Block::Air;
        }
        if (stack.isTool() || stack.isArmor())
            return Block::Air;
        if (signItemIndex(stack.type) >= 0)
            return Block::Air; // WOOD_SIGN_ITEMS: flat icon
        return stack.type;
    }

    // -1 when the item has no icon in the UI atlas.
    static int uiTileForItem(const ItemStack& stack) {
        if (!stack.isTool() && !stack.isArmor() && !stack.isCraftItem()) { // WOOD_SIGN_ITEMS
            const int signTile = signItemUiTile(stack.type);
            if (signTile >= 0)
                return signTile;
        }
        if (stack.isTool()) {
            switch (stack.tool) {
            case ToolType::WoodenPickaxe:
                return static_cast<int>(UiTextureTile::WoodenPickaxe);
            case ToolType::WoodenAxe:
                return static_cast<int>(UiTextureTile::WoodenAxe);
            case ToolType::WoodenShovel:
                return static_cast<int>(UiTextureTile::WoodenShovel);
            case ToolType::WoodenHoe:
                return static_cast<int>(UiTextureTile::WoodenHoe);
            case ToolType::WoodenSword:
                return static_cast<int>(UiTextureTile::WoodenSword);
            case ToolType::StonePickaxe:
                return static_cast<int>(UiTextureTile::StonePickaxe);
            case ToolType::StoneAxe:
                return static_cast<int>(UiTextureTile::StoneAxe);
            case ToolType::StoneShovel:
                return static_cast<int>(UiTextureTile::StoneShovel);
            case ToolType::StoneHoe:
                return static_cast<int>(UiTextureTile::StoneHoe);
            case ToolType::StoneSword:
                return static_cast<int>(UiTextureTile::StoneSword);
            case ToolType::IronPickaxe:
                return static_cast<int>(UiTextureTile::IronPickaxe);
            case ToolType::IronAxe:
                return static_cast<int>(UiTextureTile::IronAxe);
            case ToolType::IronSword:
                return static_cast<int>(UiTextureTile::IronSword);
            case ToolType::IronShovel:
                return static_cast<int>(UiTextureTile::IronShovel);
            case ToolType::IronHoe:
                return static_cast<int>(UiTextureTile::IronHoe);
            case ToolType::DiamondPickaxe:
                return static_cast<int>(UiTextureTile::DiamondPickaxe);
            case ToolType::DiamondAxe:
                return static_cast<int>(UiTextureTile::DiamondAxe);
            case ToolType::DiamondSword:
                return static_cast<int>(UiTextureTile::DiamondSword);
            case ToolType::DiamondShovel:
                return static_cast<int>(UiTextureTile::DiamondShovel);
            case ToolType::DiamondHoe:
                return static_cast<int>(UiTextureTile::DiamondHoe);
            case ToolType::GoldPickaxe:
                return static_cast<int>(UiTextureTile::GoldenPickaxe);
            case ToolType::GoldAxe:
                return static_cast<int>(UiTextureTile::GoldenAxe);
            case ToolType::GoldShovel:
                return static_cast<int>(UiTextureTile::GoldenShovel);
            case ToolType::GoldHoe:
                return static_cast<int>(UiTextureTile::GoldenHoe);
            case ToolType::GoldSword:
                return static_cast<int>(UiTextureTile::GoldenSword);
            case ToolType::CopperPickaxe:
                return static_cast<int>(UiTextureTile::CopperPickaxe);
            case ToolType::CopperAxe:
                return static_cast<int>(UiTextureTile::CopperAxe);
            case ToolType::CopperShovel:
                return static_cast<int>(UiTextureTile::CopperShovel);
            case ToolType::CopperHoe:
                return static_cast<int>(UiTextureTile::CopperHoe);
            case ToolType::CopperSword:
                return static_cast<int>(UiTextureTile::CopperSword);
            case ToolType::NetheritePickaxe:
                return static_cast<int>(UiTextureTile::NetheritePickaxe);
            case ToolType::NetheriteAxe:
                return static_cast<int>(UiTextureTile::NetheriteAxe);
            case ToolType::NetheriteShovel:
                return static_cast<int>(UiTextureTile::NetheriteShovel);
            case ToolType::NetheriteHoe:
                return static_cast<int>(UiTextureTile::NetheriteHoe);
            case ToolType::NetheriteSword:
                return static_cast<int>(UiTextureTile::NetheriteSword);
            case ToolType::Shears:
                return static_cast<int>(UiTextureTile::Shears);
            case ToolType::Brush:
                return static_cast<int>(UiTextureTile::Brush);
            // SPEARS_RENDER
            case ToolType::WoodenSpear:
                return static_cast<int>(UiTextureTile::WoodenSpear);
            case ToolType::StoneSpear:
                return static_cast<int>(UiTextureTile::StoneSpear);
            case ToolType::CopperSpear:
                return static_cast<int>(UiTextureTile::CopperSpear);
            case ToolType::IronSpear:
                return static_cast<int>(UiTextureTile::IronSpear);
            case ToolType::GoldSpear:
                return static_cast<int>(UiTextureTile::GoldenSpear);
            case ToolType::DiamondSpear:
                return static_cast<int>(UiTextureTile::DiamondSpear);
            case ToolType::None:
                break;
            }
            return -1;
        }
        if (stack.isCraftItem()) {
            if (isBannerPatternItem(stack.craftItem)) // BANNER_PATTERN_ITEMS
                return static_cast<int>(UiTextureTile::BannerPatternItem) +
                       bannerPatternItemIndex(stack.craftItem);
            switch (stack.craftItem) {
            case CraftItem::WoodenPlanks:
                return static_cast<int>(UiTextureTile::WoodenPlanks);
            case CraftItem::JunglePlanks:
                return static_cast<int>(UiTextureTile::JunglePlanks);
            case CraftItem::AcaciaPlanks:
                return static_cast<int>(UiTextureTile::AcaciaPlanks);
            case CraftItem::BirchPlanks:
                return static_cast<int>(UiTextureTile::BirchPlanks);
            case CraftItem::DarkOakPlanks:
                return static_cast<int>(UiTextureTile::DarkOakPlanks);
            case CraftItem::SprucePlanks:
                return static_cast<int>(UiTextureTile::SprucePlanks);
            case CraftItem::MangrovePlanks:
                return static_cast<int>(UiTextureTile::MangrovePlanks);
            case CraftItem::CherryPlanks:
                return static_cast<int>(UiTextureTile::CherryPlanks);
            case CraftItem::PaleOakPlanks:
                return static_cast<int>(UiTextureTile::PaleOakPlanks);
            case CraftItem::BambooPlanks:
                return static_cast<int>(UiTextureTile::BambooPlanks);
            case CraftItem::CrimsonPlanks:
                return static_cast<int>(UiTextureTile::CrimsonPlanks);
            case CraftItem::WarpedPlanks:
                return static_cast<int>(UiTextureTile::WarpedPlanks);
            case CraftItem::PoplarPlanks:
                return static_cast<int>(UiTextureTile::PoplarPlanks);
            case CraftItem::MelonSeeds: // MELON_STEMS
                return 318;
            case CraftItem::PumpkinSeeds:
                return 319;
            case CraftItem::Beetroot:
                return 311; // BEETROOT_HAND
            case CraftItem::BeetrootSeeds:
                return 312; // BEETROOT_HAND
            case CraftItem::SweetBerries:
                return static_cast<int>(UiTextureTile::SweetBerries);
            case CraftItem::CocoaBeans: // COCOA
                return static_cast<int>(UiTextureTile::CocoaBeans);
            case CraftItem::Cookie: // COCOA_RECIPES
                return static_cast<int>(UiTextureTile::Cookie);
            case CraftItem::Bow: // PLAYER_BOW / BOW_ANIM: the drawing pictures
                switch (bowHandFrame) {
                case 1:
                    return static_cast<int>(UiTextureTile::BowPulling0);
                case 2:
                    return static_cast<int>(UiTextureTile::BowPulling1);
                case 3:
                    return static_cast<int>(UiTextureTile::BowPulling2);
                default:
                    return static_cast<int>(UiTextureTile::Bow);
                }
            case CraftItem::Bone:
                return static_cast<int>(UiTextureTile::Bone); // SKELETON
            case CraftItem::BoneMeal:
                return static_cast<int>(UiTextureTile::WhiteDye); // COMPOSTER
            case CraftItem::Arrow:
                return static_cast<int>(UiTextureTile::Arrow); // SKELETON
            case CraftItem::SlimeBall:
                return static_cast<int>(UiTextureTile::SlimeBall); // SLIME_LOOT
            case CraftItem::GoldenCarrot:
                return static_cast<int>(UiTextureTile::GoldenCarrot); // GOLDEN_CARROT
            case CraftItem::NightVisionPotion:
                return static_cast<int>(UiTextureTile::NightVisionPotion); // POTIONS_2
            case CraftItem::RegenerationPotion:
                return static_cast<int>(UiTextureTile::RegenerationPotion); // POTIONS_2
            case CraftItem::WaterBreathingPotion:
                return static_cast<int>(UiTextureTile::WaterBreathingPotion); // POTIONS_3
            case CraftItem::JumpBoostPotion:
                return static_cast<int>(UiTextureTile::JumpBoostPotion); // POTIONS_3
            case CraftItem::MilkBucket:
                return static_cast<int>(UiTextureTile::MilkBucket); // MILK_BUCKET
            case CraftItem::String:
                return static_cast<int>(UiTextureTile::String); // SPIDER_LOOT
            case CraftItem::SpiderEye:
                return static_cast<int>(UiTextureTile::SpiderEye); // SPIDER_LOOT
            case CraftItem::GoldenApple:
                return static_cast<int>(UiTextureTile::GoldenApple); // GOLDEN_APPLE
            case CraftItem::GlowstoneDust:
                return static_cast<int>(UiTextureTile::GlowstoneDust); // GLOWSTONE_DUST
            case CraftItem::FermentedSpiderEye:
                return static_cast<int>(UiTextureTile::FermentedSpiderEye); // FERMENTED_SPIDER_EYE
            case CraftItem::SlownessPotion:
                return static_cast<int>(UiTextureTile::SlownessPotion); // FERMENTED_SPIDER_EYE
            case CraftItem::SplashSpeedPotion:
                return static_cast<int>(UiTextureTile::SplashSpeedPotion); // REDSTONE_SPLASH_ICONS
            case CraftItem::SplashFireResistancePotion:
                return static_cast<int>(
                    UiTextureTile::SplashFireResistancePotion); // REDSTONE_SPLASH_ICONS
            case CraftItem::SplashNightVisionPotion:
                return static_cast<int>(
                    UiTextureTile::SplashNightVisionPotion); // REDSTONE_SPLASH_ICONS
            case CraftItem::SplashRegenerationPotion:
                return static_cast<int>(
                    UiTextureTile::SplashRegenerationPotion); // REDSTONE_SPLASH_ICONS
            case CraftItem::SplashWaterBreathingPotion:
                return static_cast<int>(
                    UiTextureTile::SplashWaterBreathingPotion); // REDSTONE_SPLASH_ICONS
            case CraftItem::SplashJumpBoostPotion:
                return static_cast<int>(
                    UiTextureTile::SplashJumpBoostPotion); // REDSTONE_SPLASH_ICONS
            case CraftItem::SplashSlownessPotion:
                return static_cast<int>(
                    UiTextureTile::SplashSlownessPotion); // REDSTONE_SPLASH_ICONS
            case CraftItem::SplashInvisibilityPotion:
                return static_cast<int>(
                    UiTextureTile::SplashInvisibilityPotion); // REDSTONE_SPLASH_ICONS
            case CraftItem::SplashWeaknessPotion:
                return static_cast<int>(
                    UiTextureTile::SplashWeaknessPotion); // REDSTONE_SPLASH_ICONS
            case CraftItem::SplashHarmingPotion:
                return static_cast<int>(
                    UiTextureTile::SplashHarmingPotion); // REDSTONE_SPLASH_ICONS
            case CraftItem::SplashHealingPotion:
                return static_cast<int>(
                    UiTextureTile::SplashHealingPotion); // REDSTONE_SPLASH_ICONS
            case CraftItem::PoisonPotion:
                return static_cast<int>(UiTextureTile::PoisonPotion); // REDSTONE_POISON_POTION
            case CraftItem::SplashPoisonPotion:
                return static_cast<int>(
                    UiTextureTile::SplashPoisonPotion); // REDSTONE_POISON_POTION
            case CraftItem::StrengthPotion: // REDSTONE_STRENGTH_POTION
                return static_cast<int>(UiTextureTile::StrengthPotion);
            case CraftItem::SplashStrengthPotion:
                return static_cast<int>(UiTextureTile::SplashStrengthPotion);
            case CraftItem::Trident:
                return static_cast<int>(UiTextureTile::Trident); // REDSTONE_TRIDENT_ITEM
            case CraftItem::HarmingPotion:
                return static_cast<int>(UiTextureTile::HarmingPotion); // FERMENTED_SPIDER_EYE
            case CraftItem::WeaknessPotion:
                return static_cast<int>(UiTextureTile::WeaknessPotion); // FERMENTED_SPIDER_EYE
            case CraftItem::InvisibilityPotion:
                return static_cast<int>(UiTextureTile::InvisibilityPotion); // INVISIBILITY
            case CraftItem::PhantomMembrane:
                return static_cast<int>(UiTextureTile::PhantomMembrane); // REDSTONE_SLOW_FALLING
            case CraftItem::BlazeRod:
                return static_cast<int>(UiTextureTile::BlazeRod); // REDSTONE_BLAZE_GHAST_ITEMS
            case CraftItem::GhastTear:
                return static_cast<int>(UiTextureTile::GhastTear); // REDSTONE_BLAZE_GHAST_ITEMS
            case CraftItem::BlazePowder:
                return static_cast<int>(UiTextureTile::BlazePowder); // REDSTONE_BLAZE_POWDER
            case CraftItem::SlowFallingPotion:
                return static_cast<int>(UiTextureTile::SlowFallingPotion); // REDSTONE_SLOW_FALLING
            case CraftItem::RawCod:
                return static_cast<int>(UiTextureTile::RawCod); // FISH_ITEMS
            case CraftItem::RawSalmon:
                return static_cast<int>(UiTextureTile::RawSalmon); // FISH_ITEMS
            case CraftItem::TropicalFish:
                return static_cast<int>(UiTextureTile::TropicalFish); // FISH_ITEMS
            case CraftItem::CookedCod:
                return static_cast<int>(UiTextureTile::CookedCod); // FISH_ITEMS
            case CraftItem::CookedSalmon:
                return static_cast<int>(UiTextureTile::CookedSalmon); // FISH_ITEMS
            case CraftItem::InkSac:
                return static_cast<int>(UiTextureTile::InkSac); // FISH_ITEMS
            case CraftItem::LapisLazuli:
                return static_cast<int>(UiTextureTile::LapisLazuli);
            case CraftItem::RedstoneDust:
                return static_cast<int>(UiTextureTile::RedstoneDust);
            case CraftItem::EmptyGlassBottle:
                return static_cast<int>(UiTextureTile::EmptyGlassBottle);
            case CraftItem::NetherWart:
                return static_cast<int>(UiTextureTile::NetherWart);
            case CraftItem::WaterBottle:
                return static_cast<int>(UiTextureTile::WaterBottle);
            case CraftItem::AwkwardPotion:
                return static_cast<int>(UiTextureTile::AwkwardPotion);
            case CraftItem::SpeedPotion:
                return static_cast<int>(UiTextureTile::SpeedPotion);
            case CraftItem::MelonSlice:
                return static_cast<int>(UiTextureTile::MelonSlice);
            case CraftItem::GoldNugget:
                return static_cast<int>(UiTextureTile::GoldNugget);
            case CraftItem::CopperNugget:
                return static_cast<int>(UiTextureTile::CopperNugget);
            case CraftItem::IronNugget:
                return static_cast<int>(UiTextureTile::IronNugget);
            case CraftItem::Book:
                return static_cast<int>(UiTextureTile::Book);
            case CraftItem::GlisteringMelonSlice:
                return static_cast<int>(UiTextureTile::GlisteringMelonSlice);
            case CraftItem::HealingPotion:
                return static_cast<int>(UiTextureTile::HealingPotion);
            case CraftItem::MagmaCream:
                return static_cast<int>(UiTextureTile::MagmaCream);
            case CraftItem::FireResistancePotion:
                return static_cast<int>(UiTextureTile::FireResistancePotion);
            case CraftItem::Sugar:
                return static_cast<int>(UiTextureTile::Sugar);
            case CraftItem::SugarCane:
                return static_cast<int>(UiTextureTile::SugarCane);
            case CraftItem::Snowball:
                return static_cast<int>(UiTextureTile::Snowball); // SNOWBALL
            case CraftItem::EnderPearl:
                return static_cast<int>(UiTextureTile::EnderPearl); // REDSTONE_ENDER_PEARL
            case CraftItem::DriedKelp:
                return static_cast<int>(UiTextureTile::DriedKelp);
            case CraftItem::ClayBall:
                return static_cast<int>(UiTextureTile::ClayBall);
            case CraftItem::Brick:
                return static_cast<int>(UiTextureTile::Brick);
            case CraftItem::FlowerPot:
                return static_cast<int>(UiTextureTile::FlowerPot);
            case CraftItem::BrewingStand:
                return static_cast<int>(UiTextureTile::BrewingStand); // BREWING_STAND
            case CraftItem::Hopper:
                return static_cast<int>(UiTextureTile::Hopper); // HOPPER_BLOCK
            case CraftItem::HoneyBottle:
                return static_cast<int>(UiTextureTile::HoneyBottle); // HONEY_BOTTLE
            case CraftItem::PrismarineShard:
                return static_cast<int>(UiTextureTile::PrismarineShard); // PRISMARINE
            case CraftItem::PrismarineCrystals:
                return static_cast<int>(UiTextureTile::PrismarineCrystals); // PRISMARINE
            case CraftItem::Quartz:
                return static_cast<int>(UiTextureTile::Quartz); // REDSTONE_COMPARATOR
            case CraftItem::Comparator:
                return static_cast<int>(UiTextureTile::Comparator); // REDSTONE_COMPARATOR
            case CraftItem::OakDoor:
                return static_cast<int>(UiTextureTile::OakDoor);
            case CraftItem::SpruceDoor:
                return static_cast<int>(UiTextureTile::SpruceDoor);
            case CraftItem::BirchDoor:
                return static_cast<int>(UiTextureTile::BirchDoor);
            case CraftItem::JungleDoor:
                return static_cast<int>(UiTextureTile::JungleDoor);
            case CraftItem::AcaciaDoor:
                return static_cast<int>(UiTextureTile::AcaciaDoor);
            case CraftItem::DarkOakDoor:
                return static_cast<int>(UiTextureTile::DarkOakDoor);
            case CraftItem::MangroveDoor:
                return static_cast<int>(UiTextureTile::MangroveDoor);
            case CraftItem::CherryDoor:
                return static_cast<int>(UiTextureTile::CherryDoor);
            case CraftItem::PaleOakDoor:
                return static_cast<int>(UiTextureTile::PaleOakDoor);
            case CraftItem::BambooDoor:
                return static_cast<int>(UiTextureTile::BambooDoor);
            case CraftItem::CrimsonDoor:
                return static_cast<int>(UiTextureTile::CrimsonDoor);
            case CraftItem::WarpedDoor:
                return static_cast<int>(UiTextureTile::WarpedDoor);
            case CraftItem::PoplarDoor:
                return static_cast<int>(UiTextureTile::PoplarDoor);
            case CraftItem::IronDoor:
                return static_cast<int>(UiTextureTile::IronDoor);
            case CraftItem::CopperDoor:
                return static_cast<int>(UiTextureTile::CopperDoor);
            case CraftItem::ExposedCopperDoor:
                return static_cast<int>(UiTextureTile::ExposedCopperDoor);
            case CraftItem::WeatheredCopperDoor:
                return static_cast<int>(UiTextureTile::WeatheredCopperDoor);
            case CraftItem::OxidizedCopperDoor:
                return static_cast<int>(UiTextureTile::OxidizedCopperDoor);
            case CraftItem::Kelp:
                return static_cast<int>(UiTextureTile::Kelp);
            case CraftItem::Stick:
                return static_cast<int>(UiTextureTile::Stick);
            case CraftItem::Coal:
                return static_cast<int>(UiTextureTile::Coal);
            case CraftItem::RawIron:
                return static_cast<int>(UiTextureTile::RawIron);
            case CraftItem::RawCopper:
                return static_cast<int>(UiTextureTile::RawCopper);
            case CraftItem::CopperIngot:
                return static_cast<int>(UiTextureTile::CopperIngot);
            case CraftItem::RawGold:
                return static_cast<int>(UiTextureTile::RawGold);
            case CraftItem::GoldIngot:
                return static_cast<int>(UiTextureTile::GoldIngot);
            case CraftItem::Wheat:
                return static_cast<int>(UiTextureTile::Wheat);
            case CraftItem::Carrot:
                return static_cast<int>(UiTextureTile::Carrot);
            case CraftItem::Potato:
                return static_cast<int>(UiTextureTile::Potato);
            case CraftItem::Diamond:
                return static_cast<int>(UiTextureTile::Diamond);
            case CraftItem::IronIngot:
                return static_cast<int>(UiTextureTile::IronIngot);
            case CraftItem::Charcoal:
                return static_cast<int>(UiTextureTile::Charcoal);
            case CraftItem::RawBeef:
                return static_cast<int>(UiTextureTile::RawBeef);
            case CraftItem::CookedBeef:
                return static_cast<int>(UiTextureTile::CookedBeef);
            case CraftItem::RawMutton:
                return static_cast<int>(UiTextureTile::RawMutton);
            case CraftItem::CookedMutton:
                return static_cast<int>(UiTextureTile::CookedMutton);
            case CraftItem::RawPorkchop:
                return static_cast<int>(UiTextureTile::RawBeef);
            case CraftItem::CookedPorkchop:
                return static_cast<int>(UiTextureTile::CookedBeef);
            case CraftItem::RawChicken:
                return static_cast<int>(UiTextureTile::RawMutton);
            case CraftItem::CookedChicken:
                return static_cast<int>(UiTextureTile::CookedMutton);
            case CraftItem::RawRabbit:
                return static_cast<int>(UiTextureTile::RawRabbit);
            case CraftItem::CookedRabbit:
                return static_cast<int>(UiTextureTile::CookedRabbit);
            case CraftItem::Bread:
                return static_cast<int>(UiTextureTile::Bread);
            case CraftItem::BakedPotato:
                return static_cast<int>(UiTextureTile::BakedPotato);
            case CraftItem::PoisonousPotato:
                return static_cast<int>(UiTextureTile::PoisonousPotato);
            case CraftItem::RabbitFoot:
                return static_cast<int>(UiTextureTile::RabbitFoot);
            case CraftItem::RottenFlesh:
                return static_cast<int>(UiTextureTile::RottenFlesh);
            case CraftItem::WheatSeeds:
                return static_cast<int>(UiTextureTile::WheatSeeds);
            case CraftItem::Apple:
                return static_cast<int>(UiTextureTile::Apple);
            case CraftItem::Shield:
                return static_cast<int>(UiTextureTile::Shield);
            case CraftItem::Bed:
                return static_cast<int>(UiTextureTile::Bed);
            case CraftItem::WhiteBed:
            case CraftItem::OrangeBed:
            case CraftItem::MagentaBed:
            case CraftItem::LightBlueBed:
            case CraftItem::YellowBed:
            case CraftItem::LimeBed:
            case CraftItem::PinkBed:
            case CraftItem::GrayBed:
            case CraftItem::LightGrayBed:
            case CraftItem::CyanBed:
            case CraftItem::PurpleBed:
            case CraftItem::BlueBed:
            case CraftItem::BrownBed:
            case CraftItem::GreenBed:
            case CraftItem::RedBed:
            case CraftItem::BlackBed:
                return static_cast<int>(UiTextureTile::Bed);
            case CraftItem::Wool:
                return static_cast<int>(UiTextureTile::Wool);
            case CraftItem::WhiteWool:
            case CraftItem::OrangeWool:
            case CraftItem::MagentaWool:
            case CraftItem::LightBlueWool:
            case CraftItem::YellowWool:
            case CraftItem::LimeWool:
            case CraftItem::PinkWool:
            case CraftItem::GrayWool:
            case CraftItem::LightGrayWool:
            case CraftItem::CyanWool:
            case CraftItem::PurpleWool:
            case CraftItem::BlueWool:
            case CraftItem::BrownWool:
            case CraftItem::GreenWool:
            case CraftItem::RedWool:
            case CraftItem::BlackWool:
                return static_cast<int>(UiTextureTile::WhiteWool) +
                       static_cast<int>(woolItemColor(stack.craftItem));
            case CraftItem::Flint:
                return static_cast<int>(UiTextureTile::Flint);
            case CraftItem::FlintAndSteel:
                return static_cast<int>(UiTextureTile::FlintAndSteel);
            case CraftItem::Gunpowder:
                return static_cast<int>(UiTextureTile::Gunpowder);
            case CraftItem::Leather:
                return static_cast<int>(UiTextureTile::Leather);
            case CraftItem::TadpoleBucket:
                return static_cast<int>(UiTextureTile::TadpoleBucket); // TADPOLE_BUCKET
            case CraftItem::CodBucket:
                return static_cast<int>(UiTextureTile::CodBucket); // FISH_BUCKET
            case CraftItem::SalmonBucket:
                return static_cast<int>(UiTextureTile::SalmonBucket); // FISH_BUCKET
            case CraftItem::PufferfishBucket:
                return static_cast<int>(UiTextureTile::PufferfishBucket); // FISH_BUCKET
            case CraftItem::TropicalFishBucket:
                return static_cast<int>(UiTextureTile::TropicalFishBucket); // FISH_BUCKET
            case CraftItem::AxolotlBucket:
                return static_cast<int>(UiTextureTile::AxolotlBucket); // AXOLOTL_BUCKET
            case CraftItem::ArmadilloScute:
                return static_cast<int>(UiTextureTile::ArmadilloScute);
            case CraftItem::RabbitHide:
                return static_cast<int>(UiTextureTile::RabbitHide);
            case CraftItem::PumpkinPie:
                return static_cast<int>(UiTextureTile::PumpkinPie);
            case CraftItem::RabbitStew:
                return static_cast<int>(UiTextureTile::RabbitStew);
            case CraftItem::AncientDebris: // NETHERITE
        return static_cast<int>(UiTextureTile::AncientDebris);
    case CraftItem::NetheriteScrap: // NETHERITE
        return static_cast<int>(UiTextureTile::NetheriteScrap);
    case CraftItem::OminousBottle: // OMINOUS_BOTTLE
        return static_cast<int>(UiTextureTile::OminousBottle);
    case CraftItem::GlowInkSac: // GLOW_INK
        return static_cast<int>(UiTextureTile::GlowInkSac);
    case CraftItem::ItemFrame: // ITEM_FRAME
        return static_cast<int>(UiTextureTile::ItemFrame);
    case CraftItem::Lead: // LEADS
        return static_cast<int>(UiTextureTile::Lead);
    case CraftItem::ArmorStand: // ARMOR_STAND
        return static_cast<int>(UiTextureTile::ArmorStand);
    case CraftItem::NetheriteIngot: // NETHERITE
        return static_cast<int>(UiTextureTile::NetheriteIngot);
    case CraftItem::TotemOfUndying:
                return static_cast<int>(UiTextureTile::Totem);
            case CraftItem::Clock:
                return static_cast<int>(UiTextureTile::Clock);
            case CraftItem::Paper:
                return static_cast<int>(UiTextureTile::Paper); // CARTOGRAPHY_TABLE
            case CraftItem::Compass:
                return compassUiTile(); // MAPS
            case CraftItem::EmptyMap:
                return static_cast<int>(UiTextureTile::EmptyMap); // MAPS
            case CraftItem::FilledMap:
                return static_cast<int>(UiTextureTile::FilledMap); // MAPS
            case CraftItem::ChestMinecart:                         // CHEST_MINECART
                return 320;
            case CraftItem::OakBoat:
                return boatUiTile(CraftItem::OakBoat);
            case CraftItem::OakChestBoat:
                return boatUiTile(CraftItem::OakChestBoat);
            case CraftItem::SpruceBoat:
                return boatUiTile(CraftItem::SpruceBoat);
            case CraftItem::SpruceChestBoat:
                return boatUiTile(CraftItem::SpruceChestBoat);
            case CraftItem::BirchBoat:
                return boatUiTile(CraftItem::BirchBoat);
            case CraftItem::BirchChestBoat:
                return boatUiTile(CraftItem::BirchChestBoat);
            case CraftItem::JungleBoat:
                return boatUiTile(CraftItem::JungleBoat);
            case CraftItem::JungleChestBoat:
                return boatUiTile(CraftItem::JungleChestBoat);
            case CraftItem::AcaciaBoat:
                return boatUiTile(CraftItem::AcaciaBoat);
            case CraftItem::AcaciaChestBoat:
                return boatUiTile(CraftItem::AcaciaChestBoat);
            case CraftItem::DarkOakBoat:
                return boatUiTile(CraftItem::DarkOakBoat);
            case CraftItem::DarkOakChestBoat:
                return boatUiTile(CraftItem::DarkOakChestBoat);
            case CraftItem::MangroveBoat:
                return boatUiTile(CraftItem::MangroveBoat);
            case CraftItem::MangroveChestBoat:
                return boatUiTile(CraftItem::MangroveChestBoat);
            case CraftItem::CherryBoat:
                return boatUiTile(CraftItem::CherryBoat);
            case CraftItem::CherryChestBoat:
                return boatUiTile(CraftItem::CherryChestBoat);
            case CraftItem::PaleOakBoat:
                return boatUiTile(CraftItem::PaleOakBoat);
            case CraftItem::PaleOakChestBoat:
                return boatUiTile(CraftItem::PaleOakChestBoat);
            case CraftItem::PoplarBoat:
                return boatUiTile(CraftItem::PoplarBoat);
            case CraftItem::PoplarChestBoat:
                return boatUiTile(CraftItem::PoplarChestBoat);
            case CraftItem::Minecart:
                return static_cast<int>(UiTextureTile::MinecartIcon); // RAILS
            case CraftItem::TurtleScute:
                return static_cast<int>(UiTextureTile::TurtleScute); // TURTLE_SCUTE
            case CraftItem::Bucket:
                return static_cast<int>(UiTextureTile::Bucket);
            case CraftItem::WaterBucket:
                return static_cast<int>(UiTextureTile::WaterBucket);
            case CraftItem::LavaBucket:
                return static_cast<int>(UiTextureTile::LavaBucket); // LAVA_BUCKET
            case CraftItem::Count:
                return -1;
            default:
                return -1;
            }
        }
        return -1;
    }

    static Call buildCall(const ItemStack& held, float swing, float equip, bool hasSkin,
                          float skinWidth, float skinHeight, bool slim = false,
                          bool hasShieldTexture = false, float blockAmount = 0.0f,
                          float eatProgress = -1.0f) {
        Call call;
        // Raise from below the screen when the item changes.
        const float eased = 1.0f - (1.0f - equip) * (1.0f - equip);
        const float lift = -0.6f * (1.0f - eased);

        // Minecraft's attack swing: the hand pushes forward and sweeps across.
        const float squareRoot = std::sqrt(std::clamp(swing, 0.0f, 1.0f));
        const float sweep = std::sin(squareRoot * 3.14159265f);
        const float arc = std::sin(swing * swing * 3.14159265f);
        const Mat4 swingShift =
            translationMatrix({-0.4f * sweep, 0.2f * std::sin(squareRoot * 6.2831853f) + lift,
                               -0.2f * std::sin(swing * 3.14159265f)});
        const Mat4 swingTurn = handRotationY(45.0f - arc * 20.0f) *
                               rotationZMatrix(sweep * -20.0f) * rotationXMatrix(sweep * -80.0f) *
                               handRotationY(-45.0f);

        const Block block = blockForItem(held);
        const int bellIcon = isBellBlock(block) ? blockIconUiTile(Block::BellState0) : -1; // BELL
        const int uiTile = bellIcon >= 0 ? bellIcon : uiTileForItem(held);
        if (held.isCraftItem() && held.craftItem == CraftItem::Trident &&
            TridentTextureReady) { // REDSTONE_TRIDENT_HAND
            // trident_in_hand.json, firstperson_righthand: rotation 0,-90,25, translation -3,17,1
            call.kind = Kind::Trident;
            call.model = swingShift * translationMatrix({0.56f, -0.52f, -0.72f}) * swingTurn *
                         translationMatrix({-3.0f / 16.0f, 11.0f / 16.0f, 1.0f / 16.0f}) *
                         handRotationY(-90.0f) * handRotationZ(0.0f) *
                         handScale(1.0f, 1.0f, 1.0f); // REDSTONE_TRIDENT_HAND_TUNE
            appendHeldTrident(call.vertices, translationMatrix({0.0f, 0.2f * TridentCharge,
                                                                0.25f * TridentCharge}) *
                                                 call.model); // REDSTONE_TRIDENT_CHARGE
        } else if (held.isCraftItem() && held.craftItem == CraftItem::Shield && hasShieldTexture) {
            call.kind = Kind::Shield;
            appendHeldShield(call.vertices);
            call.model = swingShift *
                         translationMatrix({Pose::SpriteX - 0.52f * blockAmount,
                                            Pose::SpriteY + 0.30f * blockAmount,
                                            Pose::SpriteZ + 0.05f * blockAmount}) *
                         swingTurn * handRotationY(-12.0f + 30.0f * blockAmount) *
                         rotationZMatrix(-28.0f + 28.0f * blockAmount) * rotationXMatrix(6.0f) *
                         handScale(Pose::SpriteSize, Pose::SpriteSize, Pose::SpriteSize);
        } else if (held.isCraftItem() && held.craftItem == CraftItem::Wool) {
            call.kind = Kind::WoolBlock;
            appendHeldWoolBlock(call.vertices, uiTile);
            call.model = minecraftHeldModel(swingShift, swingTurn, lift, eatProgress, true);
        } else if (block != Block::Air && bellIcon < 0) {
            call.kind = Kind::Block;
            if (fenceItemIndex(block) >= 0)
                appendHeldFence(call.vertices, block); // WOOD_FENCE_MODELS
            else
                appendHeldBlock(call.vertices, block);
            call.model = minecraftHeldModel(swingShift, swingTurn, lift, eatProgress, true);
        } else if (uiTile >= 0) {
            call.kind = Kind::Sprite;
            appendHeldSprite(call.vertices, uiTile);
            call.model = minecraftHeldModel(swingShift, swingTurn, lift, eatProgress, false);
        } else if (held.empty()) {
            call.kind = Kind::Arm;
            call.model = armModel(swing, equip);
            appendArm(call.vertices, hasSkin, skinWidth, skinHeight, slim, call.model);
        }
        if (call.kind == Kind::Sprite && held.isCraftItem() &&
            (held.craftItem == CraftItem::Sugar || held.craftItem == CraftItem::SugarCane)) {
            call.model = call.model * handScale(0.92f, 0.92f, 0.92f);
        }
        if (call.kind == Kind::Sprite && held.isCraftItem() && held.craftItem == CraftItem::Bow) {
            if (bowHandFrame != 0)
                call.model = minecraftBowDrawModel(lift, bowHandFrame); // BOW_FIRST_PERSON
            else
                call.model = call.model * handRotationY(180.0f); // BOW_FLIP: idle bow
        }
        return call;
    }

  private:
    GLuint program{0};
    GLuint vao{0};
    GLuint vbo{0};
    GLuint skinTexture{0};
    GLuint shieldTexture{0};
    GLuint tridentTexture{0}; // REDSTONE_TRIDENT_HAND
    static inline bool TridentTextureReady{false};

  public:                                    // REDSTONE_TRIDENT_CHARGE_FIX
    static inline float TridentCharge{0.0f}; // 0..1
  private:
    float skinWidth{64.0f};
    float skinHeight{64.0f};
    bool slimArm{false};
    float swingProgress{0.0f};
    bool swinging{false};
    float equipProgress{1.0f};
    float blockBlend{0.0f}; // 0 = shield at rest, 1 = raised
    std::uint32_t lastKey{0};

    // HAND_MC: Minecraft's first-person item transform (ItemInHandRenderer + the item's
    // display transform). Units are blocks, camera space; the item is centred on the origin.
    static Mat4 minecraftHeldModel(const Mat4& swingShift, const Mat4& swingTurn, float lift,
                                   float eatProgress, bool cube) {
        const Mat4 display = cube
                                 ? handRotationY(45.0f) * handScale(0.4f, 0.4f, 0.4f)
                                 : translationMatrix({1.13f / 16.0f, 3.2f / 16.0f, 1.13f / 16.0f}) *
                                       handRotationY(-90.0f) * handRotationZ(25.0f) *
                                       handScale(0.68f, 0.68f, 0.68f);
        if (eatProgress >= 0.0f) {
            // Eating: no swing, the item travels to the mouth instead.
            return eatTransform(eatProgress) * translationMatrix({0.56f, -0.52f + lift, -0.72f}) *
                   display;
        }
        return swingShift * translationMatrix({0.56f, -0.52f, -0.72f}) * swingTurn * display;
    }

    // BOW_FIRST_PERSON: ItemInHandRenderer's pose while a bow is drawn (right hand). The bow
    // comes up beside the crosshair and points forward; pulling stretches it a little.
    // stage = bowHandFrame (1..3): the draw power is about 0.27 / 0.71 / 1.0 of Minecraft's
    // (t * t + 2 * t) / 3.
    static Mat4 minecraftBowDrawModel(float lift, int stage) {
        const float pull = stage >= 3 ? 1.0f : (stage == 2 ? 0.71f : 0.27f);
        const Mat4 display = translationMatrix({1.13f / 16.0f, 3.2f / 16.0f, 1.13f / 16.0f}) *
                             handRotationY(-90.0f) * handRotationZ(25.0f) *
                             handScale(0.68f, 0.68f, 0.68f);
        return translationMatrix({0.56f, -0.52f + lift, -0.72f}) *
               translationMatrix({-0.2785682f, 0.18344387f, 0.15731531f}) *
               handRotationX(-13.935f) * handRotationY(35.3f) * handRotationZ(-9.785f) *
               translationMatrix({0.0f, 0.0f, pull * 0.04f}) *
               handScale(1.0f, 1.0f, 1.0f + pull * 0.2f) * handRotationY(-45.0f) * display *
               handRotationY(180.0f); // BOW_FLIP: turn the bow around its vertical axis
    }

    // Minecraft's applyEatTransform. `elapsed` is the eaten fraction 0..1 of 32 ticks.
    static Mat4 eatTransform(float elapsed) {
        constexpr float Pi = 3.14159265f;
        const float remaining = 1.0f - std::clamp(elapsed, 0.0f, 1.0f);
        const float ticks = remaining * 32.0f + 1.0f; // remaining ticks + 1
        const float fraction = std::min(1.0f, ticks / 32.0f);
        const float bob = fraction < 0.8f ? std::abs(std::cos(ticks / 4.0f * Pi) * 0.1f) : 0.0f;
        const float travel = 1.0f - std::pow(fraction, 27.0f);
        return translationMatrix({0.0f, bob, 0.0f}) *
               translationMatrix({travel * 0.6f, travel * -0.5f, 0.0f}) *
               handRotationY(travel * 90.0f) * handRotationX(travel * 10.0f) *
               handRotationZ(travel * 30.0f);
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
        const int bottom =
            static_cast<int>(std::ceil(vMax * static_cast<float>(atlasHeight) - eps));
        const int width = right - left;
        const int height = bottom - top;
        if (rgba == nullptr || width < 1 || height < 1 || width > 256 || height > 256 || left < 0 ||
            top < 0 || right > atlasWidth || bottom > atlasHeight) {
            return out;
        }
        const auto opaque = [&](int column, int row) {
            if (column < 0 || row < 0 || column >= width || row >= height)
                return false;
            return rgba[(static_cast<std::size_t>(top + row) * atlasWidth +
                         static_cast<std::size_t>(left + column)) *
                            4 +
                        3] >= 128;
        };
        const float unit = 1.0f / static_cast<float>(std::max(width, height));
        const float t = 0.5f / 16.0f; // half thickness: the slab is 1/16 of the item thick
        const float tint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        const auto quad = [&](const float(&corner)[4][3], float u, float v, float shade) {
            for (int index : order)
                pushVertex(out, corner[index], u, v, tint, shade);
        };
        for (int row = 0; row < height; ++row) {
            for (int column = 0; column < width; ++column) {
                if (!opaque(column, row))
                    continue;
                const float u =
                    (static_cast<float>(left + column) + 0.5f) / static_cast<float>(atlasWidth);
                const float v =
                    (static_cast<float>(top + row) + 0.5f) / static_cast<float>(atlasHeight);
                const float x0 =
                    (static_cast<float>(column) - static_cast<float>(width) * 0.5f) * unit;
                const float x1 = x0 + unit;
                const float y1 =
                    (static_cast<float>(height) * 0.5f - static_cast<float>(row)) * unit;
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
        if (atlas == 0 || uiTile < 0)
            return nullptr;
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
                std::vector<unsigned char> pixels(static_cast<std::size_t>(width) *
                                                  static_cast<std::size_t>(height) * 4);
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
        if (handAtlasPixels.empty())
            return nullptr;
        auto found = handVoxelCache.find(uiTile);
        if (found == handVoxelCache.end()) {
            found = handVoxelCache
                        .emplace(uiTile, buildHandVoxel(handAtlasPixels.data(), handAtlasWidth,
                                                        handAtlasHeight,
                                                        TextureAtlasLayout::uiTileUv(uiTile)))
                        .first;
        }
        return found->second.empty() ? nullptr : &found->second;
    }

    static std::uint32_t itemKey(const ItemStack& stack) {
        if (stack.empty())
            return 0;
        return 1U + static_cast<std::uint32_t>(stack.type) +
               (static_cast<std::uint32_t>(stack.tool) << 8U) +
               (static_cast<std::uint32_t>(stack.craftItem) << 16U) +
               (static_cast<std::uint32_t>(stack.armor) << 24U);
    }

    void advanceAnimation(const ItemStack& held, const Frame& frame) {
        const float dt = std::clamp(frame.deltaTime, 0.0f, 0.1f);
        const std::uint32_t key = itemKey(held);
        if (key != lastKey) {
            lastKey = key;
            equipProgress = 0.0f;
        }
        equipProgress = std::min(1.0f, equipProgress + dt / Pose::EquipSeconds);
        if (!swinging && (frame.swingNow || frame.swingHeld)) {
            swinging = true;
            swingProgress = 0.0f;
        }
        if (swinging) {
            swingProgress += dt / Pose::SwingSeconds;
            if (swingProgress >= 1.0f) {
                swingProgress = 0.0f;
                swinging = frame.swingHeld;
            }
        }
    }

    static void pushVertex(std::vector<float>& out, const float position[3], float u, float v,
                           const float tint[4], float shade) {
        out.insert(out.end(), {position[0], position[1], position[2], u, v, tint[0], tint[1],
                               tint[2], tint[3], shade});
    }

    // ---- bare arm ------------------------------------------------------------
    struct SkinRegion {
        float x;
        float y;
        float width;
        float height;
    };

    // Brightness of a face, like Minecraft's entity lighting: two lights from
    // above and a 0.4 ambient floor. The normal is rotated into camera space.
    static float handLight(const Mat4& model, const float normal[3]) {
        const auto& m = model.value;
        const float x = m[0] * normal[0] + m[4] * normal[1] + m[8] * normal[2];
        const float y = m[1] * normal[0] + m[5] * normal[1] + m[9] * normal[2];
        const float z = m[2] * normal[0] + m[6] * normal[1] + m[10] * normal[2];
        const float first = std::max(0.0f, 0.16169f * x + 0.80845f * y - 0.56591f * z);
        const float second = std::max(0.0f, -0.16169f * x + 0.80845f * y + 0.56591f * z);
        return std::min(1.0f, (first + second) * 0.6f + 0.4f);
    }

    static void appendBox(std::vector<float>& out, const float minimum[3], const float maximum[3],
                          const SkinRegion regions[6], float skinWidth, float skinHeight,
                          const float tint[4], const Mat4& model) {
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        constexpr float uvCorners[4][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}};
        // Regions are written for the 64-wide layout; HD skins are just bigger.
        const float unit = skinWidth / 64.0f;
        const float centre[3] = {(minimum[0] + maximum[0]) * 0.5f, (minimum[1] + maximum[1]) * 0.5f,
                                 (minimum[2] + maximum[2]) * 0.5f};
        for (int face = 0; face < 6; ++face) {
            const SkinRegion& region = regions[face];
            const float u0 = region.x * unit / skinWidth;
            const float u1 = (region.x + region.width) * unit / skinWidth;
            const float vTop = region.y * unit / skinHeight;
            const float vBottom = (region.y + region.height) * unit / skinHeight;
            float corner[4][3];
            for (int index = 0; index < 4; ++index) {
                for (int axis = 0; axis < 3; ++axis) {
                    corner[index][axis] = Chunk::FaceCornerOffsets[face][index][axis] > 0.5f
                                              ? maximum[axis]
                                              : minimum[axis];
                }
            }
            // Outward normal of this face (from its first triangle).
            const float e1[3] = {corner[1][0] - corner[0][0], corner[1][1] - corner[0][1],
                                 corner[1][2] - corner[0][2]};
            const float e2[3] = {corner[2][0] - corner[0][0], corner[2][1] - corner[0][1],
                                 corner[2][2] - corner[0][2]};
            float normal[3] = {e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2],
                               e1[0] * e2[1] - e1[1] * e2[0]};
            const float length =
                std::sqrt(normal[0] * normal[0] + normal[1] * normal[1] + normal[2] * normal[2]);
            if (length > 0.0f) {
                for (float& component : normal)
                    component /= length;
            }
            const float outward = normal[0] * (corner[0][0] - centre[0]) +
                                  normal[1] * (corner[0][1] - centre[1]) +
                                  normal[2] * (corner[0][2] - centre[2]);
            if (outward < 0.0f) {
                for (float& component : normal)
                    component = -component;
            }
            const float shade = handLight(model, normal);
            for (int index : order) {
                pushVertex(out, corner[index], uvCorners[index][0] == 0.0f ? u0 : u1,
                           uvCorners[index][1] == 0.0f ? vBottom : vTop, tint, shade);
            }
        }
    }

    // Minecraft's first-person arm transform. Units are blocks, camera space
    // (+x right, +y up, looking down -z). The final 180 degree turn about X
    // converts this file's y-up arm into Minecraft's y-down model space.
    static Mat4 armModel(float swing, float equip) {
        constexpr float Pi = 3.14159265f;
        const float eased = 1.0f - (1.0f - equip) * (1.0f - equip);
        const float lowered = 1.0f - eased;
        const float progress = std::clamp(swing, 0.0f, 1.0f);
        const float root = std::sqrt(progress);
        const float shiftX = -0.3f * std::sin(root * Pi);
        const float shiftY = 0.4f * std::sin(root * 2.0f * Pi);
        const float shiftZ = -0.4f * std::sin(progress * Pi);
        const float sweep = std::sin(root * Pi);
        const float twist = std::sin(progress * progress * Pi);
        return translationMatrix({shiftX + Pose::ArmShiftX,
                                  shiftY + Pose::ArmShiftY - 0.6f * lowered,
                                  shiftZ + Pose::ArmShiftZ}) *
               handRotationY(45.0f) * handRotationY(sweep * Pose::ArmSwingYaw) *
               handRotationZ(twist * Pose::ArmSwingRoll) * translationMatrix({-1.0f, 3.6f, 3.5f}) *
               handRotationZ(120.0f) * handRotationX(200.0f) * handRotationY(-135.0f) *
               translationMatrix({5.6f, 0.0f, 0.0f}) * handRotationX(180.0f);
    }

    static bool looksSlim(std::string path) {
        std::transform(path.begin(), path.end(), path.begin(),
                       [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
        return path.find("alex") != std::string::npos || path.find("slim") != std::string::npos;
    }

    // The right arm: 4x12x4 px (3 px wide when slim), hanging down from the
    // shoulder (y = 0); the skin regions are the classic layout at (40,16),
    // the sleeve layer at (40,32).
    static void appendArm(std::vector<float>& out, bool hasSkin, float skinWidth, float skinHeight,
                          bool slim, const Mat4& model) {
        constexpr float px = 1.0f / 16.0f;
        const float w = slim ? 3.0f : 4.0f;
        const float minimum[3] = {(slim ? -7.0f : -8.0f) * px, (slim ? -12.5f : -12.0f) * px,
                                  -2.0f * px};
        const float maximum[3] = {-4.0f * px, (slim ? -0.5f : 0.0f) * px, 2.0f * px};
        // order: -x outer, +x inner, +y shoulder end, -y hand end, -z back, +z front
        const SkinRegion base[6] = {{40.0f, 20.0f, 4.0f, 12.0f},  {44.0f + w, 20.0f, 4.0f, 12.0f},
                                    {44.0f, 16.0f, w, 4.0f},      {44.0f + w, 16.0f, w, 4.0f},
                                    {48.0f + w, 20.0f, w, 12.0f}, {44.0f, 20.0f, w, 12.0f}};
        const SkinRegion sleeve[6] = {{40.0f, 36.0f, 4.0f, 12.0f},  {44.0f + w, 36.0f, 4.0f, 12.0f},
                                      {44.0f, 32.0f, w, 4.0f},      {44.0f + w, 32.0f, w, 4.0f},
                                      {48.0f + w, 36.0f, w, 12.0f}, {44.0f, 36.0f, w, 12.0f}};
        if (hasSkin) {
            const float opaque[4] = {1.0f, 1.0f, 1.0f, 4.0f};
            appendBox(out, minimum, maximum, base, skinWidth, skinHeight, opaque, model);
            if (skinHeight >= skinWidth) { // 64x64 skins have a sleeve layer
                const float grow = 0.25f * px;
                const float outerMin[3] = {minimum[0] - grow, minimum[1] - grow, minimum[2] - grow};
                const float outerMax[3] = {maximum[0] + grow, maximum[1] + grow, maximum[2] + grow};
                const float overlay[4] = {1.0f, 1.0f, 1.0f, 0.0f};
                appendBox(out, outerMin, outerMax, sleeve, skinWidth, skinHeight, overlay, model);
            }
        } else {
            const float sleeveEnd = maximum[1] - (maximum[1] - minimum[1]) * 0.30f;
            const float sleeveColour[4] = {0.00f, 0.62f, 0.62f, 3.0f};
            const float skinColour[4] = {0.80f, 0.58f, 0.45f, 3.0f};
            const float sleeveMin[3] = {minimum[0], sleeveEnd, minimum[2]};
            const float skinMax[3] = {maximum[0], sleeveEnd, maximum[2]};
            appendBox(out, sleeveMin, maximum, base, skinWidth, skinHeight, sleeveColour, model);
            appendBox(out, minimum, skinMax, base, skinWidth, skinHeight, skinColour, model);
        }
    }

    // ---- held block ------------------------------------------------------------
    // WOOD_FENCE_MODELS: a held fence is a post with a rail on each side, a held gate is the
    // closed gate (boxes from FenceShape.hpp), with the planks texture of the wood.
    static void appendHeldFence(std::vector<float>& out, Block block) {
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        constexpr float faceShade[6] = {0.6f, 0.6f, 1.0f, 0.5f, 0.8f, 0.8f};
        const float tint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
        BlockBox boxes[MaxShapeBoxes];
        const int count = fenceItemBoxes(block, boxes);
        const AtlasUvRect uv =
            TextureAtlasLayout::blockTileUv(static_cast<int>(Chunk::textureForBlock(block, 0)));
        for (int boxIndex = 0; boxIndex < count; ++boxIndex) {
            const BlockBox& b = boxes[boxIndex];
            const float lo[3] = {b.minX, b.minY, b.minZ};
            const float hi[3] = {b.maxX, b.maxY, b.maxZ};
            for (int face = 0; face < 6; ++face) {
                for (int index : order) {
                    float p[3];
                    for (int axis = 0; axis < 3; ++axis) {
                        p[axis] = Chunk::FaceCornerOffsets[face][index][axis] > 0.5f ? hi[axis]
                                                                                     : lo[axis];
                    }
                    float tu = 0.0f;
                    float tv = 0.0f;
                    fenceBoxFaceUv(face, p, tu, tv);
                    const float position[3] = {p[0] - 0.5f, p[1] - 0.5f, p[2] - 0.5f};
                    pushVertex(out, position, uv.u0 + (uv.u1 - uv.u0) * tu,
                               uv.vBottom + (uv.vTop - uv.vBottom) * tv, tint, faceShade[face]);
                }
            }
        }
    }

    static void appendHeldBlock(std::vector<float>& out, Block block) {
        if (isRailBlock(block)) { // RAILS: a flat track sprite in the hand
            constexpr float points[4][3] = {{-0.5f, 0.12f, 0.5f},
                                            {-0.5f, 0.12f, -0.5f},
                                            {0.5f, 0.12f, -0.5f},
                                            {0.5f, 0.12f, 0.5f}};
            constexpr float uvCorners[4][2] = {{0, 1}, {0, 0}, {1, 0}, {1, 1}};
            constexpr int order[6] = {0, 1, 2, 2, 3, 0};
            const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(
                static_cast<int>(Chunk::textureForBlock(block, static_cast<int>(BlockFace::Top))));
            const float tint[4] = {1, 1, 1, 0};
            for (int corner : order) {
                pushVertex(out, points[corner], uv.u0 + (uv.u1 - uv.u0) * uvCorners[corner][0],
                           uv.vBottom + (uv.vTop - uv.vBottom) * uvCorners[corner][1], tint, 1.0f);
            }
            return;
        }
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        constexpr float uvCorners[4][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}};
        constexpr float faceShade[6] = {0.6f, 0.6f, 1.0f, 0.5f, 0.8f, 0.8f};
        if (isBannerBlock(block)) { // BANNER
            const float plain[4] = {1.0f, 1.0f, 1.0f, 0.0f};
            emitBannerModel(
                bannerBlock(bannerColor(block)),
                [&](float x, float y, float z, float u, float v, int face, float) {
                    const float position[3] = {(x - 0.5f) * 0.54f, (y - 0.917f) * 0.54f,
                                               (z - 0.5f) * 0.54f};
                    pushVertex(out, position, u, v, plain, faceShade[face]);
                },
                bannerItemLayers(block));
            return;
        }
        if (isShapedFamilyBlock(block)) { // SHAPED_BLOCKS: slab, stairs, wall in the hand
            const float plainTint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
            emitShapedModel(block, [&](float x, float y, float z, float u, float v, int face) {
                const float position[3] = {x, y, z};
                pushVertex(out, position, u, v, plainTint, faceShade[face]);
            });
            return;
        }
        // Thin blocks keep their real silhouette in the hand instead of becoming cubes.
        const bool pressurePlate = redstone::isRedstonePressurePlate(block);
        const bool slab =
            isOakTrapdoorBlock(block) || redstone::isDaylightSensor(block) || pressurePlate;
        const float height = pressurePlate                       ? 0.0625f
                             : redstone::isDaylightSensor(block) ? 0.375f
                             : slab                              ? 0.1875f
                                                                 : 1.0f;
        const float horizontalScale = pressurePlate ? 0.875f : 1.0f;
        const float thickness = 2.0f / 16.0f;
        const float ironShapes[2][6] = {
            {-thickness * 0.5f, -0.5f, -0.5f, thickness * 0.5f, 0.5f, 0.5f},
            {-0.5f, -0.5f, -thickness * 0.5f, 0.5f, 0.5f, thickness * 0.5f}};
        const bool ironShape = block == Block::IronBars || block == Block::IronChain;
        const int shapeCount = block == Block::IronBars ? 2 : 1;
        for (int face = 0; face < 6; ++face) {
            // Side faces change height between their first two corners; top and bottom do not.
            const bool sideFace =
                Chunk::FaceCornerOffsets[face][0][1] != Chunk::FaceCornerOffsets[face][1][1];
            const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(
                static_cast<int>(Chunk::textureForBlock(block, face)));
            float tint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
            if (block == Block::Grass && face != static_cast<int>(BlockFace::Bottom)) {
                tint[0] = 0.57f;
                tint[1] = 0.74f;
                tint[2] = 0.35f;
                tint[3] = face == static_cast<int>(BlockFace::Top) ? 1.0f : 2.0f;
            } else if (block == Block::Leaves) {
                tint[0] = 0.36f;
                tint[1] = 0.78f;
                tint[2] = 0.24f;
                tint[3] = 1.0f;
            } else if (block == Block::JungleLeaves) {
                tint[0] = 0.90f;
                tint[1] = 1.0f;
                tint[2] = 0.88f;
                tint[3] = 1.0f;
            } else if (block == Block::AcaciaLeaves) {
                tint[0] = 0.62f;
                tint[1] = 1.0f;
                tint[2] = 0.30f;
                tint[3] = 1.0f;
            }
            const int boxes = ironShape ? shapeCount : 1;
            for (int box = 0; box < boxes; ++box) {
                const float minX =
                    block == Block::IronChain ? -thickness * 0.5f : ironShapes[box][0];
                const float minY = block == Block::IronChain ? -0.5f : ironShapes[box][1];
                const float minZ =
                    block == Block::IronChain ? -thickness * 0.5f : ironShapes[box][2];
                const float maxX =
                    block == Block::IronChain ? thickness * 0.5f : ironShapes[box][3];
                const float maxY = block == Block::IronChain ? 0.5f : ironShapes[box][4];
                const float maxZ =
                    block == Block::IronChain ? thickness * 0.5f : ironShapes[box][5];
                for (int index : order) {
                    float position[3];
                    if (ironShape) {
                        position[0] =
                            minX + Chunk::FaceCornerOffsets[face][index][0] * (maxX - minX);
                        position[1] =
                            minY + Chunk::FaceCornerOffsets[face][index][1] * (maxY - minY);
                        position[2] =
                            minZ + Chunk::FaceCornerOffsets[face][index][2] * (maxZ - minZ);
                    } else {
                        position[0] =
                            (Chunk::FaceCornerOffsets[face][index][0] - 0.5f) * horizontalScale;
                        position[1] = (Chunk::FaceCornerOffsets[face][index][1] - 0.5f) * height;
                        position[2] =
                            (Chunk::FaceCornerOffsets[face][index][2] - 0.5f) * horizontalScale;
                    }
                    float v = uvCorners[index][1] == 0.0f ? uv.vBottom : uv.vTop;
                    if (slab && sideFace && uvCorners[index][1] != 0.0f) {
                        v = uv.vBottom + (uv.vTop - uv.vBottom) * height; // thin strip of the tile
                    }
                    pushVertex(out, position, uvCorners[index][0] == 0.0f ? uv.u0 : uv.u1, v, tint,
                               faceShade[face]);
                }
            }
        }
    }

    static void appendHeldWoolBlock(std::vector<float>& out, int uiTile) {
        const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(uiTile);
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        constexpr float uvCorners[4][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}};
        constexpr float faceShade[6] = {0.6f, 0.6f, 1.0f, 0.5f, 0.8f, 0.8f};
        constexpr float tint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
        for (int face = 0; face < 6; ++face) {
            for (int index : order) {
                const float position[3] = {Chunk::FaceCornerOffsets[face][index][0] - 0.5f,
                                           Chunk::FaceCornerOffsets[face][index][1] - 0.5f,
                                           Chunk::FaceCornerOffsets[face][index][2] - 0.5f};
                const float u = uvCorners[index][0] == 0.0f ? uv.u0 : uv.u1;
                const float v = uvCorners[index][1] == 0.0f ? uv.vBottom : uv.vTop;
                pushVertex(out, position, u, v, tint, faceShade[face]);
            }
        }
    }

    // ---- held item: a few stacked layers give the flat icon some thickness -----
    static void appendHeldSprite(std::vector<float>& out, int uiTile) {
        const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(uiTile);
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        // The icon is mirrored so the handle ends up in the lower right, next to the hand.
        constexpr float corners[4][2] = {
            {-0.5f, -0.5f}, {-0.5f, 0.5f}, {0.5f, 0.5f}, {0.5f, -0.5f}};
        constexpr float cornerUv[4][2] = {{1.0f, 0.0f}, {1.0f, 1.0f}, {0.0f, 1.0f}, {0.0f, 0.0f}};
        constexpr int layers = 5;
        constexpr float depth = 0.05f;
        const float tint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
        for (int layer = 0; layer < layers; ++layer) {
            const float z = (static_cast<float>(layer) / (layers - 1) - 0.5f) * depth;
            const float shade = layer == layers - 1 ? 1.0f : 0.72f;
            for (int index : order) {
                const float position[3] = {corners[index][0], corners[index][1], z};
                pushVertex(out, position, cornerUv[index][0] == 0.0f ? uv.u0 : uv.u1,
                           cornerUv[index][1] == 0.0f ? uv.vBottom : uv.vTop, tint, shade);
            }
        }
    }

    // REDSTONE_TRIDENT_HAND: the vanilla trident model (texture 32 x 32). y-up: the prongs point to
    // +Y and the shaft hangs below the origin, like the model in TridentModel.java seen through the
    // item transform.
    static void appendHeldTrident(std::vector<float>& out, const Mat4& model) {
        constexpr float px = 1.0f / 16.0f;
        struct TridentPart {
            float minimum[3];
            float maximum[3];
            float u;
            float v;
        };
        const TridentPart parts[5] = {
            {{-0.5f, -27.0f, -0.5f}, {0.5f, -2.0f, 0.5f}, 0.0f, 6.0f}, // shaft
            {{-1.5f, -2.0f, -0.5f}, {1.5f, 0.0f, 0.5f}, 4.0f, 0.0f},   // base
            {{-2.5f, -1.0f, -0.5f}, {-1.5f, 3.0f, 0.5f}, 4.0f, 3.0f},  // left prong
            {{-0.5f, 0.0f, -0.5f}, {0.5f, 4.0f, 0.5f}, 0.0f, 0.0f},    // middle prong
            {{1.5f, -1.0f, -0.5f}, {2.5f, 3.0f, 0.5f}, 4.0f, 3.0f}};   // right prong
        const float tint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
        for (const TridentPart& part : parts) {
            const float w = part.maximum[0] - part.minimum[0];
            const float h = part.maximum[1] - part.minimum[1];
            const float d = part.maximum[2] - part.minimum[2];
            const float u = part.u;
            const float v = part.v;
            // appendBox divides by 64, so the 32 px layout is written doubled.
            const auto region = [](float x, float y, float width, float height) {
                return SkinRegion{x * 2.0f, y * 2.0f, width * 2.0f, height * 2.0f};
            };
            // order: -x, +x, +y, -y, -z, +z
            const SkinRegion regions[6] = {region(u, v + d, d, h),
                                           region(u + d + w, v + d, d, h),
                                           region(u + d, v, w, d),
                                           region(u + d + w, v, w, d),
                                           region(u + 2.0f * d + w, v + d, w, h),
                                           region(u + d, v + d, w, h)};
            const float lo[3] = {part.minimum[0] * px, part.minimum[1] * px, part.minimum[2] * px};
            const float hi[3] = {part.maximum[0] * px, part.maximum[1] * px, part.maximum[2] * px};
            appendBox(out, lo, hi, regions, 64.0f, 64.0f, tint, model);
        }
    }

    static void appendHeldShield(std::vector<float>& out) {
        constexpr float outline[7][2] = {{-0.28f, 0.50f}, {0.28f, 0.50f}, {0.28f, -0.12f},
                                         {0.18f, -0.34f}, {0.0f, -0.50f}, {-0.18f, -0.34f},
                                         {-0.28f, -0.12f}};
        constexpr int triangleOrder[3] = {0, 1, 2};
        constexpr int quadOrder[6] = {0, 1, 2, 2, 3, 0};
        constexpr float depth = 0.035f;
        constexpr float textureTint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
        constexpr float edgeTint[4] = {0.32f, 0.22f, 0.12f, 3.0f};
        const auto appendFace = [&](float uStart, float uEnd, float z, float shade) {
            const float panelCenter[3] = {0.0f, 0.0f, z};
            const float centerU = (uStart + uEnd) * 0.5f;
            const float centerV = 11.5f / 64.0f;
            for (int edge = 0; edge < 7; ++edge) {
                const int next = (edge + 1) % 7;
                const float current[3] = {outline[edge][0], outline[edge][1], z};
                const float following[3] = {outline[next][0], outline[next][1], z};
                const float* points[3] = {panelCenter, current, following};
                const float u[3] = {centerU,
                                    uStart + (outline[edge][0] + 0.28f) / 0.56f * (uEnd - uStart),
                                    uStart + (outline[next][0] + 0.28f) / 0.56f * (uEnd - uStart)};
                const float v[3] = {centerV, (1.0f + (0.50f - outline[edge][1]) * 21.0f) / 64.0f,
                                    (1.0f + (0.50f - outline[next][1]) * 21.0f) / 64.0f};
                for (int corner : triangleOrder) {
                    pushVertex(out, points[corner], u[corner], v[corner], textureTint, shade);
                }
            }
        };
        appendFace(0.5f / 64.0f, 12.5f / 64.0f, depth, 1.0f);
        appendFace(13.5f / 64.0f, 25.5f / 64.0f, -depth, 0.82f);

        for (int edge = 0; edge < 7; ++edge) {
            const int next = (edge + 1) % 7;
            const float side[4][3] = {{outline[edge][0], outline[edge][1], depth},
                                      {outline[edge][0], outline[edge][1], -depth},
                                      {outline[next][0], outline[next][1], -depth},
                                      {outline[next][0], outline[next][1], depth}};
            for (int corner : quadOrder) {
                pushVertex(out, side[corner], 0.0f, 0.0f, edgeTint, 0.72f);
            }
        }
    }

    // ---- shader ---------------------------------------------------------------
    static GLuint compile(GLenum type, const char* source) {
        const GLuint shader = glCreateShader(type);
        glShaderSource(shader, 1, &source, nullptr);
        glCompileShader(shader);
        GLint success = GL_FALSE;
        glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
        if (success == GL_FALSE) {
            char message[1024]{};
            glGetShaderInfoLog(shader, sizeof(message), nullptr, message);
            std::cerr << "Hand shader compilation failed: " << message << '\n';
            glDeleteShader(shader);
            return 0;
        }
        return shader;
    }

    static GLuint createProgram() {
        constexpr const char* vertexSource = R"(#version 330 core
layout (location = 0) in vec3 position;
layout (location = 1) in vec2 uvIn;
layout (location = 2) in vec4 tintIn;
layout (location = 3) in float shadeIn;
uniform mat4 mvp;
out vec2 uv;
out vec4 tint;
out float shade;
void main() {
    uv = uvIn;
    tint = tintIn;
    shade = shadeIn;
    gl_Position = mvp * vec4(position, 1.0);
})";
        constexpr const char* fragmentSource = R"(#version 330 core
in vec2 uv;
in vec4 tint;
in float shade;
uniform sampler2D tex;
uniform sampler2D glintTex;
uniform int glintPass;
uniform float glintTime;
uniform float light;
out vec4 fragmentColor;
vec3 tintGrassFringe(vec3 rgb, vec3 colour) {
    float luminance = dot(rgb, vec3(0.299, 0.587, 0.114));
    float greenness = clamp((rgb.g - max(rgb.r, rgb.b)) * 6.0, 0.0, 1.0);
    return mix(rgb, vec3(luminance * 1.4) * colour, greenness);
}
void main() {
    vec4 texel = texture(tex, uv);
    if (glintPass != 0) {
        if (texel.a < 0.5) discard;
        // ENCHANT_GLINT_V2: like the game, the whole glint texture is added over the item,
        // one glint texel per item pixel, turned by 10 degrees and slowly scrolling.
        vec2 itemPixel = uv * vec2(textureSize(tex, 0));
        vec2 glintUv = itemPixel / 128.0;
        glintUv = vec2(0.98480775 * glintUv.x - 0.17364818 * glintUv.y,
                       0.17364818 * glintUv.x + 0.98480775 * glintUv.y);
        float glintTicks = glintTime * 4000.0;
        glintUv += vec2(-mod(glintTicks, 110000.0) / 110000.0, mod(glintTicks, 30000.0) / 30000.0);
        vec3 pattern = texture(glintTex, fract(glintUv)).rgb;
        const float GLINT_STRENGTH = 0.8;
        fragmentColor = vec4(pattern, GLINT_STRENGTH);
        return;
    }
    vec3 rgb = texel.rgb;
    if (tint.a > 3.5) {
        rgb = texel.rgb;                     // skin base layer: always opaque
    } else if (tint.a > 2.5) {
        rgb = tint.rgb;                      // plain colour (no skin texture)
    } else {
        if (texel.a < 0.5) discard;
        if (tint.a > 1.5) rgb = tintGrassFringe(rgb, tint.rgb);
        else if (tint.a > 0.5) rgb *= tint.rgb;
    }
    fragmentColor = vec4(rgb * shade * light, 1.0);
})";
        const GLuint vertex = compile(GL_VERTEX_SHADER, vertexSource);
        if (vertex == 0)
            return 0;
        const GLuint fragment = compile(GL_FRAGMENT_SHADER, fragmentSource);
        if (fragment == 0) {
            glDeleteShader(vertex);
            return 0;
        }
        const GLuint result = glCreateProgram();
        glAttachShader(result, vertex);
        glAttachShader(result, fragment);
        glLinkProgram(result);
        glDeleteShader(vertex);
        glDeleteShader(fragment);
        GLint success = GL_FALSE;
        glGetProgramiv(result, GL_LINK_STATUS, &success);
        if (success == GL_FALSE) {
            char message[1024]{};
            glGetProgramInfoLog(result, sizeof(message), nullptr, message);
            std::cerr << "Hand shader link failed: " << message << '\n';
            glDeleteProgram(result);
            return 0;
        }
        return result;
    }
};
