#pragma once

#include "EndModelPart.hpp"

#include <GL/glew.h>

#include <array>
#include <cstddef>
#include <string>
#include <vector>

namespace end_dim {

class SkinModel {
public:
    using Matrix = std::array<float, 16>; // column-major, like OpenGL

    SkinModel(const std::string& skinPath, std::vector<ModelPart> modelParts,
              float pixelScale);
    ~SkinModel();

    SkinModel(const SkinModel&) = delete;
    SkinModel& operator=(const SkinModel&) = delete;

    bool isValid() const { return vao != 0 && texture != 0; }

    // Legacy flat API: per-part pitch (and optional roll) in degrees.
    void draw(GLuint shaderProgram, Vec3 feetPosition, float yawDegrees,
              const float* partAngles, std::size_t angleCount,
              const float* partRoll = nullptr) const;

    // Hierarchical API: every part gets a full pitch/yaw/roll pose and
    // inherits the transform of its parent part.
    void drawPosed(GLuint shaderProgram, Vec3 feetPosition, float yawDegrees,
                   const PartPose* poses, std::size_t poseCount) const;

    // Pure math (no OpenGL): world matrix of every part. Public so it can be
    // unit-tested without a GL context.
    static std::vector<Matrix> computePartMatrices(
        const std::vector<ModelPart>& parts, float pixelScale,
        const Matrix& base, const PartPose* poses, std::size_t poseCount);

private:
    GLuint vao{0};
    GLuint vbo{0};
    GLuint texture{0};
    float scale{1.0f};
    std::vector<ModelPart> parts;
    std::vector<float> localVertices;
    std::vector<std::size_t> firstVertex;
};

}
