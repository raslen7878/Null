#!/usr/bin/env python3
"""
apply_hand.py - first-person hand, view bobbing and sprint FOV.

Run it from the project root (the folder that contains src/), AFTER
apply_atmosphere.py and apply_nature.py:

    python3 apply_hand.py            # apply
    python3 apply_hand.py --revert   # restore the original main.cpp

What it adds
  * The player's right arm (Steve skin) in the lower right of the screen.
  * The held block (small cube) or held item (thick sprite) instead of the arm.
  * Swing animation while the attack button is held, one swing when placing,
    and a "raise" animation when you change the selected slot.
  * View bobbing while walking (Minecraft's formula) and a smooth FOV boost
    while sprinting.
  * The hand gets darker in caves and at night.

Files: src/HandRenderer.hpp (new, header only) and src/main.cpp.
All the pose numbers (position, angles, size) are at the top of
HandRenderer.hpp in `Pose`, so you can tweak them without touching anything else.

Nothing is written unless EVERY patch matches. The original main.cpp is saved
to .hand_backup/ so --revert works.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(".")
SRC = ROOT / "src"
BACKUP = ROOT / ".hand_backup"
MAIN = "src/main.cpp"

SKIN_PATH = "assets/textures/entity/player/steve.png"

HAND_RENDERER_HPP = r'''#pragma once

// First-person hand: the player's arm (Steve skin) when the selected slot is
// empty, otherwise the held block as a small cube or the held item as a thick
// sprite. Includes the swing animation and the "raise" when switching slots.
//
// Header only. All the tunable numbers are in HandRenderer::Pose below.

#include "Chunk.hpp"
#include "Inventory.hpp"
#include "Math.hpp"
#include "TextureAtlas.hpp"
#include "TextureAtlasLayout.hpp"

#include <GL/glew.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

inline Mat4 handRotationY(float degrees) {
    const float radians = degrees * 0.01745329251994329577f;
    const float c = std::cos(radians);
    const float s = std::sin(radians);
    Mat4 result{};
    result.value = {c,    0.0f, -s,   0.0f,
                    0.0f, 1.0f, 0.0f, 0.0f,
                    s,    0.0f, c,    0.0f,
                    0.0f, 0.0f, 0.0f, 1.0f};
    return result;
}

inline Mat4 handScale(float x, float y, float z) {
    Mat4 result = Mat4::identity();
    result.value[0] = x;
    result.value[5] = y;
    result.value[10] = z;
    return result;
}

class HandRenderer {
public:
    // ---- tuning (camera space: +x right, +y up, the camera looks down -z) ----
    struct Pose {
        // Bare arm.
        static constexpr float ArmWidth = 0.27f;
        static constexpr float ArmLength = 0.85f;
        static constexpr float ArmX = 0.80f;
        static constexpr float ArmY = -0.74f;
        static constexpr float ArmZ = -0.62f;
        static constexpr float ArmYaw = 16.0f;
        static constexpr float ArmPitch = 112.0f;
        static constexpr float ArmRoll = 8.0f;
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
        float fieldOfView{1.22173f};  // vertical, radians
        float light{1.0f};            // 0..1, how bright the hand is lit
        bool swingHeld{false};        // attack / mine button held
        bool swingNow{false};         // one-shot swing (placing, using)
        Mat4 bob{Mat4::identity()};   // same view-bobbing matrix the world uses
    };

    enum class Kind { None, Arm, Block, Sprite };

    // Everything needed to draw one frame; pure data, no OpenGL.
    struct Call {
        Kind kind{Kind::None};
        std::vector<float> vertices;  // 10 floats: pos3 uv2 tint4 shade1
        Mat4 model{Mat4::identity()};
    };

    bool initialize(const std::string& skinPath) {
        clear();
        program = createProgram();
        if (program == 0) return false;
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

        LoadedImage image;
        if (loadPngRgba(skinPath, image)) {
            skinTexture = createTexture(image);
            skinWidth = static_cast<float>(image.width);
            skinHeight = static_cast<float>(image.height);
        }
        if (skinTexture == 0) {
            std::cerr << "Warning: player skin '" << skinPath
                      << "' not found; the hand uses plain colours\n";
        }
        return vao != 0 && vbo != 0;
    }

    void clear() {
        if (skinTexture != 0) glDeleteTextures(1, &skinTexture);
        if (vbo != 0) glDeleteBuffers(1, &vbo);
        if (vao != 0) glDeleteVertexArrays(1, &vao);
        if (program != 0) glDeleteProgram(program);
        skinTexture = 0;
        vbo = 0;
        vao = 0;
        program = 0;
    }

    bool isReady() const { return program != 0 && vao != 0 && vbo != 0; }

    void draw(const ItemStack& held, GLuint blockAtlas, GLuint uiAtlas, const Frame& frame) {
        advanceAnimation(held, frame);
        if (!isReady()) return;
        const float skinW = skinTexture != 0 ? skinWidth : 64.0f;
        const float skinH = skinTexture != 0 ? skinHeight : 64.0f;
        const Call call = buildCall(held, swingProgress, equipProgress, skinTexture != 0,
                                    skinW, skinH);
        if (call.kind == Kind::None || call.vertices.empty()) return;

        GLint previousProgram = 0;
        GLint previousVao = 0;
        GLint previousArrayBuffer = 0;
        GLint previousTexture = 0;
        GLint previousActiveTexture = 0;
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
        glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);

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
        GLuint texture = blockAtlas;
        if (call.kind == Kind::Arm && skinTexture != 0) texture = skinTexture;
        else if (call.kind == Kind::Sprite) texture = uiAtlas;
        glBindTexture(GL_TEXTURE_2D, texture);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        glBufferData(GL_ARRAY_BUFFER,
                     static_cast<GLsizeiptr>(call.vertices.size() * sizeof(float)),
                     call.vertices.data(), GL_STREAM_DRAW);
        glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(call.vertices.size() / 10));

        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActiveTexture));
        glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousArrayBuffer));
        glBindVertexArray(static_cast<GLuint>(previousVao));
        glUseProgram(static_cast<GLuint>(previousProgram));
        glDepthMask(previousDepthMask);
        if (previousDepthTest == GL_FALSE) glDisable(GL_DEPTH_TEST);
        if (previousCull == GL_TRUE) glEnable(GL_CULL_FACE);
        if (previousBlend == GL_TRUE) glEnable(GL_BLEND);
    }

    // ---- geometry (no OpenGL, so it can be unit tested) ----------------------

    static Block blockForItem(const ItemStack& stack) {
        if (stack.isCraftItem()) {
            if (stack.craftItem == CraftItem::CraftingTable) return Block::CraftingTable;
            if (stack.craftItem == CraftItem::Furnace) return Block::Furnace;
            if (stack.craftItem == CraftItem::Chest) return Block::Chest;
            return Block::Air;
        }
        if (stack.isTool() || stack.isArmor()) return Block::Air;
        return stack.type;
    }

    // -1 when the item has no icon in the UI atlas.
    static int uiTileForItem(const ItemStack& stack) {
        if (stack.isTool()) {
            switch (stack.tool) {
            case ToolType::WoodenPickaxe: return static_cast<int>(UiTextureTile::WoodenPickaxe);
            case ToolType::WoodenAxe: return static_cast<int>(UiTextureTile::WoodenAxe);
            case ToolType::StonePickaxe: return static_cast<int>(UiTextureTile::StonePickaxe);
            case ToolType::StoneAxe: return static_cast<int>(UiTextureTile::StoneAxe);
            case ToolType::IronPickaxe: return static_cast<int>(UiTextureTile::IronPickaxe);
            case ToolType::IronAxe: return static_cast<int>(UiTextureTile::IronAxe);
            case ToolType::IronSword: return static_cast<int>(UiTextureTile::IronSword);
            case ToolType::DiamondPickaxe: return static_cast<int>(UiTextureTile::DiamondPickaxe);
            case ToolType::DiamondAxe: return static_cast<int>(UiTextureTile::DiamondAxe);
            case ToolType::DiamondSword: return static_cast<int>(UiTextureTile::DiamondSword);
            case ToolType::None: break;
            }
            return -1;
        }
        if (stack.isCraftItem()) {
            switch (stack.craftItem) {
            case CraftItem::WoodenPlanks: return static_cast<int>(UiTextureTile::WoodenPlanks);
            case CraftItem::JunglePlanks: return static_cast<int>(UiTextureTile::JunglePlanks);
            case CraftItem::AcaciaPlanks: return static_cast<int>(UiTextureTile::AcaciaPlanks);
            case CraftItem::Stick: return static_cast<int>(UiTextureTile::Stick);
            case CraftItem::Coal: return static_cast<int>(UiTextureTile::Coal);
            case CraftItem::RawIron: return static_cast<int>(UiTextureTile::RawIron);
            case CraftItem::Diamond: return static_cast<int>(UiTextureTile::Diamond);
            case CraftItem::IronIngot: return static_cast<int>(UiTextureTile::IronIngot);
            case CraftItem::Charcoal: return static_cast<int>(UiTextureTile::Charcoal);
            case CraftItem::RawBeef: return static_cast<int>(UiTextureTile::RawBeef);
            case CraftItem::CookedBeef: return static_cast<int>(UiTextureTile::CookedBeef);
            case CraftItem::RawMutton: return static_cast<int>(UiTextureTile::RawMutton);
            case CraftItem::CookedMutton: return static_cast<int>(UiTextureTile::CookedMutton);
            case CraftItem::RottenFlesh: return static_cast<int>(UiTextureTile::RottenFlesh);
            default: return -1;
            }
        }
        return -1;
    }

    static Call buildCall(const ItemStack& held, float swing, float equip, bool hasSkin,
                          float skinWidth, float skinHeight) {
        Call call;
        // Raise from below the screen when the item changes.
        const float eased = 1.0f - (1.0f - equip) * (1.0f - equip);
        const float lift = -0.6f * (1.0f - eased);

        // Minecraft's attack swing: the hand pushes forward and sweeps across.
        const float squareRoot = std::sqrt(std::clamp(swing, 0.0f, 1.0f));
        const float sweep = std::sin(squareRoot * 3.14159265f);
        const float arc = std::sin(swing * swing * 3.14159265f);
        const Mat4 swingShift = translationMatrix(
            {-0.4f * sweep, 0.2f * std::sin(squareRoot * 6.2831853f) + lift,
             -0.2f * std::sin(swing * 3.14159265f)});
        const Mat4 swingTurn = handRotationY(45.0f - arc * 20.0f)
            * rotationZMatrix(sweep * -20.0f) * rotationXMatrix(sweep * -80.0f)
            * handRotationY(-45.0f);

        // The bare arm punches up and across the screen instead of diving down.
        const Mat4 armSwingTurn = handRotationY(45.0f - arc * 20.0f)
            * rotationZMatrix(sweep * -20.0f) * rotationXMatrix(sweep * 30.0f)
            * handRotationY(-45.0f);

        const Block block = blockForItem(held);
        const int uiTile = uiTileForItem(held);
        if (block != Block::Air) {
            call.kind = Kind::Block;
            appendHeldBlock(call.vertices, block);
            call.model = swingShift
                * translationMatrix({Pose::BlockX, Pose::BlockY, Pose::BlockZ}) * swingTurn
                * handRotationY(-38.0f) * rotationXMatrix(8.0f)
                * handScale(Pose::BlockSize, Pose::BlockSize, Pose::BlockSize);
        } else if (uiTile >= 0) {
            call.kind = Kind::Sprite;
            appendHeldSprite(call.vertices, uiTile);
            call.model = swingShift
                * translationMatrix({Pose::SpriteX, Pose::SpriteY, Pose::SpriteZ}) * swingTurn
                * handRotationY(-12.0f) * rotationZMatrix(-28.0f) * rotationXMatrix(6.0f)
                * handScale(Pose::SpriteSize, Pose::SpriteSize, Pose::SpriteSize);
        } else if (held.empty()) {
            call.kind = Kind::Arm;
            appendArm(call.vertices, hasSkin, skinWidth, skinHeight);
            call.model = swingShift
                * translationMatrix({Pose::ArmX, Pose::ArmY, Pose::ArmZ}) * armSwingTurn
                * handRotationY(Pose::ArmYaw) * rotationXMatrix(Pose::ArmPitch)
                * rotationZMatrix(Pose::ArmRoll);
        }
        return call;
    }

private:
    GLuint program{0};
    GLuint vao{0};
    GLuint vbo{0};
    GLuint skinTexture{0};
    float skinWidth{64.0f};
    float skinHeight{64.0f};
    float swingProgress{0.0f};
    bool swinging{false};
    float equipProgress{1.0f};
    std::uint32_t lastKey{0};

    static std::uint32_t itemKey(const ItemStack& stack) {
        if (stack.empty()) return 0;
        return 1U + static_cast<std::uint32_t>(stack.type)
            + (static_cast<std::uint32_t>(stack.tool) << 8U)
            + (static_cast<std::uint32_t>(stack.craftItem) << 16U)
            + (static_cast<std::uint32_t>(stack.armor) << 24U);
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
        out.insert(out.end(), {position[0], position[1], position[2], u, v,
                               tint[0], tint[1], tint[2], tint[3], shade});
    }

    // ---- bare arm ------------------------------------------------------------
    struct SkinRegion {
        float x;
        float y;
        float width;
        float height;
    };

    static void appendBox(std::vector<float>& out, const float minimum[3], const float maximum[3],
                          const SkinRegion regions[6], float skinWidth, float skinHeight,
                          const float tint[4], const float shades[6]) {
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        constexpr float uvCorners[4][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}};
        for (int face = 0; face < 6; ++face) {
            const SkinRegion& region = regions[face];
            const float u0 = region.x / skinWidth;
            const float u1 = (region.x + region.width) / skinWidth;
            const float vTop = region.y / skinHeight;
            const float vBottom = (region.y + region.height) / skinHeight;
            for (int index : order) {
                const float position[3] = {
                    Chunk::FaceCornerOffsets[face][index][0] > 0.5f ? maximum[0] : minimum[0],
                    Chunk::FaceCornerOffsets[face][index][1] > 0.5f ? maximum[1] : minimum[1],
                    Chunk::FaceCornerOffsets[face][index][2] > 0.5f ? maximum[2] : minimum[2]};
                pushVertex(out, position, uvCorners[index][0] == 0.0f ? u0 : u1,
                           uvCorners[index][1] == 0.0f ? vBottom : vTop, tint, shades[face]);
            }
        }
    }

    // The arm hangs down from its shoulder (y = 0) like in the player model;
    // the pose rotates it so the hand points away from the camera.
    static void appendArm(std::vector<float>& out, bool hasSkin, float skinWidth,
                          float skinHeight) {
        constexpr float half = Pose::ArmWidth * 0.5f;
        // Right arm of the classic 64x64 / 64x32 skin layout.
        const SkinRegion regions[6] = {
            {40.0f, 20.0f, 4.0f, 12.0f},  // -x  outer side
            {48.0f, 20.0f, 4.0f, 12.0f},  // +x  inner side
            {44.0f, 16.0f, 4.0f, 4.0f},   // +y  shoulder end
            {48.0f, 16.0f, 4.0f, 4.0f},   // -y  hand end
            {52.0f, 20.0f, 4.0f, 12.0f},  // -z  back
            {44.0f, 20.0f, 4.0f, 12.0f}   // +z  front
        };
        const float shades[6] = {0.80f, 0.80f, 1.0f, 0.55f, 0.70f, 0.90f};
        if (hasSkin) {
            const float tint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
            const float minimum[3] = {-half, -Pose::ArmLength, -half};
            const float maximum[3] = {half, 0.0f, half};
            appendBox(out, minimum, maximum, regions, skinWidth, skinHeight, tint, shades);
        } else {
            const float sleeveEnd = -Pose::ArmLength * 0.30f;
            const float sleeve[4] = {0.00f, 0.62f, 0.62f, 3.0f};
            const float skin[4] = {0.80f, 0.58f, 0.45f, 3.0f};
            const float sleeveMin[3] = {-half, sleeveEnd, -half};
            const float sleeveMax[3] = {half, 0.0f, half};
            const float skinMin[3] = {-half, -Pose::ArmLength, -half};
            const float skinMax[3] = {half, sleeveEnd, half};
            appendBox(out, sleeveMin, sleeveMax, regions, skinWidth, skinHeight, sleeve, shades);
            appendBox(out, skinMin, skinMax, regions, skinWidth, skinHeight, skin, shades);
        }
    }

    // ---- held block ------------------------------------------------------------
    static void appendHeldBlock(std::vector<float>& out, Block block) {
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        constexpr float uvCorners[4][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}};
        constexpr float faceShade[6] = {0.6f, 0.6f, 1.0f, 0.5f, 0.8f, 0.8f};
        for (int face = 0; face < 6; ++face) {
            const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(
                static_cast<int>(Chunk::textureForBlock(block, face)));
            float tint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
            if (block == Block::Grass && face != static_cast<int>(BlockFace::Bottom)) {
                tint[0] = 0.57f; tint[1] = 0.74f; tint[2] = 0.35f;
                tint[3] = face == static_cast<int>(BlockFace::Top) ? 1.0f : 2.0f;
            } else if (block == Block::Leaves) {
                tint[0] = 0.36f; tint[1] = 0.78f; tint[2] = 0.24f; tint[3] = 1.0f;
            } else if (block == Block::JungleLeaves) {
                tint[0] = 0.90f; tint[1] = 1.0f; tint[2] = 0.88f; tint[3] = 1.0f;
            } else if (block == Block::AcaciaLeaves) {
                tint[0] = 0.62f; tint[1] = 1.0f; tint[2] = 0.30f; tint[3] = 1.0f;
            }
            for (int index : order) {
                const float position[3] = {
                    Chunk::FaceCornerOffsets[face][index][0] - 0.5f,
                    Chunk::FaceCornerOffsets[face][index][1] - 0.5f,
                    Chunk::FaceCornerOffsets[face][index][2] - 0.5f};
                pushVertex(out, position, uvCorners[index][0] == 0.0f ? uv.u0 : uv.u1,
                           uvCorners[index][1] == 0.0f ? uv.vBottom : uv.vTop, tint,
                           faceShade[face]);
            }
        }
    }

    // ---- held item: a few stacked layers give the flat icon some thickness -----
    static void appendHeldSprite(std::vector<float>& out, int uiTile) {
        const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(uiTile);
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        // The icon is mirrored so the handle ends up in the lower right, next to the hand.
        constexpr float corners[4][2] = {{-0.5f, -0.5f}, {-0.5f, 0.5f}, {0.5f, 0.5f}, {0.5f, -0.5f}};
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
uniform float light;
out vec4 fragmentColor;
vec3 tintGrassFringe(vec3 rgb, vec3 colour) {
    float luminance = dot(rgb, vec3(0.299, 0.587, 0.114));
    float greenness = clamp((rgb.g - max(rgb.r, rgb.b)) * 6.0, 0.0, 1.0);
    return mix(rgb, vec3(luminance * 1.4) * colour, greenness);
}
void main() {
    vec4 texel = texture(tex, uv);
    vec3 rgb = texel.rgb;
    if (tint.a > 2.5) {
        rgb = tint.rgb;                      // plain colour (no skin texture)
    } else {
        if (texel.a < 0.5) discard;
        if (tint.a > 1.5) rgb = tintGrassFringe(rgb, tint.rgb);
        else if (tint.a > 0.5) rgb *= tint.rgb;
    }
    fragmentColor = vec4(rgb * shade * light, 1.0);
})";
        const GLuint vertex = compile(GL_VERTEX_SHADER, vertexSource);
        if (vertex == 0) return 0;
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
'''

# ---------------------------------------------------------------------------
# Code inserted into main.cpp (kept as constants so they can be compiled in tests)
# ---------------------------------------------------------------------------
STATE_BLOCK = """    float walkDistance = 0.0f;       // metres walked, drives the view bobbing
    float bobAmount = 0.0f;
    float sprintBlend = 0.0f;        // 0 = walking, 1 = sprinting (smoothed)
    float handExposure = 1.0f;       // how much sky the player sees (dims the hand)
    constexpr float ViewBobStrength = 1.0f;  // 0 turns view bobbing off
