#pragma once

// Header-only sky: vertical gradient, sunrise/sunset glow near the sun and a
// layer of blocky drifting clouds, all drawn by one full-screen triangle.

#include "DayNightCycle.hpp"
#include "Math.hpp"
#include "TextureAtlas.hpp" // CLOUD_MAP: loadPngRgba

#include <GL/glew.h>

#include <algorithm>
#include <cmath>
#include <iostream>

struct SkyColors {
    float zenith[3]{0.47f, 0.65f, 1.0f};
    float horizon[3]{0.75f, 0.85f, 1.0f}; // also used as the fog colour
    float sunDirection[3]{0.0f, 1.0f, 0.0f};
    float day{1.0f}; // 0 = night, 1 = full day
};

class SkyRenderer {
  public:
    // Height of the cloud layer in stored world coordinates (the world's top is
    // at 192). One cloud cell is CloudCell blocks wide, like Minecraft's 12.
    static constexpr float CloudHeight = 200.0f;
    static constexpr float CloudCell = 12.0f;
    static constexpr float CloudThickness = 4.0f; // STARS_AND_3D_CLOUDS

    static SkyColors computeColors(const DayNightLighting& lighting, float phase) {
        SkyColors result;
        const float sunAngle = (phase - 0.25f) * 6.28318530718f;
        const float sunX = std::cos(sunAngle);
        const float sunY = std::sin(sunAngle);
        result.sunDirection[0] = sunX;
        result.sunDirection[1] = sunY;
        result.sunDirection[2] = 0.0f;

        const float linearDay = std::clamp((lighting.brightness - 0.50f) / 0.50f, 0.0f, 1.0f);
        const float day = linearDay * linearDay * (3.0f - 2.0f * linearDay);
        result.day = day;

        constexpr float nightZenith[3] = {0.004f, 0.007f, 0.022f};
        constexpr float nightHorizon[3] = {0.020f, 0.028f, 0.065f};
        constexpr float dayZenith[3] = {0.45f, 0.62f, 1.00f};
        constexpr float dayHorizon[3] = {0.76f, 0.86f, 1.00f};
        const float skyTint[3] = {lighting.skyRed, lighting.skyGreen, lighting.skyBlue};

        const float t = std::clamp(std::abs(sunY) / 0.35f, 0.0f, 1.0f);
        const float sunset = 1.0f - t * t * (3.0f - 2.0f * t);
        for (int i = 0; i < 3; ++i) {
            result.zenith[i] = nightZenith[i] + (dayZenith[i] - nightZenith[i]) * day;
            const float base = nightHorizon[i] + (dayHorizon[i] - nightHorizon[i]) * day;
            // Distant terrain takes a little of the sunset colour as well.
            result.horizon[i] = base + (skyTint[i] - base) * 0.40f * sunset;
        }
        return result;
    }

    bool initialize() {
        clear();
        program = createProgram();
        if (program == 0)
            return false;
        glGenVertexArrays(1, &vao);
        loadCloudMap(); // CLOUD_MAP
        return vao != 0;
    }

    void clear() {
        if (vao != 0)
            glDeleteVertexArrays(1, &vao);
        if (program != 0)
            glDeleteProgram(program);
        vao = 0;
        program = 0;
        if (cloudTexture != 0)
            glDeleteTextures(1, &cloudTexture); // CLOUD_MAP
        cloudTexture = 0;
    }

    bool isReady() const {
        return program != 0 && vao != 0;
    }

