#include "ParticleEngine.hpp"

#include <algorithm>
#include <cmath>
#include <utility>

ParticleEngine::ParticleEngine() {
    for (std::size_t index = 0; index < AmbientKindCount; ++index) {
        const auto kind = static_cast<AmbientParticleKind>(index);
        registerProvider(kind, [kind](Vec3 position, Vec3 velocity,
                                      const ParticleSpawnOptions& options, float randomSeed) {
            AmbientParticle particle;
            particle.kind = kind;
            particle.position = position;
            particle.velocity = velocity;
            particle.red = options.red;
            particle.green = options.green;
            particle.blue = options.blue;
            particle.size = options.size;
            particle.lifetime = options.lifetime;
            particle.age = options.startAge;
            particle.seed = randomSeed;
            if (kind == AmbientParticleKind::Described) {
                particle.descriptionName = options.descriptionName;
                particle.gravityAcceleration = options.gravityAcceleration;
                particle.drag = std::max(0.0f, options.drag);
                particle.terminalSpeed = std::max(0.0f, options.terminalSpeed);
                particle.restitution = std::clamp(options.restitution, 0.0f, 0.8f);
                particle.floorFriction = std::clamp(options.floorFriction, 0.0f, 1.0f);
                particle.collideWithWorld = options.collideWithWorld;
                particle.reverseFrameOrder = options.reverseFrameOrder;
                particle.useAnimationFrames = options.useAnimationFrames;
            }
            return particle;
        });
    }
    registerBlockParticleProvider(
        [](Vec3 position, Vec3 velocity, const BlockParticleOptions& options, float randomSeed) {
            BlockBreakParticle particle;
            particle.type = options.block;
            particle.textureFace = options.face;
            particle.position = position;
            particle.velocity = velocity;
            particle.tintRed = options.tint[0];
            particle.tintGreen = options.tint[1];
            particle.tintBlue = options.tint[2];
            particle.tintMode = options.tint[3];
            particle.startSize = 0.08f * options.scale;
            particle.targetSize = 0.08f * options.targetScale;
            particle.size = particle.startSize;
            particle.lifetime = options.lifetime;
            particle.rotationX = options.rotationX;
            particle.rotationY = options.rotationY;
            particle.angularVelocityX = options.angularVelocityX;
            particle.angularVelocityY = options.angularVelocityY;
            particle.gravityScale = options.gravityScale;
            particle.airDrag = options.airDrag;
            particle.floorFriction = options.floorFriction;
            particle.restitution = options.restitution;
            particle.sampleU = options.useSampleCoordinates
                                   ? options.sampleU
                                   : std::floor(randomSeed * 13.0f) / 16.0f;
            particle.sampleV = options.useSampleCoordinates
                                   ? options.sampleV
                                   : std::floor(std::fmod(randomSeed * 7.31f, 1.0f) * 13.0f) /
                                         16.0f;
            return particle;
        });
    registerItemParticleProvider(
        [](Vec3 position, Vec3 velocity, const ItemParticleOptions& options, float randomSeed) {
            BlockBreakParticle particle;
            particle.type = Block::Air;
            particle.itemTile = options.uiTile;
            particle.position = position;
            particle.velocity = velocity;
            particle.startSize = 0.08f * options.scale;
            particle.targetSize = 0.08f * options.targetScale;
            particle.size = particle.startSize;
            particle.lifetime = options.lifetime;
            particle.rotationX = options.rotationX;
            particle.rotationY = options.rotationY;
            particle.angularVelocityX = options.angularVelocityX;
            particle.angularVelocityY = options.angularVelocityY;
            particle.gravityScale = options.gravityScale;
            particle.airDrag = options.airDrag;
            particle.floorFriction = options.floorFriction;
            particle.restitution = options.restitution;
            particle.sampleU = options.useSampleCoordinates
                                   ? options.sampleU
                                   : std::floor(randomSeed * 13.0f) / 16.0f;
            particle.sampleV = options.useSampleCoordinates
                                   ? options.sampleV
                                   : std::floor(std::fmod(randomSeed * 7.31f, 1.0f) * 13.0f) /
                                         16.0f;
            return particle;
        });
    ambient_.setSpawnHandler(
        [this](AmbientParticleKind kind, Vec3 position, Vec3 velocity, float red, float green,
               float blue, float size, float lifetime, float startAge) {
            return createParticle(kind, position, velocity, red, green, blue, size, lifetime,
                                  startAge);
        });
    blockFragments_.setSpawnHandler([this](BlockBreakParticle particle) {
        if (particle.itemTile >= 0) {
            ItemParticleOptions options;
            options.uiTile = particle.itemTile;
            options.scale = particle.startSize / 0.08f;
            options.targetScale = particle.targetSize / 0.08f;
            options.lifetime = particle.lifetime;
            options.rotationX = particle.rotationX;
            options.rotationY = particle.rotationY;
            options.angularVelocityX = particle.angularVelocityX;
            options.angularVelocityY = particle.angularVelocityY;
            options.sampleU = particle.sampleU;
            options.sampleV = particle.sampleV;
            options.useSampleCoordinates = true;
            return createItemParticle(particle.position, particle.velocity, options);
        }

        BlockParticleOptions options;
        options.block = particle.type;
        options.face = particle.textureFace;
        options.scale = particle.startSize / 0.08f;
        options.targetScale = particle.targetSize / 0.08f;
        options.lifetime = particle.lifetime;
        options.tint = {particle.tintRed, particle.tintGreen, particle.tintBlue,
                        particle.tintMode};
        options.rotationX = particle.rotationX;
        options.rotationY = particle.rotationY;
        options.angularVelocityX = particle.angularVelocityX;
        options.angularVelocityY = particle.angularVelocityY;
        options.gravityScale = particle.gravityScale;
        options.airDrag = particle.airDrag;
        options.floorFriction = particle.floorFriction;
        options.restitution = particle.restitution;
        options.sampleU = particle.sampleU;
        options.sampleV = particle.sampleV;
        options.useSampleCoordinates = true;
        return createBlockParticle(particle.position, particle.velocity, options);
    });
}

