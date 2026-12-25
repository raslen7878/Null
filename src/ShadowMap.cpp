#include "ShadowMap.hpp"

#include "World.hpp"

#include <algorithm>
#include <iostream>

namespace {

GLuint compileDepthShader(GLenum type, const char* source) {
    const GLuint shader = glCreateShader(type);
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint success = GL_FALSE;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
    if (success == GL_FALSE) {
        char message[1024]{};
        glGetShaderInfoLog(shader, sizeof(message), nullptr, message);
        std::cerr << "Shadow shader compilation failed: " << message << '\n';
        glDeleteShader(shader);
        return 0;
    }
    return shader;
}

GLuint createDepthProgram() {
    constexpr const char* vertexSource = R"(#version 330 core
layout (location = 0) in vec3 position;
layout (location = 1) in vec2 textureCoordinates;
uniform mat4 lightSpaceMatrix;
out vec2 fragmentTextureCoordinates;
void main() {
    fragmentTextureCoordinates = textureCoordinates;
    gl_Position = lightSpaceMatrix * vec4(position, 1.0);
})";
    constexpr const char* fragmentSource = R"(#version 330 core
in vec2 fragmentTextureCoordinates;
uniform sampler2D textureAtlas;
void main() {
    if (texture(textureAtlas, fragmentTextureCoordinates).a < 0.5) discard;
})";
    const GLuint vertex = compileDepthShader(GL_VERTEX_SHADER, vertexSource);
    if (vertex == 0)
        return 0;
    const GLuint fragment = compileDepthShader(GL_FRAGMENT_SHADER, fragmentSource);
    if (fragment == 0) {
        glDeleteShader(vertex);
        return 0;
    }
    const GLuint program = glCreateProgram();
    glAttachShader(program, vertex);
    glAttachShader(program, fragment);
    glLinkProgram(program);
    glDeleteShader(vertex);
    glDeleteShader(fragment);
    GLint success = GL_FALSE;
    glGetProgramiv(program, GL_LINK_STATUS, &success);
    if (success == GL_FALSE) {
        char message[1024]{};
        glGetProgramInfoLog(program, sizeof(message), nullptr, message);
        std::cerr << "Shadow shader link failed: " << message << '\n';
        glDeleteProgram(program);
        return 0;
    }
    return program;
}

} // namespace

bool ShadowMap::initialize() {
    clear();
    depthProgram = createDepthProgram();
    if (depthProgram == 0)
        return false;
    glGenTextures(1, &depthTexture);
    glBindTexture(GL_TEXTURE_2D, depthTexture);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_DEPTH_COMPONENT24, Resolution, Resolution, 0,
                 GL_DEPTH_COMPONENT, GL_FLOAT, nullptr);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_BORDER);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_BORDER);
    constexpr float border[] = {1.0f, 1.0f, 1.0f, 1.0f};
    glTexParameterfv(GL_TEXTURE_2D, GL_TEXTURE_BORDER_COLOR, border);

    glGenFramebuffers(1, &framebuffer);
    glBindFramebuffer(GL_FRAMEBUFFER, framebuffer);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_TEXTURE_2D, depthTexture, 0);
    glDrawBuffer(GL_NONE);
    glReadBuffer(GL_NONE);
    const GLenum status = glCheckFramebufferStatus(GL_FRAMEBUFFER);
    glBindFramebuffer(GL_FRAMEBUFFER, 0);
    if (framebuffer == 0 || depthTexture == 0 || status != GL_FRAMEBUFFER_COMPLETE) {
        std::cerr << "Shadow map framebuffer unavailable; continuing without dynamic shadows\n";
        clear();
        return false;
    }
    glUseProgram(depthProgram);
    glUniform1i(glGetUniformLocation(depthProgram, "textureAtlas"), 0);
    return true;
}

void ShadowMap::render(const World& world, Vec3 target, Vec3 sunDirection, GLuint blockAtlas) {
    if (!isReady() || sunDirection.y <= 0.02f) {
        shadowsEnabled = false;
        return;
    }
    sunDirection = normalize(sunDirection);
    const Vec3 lightPosition = target + sunDirection * 120.0f;
    const Vec3 up =
        std::abs(sunDirection.y) > 0.95f ? Vec3{0.0f, 0.0f, 1.0f} : Vec3{0.0f, 1.0f, 0.0f};
    constexpr float extent = 80.0f;
    constexpr float nearPlane = 1.0f;
    constexpr float farPlane = 260.0f;
    const Mat4 lightProjection =
        Mat4::orthographic(-extent, extent, -extent, extent, nearPlane, farPlane);
    const Mat4 lightView = Mat4::lookAt(lightPosition, target, up);
    lightSpaceMatrix = lightProjection * lightView;

    GLint previousFramebuffer = 0;
    GLint previousViewport[4]{};
    GLboolean previousDepthMask = GL_TRUE;
    const GLboolean depthTestEnabled = glIsEnabled(GL_DEPTH_TEST);
    glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &previousFramebuffer);
    glGetIntegerv(GL_VIEWPORT, previousViewport);
    glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);
    glBindFramebuffer(GL_FRAMEBUFFER, framebuffer);
    glViewport(0, 0, Resolution, Resolution);
    glEnable(GL_DEPTH_TEST);
    glDepthMask(GL_TRUE);
    glClear(GL_DEPTH_BUFFER_BIT);
    glUseProgram(depthProgram);
    glUniformMatrix4fv(glGetUniformLocation(depthProgram, "lightSpaceMatrix"), 1, GL_FALSE,
                       lightSpaceMatrix.value.data());
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, blockAtlas);
    world.draw();
    glBindFramebuffer(GL_FRAMEBUFFER, static_cast<GLuint>(previousFramebuffer));
    glViewport(previousViewport[0], previousViewport[1], previousViewport[2], previousViewport[3]);
    glDepthMask(previousDepthMask);
    if (depthTestEnabled == GL_FALSE)
        glDisable(GL_DEPTH_TEST);
    shadowsEnabled = true;
}

void ShadowMap::bind(GLuint program) const {
    glUseProgram(program);
    glUniformMatrix4fv(glGetUniformLocation(program, "lightSpaceMatrix"), 1, GL_FALSE,
                       lightSpaceMatrix.value.data());
    glUniform1f(glGetUniformLocation(program, "shadowsEnabled"), shadowsEnabled ? 1.0f : 0.0f);
    glUniform1i(glGetUniformLocation(program, "shadowMap"), 1);
    glActiveTexture(GL_TEXTURE1);
    glBindTexture(GL_TEXTURE_2D, depthTexture);
    glActiveTexture(GL_TEXTURE0);
}

void ShadowMap::clear() {
    if (depthProgram != 0)
        glDeleteProgram(depthProgram);
    if (framebuffer != 0)
        glDeleteFramebuffers(1, &framebuffer);
    if (depthTexture != 0)
        glDeleteTextures(1, &depthTexture);
    depthProgram = 0;
    framebuffer = 0;
    depthTexture = 0;
    shadowsEnabled = false;
}