"""

FEEL_BLOCK = """            // ---- first-person feel: sprint FOV and view bobbing ----
            const Vec3 moveVelocity = player.velocity();
            const float walkSpeedNow = playerUpdated
                ? std::sqrt(moveVelocity.x * moveVelocity.x + moveVelocity.z * moveVelocity.z)
                : 0.0f;
            const bool walkingOnGround =
                playerUpdated && player.isGrounded() && walkSpeedNow > 0.15f;
            const bool sprintingNow = walkingOnGround && walkSpeedNow > 6.0f
                && glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
            const float blendStep = std::min(1.0f, deltaTime * 10.0f);
            sprintBlend += ((sprintingNow ? 1.0f : 0.0f) - sprintBlend) * blendStep;
            bobAmount += ((walkingOnGround ? 0.1f : 0.0f) * ViewBobStrength - bobAmount)
                * blendStep;
            if (playerUpdated) walkDistance += walkSpeedNow * deltaTime;
            const float bobPhase = walkDistance * 1.885f;
            const Mat4 bobMatrix =
                translationMatrix({std::sin(bobPhase) * bobAmount * 0.5f,
                                   -std::fabs(std::cos(bobPhase)) * bobAmount, 0.0f})
                * rotationZMatrix(std::sin(bobPhase) * bobAmount * 3.0f)
                * rotationXMatrix(std::fabs(std::cos(bobPhase - 0.2f)) * bobAmount * 5.0f);
            constexpr float BaseFieldOfView = 1.22173f;  // 70 degrees, Minecraft default
            const float fieldOfView = BaseFieldOfView * (1.0f + 0.10f * sprintBlend);
