#!/usr/bin/env python3
"""A much bigger breakout for Alien_Roots (v2).

Replaces the emergence timeline (VeilCreatureEmergence.hpp) and patches
VeilViewer.cpp: creeping cracks, a trembling rumble with hopping pebbles, the
ground bursting into a real crater with flying chunks that land and rest, dust
clouds, a fast climb with thrashing limbs, a scream pose, camera shake that
lasts through the scream, and a field-of-view kick.

Run from the project root. Backups: *.before_emergence_v2
"""
import shutil
from pathlib import Path

ROOT = Path("custom/dimension/TheVeil")
SRC = ROOT / "src"
VIEWER = SRC / "VeilViewer.cpp"
TIMELINE = SRC / "VeilCreatureEmergence.hpp"
TESTS = ROOT / "tests"
CMAKE = ROOT / "CMakeLists.txt"
TAG = "before_emergence_v2"

TIMELINE_HPP = r'''#pragma once

// Timeline of Alien_Roots breaking out of the ground. No OpenGL; header-only.
//
//   Rumble (1.7 s)  the ground trembles, cracks creep outward, pebbles hop,
//                   roots creak faster and faster, the camera shakes harder.
//   Climb  (1.3 s)  the ground bursts open; it shoots up (a little overshoot)
//                   with its limbs thrashing. The scream starts on the way up.
//   Scream (2.4 s)  standing on the surface it arches back and screams while
//                   the dust settles and the shaking dies down.
//
// Everything the viewer needs each frame is in EmergenceFrame.

#include <algorithm>
#include <cmath>

namespace veil_dim {

struct EmergenceFrame {
    float riseOffset{0.0f};      // feet y relative to the standing position
    bool playBreak{false};       // fires once, when the ground bursts
    bool playScream{false};      // fires once, while it climbs out
    bool active{false};
    bool playRoots{false};       // creaking while the ground trembles
    bool burst{false};           // fires once: break the ground now
    bool finishedClimb{false};   // fires once: it stands on the surface
    bool underground{true};      // still below the surface (before the burst)
    float shake{0.0f};           // camera shake, in blocks
    float crackProgress{0.0f};   // 0..1, how far the cracks have crept
    float thrash{0.0f};          // 0..1, limbs flailing while it climbs
    float scream{0.0f};          // 0..1, scream pose
    float fovKick{0.0f};         // degrees added to the field of view
    float dust{0.0f};            // 0..1, dust puffs per second (scaled)
    float pebbles{0.0f};         // hopping pebbles per second
};

class CreatureEmergence {
public:
    static constexpr float RumbleTime = 1.7f;
    static constexpr float ClimbTime = 1.3f;
    static constexpr float ScreamLength = 2.4f;
    static constexpr float Duration = RumbleTime + ClimbTime + ScreamLength;
    static constexpr float Depth = 4.0f;
    static constexpr float ScreamSoundDelay = 0.85f;  // after the burst

    void begin() {
        started = true;
        elapsed = 0.0f;
        rootsTimer = 0.25f;
    }

    bool active() const { return started && elapsed < Duration; }
    float elapsedTime() const { return elapsed; }

    EmergenceFrame advance(float deltaTime) {
        if (!active()) return {};

        const float previous = elapsed;
        const float step = std::clamp(deltaTime, 0.0f, 0.1f);
        elapsed = std::min(Duration, elapsed + step);
        const float t = elapsed;
        const float burstAt = RumbleTime;
        const float topAt = RumbleTime + ClimbTime;

        EmergenceFrame f;
        f.active = active();
        f.burst = previous < burstAt && t >= burstAt;
        f.playBreak = f.burst;
        f.playScream = previous < burstAt + ScreamSoundDelay
            && t >= burstAt + ScreamSoundDelay;
        f.finishedClimb = previous < topAt && t >= topAt;

        if (t < burstAt) {
            const float u = t / RumbleTime;
            f.riseOffset = -Depth;
            f.crackProgress = smooth(std::clamp((t - 0.08f) / (RumbleTime - 0.3f),
                                                0.0f, 1.0f));
            f.shake = 0.010f + 0.085f * u * u;
            f.pebbles = 0.5f + 3.5f * u;
            f.dust = 0.04f + 0.30f * u;
            f.fovKick = -2.2f * u * u;   // the view tightens as tension builds
            rootsTimer -= step;
            if (rootsTimer <= 0.0f) {
                f.playRoots = true;
                rootsTimer = 0.55f - 0.38f * u;
            }
        } else if (t < topAt) {
            const float u = (t - burstAt) / ClimbTime;
            f.underground = false;
            f.crackProgress = 1.0f;
            f.riseOffset = -Depth * (1.0f - easeOutBack(u));
            f.shake = 0.24f - 0.08f * u;
            f.thrash = 1.0f - 0.35f * u;
            f.dust = 0.8f;
            f.pebbles = 2.0f;
            f.fovKick = 9.0f * std::exp(-4.0f * (t - burstAt));
        } else {
            const float u = (t - topAt) / ScreamLength;
            f.underground = false;
            f.crackProgress = 1.0f;
            f.riseOffset = 0.0f;
            f.scream = smooth(std::clamp(u / 0.12f, 0.0f, 1.0f))
                * (1.0f - smooth(std::clamp((u - 0.78f) / 0.22f, 0.0f, 1.0f)));
            f.shake = 0.03f + 0.19f * std::pow(1.0f - u, 1.4f);
            f.thrash = 0.25f * (1.0f - u);
            f.dust = 0.35f * (1.0f - u);
            f.fovKick = 3.0f * f.scream * (0.5f + 0.5f * std::sin(t * 11.0f));
        }
        return f;
    }

private:
    bool started{false};
    float elapsed{0.0f};
    float rootsTimer{0.25f};

    static float smooth(float x) { return x * x * (3.0f - 2.0f * x); }

    // Overshoots a little, then settles at 1.
    static float easeOutBack(float u) {
        constexpr float c1 = 1.35f;
        constexpr float c3 = c1 + 1.0f;
        const float x = u - 1.0f;
        return 1.0f + c3 * x * x * x + c1 * x * x;
    }
};

}  // namespace veil_dim
'''

