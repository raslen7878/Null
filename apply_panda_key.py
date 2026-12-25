#!/usr/bin/env python3
"""Adds a key that puts a panda 2.5 blocks in front of the player.
Every press picks the next personality; hold Left Shift for a cub.
Run from the project root (after apply_panda.py and apply_panda_phase2.py).

    python3 apply_panda_key.py                  # uses ]  (GLFW_KEY_RIGHT_BRACKET)
    python3 apply_panda_key.py GLFW_KEY_F7      # any GLFW key name
Run it again with another key name to change the key."""
import pathlib
import re
import shutil
import sys

MAIN = pathlib.Path("src/main.cpp")
MARK = "PANDA_SPAWN_KEY"

BLOCK = """        // PANDA_SPAWN_KEY: this key puts a panda 2.5 blocks in front of the player. Every press
        // picks the next personality (normal, lazy, worried, playful, brown, weak,
        // aggressive); hold Left Shift for a cub.
        {
            static bool spawnPandaKeyWasDown = false;
            static int nextPandaVariant = 0;
            const bool spawnPandaKeyDown =
                glfwGetKey(window, @KEY@) == GLFW_PRESS;
            if (spawnPandaKeyDown && !spawnPandaKeyWasDown && !inventoryOpen && !craftingOpen &&
                !signEditorOpen) {
                const Vec3 f = camera.forward();
                const float length = std::sqrt(f.x * f.x + f.z * f.z);
                const float fx = length > 0.001f ? f.x / length : 1.0f;
                const float fz = length > 0.001f ? f.z / length : 0.0f;
                const Vec3 feet = player.position();
                const bool babyPanda = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
                entityManager.spawn(std::make_unique<Panda>(
                    Vec3{feet.x + fx * 2.5f, feet.y + 0.5f, feet.z + fz * 2.5f}, babyPanda,
                    static_cast<Panda::Variant>(nextPandaVariant)));
                nextPandaVariant = (nextPandaVariant + 1) % static_cast<int>(Panda::Variant::Count);
            }
            spawnPandaKeyWasDown = spawnPandaKeyDown;
        }
"""


def main():
    key = sys.argv[1] if len(sys.argv) > 1 else "GLFW_KEY_RIGHT_BRACKET"
    if not re.fullmatch(r"GLFW_KEY_[A-Z0-9_]+", key):
        sys.exit("The key must look like GLFW_KEY_F7 or GLFW_KEY_J.")
    if not MAIN.is_file():
        sys.exit("Run this from the project root.")
    raw = MAIN.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    if "Panda::randomVariant" not in text:
        sys.exit("Run apply_panda.py and apply_panda_phase2.py first.")
    if MARK in text:   # already there: only change the key
        pattern = r"(spawnPandaKeyDown =\s*glfwGetKey\(window, )GLFW_KEY_[A-Z0-9_]+"
        text, n = re.subn(pattern, lambda m: m.group(1) + key, text)
        if n != 1:
            sys.exit("Cannot find the panda key line. Nothing was changed.")
        others = len(re.findall(rf"\b{key}\b", text)) - 1
    else:
        pattern = r"[ \t]*spawnTurtleKeyWasDown = spawnTurtleKeyDown;\n[ \t]*\}\n"
        if len(re.findall(pattern, text)) != 1:
            sys.exit("Cannot find the turtle key block. Nothing was changed.")
        others = len(re.findall(rf"\b{key}\b", text))
        text = re.sub(pattern, lambda m: m.group(0) + BLOCK.replace("@KEY@", key), text)
    shutil.copy2(MAIN, str(MAIN) + ".bak_panda_key")
    MAIN.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("patched", MAIN, "- panda key:", key)
    if others > 0:
        print(f"WARNING: {key} is already used {others} time(s) in main.cpp: that key will "
              "do both things at once. Pick another key if that is not what you want.")


if __name__ == "__main__":
    main()
