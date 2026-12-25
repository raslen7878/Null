#pragma once

#include "Math.hpp"

#include <GL/glew.h>

class World;

class ShadowMap {
  public:
    bool initialize();
    void render(const World& world, Vec3 target, Vec3 sunDirection, GLuint blockAtlas);
    void bind(GLuint program) const;
    void clear();
    bool isReady() const {
        return framebuffer != 0;
    }

  private:
    static constexpr GLsizei Resolution = 1024;
    GLuint framebuffer{0};
    GLuint depthTexture{0};
    GLuint depthProgram{0};
    Mat4 lightSpaceMatrix{Mat4::identity()};
    bool shadowsEnabled{false};
};
