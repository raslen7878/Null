#pragma once

// WATER_ANIM: plays the water animation inside the block atlas.

#include <GL/glew.h>

#include <string>
#include <vector>

class WaterAnimation {
  public:
    // The atlas must already hold frame 0 in the water tile (generate_atlas.py does).
    // Call only while the OpenGL context is current.
    bool initialize(GLuint blockAtlas, const std::string& framesPath);
    void update(float deltaTime);
    bool isActive() const {
        return frameCount > 1;
    }

  private:
    GLuint atlas{0};
    std::vector<unsigned char> frames;
    int frameCount{0};
    int currentFrame{0};
    int cellX{0};
    int cellY{0};
    float timer{0.0f};
    bool regenerateMipmaps{false};

    void upload() const;
};
