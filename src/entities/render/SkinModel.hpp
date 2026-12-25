#pragma once

#include <GL/glew.h>

#include "Math.hpp"
#include "entities/render/ModelPart.hpp"

#include <cstddef>
#include <string>
#include <vector>

class SkinModel {
  public:
    // Create, draw and destroy only while the OpenGL context is current.
    SkinModel(const std::string& skinPath, std::vector<ModelPart> modelParts, float pixelScale);
    SkinModel(const struct LoadedImage& skin, std::vector<ModelPart> modelParts, float pixelScale);
    ~SkinModel();

    SkinModel(const SkinModel&) = delete;
    SkinModel& operator=(const SkinModel&) = delete;

    bool isValid() const {
        return vao != 0 && texture != 0;
    }

    // partAngles: one rotation (degrees, around X) per part, around its pivot.
    // partYaw / partRoll (optional): extra rotation around Y / Z per part, applied
    // in the same order as Minecraft (pitch, then yaw, then roll) around the pivot.
    // bodyPitchDegrees: tilts the WHOLE body around X at pitchPivot (blocks, relative
    // to the feet), then bodyOffset moves it (both in the entity's yaw frame).
    void draw(GLuint shaderProgram, Vec3 feetPosition, float yawDegrees, const float* partAngles,
              std::size_t angleCount, float hurtAmount = 0.0f, float rollDegrees = 0.0f,
              const float* partYaw = nullptr, const float* partRoll = nullptr,
              float bodyPitchDegrees = 0.0f, Vec3 pitchPivot = Vec3{0.0f, 0.0f, 0.0f},
              Vec3 bodyOffset = Vec3{0.0f, 0.0f, 0.0f}, Vec3 bodyScale = Vec3{1.0f, 1.0f, 1.0f},
              Vec3 tintColor = Vec3{1.0f, 0.1f, 0.1f},
              // partOffset (optional): one offset per part, in skin pixels (the units of
              // the part boxes), applied before the part's rotations (sitting camel...).
              const Vec3* partOffset = nullptr,
              // ITEM_IN_HAND: receives the final model matrix of every part (world space).
              std::vector<Mat4>* partModelsOut = nullptr) const;

  private:
    GLuint vao{0};
    GLuint vbo{0};
    GLuint texture{0};
    float scale;
    std::vector<ModelPart> parts;

    void initializeMesh(int textureWidth, int textureHeight);
};
