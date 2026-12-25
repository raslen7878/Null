#pragma once

#include <GL/glew.h>
#include "entities/render/SkinModel.hpp"
#include <string>

class PiglinModel {
public:
    enum Part {
        Head = 0,
        Body,
        RightArm,
        LeftArm,
        RightLeg,
        LeftLeg,
        RightEar,
        LeftEar,
        PartCount
    };

    static const SkinModel* get();
    static GLuint getTextureID();
    static void loadTexture(const std::string& path);
};