TEST_CPP = r'''#include "VeilCreatureEmergence.hpp"

#include <cmath>
#include <iostream>

using namespace veil_dim;

int main() {
    int failures = 0;
    auto check = [&](bool ok, const char* what) {
        if (!ok) { std::cerr << "FAIL: " << what << '\n'; ++failures; }
    };

    CreatureEmergence emergence;
    emergence.begin();
    int bursts = 0, breaks = 0, screams = 0, finished = 0, roots = 0;
    float previousRise = -1.0e9f;
    float maxRise = -1.0e9f;
    float maxShake = 0.0f;
    float shakeDuringScream = 0.0f;
    float lastCrack = 0.0f;
    bool crackMonotonic = true;
    bool visibleBeforeBurst = false;
    bool burstFrameSeen = false;
    float burstTime = -1.0f;
    float screamPose = 0.0f;
    float endRise = 0.0f;
    for (int i = 0; i < 400 && emergence.active(); ++i) {
        const EmergenceFrame f = emergence.advance(0.02f);
        if (f.burst) { ++bursts; burstFrameSeen = true; burstTime = emergence.elapsedTime(); }
        if (f.playBreak) ++breaks;
        if (f.playScream) ++screams;
        if (f.finishedClimb) ++finished;
        if (f.playRoots) ++roots;
        if (!burstFrameSeen && f.riseOffset > -CreatureEmergence::Depth + 0.01f) {
            visibleBeforeBurst = true;
        }
        if (f.crackProgress < lastCrack - 1.0e-4f) crackMonotonic = false;
        lastCrack = f.crackProgress;
        maxRise = std::max(maxRise, f.riseOffset);
        maxShake = std::max(maxShake, f.shake);
        if (f.scream > 0.5f) shakeDuringScream = std::max(shakeDuringScream, f.shake);
        screamPose = std::max(screamPose, f.scream);
        if (previousRise > -1.0e8f && burstFrameSeen && f.riseOffset < previousRise - 0.1f) {
            check(false, "it only ever climbs");
        }
        previousRise = f.riseOffset;
        endRise = f.riseOffset;
    }
    check(bursts == 1 && breaks == 1, "the ground bursts exactly once");
    check(screams == 1, "the scream sound fires exactly once");
    check(finished == 1, "the climb finishes exactly once");
    check(roots >= 4, "roots creak while the ground trembles");
    check(!visibleBeforeBurst, "it stays buried until the burst");
    check(crackMonotonic, "cracks only ever grow");
    check(lastCrack > 0.99f, "cracks reach full length");
    check(maxRise > 0.05f && maxRise < 0.6f, "a small overshoot above the surface");
    check(std::fabs(endRise) < 1.0e-3f, "it ends standing on the surface");
    check(maxShake > 0.2f, "the camera shakes hard at the burst");
    check(shakeDuringScream > 0.08f, "the camera is still shaking during the scream");
    check(screamPose > 0.95f, "the scream pose reaches full strength");
    check(burstTime > 1.6f && burstTime < 1.8f, "burst about 1.7 s in");
    check(!emergence.active(), "the sequence ends");
    check(emergence.elapsedTime() > 5.3f && emergence.elapsedTime() < 5.5f,
          "it lasts about 5.4 s");
    if (failures == 0) std::cout << "Creature emergence tests passed.\n";
    return failures == 0 ? 0 : 1;
}
'''

CMAKE_APPEND = '''
add_executable(the_veil_emergence_tests tests/VeilCreatureEmergenceTests.cpp)
target_link_libraries(the_veil_emergence_tests PRIVATE the_veil)
target_compile_options(the_veil_emergence_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_emergence_tests COMMAND the_veil_emergence_tests)
'''

# ------------------------------------------------------------------ shader
V_UNIFORM_OLD = "uniform float turnAmount;\nuniform float modelHeight;\n"
V_UNIFORM_NEW = "uniform float turnAmount;\nuniform float screamAmount;\nuniform float modelHeight;\n"

V_ANIM_OLD = "    p.x += turnAmount * sin(legData.y) * 0.16 * lw;\n    return p;\n"
V_ANIM_NEW = '''    p.x += turnAmount * sin(legData.y) * 0.16 * lw;
    // Scream: arches back, flares its roots and shudders.
    float sc = screamAmount;
    p.y *= 1.0 + 0.10 * sc;
    p.z -= sc * 0.55 * w;
    p.xz *= 1.0 + 0.16 * sc * (1.0 - 0.5 * h);
    p.x += sin(t * 41.0 + pos.y * 7.0) * 0.05 * sc * (0.3 + h);
    p.z += cos(t * 37.0 + pos.x * 6.0) * 0.045 * sc * (0.3 + h);
    return p;
'''

F_UNIFORM_OLD = "uniform float shadowAlpha;\nout vec4 fragmentColor;"
F_UNIFORM_NEW = "uniform float shadowAlpha;\nuniform float effectFade;\nout vec4 fragmentColor;"

F_COLOR_OLD = "    fragmentColor = vec4(mix(color, fogColor, fog), texel.a);\n})\";"
F_COLOR_NEW = ("    fragmentColor = vec4(mix(color, fogColor, fog), "
               "texel.a * (1.0 - effectFade));\n})\";")

# ------------------------------------------------------------------ structs
STRUCTS_NEW = r'''struct DebrisChip {
    float x{0.0f};
    float y{0.0f};
    float z{0.0f};
    float vx{0.0f};
    float vy{0.0f};
    float vz{0.0f};
    float size{0.3f};
    float angleX{0.0f};
    float angleY{0.0f};
    float spin{0.0f};
    float life{0.0f};
    bool settled{false};
};

struct DustPuff {
    float x{0.0f};
    float y{0.0f};
    float z{0.0f};
    float vx{0.0f};
    float vy{0.0f};
    float vz{0.0f};
    float size{1.0f};
    float growth{0.6f};
    float age{0.0f};
    float life{3.0f};
};

struct EmergenceEffects {
    EffectMesh cracks;
    GLsizei crackVertices{0};        // all crack vertices
    GLsizei crackInnerVertices{0};   // the ones inside the future crater
    EffectMesh debris;
    EffectMesh dust;
    GLuint dustTexture{0};
    std::vector<DebrisChip> chips;
    std::vector<DustPuff> puffs;
    std::uint32_t random{0xA17E5EEDu};
    float centerX{0.0f};
    float centerZ{0.0f};
};

'''

