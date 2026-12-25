#!/usr/bin/env python3
"""apply_render_scale.py - draw the 3D scene at 50 / 75 / 100% of the window size (key F4).

On a weak GPU the cost of a frame grows with the number of pixels to shade: the sky alone took
28 ms and the terrain 180 ms of pixel work at 960x540. At 50% there are 4 times fewer pixels,
the HUD and the F3 text stay sharp (they are drawn at the full size after the 3D scene).

  * F4 cycles 100% -> 75% -> 50%. The game starts at 50%.
  * F3 shows the render scale and how many terrain chunks / vertices were drawn.

Files: src/SceneBuffer.hpp (new), src/main.cpp, src/World.hpp, src/World.cpp.
Run from the project root:
    python3 apply_render_scale.py
    python3 apply_render_scale.py --undo
Backups: *.before_render_scale (undo also removes src/SceneBuffer.hpp)
"""
import argparse
import shutil
import sys
from pathlib import Path

MARKER = "RENDER_SCALE"
STATS_MARKER = "DRAW_STATS"

HEADER = r'''#pragma once

// RENDER_SCALE: draws the 3D scene into a smaller off-screen buffer and stretches it over the
// window. The cost of drawing grows with the number of pixels, so 50% means about 4 times
// fewer pixels to shade; the HUD and the F3 text are still drawn at the full window size.
//
//   begin(width, height)  right before the 3D pass is cleared
//   end(width, height)    right after the 3D pass, before the HUD
//   cycle()               F4: 100% -> 75% -> 50% -> 100%
//
// Needs an OpenGL 3.3 core context. clear() frees the buffers.

#include <GL/glew.h>

#include <algorithm>
#include <array>
#include <cstdio>

class SceneBuffer {
public:
    static constexpr std::array<float, 3> Scales{{1.0f, 0.75f, 0.5f}};

    float scale() const { return Scales[static_cast<std::size_t>(scaleIndex)]; }
    void cycle() { scaleIndex = (scaleIndex + 1) % static_cast<int>(Scales.size()); }
    int renderWidth(int width) const { return scaled(width); }
    int renderHeight(int height) const { return scaled(height); }

    void begin(int width, int height) {
        active = false;
        if (scale() >= 0.999f || failed || width <= 0 || height <= 0) return;
        const int targetWidth = scaled(width);
        const int targetHeight = scaled(height);
        if (framebuffer == 0 || targetWidth != bufferWidth || targetHeight != bufferHeight) {
            if (!create(targetWidth, targetHeight)) {
                failed = true;
                return;
            }
        }
        glBindFramebuffer(GL_FRAMEBUFFER, framebuffer);
        glViewport(0, 0, bufferWidth, bufferHeight);
        active = true;
    }

    void end(int width, int height) {
        if (!active) return;
        active = false;
        // The window's own depth buffer was not used this frame: clear it for the HUD.
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        glDepthMask(GL_TRUE);
        glClear(GL_DEPTH_BUFFER_BIT);
        glBindFramebuffer(GL_READ_FRAMEBUFFER, framebuffer);
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER, 0);
        glBlitFramebuffer(0, 0, bufferWidth, bufferHeight, 0, 0, width, height,
                          GL_COLOR_BUFFER_BIT, scale() <= 0.55f ? GL_NEAREST : GL_LINEAR);
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        glViewport(0, 0, width, height);
    }

    void clear() {
        destroy();
        failed = false;
    }

private:
    int scaleIndex{2};   // starts at 50%
    bool active{false};
    bool failed{false};
    GLuint framebuffer{0};
    GLuint colorBuffer{0};
    GLuint depthBuffer{0};
    int bufferWidth{0};
    int bufferHeight{0};

    int scaled(int size) const {
        return scale() >= 0.999f ? size : std::max(1, static_cast<int>(size * scale() + 0.5f));
    }

    void destroy() {
        if (framebuffer != 0) glDeleteFramebuffers(1, &framebuffer);
        if (colorBuffer != 0) glDeleteRenderbuffers(1, &colorBuffer);
        if (depthBuffer != 0) glDeleteRenderbuffers(1, &depthBuffer);
        framebuffer = 0;
        colorBuffer = 0;
        depthBuffer = 0;
        bufferWidth = 0;
        bufferHeight = 0;
    }

    bool create(int width, int height) {
        destroy();
        glGenFramebuffers(1, &framebuffer);
        glGenRenderbuffers(1, &colorBuffer);
        glGenRenderbuffers(1, &depthBuffer);
        glBindRenderbuffer(GL_RENDERBUFFER, colorBuffer);
        glRenderbufferStorage(GL_RENDERBUFFER, GL_RGBA8, width, height);
        glBindRenderbuffer(GL_RENDERBUFFER, depthBuffer);
        glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT24, width, height);
        glBindRenderbuffer(GL_RENDERBUFFER, 0);
        glBindFramebuffer(GL_FRAMEBUFFER, framebuffer);
        glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_RENDERBUFFER,
                                  colorBuffer);
        glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER,
                                  depthBuffer);
        const GLenum status = glCheckFramebufferStatus(GL_FRAMEBUFFER);
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        if (status != GL_FRAMEBUFFER_COMPLETE) {
            std::fprintf(stderr, "SceneBuffer: framebuffer not complete (0x%x), "
                                 "render scale disabled\n", static_cast<unsigned>(status));
            destroy();
            return false;
        }
        bufferWidth = width;
        bufferHeight = height;
        return true;
    }
};
'''

