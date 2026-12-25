#pragma once

#include <GL/glew.h>

#include "Math.hpp"

class PlayerModel {
  public:
    // Create, draw, and destroy this renderer only while its OpenGL context is current.
    PlayerModel();
    ~PlayerModel();

    PlayerModel(const PlayerModel&) = delete;
    PlayerModel& operator=(const PlayerModel&) = delete;

    void draw(GLuint shaderProgram, Vec3 feetPosition, float yawDegrees) const;

  private:
    GLuint vao{0};
    GLuint vbo{0};
    GLsizei vertexCount{0};
};
