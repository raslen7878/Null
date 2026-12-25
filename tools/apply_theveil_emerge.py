#!/usr/bin/env python3
"""Adds the 'bursts out of the ground' sequence to the Alien_Roots creature."""
import re
import shutil
from pathlib import Path

ROOT = Path("custom/dimension/TheVeil")
SRC = ROOT / "src"
TESTS = ROOT / "tests"
VIEWER = SRC / "VeilViewer.cpp"
CMAKE = ROOT / "CMakeLists.txt"
SOUNDS = SRC / "VeilCreatureSounds.hpp"
AUDIO = SRC / "VeilAudio.hpp"
CHUNK = SRC / "VeilChunk.hpp"
TAG = "before_veil_emerge"

EMERGE_HPP = r'''#pragma once

// Timeline of the creature bursting out of the ground. No OpenGL; header-only.
// Dormant (buried, hidden) -> Rumble 1.5 s (shaking, creaking) -> Burst 1.2 s
// (ground breaks, it rises) -> Scream 1.8 s -> Done (normal behaviour).

#include <algorithm>
#include <cmath>

namespace veil_dim {

struct EmergeSequence {
    enum class Stage { Dormant, Rumble, Burst, Scream, Done };

    static constexpr float RumbleTime = 1.5f;
    static constexpr float BurstTime = 1.2f;
    static constexpr float ScreamTime = 1.8f;

    struct Frame {
        float feetY{0.0f};
        bool visible{false};
        bool controlling{true};   // true: AI and physics must stay off
        bool breakGround{false};  // fires once
        bool fillShaft{false};    // fires once, when it reaches the surface
        bool playRoots{false};
        bool playEmerge{false};   // fires once
        float shake{0.0f};        // camera shake amplitude in blocks
        float thrash{0.0f};       // 0..1 leg animation while climbing
    };

    Stage stage{Stage::Dormant};
    float triggerRange{22.0f};

    void arm(float standingY, float buriedBlocks) {
        stage = Stage::Dormant;
        timer = 0.0f;
        standY = standingY;
        buried = buriedBlocks;
    }

    void trigger() {
        if (stage != Stage::Dormant) return;
        stage = Stage::Rumble;
        timer = 0.0f;
        rootsTimer = 0.2f;
    }

    Frame update(float dt, float distance) {
        dt = std::min(dt, 0.05f);
        Frame f;
        f.feetY = standY - buried;
        const float closeness = std::clamp(1.0f - distance / 45.0f, 0.2f, 1.0f);
        if (stage == Stage::Dormant && distance < triggerRange) trigger();

        switch (stage) {
        case Stage::Dormant:
            break;
        case Stage::Rumble: {
            timer += dt;
            const float u = std::min(timer / RumbleTime, 1.0f);
            f.shake = (0.015f + 0.075f * u * u) * closeness;
            rootsTimer -= dt;
            if (rootsTimer <= 0.0f) {
                f.playRoots = true;
                rootsTimer = 0.5f - 0.3f * u;
            }
            if (timer >= RumbleTime) {
                stage = Stage::Burst;
                timer = 0.0f;
                f.breakGround = true;
                f.playEmerge = true;
            }
            break;
        }
        case Stage::Burst: {
            timer += dt;
            const float u = std::min(timer / BurstTime, 1.0f);
            const float inv = 1.0f - u;
            const float ease = 1.0f - inv * inv * inv;
            f.feetY = standY - buried + buried * ease;
            f.visible = true;
            f.shake = 0.20f * closeness;
            f.thrash = 1.0f - 0.4f * u;
            if (timer >= BurstTime) {
                stage = Stage::Scream;
                timer = 0.0f;
                f.fillShaft = true;
                f.feetY = standY;
            }
            break;
        }
        case Stage::Scream: {
            timer += dt;
            const float u = std::min(timer / ScreamTime, 1.0f);
            f.feetY = standY;
            f.visible = true;
            f.shake = 0.26f * closeness * (1.0f - 0.75f * u);
            if (timer >= ScreamTime) stage = Stage::Done;
            break;
        }
        case Stage::Done:
            f.feetY = standY;
            f.visible = true;
            f.controlling = false;
            break;
        }
        return f;
    }

private:
    float timer{0.0f};
    float rootsTimer{0.2f};
    float standY{0.0f};
    float buried{5.0f};
};

}  // namespace veil_dim
'''

