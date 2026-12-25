#!/usr/bin/env python3
"""SNOWBALL_FACE: a thrown snowball flies face-on (its flat side towards the thrower),
following the flight direction, instead of spinning edge-on.
Run from the project root: python3 apply_snowball_face.py   Backup: DroppedItems.cpp.before_snowball_face
"""
import sys
from pathlib import Path

MARK = "SNOWBALL_FACE"
OLD = """                const Mat4 model = itemModel(
                    copyPosition, item.age * 1.8f + static_cast<float>(copy) * 0.12f,
                    voxelScale);
                glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                                   model.value.data());
                glDrawArrays(GL_TRIANGLES, 0, voxel->count);"""
NEW = """                float angle = item.age * 1.8f + static_cast<float>(copy) * 0.12f;
                float tilt = 0.0f;
                if (item.projectile) {   // SNOWBALL_FACE: flat side towards the thrower
                    const float speed = std::sqrt(item.velocity.x * item.velocity.x
                        + item.velocity.y * item.velocity.y + item.velocity.z * item.velocity.z);
                    if (speed > 0.001f) {
                        angle = std::atan2(item.velocity.x, item.velocity.z);
                        tilt = -std::asin(std::clamp(item.velocity.y / speed, -1.0f, 1.0f));
                    }
                }
                const Mat4 model = itemModel(copyPosition, angle, voxelScale, tilt);
                glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                                   model.value.data());
                glDrawArrays(GL_TRIANGLES, 0, voxel->count);"""

def main():
    root = Path.cwd()
    path = next((p for p in (root / "src" / "DroppedItems.cpp", root / "DroppedItems.cpp") if p.exists()), None)
    if path is None:
        sys.exit(f"{MARK}: DroppedItems.cpp not found - run from the project root.")
    text = path.read_text(encoding="utf-8")
    if MARK in text:
        print(f"{MARK}: already patched"); return
    if text.count(OLD) != 1:
        sys.exit(f"{MARK}: nothing changed - anchor found {text.count(OLD)} times. Send me DroppedItems.cpp.")
    backup = path.with_name(path.name + ".before_snowball_face")
    if not backup.exists():
        backup.write_text(text, encoding="utf-8")
    path.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
    print(f"{MARK}: done. Rebuild: cmake --build build")

if __name__ == "__main__":
    main()
