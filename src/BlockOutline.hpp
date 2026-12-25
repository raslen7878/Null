#pragma once

#include "BlockRaycast.hpp"
#include "Math.hpp"

#include <GL/glew.h>

class BlockOutline {
  public:
    BlockOutline();
    ~BlockOutline();

    BlockOutline(const BlockOutline&) = delete;
    BlockOutline& operator=(const BlockOutline&) = delete;

    bool isValid() const {
        return program != 0 && vao != 0 && vbo != 0;
    }
    void clear();
    // `height` < 1 draws a flat box (snow layer).
    void draw(const BlockPosition& block, const Mat4& projection, const Mat4& view,
              float height = 1.0f) const;

    // DOOR_OUTLINE: the frame of a box inside the block (`minimum` / `maximum` are 0..1 in the
    // block), e.g. the thin board of a door.
    void drawBox(const BlockPosition& block, const Mat4& projection, const Mat4& view, Vec3 minimum,
                 Vec3 maximum) const;

  private:
    GLuint program{0};
    GLuint vao{0};
    GLuint vbo{0};
};
