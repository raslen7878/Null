#!/usr/bin/env python3
"""apply_gpu_profile.py - F3 shows how long every drawing pass takes, and no more text overlap.

Adds to the F3 screen a table "GPU time per pass (ms)": sky, sun/moon, terrain, items+mobs,
water, particles+hand, hud, f3 text, swap/vsync, and "rest (cpu)" (world update, input, ...).
While F3 is shown, every pass waits for the GPU to finish (glFinish) so its time is exact;
that makes the game slower WHILE F3 is on, only. With F3 off nothing changes.

Also fixes the F3 text: the long OpenGL line on the right ran over the left column. The right
column now keeps to the right half of the window.

Needs apply_f3.py to be applied first. Run from the project root:
    python3 apply_gpu_profile.py
    python3 apply_gpu_profile.py --undo
Backups: src/main.cpp.before_gpu_profile, src/DebugOverlay.hpp.before_gpu_profile
"""
import argparse
import shutil
import sys
from pathlib import Path

MARKER = "GPU_PASSES"

# ------------------------------------------------------------------ DebugOverlay.hpp
OVERLAY_EDITS = []

OVERLAY_EDITS.append(("include", "#include <array>\n", "#include <array>\n#include <chrono>\n"))

METHODS = r'''    // GPU_PASSES: call passBegin() before the first pass of a frame and passMark("name") after
    // each pass. While enabled, every mark waits for the GPU (glFinish) so the time between two
    // marks is the real cost of that pass. Disabled = no cost at all.
    void passBegin(bool enabled) {
        passesEnabled = enabled;
        passIndex = 0;
        if (!enabled) return;
        glFinish();
        passClock = std::chrono::steady_clock::now();
    }
    void passMark(const char* name) {
        if (!passesEnabled || passIndex >= MaxPasses) return;
        glFinish();
        const std::chrono::steady_clock::time_point now = std::chrono::steady_clock::now();
        const float milliseconds =
            std::chrono::duration<float, std::milli>(now - passClock).count();
        passClock = now;
        passNames[passIndex] = name;
        passMilliseconds[passIndex] = passIndex < passCount
            ? passMilliseconds[passIndex] * 0.85f + milliseconds * 0.15f
            : milliseconds;
        ++passIndex;
        if (passIndex > passCount) passCount = passIndex;
    }
    // Lines for the F3 screen (values of the previous frames, smoothed).
    std::vector<std::string> passLines() const {
        std::vector<std::string> lines;
        if (passCount == 0) return lines;
        float sum = 0.0f;
        lines.push_back("");
        lines.push_back("GPU time per pass (ms):");
        for (int index = 0; index < passCount; ++index) {
            lines.push_back(format("  %-16s %6.1f", passNames[index], passMilliseconds[index]));
            sum += passMilliseconds[index];
        }
        lines.push_back(format("  %-16s %6.1f", "rest (cpu)", std::max(0.0f, shownFrameMs - sum)));
        return lines;
    }
'''
OVERLAY_EDITS.append(("methods", "    float fps() const { return shownFps; }\n",
                      METHODS + "    float fps() const { return shownFps; }\n"))

OVERLAY_EDITS.append(("members", "    float shownFrameMs{0.0f};\n",
"""    float shownFrameMs{0.0f};
    // GPU_PASSES
    static constexpr int MaxPasses = 16;
    bool passesEnabled{false};
    int passIndex{0};
    int passCount{0};
    const char* passNames[MaxPasses]{};
    float passMilliseconds[MaxPasses]{};
    std::chrono::steady_clock::time_point passClock{};
"""))

OVERLAY_EDITS.append(("right column",
"""        for (std::size_t index = 0; index < right.size(); ++index) {
            const int textWidth = static_cast<int>(right[index].size()) * CellWidth * scale;
            lines.push_back({&right[index], width - margin - textWidth,
                             margin + static_cast<int>(index) * pitch});
        }
""",
"""        // GPU_PASSES: the right column keeps to the right half, it never runs over the left one.
        const std::size_t maxRightChars = static_cast<std::size_t>(
            std::max(8, (width / 2 - 2 * margin) / (CellWidth * scale)));
        std::vector<std::string> clippedRight(right.begin(), right.end());
        for (std::string& text : clippedRight) {
            if (text.size() > maxRightChars) text = text.substr(0, maxRightChars - 1) + "~";
        }
        for (std::size_t index = 0; index < clippedRight.size(); ++index) {
            const int textWidth = static_cast<int>(clippedRight[index].size()) * CellWidth * scale;
            lines.push_back({&clippedRight[index], width - margin - textWidth,
                             margin + static_cast<int>(index) * pitch});
        }
"""))

# ------------------------------------------------------------------ main.cpp
MAIN_EDITS = []

SKY = ("            if (!underwater) skyRenderer.draw(camera.position, camera.forward(), fieldOfView,\n"
       "                             aspectRatio, skyColors,\n"
       "                             static_cast<float>(glfwGetTime()));\n")
