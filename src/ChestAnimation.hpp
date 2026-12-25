#pragma once
// CHEST_ANIMATION: a chest whose lid opens and closes. Header only.
#include "World.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <memory>
#include <vector>

class ChestAnimation {
  public:
    static constexpr float OpenSeconds = 0.35f;
    static constexpr float SettleSeconds = 0.2f; // keep drawing until the block mesh is back

    // Call once per frame. `open` + (x, y, z): the chest that is on screen right now.
    void update(World& world, float deltaTime, bool open, int x, int y, int z) {
        Block block = Block::Air;
        const bool valid =
            open && world.tryGetBlockAtWorld(x, y, z, block) && block == Block::Chest;
        if (valid && active && (x != cellX || y != cellY || z != cellZ)) {
            finish(world); // another chest: put the old one back at once
        }
        if (valid && !active) {
            active = true;
            hidden = false;
            angle = 0.0f;
            settle = 0.0f;
            cellX = x;
            cellY = y;
            cellZ = z;
        }
        if (!active)
            return;
        const bool sameChest = valid && x == cellX && y == cellY && z == cellZ;
        const float step = deltaTime / OpenSeconds;
        angle = sameChest ? std::min(1.0f, angle + step) : std::max(0.0f, angle - step);
        if (angle > 0.0f && !hidden) {
            hidden = world.setTransientBlockAtWorld(cellX, cellY, cellZ, Block::Air);
        }
        if (angle <= 0.0f && !sameChest) {
            if (hidden) {
                world.setTransientBlockAtWorld(cellX, cellY, cellZ, Block::Chest);
                hidden = false;
            }
            settle += deltaTime;
            if (settle >= SettleSeconds)
                active = false;
        }
    }

    void draw(GLuint program) {
        if (!active)
            return;
        if (!model && !modelFailed) {
            // CHEST_GL_FIX: made in the middle of a frame, so old GL errors must not
            // count, and the bindings the frame relies on must come back.
            GLint previousTexture = 0;
            GLint previousVao = 0;
            GLint previousBuffer = 0;
            glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
            glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
            glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousBuffer);
            while (glGetError() != GL_NO_ERROR) {
            }
            std::vector<ModelPart> parts;
            parts.push_back(ModelPart{{0, 0, 0}, {-7, 0, -7}, {7, 10, 7}, 0, 19}); // body
            parts.push_back(
                ModelPart{{0, 10, -7}, {-7, 0, 0}, {7, 5, 14}, 0, 0}); // lid, hinged at the back
            parts.push_back(ModelPart{{0, 10, -7}, {-1, -2, 14}, {1, 2, 15}, 0, 0}); // latch
            parts[2].parent = 1;
            model = std::make_unique<SkinModel>("assets/textures/entity/chest/normal_anim.png",
                                                parts, 1.0f / 16.0f);
            if (!model->isValid())
                model.reset();
            modelFailed = model == nullptr; // do not retry every frame
            glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
            glBindVertexArray(static_cast<GLuint>(previousVao));
            glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousBuffer));
        }
        if (!model)
            return;
        const float eased = 1.0f - (1.0f - angle) * (1.0f - angle) * (1.0f - angle);
        const float angles[3] = {0.0f, -90.0f * eased, 0.0f}; // negative lifts the front
        model->draw(program,
                    {static_cast<float>(cellX) + 0.5f, static_cast<float>(cellY),
                     static_cast<float>(cellZ) + 0.5f},
                    0.0f, angles, 3);
    }

  private:
    void finish(World& world) {
        if (hidden)
            world.setTransientBlockAtWorld(cellX, cellY, cellZ, Block::Chest);
        hidden = false;
        active = false;
        angle = 0.0f;
    }

    std::unique_ptr<SkinModel> model;
    bool modelFailed{false};
    bool active{false};
    bool hidden{false};
    float angle{0.0f};
    float settle{0.0f};
    int cellX{0};
    int cellY{0};
    int cellZ{0};
};
