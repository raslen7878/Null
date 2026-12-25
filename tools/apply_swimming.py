#!/usr/bin/env python3
"""SWIMMING: water physics in Player + underwater fog in main.cpp.

Usage: python3 tools/apply_swimming.py   (project root; apply_water_gen.py first)
Idempotent; makes *.before_swimming backups first.
"""
import shutil
import sys
from pathlib import Path

MARK = "SWIMMING"

EDITS = {
    "src/Player.hpp": [
        ("    bool jumpedThisFrame() const { return jumpedThisFrameFlag; }\n",
         "    bool jumpedThisFrame() const { return jumpedThisFrameFlag; }\n"
         "    // SWIMMING\n"
         "    bool inWater() const { return inWaterFlag; }\n"
         "    bool headUnderwater() const { return headUnderwaterFlag; }\n"),
        ("    Vec3 impulseVelocity{0.0f, 0.0f, 0.0f};\n",
         "    Vec3 impulseVelocity{0.0f, 0.0f, 0.0f};\n"
         "    bool inWaterFlag{false};          // SWIMMING\n"
         "    bool headUnderwaterFlag{false};\n"
         "    bool waterAt(const World& world, float y) const;\n"),
    ],
    "src/Player.cpp": [
        ("constexpr float CollisionEpsilon = 0.0001f;\n",
         "constexpr float CollisionEpsilon = 0.0001f;\n"
         "// SWIMMING\n"
         "constexpr float WaterSpeedFactor = 0.6f;   // horizontal speed in water\n"
         "constexpr float SwimUpSpeed = 3.5f;\n"
         "constexpr float SinkSpeed = 2.0f;\n"
         "constexpr float WaterExitSpeed = 8.0f;     // hop out onto the shore\n"),
        ("    const float speed = WalkSpeed\n"
         "        * (glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS ? SprintMultiplier : 1.0f);\n",
         "    // SWIMMING: feet/chest and eyes are tested separately.\n"
         "    inWaterFlag = waterAt(world, feetPosition.y + 0.4f)\n"
         "        || waterAt(world, feetPosition.y + 1.0f);\n"
         "    headUnderwaterFlag = waterAt(world, feetPosition.y + EyeHeight);\n"
         "    const bool sprinting = !inWaterFlag\n"
         "        && glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;\n"
         "    const float speed = WalkSpeed * (sprinting ? SprintMultiplier : 1.0f)\n"
         "        * (inWaterFlag ? WaterSpeedFactor : 1.0f);\n"),
        ("    moveAxis(world, 0, moveX);\n    moveAxis(world, 2, moveZ);\n",
         "    const bool blockedX = moveAxis(world, 0, moveX);\n"
         "    const bool blockedZ = moveAxis(world, 2, moveZ);\n"),
        ("    if (glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS && grounded) {\n",
         "    const bool spaceDown = glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS;\n"
         "    if (spaceDown && grounded && !inWaterFlag) {\n"),
        ("    movementVelocity.y = std::max(movementVelocity.y - Gravity * dt, -MaximumFallSpeed);\n",
         "    if (inWaterFlag) {\n"
         "        // SWIMMING: no gravity; the speed eases towards swimming up or sinking.\n"
         "        fallDistance = 0.0f;\n"
         "        const float target = spaceDown ? SwimUpSpeed : -SinkSpeed;\n"
         "        const float rate = spaceDown ? 6.0f : 3.0f;\n"
         "        movementVelocity.y += (target - movementVelocity.y) * std::min(1.0f, rate * dt);\n"
         "        if (spaceDown && !headUnderwaterFlag && (blockedX || blockedZ)) {\n"
         "            movementVelocity.y = WaterExitSpeed;   // climb out onto the shore\n"
         "        }\n"
         "    } else {\n"
         "        movementVelocity.y = std::max(movementVelocity.y - Gravity * dt, -MaximumFallSpeed);\n"
         "    }\n"),
        ("void Player::addImpulse(Vec3 impulse) {",
         "bool Player::waterAt(const World& world, float y) const {\n"
         "    // SWIMMING\n"
         "    Block block = Block::Air;\n"
         "    return world.tryGetBlockAtWorld(static_cast<int>(std::floor(feetPosition.x)),\n"
         "                                    static_cast<int>(std::floor(y)),\n"
         "                                    static_cast<int>(std::floor(feetPosition.z)), block)\n"
         "        && block == Block::Water;\n"
         "}\n\n"
         "void Player::addImpulse(Vec3 impulse) {"),
    ],
    "src/main.cpp": [
        ("        if (playerUpdated && player.isGrounded()) {\n            const Vec3 movement",
         "        if (playerUpdated && player.isGrounded() && !player.inWater()) {   // SWIMMING\n"
         "            const Vec3 movement"),
        ("            glClearColor(skyColors.horizon[0], skyColors.horizon[1],\n"
         "                         skyColors.horizon[2], 1.0f);\n",
         "            // SWIMMING: blue fog and no sky while the eyes are under water.\n"
         "            const bool underwater = player.headUnderwater();\n"
         "            const float waterLight = std::max(lighting.brightness, 0.30f);\n"
         "            const float underwaterFog[3] = {0.08f * waterLight, 0.24f * waterLight,\n"
         "                                            0.52f * waterLight};\n"
         "            if (underwater) {\n"
         "                glClearColor(underwaterFog[0], underwaterFog[1], underwaterFog[2], 1.0f);\n"
         "            } else {\n"
         "                glClearColor(skyColors.horizon[0], skyColors.horizon[1],\n"
         "                             skyColors.horizon[2], 1.0f);\n"
         "            }\n"),
        ("            skyRenderer.draw(camera.position, camera.forward(), fieldOfView,",
         "            if (!underwater) skyRenderer.draw(camera.position, camera.forward(), fieldOfView,"),
        ("            glUniform3f(glGetUniformLocation(program, \"fogColor\"),\n"
         "                        skyColors.horizon[0], skyColors.horizon[1],\n"
         "                        skyColors.horizon[2]);\n",
         "            glUniform3f(glGetUniformLocation(program, \"fogColor\"),\n"
         "                        underwater ? underwaterFog[0] : skyColors.horizon[0],\n"
         "                        underwater ? underwaterFog[1] : skyColors.horizon[1],\n"
         "                        underwater ? underwaterFog[2] : skyColors.horizon[2]);\n"),
        ("            glUniform1f(glGetUniformLocation(program, \"fogStart\"),\n"
         "                        renderDistance * 0.55f);\n"
         "            glUniform1f(glGetUniformLocation(program, \"fogEnd\"),\n"
         "                        renderDistance - 6.0f);\n"
         "            world.draw();\n",
         "            const float fogNear = underwater ? 1.0f : renderDistance * 0.55f;\n"
         "            const float fogFar = underwater ? 28.0f : renderDistance - 6.0f;\n"
         "            glUniform1f(glGetUniformLocation(program, \"fogStart\"), fogNear);\n"
         "            glUniform1f(glGetUniformLocation(program, \"fogEnd\"), fogFar);\n"
         "            world.draw();\n"),
        ("                glUniform1f(glGetUniformLocation(program, \"fogStart\"), renderDistance * 0.55f);\n"
         "                glUniform1f(glGetUniformLocation(program, \"fogEnd\"), renderDistance - 6.0f);\n",
         "                glUniform1f(glGetUniformLocation(program, \"fogStart\"), fogNear);\n"
         "                glUniform1f(glGetUniformLocation(program, \"fogEnd\"), fogFar);\n"),
    ],
}


def main():
    texts = {}
    for name in EDITS:
        path = Path(name)
        if not path.exists():
            print("ERROR: missing", name, "(run from the project root)")
            return 1
        texts[name] = path.read_text()
    if any(MARK in t for t in texts.values()):
        print("Already applied, nothing to do.")
        return 0
    if "WATER_GEN" not in texts["src/main.cpp"]:
        print("ERROR: run tools/apply_water_gen.py first")
        return 1
    for name, edits in EDITS.items():
        for old, _ in edits:
            if texts[name].count(old) != 1:
                print("ERROR: anchor not found exactly once in", name, ":", old.strip()[:70])
                return 1
    for name in EDITS:
        backup = Path(name + ".before_swimming")
        if not backup.exists():
            shutil.copy2(name, backup)
            print("Backup:", backup)
    for name, edits in EDITS.items():
        text = texts[name]
        for old, new in edits:
            text = text.replace(old, new, 1)
        Path(name).write_text(text)
    for name in ("src/Player.hpp", "src/Player.cpp", "src/main.cpp"):
        if MARK not in Path(name).read_text():
            for other in EDITS:
                shutil.copy2(other + ".before_swimming", other)
            print("ERROR: verification failed, backups restored")
            return 1
    print("Swimming applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
