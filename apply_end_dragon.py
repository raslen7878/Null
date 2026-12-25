#!/usr/bin/env python3
"""
apply_end_dragon.py  --  rebuilds the Ender Dragon model (The End dimension).

Run it from the project root (the folder that contains end/, nether/, src/):

    python3 apply_end_dragon.py

What it does
  * Backs up every file it touches as  <file>.before_end_dragon
    (an existing backup is never overwritten, so re-running is safe).
  * Rewrites:
      end/entities/render/EndModelPart.hpp   (parent / mirror / PartPose)
      end/entities/render/EndSkinModel.hpp   (hierarchical drawPosed API)
      end/entities/render/EndSkinModel.cpp   (parent chains, mirror UVs, Y rotation)
      end/entities/ender_dragon/EnderDragon.hpp
      end/entities/ender_dragon/EnderDragon.cpp  (full vanilla dragon rig + animation)
  * No CMake change is needed (no new source files).

To undo:  python3 apply_end_dragon.py --revert
"""
import pathlib
import shutil
import sys

SUFFIX = ".before_end_dragon"
ROOT = pathlib.Path(__file__).resolve().parent

FILES = {}

FILES['end/entities/render/EndModelPart.hpp'] = r'''#pragma once

#include "EndPlayer.hpp"

namespace end_dim {

// One textured box of a model.
//
// `pivot`  : joint position. Relative to the parent part (or to the model
//            origin when parent == -1), expressed in model pixels.
// `boxMin/boxMax` : box corners relative to the pivot, in model pixels.
// `parent` : index of the parent part (must be smaller than this part's own
//            index) or -1. A child follows every rotation of its parent.
// `mirror` : mirrors the texture horizontally (same meaning as `mirror` in the
//            vanilla Minecraft model code, used for right-side limbs).
//
// Coordinate convention: +Y is up and the model faces +Z.
struct ModelPart {
    Vec3 pivot{};
    Vec3 boxMin{};
    Vec3 boxMax{};
    int u{0};
    int v{0};
    float inflate{0.0f};
    bool flipTopBottomV{false};
    int parent{-1};
    bool mirror{false};
};

// Rotation of a part around its own pivot, in degrees.
// Applied in the order X (pitch), then Y (yaw), then Z (roll).
struct PartPose {
    float pitch{0.0f};
    float yaw{0.0f};
    float roll{0.0f};
};

}
'''

FILES['end/entities/render/EndSkinModel.hpp'] = r'''#pragma once

#include "EndModelPart.hpp"

#include <GL/glew.h>

#include <array>
#include <cstddef>
#include <string>
#include <vector>

namespace end_dim {

class SkinModel {
public:
    using Matrix = std::array<float, 16>; // column-major, like OpenGL

    SkinModel(const std::string& skinPath, std::vector<ModelPart> modelParts,
              float pixelScale);
    ~SkinModel();

    SkinModel(const SkinModel&) = delete;
    SkinModel& operator=(const SkinModel&) = delete;

    bool isValid() const { return vao != 0 && texture != 0; }

    // Legacy flat API: per-part pitch (and optional roll) in degrees.
    void draw(GLuint shaderProgram, Vec3 feetPosition, float yawDegrees,
              const float* partAngles, std::size_t angleCount,
              const float* partRoll = nullptr) const;

    // Hierarchical API: every part gets a full pitch/yaw/roll pose and
    // inherits the transform of its parent part.
    void drawPosed(GLuint shaderProgram, Vec3 feetPosition, float yawDegrees,
                   const PartPose* poses, std::size_t poseCount) const;

    // Pure math (no OpenGL): world matrix of every part. Public so it can be
    // unit-tested without a GL context.
    static std::vector<Matrix> computePartMatrices(
        const std::vector<ModelPart>& parts, float pixelScale,
        const Matrix& base, const PartPose* poses, std::size_t poseCount);

private:
    GLuint vao{0};
    GLuint vbo{0};
    GLuint texture{0};
    float scale{1.0f};
    std::vector<ModelPart> parts;
    std::vector<float> localVertices;
    std::vector<std::size_t> firstVertex;
};

}
'''

