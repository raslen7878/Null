#!/usr/bin/env python3
"""apply_cave_cull.py - do not draw caves you cannot see (fewer vertices for the GPU).

Idea (yours): on the surface, what is deep under the ground cannot be seen; and when you are
deep in a cave, the terrain above the roof cannot be seen. Done per FACE, not per player height,
so mountains, valleys, cliffs and lakes keep working:

  * When a chunk mesh is built (worker thread) every solid face is classified by the air cell in
    front of it: "open" = nothing blocks the sky above that cell (surface, cliffs, tree floors);
    "covered" = rock above it (cave walls, tunnels). Open faces are stored first in the buffer.
  * Drawing (World::draw), depending on where the camera is:
      - on the surface (nothing above the head): open faces everywhere; cave faces only in the
        chunks within 1 chunk of you (so cave mouths close to you look right);
      - in a shallow cave (less than 12 blocks of rock above): everything;
      - deep underground (12+ blocks of rock above): cave faces everywhere; surface faces only
        within 1 chunk (shafts, entrances).
  * Water, far (simplified) chunks and the shadow pass are not affected.

Trade-off: from the surface, a cave mouth farther than ~1 chunk shows no interior (you see the
land behind it). The 3 numbers are at the top of World::draw (SurfaceCaveChunks,
DeepRoofBlocks, DeepSurfaceChunks).

Files: src/Chunk.hpp, src/Chunk.cpp, src/World.hpp, src/World.cpp, src/main.cpp
Run from the project root:
    python3 apply_cave_cull.py
    python3 apply_cave_cull.py --undo
Backups: *.before_cave_cull
"""
import argparse
import shutil
import sys
from pathlib import Path

MARKER = "CAVE_CULL"

# ------------------------------------------------------------------ Chunk.hpp / Chunk.cpp
CHUNK_HPP = []
CHUNK_HPP.append(("MeshData",
"    struct MeshData {\n        std::vector<float> solid;\n        std::vector<float> water;\n    };\n",
"    struct MeshData {\n        std::vector<float> solid;\n        std::vector<float> water;\n"
"        // CAVE_CULL: floats of the \"open\" faces at the start of `solid` (the rest are cave\n"
"        // faces). size_t(-1) = the mesh was not split.\n"
"        std::size_t openFloats{static_cast<std::size_t>(-1)};\n    };\n"))
CHUNK_HPP.append(("applyMesh",
"    void applyMesh(MeshData&& data, bool simplified = false) {\n        upload(data.solid, data.water);\n        simplifiedMesh = simplified;\n    }\n",
"    void applyMesh(MeshData&& data, bool simplified = false) {\n        upload(data.solid, data.water);\n"
"        simplifiedMesh = simplified;\n"
"        // CAVE_CULL\n"
"        if (data.openFloats / 10 < static_cast<std::size_t>(vertexCount)) {\n"
"            openVertexCount = static_cast<GLsizei>(data.openFloats / 10);\n"
"        }\n    }\n"))
CHUNK_HPP.append(("members",
"    GLsizei vertexCount{0};\n    GLsizei waterFirst{0};   // WATER_GEN\n",
"    GLsizei vertexCount{0};\n"
"    GLsizei openVertexCount{0};   // CAVE_CULL: open faces come first, cave faces after them\n"
"    GLsizei waterFirst{0};   // WATER_GEN\n"))

CHUNK_CPP = [("upload",
"    vertexCount = waterFirst;\n",
"    vertexCount = waterFirst;\n    openVertexCount = waterFirst;   // CAVE_CULL (applyMesh narrows it)\n")]

# ------------------------------------------------------------------ World.hpp
WORLD_HPP_ANCHOR = "    void draw(const Frustum& frustum) const;\n"
WORLD_HPP_NEW = WORLD_HPP_ANCHOR + """    // CAVE_CULL: where the camera is (call before draw(frustum)); it decides which cave
    // faces and which surface faces are drawn.
    void setViewer(float x, float y, float z) const {
        viewerX = x;
        viewerY = y;
        viewerZ = z;
        viewerKnown = true;
    }
    mutable float viewerX{0.0f};
    mutable float viewerY{0.0f};
    mutable float viewerZ{0.0f};
    mutable bool viewerKnown{false};
"""

