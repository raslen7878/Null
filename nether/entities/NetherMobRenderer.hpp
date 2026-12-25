#pragma once

#include "NetherTextureCache.hpp"

#include <GL/glew.h>

#include <string>
#include <vector>
#include <cstddef>

namespace nether {

struct MobVertex {
    float x, y, z;
    float u, v;
    float r, g, b;
};

class NetherMobRenderer {
public:
    NetherMobRenderer() = default;
    ~NetherMobRenderer();

    NetherMobRenderer(const NetherMobRenderer&) = delete;
    NetherMobRenderer& operator=(const NetherMobRenderer&) = delete;

    bool initialize();
    void shutdown();

    // Upload world-space vertices using the Nether shader's vertex layout.
    bool upload(const std::vector<MobVertex>& vertices);

    // Draw with the existing Nether shader and fog uniforms.
    void draw(GLuint shaderProgram, GLuint texture,
              GLsizei vertexCount) const;

    GLuint texture(TextureCache& cache, const std::string& path) const {
        return cache.get(path);
    }

private:
    GLuint vao{0};
    GLuint vbo{0};
    GLsizei uploadedVertexCount{0};
};

} // namespace nether