EMERGE_TEST = r'''#include "VeilCreatureEmerge.hpp"

#include <iostream>

using namespace veil_dim;

int main() {
    int failures = 0;
    auto check = [&](bool ok, const char* what) {
        if (!ok) { std::cerr << "FAIL: " << what << '\n'; ++failures; }
    };

    {
        EmergeSequence s;
        s.arm(20.0f, 5.0f);
        bool anyVisible = false;
        bool released = false;
        for (int i = 0; i < 500; ++i) {  // 10 s, player far away
            const auto f = s.update(0.02f, 100.0f);
            anyVisible = anyVisible || f.visible;
            released = released || !f.controlling;
        }
        check(!anyVisible && !released, "stays buried while the player is far");
        check(s.stage == EmergeSequence::Stage::Dormant, "still dormant");
    }
    {
        EmergeSequence s;
        s.arm(20.0f, 5.0f);
        int breaks = 0, fills = 0, emerges = 0, roots = 0;
        float prevY = -1.0e9f, maxShake = 0.0f, doneAt = -1.0f, lastY = 0.0f;
        bool visibleBeforeBreak = false;
        bool monotonic = true;
        for (int i = 0; i < 400; ++i) {
            const auto f = s.update(0.02f, 10.0f);
            if (f.breakGround) ++breaks;
            if (f.fillShaft) ++fills;
            if (f.playEmerge) ++emerges;
            if (f.playRoots) ++roots;
            if (breaks == 0 && f.visible) visibleBeforeBreak = true;
            if (f.feetY < prevY - 1.0e-4f) monotonic = false;
            prevY = f.feetY;
            lastY = f.feetY;
            maxShake = std::max(maxShake, f.shake);
            if (!f.controlling && doneAt < 0.0f) doneAt = static_cast<float>(i) * 0.02f;
        }
        check(breaks == 1, "ground breaks exactly once");
        check(fills == 1, "shaft is refilled exactly once");
        check(emerges == 1, "emerge sound plays exactly once");
        check(roots >= 3, "roots creak while the ground shakes");
        check(!visibleBeforeBreak, "hidden until the ground breaks");
        check(monotonic, "it only ever rises");
        check(std::fabs(lastY - 20.0f) < 1.0e-3f, "ends standing on the surface");
        check(maxShake > 0.1f, "camera shakes hard");
        check(doneAt > 4.3f && doneAt < 4.8f, "sequence lasts about 4.5 s");
    }
    {
        EmergeSequence s;
        s.arm(20.0f, 5.0f);
        s.update(0.02f, 10.0f);
        check(s.stage == EmergeSequence::Stage::Rumble, "starts when the player is near");
    }
    if (failures == 0) std::cout << "Creature emerge tests passed.\n";
    return failures == 0 ? 0 : 1;
}
'''

