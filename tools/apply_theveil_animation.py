#!/usr/bin/env python3
"""Adds wander AI + procedural vertex animation to the Alien_Roots creature."""
import shutil
from pathlib import Path

ROOT = Path("custom/dimension/TheVeil")
SRC = ROOT / "src"
TESTS = ROOT / "tests"
VIEWER = SRC / "VeilViewer.cpp"
CMAKE = ROOT / "CMakeLists.txt"
TAG = "before_veil_animation"

AI_HPP = r'''#pragma once

// Wander / watch behaviour for Veil creatures. No OpenGL; header-only.
// Heading convention: yaw 0 faces +Z, yaw 90 faces +X (dx = sin, dz = cos).

#include "VeilCreaturePhysics.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace veil_dim {

struct CreatureBrain {
    enum class State { Idle, Walk };

    State state{State::Idle};
    float timer{1.5f};
    float targetYaw{0.0f};
    float turnCooldown{0.0f};
    float walkSpeed{1.8f};
    float watchRange{20.0f};  // idle creature turns to face the player within this range
    float moveBlend{0.0f};    // 0 = standing, 1 = walking (smoothed, for animation)
    float walkPhase{0.0f};    // grows with distance walked (for animation)
    std::uint64_t rng{0x2545F4914F6CDD1DULL};

    void seed(std::uint64_t value) {
        rng = value != 0 ? value : 0x2545F4914F6CDD1DULL;
    }

    float random01() {
        rng ^= rng >> 12;
        rng ^= rng << 25;
        rng ^= rng >> 27;
        const std::uint64_t mixed = rng * 0x2545F4914F6CDD1DULL;
        return static_cast<float>(mixed >> 40) / 16777216.0f;
    }

    float range(float low, float high) { return low + (high - low) * random01(); }
};

inline float wrapDegrees(float angle) {
    while (angle > 180.0f) angle -= 360.0f;
    while (angle <= -180.0f) angle += 360.0f;
    return angle;
}

// True if there is ground within 3 blocks below the spot just ahead.
inline bool groundAhead(const CreatureBody& body, const SolidQuery& solid) {
    const float radians = body.yawDegrees * 3.14159265f / 180.0f;
    const float reach = body.width * 0.5f + 0.8f;
    const int bx = static_cast<int>(std::floor(body.x + std::sin(radians) * reach));
    const int bz = static_cast<int>(std::floor(body.z + std::cos(radians) * reach));
    const int by = static_cast<int>(std::floor(body.y));
    for (int drop = 0; drop <= 3; ++drop) {
        if (solid(bx, by - 1 - drop, bz)) return true;
    }
    return false;
}

inline void thinkCreature(CreatureBrain& brain, CreatureBody& body, float dt,
                          float playerX, float playerZ, const SolidQuery& solid) {
    constexpr float RadToDeg = 57.29578f;
    dt = std::min(dt, 0.05f);
    brain.timer -= dt;
    brain.turnCooldown = std::max(0.0f, brain.turnCooldown - dt);

    const float toPlayerX = playerX - body.x;
    const float toPlayerZ = playerZ - body.z;
    const float playerDistance =
        std::sqrt(toPlayerX * toPlayerX + toPlayerZ * toPlayerZ);

    float turnRate = 160.0f;
    if (brain.state == CreatureBrain::State::Idle) {
        turnRate = 70.0f;  // slow, deliberate turn
        if (playerDistance < brain.watchRange && playerDistance > 0.5f) {
            brain.targetYaw = std::atan2(toPlayerX, toPlayerZ) * RadToDeg;
        }
        if (brain.timer <= 0.0f) {
            brain.state = CreatureBrain::State::Walk;
            brain.targetYaw = brain.range(-180.0f, 180.0f);
            brain.timer = brain.range(3.0f, 7.0f);
        }
    } else {
        if (brain.turnCooldown <= 0.0f && (body.blocked || !groundAhead(body, solid))) {
            brain.targetYaw = wrapDegrees(body.yawDegrees + brain.range(100.0f, 230.0f));
            brain.turnCooldown = 0.7f;
        }
        if (brain.timer <= 0.0f) {
            brain.state = CreatureBrain::State::Idle;
            brain.timer = brain.range(1.5f, 4.0f);
        }
    }

    // Turn smoothly toward the target heading.
    const float difference = wrapDegrees(brain.targetYaw - body.yawDegrees);
    const float maxTurn = turnRate * dt;
    body.yawDegrees = wrapDegrees(
        body.yawDegrees + std::clamp(difference, -maxTurn, maxTurn));

    // Walk only when roughly facing the way it wants to go.
    const bool walking = brain.state == CreatureBrain::State::Walk
        && std::fabs(difference) < 40.0f && brain.turnCooldown < 0.5f;
    if (body.grounded) {
        const float radians = body.yawDegrees * 3.14159265f / 180.0f;
        const float speed = walking ? brain.walkSpeed : 0.0f;
        const float blend = std::min(1.0f, 8.0f * dt);
        body.vx += (std::sin(radians) * speed - body.vx) * blend;
        body.vz += (std::cos(radians) * speed - body.vz) * blend;
    }

    const float horizontalSpeed = std::sqrt(body.vx * body.vx + body.vz * body.vz);
    const float wanted = horizontalSpeed > 0.3f ? 1.0f : 0.0f;
    brain.moveBlend += (wanted - brain.moveBlend) * std::min(1.0f, 4.0f * dt);
    brain.walkPhase += horizontalSpeed * dt * 2.2f;
}

}  // namespace veil_dim
'''

