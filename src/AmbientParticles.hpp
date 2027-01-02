#pragma once

// Header-only ambient particles drawn as camera-facing quads with a procedural, pixelated
// look (no textures needed): bubbles, water droplets, falling leaves, fire sparks, smoke,
// snowflakes, and swamp fireflies.

#include "Math.hpp"
#include "ParticleResources.hpp"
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
#include <unordered_map>
#include <utility>
#include <vector>

enum class AmbientParticleKind : int {
    Bubble = 0,
    Droplet = 1,
    Leaf = 2,
    Spark = 3,
    Smoke = 4,
    Pop = 5,
    Snow = 6, // SNOWFALL
    Firefly = 7,
    Heart = 8, // BREEDING
    Explosion = 9,
    ExplosionFlash = 10,
    BigSmoke = 11, // EXPLOSION_FX
    Petal = 12,    // LEAF_FX: cherry petals
    Crit = 13,     // CRIT_FX: critical hit stars
    Poof = 14,     // MOB_POOF: mob death cloud
    Effect = 15,
    Spell = 16, // POTION_FX: effect swirls, instant-effect burst
    Drip = 17,
    DripLand = 18, // DRIP_FX: dripstone drops
    Damage = 19,   // DAMAGE_FX: broken hearts when the player hits
    Sweep = 20,    // SWEEP_FX: sword sweep arc
    Portal = 21,   // REDSTONE_ENDERMAN_PARTICLES: purple glitter
    Rain = 22,     // RAIN_WEATHER
    Dust = 23,     // typed, colorized dust particles
    Described = 24 // JSON-backed, age-animated particle sprite set
};

struct AmbientParticle {
    Vec3 position{};
    Vec3 previousPosition{};
    Vec3 velocity{};
    float size{0.1f};
    float age{0.0f};
    float lifetime{1.0f};
    AmbientParticleKind kind{AmbientParticleKind::Bubble};
    std::string descriptionName;
    float red{1.0f};
    float green{1.0f};
    float blue{1.0f};
    float seed{0.0f};
    float gravityAcceleration{0.0f};
    float drag{0.0f};
    float terminalSpeed{0.0f};
    float restitution{0.0f};
    float floorFriction{0.7f};
    bool collideWithWorld{false};
    bool reverseFrameOrder{false};
    bool useAnimationFrames{true};
};

class AmbientParticles {
  public:
    static constexpr std::size_t MaximumParticles = 16384;
    static constexpr std::size_t ReservoirStart = 12288;

    bool initializeRenderer() {
        if (program != 0 && vao != 0 && vbo != 0)
            return true;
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
        fragmentColor = vec4(texel.rgb * particleTint.rgb, texel.a * particleTint.a);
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
    } else if (kind == 6) {
        // SNOWFALL: a white flake (used when generic_*.png are missing).
        color = vec4(1.0, 1.0, 1.0, particleTint.a);
    } else if (kind == 22) {
        // RAIN_WEATHER: narrow, translucent blue-grey streak.
        float edge = 1.0 - smoothstep(0.18, 0.5, abs(uv.x - 0.5) * 2.0);
        color = vec4(particleTint.rgb, particleTint.a * edge * 0.62);
    } else if (kind == 7) {
        vec2 q = abs(uv - 0.5) * 2.0;
        float distanceFromCenter = length(q);
        float halo = (1.0 - smoothstep(0.08, 0.95, distanceFromCenter)) * 0.30;
        float core = 1.0 - step(0.24, max(q.x, q.y));
        float crossGlow = max(step(q.x, 0.09) * step(q.y, 0.46),
                              step(q.y, 0.09) * step(q.x, 0.46)) * 0.45;
        float alpha = max(halo, max(core, crossGlow)) * particleTint.a;
        if (alpha < 0.025) discard;
        vec3 glow = mix(particleTint.rgb * 0.55, vec3(1.0, 1.0, 0.72),
                        max(core, crossGlow));
        color = vec4(glow, alpha);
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
        if (vertexShader == 0)
            return false;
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
                     static_cast<GLsizeiptr>(MaximumParticles * VerticesPerParticle *
                                             FloatsPerVertex * sizeof(float)),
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
        pendingParticles.reserve(MaximumParticles);
        return vao != 0 && vbo != 0;
    }