# ------------------------------------------------------------------ init (replaces old init + old debris builder)
INIT_NEW = r'''float emergenceRandom(EmergenceEffects& effects) {
    effects.random = effects.random * 1664525U + 1013904223U;
    return static_cast<float>(effects.random >> 8U) / 16777216.0f;
}

void initializeEmergenceEffects(EmergenceEffects& effects, int centerX,
                                int centerZ, std::uint64_t seed) {
    effects.centerX = static_cast<float>(centerX) + 0.5f;
    effects.centerZ = static_cast<float>(centerZ) + 0.5f;
    effects.random = static_cast<std::uint32_t>(seed)
        ^ static_cast<std::uint32_t>(seed >> 32U) ^ 0xA17E5EEDU;

    // Cracks creep outward from the spot. The vertices are ordered by segment
    // (all rays' first segments, then all second segments...), so drawing the
    // first N of them shows the cracks growing.
    constexpr int RayCount = 12;
    constexpr int SegmentsPerRay = 9;
    constexpr float InnerReach = 3.8f;   // the crater will swallow these
    std::array<Vec3, RayCount> previous{};
    std::array<float, RayCount> baseAngle{};
    const auto groundY = [&](float x, float z) {
        return static_cast<float>(veil_dim::World::surfaceHeightAt(
            static_cast<int>(std::floor(x)), static_cast<int>(std::floor(z)), seed))
            + 1.025f;
    };
    for (int ray = 0; ray < RayCount; ++ray) {
        baseAngle[static_cast<std::size_t>(ray)] = 2.0f * Pi * static_cast<float>(ray)
            / static_cast<float>(RayCount) + (emergenceRandom(effects) - 0.5f) * 0.3f;
        const float angle = baseAngle[static_cast<std::size_t>(ray)];
        Vec3 start{effects.centerX + std::cos(angle) * 0.5f, 0.0f,
                   effects.centerZ + std::sin(angle) * 0.5f};
        start.y = groundY(start.x, start.z);
        previous[static_cast<std::size_t>(ray)] = start;
    }
    std::vector<float> crackVertices;
    GLsizei innerVertices = 0;
    for (int segment = 1; segment <= SegmentsPerRay; ++segment) {
        const float distance = 0.5f + static_cast<float>(segment) * 0.78f;
        for (int ray = 0; ray < RayCount; ++ray) {
            const std::size_t r = static_cast<std::size_t>(ray);
            const float bend = std::sin(static_cast<float>(ray) * 2.3f
                + static_cast<float>(segment) * 0.8f) * 0.13f;
            Vec3 next{effects.centerX + std::cos(baseAngle[r] + bend) * distance, 0.0f,
                      effects.centerZ + std::sin(baseAngle[r] + bend) * distance};
            next.y = groundY(next.x, next.z);
            appendCrackSegment(crackVertices, previous[r], next,
                               0.045f + 0.035f / static_cast<float>(segment));
            previous[r] = next;
        }
        if (distance <= InnerReach) {
            innerVertices = static_cast<GLsizei>(crackVertices.size() / TerrainVertexStride);
        }
    }
    effects.cracks = createEffectMesh(crackVertices, GL_STATIC_DRAW);
    effects.crackVertices = effects.cracks.vertexCount;
    effects.crackInnerVertices = innerVertices;

    const std::vector<float> emptyStorage(TerrainVertexStride, 0.0f);
    effects.debris = createEffectMesh(emptyStorage, GL_DYNAMIC_DRAW);
    effects.debris.vertexCount = 0;
    effects.dust = createEffectMesh(emptyStorage, GL_DYNAMIC_DRAW);
    effects.dust.vertexCount = 0;
    effects.chips.reserve(96);
    effects.puffs.reserve(192);

    // A soft round puff for the dust billboards.
    constexpr int PuffSize = 32;
    std::vector<unsigned char> pixels(static_cast<std::size_t>(PuffSize * PuffSize * 4));
    for (int y = 0; y < PuffSize; ++y) {
        for (int x = 0; x < PuffSize; ++x) {
            const float dx = (static_cast<float>(x) + 0.5f - PuffSize * 0.5f) / (PuffSize * 0.5f);
            const float dy = (static_cast<float>(y) + 0.5f - PuffSize * 0.5f) / (PuffSize * 0.5f);
            const float d = std::sqrt(dx * dx + dy * dy);
            float a = std::clamp(1.0f - d, 0.0f, 1.0f);
            a = a * a * (3.0f - 2.0f * a);
            const float mottled = 0.82f + 0.18f * std::sin(static_cast<float>(x) * 1.7f
                + static_cast<float>(y) * 2.3f);
            const std::size_t i = static_cast<std::size_t>((y * PuffSize + x) * 4);
            pixels[i] = 132;
            pixels[i + 1] = 128;
            pixels[i + 2] = 146;
            pixels[i + 3] = static_cast<unsigned char>(a * mottled * 0.62f * 255.0f);
        }
    }
    glGenTextures(1, &effects.dustTexture);
    glBindTexture(GL_TEXTURE_2D, effects.dustTexture);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, PuffSize, PuffSize, 0, GL_RGBA,
                 GL_UNSIGNED_BYTE, pixels.data());
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
}

'''

DRAW_SIG_OLD = "void drawEffectMesh(GLuint program, const EffectMesh& mesh, GLuint texture,\n                    bool emissive) {"
DRAW_SIG_NEW = ("void drawEffectMesh(GLuint program, const EffectMesh& mesh, GLuint texture,\n"
                "                    bool emissive, GLint first = 0, GLsizei count = -1) {")
