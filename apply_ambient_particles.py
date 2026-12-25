#!/usr/bin/env python3
"""Ambient particles: underwater bubbles, splashes when entering/leaving water, falling
leaves under tree canopies, sparks and smoke above fire. No textures or sounds needed;
the particles are drawn procedurally. Run from the project root.
Creates src/AmbientParticles.hpp (header-only, no CMake change) and patches src/main.cpp
(backup: src/main.cpp.before_ambient_particles)."""
import os, re, shutil

HEADER = r'''#pragma once

// Header-only ambient particles drawn as camera-facing quads with a procedural, pixelated
// look (no textures needed): bubbles, water droplets, falling leaves, fire sparks, smoke.

#include "Math.hpp"

#include <GL/glew.h>

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <iostream>
#include <vector>

enum class AmbientParticleKind : int { Bubble = 0, Droplet = 1, Leaf = 2, Spark = 3, Smoke = 4 };

struct AmbientParticle {
    Vec3 position{};
    Vec3 velocity{};
    float size{0.1f};
    float age{0.0f};
    float lifetime{1.0f};
    AmbientParticleKind kind{AmbientParticleKind::Bubble};
    float red{1.0f};
    float green{1.0f};
    float blue{1.0f};
    float seed{0.0f};
};

class AmbientParticles {
public:
    static constexpr std::size_t MaximumParticles = 512;

    bool initializeRenderer() {
        if (program != 0 && vao != 0 && vbo != 0) return true;
        constexpr const char* vertexSource = R"(#version 330 core
layout (location = 0) in vec3 position;
layout (location = 1) in vec2 textureCoordinates;
layout (location = 2) in vec4 tint;
layout (location = 3) in vec2 kindAndSeed;
uniform mat4 projection;
uniform mat4 view;
out vec2 uv;
out vec4 particleTint;
out vec2 kindSeed;
void main() {
    uv = textureCoordinates;
    particleTint = tint;
    kindSeed = kindAndSeed;
    gl_Position = projection * view * vec4(position, 1.0);
})";
        constexpr const char* fragmentSource = R"(#version 330 core
in vec2 uv;
in vec4 particleTint;
in vec2 kindSeed;
out vec4 fragmentColor;
float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
void main() {
    int kind = int(kindSeed.x + 0.5);
    float seed = kindSeed.y;
    vec4 color = particleTint;
    if (kind == 0) {
        // Bubble: 8x8 pixel ring with a small highlight.
        vec2 q = (floor(uv * 8.0) + 0.5) / 8.0 - 0.5;
        float d = length(q) * 2.0;
        float ring = step(d, 1.0) * step(0.55, d);
        float shine = step(length(q - vec2(-0.18, 0.18)), 0.12);
        float a = max(ring * 0.75, shine * 0.95);
        if (a < 0.1) discard;
        color = vec4(mix(vec3(0.55, 0.75, 1.0), vec3(1.0), shine), a * particleTint.a);
    } else if (kind == 1) {
        // Water droplet: a square pixel.
        color = vec4(particleTint.rgb * (0.88 + 0.12 * hash21(vec2(seed, 3.1))), particleTint.a);
    } else if (kind == 2) {
        // Leaf: 4x4 pixels with brightness variation.
        vec2 cell = floor(uv * 4.0);
        float shade = 0.72 + 0.45 * hash21(cell + seed * 17.0);
        color = vec4(particleTint.rgb * shade, particleTint.a);
    } else if (kind == 3) {
        // Spark: bright core, orange edge.
        vec2 q = abs(uv - 0.5) * 2.0;
        float core = 1.0 - max(q.x, q.y);
        color = vec4(mix(vec3(1.0, 0.45, 0.10), vec3(1.0, 0.92, 0.45), core), particleTint.a);
    } else {
        // Smoke: a soft pixelated blob.
        vec2 cell = floor(uv * 6.0);
        vec2 q = (cell + 0.5) / 6.0 - 0.5;
        float d = length(q) * 2.0;
        if (d > 1.0) discard;
        float shade = 0.78 + 0.22 * hash21(cell + seed * 31.0);
        color = vec4(particleTint.rgb * shade, particleTint.a * (1.0 - d * 0.5));
    }
    fragmentColor = color;
})";
        const GLuint vertexShader = compile(GL_VERTEX_SHADER, vertexSource);
        if (vertexShader == 0) return false;
        const GLuint fragmentShader = compile(GL_FRAGMENT_SHADER, fragmentSource);
        if (fragmentShader == 0) {
            glDeleteShader(vertexShader);
            return false;
        }
        program = glCreateProgram();
        glAttachShader(program, vertexShader);
        glAttachShader(program, fragmentShader);
        glLinkProgram(program);
        glDeleteShader(vertexShader);
        glDeleteShader(fragmentShader);
        GLint linked = GL_FALSE;
        glGetProgramiv(program, GL_LINK_STATUS, &linked);
        if (linked == GL_FALSE) {
            clearRenderer();
            return false;
        }
        glGenVertexArrays(1, &vao);
        glGenBuffers(1, &vbo);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        glBufferData(GL_ARRAY_BUFFER,
                     static_cast<GLsizeiptr>(MaximumParticles * VerticesPerParticle
                                             * FloatsPerVertex * sizeof(float)),
                     nullptr, GL_DYNAMIC_DRAW);
        constexpr GLsizei stride = static_cast<GLsizei>(FloatsPerVertex * sizeof(float));
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(5 * sizeof(float)));
        glEnableVertexAttribArray(2);
        glVertexAttribPointer(3, 2, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(9 * sizeof(float)));
        glEnableVertexAttribArray(3);
        glBindVertexArray(0);
        vertices.reserve(MaximumParticles * VerticesPerParticle * FloatsPerVertex);
        particles.reserve(MaximumParticles);
        return vao != 0 && vbo != 0;
    }

    void clearRenderer() {
        if (vbo != 0) glDeleteBuffers(1, &vbo);
        if (vao != 0) glDeleteVertexArrays(1, &vao);
        if (program != 0) glDeleteProgram(program);
        vbo = 0;
        vao = 0;
        program = 0;
    }

    // Uniform random number in [0, 1).
    float random01() {
        randomState ^= randomState << 13U;
        randomState ^= randomState >> 17U;
        randomState ^= randomState << 5U;
        return static_cast<float>(randomState & 0x00ffffffU) / 16777216.0f;
    }

    void spawn(AmbientParticleKind kind, Vec3 position, Vec3 velocity,
               float red, float green, float blue, float size, float lifetime) {
        if (particles.size() >= MaximumParticles) return;
        AmbientParticle particle;
        particle.kind = kind;
        particle.position = position;
        particle.velocity = velocity;
        particle.red = red;
        particle.green = green;
        particle.blue = blue;
        particle.size = size;
        particle.lifetime = lifetime;
        particle.seed = random01();
        particles.push_back(particle);
    }

    // isWater / isSolid take integer block coordinates.
    void update(float deltaTime, const std::function<bool(int, int, int)>& isWater,
                const std::function<bool(int, int, int)>& isSolid) {
        const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
        for (AmbientParticle& particle : particles) {
            particle.age += dt;
            const float phase = particle.seed * 6.28318530718f;
            switch (particle.kind) {
            case AmbientParticleKind::Bubble:
                particle.velocity.y += (1.0f - particle.velocity.y) * std::min(1.0f, dt * 2.0f);
                particle.position.x += std::sin(particle.age * 4.0f + phase) * 0.12f * dt;
                particle.position.z += std::cos(particle.age * 3.3f + phase) * 0.12f * dt;
                break;
            case AmbientParticleKind::Droplet:
                particle.velocity.y -= 9.0f * dt;
                break;
            case AmbientParticleKind::Leaf:
                particle.velocity.x = std::sin(particle.age * 1.7f + phase) * 0.45f;
                particle.velocity.z = std::cos(particle.age * 1.3f + phase * 1.7f) * 0.35f;
                particle.velocity.y = -0.55f;
                break;
            case AmbientParticleKind::Spark:
                particle.velocity.y -= 1.5f * dt;
                particle.velocity.x *= 1.0f - 1.5f * dt;
                particle.velocity.z *= 1.0f - 1.5f * dt;
                break;
            case AmbientParticleKind::Smoke:
                particle.velocity.x += std::sin(particle.age * 2.0f + phase) * 0.15f * dt;
                break;
            }
            particle.position = particle.position + particle.velocity * dt;
            const int x = static_cast<int>(std::floor(particle.position.x));
            const int y = static_cast<int>(std::floor(particle.position.y));
            const int z = static_cast<int>(std::floor(particle.position.z));
            switch (particle.kind) {
            case AmbientParticleKind::Bubble:
                if (!isWater(x, y, z)) particle.age = particle.lifetime;  // pops at the surface
                break;
            case AmbientParticleKind::Droplet:
                if (particle.age > 0.08f && (isWater(x, y, z) || isSolid(x, y, z))) {
                    particle.age = particle.lifetime;
                }
                break;
            case AmbientParticleKind::Leaf:
                if (isSolid(x, y, z) || isWater(x, y, z)) particle.age = particle.lifetime;
                break;
            default:
                break;
            }
        }
        particles.erase(std::remove_if(particles.begin(), particles.end(),
            [](const AmbientParticle& particle) { return particle.age >= particle.lifetime; }),
            particles.end());
    }

    void draw(const Mat4& projection, const Mat4& view) {
        if (particles.empty() || program == 0 || vao == 0 || vbo == 0) return;
        vertices.clear();
        const float* viewData = view.value.data();
        const Vec3 cameraRight{viewData[0], viewData[4], viewData[8]};
        const Vec3 cameraUp{viewData[1], viewData[5], viewData[9]};
        constexpr int triangleOrder[6] = {0, 1, 2, 2, 3, 0};
        constexpr float corners[4][2] = {{-1, -1}, {-1, 1}, {1, 1}, {1, -1}};
        constexpr float cornerUv[4][2] = {{0, 0}, {0, 1}, {1, 1}, {1, 0}};
        for (const AmbientParticle& particle : particles) {
            const float t = std::clamp(particle.age / particle.lifetime, 0.0f, 1.0f);
            float alpha = 1.0f;
            float size = particle.size;
            switch (particle.kind) {
            case AmbientParticleKind::Bubble:
                alpha = 1.0f - smooth(0.85f, 1.0f, t);
                break;
            case AmbientParticleKind::Droplet:
                alpha = 1.0f - t * t;
                break;
            case AmbientParticleKind::Leaf:
                alpha = 1.0f - smooth(0.75f, 1.0f, t);
                break;
            case AmbientParticleKind::Spark:
                alpha = 1.0f - t;
                size *= 1.0f - 0.6f * t;
                break;
            case AmbientParticleKind::Smoke:
                alpha = 0.55f * (1.0f - t);
                size *= 1.0f + 1.5f * t;
                break;
            }
            const float half = size * 0.5f;
            for (int index : triangleOrder) {
                const Vec3 position = particle.position
                    + cameraRight * (corners[index][0] * half)
                    + cameraUp * (corners[index][1] * half);
                vertices.insert(vertices.end(), {
                    position.x, position.y, position.z,
                    cornerUv[index][0], cornerUv[index][1],
                    particle.red, particle.green, particle.blue, alpha,
                    static_cast<float>(static_cast<int>(particle.kind)), particle.seed
                });
            }
        }

        GLint previousProgram = 0;
        GLint previousVao = 0;
        GLint previousArrayBuffer = 0;
        GLint previousBlendSourceRgb = GL_ONE;
        GLint previousBlendDestinationRgb = GL_ZERO;
        GLint previousBlendSourceAlpha = GL_ONE;
        GLint previousBlendDestinationAlpha = GL_ZERO;
        const GLboolean previousDepth = glIsEnabled(GL_DEPTH_TEST);
        const GLboolean previousBlend = glIsEnabled(GL_BLEND);
        const GLboolean previousCull = glIsEnabled(GL_CULL_FACE);
        GLboolean previousDepthMask = GL_TRUE;
        glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
        glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
        glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousArrayBuffer);
        glGetIntegerv(GL_BLEND_SRC_RGB, &previousBlendSourceRgb);
        glGetIntegerv(GL_BLEND_DST_RGB, &previousBlendDestinationRgb);
        glGetIntegerv(GL_BLEND_SRC_ALPHA, &previousBlendSourceAlpha);
        glGetIntegerv(GL_BLEND_DST_ALPHA, &previousBlendDestinationAlpha);
        glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);

        glEnable(GL_DEPTH_TEST);
        glDepthMask(GL_FALSE);
        glEnable(GL_BLEND);
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
        glDisable(GL_CULL_FACE);
        glUseProgram(program);
        glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                           projection.value.data());
        glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE,
                           view.value.data());
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        glBufferSubData(GL_ARRAY_BUFFER, 0,
                        static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                        vertices.data());
        glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(vertices.size() / FloatsPerVertex));

        glBindVertexArray(static_cast<GLuint>(previousVao));
        glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousArrayBuffer));
        glUseProgram(static_cast<GLuint>(previousProgram));
        glBlendFuncSeparate(static_cast<GLenum>(previousBlendSourceRgb),
                            static_cast<GLenum>(previousBlendDestinationRgb),
                            static_cast<GLenum>(previousBlendSourceAlpha),
                            static_cast<GLenum>(previousBlendDestinationAlpha));
        glDepthMask(previousDepthMask);
        if (previousDepth == GL_TRUE) glEnable(GL_DEPTH_TEST); else glDisable(GL_DEPTH_TEST);
        if (previousBlend == GL_TRUE) glEnable(GL_BLEND); else glDisable(GL_BLEND);
        if (previousCull == GL_TRUE) glEnable(GL_CULL_FACE); else glDisable(GL_CULL_FACE);
    }

    std::size_t particleCount() const { return particles.size(); }

private:
    static constexpr std::size_t VerticesPerParticle = 6;
    static constexpr std::size_t FloatsPerVertex = 11;  // pos 3, uv 2, rgba 4, kind+seed 2

    std::vector<AmbientParticle> particles;
    std::vector<float> vertices;
    GLuint program{0};
    GLuint vao{0};
    GLuint vbo{0};
    std::uint32_t randomState{0x2f6e2b1dU};

    static float smooth(float low, float high, float value) {
        const float t = std::clamp((value - low) / (high - low), 0.0f, 1.0f);
        return t * t * (3.0f - 2.0f * t);
    }

    static GLuint compile(GLenum type, const char* source) {
        const GLuint shader = glCreateShader(type);
        glShaderSource(shader, 1, &source, nullptr);
        glCompileShader(shader);
        GLint succeeded = GL_FALSE;
        glGetShaderiv(shader, GL_COMPILE_STATUS, &succeeded);
        if (succeeded == GL_FALSE) {
            char message[1024]{};
            glGetShaderInfoLog(shader, sizeof(message), nullptr, message);
            std::cerr << "Ambient particle shader compilation failed: " << message << '\n';
            glDeleteShader(shader);
            return 0;
        }
        return shader;
    }
};
'''

