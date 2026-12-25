#!/usr/bin/env python3
"""REDSTONE_EMISSIVE: glowing eyes that ignore the time of day (like Minecraft's EMISSIVE entity shader).

Run from the project root:   python3 apply_emissive_eyes.py [--dry-run]
Needs apply_enderman_vanilla.py applied.
  main.cpp      the fragment shader gets `uniform float emissive` (0 = normal, 1 = full brightness)
  Enderman.cpp  the eyes layer is drawn with emissive = 1, then back to 0
Any other mob can use it the same way: set the uniform to 1 before drawing a glowing layer.
Backups: *.before_emissive. Writes nothing unless every anchor is found.
"""
import sys
from pathlib import Path

MARK = "REDSTONE_EMISSIVE"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


main_p = Path("src/main.cpp")
end_p = Path("src/entities/mobs/hostile/enderman/Enderman.cpp")
for p in (main_p, end_p):
    if not p.is_file():
        die(f"{p} not found. Run from the project root.")
texts = {p: p.read_text(encoding="utf-8") for p in (main_p, end_p)}
if MARK in texts[main_p]:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "REDSTONE_ENDERMAN_VANILLA" not in texts[end_p]:
    die("apply_enderman_vanilla.py has not been applied yet.")


def rep(p, old, new, label):
    if texts[p].count(old) != 1:
        die(f"anchor not found exactly once in {p.name}: {label}")
    texts[p] = texts[p].replace(old, new, 1)


rep(main_p, "uniform float nightVision;   // NIGHT_VISION: 0 = off, 1 = on\n",
    "uniform float nightVision;   // NIGHT_VISION: 0 = off, 1 = on\n"
    "uniform float emissive;   // REDSTONE_EMISSIVE: 1 = ignores the time of day (glowing eyes)\n",
    "shader uniform")
rep(main_p, "    texel.rgb *= surfaceBrightness;\n    vec3 surfaceColor = mix(texel.rgb, hurtTint.rgb,",
    "    surfaceBrightness = mix(surfaceBrightness, 1.0, emissive);   // REDSTONE_EMISSIVE\n"
    "    texel.rgb *= surfaceBrightness;\n    vec3 surfaceColor = mix(texel.rgb, hurtTint.rgb,", "brightness")
rep(end_p, "        eyes->draw(shaderProgram, drawPosition, yaw, eyeAngle, 1, 0.0f, roll, eyeYaw, eyeRoll, 0.0f,\n"
           "                   noOffset, noOffset, unitScale, hurtTint, eyeOffsets);\n",
    "        const GLint emissiveLocation = glGetUniformLocation(shaderProgram, \"emissive\");   // REDSTONE_EMISSIVE\n"
    "        glUniform1f(emissiveLocation, 1.0f);\n"
    "        eyes->draw(shaderProgram, drawPosition, yaw, eyeAngle, 1, 0.0f, roll, eyeYaw, eyeRoll, 0.0f,\n"
    "                   noOffset, noOffset, unitScale, hurtTint, eyeOffsets);\n"
    "        glUniform1f(emissiveLocation, 0.0f);\n", "eyes draw")

if DRY:
    print(f"{MARK}: would patch {main_p} and {end_p}.")
    sys.exit(0)
for p, t in texts.items():
    bk = p.with_name(p.name + ".before_emissive")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. Now run cbuild.")