    // Call right after glClear and before drawing the world.
    void draw(Vec3 cameraPosition, Vec3 forward, float fovRadians, float aspect,
              const SkyColors& colors, float timeSeconds) const {
        if (!isReady())
            return;

        float rightX = -forward.z;
        float rightZ = forward.x;
        const float rightLength = std::sqrt(rightX * rightX + rightZ * rightZ);
        if (rightLength < 1.0e-4f) {
            rightX = 1.0f;
            rightZ = 0.0f;
        } else {
            rightX /= rightLength;
            rightZ /= rightLength;
        }
        const float rightY = 0.0f;
        const float upX = rightY * forward.z - rightZ * forward.y;
        const float upY = rightZ * forward.x - rightX * forward.z;
        const float upZ = rightX * forward.y - rightY * forward.x;

        GLint previousProgram = 0;
        GLint previousVao = 0;
        GLboolean previousDepthMask = GL_TRUE;
        const GLboolean previousDepthTest = glIsEnabled(GL_DEPTH_TEST);
        const GLboolean previousCull = glIsEnabled(GL_CULL_FACE);
        const GLboolean previousBlend = glIsEnabled(GL_BLEND);
        glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
        glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
        glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);

        glDisable(GL_DEPTH_TEST);
        glDisable(GL_CULL_FACE);
        glDisable(GL_BLEND);
        glDepthMask(GL_FALSE);
        glUseProgram(program);
        const auto uniform = [this](const char* name) {
            return glGetUniformLocation(program, name);
        };
        glUniform3f(uniform("camForward"), forward.x, forward.y, forward.z);
        glUniform3f(uniform("camRight"), rightX, rightY, rightZ);
        glUniform3f(uniform("camUp"), upX, upY, upZ);
        glUniform1f(uniform("tanHalfFov"), std::tan(fovRadians * 0.5f));
        glUniform1f(uniform("aspect"), aspect);
        glUniform3f(uniform("zenithColor"), colors.zenith[0], colors.zenith[1], colors.zenith[2]);
        glUniform3f(uniform("horizonColor"), colors.horizon[0], colors.horizon[1],
                    colors.horizon[2]);
        glUniform3f(uniform("sunDir"), colors.sunDirection[0], colors.sunDirection[1],
                    colors.sunDirection[2]);
        glUniform3f(uniform("cameraPos"), cameraPosition.x, cameraPosition.y, cameraPosition.z);
        glUniform1f(uniform("time"), timeSeconds);
        glUniform1f(uniform("cloudHeight"), CloudHeight);
        glUniform1f(uniform("cloudCell"), CloudCell);
        glUniform1f(uniform("cloudThickness"), CloudThickness);
        glUniform1f(uniform("dayAmount"), colors.day);
        // CLOUD_MAP: the cloud picture goes on its own texture unit
        GLint previousActiveTexture = 0;
        GLint previousCloudTexture = 0;
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
        glActiveTexture(GL_TEXTURE0 + CloudUnit);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousCloudTexture);
        glBindTexture(GL_TEXTURE_2D, cloudTexture);
        glUniform1i(uniform("cloudMap"), CloudUnit);
        glUniform1i(uniform("useCloudMap"), cloudTexture != 0 ? 1 : 0);
        glBindVertexArray(vao);
        glDrawArrays(GL_TRIANGLES, 0, 3);
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousCloudTexture));
        glActiveTexture(static_cast<GLenum>(previousActiveTexture));

        glBindVertexArray(static_cast<GLuint>(previousVao));
        glUseProgram(static_cast<GLuint>(previousProgram));
        glDepthMask(previousDepthMask);
        if (previousDepthTest == GL_TRUE)
            glEnable(GL_DEPTH_TEST);
        if (previousCull == GL_TRUE)
            glEnable(GL_CULL_FACE);
        if (previousBlend == GL_TRUE)
            glEnable(GL_BLEND);
    }

  private:
    GLuint program{0};
    GLuint vao{0};
    GLuint cloudTexture{0}; // CLOUD_MAP
    static constexpr int CloudUnit = 5;

    // CLOUD_MAP: one pixel of clouds.png is one cloud cell; transparent pixels are empty.
    void loadCloudMap() {
        LoadedImage image;
        bool loaded = false;
        for (const char* candidate : {"assets/textures/environment/clouds.png",
                                      "../assets/textures/environment/clouds.png"}) {
            if (loadPngRgba(candidate, image)) {
                loaded = true;
                break;
            }
        }
        if (!loaded || image.width <= 0 || image.height <= 0 ||
            image.rgba.size() < static_cast<std::size_t>(image.width) * image.height * 4) {
            std::cerr << "clouds.png not found: using the noise clouds\n";
            return;
        }
        GLint previousTexture = 0;
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glGenTextures(1, &cloudTexture);
        glBindTexture(GL_TEXTURE_2D, cloudTexture);
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, image.width, image.height, 0, GL_RGBA,
                     GL_UNSIGNED_BYTE, image.rgba.data());
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
    }

    static GLuint compile(GLenum type, const char* source) {
        const GLuint shader = glCreateShader(type);
        glShaderSource(shader, 1, &source, nullptr);
        glCompileShader(shader);
        GLint success = GL_FALSE;
        glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
        if (success == GL_FALSE) {
            char message[1024]{};
            glGetShaderInfoLog(shader, sizeof(message), nullptr, message);
            std::cerr << "Sky shader compilation failed: " << message << '\n';
            glDeleteShader(shader);
            return 0;
        }
        return shader;
    }

    static GLuint createProgram() {
        constexpr const char* vertexSource = R"(#version 330 core
out vec2 ndc;
void main() {
    vec2 corner = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
    ndc = corner * 2.0 - 1.0;
    gl_Position = vec4(ndc, 1.0, 1.0);
})";
        constexpr const char* fragmentSource = R"(#version 330 core
