#!/usr/bin/env python3
"""FRUSTUM_CULL: draw only the chunks that touch the camera's view frustum.

Uses the Frustum / World::draw(const Frustum&) that already exist; adds the same
culling for the water pass (World::drawWater(const Frustum&)).

Usage: python3 tools/apply_frustum_culling.py   (project root; apply_water_gen.py first)
Idempotent; makes *.before_frustum_cull backups first.
"""
import shutil
import sys
from pathlib import Path

MARK = "FRUSTUM_CULL"

DRAW_START = "void World::draw(const Frustum& frustum) const {\n"
DRAW_END = "void World::clear() {\n"

NEW_DRAWS = """// FRUSTUM_CULL: chunk box padded by 1 block (plants stick out of their cell).
bool World::chunkVisible(const Chunk& chunk, const Frustum& frustum) {
    const float minX = static_cast<float>(chunk.x * Chunk::Size);
    const float minZ = static_cast<float>(chunk.z * Chunk::Size);
    return frustum.intersectsBox(
        {minX - 1.0f, 0.0f, minZ - 1.0f},
        {minX + static_cast<float>(Chunk::Size) + 1.0f, static_cast<float>(Chunk::Height),
         minZ + static_cast<float>(Chunk::Size) + 1.0f});
}

void World::draw(const Frustum& frustum) const {
    for (const auto& entry : chunks) {
        const Chunk& chunk = *entry.second;
        // Not meshed yet, or nothing solid to show (e.g. an entirely empty chunk).
        if (chunk.vao == 0 || chunk.vertexCount == 0) continue;
        if (!chunkVisible(chunk, frustum)) continue;
        glBindVertexArray(chunk.vao);
        glDrawArrays(GL_TRIANGLES, 0, chunk.vertexCount);
    }
}

void World::drawWater(const Frustum& frustum) const {
    for (const auto& entry : chunks) {
        const Chunk& chunk = *entry.second;
        if (chunk.vao == 0 || chunk.waterCount == 0) continue;
        if (!chunkVisible(chunk, frustum)) continue;
        glBindVertexArray(chunk.vao);
        glDrawArrays(GL_TRIANGLES, chunk.waterFirst, chunk.waterCount);
    }
}

"""

HPP_ANCHOR = "    void drawWater() const;   // WATER_GEN\n"
HPP_NEW = (HPP_ANCHOR
           + "    void drawWater(const Frustum& frustum) const;   // FRUSTUM_CULL\n")
HPP_PRIVATE = "    static int floorDivide(int value, int divisor);\n"
HPP_PRIVATE_NEW = (HPP_PRIVATE
                   + "    static bool chunkVisible(const Chunk& chunk, const Frustum& frustum);   // FRUSTUM_CULL\n")

MAIN_DRAW_OLD = "            world.draw();\n"
MAIN_DRAW_NEW = ("            // FRUSTUM_CULL: skip chunks outside the view (also for the water pass).\n"
                 "            const Frustum frustum = Frustum::fromViewProjection(projection * view);\n"
                 "            world.draw(frustum);\n")
MAIN_WATER_OLD = "                world.drawWater();\n"
MAIN_WATER_NEW = "                world.drawWater(frustum);\n"


def main():
    cpp, hpp, main_cpp = Path("src/World.cpp"), Path("src/World.hpp"), Path("src/main.cpp")
    for path in (cpp, hpp, main_cpp):
        if not path.exists():
            print("ERROR: missing", path, "(run from the project root)")
            return 1
    cpp_text, hpp_text, main_text = cpp.read_text(), hpp.read_text(), main_cpp.read_text()
    if MARK in cpp_text or MARK in main_text:
        print("Already applied, nothing to do.")
        return 0
    if "drawWater" not in hpp_text:
        print("ERROR: run tools/apply_water_gen.py first")
        return 1
    start, end = cpp_text.find(DRAW_START), cpp_text.find(DRAW_END)
    if start < 0 or end < start:
        print("ERROR: World::draw(const Frustum&) not found")
        return 1
    checks = [(hpp_text, HPP_ANCHOR), (hpp_text, HPP_PRIVATE),
              (main_text, MAIN_DRAW_OLD), (main_text, MAIN_WATER_OLD)]
    for text, anchor in checks:
        if text.count(anchor) != 1:
            print("ERROR: anchor not found exactly once:", anchor.strip()[:70])
            return 1
    for path in (cpp, hpp, main_cpp):
        backup = Path(str(path) + ".before_frustum_cull")
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)
    cpp.write_text(cpp_text[:start] + NEW_DRAWS + cpp_text[end:])
    hpp.write_text(hpp_text.replace(HPP_ANCHOR, HPP_NEW, 1)
                   .replace(HPP_PRIVATE, HPP_PRIVATE_NEW, 1))
    main_cpp.write_text(main_text.replace(MAIN_DRAW_OLD, MAIN_DRAW_NEW, 1)
                        .replace(MAIN_WATER_OLD, MAIN_WATER_NEW, 1))
    for path in (cpp, hpp, main_cpp):
        if MARK not in path.read_text():
            for other in (cpp, hpp, main_cpp):
                shutil.copy2(str(other) + ".before_frustum_cull", other)
            print("ERROR: verification failed, backups restored")
            return 1
    print("Frustum culling applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
