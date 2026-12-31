#pragma once

#include "Chunk.hpp"

#include <GL/glew.h>

#include <array>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <utility>
#include <vector>

struct BlockBreakParticle {
    Block type{Block::Air};
    BlockFace textureFace{BlockFace::Left};
    Vec3 position{};
    Vec3 previousPosition{};
    Vec3 velocity{};
    float size{0.1f};
    float startSize{0.1f};
    float targetSize{0.1f};
    float rotationX{0.0f};
    float rotationY{0.0f};
    float angularVelocityX{0.0f};
    float angularVelocityY{0.0f};
    float gravityScale{1.0f};
    float airDrag{0.08f};
    float floorFriction{0.68f};
    float restitution{0.08f};
    float age{0.0f};
    float lifetime{0.6f};
    float sampleU{0.0f}; // top-left of the random 4x4 pixel piece of the texture
    float sampleV{0.0f};
    float tintRed{1.0f};
    float tintGreen{1.0f};
    float tintBlue{1.0f};
    float tintMode{0.0f};
    int itemTile{-1}; // EATING_PARTICLES: ui atlas tile of a food item (-1 = piece of a block)
};

class BlockBreakParticles {
  public:
    static constexpr std::size_t MaximumParticlesPerRenderType = 16384;
    static constexpr std::size_t MaximumParticles = MaximumParticlesPerRenderType * 2;
    static constexpr std::size_t ReservoirStart = 12288;
    static constexpr std::size_t ParticlesPerBurst = 14;
    static constexpr float SizeGrowthDuration = 0.11f;
    static constexpr std::size_t EatParticlesPerBite = 5; // EATING_PARTICLES

    bool initializeRenderer();
    void clearRenderer();
    void clearParticles();
    // PARTICLE_LIGHT: brightness (0..1) of a position; without it pieces are full bright
    void setLightSampler(std::function<float(Vec3)> sampler) {
        lightSampler = std::move(sampler);
    }
    using SpawnHandler = std::function<bool(BlockBreakParticle)>;
    void setSpawnHandler(SpawnHandler handler) { spawnHandler = std::move(handler); }
    bool spawnBurst(Block type, Vec3 blockPosition,
                    const std::array<float, 4>& tint = {1.0f, 1.0f, 1.0f, 0.0f});
    // MC_PARTICLES: one small piece from the face that is being mined.
    bool spawnHit(Block type, Vec3 blockPosition, BlockFace face,
                  const std::array<float, 4>& tint);
    bool spawnParticle(BlockBreakParticle particle);
    // LANDING_DUST: pieces of the block under the feet (a ring on landing, a trail while
    // sprinting).
    bool spawnLandingDust(Block type, Vec3 feet, float fallDistance);
    bool spawnSprintDust(Block type, Vec3 feet, Vec3 velocity);
    // EATING_PARTICLES: pieces of a food icon (ui atlas tile) thrown out of the mouth.
    bool spawnEatBurst(int uiTile, Vec3 mouth, Vec3 forward,
                       std::size_t amount = EatParticlesPerBite);
    void update(float deltaTime, const std::function<bool(Vec3, float)>& collides);
    void draw(const Mat4& projection, const Mat4& view, GLuint atlas, GLuint uiAtlas = 0,
              float partialTick = 1.0f);

    std::size_t particleCount() const {
        return particles.size();
    }
    const std::vector<BlockBreakParticle>& particleView() const {
        return particles;
    }

  private:
    std::vector<BlockBreakParticle> particles;
    // Admissions are flushed after active particles have ticked, matching the engine tick order.
    std::vector<BlockBreakParticle> pendingParticles;
    std::vector<float> vertices;
    GLuint program{0};
    GLuint vao{0};
    GLuint vbo{0};
    std::uint32_t randomState{0x4d56584fU};
    SpawnHandler spawnHandler;
    std::function<float(Vec3)> lightSampler; // PARTICLE_LIGHT

    std::uint32_t nextRandom();
    std::size_t availableParticleSlots(bool itemBatch = false) const;
    bool queueParticle(BlockBreakParticle particle);
    bool queueParticleDirect(BlockBreakParticle particle);
    void drawBatch(const Mat4& projection, const Mat4& view, GLuint atlas, bool itemBatch,
                   float partialTick);
};
