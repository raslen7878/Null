#pragma once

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
