#!/usr/bin/env python3
"""Adds the Alien_Roots creature (assimp2json mesh) to The Veil viewer."""
import shutil
from pathlib import Path

ROOT = Path("custom/dimension/TheVeil")
SRC = ROOT / "src"
VIEWER = SRC / "VeilViewer.cpp"
CMAKE = ROOT / "CMakeLists.txt"
TAG = "before_veil_creature"

MESH_HPP = r'''#pragma once

// Minimal loader for assimp2json meshes (triangles only).
// Output: 8 floats per vertex (x y z u v nx ny nz), flat normals,
// recentred on X/Z, feet on y = 0, scaled to targetHeight blocks.

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

namespace veil_dim {

struct CreatureMesh {
    std::vector<float> vertices;
};

namespace detail {

// Reads every number inside the first array that follows "key",
// starting the search at `from`. Returns the position after the array.
inline bool readNumbers(const std::string& text, const std::string& key,
                        std::size_t from, std::vector<double>& out,
                        std::size_t& after) {
    std::size_t pos = text.find("\"" + key + "\"", from);
    if (pos == std::string::npos) return false;
    pos = text.find('[', pos);
    if (pos == std::string::npos) return false;
    const char* p = text.c_str() + pos;
    const char* end = text.c_str() + text.size();
    int depth = 0;
    while (p < end) {
        const char c = *p;
        if (c == '[') { ++depth; ++p; }
        else if (c == ']') { --depth; ++p; if (depth == 0) break; }
        else if (c == '-' || c == '+' || c == '.'
                 || std::isdigit(static_cast<unsigned char>(c))) {
            char* e = nullptr;
            const double v = std::strtod(p, &e);
            if (e == p) { ++p; continue; }
            out.push_back(v);
            p = e;
        } else {
            ++p;
        }
    }
    after = static_cast<std::size_t>(p - text.c_str());
    return !out.empty();
}

}  // namespace detail

inline bool loadAssimpJsonMesh(const std::string& path, float targetHeight,
                               CreatureMesh& mesh) {
    std::ifstream file(path, std::ios::binary);
    if (!file) {
        std::cerr << "Could not open model " << path << '\n';
        return false;
    }
    std::stringstream buffer;
    buffer << file.rdbuf();
    const std::string text = buffer.str();

    // The root node also has a "meshes" key, so start at the first "vertices".
    const std::size_t meshStart = text.find("\"vertices\"");
    if (meshStart == std::string::npos) {
        std::cerr << "Model has no vertices: " << path << '\n';
        return false;
    }
    std::vector<double> positions;
    std::vector<double> faceIndices;
    std::size_t after = 0;
    if (!detail::readNumbers(text, "vertices", meshStart, positions, after)
        || !detail::readNumbers(text, "faces", meshStart, faceIndices, after)) {
        std::cerr << "Model is missing vertices or faces (is the file complete?): "
                  << path << '\n';
        return false;
    }

    const std::size_t vertexCount = positions.size() / 3;
    if (faceIndices.size() < 3) return false;

    float minX = 1e30f, minY = 1e30f, minZ = 1e30f;
    float maxX = -1e30f, maxY = -1e30f, maxZ = -1e30f;
    for (std::size_t i = 0; i < vertexCount; ++i) {
        const float x = static_cast<float>(positions[i * 3]);
        const float y = static_cast<float>(positions[i * 3 + 1]);
        const float z = static_cast<float>(positions[i * 3 + 2]);
        minX = std::min(minX, x); maxX = std::max(maxX, x);
        minY = std::min(minY, y); maxY = std::max(maxY, y);
        minZ = std::min(minZ, z); maxZ = std::max(maxZ, z);
    }
    const float modelHeight = maxY - minY;
    const float scale = modelHeight > 1e-6f ? targetHeight / modelHeight : 1.0f;
    const float centerX = (minX + maxX) * 0.5f;
    const float centerZ = (minZ + maxZ) * 0.5f;

    auto fetch = [&](std::size_t index, float out[3]) {
        out[0] = (static_cast<float>(positions[index * 3]) - centerX) * scale;
        out[1] = (static_cast<float>(positions[index * 3 + 1]) - minY) * scale;
        out[2] = (static_cast<float>(positions[index * 3 + 2]) - centerZ) * scale;
    };

    mesh.vertices.clear();
    mesh.vertices.reserve(faceIndices.size() * 8);
    for (std::size_t i = 0; i + 2 < faceIndices.size(); i += 3) {
        const std::size_t ia = static_cast<std::size_t>(faceIndices[i]);
        const std::size_t ib = static_cast<std::size_t>(faceIndices[i + 1]);
        const std::size_t ic = static_cast<std::size_t>(faceIndices[i + 2]);
        if (ia >= vertexCount || ib >= vertexCount || ic >= vertexCount) continue;
        float a[3], b[3], c[3];
        fetch(ia, a); fetch(ib, b); fetch(ic, c);
        const float e1[3] = {b[0] - a[0], b[1] - a[1], b[2] - a[2]};
        const float e2[3] = {c[0] - a[0], c[1] - a[1], c[2] - a[2]};
        float n[3] = {e1[1] * e2[2] - e1[2] * e2[1],
                      e1[2] * e2[0] - e1[0] * e2[2],
                      e1[0] * e2[1] - e1[1] * e2[0]};
        const float len = std::sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]);
        if (len > 1e-8f) { n[0] /= len; n[1] /= len; n[2] /= len; }
        else { n[0] = 0.0f; n[1] = 1.0f; n[2] = 0.0f; }
        for (const float* v : {a, b, c}) {
            mesh.vertices.insert(mesh.vertices.end(),
                {v[0], v[1], v[2], 0.5f, 0.5f, n[0], n[1], n[2]});
        }
    }
    std::cout << "Loaded creature mesh: " << mesh.vertices.size() / 24
              << " triangles from " << path << '\n';
    return !mesh.vertices.empty();
}

}  // namespace veil_dim
'''

