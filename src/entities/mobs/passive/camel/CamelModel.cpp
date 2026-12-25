#include "entities/mobs/passive/camel/CamelModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
std::unique_ptr<SkinModel> babyModel;
constexpr float PixelScale = 1.0f / 16.0f;

} // namespace

namespace CamelModel {

namespace {

std::vector<ModelPart> makeParts(bool baby) {
    std::vector<ModelPart> parts(PartCount);
    // UVs and proportions follow the vanilla 128x128 camel skin.
    // The source model faces -Z; these coordinates are reflected for this game's +Z convention.
    parts[Body] = {
        {0.0f, 26.0f, 0.5f}, {-7.5f, -6.0f, -13.5f}, {7.5f, 6.0f, 13.5f}, 0, 25, 0.0f, true};
    parts[Hump] = {
        {0.0f, 37.0f, 0.5f}, {-4.5f, -5.0f, -5.5f}, {4.5f, 0.0f, 5.5f}, 74, 0, 0.0f, true};
    parts[Head] = {{0.0f, 23.0f, 10.0f}, {-3.5f, -1.0f, -4.0f}, {3.5f, 7.0f, 15.0f}, 60, 24};
    parts[Neck] = {{0.0f, 23.0f, 10.0f}, {-3.5f, 7.0f, 8.0f}, {3.5f, 21.0f, 15.0f}, 21, 0};
    parts[Muzzle] = {{0.0f, 23.0f, 10.0f}, {-2.5f, 16.0f, 15.0f}, {2.5f, 21.0f, 21.0f}, 50, 0};
    parts[LeftEar] = {{2.5f, 44.0f, 19.5f}, {-0.5f, -1.5f, -1.0f}, {2.5f, -0.5f, 1.0f}, 45, 0};
    parts[RightEar] = {{-2.5f, 44.0f, 19.5f}, {-2.5f, -1.5f, -1.0f}, {0.5f, -0.5f, 1.0f}, 67, 0};
    parts[RightFrontLeg] = {
        {-4.9f, 23.0f, 10.5f}, {-2.5f, -23.0f, -2.5f}, {2.5f, -2.0f, 2.5f}, 0, 26};
    parts[LeftFrontLeg] = {{4.9f, 23.0f, 10.5f}, {-2.5f, -23.0f, -2.5f}, {2.5f, -2.0f, 2.5f}, 0, 0};
    parts[RightHindLeg] = {
        {-4.9f, 23.0f, -9.5f}, {-2.5f, -23.0f, -2.5f}, {2.5f, -2.0f, 2.5f}, 94, 16};
    parts[LeftHindLeg] = {
        {4.9f, 23.0f, -9.5f}, {-2.5f, -23.0f, -2.5f}, {2.5f, -2.0f, 2.5f}, 58, 16};
    parts[Tail] = {{0.0f, 29.0f, -13.0f}, {-1.5f, -14.0f, 0.0f}, {1.5f, 0.0f, 0.0f}, 122, 0};
    // Sit animation: the hump, head, neck, muzzle and tail follow the body; the ears follow
    // the head. Nothing changes while the camel stands still (the pivots are the same).
    for (const Part part : {Hump, Head, Neck, Muzzle, Tail})
        parts[part].parent = Body;
    parts[LeftEar].parent = Head;
    parts[RightEar].parent = Head;
    if (baby) {
        for (ModelPart& part : parts) {
            part.u /= 2;
            part.v /= 2;
            part.uvScale = 0.5f;
        }
    }
    return parts;
}

} // namespace

bool initialize() {
    model = std::make_unique<SkinModel>("assets/textures/entity/camel/camel.png", makeParts(false),
                                        PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load the camel skin\n";
        model.reset();
        return false;
    }
    babyModel = std::make_unique<SkinModel>("assets/textures/entity/camel/camel_baby.png",
                                            makeParts(true), PixelScale);
    if (!babyModel->isValid()) {
        std::cerr << "Could not load the baby camel skin\n";
        babyModel.reset();
    }
    return true;
}

void shutdown() {
    model.reset();
    babyModel.reset();
}

const SkinModel* get(bool baby) {
    return baby && babyModel != nullptr ? babyModel.get() : model.get();
}

} // namespace CamelModel
