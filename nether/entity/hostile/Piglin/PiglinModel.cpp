#include "PiglinModel.hpp"

#include <memory>
#include <vector>

namespace {
std::unique_ptr<SkinModel> globalModel;
GLuint piglinTextureID = 0;

void buildPiglinModel() {
    std::vector<ModelPart> parts(PiglinModel::PartCount);

    // Head
    parts[PiglinModel::Head] = {
        {0.0f, 1.65f, 0.0f},
        {-4.0f, -4.0f, -4.0f},
        { 4.0f,  4.0f,  4.0f},
        0, 0
    };

    // Right ear
    parts[PiglinModel::RightEar] = {
        {-4.0f, 1.65f, 0.0f},
        {-2.0f, -2.0f, -1.0f},
        { 0.0f,  2.0f,  1.0f},
        32, 0
    };

    // Left ear
    parts[PiglinModel::LeftEar] = {
        {4.0f, 1.65f, 0.0f},
        {0.0f, -2.0f, -1.0f},
        {2.0f,  2.0f,  1.0f},
        32, 10
    };

    // Body
    parts[PiglinModel::Body] = {
        {0.0f, 1.1f, 0.0f},
        {-4.0f, -5.0f, -2.0f},
        { 4.0f,  5.0f,  2.0f},
        16, 16
    };

    // Right arm
    parts[PiglinModel::RightArm] = {
        {-5.0f, 1.1f, 0.0f},
        {-2.0f, -5.0f, -2.0f},
        { 2.0f,  5.0f,  2.0f},
        40, 16
    };

    // Left arm
    parts[PiglinModel::LeftArm] = {
        {5.0f, 1.1f, 0.0f},
        {-2.0f, -5.0f, -2.0f},
        { 2.0f,  5.0f,  2.0f},
        32, 48
    };

    // Right leg
    parts[PiglinModel::RightLeg] = {
        {-2.0f, 0.375f, 0.0f},
        {-2.0f, -3.0f, -2.0f},
        { 2.0f,  3.0f,  2.0f},
        0, 16
    };

    // Left leg
    parts[PiglinModel::LeftLeg] = {
        {2.0f, 0.375f, 0.0f},
        {-2.0f, -3.0f, -2.0f},
        { 2.0f,  3.0f,  2.0f},
        16, 48
    };

    globalModel = std::make_unique<SkinModel>(
        NETHER_PIGLIN_TEXTURE_PATH,
        std::move(parts),
        1.0f / 16.0f
    );
}
}

const SkinModel* PiglinModel::get() {
    if (!globalModel) {
        buildPiglinModel();
    }
    return globalModel.get();
}

GLuint PiglinModel::getTextureID() {
    return piglinTextureID;
}

void PiglinModel::loadTexture(const std::string& path) {
    // SkinModel يتكفل بتحميل الـtexture من skinPath.
    (void)path;
}