DRAW_CALL_OLD = "    glDrawArrays(GL_TRIANGLES, 0, mesh.vertexCount);\n    glBindVertexArray(0);\n}\n\nvoid releaseEffectMesh"
DRAW_CALL_NEW = ('''    const GLsizei drawCount = count < 0 ? mesh.vertexCount - first
        : std::min(count, mesh.vertexCount - first);
    if (drawCount > 0) glDrawArrays(GL_TRIANGLES, first, drawCount);
    glBindVertexArray(0);
}

void releaseEffectMesh''')

# ------------------------------------------------------------------ crater, physics, dust (replaces removeEmergenceBlock + breakEmergenceSurface)
CRATER_NEW = r'''// y of the highest solid block at or below fromY in a loaded chunk, else -1.
int topSolidBelow(std::vector<ChunkEntry>& chunks, int worldX, int worldZ, int fromY) {
    const int chunkX = floorDivide(worldX, veil_dim::Chunk::Size);
    const int chunkZ = floorDivide(worldZ, veil_dim::Chunk::Size);
    ChunkEntry* entry = findChunk(chunks, chunkX, chunkZ);
    if (entry == nullptr || entry->chunk == nullptr) return -1;
    const int localX = worldX - chunkX * veil_dim::Chunk::Size;
    const int localZ = worldZ - chunkZ * veil_dim::Chunk::Size;
    for (int y = std::min(fromY, veil_dim::Chunk::Height - 1); y >= 0; --y) {
        if (veil_dim::isSolidBlock(entry->chunk->get(localX, y, localZ))) return y;
    }
    return -1;
}

bool carveColumn(std::vector<ChunkEntry>& chunks, int worldX, int worldZ, int topY,
                 int bottomY, std::set<std::pair<int, int>>& touched) {
    const int chunkX = floorDivide(worldX, veil_dim::Chunk::Size);
    const int chunkZ = floorDivide(worldZ, veil_dim::Chunk::Size);
    ChunkEntry* entry = findChunk(chunks, chunkX, chunkZ);
    if (entry == nullptr || entry->chunk == nullptr) return false;
    const int localX = worldX - chunkX * veil_dim::Chunk::Size;
    const int localZ = worldZ - chunkZ * veil_dim::Chunk::Size;
    bool changed = false;
    for (int y = std::min(topY, veil_dim::Chunk::Height - 1); y >= std::max(bottomY, 1); --y) {
        if (entry->chunk->get(localX, y, localZ) != veil_dim::Block::Air) {
            changed |= entry->chunk->set(localX, y, localZ, veil_dim::Block::Air);
        }
    }
    if (changed) touched.insert({chunkX, chunkZ});
    return changed;
}

void spawnEmergenceChip(EmergenceEffects& effects, Vec3 position, Vec3 velocity,
                        float size, float life) {
    constexpr std::size_t MaxChips = 96;
    if (effects.chips.size() >= MaxChips) return;
    DebrisChip chip;
    chip.x = position.x;
    chip.y = position.y;
    chip.z = position.z;
    chip.vx = velocity.x;
    chip.vy = velocity.y;
    chip.vz = velocity.z;
    chip.size = size;
    chip.angleX = emergenceRandom(effects) * 6.28f;
    chip.angleY = emergenceRandom(effects) * 6.28f;
    chip.spin = (emergenceRandom(effects) - 0.5f) * 16.0f;
    chip.life = life;
    effects.chips.push_back(chip);
}

void spawnEmergencePuff(EmergenceEffects& effects, Vec3 position, Vec3 velocity,
                        float size, float life) {
    constexpr std::size_t MaxPuffs = 200;
    if (effects.puffs.size() >= MaxPuffs) return;
    DustPuff puff;
    puff.x = position.x;
    puff.y = position.y;
    puff.z = position.z;
    puff.vx = velocity.x;
    puff.vy = velocity.y;
    puff.vz = velocity.z;
    puff.size = size;
    puff.growth = 0.55f + emergenceRandom(effects) * 0.5f;
    puff.life = life;
    effects.puffs.push_back(puff);
}

// One puff drifting out from the shaft rim; `groundTop` is the surface height.
void emitEmergenceDust(EmergenceEffects& effects, float groundTop, float strength) {
    const float angle = emergenceRandom(effects) * 2.0f * Pi;
    const float radius = 0.5f + emergenceRandom(effects) * 3.2f;
    const float speed = (0.6f + emergenceRandom(effects) * 1.6f) * strength;
    spawnEmergencePuff(
        effects,
        {effects.centerX + std::cos(angle) * radius, groundTop + 0.15f,
         effects.centerZ + std::sin(angle) * radius},
        {std::cos(angle) * speed, 0.35f + emergenceRandom(effects) * 1.1f,
         std::sin(angle) * speed},
        0.7f + emergenceRandom(effects) * 0.8f, 2.2f + emergenceRandom(effects) * 1.6f);
}

void spawnEmergencePebble(EmergenceEffects& effects, std::uint64_t seed) {
    const float angle = emergenceRandom(effects) * 2.0f * Pi;
    const float radius = 1.0f + emergenceRandom(effects) * 4.6f;
    const float x = effects.centerX + std::cos(angle) * radius;
    const float z = effects.centerZ + std::sin(angle) * radius;
    const int blockX = static_cast<int>(std::floor(x));
    const int blockZ = static_cast<int>(std::floor(z));
    if (veil_dim::World::biomeAt(blockX, blockZ, seed)
        != veil_dim::Biome::FracturedPlains) {
        return;
    }
    const float y = static_cast<float>(
        veil_dim::World::surfaceHeightAt(blockX, blockZ, seed)) + 1.1f;
    spawnEmergenceChip(
        effects, {x, y, z},
        {(emergenceRandom(effects) - 0.5f) * 1.2f, 2.4f + emergenceRandom(effects) * 2.6f,
         (emergenceRandom(effects) - 0.5f) * 1.2f},
        0.08f + emergenceRandom(effects) * 0.08f, 1.6f + emergenceRandom(effects) * 1.2f);
}

// The ground bursts: a narrow shaft where it climbs out, a bowl around it and a
// ragged crater rim. Chunks of rock fly out of the opening.
void breakEmergenceCrater(std::vector<ChunkEntry>& chunks, int centerX, int centerZ,
                          std::uint64_t seed, EmergenceEffects& effects) {
    constexpr float ShaftRadius = 1.75f;
    constexpr float BowlRadius = 2.8f;
    constexpr float CraterRadius = 4.2f;
    std::set<std::pair<int, int>> touched;
    for (int dz = -5; dz <= 5; ++dz) {
        for (int dx = -5; dx <= 5; ++dx) {
            const float r = std::hypot(static_cast<float>(dx), static_cast<float>(dz));
            if (r > CraterRadius) continue;
            const int worldX = centerX + dx;
            const int worldZ = centerZ + dz;
            if (veil_dim::World::biomeAt(worldX, worldZ, seed)
                != veil_dim::Biome::FracturedPlains) {
                continue;
            }
            const int surface = veil_dim::World::surfaceHeightAt(worldX, worldZ, seed);
            int depth = 0;
            float chipChance = 0.0f;
            if (r <= ShaftRadius) {
                depth = 3;
                chipChance = 0.9f;
            } else if (r <= BowlRadius) {
                depth = emergenceRandom(effects) < 0.2f ? 1 : 0;
                chipChance = 0.7f;
            } else {
                const float skip = (r - BowlRadius) / (CraterRadius - BowlRadius);
                if (emergenceRandom(effects) < skip * 0.85f) continue;
                depth = emergenceRandom(effects) < 0.3f ? 1 : 0;
                chipChance = 0.45f;
            }
            if (!carveColumn(chunks, worldX, worldZ, surface + 1, surface - depth, touched)) {
                continue;
            }
            if (emergenceRandom(effects) < chipChance) {
                const float ox = r > 0.05f ? static_cast<float>(dx) / r : 0.0f;
                const float oz = r > 0.05f ? static_cast<float>(dz) / r : 0.0f;
                const float power = 3.0f + emergenceRandom(effects) * 6.0f
                    + (r <= ShaftRadius ? 2.0f : 0.0f);
                spawnEmergenceChip(
                    effects,
                    {static_cast<float>(worldX) + 0.5f, static_cast<float>(surface) + 1.2f,
                     static_cast<float>(worldZ) + 0.5f},
                    {ox * power + (emergenceRandom(effects) - 0.5f) * 2.0f,
                     6.0f + emergenceRandom(effects) * 8.0f,
                     oz * power + (emergenceRandom(effects) - 0.5f) * 2.0f},
                    0.22f + emergenceRandom(effects) * 0.34f,
                    7.0f + emergenceRandom(effects) * 4.0f);
            }
        }
    }
    for (const auto& cell : touched) {
        markChunkAndNeighborsDirty(chunks, cell.first, cell.second);
    }

    // A big cloud boils out of the opening.
    const float groundTop = static_cast<float>(
        veil_dim::World::surfaceHeightAt(centerX, centerZ, seed)) + 1.0f;
    for (int i = 0; i < 28; ++i) emitEmergenceDust(effects, groundTop, 2.0f);
}

// Puts ground back under its feet once it stands on the surface, so it can
// walk away from the crater instead of falling back into the shaft.
void refillEmergenceShaft(std::vector<ChunkEntry>& chunks, int centerX, int centerZ,
                          std::uint64_t seed) {
    constexpr float ShaftRadius = 1.75f;
    std::set<std::pair<int, int>> touched;
    for (int dz = -2; dz <= 2; ++dz) {
        for (int dx = -2; dx <= 2; ++dx) {
            if (std::hypot(static_cast<float>(dx), static_cast<float>(dz)) > ShaftRadius) {
                continue;
            }
            const int worldX = centerX + dx;
            const int worldZ = centerZ + dz;
            if (veil_dim::World::biomeAt(worldX, worldZ, seed)
                != veil_dim::Biome::FracturedPlains) {
                continue;
            }
            const int chunkX = floorDivide(worldX, veil_dim::Chunk::Size);
            const int chunkZ = floorDivide(worldZ, veil_dim::Chunk::Size);
            ChunkEntry* entry = findChunk(chunks, chunkX, chunkZ);
            if (entry == nullptr || entry->chunk == nullptr) continue;
            const int localX = worldX - chunkX * veil_dim::Chunk::Size;
            const int localZ = worldZ - chunkZ * veil_dim::Chunk::Size;
            const int surface = veil_dim::World::surfaceHeightAt(worldX, worldZ, seed);
            const veil_dim::Block material =
                veil_dim::World::surfaceMaterialAt(worldX, worldZ, seed);
            bool changed = false;
            for (int y = surface - 3; y <= surface; ++y) {
                if (y >= 1 && entry->chunk->get(localX, y, localZ) == veil_dim::Block::Air) {
                    changed |= entry->chunk->set(localX, y, localZ, material);
                }
            }
            if (changed) touched.insert({chunkX, chunkZ});
        }
    }
    for (const auto& cell : touched) {
        markChunkAndNeighborsDirty(chunks, cell.first, cell.second);
    }
}

void updateEmergenceEffects(EmergenceEffects& effects, std::vector<ChunkEntry>& chunks,
                            float deltaTime) {
    const float dt = std::min(deltaTime, 0.05f);
    for (auto it = effects.chips.begin(); it != effects.chips.end();) {
        DebrisChip& chip = *it;
        chip.life -= dt;
        if (chip.life <= 0.0f) {
            it = effects.chips.erase(it);
            continue;
        }
        if (!chip.settled) {
            chip.vy -= 22.0f * dt;
            const float drag = std::exp(-0.35f * dt);
            chip.vx *= drag;
            chip.vz *= drag;
            const float nextX = chip.x + chip.vx * dt;
            const float nextY = chip.y + chip.vy * dt;
            const float nextZ = chip.z + chip.vz * dt;
            const int below = topSolidBelow(
                chunks, static_cast<int>(std::floor(nextX)),
                static_cast<int>(std::floor(nextZ)),
                static_cast<int>(std::floor(chip.y)) + 1);
            const float floorY = below >= 0
                ? static_cast<float>(below) + 1.0f + chip.size * 0.5f : -1000.0f;
            chip.x = nextX;
            chip.z = nextZ;
            if (nextY <= floorY && chip.vy < 0.0f) {
                chip.y = floorY;
                if (std::fabs(chip.vy) > 3.0f) {
                    chip.vy = -chip.vy * 0.32f;
                    chip.vx *= 0.6f;
                    chip.vz *= 0.6f;
                    chip.spin *= 0.6f;
                } else {
                    chip.vy = 0.0f;
                    chip.settled = true;
                }
            } else {
                chip.y = nextY;
            }
            chip.angleX += chip.spin * dt;
            chip.angleY += chip.spin * 0.71f * dt;
        }
        ++it;
    }
    for (auto it = effects.puffs.begin(); it != effects.puffs.end();) {
        it->age += dt;
        if (it->age >= it->life) {
            it = effects.puffs.erase(it);
            continue;
        }
        const float drag = std::exp(-1.1f * dt);
        it->vx *= drag;
        it->vz *= drag;
        it->vy = it->vy * std::exp(-0.6f * dt) + 0.12f * dt;
        it->x += it->vx * dt;
        it->y += it->vy * dt;
        it->z += it->vz * dt;
        ++it;
    }
}

std::vector<float> buildEmergenceDebris(const EmergenceEffects& effects) {
    std::vector<float> vertices;
    vertices.reserve(effects.chips.size() * 36U * TerrainVertexStride);
    for (const DebrisChip& chip : effects.chips) {
        // Shrink away at the end of its life instead of popping out.
        const float size = chip.size * std::clamp(chip.life / 0.7f, 0.0f, 1.0f);
        if (size < 0.02f) continue;
        appendDebrisCube(vertices, {chip.x, chip.y, chip.z}, size, chip.angleX,
                         chip.angleY);
    }
    return vertices;
}

// Camera-facing, soft, translucent puffs. Several alpha tiers = several draws.
void drawEmergenceDust(GLuint program, EmergenceEffects& effects, Vec3 right, Vec3 up) {
    if (effects.puffs.empty() || effects.dust.vao == 0 || effects.dustTexture == 0) {
        return;
    }
    constexpr int Tiers = 5;
    std::array<std::vector<float>, Tiers> tiers;
    const Vec3 normal{0.0f, 1.0f, 0.0f};
    for (const DustPuff& puff : effects.puffs) {
        const float t = puff.age / puff.life;
        const float fadeIn = std::min(1.0f, puff.age / 0.30f);
        const float fadeOut = 1.0f - std::clamp((t - 0.40f) / 0.60f, 0.0f, 1.0f);
        const float alpha = fadeIn * fadeOut;
        if (alpha < 0.04f) continue;
        const std::size_t tier = static_cast<std::size_t>(
            std::clamp(static_cast<int>(alpha * Tiers), 0, Tiers - 1));
        const float s = puff.size * (1.0f + puff.growth * puff.age) * 0.5f;
        const Vec3 center{puff.x, puff.y, puff.z};
        const Vec3 a = center - right * s - up * s;
        const Vec3 b = center + right * s - up * s;
        const Vec3 c = center + right * s + up * s;
        const Vec3 d = center - right * s + up * s;
        auto& v = tiers[tier];
        appendVertex(v, a, 0.0f, 0.0f, normal, 0.0f);
        appendVertex(v, b, 1.0f, 0.0f, normal, 0.0f);
        appendVertex(v, c, 1.0f, 1.0f, normal, 0.0f);
        appendVertex(v, a, 0.0f, 0.0f, normal, 0.0f);
        appendVertex(v, c, 1.0f, 1.0f, normal, 0.0f);
        appendVertex(v, d, 0.0f, 1.0f, normal, 0.0f);
    }
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glDepthMask(GL_FALSE);
    glDisable(GL_CULL_FACE);
    const GLint fadeLocation = glGetUniformLocation(program, "effectFade");
    for (std::size_t tier = 0; tier < tiers.size(); ++tier) {
        if (tiers[tier].empty()) continue;
        glUniform1f(fadeLocation, 1.0f - (static_cast<float>(tier) + 0.5f) / Tiers);
        updateEffectMesh(effects.dust, tiers[tier]);
        drawEffectMesh(program, effects.dust, effects.dustTexture, false);
    }
    glUniform1f(fadeLocation, 0.0f);
    glEnable(GL_CULL_FACE);
    glDepthMask(GL_TRUE);
    glDisable(GL_BLEND);
}

'''

