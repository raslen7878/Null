#!/usr/bin/env python3
"""
apply_atmosphere.py - makes the game feel more like Minecraft.

Run it from the project root (the folder that contains src/):

    python3 apply_atmosphere.py            # apply
    python3 apply_atmosphere.py --revert   # restore the original files

What it changes
  * main.cpp        fog that actually hides the world edge, 70 degree FOV,
                    dynamic shadow map switched off, sky + clouds drawn
  * SkyRenderer.hpp NEW (header only): gradient sky, sunrise/sunset glow,
                    blocky drifting clouds
  * Chunk.hpp/.cpp  Minecraft face shading + smooth lighting (ambient occlusion)
  * DayNightCycle   full brightness at midday
  * BlockOutline    thin black outline at 40% opacity
  * BlockBreakParticles  camera-facing pixel-chunk particles
  * World.hpp       render radius (set RENDER_RADIUS = None to skip)

Nothing is written unless EVERY patch matches, and originals are saved to
.atmosphere_backup/ so --revert works.
"""
import pathlib
import shutil
import sys

RENDER_RADIUS = 6          # was 4. Set to None to leave World.hpp alone.
ENABLE_DYNAMIC_SHADOWS = False

ROOT = pathlib.Path(".")
SRC = ROOT / "src"
BACKUP = ROOT / ".atmosphere_backup"
TOUCHED = [
    "main.cpp", "Chunk.hpp", "Chunk.cpp", "DayNightCycle.cpp",
    "BlockOutline.cpp", "BlockBreakParticles.cpp", "BlockBreakParticles.hpp",
    "World.hpp",
]
NEW_FILES = ["SkyRenderer.hpp"]


# --------------------------------------------------------------------------
# New file: SkyRenderer.hpp
# --------------------------------------------------------------------------
SKY_RENDERER_HPP = r'''#pragma once

// Header-only sky: vertical gradient, sunrise/sunset glow near the sun and a
// layer of blocky drifting clouds, all drawn by one full-screen triangle.

#include "DayNightCycle.hpp"
#include "Math.hpp"

#include <GL/glew.h>

#include <algorithm>
#include <cmath>
#include <iostream>

struct SkyColors {
    float zenith[3]{0.47f, 0.65f, 1.0f};
    float horizon[3]{0.75f, 0.85f, 1.0f};  // also used as the fog colour
    float sunDirection[3]{0.0f, 1.0f, 0.0f};
    float day{1.0f};                       // 0 = night, 1 = full day
};

class SkyRenderer {
public:
    // Height of the cloud layer in stored world coordinates (the world's top is
    // at 192). One cloud cell is CloudCell blocks wide, like Minecraft's 12.
    static constexpr float CloudHeight = 200.0f;
    static constexpr float CloudCell = 12.0f;

    static SkyColors computeColors(const DayNightLighting& lighting, float phase) {
        SkyColors result;
        const float sunAngle = (phase - 0.25f) * 6.28318530718f;
        const float sunX = std::cos(sunAngle);
        const float sunY = std::sin(sunAngle);
        result.sunDirection[0] = sunX;
        result.sunDirection[1] = sunY;
        result.sunDirection[2] = 0.0f;

        const float linearDay = std::clamp((lighting.brightness - 0.50f) / 0.50f,
                                           0.0f, 1.0f);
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
        if (program == 0) return false;
        glGenVertexArrays(1, &vao);
        return vao != 0;
    }

    void clear() {
        if (vao != 0) glDeleteVertexArrays(1, &vao);
        if (program != 0) glDeleteProgram(program);
        vao = 0;
        program = 0;
    }

    bool isReady() const { return program != 0 && vao != 0; }

    // Call right after glClear and before drawing the world.
    void draw(Vec3 cameraPosition, Vec3 forward, float fovRadians, float aspect,
              const SkyColors& colors, float timeSeconds) const {
        if (!isReady()) return;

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
        glUniform3f(uniform("zenithColor"), colors.zenith[0], colors.zenith[1],
                    colors.zenith[2]);
        glUniform3f(uniform("horizonColor"), colors.horizon[0], colors.horizon[1],
                    colors.horizon[2]);
        glUniform3f(uniform("sunDir"), colors.sunDirection[0], colors.sunDirection[1],
                    colors.sunDirection[2]);
        glUniform3f(uniform("cameraPos"), cameraPosition.x, cameraPosition.y,
                    cameraPosition.z);
        glUniform1f(uniform("time"), timeSeconds);
        glUniform1f(uniform("cloudHeight"), CloudHeight);
        glUniform1f(uniform("cloudCell"), CloudCell);
        glUniform1f(uniform("dayAmount"), colors.day);
        glBindVertexArray(vao);
        glDrawArrays(GL_TRIANGLES, 0, 3);

        glBindVertexArray(static_cast<GLuint>(previousVao));
        glUseProgram(static_cast<GLuint>(previousProgram));
        glDepthMask(previousDepthMask);
        if (previousDepthTest == GL_TRUE) glEnable(GL_DEPTH_TEST);
        if (previousCull == GL_TRUE) glEnable(GL_CULL_FACE);
        if (previousBlend == GL_TRUE) glEnable(GL_BLEND);
    }

private:
    GLuint program{0};
    GLuint vao{0};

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

    // Blocky clouds on a flat layer, fading into the haze near the horizon.
    if (h > 0.015 && cameraPos.y < cloudHeight) {
        float t = (cloudHeight - cameraPos.y) / h;
        vec2 p = (cameraPos.xz + dir.xz * t + vec2(time * 1.6, 0.0)) / cloudCell;
        vec2 cell = floor(p);
        float n = 0.65 * valueNoise(cell / 7.0) + 0.35 * valueNoise(cell / 2.5 + 31.7);
        float cover = step(0.54, n);
        float fade = smoothstep(0.015, 0.14, h);
        vec3 cloudColor = mix(vec3(0.05, 0.06, 0.11), vec3(1.0), dayAmount);
        cloudColor = mix(cloudColor, vec3(1.0, 0.66, 0.46), sunset * 0.55 * dayAmount);
        color = mix(color, cloudColor, cover * fade * 0.88);
    }
    fragmentColor = vec4(color, 1.0);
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
            std::cerr << "Sky shader link failed: " << message << '\n';
            glDeleteProgram(result);
            return 0;
        }
        return result;
    }
};
'''