# ------------------------------------------------------------------ World.cpp
HELPERS = r'''// CAVE_CULL-HELPERS-BEGIN
namespace {

// Blocks that stop the sky light: rock, dirt, sand... (not leaves, plants, water or glass).
bool blocksSkyLight(Block block) {
    return block != Block::Air && !isPlantBlock(block) && !isLeavesBlock(block)
        && !isAnyWater(block) && block != Block::Glass && block != Block::SnowLayer
        && block != Block::Fire;
}

// Splits the solid vertices of a chunk mesh in two: the faces whose air cell has open sky
// above it come first, the cave faces (rock above the air cell) after them. Faces are 6
// vertices of 10 floats. Runs on the worker thread.
void partitionCaveFaces(const Chunk::MeshJob& job, Chunk::MeshData& data) {
    constexpr int Border = Chunk::MeshBorder;
    constexpr int Span = Chunk::MeshSpan;
    constexpr std::size_t FloatsPerVertex = 10;
    constexpr std::size_t FloatsPerFace = 6 * FloatsPerVertex;
    std::vector<float>& solid = data.solid;
    if (solid.empty() || solid.size() % FloatsPerFace != 0) return;

    // Highest sky-blocking block of every column of the 24x24 area around the chunk.
    std::vector<short> roof(static_cast<std::size_t>(Span) * Span, -1);
    for (int column = 0; column < Span * Span; ++column) {
        const std::size_t base = static_cast<std::size_t>(column) * Chunk::Height;
        for (int y = Chunk::Height - 1; y >= 0; --y) {
            if (blocksSkyLight(job.cache[base + static_cast<std::size_t>(y)])) {
                roof[static_cast<std::size_t>(column)] = static_cast<short>(y);
                break;
            }
        }
    }

    const int originX = job.chunkX * Chunk::Size;
    const int originZ = job.chunkZ * Chunk::Size;
    const std::size_t faceCount = solid.size() / FloatsPerFace;
    std::vector<unsigned char> covered(faceCount, 0);
    std::size_t coveredCount = 0;
    for (std::size_t face = 0; face < faceCount; ++face) {
        const float* vertex = &solid[face * FloatsPerFace];
        // The mesher winds faces clockwise seen from outside: outward = -cross(B - A, C - A).
        const float abx = vertex[10] - vertex[0];
        const float aby = vertex[11] - vertex[1];
        const float abz = vertex[12] - vertex[2];
        const float acx = vertex[20] - vertex[0];
        const float acy = vertex[21] - vertex[1];
        const float acz = vertex[22] - vertex[2];
        float nx = -(aby * acz - abz * acy);
        float ny = -(abz * acx - abx * acz);
        float nz = -(abx * acy - aby * acx);
        const float length = std::sqrt(nx * nx + ny * ny + nz * nz);
        float minX = vertex[0];
        float maxX = vertex[0];
        float minY = vertex[1];
        float maxY = vertex[1];
        float minZ = vertex[2];
        float maxZ = vertex[2];
        for (int k = 1; k < 6; ++k) {
            const float* point = vertex + k * FloatsPerVertex;
            minX = std::min(minX, point[0]);
            maxX = std::max(maxX, point[0]);
            minY = std::min(minY, point[1]);
            maxY = std::max(maxY, point[1]);
            minZ = std::min(minZ, point[2]);
            maxZ = std::max(maxZ, point[2]);
        }
        float probeX = (minX + maxX) * 0.5f;
        float probeY = (minY + maxY) * 0.5f;
        float probeZ = (minZ + maxZ) * 0.5f;
        if (length > 1e-6f) {
            nx /= length;
            ny /= length;
            nz /= length;
            // A face on a block boundary looks at the middle of the next cell; plants and
            // other thin shapes use the cell they stand in.
            if (std::max(std::fabs(nx), std::max(std::fabs(ny), std::fabs(nz))) > 0.99f) {
                probeX += nx * 0.5f;
                probeY += ny * 0.5f;
                probeZ += nz * 0.5f;
            }
        }
        const int cellX = static_cast<int>(std::floor(probeX)) - originX;
        const int cellY = static_cast<int>(std::floor(probeY));
        const int cellZ = static_cast<int>(std::floor(probeZ)) - originZ;
        if (cellX < -Border || cellX >= Chunk::Size + Border || cellZ < -Border
            || cellZ >= Chunk::Size + Border || cellY < 0) {
            continue;   // outside the cache: keep it open
        }
        const short top = roof[static_cast<std::size_t>((cellZ + Border) * Span + cellX + Border)];
        if (cellY <= top) {
            covered[face] = 1;
            ++coveredCount;
        }
    }

    if (coveredCount == 0) {
        data.openFloats = solid.size();
        return;
    }
    std::vector<float> ordered;
    ordered.reserve(solid.size());
    for (int pass = 0; pass < 2; ++pass) {
        for (std::size_t face = 0; face < faceCount; ++face) {
            if (covered[face] != static_cast<unsigned char>(pass)) continue;
            ordered.insert(ordered.end(), solid.begin() + static_cast<std::ptrdiff_t>(face * FloatsPerFace),
                           solid.begin() + static_cast<std::ptrdiff_t>((face + 1) * FloatsPerFace));
        }
        if (pass == 0) data.openFloats = ordered.size();
    }
    solid.swap(ordered);
}

}
// CAVE_CULL-HELPERS-END

'''