"""

DRAW_BLOCK = """            {
                // How much sky is above the player: the hand is dimmer in caves.
                const int eyeX = static_cast<int>(std::floor(camera.position.x));
                const int eyeY = static_cast<int>(std::floor(camera.position.y));
                const int eyeZ = static_cast<int>(std::floor(camera.position.z));
                float exposure = 1.0f;
                for (int above = 1; above <= 40 && exposure > 0.0f; ++above) {
                    Block cell = Block::Air;
                    if (!world.tryGetBlockAtWorld(eyeX, eyeY + above, eyeZ, cell)) break;
                    if (cell == Block::Air || isPlantBlock(cell)) continue;
                    if (cell == Block::Leaves || cell == Block::JungleLeaves
                        || cell == Block::AcaciaLeaves) {
                        exposure *= 0.7f;
                    } else if (cell == Block::Glass) {
                        exposure *= 0.9f;
                    } else {
                        exposure = 0.0f;
                    }
                }
                handExposure += (exposure - handExposure) * std::min(1.0f, deltaTime * 3.0f);

                HandRenderer::Frame handFrame;
                handFrame.deltaTime = deltaTime;
                handFrame.aspect = aspectRatio;
                handFrame.fieldOfView = BaseFieldOfView;
                handFrame.light = lighting.brightness * (0.30f + 0.70f * handExposure);
                const bool handBusy = inventoryOpen || craftingOpen || chestOpen
                    || furnaceOpen || worldMouseBlockedUntilRelease;
                handFrame.swingHeld = leftMouseDown && !handBusy;
                handFrame.swingNow = rightClicked && !handBusy;
                handFrame.bob = bobMatrix;
                handRenderer.draw(inventory.selectedStack(), textureAtlas, uiAtlas, handFrame);
            }