# --------------------------------------------------------------------------
# Patch machinery
# --------------------------------------------------------------------------
class PatchError(Exception):
    pass


class Patcher:
    def __init__(self):
        self.texts = {}

    def load(self, name):
        path = SRC / name
        if not path.exists():
            raise PatchError(f"missing file: {path}")
        self.texts[name] = path.read_text(encoding="utf-8")

    def sub(self, name, old, new, count=1):
        text = self.texts[name]
        found = text.count(old)
        if found != count:
            first_line = old.strip().splitlines()[0][:70]
            raise PatchError(
                f"{name}: expected {count} match(es) but found {found} for:\n"
                f"    {first_line}")
        self.texts[name] = text.replace(old, new)

    def between(self, name, start, end, new):
        text = self.texts[name]
        a = text.find(start)
        b = text.find(end, a + 1) if a >= 0 else -1
        if a < 0 or b < 0:
            raise PatchError(f"{name}: could not find region starting with:\n"
                             f"    {start.strip().splitlines()[0][:70]}")
        self.texts[name] = text[:a] + new + text[b:]


def build_patches(p):
    # ---------------------------------------------------------------- main.cpp
    p.sub("main.cpp",
          '#include "ShadowMap.hpp"\n',
          '#include "ShadowMap.hpp"\n#include "SkyRenderer.hpp"\n')

    p.sub("main.cpp",
          '    ShadowMap shadowMap;\n',
          '    ShadowMap shadowMap;\n'
          '    SkyRenderer skyRenderer;\n'
          '    if (!skyRenderer.initialize()) {\n'
          '        std::cerr << "Warning: sky shader unavailable; using a flat sky colour\\n";\n'
          '    }\n')

    p.sub("main.cpp",
          '    shadowMap.clear();\n',
          '    shadowMap.clear();\n    skyRenderer.clear();\n')

    p.sub("main.cpp",
          '            glClearColor(lighting.skyRed, lighting.skyGreen,\n'
          '                         lighting.skyBlue, 1.0f);\n',
          '            const SkyColors skyColors =\n'
          '                SkyRenderer::computeColors(lighting, dayNight.phase());\n'
          '            glClearColor(skyColors.horizon[0], skyColors.horizon[1],\n'
          '                         skyColors.horizon[2], 1.0f);\n')

    p.sub("main.cpp",
          '            const Mat4 projection = Mat4::perspective(\n'
          '                1.0472f, static_cast<float>(width) / static_cast<float>(height), 0.1f, 220.0f);\n',
          '            constexpr float fieldOfView = 1.22173f;  // 70 degrees, Minecraft default\n'
          '            const float aspectRatio = static_cast<float>(width) / static_cast<float>(height);\n'
          '            const Mat4 projection = Mat4::perspective(\n'
          '                fieldOfView, aspectRatio, 0.1f, 220.0f);\n')

    shadow_flag = "true" if ENABLE_DYNAMIC_SHADOWS else "false"
    p.sub("main.cpp",
          '            shadowMap.render(world, camera.position, sunDirection, textureAtlas);\n',
          '            // Vanilla Minecraft has no shadow map; it makes the picture blurry.\n'
          f'            constexpr bool EnableDynamicShadows = {shadow_flag};\n'
          '            if (EnableDynamicShadows) {\n'
          '                shadowMap.render(world, camera.position, sunDirection, textureAtlas);\n'
          '            }\n'
          '            skyRenderer.draw(camera.position, camera.forward(), fieldOfView,\n'
          '                             aspectRatio, skyColors,\n'
          '                             static_cast<float>(glfwGetTime()));\n')

    # Sun and moon must not be swallowed by the (now much closer) fog.
    p.sub("main.cpp",
          '            celestialRenderer.draw(program, projection, view, camera, dayNight);\n',
          '            glUniform1f(glGetUniformLocation(program, "fogStart"), 1.0e6f);\n'
          '            glUniform1f(glGetUniformLocation(program, "fogEnd"), 2.0e6f);\n'
          '            celestialRenderer.draw(program, projection, view, camera, dayNight);\n')

    p.sub("main.cpp",
          '            glUniform3f(glGetUniformLocation(program, "fogColor"),\n'
          '                        lighting.skyRed, lighting.skyGreen, lighting.skyBlue);\n'
          '            glUniform1f(glGetUniformLocation(program, "fogStart"), 72.0f);\n'
          '            glUniform1f(glGetUniformLocation(program, "fogEnd"), 168.0f);\n',
          '            glUniform3f(glGetUniformLocation(program, "fogColor"),\n'
          '                        skyColors.horizon[0], skyColors.horizon[1],\n'
          '                        skyColors.horizon[2]);\n'
          '            // Fog must finish just inside the render distance, otherwise the\n'
          '            // edge of the loaded world is visible as a hard cut.\n'
          '            const float renderDistance = static_cast<float>(World::RenderRadius) * 16.0f;\n'
          '            glUniform1f(glGetUniformLocation(program, "fogStart"),\n'
          '                        renderDistance * 0.55f);\n'
          '            glUniform1f(glGetUniformLocation(program, "fogEnd"),\n'
          '                        renderDistance - 6.0f);\n')

    # ------------------------------------------------------- DayNightCycle.cpp
    p.sub("DayNightCycle.cpp", '0.890f, 0.92f}}', '0.890f, 1.00f}}', count=2)

    # --------------------------------------------------------------- Chunk.hpp
    p.sub("Chunk.hpp",
          'inline float blockFaceLight(BlockFace face, float skyLight) {\n'
          '    constexpr float FaceFactors[] = {0.78f, 0.78f, 1.0f, 0.5f, 0.72f, 0.72f};\n'
          '    const float ambientOcclusion = 0.68f + 0.32f * skyLight;\n'
          '    return FaceFactors[static_cast<int>(face)] * ambientOcclusion;\n'
          '}\n',
          '// Same per-face brightness as Minecraft: top 1.0, bottom 0.5,\n'
          '// X faces (Left/Right) 0.6, Z faces (Back/Front) 0.8.\n'
          'inline float blockFaceLight(BlockFace face, float skyLight) {\n'
          '    constexpr float FaceFactors[] = {0.6f, 0.6f, 1.0f, 0.5f, 0.8f, 0.8f};\n'
          '    // Lower CaveFloor = darker caves (there are no torches yet, so do not go to 0).\n'
          '    constexpr float CaveFloor = 0.30f;\n'
          '    const float ambientOcclusion = CaveFloor + (1.0f - CaveFloor) * skyLight;\n'
          '    return FaceFactors[static_cast<int>(face)] * ambientOcclusion;\n'
          '}\n')

    p.sub("Chunk.hpp",
          '    template <typename BlockLookup>\n'
          '    void rebuildMesh(const BlockLookup& getWorldBlock) {\n',
          '    // Corner positions of each face, in the same order addFace() uses.\n'
          '    static constexpr float FaceCornerOffsets[6][4][3] = {\n'
          '        {{0,0,0},{0,1,0},{0,1,1},{0,0,1}},\n'
          '        {{1,0,1},{1,1,1},{1,1,0},{1,0,0}},\n'
          '        {{0,1,1},{0,1,0},{1,1,0},{1,1,1}},\n'
          '        {{0,0,0},{0,0,1},{1,0,1},{1,0,0}},\n'
          '        {{1,0,0},{1,1,0},{0,1,0},{0,0,0}},\n'
          '        {{0,0,1},{0,1,1},{1,1,1},{1,0,1}}\n'
          '    };\n'
          '\n'
          '    static bool occludesAmbientLight(Block block) {\n'
          '        return block != Block::Air && block != Block::Glass\n'
          '            && block != Block::Leaves && block != Block::JungleLeaves\n'
          '            && block != Block::AcaciaLeaves;\n'
          '    }\n'
          '\n'
          '    // Minecraft-style smooth lighting: darken a face corner depending on how\n'
          '    // many solid blocks touch it (two sides + the diagonal).\n'
          '    template <typename BlockLookup>\n'
          '    static float cornerOcclusion(const BlockLookup& lookup, int blockX, int blockY,\n'
          '                                 int blockZ, int face, int corner) {\n'
          '        constexpr int normals[6][3] = {\n'
          '            {-1, 0, 0}, {1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, -1}, {0, 0, 1}\n'
          '        };\n'
          '        const int axis = face / 2;\n'
          '        const int tangentA = (axis + 1) % 3;\n'
          '        const int tangentB = (axis + 2) % 3;\n'
          '        const int base[3] = {blockX + normals[face][0], blockY + normals[face][1],\n'
          '                             blockZ + normals[face][2]};\n'
          '        const int directionA = FaceCornerOffsets[face][corner][tangentA] > 0.5f ? 1 : -1;\n'
          '        const int directionB = FaceCornerOffsets[face][corner][tangentB] > 0.5f ? 1 : -1;\n'
          '        const auto solidAt = [&](int offsetA, int offsetB) {\n'
          '            int cell[3] = {base[0], base[1], base[2]};\n'
          '            cell[tangentA] += offsetA;\n'
          '            cell[tangentB] += offsetB;\n'
          '            return occludesAmbientLight(lookup(cell[0], cell[1], cell[2])) ? 1 : 0;\n'
          '        };\n'
          '        const int sideA = solidAt(directionA, 0);\n'
          '        const int sideB = solidAt(0, directionB);\n'
          '        const int diagonal = solidAt(directionA, directionB);\n'
          '        const int level = (sideA && sideB) ? 0 : 3 - (sideA + sideB + diagonal);\n'
          '        constexpr float Levels[4] = {0.50f, 0.68f, 0.84f, 1.0f};\n'
          '        return Levels[level];\n'
          '    }\n'
          '\n'
          '    template <typename BlockLookup>\n'
          '    void rebuildMesh(const BlockLookup& getWorldBlock) {\n')

    p.sub("Chunk.hpp",
          '                            addFace(vertices, static_cast<float>(worldX), static_cast<float>(y),\n'
          '                                    static_cast<float>(worldZ), face,\n'
          '                                    textureForBlock(block, face),\n'
          '                                    blockFaceLight(static_cast<BlockFace>(face),\n'
          '                                        columnSkyLight[static_cast<std::size_t>(y)]));\n',
          '                            const float faceLight = blockFaceLight(\n'
          '                                static_cast<BlockFace>(face),\n'
          '                                columnSkyLight[static_cast<std::size_t>(y)]);\n'
          '                            float cornerLight[4];\n'
          '                            for (int corner = 0; corner < 4; ++corner) {\n'
          '                                cornerLight[corner] = faceLight * cornerOcclusion(\n'
          '                                    getWorldBlock, worldX, y, worldZ, face, corner);\n'
          '                            }\n'
          '                            addFace(vertices, static_cast<float>(worldX), static_cast<float>(y),\n'
          '                                    static_cast<float>(worldZ), face,\n'
          '                                    textureForBlock(block, face), cornerLight);\n')

    p.sub("Chunk.hpp",
          '                        int face, TextureTile tile, float light);\n',
          '                        int face, TextureTile tile, const float* cornerLight);\n')

    # --------------------------------------------------------------- Chunk.cpp
    p.sub("Chunk.cpp",
          '                    int face, TextureTile tile, float light) {\n',
          '                    int face, TextureTile tile, const float* cornerLight) {\n')
    p.sub("Chunk.cpp",
          '    constexpr int order[6] = {0, 1, 2, 2, 3, 0};\n',
          '    constexpr std::array<int, 6> defaultOrder{{0, 1, 2, 2, 3, 0}};\n'
          '    constexpr std::array<int, 6> flippedOrder{{1, 2, 3, 3, 0, 1}};\n'
          '    // Split the quad along the diagonal through the darker corner so the\n'
          '    // ambient-occlusion gradient does not show a one-sided seam.\n'
          '    const bool flip = cornerLight[0] + cornerLight[2] > cornerLight[1] + cornerLight[3];\n'
          '    const std::array<int, 6>& order = flip ? flippedOrder : defaultOrder;\n')
    p.sub("Chunk.cpp",
          '            uvCorners[corner][1] == 0.0f ? uv.vBottom : uv.vTop,\n'
          '            light\n',
          '            uvCorners[corner][1] == 0.0f ? uv.vBottom : uv.vTop,\n'
          '            cornerLight[corner]\n')

    # ---------------------------------------------------------- BlockOutline.cpp
    p.sub("BlockOutline.cpp",
          '    fragmentColor = vec4(outlineColor, 1.0);\n',
          '    fragmentColor = vec4(outlineColor, 0.40);\n')
    p.sub("BlockOutline.cpp",
          'glUniform3f(glGetUniformLocation(program, "outlineColor"), 0.04f, 0.04f, 0.04f);\n',
          'glUniform3f(glGetUniformLocation(program, "outlineColor"), 0.0f, 0.0f, 0.0f);\n')
    p.sub("BlockOutline.cpp",
          '    glBindVertexArray(vao);\n'
          '    glLineWidth(2.0f);\n'
          '    glDrawArrays(GL_LINES, 0, 24);\n'
          '    glLineWidth(1.0f);\n',
          '    const GLboolean blendWasEnabled = glIsEnabled(GL_BLEND);\n'
          '    glEnable(GL_BLEND);\n'
          '    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);\n'
          '    glBindVertexArray(vao);\n'
          '    glLineWidth(2.0f);\n'
          '    glDrawArrays(GL_LINES, 0, 24);\n'
          '    glLineWidth(1.0f);\n'
          '    if (blendWasEnabled == GL_FALSE) glDisable(GL_BLEND);\n')

    # ------------------------------------------------- BlockBreakParticles.*
    p.sub("BlockBreakParticles.hpp",
          '    float lifetime{0.6f};\n',
          '    float lifetime{0.6f};\n'
          '    float sampleU{0.0f};  // top-left of the random 4x4 pixel piece of the texture\n'
          '    float sampleV{0.0f};\n')
    p.sub("BlockBreakParticles.cpp",
          'constexpr std::size_t VerticesPerParticle = 36;\n',
          'constexpr std::size_t VerticesPerParticle = 6;  // one camera-facing quad\n')
    p.sub("BlockBreakParticles.cpp",
          'Vec3 rotateParticlePoint(Vec3 point, float rotationX, float rotationY) {\n',
          '[[maybe_unused]] Vec3 rotateParticlePoint(Vec3 point, float rotationX, float rotationY) {\n')
    p.sub("BlockBreakParticles.cpp",
          '        particle.lifetime = 0.35f + unit() * 0.45f;\n',
          '        particle.lifetime = 0.35f + unit() * 0.45f;\n'
          '        particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;\n'
          '        particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;\n')
    p.between("BlockBreakParticles.cpp",
              '    constexpr float cubeCorners[6][4][3] = {',
              '    GLint previousProgram = 0;',
              '    // Minecraft-style: flat quads that face the camera and show a random\n'
              '    // 4x4 pixel piece of the block texture (no spinning cubes).\n'
              '    const float* viewData = view.value.data();\n'
              '    const Vec3 cameraRight{viewData[0], viewData[4], viewData[8]};\n'
              '    const Vec3 cameraUp{viewData[1], viewData[5], viewData[9]};\n'
              '    constexpr int triangleOrder[6] = {0, 1, 2, 2, 3, 0};\n'
              '    constexpr float quadCorners[4][2] = {{-1,-1},{-1,1},{1,1},{1,-1}};\n'
              '    constexpr float quadUv[4][2] = {{0,0},{0,1},{1,1},{1,0}};\n'
              '    constexpr float particleShade = 0.7f;\n'
              '\n'
              '    for (const BlockBreakParticle& particle : particles) {\n'
              '        const float normalizedAge = std::clamp(particle.age / particle.lifetime, 0.0f, 1.0f);\n'
              '        const float alpha = 1.0f - normalizedAge * normalizedAge;\n'
              '        const float half = particle.size * 0.9f;\n'
              '        const int tileIndex = static_cast<int>(\n'
              '            Chunk::textureForBlock(particle.type, static_cast<int>(BlockFace::Left)));\n'
              '        const AtlasUvRect uvRect = TextureAtlasLayout::blockTileUv(tileIndex);\n'
              '        for (int index : triangleOrder) {\n'
              '            const Vec3 position = particle.position\n'
              '                + cameraRight * (quadCorners[index][0] * half)\n'
              '                + cameraUp * (quadCorners[index][1] * half);\n'
              '            const float u = uvRect.u0 + (uvRect.u1 - uvRect.u0)\n'
              '                * (particle.sampleU + 0.25f * quadUv[index][0]);\n'
              '            const float v = uvRect.vBottom + (uvRect.vTop - uvRect.vBottom)\n'
              '                * (particle.sampleV + 0.25f * quadUv[index][1]);\n'
              '            appendParticleVertex(vertices, position, u, v, particleShade, alpha);\n'
              '        }\n'
              '    }\n'
              '\n')

    # ----------------------------------------------------------------- World.hpp
    if RENDER_RADIUS is not None:
        p.sub("World.hpp",
              'static constexpr int RenderRadius = 4;\n',
              f'static constexpr int RenderRadius = {int(RENDER_RADIUS)};\n')


