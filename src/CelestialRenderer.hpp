#pragma once

#include "DayNightCycle.hpp"
#include "Math.hpp"

#include <GL/glew.h>

#include <array>
#include <string>

class CelestialRenderer {
  public:
    bool initialize(const std::string& textureDirectory);
    void draw(GLuint program, const Mat4& projection, const Mat4& view, const Camera& camera,
              const DayNightCycle& cycle);
    void clear();

  private:
    static constexpr int MoonTextureCount = 8;
    GLuint vao{0};
    GLuint vbo{0};
    GLuint sunTexture{0};
    std::array<GLuint, MoonTextureCount> moonTextures{};
    std::array<float, 30> vertices{};

    void drawBody(GLuint program, const Mat4& projection, const Mat4& view, const Camera& camera,
                  Vec3 direction, GLuint texture);
};