in vec2 ndc;
uniform vec3 camForward;
uniform vec3 camRight;
uniform vec3 camUp;
uniform float tanHalfFov;
uniform float aspect;
uniform vec3 zenithColor;
uniform vec3 horizonColor;
uniform vec3 sunDir;
uniform vec3 cameraPos;
uniform float time;
uniform float cloudHeight;
uniform float cloudCell;
uniform float cloudThickness;
uniform sampler2D cloudMap; // CLOUD_MAP
uniform int useCloudMap;
uniform float dayAmount;
out vec4 fragmentColor;

float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}
float valueNoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash12(i), hash12(i + vec2(1.0, 0.0)), f.x),
               mix(hash12(i + vec2(0.0, 1.0)), hash12(i + vec2(1.0, 1.0)), f.x), f.y);
}

float hash13(vec3 p3) {
    p3 = fract(p3 * 0.1031);
    p3 += dot(p3, p3.zyx + 31.32);
    return fract((p3.x + p3.y) * p3.z);
}
// One cloud cell is either filled or empty (blocky clouds, like Minecraft).
float cloudAt(vec2 cell) {
    if (useCloudMap != 0) { // CLOUD_MAP: a pixel of clouds.png is a cell
        ivec2 size = textureSize(cloudMap, 0);
        ivec2 texel = ivec2(mod(cell, vec2(size)));
        return texelFetch(cloudMap, texel, 0).a > 0.04 ? 1.0 : 0.0;
    }
    float n = 0.55 * valueNoise(cell / 3.5) + 0.45 * valueNoise(cell / 1.6 + 31.7);
    return step(0.57, n);
}

