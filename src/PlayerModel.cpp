#include "PlayerModel.hpp"

#include "Chunk.hpp"
#include "TextureAtlasLayout.hpp"

#include <array>
#include <vector>

namespace {

struct Cuboid {
    Vec3 minimum;
    Vec3 maximum;
    TextureTile texture;
};

void appendCuboid(std::vector<float>& vertices, const Cuboid& cuboid) {
    const float x0 = cuboid.minimum.x;
    const float y0 = cuboid.minimum.y;
    const float z0 = cuboid.minimum.z;
    const float x1 = cuboid.maximum.x;
    const float y1 = cuboid.maximum.y;
    const float z1 = cuboid.maximum.z;
    const float corners[6][4][3] = {{{x0, y0, z0}, {x0, y1, z0}, {x0, y1, z1}, {x0, y0, z1}},
                                    {{x1, y0, z1}, {x1, y1, z1}, {x1, y1, z0}, {x1, y0, z0}},
                                    {{x0, y1, z1}, {x0, y1, z0}, {x1, y1, z0}, {x1, y1, z1}},
                                    {{x0, y0, z0}, {x0, y0, z1}, {x1, y0, z1}, {x1, y0, z0}},
                                    {{x1, y0, z0}, {x1, y1, z0}, {x0, y1, z0}, {x0, y0, z0}},
                                    {{x0, y0, z1}, {x0, y1, z1}, {x1, y1, z1}, {x1, y0, z1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float uvCorners[4][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}};

    const int tileIndex = static_cast<int>(cuboid.texture);
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(tileIndex);

    for (const auto& face : corners) {
        for (int index : order) {
            vertices.insert(vertices.end(), {face[index][0], face[index][1], face[index][2],
                                             uvCorners[index][0] == 0.0f ? uv.u0 : uv.u1,
                                             uvCorners[index][1] == 0.0f ? uv.vBottom : uv.vTop});
        }
    }
}

} // namespace

PlayerModel::PlayerModel() {
    std::vector<float> vertices;
    const std::array<Cuboid, 8> parts{
        {{{-0.23f, 1.28f, -0.20f}, {0.23f, 1.74f, 0.20f}, TextureTile::Sand},
         {{-0.28f, 0.58f, -0.16f}, {0.28f, 1.30f, 0.16f}, TextureTile::WoodSide},
         {{-0.42f, 0.66f, -0.13f}, {-0.28f, 1.28f, 0.13f}, TextureTile::GrassSide},
         {{0.28f, 0.66f, -0.13f}, {0.42f, 1.28f, 0.13f}, TextureTile::GrassSide},
         {{-0.27f, 0.14f, -0.15f}, {-0.02f, 0.64f, 0.15f}, TextureTile::Stone},
         {{0.02f, 0.14f, -0.15f}, {0.27f, 0.64f, 0.15f}, TextureTile::Stone},
         {{-0.28f, 0.00f, -0.19f}, {-0.01f, 0.15f, 0.18f}, TextureTile::Dirt},
         {{0.01f, 0.00f, -0.19f}, {0.28f, 0.15f, 0.18f}, TextureTile::Dirt}}};
    for (const Cuboid& part : parts)
        appendCuboid(vertices, part);

    vertexCount = static_cast<GLsizei>(vertices.size() / 5);
    glGenVertexArrays(1, &vao);
    glGenBuffers(1, &vbo);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                 vertices.data(), GL_STATIC_DRAW);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 5 * sizeof(float), nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 5 * sizeof(float),
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glBindVertexArray(0);
}

PlayerModel::~PlayerModel() {
    if (vbo != 0)
        glDeleteBuffers(1, &vbo);
    if (vao != 0)
        glDeleteVertexArrays(1, &vao);
}

void PlayerModel::draw(GLuint shaderProgram, Vec3 feetPosition, float yawDegrees) const {
    const Mat4 model = Mat4::translationYaw(feetPosition, yawDegrees);
    glUseProgram(shaderProgram);
    glUniformMatrix4fv(glGetUniformLocation(shaderProgram, "model"), 1, GL_FALSE,
                       model.value.data());
    glBindVertexArray(vao);
    glDrawArrays(GL_TRIANGLES, 0, vertexCount);
    glBindVertexArray(0);
}