HELPERS = r'''// ---------------------------------------------------------------- emergence
struct DebrisParticle {
    float x, y, z;
    float vx, vy, vz;
    float yaw;
    float spin;
    float life;
    GLuint texture;
};

struct DebrisMesh {
    GLuint vao{0};
    GLuint vbo{0};
    GLsizei vertexCount{0};
};

constexpr std::size_t MaxDebris = 220;

float debrisRandom() {
    static std::uint32_t state = 0x1234ABCDu;
    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    return static_cast<float>(state & 0xFFFFFFu) / 16777216.0f;
}

DebrisMesh createDebrisMesh() {
    DebrisMesh mesh;
    std::vector<float> vertices;
    for (const Face& face : Faces) appendFace(vertices, face, 0, 0, 0);
    constexpr std::size_t stride = static_cast<std::size_t>(VertexStride);
    for (std::size_t i = 0; i + stride <= vertices.size(); i += stride) {
        for (std::size_t k = 0; k < 3; ++k) {
            vertices[i + k] = (vertices[i + k] - 0.5f) * 0.3f;
        }
    }
    glGenVertexArrays(1, &mesh.vao);
    glGenBuffers(1, &mesh.vbo);
    glBindVertexArray(mesh.vao);
    glBindBuffer(GL_ARRAY_BUFFER, mesh.vbo);
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                 vertices.data(), GL_STATIC_DRAW);
    const GLsizei bytes = VertexStride * static_cast<GLsizei>(sizeof(float));
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, bytes, nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, bytes,
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, bytes,
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(2);
    glBindVertexArray(0);
    mesh.vertexCount = static_cast<GLsizei>(vertices.size() / stride);
    return mesh;
}

void releaseDebrisMesh(DebrisMesh& mesh) {
    if (mesh.vbo != 0) glDeleteBuffers(1, &mesh.vbo);
    if (mesh.vao != 0) glDeleteVertexArrays(1, &mesh.vao);
    mesh = {};
}

bool isSolidForDebris(veil_dim::Block block) {
    return block != veil_dim::Block::Air && !veil_dim::isLiquid(block)
        && !veil_dim::isPlant(block);
}

// False when the chunk is not loaded.
bool blockInLoadedChunks(std::vector<ChunkEntry>& chunks, int bx, int by, int bz,
                         veil_dim::Block& block) {
    block = veil_dim::Block::Air;
    if (by < 0 || by >= veil_dim::Chunk::Height) return true;
    const int cx = floorDivide(bx, veil_dim::Chunk::Size);
    const int cz = floorDivide(bz, veil_dim::Chunk::Size);
    ChunkEntry* entry = findChunk(chunks, cx, cz);
    if (entry == nullptr || entry->chunk == nullptr) return false;
    block = entry->chunk->get(bx - cx * veil_dim::Chunk::Size, by,
                              bz - cz * veil_dim::Chunk::Size);
    return true;
}

// y of the first free block above the highest solid block, scanning down.
bool findStandHeight(std::vector<ChunkEntry>& chunks, int bx, int bz, int fromY,
                     int& standY) {
    for (int y = std::min(fromY, veil_dim::Chunk::Height - 2); y >= 2; --y) {
        veil_dim::Block block = veil_dim::Block::Air;
        if (!blockInLoadedChunks(chunks, bx, y, bz, block)) return false;
        if (block == veil_dim::Block::Air || veil_dim::isPlant(block)) continue;
        if (veil_dim::isLiquid(block)) return false;
        standY = y + 1;
        return true;
    }
    return false;
}

void markAroundDirty(std::vector<ChunkEntry>& chunks,
                     const std::set<std::pair<int, int>>& touched) {
    constexpr int offsets[5][2] = {{0, 0}, {-1, 0}, {1, 0}, {0, -1}, {0, 1}};
    for (const auto& cell : touched) {
        for (const auto& offset : offsets) {
            ChunkEntry* entry = findChunk(chunks, cell.first + offset[0],
                                          cell.second + offset[1]);
            if (entry != nullptr && entry->chunk != nullptr) entry->meshDirty = true;
        }
    }
}

// Shaft (where it rises) goes deep; a ragged crater one block deep surrounds it.
void breakGroundAround(std::vector<ChunkEntry>& chunks, int centerX, int centerZ,
                       int standY, float shaftRadius, int shaftDepth,
                       std::vector<DebrisParticle>& debris) {
    constexpr float CraterRadius = 3.8f;
    std::set<std::pair<int, int>> touched;
    const int reach = static_cast<int>(std::ceil(CraterRadius));
    for (int dz = -reach; dz <= reach; ++dz) {
        for (int dx = -reach; dx <= reach; ++dx) {
            const float r = std::sqrt(static_cast<float>(dx * dx + dz * dz));
            if (r > CraterRadius) continue;
            const bool shaft = r <= shaftRadius;
            if (!shaft && r > 2.4f && debrisRandom() < (r - 2.4f) / 1.4f) continue;
            const int bx = centerX + dx;
            const int bz = centerZ + dz;
            const int cx = floorDivide(bx, veil_dim::Chunk::Size);
            const int cz = floorDivide(bz, veil_dim::Chunk::Size);
            ChunkEntry* entry = findChunk(chunks, cx, cz);
            if (entry == nullptr || entry->chunk == nullptr) continue;
            const int lx = bx - cx * veil_dim::Chunk::Size;
            const int lz = bz - cz * veil_dim::Chunk::Size;
            const int lowest = std::max(2, shaft ? standY - shaftDepth : standY - 1);
            bool changed = false;
            const float ox = r > 0.05f ? static_cast<float>(dx) / r : 0.0f;
            const float oz = r > 0.05f ? static_cast<float>(dz) / r : 0.0f;
            for (int y = std::min(standY + 2, veil_dim::Chunk::Height - 2); y >= lowest; --y) {
                const veil_dim::Block block = entry->chunk->get(lx, y, lz);
                if (block == veil_dim::Block::Air || veil_dim::isLiquid(block)) continue;
                entry->chunk->@SETTER@(lx, y, lz, veil_dim::Block::Air);
                changed = true;
                if (veil_dim::isPlant(block) || debris.size() >= MaxDebris) continue;
                if (debrisRandom() > (y >= standY - 1 ? 0.7f : 0.12f)) continue;
                const GLuint texture = loadTexture(block);
                if (texture == 0) continue;
                const float speed = 2.5f + debrisRandom() * 5.5f;
                debris.push_back({static_cast<float>(bx) + 0.5f,
                                  static_cast<float>(y) + 0.5f,
                                  static_cast<float>(bz) + 0.5f,
                                  ox * speed + (debrisRandom() - 0.5f) * 2.0f,
                                  4.0f + debrisRandom() * 8.0f,
                                  oz * speed + (debrisRandom() - 0.5f) * 2.0f,
                                  debrisRandom() * 6.28f,
                                  (debrisRandom() - 0.5f) * 20.0f,
                                  7.0f + debrisRandom() * 5.0f,
                                  texture});
            }
            if (changed) touched.insert({cx, cz});
        }
    }
    markAroundDirty(chunks, touched);
}

// Puts ground back under its feet so it can stand and walk out of the crater.
void fillShaft(std::vector<ChunkEntry>& chunks, int centerX, int centerZ, int standY,
               float shaftRadius, int shaftDepth, veil_dim::Block block) {
    if (block == veil_dim::Block::Air) return;
    std::set<std::pair<int, int>> touched;
    const int reach = static_cast<int>(std::ceil(shaftRadius));
    for (int dz = -reach; dz <= reach; ++dz) {
        for (int dx = -reach; dx <= reach; ++dx) {
            if (std::sqrt(static_cast<float>(dx * dx + dz * dz)) > shaftRadius) continue;
            const int bx = centerX + dx;
            const int bz = centerZ + dz;
            const int cx = floorDivide(bx, veil_dim::Chunk::Size);
            const int cz = floorDivide(bz, veil_dim::Chunk::Size);
            ChunkEntry* entry = findChunk(chunks, cx, cz);
            if (entry == nullptr || entry->chunk == nullptr) continue;
            const int lx = bx - cx * veil_dim::Chunk::Size;
            const int lz = bz - cz * veil_dim::Chunk::Size;
            for (int y = std::max(2, standY - shaftDepth); y <= standY - 1; ++y) {
                entry->chunk->@SETTER@(lx, y, lz, block);
            }
            touched.insert({cx, cz});
        }
    }
    markAroundDirty(chunks, touched);
}

void updateDebris(std::vector<ChunkEntry>& chunks, std::vector<DebrisParticle>& debris,
                  float dt) {
    dt = std::min(dt, 0.05f);
    auto isFree = [&chunks](float x, float y, float z) {
        veil_dim::Block block = veil_dim::Block::Air;
        if (!blockInLoadedChunks(chunks, static_cast<int>(std::floor(x)),
                                 static_cast<int>(std::floor(y)),
                                 static_cast<int>(std::floor(z)), block)) {
            return false;
        }
        return !isSolidForDebris(block);
    };
    for (auto it = debris.begin(); it != debris.end();) {
        it->life -= dt;
        if (it->life <= 0.0f) {
            it = debris.erase(it);
            continue;
        }
        it->vy -= 24.0f * dt;
        const float nx = it->x + it->vx * dt;
        const float ny = it->y + it->vy * dt;
        const float nz = it->z + it->vz * dt;
        if (isFree(nx, it->y, it->z)) it->x = nx; else it->vx = -it->vx * 0.3f;
        if (isFree(it->x, it->y, nz)) it->z = nz; else it->vz = -it->vz * 0.3f;
        if (isFree(it->x, ny, it->z)) {
            it->y = ny;
        } else if (it->vy < 0.0f) {
            it->vy = std::fabs(it->vy) > 2.5f ? -it->vy * 0.3f : 0.0f;
            it->vx *= 0.7f;
            it->vz *= 0.7f;
            it->spin *= 0.6f;
        } else {
            it->vy = 0.0f;
        }
        it->yaw += it->spin * dt;
        ++it;
    }
}

void drawDebris(GLuint program, const std::vector<DebrisParticle>& debris,
                const DebrisMesh& mesh) {
    if (mesh.vao == 0 || debris.empty()) return;
    const GLint offsetLocation = glGetUniformLocation(program, "modelOffset");
    const GLint yawLocation = glGetUniformLocation(program, "modelYaw");
    glUniform1i(glGetUniformLocation(program, "isWater"), 0);
    glActiveTexture(GL_TEXTURE0);
    glBindVertexArray(mesh.vao);
    glDisable(GL_CULL_FACE);
    for (const auto& p : debris) {
        glUniform3f(offsetLocation, p.x, p.y, p.z);
        glUniform1f(yawLocation, p.yaw);
        glBindTexture(GL_TEXTURE_2D, p.texture);
        glDrawArrays(GL_TRIANGLES, 0, mesh.vertexCount);
    }
    glEnable(GL_CULL_FACE);
    glBindVertexArray(0);
    glUniform3f(offsetLocation, 0.0f, 0.0f, 0.0f);
    glUniform1f(yawLocation, 0.0f);
}

'''

