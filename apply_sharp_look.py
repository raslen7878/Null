#!/usr/bin/env python3
"""SHARP_LOOK: crisper picture (src/main.cpp).

  * 4x MSAA: smooths the edges of blocks/plants without blurring the texture pixels.
  * Fog starts later (day 0.24 -> 0.42, night 0.12 -> 0.20 of the render distance), so the
    middle of the view keeps its contrast. The fog still ends at the same distance.

Idempotent. Backup: src/main.cpp.before_sharp_look. Run from the project root, then rebuild.
Knobs: GLFW_SAMPLES (0 disables MSAA), FogStartDay / FogStartNight.
"""
import sys
from pathlib import Path

MARK = "SHARP_LOOK"


def find():
    here = Path(__file__).resolve().parent
    for c in (here, here.parent, Path.cwd()):
        if (c / "src" / "main.cpp").exists():
            return c / "src" / "main.cpp"
    sys.exit("src/main.cpp not found - run from the project root.")


def sub(t, old, new, what):
    if t.count(old) != 1:
        sys.exit(f"{MARK}: nothing changed. {what}: expected 1 match, found {t.count(old)}")
    return t.replace(old, new)


def main():
    p = find()
    t = p.read_text(encoding="utf-8")
    if MARK in t:
        print(f"{MARK}: already applied.")
        return
    n = sub(t, "    glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);\n    GLFWwindow* window = glfwCreateWindow(",
             "    glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);\n"
             "    glfwWindowHint(GLFW_SAMPLES, 4);   // SHARP_LOOK: 4x MSAA (0 = off)\n"
             "    GLFWwindow* window = glfwCreateWindow(", "window hints")
    n = sub(n, "    glEnable(GL_DEPTH_TEST);\n    glUseProgram(program);",
            "    glEnable(GL_DEPTH_TEST);\n    glEnable(GL_MULTISAMPLE);   // SHARP_LOOK\n    glUseProgram(program);", "depth test")
    n = sub(n, "constexpr float FogStartDay = 0.24f;", "constexpr float FogStartDay = 0.42f;   // SHARP_LOOK", "fog day")
    n = sub(n, "constexpr float FogStartNight = 0.12f;", "constexpr float FogStartNight = 0.20f;   // SHARP_LOOK", "fog night")
    b = p.with_name("main.cpp.before_sharp_look")
    if not b.exists():
        b.write_text(t, encoding="utf-8")
    p.write_text(n, encoding="utf-8")
    print(f"{MARK}: patched src/main.cpp. Now: cmake --build build")


main()
