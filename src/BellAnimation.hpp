#pragma once
// BELL: the swinging body of every bell that is ringing. Header only.
#include "BellShape.hpp"
#include "World.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <cmath>
#include <memory>
#include <vector>

class BellAnimation {
  public:
    static constexpr float RingSeconds = 2.5f;

    // Returns true when there is a bell at the cell (the caller plays the sound).
    bool ring(World& world, int x, int y, int z) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block) || !isBellBlock(block))
            return false;
        if (failed) // no swinging model: keep the still body visible, only the sound
            return true;
        world.setTransientBlockAtWorld(x, y, z, bellWithRinging(block, true));
        for (Ring& r : rings) {
            if (r.x == x && r.y == y && r.z == z) {
                r.time = 0.0f;
                return true;
            }
        }
        rings.push_back({x, y, z, 0.0f});
        return true;
    }

    void update(World& world, float deltaTime) {
        for (std::size_t i = 0; i < rings.size();) {
            Ring& r = rings[i];
            r.time += deltaTime;
            Block block = Block::Air;
            const bool there =
                world.tryGetBlockAtWorld(r.x, r.y, r.z, block) && isBellBlock(block);
            if (there && r.time >= RingSeconds && isBellRinging(block))
                world.setTransientBlockAtWorld(r.x, r.y, r.z, bellWithRinging(block, false));
            // keep drawing a moment after, until the block mesh is back
            if (!there || r.time >= RingSeconds + 0.2f)
                rings.erase(rings.begin() + static_cast<std::ptrdiff_t>(i));
            else
                ++i;
        }
    }

    void draw(World& world, GLuint program) {
        if (rings.empty() || failed)
            return;
        if (!model) {
            GLint texture = 0, vao = 0, buffer = 0; // the frame relies on these bindings
            glGetIntegerv(GL_TEXTURE_BINDING_2D, &texture);
            glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &vao);
            glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &buffer);
            while (glGetError() != GL_NO_ERROR) { // old GL errors must not fail the upload
            }
            std::vector<ModelPart> parts;
            parts.push_back(ModelPart{{0, 12, 0}, {-3, -6, -3}, {3, 1, 3}, 0, 0});  // body
            parts.push_back(ModelPart{{0, 12, 0}, {-4, -8, -4}, {4, -6, 4}, 0, 13}); // rim
            parts[1].parent = 0;
            model = std::make_unique<SkinModel>("assets/textures/entity/bell/bell_body.png",
                                                parts, 1.0f / 16.0f);
            if (!model->isValid()) {
                model.reset();
                failed = true;
            }
            glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(texture));
            glBindVertexArray(static_cast<GLuint>(vao));
            glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(buffer));
        }
        if (!model)
            return;
        for (const Ring& r : rings) {
            Block block = Block::Air;
            if (!world.tryGetBlockAtWorld(r.x, r.y, r.z, block) || !isBellBlock(block))
                continue;
            const float fade = std::max(0.0f, 1.0f - r.time / RingSeconds);
            const float angles[2] = {35.0f * fade * std::sin(r.time * 9.0f), 0.0f};
            const float yaw = 90.0f * static_cast<float>(bellFacing(block)) +
                              (bellAttach(block) == BellWall ? 90.0f : 0.0f);
            model->draw(program,
                        {static_cast<float>(r.x) + 0.5f, static_cast<float>(r.y),
                         static_cast<float>(r.z) + 0.5f},
                        yaw, angles, 2);
        }
    }

  private:
    struct Ring {
        int x, y, z;
        float time;
    };
    std::vector<Ring> rings;
    std::unique_ptr<SkinModel> model;
    bool failed{false};
};