STATE = r'''

    // --- Emerging from the ground ---
    veil_dim::EmergeSequence emerge;
    bool emergeArmed = false;
    bool emergeVisible = false;
    int emergeStandY = 0;
    int emergeDepth = 5;
    float emergeShaftRadius = 1.6f;
    veil_dim::Block emergePedestal = veil_dim::Block::Air;
    bool keyGWas = false;
    bool keyHWas = false;
    bool cameraShakeEnabled = true;
    float cameraShake = 0.0f;
    std::vector<DebrisParticle> debris;
    DebrisMesh debrisMesh = createDebrisMesh();
    auto armEmerge = [&](int standY) {
        emergeStandY = standY;
        emergeDepth = static_cast<int>(std::ceil(alienRoots.height + 1.5f));
        emergeShaftRadius = std::clamp(alienRoots.width * 0.5f + 0.5f, 1.2f, 2.2f);
        emerge.arm(static_cast<float>(standY), static_cast<float>(emergeDepth));
        emergeArmed = true;
    };'''

LOGIC = r'''// --- Emerge from the ground (G: bury it ahead of you and trigger it) ---
            if (justPressed(GLFW_KEY_H, keyHWas)) {
                cameraShakeEnabled = !cameraShakeEnabled;
                std::cout << "Camera shake " << (cameraShakeEnabled ? "on" : "off") << '\n';
            }
            if (!emergeArmed) {
                int groundY = 0;
                if (findStandHeight(chunks, static_cast<int>(std::floor(creatureBody.x)),
                                    static_cast<int>(std::floor(creatureBody.z)),
                                    creatureGround + 4, groundY)) {
                    armEmerge(groundY);
                }
            }
            if (justPressed(GLFW_KEY_G, keyGWas)) {
                const int gx = static_cast<int>(std::floor(input.camera.position.x + flat.x * 12.0f));
                const int gz = static_cast<int>(std::floor(input.camera.position.z + flat.z * 12.0f));
                int groundY = 0;
                if (findStandHeight(chunks, gx, gz,
                                    static_cast<int>(input.camera.position.y), groundY)) {
                    creatureBody.x = static_cast<float>(gx) + 0.5f;
                    creatureBody.z = static_cast<float>(gz) + 0.5f;
                    armEmerge(groundY);
                    emerge.trigger();
                    stalker = veil_dim::StalkerBrain{};
                    creatureBrain.state = veil_dim::CreatureBrain::State::Idle;
                } else {
                    std::cout << "No solid, dry ground 12 blocks ahead (or chunk not loaded).\n";
                }
            }

            const float emergeDx = input.camera.position.x - creatureBody.x;
            const float emergeDz = input.camera.position.z - creatureBody.z;
            bool sequenceActive = true;
            float targetShake = 0.0f;
            emergeVisible = false;
            if (emergeArmed) {
                const veil_dim::EmergeSequence::Frame emergeFrame = emerge.update(
                    deltaTime, std::sqrt(emergeDx * emergeDx + emergeDz * emergeDz));
                sequenceActive = emergeFrame.controlling;
                emergeVisible = emergeFrame.visible;
                targetShake = emergeFrame.shake;
                const int centerX = static_cast<int>(std::floor(creatureBody.x));
                const int centerZ = static_cast<int>(std::floor(creatureBody.z));
                if (emergeFrame.breakGround) {
                    veil_dim::Block pedestal = veil_dim::Block::Air;
                    blockInLoadedChunks(chunks, centerX, emergeStandY - 1, centerZ, pedestal);
                    emergePedestal = isSolidForDebris(pedestal) ? pedestal
                                                                 : veil_dim::Block::Air;
                    breakGroundAround(chunks, centerX, centerZ, emergeStandY,
                                      emergeShaftRadius, emergeDepth, debris);
                }
                if (emergeFrame.fillShaft) {
                    fillShaft(chunks, centerX, centerZ, emergeStandY, emergeShaftRadius,
                              emergeDepth, emergePedestal);
                }
                const veil_dim::Listener emergeListener{
                    input.camera.position.x, input.camera.position.y,
                    input.camera.position.z, flat.x, flat.z};
                if (emergeFrame.playRoots) {
                    audio.play(veil_dim::SoundId::Roots, creatureBody.x,
                               creatureBody.y + 1.0f, creatureBody.z, emergeListener, 1.5f);
                }
                if (emergeFrame.playEmerge) {
                    audio.play(veil_dim::SoundId::Emerge, creatureBody.x,
                               creatureBody.y + 2.0f, creatureBody.z, emergeListener);
                }
                if (sequenceActive) {
                    creatureBody.y = emergeFrame.feetY;
                    creatureBody.vx = creatureBody.vy = creatureBody.vz = 0.0f;
                    creatureBody.grounded = false;
                    creatureBody.blocked = false;
                    creatureBrain.moveBlend = emergeFrame.thrash;
                    creatureBrain.walkPhase += deltaTime * 7.0f * emergeFrame.thrash;
                    if (emergeFrame.visible) {
                        creatureBody.yawDegrees = std::atan2(emergeDx, emergeDz) * 57.29578f;
                    }
                    audio.setWhisper(0.0f);
                }
            }
            cameraShake += (targetShake - cameraShake) * std::min(1.0f, 10.0f * deltaTime);
            updateDebris(chunks, debris, deltaTime);

            // Physics: only while the chunk under the creature is loaded.'''