# ------------------------------------------------------------------ main loop
STATE_OLD = "    bool emergenceBegun = false;\n"
STATE_NEW = '''    bool emergenceBegun = false;
    veil_dim::EmergenceFrame emergenceFrame;
    float emergenceShake = 0.0f;
    float emergenceFov = 0.0f;
    float emergenceDustCarry = 0.0f;
    float emergencePebbleCarry = 0.0f;
    bool craterOpened = false;
'''

UPDATE_START = "            if (emergenceBegun && emergence.active()) {\n                const veil_dim::EmergenceFrame frame = emergence.advance(deltaTime);"
UPDATE_END = "            const bool introDone = emergenceBegun && !emergence.active();"
UPDATE_NEW = r'''            if (emergenceBegun) {
                updateEmergenceEffects(emergenceEffects, chunks, deltaTime);
            }
            if (emergenceBegun && emergence.active()) {
                const veil_dim::EmergenceFrame frame = emergence.advance(deltaTime);
                emergenceFrame = frame;
                creatureBody.y = static_cast<float>(creatureSpawn->y) + frame.riseOffset;
                creatureBody.vx = creatureBody.vy = creatureBody.vz = 0.0f;
                creatureBody.grounded = false;
                const Vec3 look = input.camera.forward();
                const Vec3 flat = normalize({look.x, 0.0f, look.z});
                const veil_dim::Listener listener{
                    input.camera.position.x, input.camera.position.y,
                    input.camera.position.z, flat.x, flat.z};
                const float groundTop = static_cast<float>(creatureGround) + 1.0f;

                if (frame.burst) {
                    breakEmergenceCrater(chunks, creatureX, creatureZ, seed,
                                         emergenceEffects);
                    craterOpened = true;
                }
                if (frame.finishedClimb) {
                    refillEmergenceShaft(chunks, creatureX, creatureZ, seed);
                }
                if (frame.playBreak) {
                    audio.play(veil_dim::SoundId::EmergenceBreak,
                               creatureBody.x, groundTop, creatureBody.z, listener);
                }
                if (frame.playScream) {
                    audio.play(veil_dim::SoundId::EmergenceScream,
                               creatureBody.x, groundTop, creatureBody.z, listener, 1.0f);
                }
                if (frame.playRoots) {
                    audio.play(veil_dim::SoundId::Roots, creatureBody.x,
                               groundTop - 1.0f, creatureBody.z, listener, 1.4f);
                }

                // Dust drifting up and hopping pebbles, rates set by the timeline.
                emergenceDustCarry += frame.dust * 15.0f * deltaTime;
                while (emergenceDustCarry >= 1.0f) {
                    emergenceDustCarry -= 1.0f;
                    emitEmergenceDust(emergenceEffects, groundTop,
                                      frame.underground ? 0.6f : 1.4f);
                }
                emergencePebbleCarry += frame.pebbles * deltaTime;
                while (emergencePebbleCarry >= 1.0f) {
                    emergencePebbleCarry -= 1.0f;
                    spawnEmergencePebble(emergenceEffects, seed);
                }

                // Limbs thrash while it climbs; it turns to face the player.
                creatureBrain.moveBlend = frame.thrash;
                creatureBrain.walkPhase += deltaTime * 11.0f * frame.thrash;
                if (!frame.underground) {
                    const float towardX = input.camera.position.x - creatureBody.x;
                    const float towardZ = input.camera.position.z - creatureBody.z;
                    const float wanted = std::atan2(towardX, towardZ) * 57.29578f;
                    const float turn = veil_dim::wrapDegrees(wanted - creatureBody.yawDegrees);
                    const float maxTurn = 260.0f * deltaTime;
                    creatureBody.yawDegrees = veil_dim::wrapDegrees(
                        creatureBody.yawDegrees + std::clamp(turn, -maxTurn, maxTurn));
                }
                audio.setWhisper(0.0f);
            }
'''