void ParticleEngine::registerProvider(AmbientParticleKind kind, ParticleProvider provider) {
    const auto index = static_cast<std::size_t>(kind);
    if (index < providers_.size())
        providers_[index] = std::move(provider);
}

bool ParticleEngine::createParticle(AmbientParticleKind kind, Vec3 position, Vec3 velocity,
                                    const ParticleSpawnOptions& options) {
    const auto index = static_cast<std::size_t>(kind);
    if (index >= providers_.size() || !providers_[index])
        return false;
    AmbientParticle particle = providers_[index](position, velocity, options,
                                                  ambient_.random01());
    particle.previousPosition = particle.position;
    return ambient_.queueParticle(particle);
}

bool ParticleEngine::createDustParticle(Vec3 position, Vec3 velocity,
                                        const DustParticleOptions& options) {
    if (options.scale <= 0.0f || options.lifetime <= 0.0f)
        return false;
    return createParticle(AmbientParticleKind::Dust, position, velocity,
                          ParticleSpawnOptions{options.red, options.green, options.blue,
                                               0.12f * options.scale, options.lifetime, 0.0f});
}

bool ParticleEngine::createDescribedParticle(const std::string& descriptionName, Vec3 position,
                                             Vec3 velocity,
                                             const ParticleSpawnOptions& options) {
    if (descriptionName.empty() || !ambient_.hasDescription(descriptionName) ||
        options.size <= 0.0f || options.lifetime <= 0.0f)
        return false;
    ParticleSpawnOptions described = options;
    described.descriptionName = descriptionName;
    return createParticle(AmbientParticleKind::Described, position, velocity, described);
}

void ParticleEngine::registerBlockParticleProvider(BlockParticleProvider provider) {
    blockParticleProvider_ = std::move(provider);
}

void ParticleEngine::registerItemParticleProvider(ItemParticleProvider provider) {
    itemParticleProvider_ = std::move(provider);
}

bool ParticleEngine::createBlockParticle(Vec3 position, Vec3 velocity,
                                         const BlockParticleOptions& options) {
    if (!blockParticleProvider_ || options.block == Block::Air || options.scale <= 0.0f ||
        options.lifetime <= 0.0f)
        return false;
    BlockBreakParticle particle = blockParticleProvider_(position, velocity, options,
                                                          ambient_.random01());
    return blockFragments_.spawnParticle(std::move(particle));
}