AI_TEST = r'''#include "VeilCreatureAI.hpp"

#include <cmath>
#include <iostream>

using namespace veil_dim;

int main() {
    // A 21x21 platform with nothing around it: the creature must wander
    // without ever walking off the edge.
    const SolidQuery platform = [](int x, int y, int z) {
        return y < 10 && x >= -10 && x <= 10 && z >= -10 && z <= 10;
    };
    CreatureBody body;
    body.x = 0.5f;
    body.y = 10.0f;
    body.z = 0.5f;
    body.width = 1.2f;
    body.height = 3.0f;
    CreatureBrain brain;
    brain.seed(12345);

    float lowest = body.y;
    float travelled = 0.0f;
    float lastX = body.x;
    float lastZ = body.z;
    for (int i = 0; i < 3000; ++i) {  // 60 simulated seconds
        thinkCreature(brain, body, 0.02f, 500.0f, 500.0f, platform);
        stepBody(body, 0.02f, platform);
        lowest = std::min(lowest, body.y);
        travelled += std::hypot(body.x - lastX, body.z - lastZ);
        lastX = body.x;
        lastZ = body.z;
    }

    int failures = 0;
    if (lowest < 9.99f) {
        std::cerr << "FAIL: walked off the platform (lowest y " << lowest << ")\n";
        ++failures;
    }
    if (travelled < 3.0f) {
        std::cerr << "FAIL: barely moved (" << travelled << " blocks)\n";
        ++failures;
    }
    if (failures == 0) {
        std::cout << "Creature AI tests passed (walked " << travelled << " blocks).\n";
    }
    return failures == 0 ? 0 : 1;
}
'''

# ---------------------------------------------------------------- shader
SHADER_IN_OLD = "layout (location = 0) in vec3 position;"
SHADER_IN_NEW = "layout (location = 0) in vec3 positionIn;"