SHAKE_OLD = '''            Vec3 renderCameraPosition = input.camera.position;
            if (emergenceBegun && emergence.active()
                && emergence.elapsedTime() < 1.4f) {
                const float shakeFade = 1.0f - emergence.elapsedTime() / 1.4f;
                const float shake = 0.09f * shakeFade;
                renderCameraPosition.x += std::sin(currentTime * 31.0) * shake;
                renderCameraPosition.y += std::cos(currentTime * 27.0) * shake * 0.55f;
            }
'''
SHAKE_NEW = '''            Vec3 renderCameraPosition = input.camera.position;
            Vec3 renderCameraLook = input.camera.forward();
            if (emergenceBegun) {
                const bool running = emergence.active();
                emergenceShake += ((running ? emergenceFrame.shake : 0.0f) - emergenceShake)
                    * std::min(1.0f, 16.0f * deltaTime);
                emergenceFov += ((running ? emergenceFrame.fovKick : 0.0f) - emergenceFov)
                    * std::min(1.0f, 10.0f * deltaTime);
                if (emergenceShake > 0.0005f) {
                    const float st = static_cast<float>(currentTime);
                    renderCameraPosition.x += (std::sin(st * 31.0f)
                        + 0.5f * std::sin(st * 67.0f + 1.3f)) * emergenceShake;
                    renderCameraPosition.y += (std::cos(st * 27.0f)
                        + 0.5f * std::sin(st * 59.0f + 0.7f)) * emergenceShake * 0.7f;
                    renderCameraPosition.z += std::sin(st * 37.0f + 2.1f) * emergenceShake;
                    renderCameraLook.x += std::sin(st * 23.0f + 0.4f) * emergenceShake * 0.10f;
                    renderCameraLook.y += std::sin(st * 29.0f + 1.9f) * emergenceShake * 0.08f;
                }
            }
'''