CREATURE_CODE = r'''struct Creature {
    GLuint vao{0};
    GLuint vbo{0};
    GLuint texture{0};
    GLsizei vertexCount{0};
};

#ifndef VEIL_MODEL_DIR
#define VEIL_MODEL_DIR "custom/dimension/TheVeil/models"
#endif

Creature loadCreature(const std::string& path, Vec3 feet, float heightBlocks) {
    Creature creature;
    veil_dim::CreatureMesh mesh;
    if (!veil_dim::loadAssimpJsonMesh(path, heightBlocks, mesh)) return creature;

    // Bake the world position into the vertices (the shader has no model matrix).
    for (std::size_t i = 0; i + 7 < mesh.vertices.size(); i += 8) {
        mesh.vertices[i] += feet.x;
        mesh.vertices[i + 1] += feet.y;
        mesh.vertices[i + 2] += feet.z;
    }

    glGenVertexArrays(1, &creature.vao);
    glGenBuffers(1, &creature.vbo);
    glBindVertexArray(creature.vao);
    glBindBuffer(GL_ARRAY_BUFFER, creature.vbo);
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>(mesh.vertices.size() * sizeof(float)),
                 mesh.vertices.data(), GL_STATIC_DRAW);
    const GLsizei stride = VertexStride * static_cast<GLsizei>(sizeof(float));
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(2);
    glBindVertexArray(0);

    // No texture file: a single near-black pixel.
    const unsigned char pixel[4] = {22, 22, 28, 255};
    glGenTextures(1, &creature.texture);
    glBindTexture(GL_TEXTURE_2D, creature.texture);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, 1, 1, 0, GL_RGBA,
                 GL_UNSIGNED_BYTE, pixel);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);

    creature.vertexCount = static_cast<GLsizei>(mesh.vertices.size() / VertexStride);
    return creature;
}

void drawCreature(GLuint program, const Creature& creature) {
    if (creature.vao == 0 || creature.vertexCount <= 0) return;
    glUniform1i(glGetUniformLocation(program, "isWater"), 0);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, creature.texture);
    glBindVertexArray(creature.vao);
    glDisable(GL_CULL_FACE);  // winding of the imported mesh is unknown
    glDrawArrays(GL_TRIANGLES, 0, creature.vertexCount);
    glEnable(GL_CULL_FACE);
    glBindVertexArray(0);
}

void releaseCreature(Creature& creature) {
    if (creature.vbo != 0) glDeleteBuffers(1, &creature.vbo);
    if (creature.vao != 0) glDeleteVertexArrays(1, &creature.vao);
    if (creature.texture != 0) glDeleteTextures(1, &creature.texture);
    creature = {};
}

'''

LOAD_CODE = r'''glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_DISABLED);

    // First Veil creature: Alien_Roots, placed a few blocks from the spawn.
    const int creatureX = spawn.x + 6;
    const int creatureZ = spawn.z + 6;
    const int creatureGround =
        veil_dim::World::surfaceHeightAt(creatureX, creatureZ, seed);
    Creature alienRoots = loadCreature(
        std::string(VEIL_MODEL_DIR) + "/alien_roots.json",
        {static_cast<float>(creatureX) + 0.5f,
         static_cast<float>(creatureGround) + 1.0f,
         static_cast<float>(creatureZ) + 0.5f},
        3.0f);'''


def backup(path: Path) -> None:
    dst = path.with_name(path.name + "." + TAG)
    if not dst.exists():
        shutil.copy2(path, dst)


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if text.count(old) != 1:
        raise SystemExit(f"Anchor not found exactly once ({label}): {old!r}")
    return text.replace(old, new)


def main() -> None:
    for p in (VIEWER, CMAKE):
        if not p.exists():
            raise SystemExit(f"Run from the project root. Missing {p}")

    (ROOT / "models").mkdir(exist_ok=True)
    (SRC / "VeilMesh.hpp").write_text(MESH_HPP, encoding="utf-8")

    backup(VIEWER)
    text = VIEWER.read_text(encoding="utf-8")
    if "VeilMesh.hpp" in text:
        print("Viewer already patched.")
    else:
        text = replace_once(text, '#include "VeilWorld.hpp"',
                            '#include "VeilWorld.hpp"\n#include "VeilMesh.hpp"', "include")
        text = replace_once(text, "const char* biomeName(",
                            CREATURE_CODE + "const char* biomeName(", "functions")
        text = replace_once(text, "glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_DISABLED);",
                            LOAD_CODE, "load")
        text = replace_once(text, "glEnable(GL_BLEND);",
                            "drawCreature(program, alienRoots);\n\n            glEnable(GL_BLEND);",
                            "draw")
        text = replace_once(text, "deleteCachedTextures();\n",
                            "releaseCreature(alienRoots);\n    deleteCachedTextures();\n",
                            "cleanup")
        VIEWER.write_text(text, encoding="utf-8")

    backup(CMAKE)
    cmake = CMAKE.read_text(encoding="utf-8")
    if "VEIL_MODEL_DIR" not in cmake:
        anchor = 'VEIL_TEXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/textures/blocks"'
        cmake = replace_once(
            cmake, anchor,
            anchor + '\n    VEIL_MODEL_DIR="${CMAKE_CURRENT_SOURCE_DIR}/models"', "cmake")
        CMAKE.write_text(cmake, encoding="utf-8")

    print("Done. Put the full alien_roots.json in custom/dimension/TheVeil/models/")


if __name__ == "__main__":
    main()