VIEW_REPLACEMENT = r'''Vec3 shakeEye = input.camera.position;
            Vec3 shakeTarget = input.camera.position + input.camera.forward();
            if (cameraShakeEnabled && cameraShake > 0.001f) {
                const float st = static_cast<float>(currentTime);
                shakeEye = shakeEye + Vec3{std::sin(st * 57.0f), std::sin(st * 73.0f + 1.7f),
                                           std::sin(st * 61.0f + 4.1f)} * cameraShake;
                shakeTarget = shakeTarget + Vec3{std::sin(st * 67.0f + 2.0f),
                                                 std::sin(st * 51.0f + 0.6f),
                                                 std::sin(st * 83.0f)} * (cameraShake * 0.3f);
            }
            const Mat4 view = lookAt(shakeEye, shakeTarget);'''

VIEW_RE = re.compile(
    r"const Mat4 view = lookAt\(\s*input\.camera\.position,\s*"
    r"input\.camera\.position \+ input\.camera\.forward\(\)\);")

CMAKE_OLD = ("add_test(NAME the_veil_creature_sound_tests "
             "COMMAND the_veil_creature_sound_tests)")
CMAKE_NEW = CMAKE_OLD + '''

add_executable(the_veil_creature_emerge_tests tests/VeilCreatureEmergeTests.cpp)
target_link_libraries(the_veil_creature_emerge_tests PRIVATE the_veil)
target_compile_options(the_veil_creature_emerge_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_creature_emerge_tests COMMAND the_veil_creature_emerge_tests)'''


