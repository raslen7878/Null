#include "entities/render/SkinModel.hpp"

#include "TextureAtlas.hpp"

#include <array>
#include <iostream>
#include <utility>

namespace {

constexpr int VerticesPerPart = 36;
constexpr float UvInsetPixels = 0.02f;

// Corners are ordered top-left, top-right, bottom-right, bottom-left as seen from outside.
void appendFace(std::vector<float>& out, const std::array<Vec3, 4>& corners, float scale, float px0,
                float py0, float px1, float py1, float texWidth, float texHeight,
                bool flipV = false) {
    const float u0 = (px0 + UvInsetPixels) / texWidth;
    const float u1 = (px1 - UvInsetPixels) / texWidth;
    const float vTop = (py0 + UvInsetPixels) / texHeight;
    const float vBottom = (py1 - UvInsetPixels) / texHeight;
    const float v0 = flipV ? vBottom : vTop;
    const float v1 = flipV ? vTop : vBottom;
    const std::array<std::array<float, 2>, 4> uv{{{u0, v0}, {u1, v0}, {u1, v1}, {u0, v1}}};
    constexpr int order[6] = {0, 3, 2, 2, 1, 0};
    for (int index : order) {
        out.insert(out.end(), {corners[index].x * scale, corners[index].y * scale,
                               corners[index].z * scale, uv[index][0], uv[index][1]});
    }
}

void appendPart(std::vector<float>& out, const ModelPart& part, float scale, float texWidth,
                float texHeight) {
    const float w = part.boxMax.x - part.boxMin.x;
    const float h = part.boxMax.y - part.boxMin.y;
    const float d = part.boxMax.z - part.boxMin.z;
    const float uvW = w * part.uvScale;
    const float uvH = h * part.uvScale;
    const float uvD = d * part.uvScale;
    const float e = part.inflate;
    const float x0 = part.boxMin.x - e, y0 = part.boxMin.y - e, z0 = part.boxMin.z - e;
    const float x1 = part.boxMax.x + e, y1 = part.boxMax.y + e, z1 = part.boxMax.z + e;
    const float u = static_cast<float>(part.u) * part.uvScale;
    const float v = static_cast<float>(part.v) * part.uvScale;

    // top
    appendFace(out, {{{x0, y1, z0}, {x1, y1, z0}, {x1, y1, z1}, {x0, y1, z1}}}, scale, u + uvD, v,
               u + uvD + uvW, v + uvD, texWidth, texHeight, part.flipTopBottomV);
    // bottom
    appendFace(out, {{{x0, y0, z0}, {x1, y0, z0}, {x1, y0, z1}, {x0, y0, z1}}}, scale,
               u + uvD + uvW, v, u + uvD + 2 * uvW, v + uvD, texWidth, texHeight,
               part.flipTopBottomV);
    // right (-X)
    appendFace(out, {{{x0, y1, z0}, {x0, y1, z1}, {x0, y0, z1}, {x0, y0, z0}}}, scale, u, v + uvD,
               u + uvD, v + uvD + uvH, texWidth, texHeight);
    // front (+Z)
    appendFace(out, {{{x0, y1, z1}, {x1, y1, z1}, {x1, y0, z1}, {x0, y0, z1}}}, scale, u + uvD,
               v + uvD, u + uvD + uvW, v + uvD + uvH, texWidth, texHeight);
    // left (+X)
    appendFace(out, {{{x1, y1, z1}, {x1, y1, z0}, {x1, y0, z0}, {x1, y0, z1}}}, scale,
               u + uvD + uvW, v + uvD, u + 2 * uvD + uvW, v + uvD + uvH, texWidth, texHeight);
    // back (-Z)
    appendFace(out, {{{x1, y1, z0}, {x0, y1, z0}, {x0, y0, z0}, {x1, y0, z0}}}, scale,
               u + 2 * uvD + uvW, v + uvD, u + 2 * uvD + 2 * uvW, v + uvD + uvH, texWidth,
               texHeight);
}

} // namespace

SkinModel::SkinModel(const std::string& skinPath, std::vector<ModelPart> modelParts,
                     float pixelScale)
    : scale(pixelScale), parts(std::move(modelParts)) {
    texture = loadTextureAtlas(skinPath);
    if (texture == 0)
        return;

    GLint width = 0;
    GLint height = 0;
    glBindTexture(GL_TEXTURE_2D, texture);
    glGetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_WIDTH, &width);
    glGetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_HEIGHT, &height);
    const bool supportedSkinSize =
        (width == 32 && height == 32) || (width == 64 && (height == 64 || height == 32)) ||
        (width == 128 && (height == 128 || height == 64)); // 128x64: llama
    if (!supportedSkinSize) {
        std::cerr << "Warning: skin '" << skinPath << "' is " << width << "x" << height
                  << ", expected 32x32, 64x32, 64x64, 128x64, or 128x128; "
                     "some parts may look wrong\n";
    }
    initializeMesh(width, height);
}

