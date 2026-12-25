#include "NetherMobRenderer.hpp"

namespace nether {

NetherMobRenderer::~NetherMobRenderer() {
    shutdown();
}

bool NetherMobRenderer::initialize() {
    if (vao == 0) {
        glGenVertexArrays(1, &vao);
    }

    if (vbo == 0) {
        glGenBuffers(1, &vbo);
    }

    if (vao == 0 || vbo == 0) {
        shutdown();
        return false;
    }

    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);

    glVertexAttribPointer(
        0, 3, GL_FLOAT, GL_FALSE, sizeof(MobVertex),
        reinterpret_cast<void*>(offsetof(MobVertex, x)));
    glEnableVertexAttribArray(0);

    glVertexAttribPointer(
        1, 2, GL_FLOAT, GL_FALSE, sizeof(MobVertex),
        reinterpret_cast<void*>(offsetof(MobVertex, u)));
    glEnableVertexAttribArray(1);

    glVertexAttribPointer(
        2, 3, GL_FLOAT, GL_FALSE, sizeof(MobVertex),
        reinterpret_cast<void*>(offsetof(MobVertex, r)));
    glEnableVertexAttribArray(2);

    glBindVertexArray(0);
    glBindBuffer(GL_ARRAY_BUFFER, 0);

    return glGetError() == GL_NO_ERROR;
}

bool NetherMobRenderer::upload(
    const std::vector<MobVertex>& vertices) {

    if (vao == 0 || vbo == 0) {
        return false;
    }

    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(
        GL_ARRAY_BUFFER,
        static_cast<GLsizeiptr>(vertices.size() * sizeof(MobVertex)),
        vertices.empty() ? nullptr : vertices.data(),
        GL_DYNAMIC_DRAW);
    glBindBuffer(GL_ARRAY_BUFFER, 0);

    if (glGetError() != GL_NO_ERROR) {
        return false;
    }

    uploadedVertexCount = static_cast<GLsizei>(vertices.size());
    return true;
}

void NetherMobRenderer::draw(
    GLuint shaderProgram, GLuint texture,
    GLsizei vertexCount) const {

    if (vao == 0 || texture == 0 || vertexCount <= 0) {
        return;
    }

    glUseProgram(shaderProgram);
    glUniform1i(glGetUniformLocation(shaderProgram, "useTexture"), 1);

    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, texture);

    glBindVertexArray(vao);
    const GLsizei count = vertexCount < uploadedVertexCount
        ? vertexCount : uploadedVertexCount;

    glDrawArrays(GL_TRIANGLES, 0, count);

    glBindVertexArray(0);
}

void NetherMobRenderer::shutdown() {
    if (vbo != 0) {
        glDeleteBuffers(1, &vbo);
        vbo = 0;
    }

    if (vao != 0) {
        glDeleteVertexArrays(1, &vao);
        vao = 0;
    }

    uploadedVertexCount = 0;
}

} // namespace nether