FILES['end/entities/render/EndSkinModel.cpp'] = r'''#include "EndSkinModel.hpp"

#include "TextureAtlas.hpp"
#include "Math.hpp"

#include <array>
#include <cmath>
#include <iostream>
#include <utility>

namespace end_dim {
namespace {

using Matrix = SkinModel::Matrix;

constexpr int VerticesPerPart = 36;
constexpr float UvInsetPixels = 0.02f;
constexpr float DegreesToRadians = 0.017453292519943295f;

// ---------------------------------------------------------------------------
// Tiny column-major 4x4 matrix helpers (kept local so this file does not
// depend on which rotation helpers Math.hpp happens to provide).
// ---------------------------------------------------------------------------
Matrix identityMatrix() {
    Matrix m{};
    m[0] = m[5] = m[10] = m[15] = 1.0f;
    return m;
}

Matrix multiply(const Matrix& a, const Matrix& b) {
    Matrix r{};
    for (int col = 0; col < 4; ++col) {
        for (int row = 0; row < 4; ++row) {
            float sum = 0.0f;
            for (int k = 0; k < 4; ++k) {
                sum += a[static_cast<std::size_t>(k * 4 + row)]
                     * b[static_cast<std::size_t>(col * 4 + k)];
            }
            r[static_cast<std::size_t>(col * 4 + row)] = sum;
        }
    }
    return r;
}

Matrix translate(float x, float y, float z) {
    Matrix m = identityMatrix();
    m[12] = x;
    m[13] = y;
    m[14] = z;
    return m;
}

Matrix rotateX(float degrees) {
    const float c = std::cos(degrees * DegreesToRadians);
    const float s = std::sin(degrees * DegreesToRadians);
    Matrix m = identityMatrix();
    m[5] = c;  m[9] = -s;
    m[6] = s;  m[10] = c;
    return m;
}

Matrix rotateY(float degrees) {
    const float c = std::cos(degrees * DegreesToRadians);
    const float s = std::sin(degrees * DegreesToRadians);
    Matrix m = identityMatrix();
    m[0] = c;  m[8] = s;
    m[2] = -s; m[10] = c;
    return m;
}

Matrix rotateZ(float degrees) {
    const float c = std::cos(degrees * DegreesToRadians);
    const float s = std::sin(degrees * DegreesToRadians);
    Matrix m = identityMatrix();
    m[0] = c;  m[4] = -s;
    m[1] = s;  m[5] = c;
    return m;
}

// ---------------------------------------------------------------------------
// Geometry
// ---------------------------------------------------------------------------
void appendFace(std::vector<float>& out, const std::array<Vec3, 4>& corners,
                float scale, float px0, float py0, float px1, float py1,
                float texWidth, float texHeight, bool flipV = false,
                bool flipU = false) {
    float u0 = (px0 + UvInsetPixels) / texWidth;
    float u1 = (px1 - UvInsetPixels) / texWidth;
    if (flipU) std::swap(u0, u1);
    const float vTop = (py0 + UvInsetPixels) / texHeight;
    const float vBottom = (py1 - UvInsetPixels) / texHeight;
    const float v0 = flipV ? vBottom : vTop;
    const float v1 = flipV ? vTop : vBottom;
    const std::array<std::array<float, 2>, 4> uv{{
        {u0, v0}, {u1, v0}, {u1, v1}, {u0, v1}
    }};
    constexpr int order[6] = {0, 3, 2, 2, 1, 0};
    for (int index : order) {
        out.insert(out.end(), {
            corners[static_cast<std::size_t>(index)].x * scale,
            corners[static_cast<std::size_t>(index)].y * scale,
            corners[static_cast<std::size_t>(index)].z * scale,
            uv[static_cast<std::size_t>(index)][0],
            uv[static_cast<std::size_t>(index)][1],
            1.0f, 1.0f, 1.0f
        });
    }
}

void appendPart(std::vector<float>& out, const ModelPart& part, float scale,
                float texWidth, float texHeight) {
    const float width = part.boxMax.x - part.boxMin.x;
    const float height = part.boxMax.y - part.boxMin.y;
    const float depth = part.boxMax.z - part.boxMin.z;
    const float inflate = part.inflate;
    const float x0 = part.boxMin.x - inflate;
    const float y0 = part.boxMin.y - inflate;
    const float z0 = part.boxMin.z - inflate;
    const float x1 = part.boxMax.x + inflate;
    const float y1 = part.boxMax.y + inflate;
    const float z1 = part.boxMax.z + inflate;
    const float u = static_cast<float>(part.u);
    const float v = static_cast<float>(part.v);

    // A mirrored box is the horizontal mirror image of the normal box: the
    // west/east texture strips trade places and every other face is flipped.
    const bool m = part.mirror;
    const float uWest = m ? u + depth + width : u;
    const float uEast = m ? u : u + depth + width;

    // top
    appendFace(out, {{{x0, y1, z0}, {x1, y1, z0}, {x1, y1, z1}, {x0, y1, z1}}},
               scale, u + depth, v, u + depth + width, v + depth,
               texWidth, texHeight, part.flipTopBottomV, m);
    // bottom
    appendFace(out, {{{x0, y0, z0}, {x1, y0, z0}, {x1, y0, z1}, {x0, y0, z1}}},
               scale, u + depth + width, v, u + depth + 2.0f * width, v + depth,
               texWidth, texHeight, part.flipTopBottomV, m);
    // west (x0)
    appendFace(out, {{{x0, y1, z0}, {x0, y1, z1}, {x0, y0, z1}, {x0, y0, z0}}},
               scale, uWest, v + depth, uWest + depth, v + depth + height,
               texWidth, texHeight);
    // front (z1)
    appendFace(out, {{{x0, y1, z1}, {x1, y1, z1}, {x1, y0, z1}, {x0, y0, z1}}},
               scale, u + depth, v + depth, u + depth + width, v + depth + height,
               texWidth, texHeight, false, m);
    // east (x1)
    appendFace(out, {{{x1, y1, z1}, {x1, y1, z0}, {x1, y0, z0}, {x1, y0, z1}}},
               scale, uEast, v + depth, uEast + depth, v + depth + height,
               texWidth, texHeight);
    // back (z0)
    appendFace(out, {{{x1, y1, z0}, {x0, y1, z0}, {x0, y0, z0}, {x1, y0, z0}}},
               scale, u + 2.0f * depth + width, v + depth,
               u + 2.0f * depth + 2.0f * width, v + depth + height,
               texWidth, texHeight, false, m);
}

void transformVertices(std::vector<float>& destination, const std::vector<float>& source,
                       std::size_t first, std::size_t count, const Matrix& t) {
    for (std::size_t vertex = first; vertex < first + count; ++vertex) {
        const std::size_t offset = vertex * 8;
        const float x = source[offset];
        const float y = source[offset + 1];
        const float z = source[offset + 2];
        destination.insert(destination.end(), {
            t[0] * x + t[4] * y + t[8] * z + t[12],
            t[1] * x + t[5] * y + t[9] * z + t[13],
            t[2] * x + t[6] * y + t[10] * z + t[14],
            source[offset + 3], source[offset + 4],
            source[offset + 5], source[offset + 6], source[offset + 7]
        });
    }
}

}

SkinModel::SkinModel(const std::string& skinPath, std::vector<ModelPart> modelParts,
                     float pixelScale)
    : scale(pixelScale), parts(std::move(modelParts)) {
    texture = loadTextureAtlas(skinPath);
    if (texture == 0) return;

    GLint previousActiveTexture = GL_TEXTURE0;
    glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
    GLint previousTexture = 0;
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
    GLint width = 0;
    GLint height = 0;
    glBindTexture(GL_TEXTURE_2D, texture);
    glGetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_WIDTH, &width);
    glGetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_HEIGHT, &height);
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
    glActiveTexture(static_cast<GLenum>(previousActiveTexture));
    if (width <= 0 || height <= 0) {
        std::cerr << "End entity skin has invalid dimensions: " << skinPath << '\n';
        return;
    }

    localVertices.reserve(parts.size() * VerticesPerPart * 8);
    firstVertex.reserve(parts.size());
    for (const ModelPart& part : parts) {
        firstVertex.push_back(localVertices.size() / 8);
        appendPart(localVertices, part, scale,
                   static_cast<float>(width), static_cast<float>(height));
    }

    glGenVertexArrays(1, &vao);
    glGenBuffers(1, &vbo);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER, 0, nullptr, GL_DYNAMIC_DRAW);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 8 * sizeof(float), nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 8 * sizeof(float),
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, 8 * sizeof(float),
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(2);
    glBindVertexArray(0);
}

SkinModel::~SkinModel() {
    if (vbo != 0) glDeleteBuffers(1, &vbo);
    if (vao != 0) glDeleteVertexArrays(1, &vao);
    if (texture != 0) glDeleteTextures(1, &texture);
}

std::vector<SkinModel::Matrix> SkinModel::computePartMatrices(
    const std::vector<ModelPart>& modelParts, float pixelScale,
    const Matrix& base, const PartPose* poses, std::size_t poseCount) {
    std::vector<Matrix> world;
    world.reserve(modelParts.size());
    for (std::size_t index = 0; index < modelParts.size(); ++index) {
        const ModelPart& part = modelParts[index];
        const PartPose pose = poses != nullptr && index < poseCount
            ? poses[index] : PartPose{};
        // Same order as vanilla Minecraft: translate, then Z, Y, X rotation.
        const Matrix local = multiply(
            translate(part.pivot.x * pixelScale, part.pivot.y * pixelScale,
                      part.pivot.z * pixelScale),
            multiply(rotateZ(pose.roll),
                     multiply(rotateY(pose.yaw), rotateX(pose.pitch))));
        const bool hasParent = part.parent >= 0
            && static_cast<std::size_t>(part.parent) < index;
        const Matrix& parentMatrix = hasParent
            ? world[static_cast<std::size_t>(part.parent)] : base;
        world.push_back(multiply(parentMatrix, local));
    }
    return world;
}

void SkinModel::draw(GLuint shaderProgram, Vec3 feetPosition, float yawDegrees,
                     const float* partAngles, std::size_t angleCount,
                     const float* partRoll) const {
    std::vector<PartPose> poses(angleCount);
    for (std::size_t index = 0; index < angleCount; ++index) {
        poses[index].pitch = partAngles != nullptr ? partAngles[index] : 0.0f;
        poses[index].roll = partRoll != nullptr ? partRoll[index] : 0.0f;
    }
    drawPosed(shaderProgram, feetPosition, yawDegrees, poses.data(), poses.size());
}

void SkinModel::drawPosed(GLuint shaderProgram, Vec3 feetPosition, float yawDegrees,
                          const PartPose* poses, std::size_t poseCount) const {
    if (!isValid()) return;

    const GLint atlasLocation = glGetUniformLocation(shaderProgram, "atlas");
    const GLint useTextureLocation = glGetUniformLocation(shaderProgram, "useTexture");
    GLint previousProgram = 0;
    GLint previousActiveTexture = GL_TEXTURE0;
    glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
    glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
    glActiveTexture(GL_TEXTURE0);
    GLint previousTexture = 0;
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
    GLint previousVao = 0;
    GLint previousArrayBuffer = 0;
    glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
    glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousArrayBuffer);
    GLint previousAtlas = 0;
    GLint previousUseTexture = 0;
    if (atlasLocation >= 0) glGetUniformiv(shaderProgram, atlasLocation, &previousAtlas);
    if (useTextureLocation >= 0) {
        glGetUniformiv(shaderProgram, useTextureLocation, &previousUseTexture);
    }

    glUseProgram(shaderProgram);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, texture);
    if (atlasLocation >= 0) glUniform1i(atlasLocation, 0);
    if (useTextureLocation >= 0) glUniform1i(useTextureLocation, 1);

    const ::Vec3 worldPosition{feetPosition.x, feetPosition.y, feetPosition.z};
    const Mat4 baseMat4 = Mat4::translationYaw(worldPosition, yawDegrees);
    Matrix base{};
    for (std::size_t i = 0; i < 16; ++i) base[i] = baseMat4.value[i];

    const std::vector<Matrix> world =
        computePartMatrices(parts, scale, base, poses, poseCount);

    std::vector<float> worldVertices;
    worldVertices.reserve(localVertices.size());
    for (std::size_t index = 0; index < parts.size(); ++index) {
        transformVertices(worldVertices, localVertices, firstVertex[index],
                          VerticesPerPart, world[index]);
    }

    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>(worldVertices.size() * sizeof(float)),
                 worldVertices.data(), GL_DYNAMIC_DRAW);
    glDrawArrays(GL_TRIANGLES, 0,
                 static_cast<GLsizei>(worldVertices.size() / 8));

    if (atlasLocation >= 0) glUniform1i(atlasLocation, previousAtlas);
    if (useTextureLocation >= 0) glUniform1i(useTextureLocation, previousUseTexture);
    glBindVertexArray(static_cast<GLuint>(previousVao));
    glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousArrayBuffer));
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
    glActiveTexture(static_cast<GLenum>(previousActiveTexture));
    glUseProgram(static_cast<GLuint>(previousProgram));
}

}
'''

