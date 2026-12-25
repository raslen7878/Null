#include "EndSkinModel.hpp"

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