def sub(text, old, new, what):
    assert text.count(old) == 1, "anchor missing or not unique: " + what
    return text.replace(old, new, 1)

with open("src/AmbientParticles.hpp", "w", encoding="utf-8") as handle:
    handle.write(HEADER)
print("wrote src/AmbientParticles.hpp")

path = "src/main.cpp"
text = open(path, encoding="utf-8").read()
if "AMBIENT_PARTICLES" in text:
    print("main.cpp already patched")
else:
    shutil.copyfile(path, path + ".before_ambient_particles")
    text = sub(text, '#include "BlockBreakParticles.hpp"\n',
               '#include "BlockBreakParticles.hpp"\n#include "AmbientParticles.hpp"   // AMBIENT_PARTICLES\n',
               "include")
    text = sub(text, "    BlockBreakParticles breakParticles;\n",
               "    AmbientParticles ambientParticles;   // AMBIENT_PARTICLES\n"
               "    if (!ambientParticles.initializeRenderer()) {\n"
               "        std::cerr << \"Could not initialize ambient particle renderer\\n\";\n"
               "        ambientParticles.clearRenderer();\n"
               "    }\n"
               "    BlockBreakParticles breakParticles;\n", "declaration")
    text = re.sub(r"(?m)^([ \t]*)breakParticles\.clearRenderer\(\);\n",
                  lambda m: m.group(0) + m.group(1) + "ambientParticles.clearRenderer();\n", text)
    text = sub(text, "        breakParticles.update(deltaTime);\n",
r'''        breakParticles.update(deltaTime);
        // AMBIENT_PARTICLES: bubbles, splashes, falling leaves, fire sparks and smoke.
        {
            const auto blockAt = [&world](int x, int y, int z, Block& block) {
                return world.tryGetBlockAtWorld(x, y, z, block);
            };
            const auto isWaterAt = [&](int x, int y, int z) {
                Block block = Block::Air;
                return blockAt(x, y, z, block) && isWaterBlock(block);
            };
            const auto isSolidAt = [&](int x, int y, int z) {
                Block block = Block::Air;
                return blockAt(x, y, z, block) && block != Block::Air && block != Block::Fire
                    && !isWaterBlock(block) && !isPlantBlock(block);
            };
            const auto unit = [&]() { return ambientParticles.random01(); };

            static bool ambientWasInWater = false;
            static float ambientLastVelocityY = 0.0f;
            static float bubbleTimer = 0.0f;
            static float leafTimer = 0.0f;
            static float fireTimer = 0.0f;
            static float fireScanTimer = 0.0f;
            static std::vector<Vec3> nearbyFires;

            const Vec3 eye = camera.position;
            const Vec3 feet{eye.x, eye.y - 1.5f, eye.z};
            const bool nowInWater = player.inWater();

            // Splash when entering or leaving the water.
            if (nowInWater != ambientWasInWater) {
                const float impact = std::clamp(std::fabs(ambientLastVelocityY), 1.0f, 12.0f);
                const int cellX = static_cast<int>(std::floor(feet.x));
                const int cellZ = static_cast<int>(std::floor(feet.z));
                int cellY = static_cast<int>(std::floor(feet.y));
                for (int guard = 0; guard < 4 && isWaterAt(cellX, cellY + 1, cellZ); ++guard) ++cellY;
                const float surfaceY = static_cast<float>(cellY) + 14.0f / 16.0f;
                const int drops = nowInWater ? 10 + static_cast<int>(impact * 2.5f) : 8;
                for (int i = 0; i < drops; ++i) {
                    const float angle = unit() * 6.28318530718f;
                    const float spread = 0.4f + unit() * (0.5f + impact * 0.12f);
                    ambientParticles.spawn(AmbientParticleKind::Droplet,
                        Vec3{feet.x + (unit() - 0.5f) * 0.6f, surfaceY + 0.05f,
                             feet.z + (unit() - 0.5f) * 0.6f},
                        Vec3{std::cos(angle) * spread, 1.8f + unit() * (1.0f + impact * 0.25f),
                             std::sin(angle) * spread},
                        0.72f, 0.86f, 1.0f, 0.05f + unit() * 0.04f, 0.5f + unit() * 0.35f);
                }
                if (nowInWater) {
                    for (int i = 0; i < 6; ++i) {
                        ambientParticles.spawn(AmbientParticleKind::Bubble,
                            Vec3{feet.x + (unit() - 0.5f) * 0.7f, surfaceY - 0.2f - unit() * 0.6f,
                                 feet.z + (unit() - 0.5f) * 0.7f},
                            Vec3{0.0f, 0.6f, 0.0f}, 1.0f, 1.0f, 1.0f,
                            0.07f + unit() * 0.06f, 1.5f + unit() * 1.5f);
                    }
                }
            }
            ambientWasInWater = nowInWater;
            ambientLastVelocityY = player.velocity().y;

            // Bubbles rise from the face while the head is under water.
            if (player.headUnderwater()) {
                bubbleTimer -= deltaTime;
                if (bubbleTimer <= 0.0f) {
                    bubbleTimer = 0.25f + unit() * 0.5f;
                    const Vec3 forward = camera.forward();
                    const int count = 1 + static_cast<int>(unit() * 2.5f);
                    for (int i = 0; i < count; ++i) {
                        ambientParticles.spawn(AmbientParticleKind::Bubble,
                            Vec3{eye.x + forward.x * 0.4f + (unit() - 0.5f) * 0.25f,
                                 eye.y - 0.15f + (unit() - 0.5f) * 0.15f,
                                 eye.z + forward.z * 0.4f + (unit() - 0.5f) * 0.25f},
                            Vec3{0.0f, 0.8f + unit() * 0.4f, 0.0f}, 1.0f, 1.0f, 1.0f,
                            0.06f + unit() * 0.08f, 2.5f + unit() * 2.5f);
                    }
                }
            } else {
                // Falling leaves under tree canopies near the player.
                leafTimer -= deltaTime;
                if (leafTimer <= 0.0f) {
                    leafTimer = 0.18f;
                    const int cellX = static_cast<int>(std::floor(eye.x + (unit() - 0.5f) * 24.0f));
                    const int cellZ = static_cast<int>(std::floor(eye.z + (unit() - 0.5f) * 24.0f));
                    const int topY = static_cast<int>(std::floor(eye.y)) + 14;
                    const int bottomY = static_cast<int>(std::floor(eye.y)) - 8;
                    for (int y = topY; y >= bottomY; --y) {
                        Block block = Block::Air;
                        Block below = Block::Air;
                        if (!blockAt(cellX, y, cellZ, block) || !isLeavesBlock(block)) continue;
                        if (!blockAt(cellX, y - 1, cellZ, below) || below != Block::Air) break;
                        const bool cherry = block == Block::CherryLeaves;
                        if (unit() > (cherry ? 0.9f : 0.5f)) break;
                        float red = 0.36f, green = 0.56f, blue = 0.18f;   // oak
                        if (block == Block::BirchLeaves) { red = 0.50f; green = 0.65f; blue = 0.30f; }
                        else if (block == Block::SpruceLeaves) { red = 0.25f; green = 0.42f; blue = 0.26f; }
                        else if (block == Block::JungleLeaves) { red = 0.20f; green = 0.60f; blue = 0.10f; }
                        else if (block == Block::AcaciaLeaves) { red = 0.50f; green = 0.60f; blue = 0.20f; }
                        else if (cherry) { red = 1.00f; green = 0.72f; blue = 0.82f; }
                        ambientParticles.spawn(AmbientParticleKind::Leaf,
                            Vec3{static_cast<float>(cellX) + unit(), static_cast<float>(y) - 0.05f,
                                 static_cast<float>(cellZ) + unit()},
                            Vec3{0.0f, -0.55f, 0.0f}, red, green, blue,
                            0.10f + unit() * 0.05f, 6.0f + unit() * 3.0f);
                        break;
                    }
                }
            }

            // Fire: rescan the surroundings twice a second, spawn from the stored cells.
            fireScanTimer -= deltaTime;
            if (fireScanTimer <= 0.0f) {
                fireScanTimer = 0.5f;
                nearbyFires.clear();
                const int baseX = static_cast<int>(std::floor(eye.x));
                const int baseY = static_cast<int>(std::floor(eye.y));
                const int baseZ = static_cast<int>(std::floor(eye.z));
                for (int dz = -6; dz <= 6 && nearbyFires.size() < 12; ++dz) {
                    for (int dx = -6; dx <= 6 && nearbyFires.size() < 12; ++dx) {
                        for (int dy = -4; dy <= 4 && nearbyFires.size() < 12; ++dy) {
                            Block block = Block::Air;
                            if (blockAt(baseX + dx, baseY + dy, baseZ + dz, block)
                                && block == Block::Fire) {
                                nearbyFires.push_back(Vec3{static_cast<float>(baseX + dx),
                                    static_cast<float>(baseY + dy), static_cast<float>(baseZ + dz)});
                            }
                        }
                    }
                }
            }
            fireTimer -= deltaTime;
            if (fireTimer <= 0.0f) {
                fireTimer = 0.12f;
                for (const Vec3& fire : nearbyFires) {
                    if (unit() < 0.5f) {
                        ambientParticles.spawn(AmbientParticleKind::Spark,
                            Vec3{fire.x + 0.2f + unit() * 0.6f, fire.y + 0.3f + unit() * 0.4f,
                                 fire.z + 0.2f + unit() * 0.6f},
                            Vec3{(unit() - 0.5f) * 0.5f, 0.7f + unit() * 0.9f, (unit() - 0.5f) * 0.5f},
                            1.0f, 0.6f, 0.2f, 0.05f + unit() * 0.03f, 0.5f + unit() * 0.6f);
                    }
                    if (unit() < 0.25f) {
                        ambientParticles.spawn(AmbientParticleKind::Smoke,
                            Vec3{fire.x + 0.3f + unit() * 0.4f, fire.y + 0.8f,
                                 fire.z + 0.3f + unit() * 0.4f},
                            Vec3{(unit() - 0.5f) * 0.1f, 0.5f + unit() * 0.4f, (unit() - 0.5f) * 0.1f},
                            0.30f, 0.30f, 0.30f, 0.14f + unit() * 0.08f, 1.2f + unit() * 0.8f);
                    }
                }
            }
            ambientParticles.update(deltaTime, isWaterAt, isSolidAt);
        }
''', "update hook")
    text = sub(text, "            breakParticles.draw(projection, view, textureAtlas);\n",
               "            breakParticles.draw(projection, view, textureAtlas);\n"
               "            ambientParticles.draw(projection, view);   // AMBIENT_PARTICLES\n", "draw hook")
    open(path, "w", encoding="utf-8").write(text)
    print("patched", path)
print("OK: ambient particles installed")