SkinModel::SkinModel(const LoadedImage& skin, std::vector<ModelPart> modelParts, float pixelScale)
    : scale(pixelScale), parts(std::move(modelParts)) {
    texture = createTexture(skin);
    if (texture == 0)
        return;
    initializeMesh(skin.width, skin.height);
}

void SkinModel::initializeMesh(int width, int height) {
    std::vector<float> vertices;
    vertices.reserve(parts.size() * VerticesPerPart * 5);
    for (const ModelPart& part : parts) {
        if (!part.visible)
            continue;
        appendPart(vertices, part, scale, static_cast<float>(width), static_cast<float>(height));
    }

    glGenVertexArrays(1, &vao);
    glGenBuffers(1, &vbo);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                 vertices.data(), GL_STATIC_DRAW);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 5 * sizeof(float), nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 5 * sizeof(float),
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glBindVertexArray(0);
}

SkinModel::~SkinModel() {
    if (vbo != 0)
        glDeleteBuffers(1, &vbo);
    if (vao != 0)
        glDeleteVertexArrays(1, &vao);
    if (texture != 0)
        glDeleteTextures(1, &texture);
}

void SkinModel::draw(GLuint shaderProgram, Vec3 feetPosition, float yawDegrees,
                     const float* partAngles, std::size_t angleCount, float hurtAmount,
                     float rollDegrees, const float* partYaw, const float* partRoll,
                     float bodyPitchDegrees, Vec3 pitchPivot, Vec3 bodyOffset, Vec3 bodyScale,
                     Vec3 tintColor, const Vec3* partOffset,
                     std::vector<Mat4>* partModelsOut) const {
    if (!isValid())
        return;

    glUseProgram(shaderProgram);
    const GLint modelLocation = glGetUniformLocation(shaderProgram, "model");
    const GLint foliageLocation = glGetUniformLocation(shaderProgram, "foliageUvBounds");
    const GLint jungleFoliageLocation =
        glGetUniformLocation(shaderProgram, "jungleFoliageUvBounds");
    const GLint acaciaFoliageLocation =
        glGetUniformLocation(shaderProgram, "acaciaFoliageUvBounds");
    const GLint spruceFoliageLocation =
        glGetUniformLocation(shaderProgram, "spruceFoliageUvBounds");
    const GLint birchFoliageLocation = glGetUniformLocation(shaderProgram, "birchFoliageUvBounds");
    const GLint cherryFoliageLocation =
        glGetUniformLocation(shaderProgram, "cherryFoliageUvBounds");

    // Save shader/texture state so the rest of the frame is unaffected.
    GLfloat savedModel[16]{};
    GLfloat savedFoliage[4]{};
    GLfloat savedJungleFoliage[4]{};
    GLfloat savedAcaciaFoliage[4]{};
    GLfloat savedSpruceFoliage[4]{};
    GLfloat savedBirchFoliage[4]{};
    GLfloat savedCherryFoliage[4]{};
    GLint previousTexture = 0;
    glGetUniformfv(shaderProgram, modelLocation, savedModel);
    glGetUniformfv(shaderProgram, foliageLocation, savedFoliage);
    glGetUniformfv(shaderProgram, jungleFoliageLocation, savedJungleFoliage);
    glGetUniformfv(shaderProgram, acaciaFoliageLocation, savedAcaciaFoliage);
    glGetUniformfv(shaderProgram, spruceFoliageLocation, savedSpruceFoliage);
    glGetUniformfv(shaderProgram, birchFoliageLocation, savedBirchFoliage);
    glGetUniformfv(shaderProgram, cherryFoliageLocation, savedCherryFoliage);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);

    // Block-atlas foliage tints do not apply to entity skins.
    glUniform4f(foliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(jungleFoliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(acaciaFoliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(spruceFoliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(birchFoliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(cherryFoliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    const GLint tintLocation = glGetUniformLocation(shaderProgram, "hurtTint");
    // HURT_OVERLAY: Minecraft's red hurt overlay is a constant 30% red while hurt (and while
    // dying). Other tint colours (the creeper's white flash) keep their own strength.
    const bool redHurtOverlay = tintColor.y < 0.5f && tintColor.z < 0.5f;
    const float tintStrength =
        redHurtOverlay ? (hurtAmount > 0.0f ? 0.3f : 0.0f) : 0.6f * hurtAmount;
    const Vec3 tintRgb = redHurtOverlay ? Vec3{1.0f, 0.0f, 0.0f} : tintColor;
    glUniform4f(tintLocation, tintRgb.x, tintRgb.y, tintRgb.z, tintStrength);
    glBindTexture(GL_TEXTURE_2D, texture);
    glBindVertexArray(vao);

    // Roll around the feet; lift the body so it lies on the ground instead of inside it.
    const float rollRadians = rollDegrees * 0.01745329251994329577f;
    const Mat4 lift = translationMatrix({0.0f, 0.4f * std::abs(std::sin(rollRadians)), 0.0f});
    Mat4 base = multiply(multiply(Mat4::translationYaw(feetPosition, yawDegrees), lift),
                         rotationZMatrix(rollDegrees));
    if (bodyScale.x != 1.0f || bodyScale.y != 1.0f || bodyScale.z != 1.0f) {
        // Scale around the feet (a swelling creeper).
        Mat4 scaling = Mat4::identity();
        scaling.value[0] = bodyScale.x;
        scaling.value[5] = bodyScale.y;
        scaling.value[10] = bodyScale.z;
        base = multiply(base, scaling);
    }
    if (bodyPitchDegrees != 0.0f) {
        // Tilt the whole body around pitchPivot (e.g. a spider going belly-first onto a
        // wall), then move it by bodyOffset.
        base = multiply(base, translationMatrix(bodyOffset));
        base = multiply(base, translationMatrix(pitchPivot));
        base = multiply(base, rotationXMatrix(bodyPitchDegrees));
        base = multiply(base, translationMatrix(Vec3{-pitchPivot.x, -pitchPivot.y, -pitchPivot.z}));
    }
    if (partModelsOut != nullptr) { // ITEM_IN_HAND
        partModelsOut->clear();
        partModelsOut->reserve(parts.size());
    }
    std::vector<Mat4> locals(parts.size(), Mat4::identity());
    for (std::size_t index = 0; index < parts.size(); ++index) {
        const float angle = index < angleCount ? partAngles[index] : 0.0f;
        const float yawAngle = partYaw != nullptr && index < angleCount ? partYaw[index] : 0.0f;
        const float rollAngle = partRoll != nullptr && index < angleCount ? partRoll[index] : 0.0f;
        // Same order as Minecraft: pitch first, then yaw, then roll, around the pivot.
        Mat4 local = translationMatrix(parts[index].pivot * scale);
        const int parentIndex = parts[index].parent;
        if (parentIndex >= 0 && static_cast<std::size_t>(parentIndex) < index) {
            const Vec3 parentPivot = parts[static_cast<std::size_t>(parentIndex)].pivot;
            const Vec3 relative{parts[index].pivot.x - parentPivot.x,
                                parts[index].pivot.y - parentPivot.y,
                                parts[index].pivot.z - parentPivot.z};
            local = multiply(locals[static_cast<std::size_t>(parentIndex)],
                             translationMatrix(relative * scale));
        }
        if (partOffset != nullptr && index < angleCount) {
            local = multiply(local, translationMatrix(partOffset[index] * scale));
        }
        if (rollAngle != 0.0f)
            local = multiply(local, rotationZMatrix(rollAngle));
        if (yawAngle != 0.0f) {
            local = multiply(local, Mat4::translationYaw(Vec3{0.0f, 0.0f, 0.0f}, yawAngle));
        }
        local = multiply(local, rotationXMatrix(angle));
        locals[index] = local;
        const Mat4 model = multiply(base, local);
        if (partModelsOut != nullptr)
            partModelsOut->push_back(model);
        glUniformMatrix4fv(modelLocation, 1, GL_FALSE, model.value.data());
        glDrawArrays(GL_TRIANGLES, static_cast<GLint>(index * VerticesPerPart), VerticesPerPart);
    }
    glBindVertexArray(0);

    glUniform4f(tintLocation, 0.0f, 0.0f, 0.0f, 0.0f);
    glUniformMatrix4fv(modelLocation, 1, GL_FALSE, savedModel);
    glUniform4fv(foliageLocation, 1, savedFoliage);
    glUniform4fv(jungleFoliageLocation, 1, savedJungleFoliage);
    glUniform4fv(acaciaFoliageLocation, 1, savedAcaciaFoliage);
    glUniform4fv(spruceFoliageLocation, 1, savedSpruceFoliage);
    glUniform4fv(birchFoliageLocation, 1, savedBirchFoliage);
    glUniform4fv(cherryFoliageLocation, 1, savedCherryFoliage);
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
}