def backup(path):
    dst = path.with_name(path.name + "." + TAG)
    if not dst.exists():
        shutil.copy2(path, dst)


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"Anchor not found exactly once ({label}). "
                         "Run the previous Veil creature scripts first.")
    return text.replace(old, new)


def find_setter():
    if not CHUNK.exists():
        raise SystemExit(f"Missing {CHUNK}")
    text = CHUNK.read_text(encoding="utf-8")
    for match in re.finditer(r"\bvoid\s+(set\w*)\s*\(([^)]*)\)", text):
        params = match.group(2)
        if "Block" in params and params.count(",") == 3:
            return match.group(1)
    raise SystemExit(
        "VeilChunk.hpp has no method like set(int x, int y, int z, Block block).\n"
        "Paste VeilChunk.hpp in the chat and I will adapt the script.")


def main():
    for p in (VIEWER, CMAKE, SOUNDS, AUDIO):
        if not p.exists():
            raise SystemExit(f"Run from the project root. Missing {p}")
    setter = find_setter()
    print("Using Chunk::" + setter + "(x, y, z, block) to break blocks.")

    (SRC / "VeilCreatureEmerge.hpp").write_text(EMERGE_HPP, encoding="utf-8")
    TESTS.mkdir(exist_ok=True)
    (TESTS / "VeilCreatureEmergeTests.cpp").write_text(EMERGE_TEST, encoding="utf-8")

    sounds = SOUNDS.read_text(encoding="utf-8")
    if "Emerge" not in sounds:
        backup(SOUNDS)
        SOUNDS.write_text(replace_once(sounds, "Thump, Count", "Thump, Emerge, Count",
                                       "SoundId enum"), encoding="utf-8")
    audio = AUDIO.read_text(encoding="utf-8")
    if '"emerge"' not in audio:
        backup(AUDIO)
        old = '    {"thump", 1, 1.0f, 70.0f},\n'
        AUDIO.write_text(replace_once(audio, old,
                                      old + '    {"emerge", 1, 1.0f, 140.0f},\n',
                                      "sound profiles"), encoding="utf-8")

    text = VIEWER.read_text(encoding="utf-8")
    if "VeilCreatureEmerge.hpp" in text:
        print("Viewer already patched.")
    else:
        backup(VIEWER)
        text = replace_once(text, '#include "VeilAudio.hpp"',
                            '#include "VeilAudio.hpp"\n#include "VeilCreatureEmerge.hpp"',
                            "include")
        text = replace_once(text, "bool insideViewRadius(",
                            HELPERS.replace("@SETTER@", setter) + "bool insideViewRadius(",
                            "helpers")
        text = replace_once(text, "const int creatureX = spawn.x + 6;",
                            "const int creatureX = spawn.x + 30;", "creature x")
        text = replace_once(text, "const int creatureZ = spawn.z + 6;",
                            "const int creatureZ = spawn.z + 30;", "creature z")
        anchor = "soundTracker.seed(seed ^ 0xC2B2AE3D27D4EB4FULL);"
        text = replace_once(text, anchor, anchor + STATE, "state")
        text = replace_once(text,
                            "// Physics: only while the chunk under the creature is loaded.",
                            LOGIC, "emerge logic")
        text = replace_once(text,
                            "if (bodyChunk != nullptr && bodyChunk->chunk != nullptr) {",
                            "if (!sequenceActive && bodyChunk != nullptr\n"
                            "                && bodyChunk->chunk != nullptr) {",
                            "physics condition")
        text, count = VIEW_RE.subn(lambda _m: VIEW_REPLACEMENT, text)
        if count != 1:
            raise SystemExit("Could not find the camera view matrix line.")
        text = replace_once(text, "drawCreature(program, alienRoots,",
                            "drawDebris(program, debris, debrisMesh);\n"
                            "            if (emergeVisible) drawCreature(program, alienRoots,",
                            "draw")
        text = replace_once(text, "releaseCreature(alienRoots);",
                            "releaseDebrisMesh(debrisMesh);\n    releaseCreature(alienRoots);",
                            "cleanup")
        VIEWER.write_text(text, encoding="utf-8")

    cmake = CMAKE.read_text(encoding="utf-8")
    if "the_veil_creature_emerge_tests" not in cmake:
        backup(CMAKE)
        CMAKE.write_text(replace_once(cmake, CMAKE_OLD, CMAKE_NEW, "cmake"),
                         encoding="utf-8")

    print("Done. Now run tools/generate_veil_emerge_sound.py, rebuild and run.")


if __name__ == "__main__":
    main()
