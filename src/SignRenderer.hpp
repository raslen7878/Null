#pragma once
// WOOD_SIGN_TEXT: draws the text of the signs in the world and the screen of the editor.
// It has its own small shader; the quads come from SignText.hpp. The OpenGL state it touches is
// put back when it is done.
#include "Math.hpp"
#include "Sign.hpp"
#include "SignText.hpp"
#include "UiAssets.hpp"
#include "World.hpp"

#include <GL/glew.h>

#include <iostream>
#include <vector>

class SignRenderer {
  public:
    SignRenderer() = default;
    ~SignRenderer() {
        clear();
    }
    SignRenderer(const SignRenderer&) = delete;
    SignRenderer& operator=(const SignRenderer&) = delete;

    bool initialize() {
        clear();
        program = createProgram();
        if (program == 0)
            return false;
        glGenVertexArrays(1, &vao);
        glGenBuffers(1, &vbo);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        const GLsizei stride = SignVertexFloats * static_cast<GLsizei>(sizeof(float));
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<const void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<const void*>(5 * sizeof(float)));
        glEnableVertexAttribArray(2);
        glBindVertexArray(0);
        glBindBuffer(GL_ARRAY_BUFFER, 0);
        return true;
    }

    void clear() {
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

    bool isValid() const {
        return program != 0 && vao != 0 && vbo != 0;
    }

    // The width table of the font as a plain array (256 entries).
    static void fontTable(const UiAssets& assets, float* table) {
        for (int code = 0; code < 256; ++code) {
            table[code] = assets.advance[code];
        }
    }

    // The text of the signs within 32 blocks of `camera`. A sign whose block is gone is forgotten.
    void drawWorldText(const World& world, SignManager& signs, const UiAssets& assets,
                       const Mat4& projection, const Mat4& view, Vec3 camera) {
        if (!isValid() || !assets.hasFont() || signs.all().empty())
            return;
        float table[256];
        fontTable(assets, table);
        constexpr float radius = 32.0f;
        std::vector<float> vertices;
        std::vector<SignKey> gone;
        for (const auto& entry : signs.all()) {
            const SignKey& key = entry.first;
            const float dx = static_cast<float>(key.x) + 0.5f - camera.x;
            const float dy = static_cast<float>(key.y) + 0.5f - camera.y;
            const float dz = static_cast<float>(key.z) + 0.5f - camera.z;
            if (dx * dx + dy * dy + dz * dz > radius * radius)
                continue;
            Block block = Block::Air;
            if (!world.tryGetBlockAtWorld(key.x, key.y, key.z, block))
                continue; // not loaded
            if (!isSignBlock(block)) {
                gone.push_back(key);
                continue;
            }
            appendSignWorldText(vertices, key, block, entry.second, table);
        }
        for (const SignKey& key : gone)
            signs.erase(key.x, key.y, key.z);
        if (!vertices.empty())
            draw(vertices, projection, view, assets.font, true);
    }

    // The editor screen over the world (pixels, 0 0 at the top left).
    void drawEditor(const UiAssets& assets, int width, int height, const SignEditState& state,
                    double time) {
        if (!isValid() || !assets.hasFont() || width <= 0 || height <= 0)
            return;
        float table[256];
        fontTable(assets, table);
        std::vector<float> vertices;
        appendSignEditor(vertices, width, height, state, time, table);
        Mat4 screen = Mat4::identity();
        const float w = static_cast<float>(width);
        const float h = static_cast<float>(height);
        screen.value = {2.0f / w, 0.0f, 0.0f,  0.0f, 0.0f,  -2.0f / h, 0.0f, 0.0f,
                        0.0f,     0.0f, -1.0f, 0.0f, -1.0f, 1.0f,      0.0f, 1.0f};
        draw(vertices, screen, Mat4::identity(), assets.font, false);
    }

  private:
    GLuint program{0};
    GLuint vao{0};
    GLuint vbo{0};

    static GLuint compile(GLenum type, const char* source) {
        const GLuint shader = glCreateShader(type);
        glShaderSource(shader, 1, &source, nullptr);
        glCompileShader(shader);
        GLint success = GL_FALSE;
        glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
        if (success == GL_FALSE) {
            char message[1024]{};
            glGetShaderInfoLog(shader, sizeof(message), nullptr, message);
            std::cerr << "Sign text shader compilation failed: " << message << '\n';
            glDeleteShader(shader);
            return 0;
        }
        return shader;
    }

    static GLuint createProgram() {
        constexpr const char* vertexSource = R"(#version 330 core
layout (location = 0) in vec3 position;
layout (location = 1) in vec2 uv;
layout (location = 2) in vec4 color;
uniform mat4 projection;
uniform mat4 view;
out vec2 vUv;
out vec4 vColor;
void main() {
    vUv = uv;
    vColor = color;
    gl_Position = projection * view * vec4(position, 1.0);
})";
        constexpr const char* fragmentSource = R"(#version 330 core
in vec2 vUv;
in vec4 vColor;
uniform sampler2D font;
out vec4 fragmentColor;
void main() {
    // u < 0: a flat colour; otherwise a glyph of the font (only its shape counts)
    if (vUv.x >= 0.0 && texture(font, vUv).a < 0.5) discard;
    fragmentColor = vColor;
})";
        const GLuint vertex = compile(GL_VERTEX_SHADER, vertexSource);
        if (vertex == 0)
            return 0;
        const GLuint fragment = compile(GL_FRAGMENT_SHADER, fragmentSource);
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
            std::cerr << "Sign text shader linking failed: " << message << '\n';
            glDeleteProgram(result);
            return 0;
        }
        return result;
    }

    void draw(const std::vector<float>& vertices, const Mat4& projection, const Mat4& view,
              GLuint font, bool worldSpace) {
        GLint previousProgram = 0;
        GLint previousArrayBuffer = 0;
        GLint previousVertexArray = 0;
        GLint previousActiveTexture = 0;
        GLint previousTexture = 0;
        GLboolean previousDepthMask = GL_TRUE;
        glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
        glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousArrayBuffer);
        glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVertexArray);
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);
        const GLboolean depthTest = glIsEnabled(GL_DEPTH_TEST);
        const GLboolean blend = glIsEnabled(GL_BLEND);
        const GLboolean cull = glIsEnabled(GL_CULL_FACE);
        const GLboolean offset = glIsEnabled(GL_POLYGON_OFFSET_FILL);

        if (worldSpace)
            glEnable(GL_DEPTH_TEST);
        else
            glDisable(GL_DEPTH_TEST);
        glDepthMask(worldSpace ? GL_TRUE : GL_FALSE);
        glEnable(GL_BLEND);
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
        glDisable(GL_CULL_FACE);
        if (worldSpace) {
            glEnable(GL_POLYGON_OFFSET_FILL);
            glPolygonOffset(-1.0f, -1.0f);
        } else {
            glDisable(GL_POLYGON_OFFSET_FILL);
        }

        glUseProgram(program);
        glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                           projection.value.data());
        glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, view.value.data());
        glUniform1i(glGetUniformLocation(program, "font"), 0);
        glBindTexture(GL_TEXTURE_2D, font);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                     vertices.data(), GL_STREAM_DRAW);
        glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(vertices.size() / SignVertexFloats));

        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActiveTexture));
        glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousArrayBuffer));
        glBindVertexArray(static_cast<GLuint>(previousVertexArray));
        glUseProgram(static_cast<GLuint>(previousProgram));
        glDepthMask(previousDepthMask);
        if (depthTest == GL_FALSE)
            glDisable(GL_DEPTH_TEST);
        else
            glEnable(GL_DEPTH_TEST);
        if (blend == GL_FALSE)
            glDisable(GL_BLEND);
        else
            glEnable(GL_BLEND);
        if (cull == GL_FALSE)
            glDisable(GL_CULL_FACE);
        else
            glEnable(GL_CULL_FACE);
        if (offset == GL_FALSE)
            glDisable(GL_POLYGON_OFFSET_FILL);
        else
            glEnable(GL_POLYGON_OFFSET_FILL);
    }
};
