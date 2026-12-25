#!/usr/bin/env python3
"""Adds physics + inspection keys (F/V/R/E) for the Alien_Roots creature."""
import shutil
from pathlib import Path

ROOT = Path("custom/dimension/TheVeil")
SRC = ROOT / "src"
TESTS = ROOT / "tests"
VIEWER = SRC / "VeilViewer.cpp"
CMAKE = ROOT / "CMakeLists.txt"
TAG = "before_veil_physics"

PHYSICS_HPP = r'''#pragma once

// Simple AABB physics for Veil creatures. No OpenGL; header-only.
// (x, y, z) is the centre of the feet. Unloaded chunks should read as solid.

#include <algorithm>
#include <cmath>
#include <functional>

namespace veil_dim {

struct CreatureBody {
    float x{0.0f};
    float y{0.0f};
    float z{0.0f};
    float vx{0.0f};
    float vy{0.0f};
    float vz{0.0f};
    float width{1.0f};
    float height{3.0f};
    float yawDegrees{0.0f};
    bool grounded{false};
    bool blocked{false};
};

using SolidQuery = std::function<bool(int, int, int)>;

namespace detail {

constexpr float Gravity = 28.0f;
constexpr float MaxFallSpeed = 55.0f;
constexpr float MoveStep = 0.05f;

inline bool overlapsSolid(const CreatureBody& b, const SolidQuery& solid) {
    const float half = b.width * 0.5f;
    const float eps = 0.001f;
    const int x0 = static_cast<int>(std::floor(b.x - half));
    const int x1 = static_cast<int>(std::floor(b.x + half - eps));
    const int y0 = static_cast<int>(std::floor(b.y));
    const int y1 = static_cast<int>(std::floor(b.y + b.height - eps));
    const int z0 = static_cast<int>(std::floor(b.z - half));
    const int z1 = static_cast<int>(std::floor(b.z + half - eps));
    for (int y = y0; y <= y1; ++y)
        for (int z = z0; z <= z1; ++z)
            for (int x = x0; x <= x1; ++x)
                if (solid(x, y, z)) return true;
    return false;
}

// Moves along one axis in small steps. Returns true if a block stopped it
// (the body is left at the last free position).
inline bool moveAxis(CreatureBody& b, float CreatureBody::* coordinate,
                     float delta, const SolidQuery& solid) {
    if (delta == 0.0f) return false;
    const int steps = std::max(1,
        static_cast<int>(std::ceil(std::fabs(delta) / MoveStep)));
    const float each = delta / static_cast<float>(steps);
    for (int i = 0; i < steps; ++i) {
        b.*coordinate += each;
        if (overlapsSolid(b, solid)) {
            b.*coordinate -= each;
            return true;
        }
    }
    return false;
}

}  // namespace detail

inline void stepBody(CreatureBody& b, float dt, const SolidQuery& solid) {
    dt = std::min(dt, 0.05f);
    b.blocked = false;

    // Pushed out of a block (e.g. spawned inside terrain): rise until free.
    for (int i = 0; i < 64 && detail::overlapsSolid(b, solid); ++i) b.y += 1.0f;

    // Horizontal movement, with automatic 1-block step-up.
    auto slide = [&](float CreatureBody::* coordinate, float& velocity) {
        const float delta = velocity * dt;
        if (delta == 0.0f) return;
        if (!detail::moveAxis(b, coordinate, delta, solid)) return;
        if (b.grounded) {
            const float oldY = b.y;
            b.y += 1.0f;
            if (!detail::overlapsSolid(b, solid)
                && !detail::moveAxis(b, coordinate, delta, solid)) {
                return;  // climbed the step
            }
            b.y = oldY;
        }
        velocity = 0.0f;
        b.blocked = true;
    };
    slide(&CreatureBody::x, b.vx);
    slide(&CreatureBody::z, b.vz);

    // Vertical movement.
    b.vy = std::max(b.vy - detail::Gravity * dt, -detail::MaxFallSpeed);
    const float dy = b.vy * dt;
    const bool hit = detail::moveAxis(b, &CreatureBody::y, dy, solid);
    b.grounded = false;
    if (hit) {
        if (dy < 0.0f) {
            b.grounded = true;
            b.y = std::floor(b.y + 0.001f);  // rest exactly on the block top
        }
        b.vy = 0.0f;
    }

    // Friction.
    const float damp = std::exp(-(b.grounded ? 6.0f : 0.4f) * dt);
    b.vx *= damp;
    b.vz *= damp;
}

}  // namespace veil_dim
'''