    // Optional: loads Minecraft-style particle textures from a directory (bubble.png,
    // bubble_pop_0..4.png, splash_0..3.png, flame.png). Anything missing falls back to the
    // procedural look.
    void initializeTextures(const std::string& directory) {
        particleResources.reload(directory + "/descriptions", directory);
        // reload() releases the previous OpenGL handles; clear aliases before assigning new ones.
        std::fill(std::begin(sprites), std::end(sprites), 0U);
        static const char* const defaultNames[SpriteCount] = {
            "bubble.png", "bubble_pop_0.png", "bubble_pop_1.png", "bubble_pop_2.png",
            "bubble_pop_3.png", "bubble_pop_4.png", "splash_0.png", "splash_1.png", "splash_2.png",
            "splash_3.png", "flame.png", "generic_0.png", "generic_1.png", "generic_2.png",
            "generic_3.png", // SNOWFALL
            "generic_4.png", "generic_5.png", "generic_6.png", "generic_7.png",
            "heart.png", // BREEDING
            // EXPLOSION_FX: explosion_0..15, flash, big_smoke_0..11
            "explosion_0.png", "explosion_1.png", "explosion_2.png", "explosion_3.png",
            "explosion_4.png", "explosion_5.png", "explosion_6.png", "explosion_7.png",
            "explosion_8.png", "explosion_9.png", "explosion_10.png", "explosion_11.png",
            "explosion_12.png", "explosion_13.png", "explosion_14.png", "explosion_15.png",
            "flash.png", "big_smoke_0.png", "big_smoke_1.png", "big_smoke_2.png", "big_smoke_3.png",
            "big_smoke_4.png", "big_smoke_5.png", "big_smoke_6.png", "big_smoke_7.png",
            "big_smoke_8.png", "big_smoke_9.png", "big_smoke_10.png", "big_smoke_11.png",
            // LEAF_FX: leaf_0..11, cherry_0..11
            "leaf_0.png", "leaf_1.png", "leaf_2.png", "leaf_3.png", "leaf_4.png", "leaf_5.png",
            "leaf_6.png", "leaf_7.png", "leaf_8.png", "leaf_9.png", "leaf_10.png", "leaf_11.png",
            "cherry_0.png", "cherry_1.png", "cherry_2.png", "cherry_3.png", "cherry_4.png",
            "cherry_5.png", "cherry_6.png", "cherry_7.png", "cherry_8.png", "cherry_9.png",
            "cherry_10.png", "cherry_11.png",
            "critical_hit.png", // CRIT_FX
            // POTION_FX: effect_0..7, spell_0..7
            "effect_0.png", "effect_1.png", "effect_2.png", "effect_3.png", "effect_4.png",
            "effect_5.png", "effect_6.png", "effect_7.png", "spell_0.png", "spell_1.png",
            "spell_2.png", "spell_3.png", "spell_4.png", "spell_5.png", "spell_6.png",
            "spell_7.png",
            // DRIP_FX / DAMAGE_FX: drip_hang, drip_fall, drip_land, damage
            "drip_hang.png", "drip_fall.png", "drip_land.png", "damage.png",
            // SWEEP_FX: sweep_0..7
            "sweep_0.png", "sweep_1.png", "sweep_2.png", "sweep_3.png", "sweep_4.png",
            "sweep_5.png", "sweep_6.png", "sweep_7.png",
            // REDSTONE_ENDERMAN_PARTICLES: glitter_0..7
            "glitter_0.png", "glitter_1.png", "glitter_2.png", "glitter_3.png", "glitter_4.png",
            "glitter_5.png", "glitter_6.png", "glitter_7.png", "firefly.png"};
        std::vector<std::string> names;
        names.reserve(SpriteCount);
        for (const char* name : defaultNames)
            names.emplace_back(name);
        ParticleDescription description;
        if (ParticleDescription::load(directory + "/particles.json", description)) {
            std::fill(names.begin(), names.end(), std::string{});
            const std::size_t count = std::min(names.size(), description.textures.size());
            std::copy_n(description.textures.begin(), count, names.begin());
        }
        const auto applyDescription = [&](const char* fileName, std::size_t first,
                                          std::size_t capacity) {
            std::string descriptionName = fileName;
            const std::size_t extension = descriptionName.rfind(".json");
            if (extension != std::string::npos)
                descriptionName.erase(extension);
            const std::vector<GLuint>* frameSet = particleResources.frames(descriptionName);
            if (frameSet == nullptr)
                return;
            const std::size_t count = std::min(capacity, frameSet->size());
            for (std::size_t frame = 0; frame < count && first + frame < names.size(); ++frame) {
                sprites[first + frame] = (*frameSet)[frame];
            }
        };
        applyDescription("bubble.json", 0, 1);
        applyDescription("bubble_pop.json", 1, 5);
        applyDescription("splash.json", 6, 4);
        applyDescription("flame.json", 10, 1);
        applyDescription("dust.json", 11, 8);
        applyDescription("smoke.json", 11, 8);
        applyDescription("poof.json", 11, 8);
        applyDescription("heart.json", 19, 1);
        applyDescription("explosion.json", 20, 16);
        applyDescription("flash.json", 36, 1);
        applyDescription("large_smoke.json", 37, 8);
        applyDescription("tinted_leaves.json", 49, 12);
        applyDescription("cherry_leaves.json", 61, 12);
        applyDescription("crit.json", 73, 1);
        applyDescription("effect.json", 74, 8);
        applyDescription("entity_effect.json", 82, 8);
        applyDescription("dripping_water.json", 90, 1);
        applyDescription("falling_water.json", 91, 1);
        applyDescription("landing_lava.json", 92, 1);
        applyDescription("damage_indicator.json", 93, 1);
        applyDescription("sweep_attack.json", 94, 8);
        applyDescription("portal.json", 102, 8);
        applyDescription("rain.json", 6, 4);
        applyDescription("firefly.json", 110, 1);
        for (int index = 0; index < SpriteCount; ++index) {
            if (sprites[index] != 0)
                continue;
            if (names[static_cast<std::size_t>(index)].empty())
                continue;
            sprites[index] =
                particleResources.texture(names[static_cast<std::size_t>(index)], directory);
        }
        popAvailable = true;
        for (int frame = 0; frame < 5; ++frame)
            popAvailable = popAvailable && sprites[1 + frame] != 0;
    }

