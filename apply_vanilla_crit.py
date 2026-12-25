#!/usr/bin/env python3
"""CRIT_VANILLA: critical hits like Minecraft.

Vanilla rule: a hit is critical when the player is falling (airborne) and NOT in water, NOT
riding and NOT sprinting; a critical hit deals 1.5x damage. The particles (apply_critical_
particles.py) and the sound (PlayerAttackCritical -> assets/audio/player/attack/crit1..3.ogg)
already hang on the same `criticalHit` flag, so this only fixes the flag and the damage.

Not covered because the game has no such state: ladders/vines, blindness.

Edits src/main.cpp only (backup: main.cpp.before_vanilla_crit). Safe to run twice.

Usage (from the project root):
    python3 apply_vanilla_crit.py
"""

import argparse
import shutil
import sys
from pathlib import Path

TAG = "before_vanilla_crit"
MARKER = "CRIT_VANILLA"
DAMAGE_MARKER = "CRIT_DAMAGE"

FLAG_OLD = "const bool criticalHit = !player.isGrounded() && playerVelocity.y < -0.5f;"
FLAG_NEW = (
    "// CRIT_VANILLA: falling, and not in water, not riding, not sprinting.\n"
    "            const float criticalSpeed = std::sqrt(playerVelocity.x * playerVelocity.x\n"
    "                                                  + playerVelocity.z * playerVelocity.z);\n"
    "            const bool criticalSprinting =\n"
    "                glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS && criticalSpeed > 6.0f;\n"
    "            const bool criticalHit = !player.isGrounded() && playerVelocity.y < -0.5f\n"
    "                && !player.inWater() && riddenNautilus == nullptr && !criticalSprinting;"
)

DAMAGE_OLD = "const float damage = toolAttackDamage(heldTool, meleeTarget->mobType());"
DAMAGE_NEW = (
    "const float damage = toolAttackDamage(heldTool, meleeTarget->mobType())\n"
    "    * (criticalHit ? 1.5f : 1.0f);   // CRIT_DAMAGE: vanilla critical = 1.5x"
)


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        sys.exit(f"[{label}] expected exactly 1 match, found {count}. Nothing was written.")
    return text.replace(old, new)


def patch_main(text):
    changed = False
    if MARKER not in text:
        text = replace_once(text, FLAG_OLD, FLAG_NEW, "critical flag")
        changed = True
    if DAMAGE_MARKER not in text:
        text = replace_once(text, DAMAGE_OLD, DAMAGE_NEW, "critical damage")
        changed = True
    if "CRIT_FX" not in text:
        print("note: no crit particles yet (run apply_critical_particles.py for the stars)")
    return text if changed else None


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", type=Path, default=Path("src"))
    args = parser.parse_args()
    path = args.src / "main.cpp"
    if not path.is_file():
        sys.exit(f"Not found: {path} (run this from the project root or pass --src)")
    result = patch_main(path.read_text(encoding="utf-8"))
    if result is None:
        print(f"{path}: already patched, skipped")
        return
    backup = path.with_name(path.name + "." + TAG)
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(result, encoding="utf-8")
    print(f"{path}: patched (backup {backup.name})")


if __name__ == "__main__":
    main()