TEST_CPP = r'''#include "VeilCreaturePhysics.hpp"

#include <cmath>
#include <iostream>

using namespace veil_dim;

namespace {
int failures = 0;
void check(bool ok, const char* what) {
    if (!ok) {
        std::cerr << "FAIL: " << what << '\n';
        ++failures;
    }
}

CreatureBody makeBody() {
    CreatureBody b;
    b.x = 0.5f;
    b.y = 20.0f;
    b.z = 0.5f;
    b.width = 1.2f;
    b.height = 3.0f;
    return b;
}
}  // namespace

int main() {
    {
        const SolidQuery floor = [](int, int y, int) { return y < 10; };
        CreatureBody b = makeBody();
        for (int i = 0; i < 200; ++i) stepBody(b, 0.02f, floor);
        check(b.grounded, "lands on the floor");
        check(std::fabs(b.y - 10.0f) < 0.01f, "rests on top of the floor");
    }
    {
        const SolidQuery wall = [](int x, int y, int) {
            return y < 10 || (x >= 5 && y < 13);
        };
        CreatureBody b = makeBody();
        for (int i = 0; i < 100; ++i) stepBody(b, 0.02f, wall);
        for (int i = 0; i < 300; ++i) {
            b.vx = 6.0f;
            stepBody(b, 0.02f, wall);
        }
        check(b.x + b.width * 0.5f <= 5.01f, "stopped by a 3-block wall");
    }
    {
        const SolidQuery step = [](int x, int y, int) {
            return y < 10 || (x >= 5 && y < 11);
        };
        CreatureBody b = makeBody();
        for (int i = 0; i < 100; ++i) stepBody(b, 0.02f, step);
        for (int i = 0; i < 300; ++i) {
            b.vx = 3.0f;
            stepBody(b, 0.02f, step);
        }
        check(b.x > 6.5f, "climbs a 1-block step");
        check(std::fabs(b.y - 11.0f) < 0.01f, "stands on the step");
    }
    if (failures == 0) std::cout << "Creature physics tests passed.\n";
    return failures == 0 ? 0 : 1;
}
'''

SHADER_UNIFORMS_OLD = "uniform mat4 view;\nout vec2 fragmentUv;"
SHADER_UNIFORMS_NEW = ("uniform mat4 view;\nuniform vec3 modelOffset;\n"
                       "uniform float modelYaw;\nout vec2 fragmentUv;")

SHADER_MAIN_OLD = ("    fragmentNormal = normal;\n"
                   "    gl_Position = projection * view * vec4(position, 1.0);")
SHADER_MAIN_NEW = '''    float c = cos(modelYaw);
    float s = sin(modelYaw);
    vec3 rotated = vec3(c * position.x + s * position.z, position.y,
                        -s * position.x + c * position.z);
    fragmentNormal = vec3(c * normal.x + s * normal.z, normal.y,
                          -s * normal.x + c * normal.z);
    gl_Position = projection * view * vec4(rotated + modelOffset, 1.0);'''

STRUCT_OLD = "    GLuint texture{0};\n    GLsizei vertexCount{0};\n};"
STRUCT_NEW = ("    GLuint texture{0};\n    GLsizei vertexCount{0};\n"
              "    float width{1.0f};\n    float height{3.0f};\n};")

SIG_OLD = "Creature loadCreature(const std::string& path, Vec3 feet, float heightBlocks) {"
SIG_NEW = "Creature loadCreature(const std::string& path, float heightBlocks) {"

BAKE_OLD = '''    // Bake the world position into the vertices (the shader has no model matrix).
    for (std::size_t i = 0; i + 7 < mesh.vertices.size(); i += 8) {
        mesh.vertices[i] += feet.x;
        mesh.vertices[i + 1] += feet.y;
        mesh.vertices[i + 2] += feet.z;
    }

'''

COUNT_OLD = "    creature.vertexCount = static_cast<GLsizei>(mesh.vertices.size() / VertexStride);"
COUNT_NEW = COUNT_OLD + '''

    // Collision box from the mesh size (average of its X and Z extent).
    float halfX = 0.0f;
    float halfZ = 0.0f;
    for (std::size_t i = 0; i + 7 < mesh.vertices.size(); i += 8) {
        halfX = std::max(halfX, std::fabs(mesh.vertices[i]));
        halfZ = std::max(halfZ, std::fabs(mesh.vertices[i + 2]));
    }
    creature.width = std::clamp(halfX + halfZ, 0.6f, 2.4f);
    creature.height = heightBlocks;'''