# ---------------------------------------------------------------- main.cpp
# Each entry: (name, [candidate anchors], replacement builder, optional)
MAIN_EDITS = []

INCLUDE = '#include "ShadowMap.hpp"\n'
MAIN_EDITS.append(("include", [INCLUDE],
                   lambda a: a + '#include "SceneBuffer.hpp"   // RENDER_SCALE\n', False))

FLAGS = "    bool nightVisionKeyWasDown = false;\n"
MAIN_EDITS.append(("flags", [FLAGS], lambda a: a
    + "    SceneBuffer sceneBuffer;   // RENDER_SCALE (F4)\n"
    + "    bool scaleKeyWasDown = false;\n", False))

KEY = "        nightVisionKeyWasDown = nightVisionKeyDown;\n"
MAIN_EDITS.append(("F4 key", [KEY], lambda a: a
    + "        // RENDER_SCALE: F4 cycles the render scale (100% / 75% / 50%).\n"
    + "        const bool scaleKeyDown = glfwGetKey(window, GLFW_KEY_F4) == GLFW_PRESS;\n"
    + "        if (scaleKeyDown && !scaleKeyWasDown && !typingSearch) sceneBuffer.cycle();\n"
    + "        scaleKeyWasDown = scaleKeyDown;\n", False))

BEGIN = ("            if (underwater) {\n"
         "                glClearColor(underwaterFog[0], underwaterFog[1], underwaterFog[2], 1.0f);\n")
MAIN_EDITS.append(("begin", [BEGIN],
                   lambda a: "            sceneBuffer.begin(width, height);   // RENDER_SCALE\n" + a, False))

END_WITH_MARK = ("            }\n            debugOverlay.passMark(\"particles+hand\");\n"
                 "            double cursorX = 0.0;\n")
END_PLAIN = "            }\n            double cursorX = 0.0;\n"
MAIN_EDITS.append(("end", [END_WITH_MARK, END_PLAIN],
    lambda a: a.replace("            double cursorX = 0.0;\n",
                        "            sceneBuffer.end(width, height);   // RENDER_SCALE\n"
                        "            double cursorX = 0.0;\n"), False))

F3_ANCHOR = "                std::vector<std::string> debugRight;\n"
MAIN_EDITS.append(("F3 lines", [F3_ANCHOR], lambda a:
    "                debugLeft.push_back(DebugOverlay::format(\n"
    "                    \"Render scale: %d%% (%dx%d)  [F4]\",\n"
    "                    static_cast<int>(sceneBuffer.scale() * 100.0f + 0.5f),\n"
    "                    sceneBuffer.renderWidth(width), sceneBuffer.renderHeight(height)));\n"
    "                debugLeft.push_back(DebugOverlay::format(\n"
    "                    \"Terrain drawn: %d/%d chunks, %.0fk vertices\", world.drawnChunkCount,\n"
    "                    world.loadedChunkCount,\n"
    "                    static_cast<double>(world.drawnVertexCount) / 1000.0));   // RENDER_SCALE\n"
    + a, True))

CLEAN = "    glDeleteTextures(1, &textureAtlas);\n    glDeleteProgram(program);\n"
MAIN_EDITS.append(("cleanup", [CLEAN], lambda a: "    sceneBuffer.clear();   // RENDER_SCALE\n" + a, False))

# ---------------------------------------------------------------- World.hpp / World.cpp
WORLD_HPP_ANCHOR = "    void draw(const Frustum& frustum) const;\n"
WORLD_HPP_NEW = (WORLD_HPP_ANCHOR
    + "    // DRAW_STATS: filled by draw(frustum), shown on the F3 screen.\n"
    + "    mutable int drawnChunkCount{0};\n"
    + "    mutable int loadedChunkCount{0};\n"
    + "    mutable long long drawnVertexCount{0};\n")