FILES['end/entities/ender_dragon/EnderDragon.hpp'] = r'''#pragma once

#include "entities/core/EndEntity.hpp"
#include "entities/render/EndSkinModel.hpp"

#include <array>
#include <cstddef>
#include <string>
#include <vector>

namespace end_dim {

// Indices of every named joint inside DragonRig::parts.
struct DragonRig {
    static constexpr std::size_t NeckSegments = 5;
    static constexpr std::size_t TailSegments = 12;
    static constexpr std::size_t Left = 0;   // -X side
    static constexpr std::size_t Right = 1;  // +X side

    std::vector<ModelPart> parts;
    std::size_t body{0};
    std::size_t head{0};
    std::size_t jaw{0};
    std::array<std::size_t, NeckSegments> neck{};
    std::array<std::size_t, TailSegments> tail{};
    std::array<std::size_t, 2> wing{};
    std::array<std::size_t, 2> wingTip{};
    std::array<std::size_t, 2> frontLeg{};
    std::array<std::size_t, 2> frontLegTip{};
    std::array<std::size_t, 2> frontFoot{};
    std::array<std::size_t, 2> rearLeg{};
    std::array<std::size_t, 2> rearLegTip{};
    std::array<std::size_t, 2> rearFoot{};
};

// Builds the vanilla Ender Dragon skeleton (256x256 skin layout).
DragonRig buildDragonRig();

// Fills `poses` (one entry per rig part) for the given animation time.
void poseDragon(const DragonRig& rig, float time, std::vector<PartPose>& poses);

class EnderDragon final : public Entity {
public:
    EnderDragon(Vec3 feetPosition, const std::string& texturePath);

    void update(EntityWorldView& world, Vec3 playerPosition, float deltaTime) override;
    void draw(unsigned int shaderProgram) const override;
    EntityType entityType() const override { return EntityType::EnderDragon; }
    void setPreviewTime(float time) { previewTime = time; }

    bool modelIsValid() const { return model.isValid(); }

private:
    DragonRig rig;
    SkinModel model;
    float previewTime{0.0f};
};

}
'''