DRAW_HEAD_OLD = ("void drawCreature(GLuint program, const Creature& creature) {\n"
                 "    if (creature.vao == 0 || creature.vertexCount <= 0) return;\n")
DRAW_HEAD_NEW = '''bool creatureWireframe = false;

void drawCreature(GLuint program, const Creature& creature, Vec3 position,
                  float yawDegrees) {
    if (creature.vao == 0 || creature.vertexCount <= 0) return;
    glUniform3f(glGetUniformLocation(program, "modelOffset"),
                position.x, position.y, position.z);
    glUniform1f(glGetUniformLocation(program, "modelYaw"),
                yawDegrees * Pi / 180.0f);
    if (creatureWireframe) glPolygonMode(GL_FRONT_AND_BACK, GL_LINE);
'''

DRAW_TAIL_OLD = ("    glDrawArrays(GL_TRIANGLES, 0, creature.vertexCount);\n"
                 "    glEnable(GL_CULL_FACE);\n")
DRAW_TAIL_NEW = '''    glDrawArrays(GL_TRIANGLES, 0, creature.vertexCount);
    glEnable(GL_CULL_FACE);
    glPolygonMode(GL_FRONT_AND_BACK, GL_FILL);
    // Terrain and water draw with no model transform.
    glUniform3f(glGetUniformLocation(program, "modelOffset"), 0.0f, 0.0f, 0.0f);
    glUniform1f(glGetUniformLocation(program, "modelYaw"), 0.0f);
'''

LOAD_OLD = '''    Creature alienRoots = loadCreature(
        std::string(VEIL_MODEL_DIR) + "/alien_roots.json",
        {static_cast<float>(creatureX) + 0.5f,
         static_cast<float>(creatureGround) + 1.0f,
         static_cast<float>(creatureZ) + 0.5f},
        3.0f);'''
LOAD_NEW = '''    Creature alienRoots = loadCreature(
        std::string(VEIL_MODEL_DIR) + "/alien_roots.json", 3.0f);
    veil_dim::CreatureBody creatureBody;
    creatureBody.x = static_cast<float>(creatureX) + 0.5f;
    creatureBody.y = static_cast<float>(creatureGround) + 6.0f;  // drops to the ground
    creatureBody.z = static_cast<float>(creatureZ) + 0.5f;
    creatureBody.width = alienRoots.width;
    creatureBody.height = alienRoots.height;
    bool keyFWas = false;
    bool keyVWas = false;
    bool keyRWas = false;
    bool keyEWas = false;'''

UPDATE_OLD = "        updateCamera(window, input, deltaTime);\n"
UPDATE_NEW = UPDATE_OLD + '''
        // --- Creature: inspection keys (F focus, V wireframe, R drop, E shove) ---
        {
            auto justPressed = [&](int key, bool& was) {
                const bool down = glfwGetKey(window, key) == GLFW_PRESS;
                const bool fired = down && !was;
                was = down;
                return fired;
            };
            const Vec3 look = input.camera.forward();
            const Vec3 flat = normalize({look.x, 0.0f, look.z});
            if (justPressed(GLFW_KEY_F, keyFWas)) {
                const Vec3 center{creatureBody.x,
                                  creatureBody.y + creatureBody.height * 0.5f,
                                  creatureBody.z};
                input.camera.position =
                    center - look * std::max(6.0f, creatureBody.height * 2.5f);
            }
            if (justPressed(GLFW_KEY_V, keyVWas)) creatureWireframe = !creatureWireframe;
            if (justPressed(GLFW_KEY_R, keyRWas)) {
                creatureBody.x = input.camera.position.x + flat.x * 8.0f;
                creatureBody.z = input.camera.position.z + flat.z * 8.0f;
                creatureBody.y = input.camera.position.y + 2.0f;
                creatureBody.vx = creatureBody.vy = creatureBody.vz = 0.0f;
            }
            if (justPressed(GLFW_KEY_E, keyEWas)) {
                creatureBody.vx += flat.x * 14.0f;
                creatureBody.vz += flat.z * 14.0f;
                creatureBody.vy += 4.0f;
            }

            // Physics: only while the chunk under the creature is loaded.
            const int bodyChunkX = floorDivide(
                static_cast<int>(std::floor(creatureBody.x)), veil_dim::Chunk::Size);
            const int bodyChunkZ = floorDivide(
                static_cast<int>(std::floor(creatureBody.z)), veil_dim::Chunk::Size);
            const ChunkEntry* bodyChunk = findChunk(chunks, bodyChunkX, bodyChunkZ);
            if (bodyChunk != nullptr && bodyChunk->chunk != nullptr) {
                const veil_dim::SolidQuery solid = [&chunks](int bx, int by, int bz) {
                    if (by < 0) return true;
                    if (by >= veil_dim::Chunk::Height) return false;
                    const int cx = floorDivide(bx, veil_dim::Chunk::Size);
                    const int cz = floorDivide(bz, veil_dim::Chunk::Size);
                    const ChunkEntry* entry = findChunk(chunks, cx, cz);
                    if (entry == nullptr || entry->chunk == nullptr) return true;
                    const veil_dim::Block block = entry->chunk->get(
                        bx - cx * veil_dim::Chunk::Size, by,
                        bz - cz * veil_dim::Chunk::Size);
                    return block != veil_dim::Block::Air
                        && !veil_dim::isLiquid(block) && !veil_dim::isPlant(block);
                };
                veil_dim::stepBody(creatureBody, deltaTime, solid);
            }
        }
'''

