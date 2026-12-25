#pragma once

#include "AmbientParticles.hpp"
#include "BlockBreakParticles.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <string>

enum class ParticleType : std::uint8_t {
    BlockFragment,
    ItemFragment,
    Dust,
    Ambient,
    Count
};

enum class ParticleRenderType : std::uint8_t {
    TerrainAtlas,
    ItemAtlas,
    SpriteAtlas,
    Count
};

enum class ParticleGroup : std::uint8_t {
    BlockFragments,
    ItemFragments,
    AmbientEffects,
    Count
};

struct ParticleSpawnOptions {
    float red{1.0f};
    float green{1.0f};
    float blue{1.0f};
    float size{0.1f};
    float lifetime{1.0f};
    float startAge{0.0f};
    std::string descriptionName;
    float gravityAcceleration{0.0f};
    float drag{0.0f};
    float terminalSpeed{0.0f};
    float restitution{0.0f};
    float floorFriction{0.7f};
    bool collideWithWorld{false};
    bool reverseFrameOrder{false};
    bool useAnimationFrames{true};
};

struct DustParticleOptions {
    float red{1.0f};
    float green{1.0f};
    float blue{1.0f};
    float scale{1.0f};
    float lifetime{0.45f};
};

struct BlockParticleOptions {
    Block block{Block::Air};
    BlockFace face{BlockFace::Left};
    float scale{1.0f};
    float targetScale{1.0f};
    float lifetime{0.7f};
    std::array<float, 4> tint{1.0f, 1.0f, 1.0f, 0.0f};
    float rotationX{0.0f};
    float rotationY{0.0f};
    float angularVelocityX{0.0f};
    float angularVelocityY{0.0f};
    float gravityScale{1.0f};
    float airDrag{0.08f};
    float floorFriction{0.68f};
    float restitution{0.08f};
    float sampleU{0.0f};
    float sampleV{0.0f};
    bool useSampleCoordinates{false};
};

struct ItemParticleOptions {
    int uiTile{-1};
    float scale{1.0f};
    float targetScale{1.0f};
    float lifetime{0.55f};
    float rotationX{0.0f};
    float rotationY{0.0f};
    float angularVelocityX{0.0f};
    float angularVelocityY{0.0f};
    float gravityScale{0.85f};
    float airDrag{0.16f};
    float floorFriction{0.55f};
    float restitution{0.22f};
    float sampleU{0.0f};
    float sampleV{0.0f};
    bool useSampleCoordinates{false};
};

using ParticleProvider = std::function<AmbientParticle(
    Vec3 position, Vec3 velocity, const ParticleSpawnOptions& options, float randomSeed)>;
using BlockParticleProvider = std::function<BlockBreakParticle(
    Vec3 position, Vec3 velocity, const BlockParticleOptions& options, float randomSeed)>;
using ItemParticleProvider = std::function<BlockBreakParticle(
    Vec3 position, Vec3 velocity, const ItemParticleOptions& options, float randomSeed)>;

// Central owner for particle factories, queued admission, updates and render extraction.
class ParticleEngine {
  public:
    static constexpr std::size_t MaximumParticles =
        BlockBreakParticles::MaximumParticles + AmbientParticles::MaximumParticles;

    ParticleEngine();
    void registerProvider(AmbientParticleKind kind, ParticleProvider provider);
    bool createParticle(AmbientParticleKind kind, Vec3 position, Vec3 velocity,
                        const ParticleSpawnOptions& options);
    bool createParticle(AmbientParticleKind kind, Vec3 position, Vec3 velocity, float red,
                        float green, float blue, float size, float lifetime,
                        float startAge = 0.0f);
    bool createDustParticle(Vec3 position, Vec3 velocity, const DustParticleOptions& options);
    bool createDescribedParticle(const std::string& descriptionName, Vec3 position,
                                 Vec3 velocity, const ParticleSpawnOptions& options);
    void registerBlockParticleProvider(BlockParticleProvider provider);
    void registerItemParticleProvider(ItemParticleProvider provider);
    bool createBlockParticle(Vec3 position, Vec3 velocity, const BlockParticleOptions& options);
    bool createItemParticle(Vec3 position, Vec3 velocity, const ItemParticleOptions& options);

    bool initializeRenderers(const char* particleTextureDirectory);
    bool reloadParticleResources();
    void clearRenderers();
    void clearParticles();

    BlockBreakParticles& blockFragments() { return blockFragments_; }
    const BlockBreakParticles& blockFragments() const { return blockFragments_; }
    AmbientParticles& ambient() { return ambient_; }
    const AmbientParticles& ambient() const { return ambient_; }

    void update(float deltaTime, const std::function<bool(int, int, int)>& isWater,
                const std::function<bool(int, int, int)>& isSolid,
                const std::function<bool(Vec3, float)>& fragmentCollides);
    void draw(const Mat4& projection, const Mat4& view, GLuint blockAtlas, GLuint uiAtlas);

    std::size_t count(ParticleGroup group) const;
    std::size_t count(ParticleType type) const;
    std::size_t particleCount() const;

  private:
    static constexpr std::size_t AmbientKindCount = 25;
    static constexpr float TickDuration = 1.0f / 20.0f;
    BlockBreakParticles blockFragments_;
    AmbientParticles ambient_;
    std::array<ParticleProvider, AmbientKindCount> providers_{};
    BlockParticleProvider blockParticleProvider_;
    ItemParticleProvider itemParticleProvider_;
    float tickAccumulator_{0.0f};
    std::string particleTextureDirectory_;
};