void main() {
    vec3 dir = normalize(camForward
        + camRight * (ndc.x * tanHalfFov * aspect)
        + camUp * (ndc.y * tanHalfFov));
    float h = dir.y;

    // Vertical gradient: bright near the horizon, deeper blue overhead.
    vec3 color = mix(horizonColor, zenithColor, pow(clamp(h, 0.0, 1.0), 0.6));

    // Sunrise / sunset glow, strongest near the horizon on the sun's side.
    float sunset = 1.0 - smoothstep(0.0, 0.35, abs(sunDir.y));
    vec2 flatDir = normalize(dir.xz + vec2(1.0e-5));
    vec2 flatSun = normalize(sunDir.xz + vec2(1.0e-5));
    float side = max(dot(flatDir, flatSun), 0.0);
    float band = exp(-abs(h) * 4.5);
    float glow = clamp(sunset * pow(side, 2.0) * band * 0.9, 0.0, 1.0);
    color = mix(color, vec3(1.0, 0.50, 0.22), glow);

    // Stars: a fixed grid on the sky sphere that turns together with the sun and moon.
    float starAmount = 1.0 - smoothstep(0.05, 0.45, dayAmount);
    if (starAmount > 0.0 && h > 0.0) {
        float sc = sunDir.x;
        float ss = sunDir.y;
        vec3 d = vec3(dir.x * sc + dir.y * ss, -dir.x * ss + dir.y * sc, dir.z);
        vec3 g = d * 70.0;
        vec3 id = floor(g);
        float r = hash13(id);
        if (r > 0.975) {
            vec3 jitter = vec3(hash13(id + 1.7), hash13(id + 5.3), hash13(id + 9.1)) - 0.5;
            float dist = length(fract(g) - 0.5 - jitter * 0.6);
            float star = smoothstep(0.16, 0.0, dist);
            float twinkle = 0.75 + 0.25 * sin(time * (1.5 + r * 3.0) + r * 40.0);
            float magnitude = 0.45 + 0.55 * hash13(id + 3.3);
            vec3 starColor = mix(vec3(0.80, 0.86, 1.0), vec3(1.0, 0.95, 0.85), hash13(id + 7.9));
            color += starColor * star * twinkle * magnitude * starAmount
                * smoothstep(0.0, 0.12, h);
        }
    }

    // 3D blocky clouds: a slab cloudThickness blocks thick made of cloudCell-sized cells.
    // The ray walks the cell grid (DDA) through the slab and stops at the first filled
    // cell; the underside and the sides are shaded differently.
    if (h > 0.015 && cameraPos.y < cloudHeight) {
        float t0 = (cloudHeight - cameraPos.y) / h;
        float t1 = (cloudHeight + cloudThickness - cameraPos.y) / h;
        vec2 o = cameraPos.xz + vec2(time * 0.6, 0.0);
        vec2 d2 = dir.xz;
        vec2 stepDir = vec2(d2.x >= 0.0 ? 1.0 : -1.0, d2.y >= 0.0 ? 1.0 : -1.0);
        vec2 safeD = d2;
        if (abs(safeD.x) < 1.0e-5) safeD.x = 1.0e-5 * stepDir.x;
        if (abs(safeD.y) < 1.0e-5) safeD.y = 1.0e-5 * stepDir.y;
        vec2 cell = floor((o + d2 * t0) / cloudCell);
        vec2 nextEdge = (cell + vec2(stepDir.x > 0.0 ? 1.0 : 0.0,
                                     stepDir.y > 0.0 ? 1.0 : 0.0)) * cloudCell;
        vec2 tMax = (nextEdge - o) / safeD;
        vec2 tDelta = cloudCell / abs(safeD);
        float tCurrent = t0;
        int axis = 2;           // 2 = entered from below
        bool hit = false;
        for (int i = 0; i < 24; ++i) {
            if (tCurrent > t1) break;
            if (cloudAt(cell) > 0.5) { hit = true; break; }
            if (tMax.x < tMax.y) {
                tCurrent = tMax.x; tMax.x += tDelta.x; cell.x += stepDir.x; axis = 0;
            } else {
                tCurrent = tMax.y; tMax.y += tDelta.y; cell.y += stepDir.y; axis = 1;
            }
        }
        if (hit) {
            float shade = axis == 2 ? 0.68 : (axis == 0 ? 0.84 : 0.93);
            float fade = smoothstep(0.015, 0.14, h);
            vec3 cloudColor = mix(vec3(0.05, 0.06, 0.11), vec3(1.0), dayAmount);
            cloudColor = mix(cloudColor, vec3(1.0, 0.66, 0.46), sunset * 0.55 * dayAmount);
            color = mix(color, cloudColor * shade, fade * 0.80);
        }
    }
    fragmentColor = vec4(color, 1.0);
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
            std::cerr << "Sky shader link failed: " << message << '\n';
            glDeleteProgram(result);
            return 0;
        }
        return result;
    }
};