SHADER_MAIN_OLD = "void main() {\n    fragmentUv = uv;\n"
SHADER_MAIN_NEW = '''uniform float animTime;
uniform float animAmount;
uniform float walkBlend;
uniform float walkPhase;
uniform float modelHeight;

// Procedural "skeleton-less" animation: the mesh is one rigid piece, so the
// vertices are bent by height. animAmount is 0 for terrain (no change).
vec3 animatePosition(vec3 pos) {
    if (animAmount <= 0.0) return pos;
    float h = clamp(pos.y / max(modelHeight, 0.001), 0.0, 1.0);
    float w = h * h;
    float t = animTime;
    vec3 p = pos;
    // breathing
    p.xz *= 1.0 + 0.03 * sin(t * 1.6);
    p.y *= 1.0 + 0.02 * sin(t * 1.6 + 1.0);
    // slow sway, stronger toward the top
    p.x += sin(t * 1.3 + pos.z * 0.9 + pos.y * 0.7) * 0.12 * w;
    p.z += cos(t * 1.1 + pos.x * 0.9 + pos.y * 0.7) * 0.12 * w;
    // restless tips
    float wr = 0.04 + 0.05 * walkBlend;
    p.x += sin(t * 3.1 + pos.y * 5.0 + pos.z * 3.0) * wr * h;
    p.z += cos(t * 2.7 + pos.y * 5.0 + pos.x * 3.0) * wr * h;
    // walking: lean forward and ripple the lower roots like crawling legs
    p.z += walkBlend * 0.28 * w;
    p.y += max(sin(walkPhase * 2.0 + pos.x * 2.5 - pos.z * 2.5), 0.0)
         * 0.22 * walkBlend * (1.0 - h);
    p.y += 0.04 * sin(walkPhase * 4.0) * walkBlend;
    return p;
}

void main() {
    vec3 position = animatePosition(positionIn);
    fragmentUv = uv;
'''

# ---------------------------------------------------------------- C++ side
INCLUDE_OLD = '#include "VeilCreaturePhysics.hpp"'
INCLUDE_NEW = INCLUDE_OLD + '\n#include "VeilCreatureAI.hpp"'

WIRE_OLD = "bool creatureWireframe = false;\n"
WIRE_NEW = '''bool creatureWireframe = false;

// Added to the body's heading when drawing. If the creature walks sideways or
// backwards, set this to 90, 180 or -90.
constexpr float CreatureModelYawOffset = 0.0f;

struct CreatureAnim {
    float time;
    float walkBlend;
    float walkPhase;
};
'''

SIG_OLD = ("void drawCreature(GLuint program, const Creature& creature, Vec3 position,\n"
           "                  float yawDegrees) {")
SIG_NEW = ("void drawCreature(GLuint program, const Creature& creature, Vec3 position,\n"
           "                  float yawDegrees, const CreatureAnim& anim) {")

YAW_OLD = "                yawDegrees * Pi / 180.0f);\n"
YAW_NEW = '''                (yawDegrees + CreatureModelYawOffset) * Pi / 180.0f);
    glUniform1f(glGetUniformLocation(program, "animAmount"), 1.0f);
    glUniform1f(glGetUniformLocation(program, "animTime"), anim.time);
    glUniform1f(glGetUniformLocation(program, "walkBlend"), anim.walkBlend);
    glUniform1f(glGetUniformLocation(program, "walkPhase"), anim.walkPhase);
    glUniform1f(glGetUniformLocation(program, "modelHeight"), creature.height);
'''

RESET_OLD = '    glUniform1f(glGetUniformLocation(program, "modelYaw"), 0.0f);\n'
RESET_NEW = RESET_OLD + '    glUniform1f(glGetUniformLocation(program, "animAmount"), 0.0f);\n'

KEYS_OLD = "    bool keyEWas = false;"
KEYS_NEW = '''    bool keyEWas = false;
    bool keyNWas = false;
    bool creatureAiEnabled = true;
    veil_dim::CreatureBrain creatureBrain;
    creatureBrain.seed(seed ^ 0x9E3779B97F4A7C15ULL);'''

TOGGLE_OLD = "            if (justPressed(GLFW_KEY_V, keyVWas)) creatureWireframe = !creatureWireframe;\n"
TOGGLE_NEW = TOGGLE_OLD + '''            if (justPressed(GLFW_KEY_N, keyNWas)) {
                creatureAiEnabled = !creatureAiEnabled;
                std::cout << "Creature AI " << (creatureAiEnabled ? "on" : "off") << '\\n';
            }
'''