OLD_DRAW = """void World::draw(const Frustum& frustum) const {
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
OLD_DRAW_STATS = """void World::draw(const Frustum& frustum) const {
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

def new_draw(stats):
    return """void World::draw(const Frustum& frustum) const {
    // CAVE_CULL: which parts of the chunk meshes can be seen from where the camera is.
    constexpr int SurfaceCaveChunks = 1;   // on the surface: cave faces only this close (chunks)
    constexpr int DeepRoofBlocks = 12;     // this much rock above the head = deep underground
    constexpr int DeepSurfaceChunks = 1;   // deep underground: surface faces only this close
    bool surfaceMode = false;
    bool deepMode = false;
    int viewerChunkX = 0;
    int viewerChunkZ = 0;
    if (viewerKnown) {
        const int blockX = static_cast<int>(std::floor(viewerX));
        const int blockZ = static_cast<int>(std::floor(viewerZ));
        viewerChunkX = floorDivide(blockX, Chunk::Size);
        viewerChunkZ = floorDivide(blockZ, Chunk::Size);
        int roofBlocks = 0;
        for (int y = static_cast<int>(std::floor(viewerY)) + 2; y < Chunk::Height; ++y) {
            if (blocksSkyLight(getBlock(blockX, y, blockZ))) ++roofBlocks;
        }
        surfaceMode = roofBlocks == 0;
        deepMode = roofBlocks >= DeepRoofBlocks;
    }
""" + ("    int drawnChunks = 0;            // DRAW_STATS\n    long long drawnVertices = 0;\n" if stats else "") + """    for (const auto& entry : chunks) {
        const Chunk& chunk = *entry.second;
        // Not meshed yet, or nothing solid to show (e.g. an entirely empty chunk).
        if (chunk.vao == 0 || chunk.vertexCount == 0) continue;
        if (!chunkVisible(chunk, frustum)) continue;
        GLint first = 0;
        GLsizei count = chunk.vertexCount;
        if (viewerKnown && chunk.openVertexCount < chunk.vertexCount) {
            const int dx = chunk.x - viewerChunkX;
            const int dz = chunk.z - viewerChunkZ;
            const int distance = std::max(dx < 0 ? -dx : dx, dz < 0 ? -dz : dz);
            if (surfaceMode && distance > SurfaceCaveChunks) {
                count = chunk.openVertexCount;
            } else if (deepMode && distance > DeepSurfaceChunks) {
                first = chunk.openVertexCount;
                count = chunk.vertexCount - chunk.openVertexCount;
            }
        }
        if (count <= 0) continue;
        glBindVertexArray(chunk.vao);
        glDrawArrays(GL_TRIANGLES, first, count);
""" + ("        ++drawnChunks;\n        drawnVertices += count;\n" if stats else "") + """    }
""" + ("    drawnChunkCount = drawnChunks;\n    loadedChunkCount = static_cast<int>(chunks.size());\n    drawnVertexCount = drawnVertices;\n" if stats else "") + """}
"""

WORKER_ANCHOR = "                Chunk::buildMesh(meshTask.job, result.data, meshTask.simplified);\n"
WORKER_NEW = WORKER_ANCHOR + "                if (!meshTask.simplified) partitionCaveFaces(meshTask.job, result.data);   // CAVE_CULL\n"

MAIN_ANCHOR = "            world.draw(frustum);\n"
MAIN_NEW = ("            world.setViewer(camera.position.x, camera.position.y,\n"
            "                            camera.position.z);   // CAVE_CULL\n" + MAIN_ANCHOR)


def one(text, anchor):
    return text.count(anchor) == 1


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--undo", action="store_true")
    args = parser.parse_args()
    src = args.root.resolve() / "src"
    names = ["Chunk.hpp", "Chunk.cpp", "World.hpp", "World.cpp", "main.cpp"]

    if args.undo:
        restored = False
        for name in names:
            backup = src / (name + ".before_cave_cull")
            if backup.exists():
                shutil.copy2(backup, src / name)
                print(name, "restored")
                restored = True
        if not restored:
            print("Nothing to undo: no backup found.")
            return 1
        return 0

    paths = {name: src / name for name in names}
    if not all(path.exists() for path in paths.values()):
        print("One of src/Chunk.hpp, Chunk.cpp, World.hpp, World.cpp, main.cpp was not found "
              "(run from the project root)")
        return 1
    texts = {name: path.read_text(encoding="utf-8") for name, path in paths.items()}
    present = [MARKER in texts[name] for name in names]
    if all(present):
        print("Already applied (use --undo first).")
        return 0
    if any(present):
        print("Half-applied state: run  python3 apply_cave_cull.py --undo  and apply again.")
        return 1

    for edits, name in ((CHUNK_HPP, "Chunk.hpp"), (CHUNK_CPP, "Chunk.cpp")):
        for label, anchor, _ in edits:
            if not one(texts[name], anchor):
                print(f"NOTHING CHANGED: '{label}' anchor not found exactly once in src/{name}. "
                      f"Send me src/{name}.")
                return 1
    if not one(texts["World.hpp"], WORLD_HPP_ANCHOR):
        print("NOTHING CHANGED: World.hpp draw declaration not found. Send me src/World.hpp.")
        return 1
    stats = one(texts["World.cpp"], OLD_DRAW_STATS)
    old_draw = OLD_DRAW_STATS if stats else OLD_DRAW
    if not one(texts["World.cpp"], old_draw):
        print("NOTHING CHANGED: World::draw(frustum) not found as expected. Send me src/World.cpp.")
        return 1
    if not one(texts["World.cpp"], WORKER_ANCHOR):
        print("NOTHING CHANGED: the mesh worker line was not found. Send me src/World.cpp.")
        return 1
    if not one(texts["main.cpp"], MAIN_ANCHOR):
        print("NOTHING CHANGED: world.draw(frustum) was not found once in src/main.cpp.")
        return 1

    for _, anchor, new in CHUNK_HPP:
        texts["Chunk.hpp"] = texts["Chunk.hpp"].replace(anchor, new)
    for _, anchor, new in CHUNK_CPP:
        texts["Chunk.cpp"] = texts["Chunk.cpp"].replace(anchor, new)
    texts["World.hpp"] = texts["World.hpp"].replace(WORLD_HPP_ANCHOR, WORLD_HPP_NEW)
    texts["World.cpp"] = texts["World.cpp"].replace(old_draw, HELPERS + new_draw(stats))
    texts["World.cpp"] = texts["World.cpp"].replace(WORKER_ANCHOR, WORKER_NEW)
    texts["main.cpp"] = texts["main.cpp"].replace(MAIN_ANCHOR, MAIN_NEW)
    for name in names:
        backup = src / (name + ".before_cave_cull")
        if not backup.exists():
            shutil.copy2(paths[name], backup)
        paths[name].write_text(texts[name], encoding="utf-8")
    print("Done. Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