PROJECTION_OLD = "perspective(\n                72.0f, static_cast<float>(width)"
PROJECTION_NEW = "perspective(\n                72.0f + emergenceFov, static_cast<float>(width)"

VIEW_OLD = "const Mat4 view = lookAt(renderCameraPosition,\n                                     renderCameraPosition + input.camera.forward());"
VIEW_NEW = "const Mat4 view = lookAt(renderCameraPosition,\n                                     renderCameraPosition + renderCameraLook);"

DRAW_START = "            if (emergenceBegun) {\n                drawEffectMesh(program, emergenceEffects.cracks,"
DRAW_END = "            const int creatureBlockX = static_cast<int>("
DRAW_NEW = '''            if (emergenceBegun) {
                // Cracks creep out while it rumbles; the inner ones are gone
                // once the crater opens.
                const float shown = emergence.active() ? emergenceFrame.crackProgress : 1.0f;
                const GLsizei visible = static_cast<GLsizei>(
                    shown * static_cast<float>(emergenceEffects.crackVertices)) / 3 * 3;
                const GLsizei firstCrack = craterOpened
                    ? emergenceEffects.crackInnerVertices : 0;
                drawEffectMesh(program, emergenceEffects.cracks,
                               loadTexture(veil_dim::Block::BlueVeinStone), true,
                               firstCrack, std::max(0, visible - firstCrack));
                updateEffectMesh(emergenceEffects.debris,
                                 buildEmergenceDebris(emergenceEffects));
                drawEffectMesh(program, emergenceEffects.debris,
                               loadTexture(veil_dim::Block::FracturedVeilstone), false);
            }

'''