CALL_OLD = "drawCreature(program, alienRoots);"
CALL_NEW = ("drawCreature(program, alienRoots,\n"
            "                       {creatureBody.x, creatureBody.y, creatureBody.z},\n"
            "                       creatureBody.yawDegrees);")

CMAKE_OLD = "add_test(NAME the_veil_tests COMMAND the_veil_tests)"
CMAKE_NEW = CMAKE_OLD + '''

add_executable(the_veil_creature_tests tests/VeilCreaturePhysicsTests.cpp)
target_link_libraries(the_veil_creature_tests PRIVATE the_veil)
target_compile_options(the_veil_creature_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_creature_tests COMMAND the_veil_creature_tests)'''


def backup(path: Path) -> None:
    dst = path.with_name(path.name + "." + TAG)
    if not dst.exists():
        shutil.copy2(path, dst)


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if text.count(old) != 1:
        raise SystemExit(f"Anchor not found exactly once ({label}). "
                         "Did you run apply_theveil_creature.py first?")
    return text.replace(old, new)


def main() -> None:
    for p in (VIEWER, CMAKE):
        if not p.exists():
            raise SystemExit(f"Run from the project root. Missing {p}")

    (SRC / "VeilCreaturePhysics.hpp").write_text(PHYSICS_HPP, encoding="utf-8")
    TESTS.mkdir(exist_ok=True)
    (TESTS / "VeilCreaturePhysicsTests.cpp").write_text(TEST_CPP, encoding="utf-8")

    text = VIEWER.read_text(encoding="utf-8")
    if "VeilCreaturePhysics.hpp" not in text:
        backup(VIEWER)
        text = replace_once(text, '#include "VeilMesh.hpp"',
                            '#include "VeilMesh.hpp"\n#include "VeilCreaturePhysics.hpp"',
                            "include")
        text = replace_once(text, SHADER_UNIFORMS_OLD, SHADER_UNIFORMS_NEW, "shader uniforms")
        text = replace_once(text, SHADER_MAIN_OLD, SHADER_MAIN_NEW, "shader main")
        text = replace_once(text, STRUCT_OLD, STRUCT_NEW, "creature struct")
        text = replace_once(text, SIG_OLD, SIG_NEW, "loader signature")
        text = replace_once(text, BAKE_OLD, "", "bake loop")
        text = replace_once(text, COUNT_OLD, COUNT_NEW, "extents")
        text = replace_once(text, DRAW_HEAD_OLD, DRAW_HEAD_NEW, "draw head")
        text = replace_once(text, DRAW_TAIL_OLD, DRAW_TAIL_NEW, "draw tail")
        text = replace_once(text, LOAD_OLD, LOAD_NEW, "load")
        text = replace_once(text, UPDATE_OLD, UPDATE_NEW, "frame update")
        text = replace_once(text, CALL_OLD, CALL_NEW, "draw call")
        VIEWER.write_text(text, encoding="utf-8")
    else:
        print("Viewer already patched.")

    cmake = CMAKE.read_text(encoding="utf-8")
    if "the_veil_creature_tests" not in cmake:
        backup(CMAKE)
        CMAKE.write_text(replace_once(cmake, CMAKE_OLD, CMAKE_NEW, "cmake"),
                         encoding="utf-8")

    print("Done. Keys: F focus, V wireframe, R drop in front, E shove.")


if __name__ == "__main__":
    main()
