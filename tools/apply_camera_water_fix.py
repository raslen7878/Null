#!/usr/bin/env python3
"""CAMERA_WATER_FIX: underwater fog follows the camera, not the player's head.

Usage: python3 tools/apply_camera_water_fix.py   (project root; after apply_third_person.py)
Idempotent; makes src/main.cpp.before_camera_water_fix first.
"""
import shutil
import sys
from pathlib import Path

MAIN = Path("src/main.cpp")
BACKUP = Path("src/main.cpp.before_camera_water_fix")
MARK = "CAMERA_WATER_FIX"

OLD_FOG = "            const bool underwater = player.headUnderwater();\n"
NEW_FOG = """            // CAMERA_WATER_FIX: the camera eye (behind the player in F5) decides the fog.
            Vec3 viewEye = camera.position;
            if (thirdPerson) {
                const Vec3 back = camera.forward() * -1.0f;
                float backDistance = 4.0f;
                BlockRayHit cameraHit{};
                if (raycastBlocks(world, camera.position, back, backDistance, cameraHit)) {
                    backDistance = std::max(0.3f, cameraHit.distance - 0.3f);
                }
                viewEye = camera.position + back * backDistance;
            }
            bool underwater = false;
            {
                const int eyeCellX = static_cast<int>(std::floor(viewEye.x));
                const int eyeCellY = static_cast<int>(std::floor(viewEye.y));
                const int eyeCellZ = static_cast<int>(std::floor(viewEye.z));
                Block eyeBlock = Block::Air;
                Block aboveEye = Block::Air;
                if (world.tryGetBlockAtWorld(eyeCellX, eyeCellY, eyeCellZ, eyeBlock)
                    && eyeBlock == Block::Water) {
                    world.tryGetBlockAtWorld(eyeCellX, eyeCellY + 1, eyeCellZ, aboveEye);
                    // The water surface is drawn 2/16 below the top of its block.
                    underwater = aboveEye == Block::Water
                        || viewEye.y - static_cast<float>(eyeCellY) < 14.0f / 16.0f;
                }
            }
"""

OLD_VIEW = """            // THIRD_PERSON: F5 puts the camera behind the player (stops at walls).
            Vec3 viewEye = camera.position;
            if (thirdPerson) {
                const Vec3 back = camera.forward() * -1.0f;
                float backDistance = 4.0f;
                BlockRayHit cameraHit{};
                if (raycastBlocks(world, camera.position, back, backDistance, cameraHit)) {
                    backDistance = std::max(0.3f, cameraHit.distance - 0.3f);
                }
                viewEye = camera.position + back * backDistance;
            }
"""
NEW_VIEW = "            // THIRD_PERSON: viewEye is computed above (CAMERA_WATER_FIX).\n"


def main():
    if not MAIN.exists():
        print("ERROR: run from the project root")
        return 1
    text = MAIN.read_text()
    if MARK in text:
        print("Already applied, nothing to do.")
        return 0
    for old in (OLD_FOG, OLD_VIEW):
        if text.count(old) != 1:
            print("ERROR: anchor not found exactly once:", old.strip()[:70])
            print("(apply_swimming.py and apply_third_person.py must be applied first)")
            return 1
    if not BACKUP.exists():
        shutil.copy2(MAIN, BACKUP)
        print("Backup:", BACKUP)
    text = text.replace(OLD_FOG, NEW_FOG, 1).replace(OLD_VIEW, NEW_VIEW, 1)
    MAIN.write_text(text)
    if MARK not in MAIN.read_text():
        shutil.copy2(BACKUP, MAIN)
        print("ERROR: verification failed, backup restored")
        return 1
    print("Underwater fog now follows the camera.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