bool ParticleEngine::createItemParticle(Vec3 position, Vec3 velocity,
                                        const ItemParticleOptions& options) {
    if (!itemParticleProvider_ || options.uiTile < 0 || options.scale <= 0.0f ||
        options.lifetime <= 0.0f)
        return false;
    BlockBreakParticle particle = itemParticleProvider_(position, velocity, options,
                                                         ambient_.random01());
    return blockFragments_.spawnParticle(std::move(particle));
}

bool ParticleEngine::createParticle(AmbientParticleKind kind, Vec3 position, Vec3 velocity,
                                    float red, float green, float blue, float size,
                                    float lifetime, float startAge) {
    return createParticle(kind, position, velocity,
                          ParticleSpawnOptions{red, green, blue, size, lifetime, startAge});
}

bool ParticleEngine::initializeRenderers(const char* particleTextureDirectory) {
    const bool ambientReady = ambient_.initializeRenderer();
    if (particleTextureDirectory != nullptr)
        particleTextureDirectory_ = particleTextureDirectory;
    if (ambientReady && !particleTextureDirectory_.empty())
        ambient_.initializeTextures(particleTextureDirectory_);
    const bool fragmentsReady = blockFragments_.initializeRenderer();
    if (!ambientReady || !fragmentsReady) {
        clearRenderers();
        return false;
    }
    return true;
}

bool ParticleEngine::reloadParticleResources() {
    if (particleTextureDirectory_.empty() || !ambient_.initializeRenderer())
        return false;
    ambient_.initializeTextures(particleTextureDirectory_);
    return true;
}

void ParticleEngine::clearRenderers() {
    blockFragments_.clearRenderer();
    ambient_.clearRenderer();
}

void ParticleEngine::clearParticles() {
    blockFragments_.clearParticles();
    ambient_.clearParticles();
    tickAccumulator_ = 0.0f;
}

void ParticleEngine::update(float deltaTime,
                            const std::function<bool(int, int, int)>& isWater,
                            const std::function<bool(int, int, int)>& isSolid,
                            const std::function<bool(Vec3, float)>& fragmentCollides) {
    tickAccumulator_ += std::clamp(deltaTime, 0.0f, 0.25f);
    while (tickAccumulator_ >= TickDuration) {
        blockFragments_.update(TickDuration, fragmentCollides);
        ambient_.update(TickDuration, isWater, isSolid, fragmentCollides);
        tickAccumulator_ -= TickDuration;
    }
}

void ParticleEngine::draw(const Mat4& projection, const Mat4& view, GLuint blockAtlas,
                          GLuint uiAtlas) {
    // Preserve the established render order: atlas fragments, then sprite effects.
    const float partialTick = std::clamp(tickAccumulator_ / TickDuration, 0.0f, 1.0f);
    blockFragments_.draw(projection, view, blockAtlas, uiAtlas, partialTick);
    ambient_.draw(projection, view, partialTick);
}

std::size_t ParticleEngine::count(ParticleGroup group) const {
    switch (group) {
    case ParticleGroup::BlockFragments: {
        const auto& particles = blockFragments_.particleView();
        return static_cast<std::size_t>(std::count_if(
            particles.begin(), particles.end(),
            [](const BlockBreakParticle& particle) { return particle.itemTile < 0; }));
    }
    case ParticleGroup::ItemFragments: {
        const auto& particles = blockFragments_.particleView();
        return static_cast<std::size_t>(std::count_if(
            particles.begin(), particles.end(),
            [](const BlockBreakParticle& particle) { return particle.itemTile >= 0; }));
    }
    case ParticleGroup::AmbientEffects:
        return ambient_.particleCount();
    case ParticleGroup::Count:
        break;
    }
    return 0;
}

std::size_t ParticleEngine::count(ParticleType type) const {
    switch (type) {
    case ParticleType::BlockFragment:
        return count(ParticleGroup::BlockFragments);
    case ParticleType::ItemFragment:
        return count(ParticleGroup::ItemFragments);
    case ParticleType::Dust:
        return ambient_.count(AmbientParticleKind::Dust);
    case ParticleType::Ambient:
        return count(ParticleGroup::AmbientEffects);
    case ParticleType::Count:
        break;
    }
    return 0;
}

std::size_t ParticleEngine::particleCount() const {
    return count(ParticleGroup::BlockFragments) + count(ParticleGroup::AmbientEffects);
}