    void clearRenderer() {
        particleResources.clear();
        std::fill(std::begin(sprites), std::end(sprites), 0U);
        if (vbo != 0)
            glDeleteBuffers(1, &vbo);
        if (vao != 0)
            glDeleteVertexArrays(1, &vao);
        if (program != 0)
            glDeleteProgram(program);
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

    using SpawnHandler = std::function<bool(AmbientParticleKind, Vec3, Vec3, float, float, float,
                                            float, float, float)>;
    void setSpawnHandler(SpawnHandler handler) {
        spawnHandler = std::move(handler);
    }

    bool hasDescription(const std::string& name) const {
        const std::vector<GLuint>* frames = particleResources.frames(name);
        return frames != nullptr && !frames->empty();
    }

    void clearParticles() {
        particles.clear();
        pendingParticles.clear();
    }

    std::size_t count(AmbientParticleKind kind) const {
        return static_cast<std::size_t>(std::count_if(
            particles.begin(), particles.end(),
            [kind](const AmbientParticle& particle) { return particle.kind == kind; }));
    }

    void spawn(AmbientParticleKind kind, Vec3 position, Vec3 velocity, float red, float green,
               float blue, float size, float lifetime,
               float startAge = 0.0f) { // EXPLOSION_FX: negative = delayed start
        if (spawnHandler) {
            spawnHandler(kind, position, velocity, red, green, blue, size, lifetime, startAge);
            return;
        }
        AmbientParticle particle;
        particle.kind = kind;
        particle.position = position;
        particle.previousPosition = position;
        particle.velocity = velocity;
        particle.red = red;
        particle.green = green;
        particle.blue = blue;
        particle.size = size;
        particle.lifetime = lifetime;
        particle.age = startAge;
        particle.seed = random01();
        queueParticle(particle);
    }

    bool queueParticle(const AmbientParticle& particle) {
        AmbientParticle queued = particle;
        queued.previousPosition = queued.position;
        const std::size_t currentSize = particles.size() + pendingParticles.size();
        if (currentSize >= MaximumParticles)
            return false;
        if (currentSize >= ReservoirStart) {
            const float freeSpace = static_cast<float>(MaximumParticles - currentSize) /
                                    static_cast<float>(MaximumParticles - ReservoirStart);
            if (random01() >= freeSpace * freeSpace)
                return false;
        }
        // New particles enter the simulation after the current tick, like Minecraft's engine.
        pendingParticles.push_back(std::move(queued));
        return true;
    }

    // EXPLOSION_FX: a Minecraft-style blast (creeper / TNT): big explosion frames that start
    // one after another, a quick flash, dark smoke puffs and flying sparks.
    void spawnExplosion(Vec3 center, float power = 3.0f) {
        const float spread = std::max(0.5f, power * 0.45f);
        const float scale = std::max(0.4f, power / 3.0f);
        const auto around = [this](float radius) {
            return Vec3{(random01() - 0.5f) * 2.0f * radius, (random01() - 0.5f) * 2.0f * radius,
                        (random01() - 0.5f) * 2.0f * radius};
        };
        const Vec3 still{0.0f, 0.0f, 0.0f};
        spawn(AmbientParticleKind::ExplosionFlash, center, still, 1.0f, 1.0f, 1.0f, 3.2f * scale,
              0.16f);
        const int blasts = 5 + static_cast<int>(power);
        for (int i = 0; i < blasts; ++i) {
            spawn(AmbientParticleKind::Explosion, center + around(spread), still, 1.0f, 1.0f, 1.0f,
                  (2.4f + random01() * 1.6f) * scale, 0.45f + random01() * 0.15f,
                  -random01() * 0.25f);
        }
        const int puffs = 8 + static_cast<int>(power * 2.0f);
        for (int i = 0; i < puffs; ++i) {
            spawn(AmbientParticleKind::BigSmoke, center + around(spread),
                  Vec3{(random01() - 0.5f) * 0.8f, 0.4f + random01() * 0.8f,
                       (random01() - 0.5f) * 0.8f},
                  0.55f, 0.55f, 0.55f, (0.9f + random01() * 0.9f) * scale, 1.0f + random01() * 0.8f,
                  -random01() * 0.2f);
        }
        const int sparks = 6 + static_cast<int>(power * 1.5f);
        for (int i = 0; i < sparks; ++i) {
            const float angle = random01() * 6.28318530718f;
            const float speed = 2.0f + random01() * 3.0f;
            spawn(AmbientParticleKind::Spark, center + around(spread * 0.4f),
                  Vec3{std::cos(angle) * speed, 1.5f + random01() * 3.0f, std::sin(angle) * speed},
                  1.0f, 0.6f, 0.2f, 0.08f + random01() * 0.05f, 0.5f + random01() * 0.5f);
        }
    }

    // CRIT_FX: critical-hit stars bursting out of `center` (the middle of the hit mob).
    void spawnCriticalHit(Vec3 center, float radius = 0.4f) {
        for (int i = 0; i < 14; ++i) {
            const Vec3 direction =
                normalize(Vec3{(random01() - 0.5f) * 2.0f, (random01() - 0.3f) * 2.0f,
                               (random01() - 0.5f) * 2.0f});
            const float speed = 1.5f + random01() * 2.0f;
            spawn(AmbientParticleKind::Crit, center + direction * (radius * random01()),
                  direction * speed, 1.0f, 1.0f, 1.0f, 0.18f + random01() * 0.12f,
                  0.35f + random01() * 0.25f);
        }
    }

    // MOB_POOF_V2: the white cloud of a dying mob; bigger mobs get a few more puffs.
    void spawnMobDeathPoof(Vec3 feet, float width, float height) {
        const int count = 20; // MC_PARTICLES
        for (int i = 0; i < count; ++i) {
            const float grey = 0.7f + random01() * 0.3f;
            spawn(AmbientParticleKind::Poof,
                  Vec3{feet.x + (random01() - 0.5f) * width, feet.y + random01() * height,
                       feet.z + (random01() - 0.5f) * width},
                  Vec3{(random01() - 0.5f) * 0.5f, 0.2f + random01() * 0.6f,
                       (random01() - 0.5f) * 0.5f},
                  grey, grey, grey, 0.24f + random01() * 0.16f, 0.40f + random01() * 0.20f);
        }
    }

    // POTION_FX: one swirl of an active potion effect, somewhere in the player's body box
    // (`feet` is the player's feet). Skipped when it would appear within `avoidRadius` of
    // `avoid` (the camera in first person), so nothing blocks the view.
    void spawnPotionSwirl(Vec3 feet, Vec3 avoid, float avoidRadius, float red, float green,
                          float blue) {
        const Vec3 at{feet.x + (random01() - 0.5f) * 0.9f, feet.y + 0.1f + random01() * 1.7f,
                      feet.z + (random01() - 0.5f) * 0.9f};
        const Vec3 away = at - avoid;
        if (dot(away, away) < avoidRadius * avoidRadius)
            return;
        spawn(AmbientParticleKind::Effect, at,
              Vec3{(random01() - 0.5f) * 0.1f, 0.05f + random01() * 0.15f,
                   (random01() - 0.5f) * 0.1f},
              red, green, blue, 0.22f + random01() * 0.10f, 0.6f + random01() * 1.2f);
    }

    // POTION_FX: a short burst of "spell" sprites flying outward around the player.
    void spawnPotionBurst(Vec3 feet, float red, float green, float blue) {
        for (int i = 0; i < 14; ++i) {
            const float angle = random01() * 6.28318530718f;
            const float outward = 0.6f + random01() * 0.6f;
            spawn(AmbientParticleKind::Spell,
                  Vec3{feet.x + std::cos(angle) * 0.6f, feet.y + 0.2f + random01() * 1.4f,
                       feet.z + std::sin(angle) * 0.6f},
                  Vec3{std::cos(angle) * outward, 0.2f + random01() * 0.5f,
                       std::sin(angle) * outward},
                  red, green, blue, 0.20f + random01() * 0.10f, 0.5f + random01() * 0.4f);
        }
    }

    // DAMAGE_FX: broken hearts floating out of a hit mob (vanilla: one per 2 damage dealt).
    void spawnDamageHearts(Vec3 center, int count) {
        count = std::clamp(count, 0, 10);
        for (int i = 0; i < count; ++i) {
            spawn(AmbientParticleKind::Damage,
                  center + Vec3{(random01() - 0.5f) * 0.3f, (random01() - 0.5f) * 0.3f,
                                (random01() - 0.5f) * 0.3f},
                  Vec3{(random01() - 0.5f) * 1.2f, 0.4f + random01() * 0.8f,
                       (random01() - 0.5f) * 1.2f},
                  1.0f, 1.0f, 1.0f, 0.20f + random01() * 0.06f, 0.7f + random01() * 0.3f);
        }
    }

    // SWEEP_FX: the white arc of a sword sweep (2 blocks wide, 8 frames in 0.2 s).
    void spawnSweep(Vec3 at) {
        const float grey = 0.4f + random01() * 0.6f; // vanilla tints it with a random grey
        spawn(AmbientParticleKind::Sweep, at, Vec3{0.0f, 0.0f, 0.0f}, grey, grey, grey, 2.0f, 0.2f);
    }

    // REDSTONE_ENDERMAN_PARTICLES: small, drifting portal motes around the body.
    void spawnEndermanPortal(Vec3 feet, int count = 2) {
        for (int i = 0; i < count; ++i) {
            const float brightness = 0.65f + random01() * 0.35f;
            spawn(AmbientParticleKind::Portal,
                  Vec3{feet.x + (random01() - 0.5f) * 0.9f, feet.y + random01() * 2.9f,
                       feet.z + (random01() - 0.5f) * 0.9f},
                  Vec3{(random01() - 0.5f) * 0.35f, 0.08f + random01() * 0.35f,
                       (random01() - 0.5f) * 0.35f},
                  brightness * 0.58f, brightness * 0.16f, brightness * 0.78f,
                  0.11f + random01() * 0.07f, 0.65f + random01() * 0.65f);
        }
    }

    // isWater / isSolid take integer block coordinates.
    void update(float deltaTime, const std::function<bool(int, int, int)>& isWater,
                const std::function<bool(int, int, int)>& isSolid,
                const std::function<bool(Vec3, float)>& collides) {
        const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
        std::vector<AmbientParticle> landings; // DRIP_FX: splashes of drops that landed
        for (AmbientParticle& particle : particles) {
            particle.previousPosition = particle.position;
            particle.age += dt;
            if (particle.age < 0.0f)
                continue; // EXPLOSION_FX: delayed start
            const float phase = particle.seed * 6.28318530718f;
            switch (particle.kind) {
            case AmbientParticleKind::Bubble:
                particle.velocity.y += (1.0f - particle.velocity.y) * std::min(1.0f, dt * 2.0f);
                particle.velocity = particle.velocity * std::exp(-0.08f * dt);
                particle.position.x += std::sin(particle.age * 4.0f + phase) * 0.12f * dt;
                particle.position.z += std::cos(particle.age * 3.3f + phase) * 0.12f * dt;
                break;
            case AmbientParticleKind::Droplet:
                particle.velocity.y -= 9.0f * dt;
                particle.velocity = particle.velocity * std::exp(-0.12f * dt);
                break;
            case AmbientParticleKind::Leaf:
                particle.velocity.x = std::sin(particle.age * 1.7f + phase) * 0.45f;
                particle.velocity.z = std::cos(particle.age * 1.3f + phase * 1.7f) * 0.35f;
                particle.velocity.y = std::max(-1.6f, particle.velocity.y - 1.4f * dt);
                break;
            case AmbientParticleKind::Petal: // LEAF_FX: slower and floatier
                particle.velocity.x = std::sin(particle.age * 1.3f + phase) * 0.55f;
                particle.velocity.z = std::cos(particle.age * 1.0f + phase * 1.7f) * 0.45f;
                particle.velocity.y = std::max(-1.2f, particle.velocity.y - 0.9f * dt);
                break;
            case AmbientParticleKind::Crit: // CRIT_FX: bursts out, slows down fast
                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 3.0f * dt));
                break;
            case AmbientParticleKind::Poof: // MOB_POOF: drifts up and slows down
                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 2.0f * dt));
                break;
            case AmbientParticleKind::Effect: // POTION_FX: slow floating swirls
            case AmbientParticleKind::Spell:
                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 1.5f * dt));
                break;
            case AmbientParticleKind::Drip: // DRIP_FX: hangs at the tip, then falls
                if (particle.age >= DripHangSeconds)
                    particle.velocity.y -= 9.0f * dt;
                break;
            case AmbientParticleKind::DripLand:
                break;
            case AmbientParticleKind::Damage: // DAMAGE_FX: flies out and stops
                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 2.5f * dt));
                particle.velocity.y -= 2.0f * dt;
                break;
            case AmbientParticleKind::Sweep: // SWEEP_FX: stays where it appeared
                break;
            case AmbientParticleKind::Portal: // REDSTONE_ENDERMAN_PARTICLES: slow, rising drift
                particle.velocity.x *= 1.0f - std::min(1.0f, 0.8f * dt);
                particle.velocity.z *= 1.0f - std::min(1.0f, 0.8f * dt);
                particle.velocity.y += (0.12f - particle.velocity.y) * std::min(1.0f, 0.7f * dt);
                particle.velocity.x += std::sin(particle.age * 2.0f + phase) * 0.025f * dt;
                particle.velocity.z += std::cos(particle.age * 1.7f + phase) * 0.025f * dt;
                break;
            case AmbientParticleKind::Spark:
                particle.velocity.y -= 1.5f * dt;
                particle.velocity.x *= 1.0f - 1.5f * dt;
                particle.velocity.z *= 1.0f - 1.5f * dt;
                break;
            case AmbientParticleKind::Smoke:
                particle.velocity.x += std::sin(particle.age * 2.0f + phase) * 0.15f * dt;
                particle.velocity.y += 0.22f * dt;
                particle.velocity = particle.velocity * std::exp(-0.12f * dt);
                break;
            case AmbientParticleKind::Snow: // SNOWFALL: slow fall with a gentle sway
                particle.velocity.x = std::sin(particle.age * 1.1f + phase) * 0.35f;
                particle.velocity.z = std::cos(particle.age * 0.9f + phase * 1.7f) * 0.30f;
                particle.velocity.y = -(1.1f + particle.seed * 0.7f);
                break;
            case AmbientParticleKind::Rain: // RAIN_WEATHER
                particle.velocity.y = std::max(-18.0f, particle.velocity.y - 20.0f * dt);
                particle.velocity.x += (0.35f + std::sin(phase) * 0.12f - particle.velocity.x) *
                                       std::min(1.0f, dt * 2.0f);
                break;
            case AmbientParticleKind::Firefly:
                particle.velocity.x = std::sin(particle.age * 1.8f + phase) * 0.22f;
                particle.velocity.y = std::sin(particle.age * 2.6f + phase * 1.3f) * 0.16f;
                particle.velocity.z = std::cos(particle.age * 1.5f + phase) * 0.22f;
                break;
            case AmbientParticleKind::Pop:
                break;
            case AmbientParticleKind::Heart:
                particle.velocity.x = std::sin(particle.age * 3.0f + phase) * 0.2f;
                particle.velocity.y = std::max(-0.2f, particle.velocity.y - 0.45f * dt);
                break;
            case AmbientParticleKind::Explosion: // EXPLOSION_FX
            case AmbientParticleKind::ExplosionFlash:
                break;
            case AmbientParticleKind::BigSmoke:
                particle.velocity.x += std::sin(particle.age * 2.0f + phase) * 0.2f * dt;
                particle.velocity.y += 0.32f * dt;
                particle.velocity.y *= 1.0f - 0.6f * dt;
                break;
            case AmbientParticleKind::Dust:
                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 2.0f * dt));
                break;
            case AmbientParticleKind::Described:
                if (particle.age >= 0.35f && particle.descriptionName == "dripping_water")
                    particle.descriptionName = "falling_water";
                else if (particle.age >= 0.35f && particle.descriptionName == "dripping_lava")
                    particle.descriptionName = "falling_lava";
                if (particle.descriptionName == "crit" ||
                    particle.descriptionName == "enchanted_hit") { // CRIT_FADE
                    particle.green *= std::exp(-0.816f * dt); // x0.96 per tick
                    particle.blue *= std::exp(-2.107f * dt);  // x0.90 per tick
                }
                particle.velocity.y -= particle.gravityAcceleration * dt;
                particle.velocity = particle.velocity * std::exp(-particle.drag * dt);
                if (particle.terminalSpeed > 0.0f)
                    particle.velocity.y = std::max(-particle.terminalSpeed, particle.velocity.y);
                break;
            }
            if (particle.kind == AmbientParticleKind::DripLand)
                particle.size *= std::exp(-0.4f * dt);
            particle.position = particle.position + particle.velocity * dt;
            const int x = static_cast<int>(std::floor(particle.position.x));
            const int y = static_cast<int>(std::floor(particle.position.y));
            const int z = static_cast<int>(std::floor(particle.position.z));
            switch (particle.kind) {
            case AmbientParticleKind::Bubble:
                if (!isWater(x, y, z))
                    particle.age = particle.lifetime;
                break;
            case AmbientParticleKind::Droplet:
                if (particle.age > 0.08f &&
                    (isWater(x, y, z) || isSolid(x, y, z) ||
                     (collides(particle.position, particle.size * 0.5f) &&
                      !collides(particle.previousPosition, particle.size * 0.5f)))) {
                    particle.age = particle.lifetime;
                }
                break;
            case AmbientParticleKind::Snow: // SNOWFALL
            case AmbientParticleKind::Rain: // RAIN_WEATHER
                if (isSolid(x, y, z) || isWater(x, y, z))
                    particle.age = particle.lifetime;
                break;
            case AmbientParticleKind::Leaf:
            case AmbientParticleKind::Petal: // LEAF_FX
                if (isSolid(x, y, z) || isWater(x, y, z) ||
                    (collides(particle.position, particle.size * 0.5f) &&
                     !collides(particle.previousPosition, particle.size * 0.5f)))
                    particle.age = particle.lifetime;
                break;
            case AmbientParticleKind::Drip: // DRIP_FX: a drop that hits something splashes
                // velocity.y < -2.6 means it has left the cell of the stalactite tip.
                if (particle.velocity.y < -2.6f && (isWater(x, y, z) || isSolid(x, y, z))) {
                    AmbientParticle land = particle;
                    land.kind = AmbientParticleKind::DripLand;
                    land.position.y = static_cast<float>(y) + (isSolid(x, y, z) ? 1.02f : 0.875f);
                    land.previousPosition = land.position;
                    land.velocity = Vec3{0.0f, 0.0f, 0.0f};
                    land.age = 0.0f;
                    land.lifetime = 0.3f;
                    land.size = particle.size * 1.2f;
                    landings.push_back(land);
                    particle.age = particle.lifetime;
                }
                break;
            case AmbientParticleKind::Firefly:
                if (isSolid(x, y, z) || isWater(x, y, z) ||
                    (collides(particle.position, particle.size * 0.5f) &&
                     !collides(particle.previousPosition, particle.size * 0.5f))) {
                    particle.age = particle.lifetime;
                }
                break;
            case AmbientParticleKind::Heart:
            case AmbientParticleKind::Portal:
            case AmbientParticleKind::Crit:
            case AmbientParticleKind::Poof:
            case AmbientParticleKind::Effect:
            case AmbientParticleKind::Spell:
            case AmbientParticleKind::Damage:
            case AmbientParticleKind::Sweep:
            case AmbientParticleKind::Spark:
            case AmbientParticleKind::Smoke:
            case AmbientParticleKind::BigSmoke:
            case AmbientParticleKind::Explosion:
            case AmbientParticleKind::ExplosionFlash:
            case AmbientParticleKind::Dust:
            case AmbientParticleKind::DripLand:
            case AmbientParticleKind::Pop:
                // These particles either fade in place or harmlessly pass through blocks.
                break;
            case AmbientParticleKind::Described:
                if (particle.collideWithWorld &&
                    collides(particle.position, particle.size * 0.5f) &&
                    !collides(particle.previousPosition, particle.size * 0.5f)) {
                    const bool waterDrip = particle.descriptionName == "dripping_water" ||
                                           particle.descriptionName == "falling_water";
                    const bool lavaDrip = particle.descriptionName == "dripping_lava" ||
                                          particle.descriptionName == "falling_lava";
                    const bool dripLanding = waterDrip || lavaDrip;
                    if (dripLanding) {
                        const bool lavaDrop = lavaDrip;
                        particle.descriptionName = "landing_lava";
                        particle.position = particle.previousPosition;
                        particle.velocity = Vec3{0.0f, 0.0f, 0.0f};
                        particle.age = 0.0f;
                        particle.lifetime = 0.3f;
                        particle.size *= 1.2f;
                        particle.gravityAcceleration = 0.0f;
                        particle.drag = 0.0f;
                        particle.terminalSpeed = 0.0f;
                        particle.collideWithWorld = false;
                        particle.useAnimationFrames = false;
                        particle.reverseFrameOrder = false;
                        if (lavaDrop) {
                            particle.red = 1.0f;
                            particle.green = 0.32f;
                            particle.blue = 0.04f;
                        }
                    } else if (particle.restitution > 0.0f && particle.velocity.y < 0.0f) {
                        Vec3 separated = particle.position;
                        const float liftStep = std::max(0.01f, particle.size * 0.25f);
                        const float maxLift = particle.size + 0.2f;
                        while (collides(separated, particle.size * 0.5f) &&
                               separated.y - particle.position.y < maxLift)
                            separated.y += liftStep;
                        if (collides(separated, particle.size * 0.5f)) {
                            particle.age = particle.lifetime;
                            break;
                        }
                        particle.position = separated;
                        particle.velocity.y =
                            -particle.velocity.y * std::clamp(particle.restitution, 0.0f, 0.8f);
                        particle.velocity.x *= particle.floorFriction;
                        particle.velocity.z *= particle.floorFriction;
                    } else {
                        particle.age = particle.lifetime;
                    }
                }
                break;
            default:
                break;
            }
        }
        std::vector<AmbientParticle> pops;
        if (popAvailable) {
            for (const AmbientParticle& particle : particles) {
                if (particle.kind == AmbientParticleKind::Bubble &&
                    particle.age >= particle.lifetime) {
                    AmbientParticle pop = particle;
                    pop.kind = AmbientParticleKind::Pop;
                    pop.previousPosition = pop.position;
                    pop.age = 0.0f;
                    pop.lifetime = 0.22f;
                    pop.size = particle.size * 1.6f;
                    pop.velocity = Vec3{0.0f, 0.0f, 0.0f};
                    pops.push_back(pop);
                }
            }
        }
        particles.erase(std::remove_if(particles.begin(), particles.end(),
                                       [](const AmbientParticle& particle) {
                                           return particle.age >= particle.lifetime;
                                       }),
                        particles.end());
        for (const AmbientParticle& pop : pops)
            queueParticle(pop);
        for (const AmbientParticle& land : landings) { // DRIP_FX
            queueParticle(land);
        }
        for (const AmbientParticle& pending : pendingParticles) {
            if (particles.size() >= MaximumParticles)
                break;
            particles.push_back(pending);
        }
        pendingParticles.clear();
    }

    void draw(const Mat4& projection, const Mat4& view, float partialTick = 1.0f) {
        if (particles.empty() || program == 0 || vao == 0 || vbo == 0)
            return;
        vertices.clear();
        const float* viewData = view.value.data();
        const Vec3 cameraRight{viewData[0], viewData[4], viewData[8]};
        const Vec3 cameraUp{viewData[1], viewData[5], viewData[9]};
        constexpr int triangleOrder[6] = {0, 1, 2, 2, 3, 0};
        constexpr float corners[4][2] = {{-1, -1}, {-1, 1}, {1, 1}, {1, -1}};
        constexpr float cornerUv[4][2] = {{0, 0}, {0, 1}, {1, 1}, {1, 0}};
        for (auto& bucket : buckets)
            bucket.clear();
        describedBatches.clear();
        describedBuckets.clear();
        for (const AmbientParticle& particle : particles) {
            if (particle.age < 0.0f)
                continue; // EXPLOSION_FX: not started yet
            const float renderAge = particle.age + partialTick;
            const float t = std::clamp(renderAge / particle.lifetime, 0.0f, 1.0f);
            float alpha = 1.0f;
            float size = particle.size;
            int sprite = -1;
            switch (particle.kind) {
            case AmbientParticleKind::Bubble:
                alpha = 1.0f - smooth(0.85f, 1.0f, t);
                if (!popAvailable)
                    alpha = 1.0f - smooth(0.85f, 1.0f, t);
                else
                    alpha = 1.0f;
                if (sprites[0] != 0)
                    sprite = 0;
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
                sprite =
                    LeafSprite + std::min(11, static_cast<int>(particle.seed * 12.0f)); // LEAF_FX
                break;
            case AmbientParticleKind::Petal:
                alpha = 1.0f - smooth(0.75f, 1.0f, t);
                sprite = PetalSprite + std::min(11, static_cast<int>(particle.seed * 12.0f));
                break;
            case AmbientParticleKind::Crit: // CRIT_FX
                alpha = 1.0f - smooth(0.6f, 1.0f, t);
                size *= 1.2f - 0.7f * t;
                sprite = CritSprite;
                break;
            case AmbientParticleKind::Poof: // MOB_POOF: generic_0..7 are sprites 11..18
                alpha = 0.75f * (1.0f - smooth(0.45f, 1.0f, t));
                sprite = 11 + std::min(7, static_cast<int>(t * 8.0f));
                break;
            case AmbientParticleKind::Effect: // POTION_FX: effect_0..7 by age
                alpha = 0.9f * (1.0f - smooth(0.6f, 1.0f, t));
                sprite = EffectSprite + std::min(7, static_cast<int>(t * 8.0f));
                break;
            case AmbientParticleKind::Spell: // spell_0..7 by age
                alpha = 0.9f * (1.0f - smooth(0.6f, 1.0f, t));
                sprite = SpellSprite + std::min(7, static_cast<int>(t * 8.0f));
                break;
            case AmbientParticleKind::Drip: // DRIP_FX: hanging drop, then falling drop
                alpha = 1.0f;
                if (renderAge < DripHangSeconds) {
                    size *= 0.6f + 0.4f * (renderAge / DripHangSeconds); // the drop swells
                    sprite = DripHangSprite;
                } else {
                    sprite = DripFallSprite;
                }
                break;
            case AmbientParticleKind::DripLand:
                alpha = 1.0f - t;
                sprite = DripLandSprite;
                break;
            case AmbientParticleKind::Damage: // DAMAGE_FX
                alpha = 1.0f - smooth(0.7f, 1.0f, t);
                sprite = DamageSprite;
                break;
            case AmbientParticleKind::Sweep: // SWEEP_FX: sweep_0..7 over its 0.2 s
                alpha = 1.0f;
                sprite = SweepSprite + std::min(7, static_cast<int>(t * 8.0f));
                break;
            case AmbientParticleKind::Portal: // REDSTONE_ENDERMAN_PARTICLES
                alpha = 0.78f * (1.0f - smooth(0.68f, 1.0f, t));
                sprite = PortalSprite + std::min(7, static_cast<int>(t * 8.0f));
                break;
            case AmbientParticleKind::Spark:
                alpha = 1.0f - t;
                size *= 1.0f - 0.6f * t;
                sprite = 10;
                break;
            case AmbientParticleKind::Snow: // SNOWFALL: generic_0..7, one per flake
                alpha = 1.0f - smooth(0.9f, 1.0f, t);
                sprite = 11 + std::min(7, static_cast<int>(particle.seed * 8.0f));
                break;
            case AmbientParticleKind::Rain: // RAIN_WEATHER
                alpha = 1.0f - smooth(0.82f, 1.0f, t);
                break;
            case AmbientParticleKind::Firefly:
                alpha = (0.55f + 0.35f * std::sin(renderAge * 7.0f + particle.seed * 6.28318f)) *
                        (1.0f - smooth(0.86f, 1.0f, t));
                size *= 1.0f + 0.15f * std::sin(renderAge * 5.0f + particle.seed * 6.28318f);
                sprite = 110;
                break;
            case AmbientParticleKind::Heart: // BREEDING
                alpha = 1.0f - smooth(0.7f, 1.0f, t);
                sprite = 19;
                break;
            case AmbientParticleKind::Smoke:
                alpha = 0.55f * (1.0f - t);
                size *= 1.0f + 1.5f * t;
                sprite = 11 + std::min(7, static_cast<int>(t * 8.0f));
                break;
            case AmbientParticleKind::Explosion: // EXPLOSION_FX
                alpha = 1.0f;
                sprite = ExplosionSprite + std::min(15, static_cast<int>(t * 16.0f));
                break;
            case AmbientParticleKind::ExplosionFlash:
                alpha = 1.0f - t;
                sprite = FlashSprite;
                break;
            case AmbientParticleKind::BigSmoke:
                alpha = 0.85f * (1.0f - smooth(0.55f, 1.0f, t));
                size *= 1.0f + 0.8f * t;
                sprite = BigSmokeSprite + std::min(7, static_cast<int>(t * 8.0f));
                break;
            case AmbientParticleKind::Dust:
                alpha = 1.0f - t;
                sprite = 11 + std::min(7, static_cast<int>(particle.seed * 8.0f));
                break;
            case AmbientParticleKind::Described: {
                if (particle.descriptionName == "flame") // TORCH_FX: FlameParticle.getQuadSize
                    size *= 1.0f - t * t * 0.5f;
                else if (particle.descriptionName == "lava") // LavaParticle.getQuadSize
                    size *= 1.0f - t * t;
                const std::vector<GLuint>* frames =
                    particleResources.frames(particle.descriptionName);
                if (frames == nullptr || frames->empty())
                    continue;
                const std::size_t frameProgress =
                    particle.useAnimationFrames
                        ? std::min(frames->size() - 1,
                                   static_cast<std::size_t>(t * static_cast<float>(frames->size())))
                        : std::min(frames->size() - 1,
                                   static_cast<std::size_t>(particle.seed * frames->size()));
                const std::size_t frame =
                    particle.reverseFrameOrder ? frames->size() - 1 - frameProgress : frameProgress;
                const GLuint texture = (*frames)[frame];
                if (texture == 0)
                    continue;
                auto found = describedBuckets.find(texture);
                if (found == describedBuckets.end()) {
                    const std::size_t index = describedBatches.size();
                    describedBatches.push_back({texture, {}});
                    found = describedBuckets.emplace(texture, index).first;
                }
                sprite = -2 - static_cast<int>(found->second);
                alpha = 1.0f - smooth(0.88f, 1.0f, t);
                break;
            }
            }
            if (sprite >= 0 && sprites[sprite] == 0)
                sprite = -1;
            // EXPLOSION_FX: without their PNGs the blast frames are simply not drawn.
            if (sprite < 0 &&
                (particle.kind == AmbientParticleKind::Explosion ||
                 particle.kind == AmbientParticleKind::ExplosionFlash ||
                 particle.kind == AmbientParticleKind::Crit ||
                 particle.kind == AmbientParticleKind::Effect ||
                 particle.kind == AmbientParticleKind::Spell ||
                 particle.kind == AmbientParticleKind::DripLand ||
                 particle.kind == AmbientParticleKind::Damage ||
                 particle.kind == AmbientParticleKind::Portal // REDSTONE_ENDERMAN_PARTICLES
                 || particle.kind == AmbientParticleKind::Sweep))
                continue; // SWEEP_FX
            const bool textured = sprite >= 0;
            const bool leafLike = particle.kind == AmbientParticleKind::Leaf ||
                                  particle.kind == AmbientParticleKind::Petal; // LEAF_FX
            const bool useTint =
                !textured || particle.kind == AmbientParticleKind::BigSmoke ||
                particle.kind == AmbientParticleKind::Dust ||
                particle.kind == AmbientParticleKind::Smoke ||
                particle.kind == AmbientParticleKind::Leaf ||
                particle.kind == AmbientParticleKind::Firefly ||
                particle.kind == AmbientParticleKind::Effect // POTION_FX
                || particle.kind == AmbientParticleKind::Spell ||
                particle.kind == AmbientParticleKind::Drip // DRIP_FX
                || particle.kind == AmbientParticleKind::DripLand ||
                particle.kind == AmbientParticleKind::Portal    // REDSTONE_ENDERMAN_PARTICLES
                || particle.kind == AmbientParticleKind::Sweep; // SWEEP_FX
            const float tintBoost =
                (textured && particle.kind == AmbientParticleKind::Leaf) ? LeafTintBoost : 1.0f;
            if (textured && leafLike)
                size *= LeafSpriteScale;
            const float spin =
                (textured && leafLike)
                    ? particle.seed * 6.28318f + renderAge * (1.2f + particle.seed * 1.6f) *
                                                     (particle.seed < 0.5f ? 1.0f : -1.0f)
                    : 0.0f;
            const float spinCos = std::cos(spin);
            const float spinSin = std::sin(spin);
            const float half = size * 0.5f;
            std::vector<float>* bucket = nullptr;
            if (sprite <= -2)
                bucket = &describedBatches[static_cast<std::size_t>(-2 - sprite)].vertices;
            else
                bucket = &buckets[static_cast<std::size_t>(sprite + 1)];
            for (int index : triangleOrder) {
                const float cornerX = corners[index][0] * spinCos - corners[index][1] * spinSin;
                const float cornerY = corners[index][0] * spinSin + corners[index][1] * spinCos;
                const bool rain = particle.kind == AmbientParticleKind::Rain;
                const Vec3 interpolated =
                    particle.previousPosition + (particle.position - particle.previousPosition) *
                                                    std::clamp(partialTick, 0.0f, 1.0f);
                const Vec3 position = interpolated +
                                      cameraRight * (cornerX * half * (rain ? 0.18f : 1.0f)) +
                                      cameraUp * (cornerY * half * (rain ? 5.0f : 1.0f));
                bucket->insert(
                    bucket->end(),
                    {position.x, position.y, position.z, cornerUv[index][0], cornerUv[index][1],
                     useTint ? std::min(1.0f, particle.red * tintBoost) : 1.0f,
                     useTint ? std::min(1.0f, particle.green * tintBoost) : 1.0f,
                     useTint ? std::min(1.0f, particle.blue * tintBoost) : 1.0f, alpha,
                     static_cast<float>(static_cast<int>(
                         particle.kind == AmbientParticleKind::Petal ? AmbientParticleKind::Leaf
                         : particle.kind == AmbientParticleKind::Drip // DRIP_FX
                             ? AmbientParticleKind::Droplet
                             : particle.kind)),
                     particle.seed});
            }
        }
        for (const auto& bucket : buckets)
            vertices.insert(vertices.end(), bucket.begin(), bucket.end());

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
        glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, view.value.data());
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        glBufferSubData(GL_ARRAY_BUFFER, 0,
                        static_cast<GLsizeiptr>(vertices.size() * sizeof(float)), vertices.data());
        glUniform1i(glGetUniformLocation(program, "spriteTexture"), 0);
        GLint first = 0;
        for (std::size_t slot = 0; slot < buckets.size(); ++slot) {
            const GLsizei count = static_cast<GLsizei>(buckets[slot].size() / FloatsPerVertex);
            if (count == 0)
                continue;
            if (slot == 0) {
                glUniform1i(glGetUniformLocation(program, "useSprite"), 0);
            } else {
                glUniform1i(glGetUniformLocation(program, "useSprite"), 1);
                glBindTexture(GL_TEXTURE_2D, sprites[slot - 1]);
            }
            glDrawArrays(GL_TRIANGLES, first, count);
            first += count;
        }
        for (const DescribedBatch& batch : describedBatches) {
            const GLsizei count = static_cast<GLsizei>(batch.vertices.size() / FloatsPerVertex);
            if (count == 0)
                continue;
            glBufferSubData(GL_ARRAY_BUFFER, 0,
                            static_cast<GLsizeiptr>(batch.vertices.size() * sizeof(float)),
                            batch.vertices.data());
            glUniform1i(glGetUniformLocation(program, "useSprite"), 1);
            glBindTexture(GL_TEXTURE_2D, batch.texture);
            glDrawArrays(GL_TRIANGLES, 0, count);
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
        if (previousDepth == GL_TRUE)
            glEnable(GL_DEPTH_TEST);
        else
            glDisable(GL_DEPTH_TEST);
        if (previousBlend == GL_TRUE)
            glEnable(GL_BLEND);
        else
            glDisable(GL_BLEND);
        if (previousCull == GL_TRUE)
            glEnable(GL_CULL_FACE);
        else
            glDisable(GL_CULL_FACE);
    }

    std::size_t particleCount() const {
        return particles.size();
    }

  private:
    static constexpr std::size_t VerticesPerParticle = 6;
    static constexpr std::size_t FloatsPerVertex = 11; // pos 3, uv 2, rgba 4, kind+seed 2

    static constexpr int SpriteCount = 111; // vanilla groups plus the firefly sprite
    static constexpr int ExplosionSprite = 20;
    static constexpr int FlashSprite = 36;
    static constexpr int BigSmokeSprite = 37;
    static constexpr int LeafSprite = 49; // LEAF_FX
    static constexpr int PetalSprite = 61;
    static constexpr int CritSprite = 73;   // CRIT_FX
    static constexpr int EffectSprite = 74; // POTION_FX
    static constexpr int SpellSprite = 82;
    static constexpr int DripHangSprite = 90; // DRIP_FX
    static constexpr int DripFallSprite = 91;
    static constexpr int DripLandSprite = 92;
    static constexpr int DamageSprite = 93;  // DAMAGE_FX
    static constexpr int SweepSprite = 94;   // SWEEP_FX
    static constexpr int PortalSprite = 102; // REDSTONE_ENDERMAN_PARTICLES
    static constexpr float DripHangSeconds = 0.35f;
    // The leaf_N.png files are grey (about 0.35-0.5), so the biome-like tint is boosted.
    static constexpr float LeafTintBoost = 2.0f;
    // The leaf sprites are only 5x5 pixels: this makes one texel about one block pixel.
    static constexpr float LeafSpriteScale = 2.4f;
    GLuint sprites[SpriteCount]{};
    ParticleResources particleResources;
    bool popAvailable{false};
    std::array<std::vector<float>, SpriteCount + 1> buckets; // [0] = procedural
    struct DescribedBatch {
        GLuint texture{0};
        std::vector<float> vertices;
    };
    std::vector<DescribedBatch> describedBatches;
    std::unordered_map<GLuint, std::size_t> describedBuckets;
    std::vector<AmbientParticle> particles;
    std::vector<AmbientParticle> pendingParticles;
    SpawnHandler spawnHandler;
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