STEP_OLD = "veil_dim::stepBody(creatureBody, deltaTime, solid);"
STEP_NEW = '''if (creatureAiEnabled) {
                    veil_dim::thinkCreature(creatureBrain, creatureBody, deltaTime,
                                            input.camera.position.x,
                                            input.camera.position.z, solid);
                }
                veil_dim::stepBody(creatureBody, deltaTime, solid);'''

CALL_OLD = ("drawCreature(program, alienRoots,\n"
            "                       {creatureBody.x, creatureBody.y, creatureBody.z},\n"
            "                       creatureBody.yawDegrees);")
CALL_NEW = ("drawCreature(program, alienRoots,\n"
            "                       {creatureBody.x, creatureBody.y, creatureBody.z},\n"
            "                       creatureBody.yawDegrees,\n"
            "                       {static_cast<float>(currentTime), creatureBrain.moveBlend,\n"
            "                        creatureBrain.walkPhase});")

CMAKE_OLD = "add_test(NAME the_veil_creature_tests COMMAND the_veil_creature_tests)"
CMAKE_NEW = CMAKE_OLD + '''

add_executable(the_veil_creature_ai_tests tests/VeilCreatureAITests.cpp)
target_link_libraries(the_veil_creature_ai_tests PRIVATE the_veil)
target_compile_options(the_veil_creature_ai_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_creature_ai_tests COMMAND the_veil_creature_ai_tests)'''


def backup(path: Path) -> None:
    dst = path.with_name(path.name + "." + TAG)
    if not dst.exists():
        shutil.copy2(path, dst)


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if text.count(old) != 1:
        raise SystemExit(f"Anchor not found exactly once ({label}). "
                         "Did you run the creature and physics scripts first?")
    return text.replace(old, new)


def main() -> None:
    for p in (VIEWER, CMAKE):
        if not p.exists():
            raise SystemExit(f"Run from the project root. Missing {p}")

    (SRC / "VeilCreatureAI.hpp").write_text(AI_HPP, encoding="utf-8")
    TESTS.mkdir(exist_ok=True)
    (TESTS / "VeilCreatureAITests.cpp").write_text(AI_TEST, encoding="utf-8")

    text = VIEWER.read_text(encoding="utf-8")
    if "VeilCreatureAI.hpp" in text:
        print("Viewer already patched.")
    else:
        backup(VIEWER)
        text = replace_once(text, INCLUDE_OLD, INCLUDE_NEW, "include")
        text = replace_once(text, SHADER_IN_OLD, SHADER_IN_NEW, "shader input")
        text = replace_once(text, SHADER_MAIN_OLD, SHADER_MAIN_NEW, "shader main")
        text = replace_once(text, WIRE_OLD, WIRE_NEW, "anim struct")
        text = replace_once(text, SIG_OLD, SIG_NEW, "draw signature")
        text = replace_once(text, YAW_OLD, YAW_NEW, "draw uniforms")
        text = replace_once(text, RESET_OLD, RESET_NEW, "uniform reset")
        text = replace_once(text, KEYS_OLD, KEYS_NEW, "brain state")
        text = replace_once(text, TOGGLE_OLD, TOGGLE_NEW, "N key")
        text = replace_once(text, STEP_OLD, STEP_NEW, "think call")
        text = replace_once(text, CALL_OLD, CALL_NEW, "draw call")
        VIEWER.write_text(text, encoding="utf-8")

    cmake = CMAKE.read_text(encoding="utf-8")
    if "the_veil_creature_ai_tests" not in cmake:
        backup(CMAKE)
        CMAKE.write_text(replace_once(cmake, CMAKE_OLD, CMAKE_NEW, "cmake"),
                         encoding="utf-8")

    print("Done. N toggles the creature AI. Rebuild and run the viewer.")


if __name__ == "__main__":
    main()
