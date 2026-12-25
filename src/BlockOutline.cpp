#include "BlockOutline.hpp"

#include <iostream>

namespace {

GLuint compileShader(GLenum type, const char* source) {
    const GLuint shader = glCreateShader(type);
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint success = GL_FALSE;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
    if (success == GL_FALSE) {
        char message[1024]{};
        glGetShaderInfoLog(shader, sizeof(message), nullptr, message);
        std::cerr << "Block outline shader compilation failed: " << message << '\n';
        glDeleteShader(shader);
        return 0;
    }
    return shader;
}

GLuint createOutlineProgram() {
    constexpr const char* vertexSource = R"(#version 330 core
layout (location = 0) in vec3 position;
uniform mat4 projection;
uniform mat4 view;
uniform mat4 model;
void main() {
    gl_Position = projection * view * model * vec4(position, 1.0);
})";
    constexpr const char* fragmentSource = R"(#version 330 core
uniform vec3 outlineColor;
out vec4 fragmentColor;
void main() {
    fragmentColor = vec4(outlineColor, 0.40);
})";

    const GLuint vertex = compileShader(GL_VERTEX_SHADER, vertexSource);
    if (vertex == 0)
        return 0;
    const GLuint fragment = compileShader(GL_FRAGMENT_SHADER, fragmentSource);
    if (fragment == 0) {
        glDeleteShader(vertex);
        return 0;
    }

    const GLuint result = glCreateProgram();
    glAttachShader(result, vertex);
    glAttachShader(result, fragment);
    glLinkProgram(result);
    glDeleteShader(vertex);
    glDeleteShader(fragment);

    GLint success = GL_FALSE;
    glGetProgramiv(result, GL_LINK_STATUS, &success);
    if (success == GL_FALSE) {
        char message[1024]{};
        glGetProgramInfoLog(result, sizeof(message), nullptr, message);
        std::cerr << "Block outline shader linking failed: " << message << '\n';
        glDeleteProgram(result);
        return 0;
    }
    return result;
}

} // namespace

BlockOutline::BlockOutline() {
    constexpr float edge = 0.003f;
    constexpr float low = -edge;
    constexpr float high = 1.0f + edge;
    constexpr float vertices[] = {
        low,  low,  low,  high, low,  low,  high, low,  low,  high, high, low,  high, high, low,
        low,  high, low,  low,  high, low,  low,  low,  low,  low,  low,  high, high, low,  high,
        high, low,  high, high, high, high, high, high, high, low,  high, high, low,  high, high,
        low,  low,  high, low,  low,  low,  low,  low,  high, high, low,  low,  high, low,  high,
        high, high, low,  high, high, high, low,  high, low,  low,  high, high};

    program = createOutlineProgram();
    if (program == 0)
        return;

    glGenVertexArrays(1, &vao);
    glGenBuffers(1, &vbo);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER, sizeof(vertices), vertices, GL_STATIC_DRAW);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 3 * sizeof(float), nullptr);
    glEnableVertexAttribArray(0);
    glBindVertexArray(0);
}

BlockOutline::~BlockOutline() {
    clear();
}

void BlockOutline::clear() {
    if (vbo != 0)
        glDeleteBuffers(1, &vbo);
    if (vao != 0)
        glDeleteVertexArrays(1, &vao);
    if (program != 0)
        glDeleteProgram(program);
    vbo = 0;
    vao = 0;
    program = 0;
}

void BlockOutline::draw(const BlockPosition& block, const Mat4& projection, const Mat4& view,
                        float height) const {
    if (!isValid())
        return;

    Mat4 model = Mat4::translationYaw(
        {static_cast<float>(block.x), static_cast<float>(block.y), static_cast<float>(block.z)},
        0.0f);
    model.value[5] *= height; // BIOME_SNOW_LAYER: scale the box vertically
    glUseProgram(program);
    glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                       projection.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, view.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE, model.value.data());
    glUniform3f(glGetUniformLocation(program, "outlineColor"), 0.0f, 0.0f, 0.0f);

    const GLboolean blendWasEnabled = glIsEnabled(GL_BLEND);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glBindVertexArray(vao);
    glLineWidth(2.0f);
    glDrawArrays(GL_LINES, 0, 24);
    glLineWidth(1.0f);
    if (blendWasEnabled == GL_FALSE)
        glDisable(GL_BLEND);
    glBindVertexArray(0);
}

// DOOR_OUTLINE
void BlockOutline::drawBox(const BlockPosition& block, const Mat4& projection, const Mat4& view,
                           Vec3 minimum, Vec3 maximum) const {
    if (!isValid())
        return;

    // The unit frame spans -edge .. 1 + edge (see the constructor). Stretch it so the frame
    // sits `edge` outside the box on every side, whatever the size of the box.
    constexpr float edge = 0.003f;
    const float scaleX = (maximum.x - minimum.x + 2.0f * edge) / (1.0f + 2.0f * edge);
    const float scaleY = (maximum.y - minimum.y + 2.0f * edge) / (1.0f + 2.0f * edge);
    const float scaleZ = (maximum.z - minimum.z + 2.0f * edge) / (1.0f + 2.0f * edge);
    Mat4 model{};
    model.value = {scaleX,
                   0.0f,
                   0.0f,
                   0.0f,
                   0.0f,
                   scaleY,
                   0.0f,
                   0.0f,
                   0.0f,
                   0.0f,
                   scaleZ,
                   0.0f,
                   static_cast<float>(block.x) + minimum.x - edge + edge * scaleX,
                   static_cast<float>(block.y) + minimum.y - edge + edge * scaleY,
                   static_cast<float>(block.z) + minimum.z - edge + edge * scaleZ,
                   1.0f};
    glUseProgram(program);
    glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                       projection.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, view.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE, model.value.data());
    glUniform3f(glGetUniformLocation(program, "outlineColor"), 0.0f, 0.0f, 0.0f);

    const GLboolean blendWasEnabled = glIsEnabled(GL_BLEND);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glBindVertexArray(vao);
    glLineWidth(2.0f);
    glDrawArrays(GL_LINES, 0, 24);
    glLineWidth(1.0f);
    if (blendWasEnabled == GL_FALSE)
        glDisable(GL_BLEND);
    glBindVertexArray(0);
}