MAIN_EDITS.append(("sky", SKY,
    "            debugOverlay.passBegin(debugScreen);   // GPU_PASSES\n" + SKY
    + '            debugOverlay.passMark("sky");\n'))

CEL = "            celestialRenderer.draw(program, projection, view, camera, dayNight);\n"
MAIN_EDITS.append(("sun/moon", CEL, CEL + '            debugOverlay.passMark("sun/moon+setup");\n'))

TER = "            world.draw(frustum);\n"
MAIN_EDITS.append(("terrain", TER, TER + '            debugOverlay.passMark("terrain");\n'))

ENT = ("            droppedItems.draw(program, projection, view, textureAtlas, uiAtlas);\n"
       "            entityManager.draw(program);\n")
MAIN_EDITS.append(("items+mobs", ENT, ENT + '            debugOverlay.passMark("items+mobs");\n'))

WAT = "                world.drawWater(frustum);\n"
MAIN_EDITS.append(("water", WAT, WAT + '                debugOverlay.passMark("water");\n'))

HAND = "            }\n            double cursorX = 0.0;\n"
MAIN_EDITS.append(("hand", HAND,
    '            }\n            debugOverlay.passMark("particles+hand");\n            double cursorX = 0.0;\n'))

F3 = "            // DEBUG_F3: the F3 debug screen (own font and shader, see DebugOverlay.hpp).\n"
MAIN_EDITS.append(("hud", F3, '            debugOverlay.passMark("hud");\n' + F3))

DRAW = "                debugOverlay.draw(width, height, debugLeft, debugRight);\n"
MAIN_EDITS.append(("f3 draw", DRAW,
    "                for (const std::string& passLine : debugOverlay.passLines()) {\n"
    "                    debugLeft.push_back(passLine);   // GPU_PASSES\n"
    "                }\n"
    + DRAW + '                debugOverlay.passMark("f3 text");\n'))

SWAP = "            glfwSwapBuffers(window);\n"
MAIN_EDITS.append(("swap", SWAP, SWAP + '            debugOverlay.passMark("swap/vsync");\n'))


def check(text, edits, label):
    for name, anchor, _ in edits:
        if text.count(anchor) != 1:
            print(f"NOTHING CHANGED: the anchor '{name}' was not found exactly once in {label}. "
                  f"Send me {label}.")
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--undo", action="store_true")
    args = parser.parse_args()
    src = args.root.resolve() / "src"
    main_cpp = src / "main.cpp"
    overlay = src / "DebugOverlay.hpp"
    main_backup = src / "main.cpp.before_gpu_profile"
    overlay_backup = src / "DebugOverlay.hpp.before_gpu_profile"

    if args.undo:
        if not main_backup.exists() and not overlay_backup.exists():
            print("Nothing to undo: no backup found.")
            return 1
        for backup, target in ((main_backup, main_cpp), (overlay_backup, overlay)):
            if backup.exists():
                shutil.copy2(backup, target)
                print(target.name, "restored from", backup.name)
        return 0

    if not main_cpp.exists() or not overlay.exists():
        print("src/main.cpp or src/DebugOverlay.hpp not found. Apply apply_f3.py first "
              "(and run from the project root).")
        return 1
    main_text = main_cpp.read_text(encoding="utf-8")
    overlay_text = overlay.read_text(encoding="utf-8")
    if "DEBUG_F3" not in main_text:
        print("The F3 screen is not applied yet: run  python3 apply_f3.py  first.")
        return 1
    overlay_done = MARKER in overlay_text
    main_done = MARKER in main_text
    if overlay_done and main_done:
        print("Already applied (use --undo first).")
        return 0
    if not overlay_done and not check(overlay_text, OVERLAY_EDITS, "src/DebugOverlay.hpp"):
        return 1
    if not main_done and not check(main_text, MAIN_EDITS, "src/main.cpp"):
        return 1
    if not overlay_done:
        for _, anchor, new in OVERLAY_EDITS:
            overlay_text = overlay_text.replace(anchor, new)
        if not overlay_backup.exists():
            shutil.copy2(overlay, overlay_backup)
        overlay.write_text(overlay_text, encoding="utf-8")
        print("DebugOverlay.hpp patched")
    if not main_done:
        for _, anchor, new in MAIN_EDITS:
            main_text = main_text.replace(anchor, new)
        main_text = main_text.replace(
            "    bool debugScreen = false;   // DEBUG_F3 (F3)\n",
            "    bool debugScreen = false;   // DEBUG_F3 (F3)   GPU_PASSES\n", 1)
        if not main_backup.exists():
            shutil.copy2(main_cpp, main_backup)
        main_cpp.write_text(main_text, encoding="utf-8")
        print("main.cpp patched")
    print("Done. Rebuild:  cmake --build build     (press F3 in game)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
