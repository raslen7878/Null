#!/usr/bin/env python3
"""The player closer to Java Edition: attack cooldown, critical / sprint / sweep rules, reach,
walk / sprint / jump values, hunger, damage hearts. Run once from the project root; all or nothing."""
import re
import sys
from pathlib import Path

M, P, H = "src/main.cpp", "src/Player.cpp", "src/Player.hpp"
files = {p: Path(p).read_text(encoding="utf-8") for p in (M, P, H)}


def sub(path, pattern, replacement, count=1):
    files[path], n = re.subn(pattern, lambda _: replacement, files[path], count=count, flags=re.S)
    if not n:
        sys.exit(f"{path}: pattern not found ({pattern[:60]}); nothing changed")


if "JAVA_PLAYER" in files[M]:
    sys.exit("already applied")

# movement: 4.317 blocks/s walking, 5.612 sprinting, a 1.25 block jump
sub(P, r"JumpSpeed = 8\.5f;", "JumpSpeed = 7.76f; // JAVA_PLAYER: 1.25 blocks high")
sub(P, r"WalkSpeed = 5\.0f;", "WalkSpeed = 4.317f;")
sub(P, r"SprintMultiplier = 1\.5f;", "SprintMultiplier = 1.3f;")
sub(P, r"hitWallLastFrame \|\| isSeated\(\)\)",
    "hitWallLastFrame || isSeated() || !sprintAllowed)")
sub(H, r"    bool isSprinting\(\) const \{\n",
    """    // JAVA_PLAYER: no sprinting with 3 drumsticks or less; a sprint hit ends the sprint
    void allowSprint(bool allowed) {
        sprintAllowed = allowed;
    }
    void stopSprinting() {
        sprintingFlag = false;
    }
    bool isSprinting() const {
""")
sub(H, r"    bool sprintingFlag\{false\};\n", "    bool sprintingFlag{false};\n    bool sprintAllowed{true};\n")

# reach: blocks 4.5, mobs 3 (spear 4.5)
sub(M, r"InteractionDistance = 5\.0f;", "InteractionDistance = 4.5f;")
sub(M, r"isSpearTool\(meleeReachStack\.tool\) \? 5\.5f : 4\.0f;",
    "isSpearTool(meleeReachStack.tool) ? 4.5f : 3.0f;")

# hunger: walking is free, sprinting 0.1 per block, jump 0.05, sprint jump 0.2
sub(M, r"survival\.addExhaustion\(distance \* \(horizontalSpeed > 5\.5f \? 0\.1f : 0\.01f\)\);",
    "survival.addExhaustion(distance * (player.isSprinting() ? 0.1f : 0.0f));")
sub(M, r"survival\.addExhaustion\(0\.2f\);(?=\s*float landingDistance)",
    "survival.addExhaustion(player.isSprinting() ? 0.2f : 0.05f);\n"
    "            player.allowSprint(survival.hunger() > 6.0f); // JAVA_PLAYER")

# attacking: any time, but a hit made too early is weak
sub(M, r"if \(mobInFront && leftClicked && meleeCooldown <= 0\.0f\) \{",
    "if (mobInFront && leftClicked) {")
sub(M, r"// CRIT_VANILLA: falling.*?!criticalSprinting;\n",
    """// JAVA_PLAYER: the charge of the attack, 0..1 (Player.getAttackStrengthScale)
            const float attackPeriod = std::max(0.05f, toolAttackCooldown(heldTool));
            const float strength = std::clamp(
                (attackPeriod - meleeCooldown + 0.025f) / attackPeriod, 0.0f, 1.0f);
            const bool fullStrength = strength > 0.9f;
            const bool sprintHit = player.isSprinting() && fullStrength;
            const bool criticalHit = fullStrength && !player.isGrounded() &&
                                     playerVelocity.y < 0.0f && !player.inWater() &&
                                     riddenNautilus == nullptr && !player.isSprinting();
""")
sub(M, r"\* \(criticalHit \? 1\.5f : 1\.0f\) // CRIT_DAMAGE: vanilla critical = 1\.5x",
    "* (0.2f + 0.8f * strength * strength) * (criticalHit ? 1.5f : 1.0f)")
sub(M, r"\+ \(sharpnessLevel > 0 \? 0\.5f \* static_cast<float>\(sharpnessLevel\) \+ 0\.5f : 0\.0f\);",
    "+ (sharpnessLevel > 0 ? 0.5f * static_cast<float>(sharpnessLevel) + 0.5f : 0.0f) * strength;")
sub(M, r"toolKnockback\(heldTool\) \+ 5\.0f \* static_cast<float>\(knockbackLevel\);",
    "toolKnockback(heldTool) + 5.0f * static_cast<float>(knockbackLevel) +\n"
    "                (sprintHit ? 5.0f : 0.0f);")
sub(M, r"player\.isGrounded\(\) &&\s*!criticalSprinting && !player\.inWater\(\);",
    "player.isGrounded() &&\n"
    "                                     fullStrength && !player.isSprinting() && !player.inWater();")
sub(M, r": knockbackPower >= 5\.5f \? MobSound::PlayerAttackKnockback",
    ": sprintHit ? MobSound::PlayerAttackKnockback")
sub(M, r"meleeCooldown = toolAttackCooldown\(heldTool\);",
    "meleeCooldown = toolAttackCooldown(heldTool);\n"
    "            if (sprintHit || knockbackLevel > 0)\n"
    "                player.stopSprinting(); // JAVA_PLAYER")

# damage hearts: like CritParticle.DamageIndicatorProvider
sub(M, r"for \(int index = 0; index < count; \+\+index\) \{\s*spawnDescribedParticle\(\"damage_indicator\".*?false, false\);\s*\}",
    """for (int index = 0; index < count; ++index) { // JAVA_PLAYER
            const auto spread = [&ambientParticles]() { // roughly a gaussian
                return (ambientParticles.random01() + ambientParticles.random01() +
                        ambientParticles.random01() - 1.5f) * 2.0f;
            };
            const float grey = 0.6f + ambientParticles.random01() * 0.3f;
            spawnDescribedParticle("damage_indicator",
                                   center + Vec3{spread() * 0.1f, 0.0f, spread() * 0.1f},
                                   Vec3{spread() * 1.6f, 8.0f + spread() * 1.6f, spread() * 1.6f},
                                   grey, grey, grey, 0.15f + ambientParticles.random01() * 0.15f,
                                   1.0f, 8.0f, 7.13f, 0.0f, false, 0.0f, 0.7f, false, false);
        }""")

for path, text in files.items():
    Path(path).write_text(text, encoding="utf-8")
print("done:", ", ".join(files))
