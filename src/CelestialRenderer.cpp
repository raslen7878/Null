#include "CelestialRenderer.hpp"

#include "CelestialTextureProcessing.hpp"
#include "TextureAtlas.hpp"

#include <cmath>
#include <iostream>

namespace {

constexpr const char* MoonTextureNames[] = {
    "full_moon.png", "waning_gibbous.png",  "third_quarter.png", "waning_crescent.png",
    "new_moon.png",  "waxing_crescent.png", "first_quarter.png", "waxing_gibbous.png"};
constexpr float CelestialDistance = 180.0f;
constexpr float CelestialSize = 18.0f;
constexpr float Pi = 3.14159265358979323846f;

GLuint loadCelestialTexture(const std::string& path) {
    LoadedImage image;
    if (!loadPngRgba(path, image) || image.width <= 0 || image.height <= 0) {
        std::cerr << "Could not load celestial texture '" << path << "'\n";
        return 0;
    }
    removeDarkBorderBackground(image);
    const GLuint texture = createTexture(image);
    if (texture == 0) {
        std::cerr << "Could not upload celestial texture '" << path << "'\n";
    }
    return texture;
}

} // namespace

bool CelestialRenderer::initialize(const std::string& textureDirectory) {
    clear();
    sunTexture = loadCelestialTexture(textureDirectory + "/sun.png");
    for (int i = 0; i < MoonTextureCount; ++i) {
        moonTextures[static_cast<std::size_t>(i)] =
            loadCelestialTexture(textureDirectory + "/" + MoonTextureNames[i]);
    }
    bool texturesLoaded = sunTexture != 0;
    for (GLuint texture : moonTextures)
        texturesLoaded = texturesLoaded && texture != 0;
    if (!texturesLoaded) {
        clear();
        return false;
    }

    constexpr float initialVertices[] = {
        0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 0.0f, 1.0f, 1.0f,
        0.0f, 0.0f, 0.0f, 1.0f, 1.0f, 0.0f, 0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f};
    glGenVertexArrays(1, &vao);
    glGenBuffers(1, &vbo);
    if (vao == 0 || vbo == 0) {
        std::cerr << "Could not create celestial body geometry\n";
        clear();
        return false;
    }
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER, sizeof(initialVertices), initialVertices, GL_DYNAMIC_DRAW);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 5 * sizeof(float), nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 5 * sizeof(float),
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glBindVertexArray(0);
    return true;
}

void CelestialRenderer::drawBody(GLuint program, const Mat4& projection, const Mat4& view,
                                 const Camera& camera, Vec3 direction, GLuint texture) {
    if (texture == 0)
        return;
    direction = normalize(direction);
    const Vec3 center = camera.position + direction * CelestialDistance;
    const Vec3 referenceUp =
        std::abs(direction.y) > 0.95f ? Vec3{0.0f, 0.0f, 1.0f} : Vec3{0.0f, 1.0f, 0.0f};
    const Vec3 right = normalize(cross(direction, referenceUp));
    const Vec3 up = normalize(cross(right, direction));
    const Vec3 halfRight = right * (CelestialSize * 0.5f);
    const Vec3 halfUp = up * (CelestialSize * 0.5f);
    const Vec3 corners[] = {center - halfRight - halfUp, center - halfRight + halfUp,
                            center + halfRight + halfUp, center + halfRight + halfUp,
                            center + halfRight - halfUp, center - halfRight - halfUp};
    constexpr float uv[][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f},
                               {1.0f, 1.0f}, {1.0f, 0.0f}, {0.0f, 0.0f}};
    for (int i = 0; i < 6; ++i) {
        const std::size_t offset = static_cast<std::size_t>(i) * 5;
        vertices[offset] = corners[i].x;
        vertices[offset + 1] = corners[i].y;
        vertices[offset + 2] = corners[i].z;
        vertices[offset + 3] = uv[i][0];
        vertices[offset + 4] = uv[i][1];
    }

    const Mat4 model = Mat4::identity();
    glUseProgram(program);
    glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE, model.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                       projection.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, view.value.data());
    glUniform1f(glGetUniformLocation(program, "daylight"), 1.0f);
    glUniform1f(glGetUniformLocation(program, "fogStart"), 10000.0f);
    glUniform1f(glGetUniformLocation(program, "fogEnd"), 10001.0f);
    glUniform4f(glGetUniformLocation(program, "hurtTint"), 0.0f, 0.0f, 0.0f, 0.0f);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, texture);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferSubData(GL_ARRAY_BUFFER, 0, sizeof(vertices), vertices.data());
    glDrawArrays(GL_TRIANGLES, 0, 6);
}

void CelestialRenderer::draw(GLuint program, const Mat4& projection, const Mat4& view,
                             const Camera& camera, const DayNightCycle& cycle) {
    if (vao == 0)
        return;
    const float sunAngle = (cycle.phase() - 0.25f) * 2.0f * Pi;
    const Vec3 sunDirection{std::cos(sunAngle), std::sin(sunAngle), 0.0f};
    const bool daytime = sunDirection.y > 0.0f;

    GLboolean previousDepthMask = GL_TRUE;
    glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);
    const GLboolean previousBlend = glIsEnabled(GL_BLEND);
    GLint previousBlendSrcRgb = GL_ONE;
    GLint previousBlendDstRgb = GL_ZERO;
    GLint previousBlendSrcAlpha = GL_ONE;
    GLint previousBlendDstAlpha = GL_ZERO;
    glGetIntegerv(GL_BLEND_SRC_RGB, &previousBlendSrcRgb);
    glGetIntegerv(GL_BLEND_DST_RGB, &previousBlendDstRgb);
    glGetIntegerv(GL_BLEND_SRC_ALPHA, &previousBlendSrcAlpha);
    glGetIntegerv(GL_BLEND_DST_ALPHA, &previousBlendDstAlpha);
    glDepthMask(GL_FALSE);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);

    if (daytime) {
        drawBody(program, projection, view, camera, sunDirection, sunTexture);
    } else {
        const std::size_t phase = static_cast<std::size_t>(cycle.moonPhaseIndex());
        drawBody(program, projection, view, camera, sunDirection * -1.0f, moonTextures[phase]);
    }

    glBlendFuncSeparate(
        static_cast<GLenum>(previousBlendSrcRgb), static_cast<GLenum>(previousBlendDstRgb),
        static_cast<GLenum>(previousBlendSrcAlpha), static_cast<GLenum>(previousBlendDstAlpha));
    glDepthMask(previousDepthMask);
    if (previousBlend == GL_FALSE)
        glDisable(GL_BLEND);
    glBindVertexArray(0);
}

void CelestialRenderer::clear() {
    if (vbo != 0)
        glDeleteBuffers(1, &vbo);
    if (vao != 0)
        glDeleteVertexArrays(1, &vao);
    if (sunTexture != 0)
        glDeleteTextures(1, &sunTexture);
    for (GLuint& texture : moonTextures) {
        if (texture != 0)
            glDeleteTextures(1, &texture);
        texture = 0;
    }
    vbo = 0;
    vao = 0;
    sunTexture = 0;
}