DUST_OLD = "            if (currentTime - lastTitleUpdate > 0.25) {"
DUST_NEW = '''            if (emergenceBegun && !emergenceEffects.puffs.empty()) {
                const Vec3 forward = input.camera.forward();
                const Vec3 right = normalize(cross(forward, {0.0f, 1.0f, 0.0f}));
                const Vec3 up = cross(right, forward);
                drawEmergenceDust(program, emergenceEffects, right, up);
            }

            if (currentTime - lastTitleUpdate > 0.25) {'''

ANIM_STRUCT_OLD = "    float walkPhase;\n    float turnAmount;\n};"
ANIM_STRUCT_NEW = "    float walkPhase;\n    float turnAmount;\n    float scream{0.0f};\n};"
ANIM_UNIFORM_OLD = '    glUniform1f(glGetUniformLocation(program, "turnAmount"), anim.turnAmount);\n'
ANIM_UNIFORM_NEW = (ANIM_UNIFORM_OLD
                    + '    glUniform1f(glGetUniformLocation(program, "screamAmount"), anim.scream);\n')
ANIM_CALL_OLD = "creatureBrain.walkPhase, creatureTurnAmount});"
ANIM_CALL_NEW = ("creatureBrain.walkPhase, creatureTurnAmount,\n"
                 "                            emergence.active() ? emergenceFrame.scream : 0.0f});")

INIT_CALL_OLD = "            breakEmergenceSurface(chunks, creatureX, creatureZ, seed);\n"
CLEANUP_OLD = "    releaseEffectMesh(emergenceEffects.debris);\n"
CLEANUP_NEW = (CLEANUP_OLD + "    releaseEffectMesh(emergenceEffects.dust);\n"
               "    if (emergenceEffects.dustTexture != 0) {\n"
               "        glDeleteTextures(1, &emergenceEffects.dustTexture);\n"
               "    }\n")


def backup(path):
    dst = path.with_name(path.name + "." + TAG)
    if not dst.exists():
        shutil.copy2(path, dst)


def once(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"Anchor not found exactly once ({label}): {old.strip()[:70]!r}\n"
                         "VeilViewer.cpp changed since this script was written; "
                         "send me the file and I will adapt it.")
    return text.replace(old, new)


def between(text, start, end, new, label):
    if text.count(start) != 1 or text.count(end) != 1:
        raise SystemExit(f"Markers not found exactly once ({label}).\n"
                         "VeilViewer.cpp changed since this script was written; "
                         "send me the file and I will adapt it.")
    a = text.index(start)
    b = text.index(end)
    if b < a:
        raise SystemExit(f"Markers out of order ({label}).")
    return text[:a] + new + text[b:]


def main():
    for p in (VIEWER, TIMELINE):
        if not p.exists():
            raise SystemExit(f"Run from the project root. Missing {p}")

    text = VIEWER.read_text(encoding="utf-8")
    if "updateEmergenceEffects" in text:
        print("Viewer already patched.")
    else:
        backup(VIEWER)
        text = once(text, V_UNIFORM_OLD, V_UNIFORM_NEW, "scream uniform")
        text = once(text, V_ANIM_OLD, V_ANIM_NEW, "scream animation")
        text = once(text, F_UNIFORM_OLD, F_UNIFORM_NEW, "fade uniform")
        text = once(text, F_COLOR_OLD, F_COLOR_NEW, "fragment alpha")
        text = between(text, "struct DebrisChip {", "struct ChunkEntry {",
                       STRUCTS_NEW, "structs")
        text = between(text, "void initializeEmergenceEffects(", "void updateEffectMesh(",
                       INIT_NEW, "init effects")
        text = once(text, DRAW_SIG_OLD, DRAW_SIG_NEW, "drawEffectMesh signature")
        text = once(text, DRAW_CALL_OLD, DRAW_CALL_NEW, "drawEffectMesh draw")
        text = between(text, "bool removeEmergenceBlock(", "void acceptGeneratedChunks(",
                       CRATER_NEW, "crater")
        text = once(text, STATE_OLD, STATE_NEW, "state")
        text = between(text, UPDATE_START, UPDATE_END, UPDATE_NEW, "update loop")
        text = once(text, SHAKE_OLD, SHAKE_NEW, "camera shake")
        text = once(text, PROJECTION_OLD, PROJECTION_NEW, "fov")
        text = once(text, VIEW_OLD, VIEW_NEW, "view")
        text = between(text, DRAW_START, DRAW_END, DRAW_NEW, "effects draw")
        text = once(text, DUST_OLD, DUST_NEW, "dust draw")
        text = once(text, ANIM_STRUCT_OLD, ANIM_STRUCT_NEW, "anim struct")
        text = once(text, ANIM_UNIFORM_OLD, ANIM_UNIFORM_NEW, "anim uniform")
        text = once(text, ANIM_CALL_OLD, ANIM_CALL_NEW, "anim call")
        text = once(text, INIT_CALL_OLD, "", "old crater call")
        text = once(text, CLEANUP_OLD, CLEANUP_NEW, "cleanup")
        VIEWER.write_text(text, encoding="utf-8")

    backup(TIMELINE)
    TIMELINE.write_text(TIMELINE_HPP, encoding="utf-8")

    TESTS.mkdir(exist_ok=True)
    (TESTS / "VeilCreatureEmergenceTests.cpp").write_text(TEST_CPP, encoding="utf-8")
    if CMAKE.exists():
        cmake = CMAKE.read_text(encoding="utf-8")
        if "the_veil_emergence_tests" not in cmake:
            backup(CMAKE)
            CMAKE.write_text(cmake.rstrip("\n") + "\n" + CMAKE_APPEND, encoding="utf-8")

    print("Done. Rebuild and run the viewer.")


if __name__ == "__main__":
    main()
