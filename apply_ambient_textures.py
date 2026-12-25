#!/usr/bin/env python3
"""Minecraft particle textures for the ambient particles: bubble.png, bubble_pop_0..4.png
(bubbles pop at the surface), splash_0..3.png (water droplets) and flame.png (fire sparks)
are loaded from assets/textures/particle/. Missing files fall back to the procedural look.
Run from the project root (after apply_ambient_particles.py).
Backups: src/AmbientParticles.hpp.before_textures, src/main.cpp.before_ambient_textures"""
import os, shutil

HEADER = r'''#pragma once

// Header-only ambient particles drawn as camera-facing quads with a procedural, pixelated
// look (no textures needed): bubbles, water droplets, falling leaves, fire sparks, smoke.

#include "Math.hpp"
#include "TextureAtlas.hpp"

#include <GL/glew.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <iostream>
#include <string>
#include <vector>

enum class AmbientParticleKind : int {
    Bubble = 0, Droplet = 1, Leaf = 2, Spark = 3, Smoke = 4, Pop = 5
};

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
uniform sampler2D spriteTexture;
uniform int useSprite;
out vec4 fragmentColor;
float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
void main() {
    if (useSprite == 1) {
        vec4 texel = texture(spriteTexture, vec2(uv.x, 1.0 - uv.y));
        if (texel.a < 0.1) discard;
        fragmentColor = vec4(texel.rgb, texel.a * particleTint.a);
        return;
    }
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

    // Optional: loads Minecraft-style particle textures from a directory (bubble.png,
    // bubble_pop_0..4.png, splash_0..3.png, flame.png). Anything missing falls back to the
    // procedural look.
    void initializeTextures(const std::string& directory) {
        static const char* const names[SpriteCount] = {
            "bubble.png", "bubble_pop_0.png", "bubble_pop_1.png", "bubble_pop_2.png",
            "bubble_pop_3.png", "bubble_pop_4.png", "splash_0.png", "splash_1.png",
            "splash_2.png", "splash_3.png", "flame.png"
        };
        for (int index = 0; index < SpriteCount; ++index) {
            if (sprites[index] != 0) { glDeleteTextures(1, &sprites[index]); sprites[index] = 0; }
            LoadedImage image;
            if (!loadPngRgba(directory + "/" + names[index], image)) continue;
            sprites[index] = createTexture(image);
        }
        popAvailable = true;
        for (int frame = 0; frame < 5; ++frame) popAvailable = popAvailable && sprites[1 + frame] != 0;
    }

    void clearRenderer() {
        for (GLuint& texture : sprites) {
            if (texture != 0) glDeleteTextures(1, &texture);
            texture = 0;
        }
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
            case AmbientParticleKind::Pop:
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
        std::vector<AmbientParticle> pops;
        if (popAvailable) {
            for (const AmbientParticle& particle : particles) {
                if (particle.kind == AmbientParticleKind::Bubble && particle.age >= particle.lifetime) {
                    AmbientParticle pop = particle;
                    pop.kind = AmbientParticleKind::Pop;
                    pop.age = 0.0f;
                    pop.lifetime = 0.22f;
                    pop.size = particle.size * 1.6f;
                    pop.velocity = Vec3{0.0f, 0.0f, 0.0f};
                    pops.push_back(pop);
                }
            }
        }
        particles.erase(std::remove_if(particles.begin(), particles.end(),
            [](const AmbientParticle& particle) { return particle.age >= particle.lifetime; }),
            particles.end());
        for (const AmbientParticle& pop : pops) {
            if (particles.size() < MaximumParticles) particles.push_back(pop);
        }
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
        for (auto& bucket : buckets) bucket.clear();
        for (const AmbientParticle& particle : particles) {
            const float t = std::clamp(particle.age / particle.lifetime, 0.0f, 1.0f);
            float alpha = 1.0f;
            float size = particle.size;
            int sprite = -1;
            switch (particle.kind) {
            case AmbientParticleKind::Bubble:
                alpha = 1.0f - smooth(0.85f, 1.0f, t);
                if (!popAvailable) alpha = 1.0f - smooth(0.85f, 1.0f, t);
                else alpha = 1.0f;
                if (sprites[0] != 0) sprite = 0;
                break;
            case AmbientParticleKind::Pop:
                alpha = 1.0f;
                sprite = 1 + std::min(4, static_cast<int>(t * 5.0f));
                break;
            case AmbientParticleKind::Droplet:
                alpha = 1.0f - t * t;
                sprite = 6 + std::min(3, static_cast<int>(t * 4.0f));
                break;
            case AmbientParticleKind::Leaf:
                alpha = 1.0f - smooth(0.75f, 1.0f, t);
                break;
            case AmbientParticleKind::Spark:
                alpha = 1.0f - t;
                size *= 1.0f - 0.6f * t;
                sprite = 10;
                break;
            case AmbientParticleKind::Smoke:
                alpha = 0.55f * (1.0f - t);
                size *= 1.0f + 1.5f * t;
                break;
            }
            if (sprite >= 0 && sprites[sprite] == 0) sprite = -1;
            const bool textured = sprite >= 0;
            const float half = size * 0.5f;
            std::vector<float>& bucket = buckets[static_cast<std::size_t>(sprite + 1)];
            for (int index : triangleOrder) {
                const Vec3 position = particle.position
                    + cameraRight * (corners[index][0] * half)
                    + cameraUp * (corners[index][1] * half);
                bucket.insert(bucket.end(), {
                    position.x, position.y, position.z,
                    cornerUv[index][0], cornerUv[index][1],
                    textured ? 1.0f : particle.red, textured ? 1.0f : particle.green,
                    textured ? 1.0f : particle.blue, alpha,
                    static_cast<float>(static_cast<int>(particle.kind)), particle.seed
                });
            }
        }
        for (const auto& bucket : buckets) vertices.insert(vertices.end(), bucket.begin(), bucket.end());

        GLint previousProgram = 0;
        GLint previousVao = 0;
        GLint previousArrayBuffer = 0;
        GLint previousTexture = 0;
        GLint previousActiveTexture = 0;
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
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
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
        glUniform1i(glGetUniformLocation(program, "spriteTexture"), 0);
        GLint first = 0;
        for (std::size_t slot = 0; slot < buckets.size(); ++slot) {
            const GLsizei count = static_cast<GLsizei>(buckets[slot].size() / FloatsPerVertex);
            if (count == 0) continue;
            if (slot == 0) {
                glUniform1i(glGetUniformLocation(program, "useSprite"), 0);
            } else {
                glUniform1i(glGetUniformLocation(program, "useSprite"), 1);
                glBindTexture(GL_TEXTURE_2D, sprites[slot - 1]);
            }
            glDrawArrays(GL_TRIANGLES, first, count);
            first += count;
        }

        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActiveTexture));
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

    static constexpr int SpriteCount = 11;  // bubble, 5 pop frames, 4 splash frames, flame
    GLuint sprites[SpriteCount]{};
    bool popAvailable{false};
    std::array<std::vector<float>, SpriteCount + 1> buckets;  // [0] = procedural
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

def backup(path, suffix):
    if os.path.exists(path) and not os.path.exists(path + suffix):
        shutil.copyfile(path, path + suffix)

assert os.path.exists("src/AmbientParticles.hpp"), "run apply_ambient_particles.py first"
backup("src/AmbientParticles.hpp", ".before_textures")
with open("src/AmbientParticles.hpp", "w", encoding="utf-8") as handle:
    handle.write(HEADER)
print("wrote src/AmbientParticles.hpp")

path = "src/main.cpp"
text = open(path, encoding="utf-8").read()
if "initializeTextures" in text:
    print("main.cpp already patched")
else:
    old = ("        ambientParticles.clearRenderer();\n    }\n    BlockBreakParticles breakParticles;\n")
    new = ("        ambientParticles.clearRenderer();\n    } else {\n"
           "        ambientParticles.initializeTextures(\"assets/textures/particle\");\n    }\n"
           "    BlockBreakParticles breakParticles;\n")
    assert text.count(old) == 1, "anchor not found: run apply_ambient_particles.py first"
    backup(path, ".before_ambient_textures")
    open(path, "w", encoding="utf-8").write(text.replace(old, new, 1))
    print("patched", path)
print("OK")