WORLD_CPP_OLD = """void World::draw(const Frustum& frustum) const {
    for (const auto& entry : chunks) {
        const Chunk& chunk = *entry.second;
        // Not meshed yet, or nothing solid to show (e.g. an entirely empty chunk).
        if (chunk.vao == 0 || chunk.vertexCount == 0) continue;
        if (!chunkVisible(chunk, frustum)) continue;
        glBindVertexArray(chunk.vao);
        glDrawArrays(GL_TRIANGLES, 0, chunk.vertexCount);
    }
}
"""
WORLD_CPP_NEW = """void World::draw(const Frustum& frustum) const {
    int drawnChunks = 0;            // DRAW_STATS
    long long drawnVertices = 0;
    for (const auto& entry : chunks) {
        const Chunk& chunk = *entry.second;
        // Not meshed yet, or nothing solid to show (e.g. an entirely empty chunk).
        if (chunk.vao == 0 || chunk.vertexCount == 0) continue;
        if (!chunkVisible(chunk, frustum)) continue;
        glBindVertexArray(chunk.vao);
        glDrawArrays(GL_TRIANGLES, 0, chunk.vertexCount);
        ++drawnChunks;
        drawnVertices += chunk.vertexCount;
    }
    drawnChunkCount = drawnChunks;
    loadedChunkCount = static_cast<int>(chunks.size());
    drawnVertexCount = drawnVertices;
}
"""


def pick(text, candidates):
    for anchor in candidates:
        if text.count(anchor) == 1:
            return anchor
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--undo", action="store_true")
    args = parser.parse_args()
    src = args.root.resolve() / "src"
    names = ["main.cpp", "World.hpp", "World.cpp"]
    header = src / "SceneBuffer.hpp"

    if args.undo:
        restored = False
        for name in names:
            backup = src / (name + ".before_render_scale")
            if backup.exists():
                shutil.copy2(backup, src / name)
                print(name, "restored")
                restored = True
        if header.exists() and MARKER in header.read_text(encoding="utf-8"):
            header.unlink()
        if not restored:
            print("Nothing to undo: no backup found.")
            return 1
        return 0

    paths = {name: src / name for name in names}
    if not all(path.exists() for path in paths.values()):
        print("src/main.cpp, src/World.hpp or src/World.cpp not found (run from the project root)")
        return 1
    texts = {name: path.read_text(encoding="utf-8") for name, path in paths.items()}
    if MARKER in texts["main.cpp"] and STATS_MARKER in texts["World.hpp"]:
        print("Already applied (use --undo first).")
        return 0
    if MARKER in texts["main.cpp"] or STATS_MARKER in texts["World.hpp"]:
        print("Half-applied state: run  python3 apply_render_scale.py --undo  and apply again.")
        return 1

    main_text = texts["main.cpp"]
    plan = []
    for name, candidates, build, optional in MAIN_EDITS:
        anchor = pick(main_text, candidates)
        if anchor is None:
            if optional:
                continue
            print(f"NOTHING CHANGED: the anchor '{name}' was not found exactly once in "
                  "src/main.cpp. Send me src/main.cpp.")
            return 1
        plan.append((anchor, build(anchor)))
    if texts["World.hpp"].count(WORLD_HPP_ANCHOR) != 1:
        print("NOTHING CHANGED: World.hpp draw declaration not found. Send me src/World.hpp.")
        return 1
    if texts["World.cpp"].count(WORLD_CPP_OLD) != 1:
        print("NOTHING CHANGED: World::draw(frustum) not found as expected. "
              "Send me src/World.cpp.")
        return 1

    for anchor, new in plan:
        main_text = main_text.replace(anchor, new)
    texts["main.cpp"] = main_text
    texts["World.hpp"] = texts["World.hpp"].replace(WORLD_HPP_ANCHOR, WORLD_HPP_NEW)
    texts["World.cpp"] = texts["World.cpp"].replace(WORLD_CPP_OLD, WORLD_CPP_NEW)
    for name in names:
        backup = src / (name + ".before_render_scale")
        if not backup.exists():
            shutil.copy2(paths[name], backup)
        paths[name].write_text(texts[name], encoding="utf-8")
    header.write_text(HEADER, encoding="utf-8")
    print("Done. Rebuild:  cmake --build build     (F4 changes the render scale, default 50%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