"""


class PatchError(Exception):
    pass


def sub(text, old, new, count=1):
    found = text.count(old)
    if found != count:
        first_line = old.strip().splitlines()[0][:80]
        raise PatchError(f"{MAIN}: expected {count} match(es) but found {found} for:\n    {first_line}")
    return text.replace(old, new)


def patch_main(text):
    text = sub(text, '#include "SkyRenderer.hpp"\n',
               '#include "HandRenderer.hpp"\n#include "SkyRenderer.hpp"\n')
    text = sub(text,
               '    if (!skyRenderer.initialize()) {\n'
               '        std::cerr << "Warning: sky shader unavailable; using a flat sky colour\\n";\n'
               '    }\n',
               '    if (!skyRenderer.initialize()) {\n'
               '        std::cerr << "Warning: sky shader unavailable; using a flat sky colour\\n";\n'
               '    }\n'
               '    HandRenderer handRenderer;\n'
               '    {\n'
               '        const char* configuredSkin = std::getenv("MINI_VOXEL_PLAYER_SKIN");\n'
               f'        handRenderer.initialize(configuredSkin != nullptr ? configuredSkin\n'
               f'                                                           : "{SKIN_PATH}");\n'
               '    }\n')
    text = sub(text, '    skyRenderer.clear();\n',
               '    skyRenderer.clear();\n    handRenderer.clear();\n')
    text = sub(text, '    float footstepDistance = 0.0f;\n',
               '    float footstepDistance = 0.0f;\n' + STATE_BLOCK)
    text = sub(text,
               '            constexpr float fieldOfView = 1.22173f;  // 70 degrees, Minecraft default\n',
               FEEL_BLOCK)
    text = sub(text,
               '            const Mat4 view = Mat4::lookAt(camera.position, camera.position + camera.forward(),\n'
               '                                           {0.0f, 1.0f, 0.0f});\n',
               '            const Mat4 view = bobMatrix * Mat4::lookAt(\n'
               '                camera.position, camera.position + camera.forward(), {0.0f, 1.0f, 0.0f});\n')
    text = sub(text,
               '            if (!inventoryOpen && hasTarget) outline.draw(target.block, projection, view);\n',
               '            if (!inventoryOpen && hasTarget) outline.draw(target.block, projection, view);\n'
               + DRAW_BLOCK)
    return text


def revert():
    saved = BACKUP / "main.cpp"
    if not saved.exists():
        print("No .hand_backup/ folder found - nothing to revert.")
        return 1
    shutil.copy2(saved, ROOT / MAIN)
    target = SRC / "HandRenderer.hpp"
    if target.exists():
        target.unlink()
    print("restored  src/main.cpp\nremoved   src/HandRenderer.hpp\nDone. Rebuild the project.")
    return 0


def apply():
    if not SRC.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1
    if not (SRC / "SkyRenderer.hpp").exists():
        print("Run apply_atmosphere.py first (src/SkyRenderer.hpp is missing).")
        return 1
    if "PlantGeneratorVersion" not in (SRC / "WorldSave.hpp").read_text(encoding="utf-8"):
        print("Run apply_nature.py first (plants and biome tinting are missing).")
        return 1
    if (SRC / "HandRenderer.hpp").exists():
        print("src/HandRenderer.hpp already exists - the patch looks already applied.\n"
              "Use --revert first if you want to apply it again.")
        return 1
    main_path = ROOT / MAIN
    original = main_path.read_text(encoding="utf-8")
    try:
        patched = patch_main(original)
    except PatchError as error:
        print("PATCH ABORTED - no file was changed.\n" + str(error))
        print("\nmain.cpp probably differs from what this script expects; send it to me.")
        return 1
    BACKUP.mkdir(exist_ok=True)
    shutil.copy2(main_path, BACKUP / "main.cpp")
    main_path.write_text(patched, encoding="utf-8")
    (SRC / "HandRenderer.hpp").write_text(HAND_RENDERER_HPP, encoding="utf-8")
    print("patched   src/main.cpp\ncreated   src/HandRenderer.hpp")
    if not pathlib.Path(SKIN_PATH).exists():
        print(f"\nnote: {SKIN_PATH} was not found from here. Run the game from the folder\n"
              "that contains assets/, or set MINI_VOXEL_PLAYER_SKIN to the skin file.\n"
              "Without it the arm is drawn in plain colours.")
    print("\nDone. Rebuild the project.")
    return 0


if __name__ == "__main__":
    sys.exit(revert() if "--revert" in sys.argv else apply())