# --------------------------------------------------------------------------
def revert():
    if not BACKUP.exists():
        print("No .atmosphere_backup/ folder found - nothing to revert.")
        return 1
    for name in TOUCHED:
        saved = BACKUP / name
        if saved.exists():
            shutil.copy2(saved, SRC / name)
            print(f"restored  src/{name}")
    for name in NEW_FILES:
        target = SRC / name
        if target.exists():
            target.unlink()
            print(f"removed   src/{name}")
    print("Done. Rebuild the project.")
    return 0


def apply():
    if not SRC.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1
    if (SRC / "SkyRenderer.hpp").exists():
        print("SkyRenderer.hpp already exists - the patch looks already applied.\n"
              "Use --revert first if you want to apply it again.")
        return 1

    patcher = Patcher()
    try:
        for name in TOUCHED:
            if name == "World.hpp" and RENDER_RADIUS is None:
                continue
            patcher.load(name)
        build_patches(patcher)
    except PatchError as error:
        print("PATCH ABORTED - no file was changed.\n" + str(error))
        print("\nThe source probably changed since this script was written; "
              "send me the file named above.")
        return 1

    BACKUP.mkdir(exist_ok=True)
    for name, text in patcher.texts.items():
        shutil.copy2(SRC / name, BACKUP / name)
        (SRC / name).write_text(text, encoding="utf-8")
        print(f"patched   src/{name}")
    (SRC / "SkyRenderer.hpp").write_text(SKY_RENDERER_HPP, encoding="utf-8")
    print("created   src/SkyRenderer.hpp")
    print("\nDone. Rebuild (cmake --build build). Originals are in .atmosphere_backup/")
    return 0


if __name__ == "__main__":
    sys.exit(revert() if "--revert" in sys.argv else apply())