FILES['end/entities/ender_dragon/EnderDragon.cpp'] = r'''#include "EnderDragon.hpp"

#include "entities/core/EndEntityWorld.hpp"

#include <cmath>
#include <utility>

namespace end_dim {
namespace {

// 1 skin pixel = 0.1 world units (vanilla uses 0.0625; change if you want a
// smaller dragon, and adjust the hitbox in the constructor to match).
constexpr float DragonPixelScale = 0.1f;

// Height (in skin pixels) of the model origin above the entity's feet, so the
// feet touch the ground in the default pose.
constexpr float RootLift = 80.4f;

// Builds the rig using the *vanilla Minecraft* numbers (Y down, head towards
// -Z) and converts them on the fly to this engine's convention (Y up, model
// faces +Z). That conversion is a 180 degree turn around the X axis, so
// textures and rotations stay correct.
class RigBuilder {
public:
    std::vector<ModelPart> parts;

    std::size_t addRoot(float px, float py, float pz,
                        float bx, float by, float bz, float w, float h, float d,
                        int u, int v, bool mirror = false, float inflate = 0.0f) {
        return push(-1, px, py, pz, bx, by, bz, w, h, d, u, v, mirror, inflate);
    }

    std::size_t addChild(std::size_t parent, float px, float py, float pz,
                         float bx, float by, float bz, float w, float h, float d,
                         int u, int v, bool mirror = false, float inflate = 0.0f) {
        return push(static_cast<int>(parent), px, py, pz, bx, by, bz, w, h, d,
                    u, v, mirror, inflate);
    }

private:
    std::size_t push(int parent, float px, float py, float pz,
                     float bx, float by, float bz, float w, float h, float d,
                     int u, int v, bool mirror, float inflate) {
        ModelPart part;
        const float lift = parent < 0 ? RootLift : 0.0f;
        part.pivot = Vec3{px, -py + lift, -pz};
        part.boxMin = Vec3{bx, -(by + h), -(bz + d)};
        part.boxMax = Vec3{bx + w, -by, -bz};
        part.u = u;
        part.v = v;
        part.mirror = mirror;
        part.inflate = inflate;
        part.parent = parent;
        parts.push_back(part);
        return parts.size() - 1;
    }
};

// Vanilla "spine" cube used by every neck and tail segment.
std::size_t addSpineSegment(RigBuilder& b, bool isRoot, std::size_t parent,
                            float px, float py, float pz) {
    const std::size_t segment = isRoot
        ? b.addRoot(px, py, pz, -5, -5, -5, 10, 10, 10, 192, 104)
        : b.addChild(parent, px, py, pz, -5, -5, -5, 10, 10, 10, 192, 104);
    b.addChild(segment, 0, 0, 0, -1, -9, -3, 2, 4, 6, 48, 0); // dorsal spike
    return segment;
}

}

DragonRig buildDragonRig() {
    RigBuilder b;
    DragonRig rig;

    // ---- body (+ 3 dorsal spikes) -------------------------------------
    rig.body = b.addRoot(0, 4, 8, -12, 0, -16, 24, 24, 64, 0, 0);
    b.addChild(rig.body, 0, 0, 0, -1, -6, -10, 2, 6, 12, 220, 53);
    b.addChild(rig.body, 0, 0, 0, -1, -6, 10, 2, 6, 12, 220, 53);
    b.addChild(rig.body, 0, 0, 0, -1, -6, 30, 2, 6, 12, 220, 53);

    // ---- neck: 5 cubes chained towards the front ------------------------
    for (std::size_t i = 0; i < DragonRig::NeckSegments; ++i) {
        rig.neck[i] = i == 0
            ? addSpineSegment(b, true, 0, 0, 11, -10)
            : addSpineSegment(b, false, rig.neck[i - 1], 0, 0, -10);
    }

    // ---- head ------------------------------------------------------------
    rig.head = b.addChild(rig.neck[DragonRig::NeckSegments - 1], 0, 0, -10,
                          -8, -8, -10, 16, 16, 16, 112, 30);              // upper head
    b.addChild(rig.head, 0, 0, 0, -6, -1, -24, 12, 5, 16, 176, 44);       // upper lip
    b.addChild(rig.head, 0, 0, 0, -5, -12, -4, 2, 4, 6, 0, 0, true);      // horn L
    b.addChild(rig.head, 0, 0, 0, 3, -12, -4, 2, 4, 6, 0, 0);             // horn R
    b.addChild(rig.head, 0, 0, 0, -5, -3, -22, 2, 2, 4, 112, 0, true);    // nostril L
    b.addChild(rig.head, 0, 0, 0, 3, -3, -22, 2, 2, 4, 112, 0);           // nostril R
    rig.jaw = b.addChild(rig.head, 0, 4, -8, -6, 0, -16, 12, 4, 16, 176, 65);

    // ---- tail: 12 cubes chained towards the back --------------------------
    for (std::size_t i = 0; i < DragonRig::TailSegments; ++i) {
        rig.tail[i] = i == 0
            ? addSpineSegment(b, true, 0, 0, 14, 58)
            : addSpineSegment(b, false, rig.tail[i - 1], 0, 0, 10);
    }

    // ---- wings (bone + membrane, then wing tip bone + membrane) -----------
    // Membranes are flat; a tiny inflate keeps their two faces from z-fighting.
    constexpr float MembraneThickness = 0.1f;
    for (std::size_t side = 0; side < 2; ++side) {
        const bool right = side == DragonRig::Right;
        const float x = right ? 12.0f : -12.0f;
        const float boxX = right ? 0.0f : -56.0f;
        const float tipPivotX = right ? 56.0f : -56.0f;

        rig.wing[side] = b.addRoot(x, 5, 2, boxX, -4, -4, 56, 8, 8, 112, 88, right);
        b.addChild(rig.wing[side], 0, 0, 0, boxX, 0, 2, 56, 0, 56, -56, 88, right,
                   MembraneThickness);
        rig.wingTip[side] = b.addChild(rig.wing[side], tipPivotX, 0, 0,
                                       boxX, -2, -2, 56, 4, 4, 112, 136, right);
        b.addChild(rig.wingTip[side], 0, 0, 0, boxX, 0, 2, 56, 0, 56, -56, 144, right,
                   MembraneThickness);
    }

    // ---- legs ----------------------------------------------------------------
    for (std::size_t side = 0; side < 2; ++side) {
        const bool right = side == DragonRig::Right;
        const float sign = right ? 1.0f : -1.0f;

        rig.frontLeg[side] = b.addRoot(sign * 12, 20, 2, -4, -4, -4, 8, 24, 8,
                                       112, 104, right);
        rig.frontLegTip[side] = b.addChild(rig.frontLeg[side], 0, 20, -1,
                                           -3, -1, -3, 6, 24, 6, 226, 138, right);
        rig.frontFoot[side] = b.addChild(rig.frontLegTip[side], 0, 23, 0,
                                         -4, 0, -12, 8, 4, 16, 144, 104, right);

        rig.rearLeg[side] = b.addRoot(sign * 16, 16, 42, -8, -4, -8, 16, 32, 16,
                                      0, 0, right);
        rig.rearLegTip[side] = b.addChild(rig.rearLeg[side], 0, 32, -4,
                                          -6, -2, 0, 12, 32, 12, 196, 0, right);
        rig.rearFoot[side] = b.addChild(rig.rearLegTip[side], 0, 31, 4,
                                        -9, 0, -20, 18, 6, 24, 112, 0, right);
    }

    rig.parts = std::move(b.parts);
    return rig;
}

// Angles are in degrees.
//  * neck / head / jaw : +pitch tilts the front DOWN (jaw: opens)
//  * tail              : +pitch lifts the tail tip UP
//  * legs              : +pitch swings the foot BACKWARDS
//  * wings             : roll is chosen so a positive "raise" lifts the tip
void poseDragon(const DragonRig& rig, float time, std::vector<PartPose>& poses) {
    poses.assign(rig.parts.size(), PartPose{});

    // wings
    const float flap = time * 2.2f;
    const float raise = (std::sin(flap) + 0.125f) * 45.0f;
    const float tipRaise = 8.0f + 25.0f * std::sin(flap - 2.0f);
    constexpr float Sweep = 14.0f; // wings are swept slightly backwards
    for (std::size_t side = 0; side < 2; ++side) {
        const float sign = side == DragonRig::Left ? -1.0f : 1.0f;
        poses[rig.wing[side]].roll = sign * raise;
        poses[rig.wing[side]].yaw = sign * Sweep;
        poses[rig.wingTip[side]].roll = sign * tipRaise;
    }

    // neck rises gently, head compensates so it looks forward
    float neckTotal = 0.0f;
    for (std::size_t i = 0; i < DragonRig::NeckSegments; ++i) {
        const float k = static_cast<float>(i);
        PartPose& pose = poses[rig.neck[i]];
        pose.pitch = -6.0f + 2.5f * std::sin(time * 1.1f - k * 0.6f);
        pose.yaw = 4.0f * std::sin(time * 0.7f + k * 0.5f);
        neckTotal += pose.pitch;
    }
    poses[rig.head].pitch = -neckTotal + 8.0f;
    poses[rig.jaw].pitch = 7.0f + 7.0f * std::sin(time * 1.3f);

    // tail sways and droops a little
    for (std::size_t i = 0; i < DragonRig::TailSegments; ++i) {
        const float k = static_cast<float>(i);
        PartPose& pose = poses[rig.tail[i]];
        pose.pitch = -1.5f + 2.0f * std::sin(time * 1.1f - k * 0.5f);
        pose.yaw = 8.0f * std::sin(time * 1.3f - k * 0.45f);
    }

    // legs folded so that the feet are flat (sum of the three pitches == 0)
    for (std::size_t side = 0; side < 2; ++side) {
        poses[rig.frontLeg[side]].pitch = 25.0f;
        poses[rig.frontLegTip[side]].pitch = -40.0f;
        poses[rig.frontFoot[side]].pitch = 15.0f;
        poses[rig.rearLeg[side]].pitch = 35.0f;
        poses[rig.rearLegTip[side]].pitch = -60.0f;
        poses[rig.rearFoot[side]].pitch = 25.0f;
    }
}

EnderDragon::EnderDragon(Vec3 feetPosition, const std::string& texturePath)
    : Entity(feetPosition, 11.2f, 4.0f, 200.0f),
      rig(buildDragonRig()),
      model(texturePath, rig.parts, DragonPixelScale) {}

void EnderDragon::update(EntityWorldView& world, Vec3 playerPosition, float deltaTime) {
    (void)world;
    (void)playerPosition;
    previewTime += deltaTime;
}

void EnderDragon::draw(unsigned int shaderProgram) const {
    std::vector<PartPose> poses;
    poseDragon(rig, previewTime, poses);
    model.drawPosed(shaderProgram, position, yaw, poses.data(), poses.size());
}

}
'''



def apply():
    if not (ROOT / "end").is_dir():
        sys.exit("error: run this script from the project root (the folder containing end/)")
    for rel, content in FILES.items():
        target = ROOT / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        backup = target.with_name(target.name + SUFFIX)
        if target.exists() and not backup.exists():
            shutil.copy2(target, backup)
            print(f"backup  {backup.relative_to(ROOT)}")
        target.write_text(content, encoding="utf-8")
        print(f"wrote   {rel}")
    print("\nDone. Rebuild:  cmake --build build   (or your usual build command)")


def revert():
    for rel in FILES:
        target = ROOT / rel
        backup = target.with_name(target.name + SUFFIX)
        if backup.exists():
            shutil.copy2(backup, target)
            print(f"restored {rel}")
        else:
            print(f"no backup for {rel}")


if __name__ == "__main__":
    revert() if "--revert" in sys.argv else apply()
