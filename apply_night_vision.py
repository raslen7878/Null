#!/usr/bin/env python3
"""NIGHT_VISION: press L to see in the dark (a toggle, like the potion in Minecraft).

When on, everything in the world pass - terrain, water, mobs, dropped items and your
hand - is lifted to nearly full brightness, so caves, the night and the deep ocean are
readable. A little of the face shading is kept so shapes do not look flat. The sun and
moon are not changed. Fog is unchanged, so distant terrain still fades away.

Only src/main.cpp changes (the shader is inside it). L was unused.
Backup:  main.cpp.before_night_vision
Usage:   python3 apply_night_vision.py [--dry-run | --revert]     (project root)
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = "NIGHT_VISION"
BACKUP_SUFFIX = ".before_night_vision"


class PatchError(Exception):
    pass


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise PatchError("anchor '%s' found %d times (expected exactly 1)" % (label, count))
    return text.replace(old, new, 1)


def patch(text):
    # shader: new uniform and the brightness lift
    text = replace_once(
        text, "uniform float daylight;\nuniform float shadowsEnabled;",
        "uniform float daylight;\nuniform float nightVision;   // NIGHT_VISION: 0 = off, 1 = on\n"
        "uniform float shadowsEnabled;", "shader uniform")
    text = replace_once(
        text, "    texel.rgb *= daylight * fragmentSurfaceLight * shadow;\n",
        "    float surfaceBrightness = daylight * fragmentSurfaceLight * shadow;\n"
        "    // NIGHT_VISION: lift everything to nearly full brightness, keeping a little of\n"
        "    // the face shading so shapes stay readable. Never darker than without it.\n"
        "    surfaceBrightness = mix(surfaceBrightness,\n"
        "        max(surfaceBrightness, 0.55 + 0.40 * fragmentSurfaceLight * shadow), nightVision);\n"
        "    texel.rgb *= surfaceBrightness;\n", "shader brightness")
    # key state and toggle
    text = replace_once(
        text, "    bool cameraKeyWasDown = false;\n",
        "    bool cameraKeyWasDown = false;\n"
        "    bool nightVision = false;   // NIGHT_VISION (L)\n"
        "    bool nightVisionKeyWasDown = false;\n", "key state")
    text = replace_once(
        text, "        cameraKeyWasDown = cameraKeyDown;\n",
        "        cameraKeyWasDown = cameraKeyDown;\n"
        "        // NIGHT_VISION: L toggles seeing in the dark.\n"
        "        const bool nightVisionKeyDown = glfwGetKey(window, GLFW_KEY_L) == GLFW_PRESS;\n"
        "        if (nightVisionKeyDown && !nightVisionKeyWasDown && !typingSearch) {\n"
        "            nightVision = !nightVision;\n"
        "        }\n"
        "        nightVisionKeyWasDown = nightVisionKeyDown;\n", "key toggle")
    # uniform values: off for the sun and moon, the real value for the world
    text = replace_once(
        text,
        "            glUniform1f(glGetUniformLocation(program, \"daylight\"),\n"
        "                        lighting.brightness);\n"
        "            shadowMap.bind(program);\n",
        "            glUniform1f(glGetUniformLocation(program, \"daylight\"),\n"
        "                        lighting.brightness);\n"
        "            glUniform1f(glGetUniformLocation(program, \"nightVision\"), 0.0f);   // NIGHT_VISION: not the sun/moon\n"
        "            shadowMap.bind(program);\n", "celestial pass")
    text = replace_once(
        text,
        "            glUniform1f(glGetUniformLocation(program, \"daylight\"),\n"
        "                        lighting.brightness);\n"
        "            glUniform3f(glGetUniformLocation(program, \"fogColor\"),",
        "            glUniform1f(glGetUniformLocation(program, \"daylight\"),\n"
        "                        lighting.brightness);\n"
        "            glUniform1f(glGetUniformLocation(program, \"nightVision\"),\n"
        "                        nightVision ? 1.0f : 0.0f);   // NIGHT_VISION\n"
        "            glUniform3f(glGetUniformLocation(program, \"fogColor\"),", "world pass")
    # the first-person hand
    text = replace_once(
        text,
        "                handFrame.light = lighting.brightness * (0.30f + 0.70f * handExposure);\n",
        "                handFrame.light = lighting.brightness * (0.30f + 0.70f * handExposure);\n"
        "                if (nightVision) handFrame.light = std::max(handFrame.light, 0.85f);   // NIGHT_VISION\n",
        "hand light")
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()

    path = Path("src") / "main.cpp"
    if not path.exists():
        hits = [p for p in Path(".").rglob("main.cpp") if "build" not in p.parts]
        if len(hits) != 1:
            print("ERROR: main.cpp not found - run from the project root")
            return 1
        path = hits[0]
    backup = path.with_name(path.name + BACKUP_SUFFIX)

    if args.revert:
        if backup.exists():
            shutil.copy2(backup, path)
            print("restored %s" % path)
        else:
            print("no backup found")
        return 0

    text = path.read_text(encoding="utf-8")
    if MARK in text:
        print("Already applied, nothing to do.")
        return 0
    try:
        patched = patch(text)
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1
    if args.dry_run:
        print("All patches apply cleanly. Nothing was written.")
        return 0
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(patched, encoding="utf-8")
    print("patched %s  (backup: %s)" % (path, backup.name))
    print("Rebuild, then press L in game to toggle night vision.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
