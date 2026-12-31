#include "BlockBreakParticles.hpp"
#include "TextureAtlasLayout.hpp"

#include "Inventory.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iostream> // PARTICLE_DEBUG
#include <utility>

namespace {

constexpr std::size_t VerticesPerParticle = 6; // one camera-facing quad
constexpr std::size_t FloatsPerVertex = 11;
constexpr std::size_t MaximumVertexFloats =
    BlockBreakParticles::MaximumParticles * VerticesPerParticle * FloatsPerVertex;
constexpr float Gravity = 12.0f;

// VANILLA_PARTICLES: shared Minecraft-like size, life and physics of block/item pieces.
void applyVanillaPiece(BlockBreakParticle& particle, float sizeRandom, float lifeRandom) {
    const float sampledSize = 0.05f + sizeRandom * 0.05f;
    particle.startSize = sampledSize;
    particle.targetSize = sampledSize;
    particle.size = sampledSize;
    const float ticks = std::min(40.0f, std::floor(4.0f / (lifeRandom * 0.9f + 0.1f)));
    particle.lifetime = ticks / 20.0f; // 4 / (0.1..1.0) ticks
    particle.gravityScale = 16.0f / Gravity;
    particle.airDrag = 0.404f; // x0.98 every tick
    particle.floorFriction = 0.7f;
    particle.restitution = 0.0f;
    particle.angularVelocityX = 0.0f;
    particle.angularVelocityY = 0.0f;
}

// Minecraft normalises a particle's start direction and gives it a speed of
// (r1 + r2 + 1) * 0.15 * 0.4 blocks per tick; returned here in blocks per second.
Vec3 vanillaPieceVelocity(float dx, float dy, float dz, float random1, float random2) {
    const float length = std::max(0.0001f, std::sqrt(dx * dx + dy * dy + dz * dz));
    const float speed = (random1 + random2 + 1.0f) * 0.15f * 0.4f * 20.0f;
    return {dx / length * speed, dy / length * speed, dz / length * speed};
}
constexpr float LIFETIME_SCALE = 1.0f; // PARTICLE_SLOWMO: temporary test values
constexpr float SIZE_SCALE = 1.0f;

GLuint compileShader(GLenum type, const char* source) {
    const GLuint shader = glCreateShader(type);
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint succeeded = GL_FALSE;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &succeeded);
    if (succeeded == GL_FALSE) {
        glDeleteShader(shader);
        return 0;
    }
    return shader;
}

[[maybe_unused]] Vec3 rotateParticlePoint(Vec3 point, float rotationX, float rotationY) {
    const float cosineX = std::cos(rotationX);
    const float sineX = std::sin(rotationX);
    const float cosineY = std::cos(rotationY);
    const float sineY = std::sin(rotationY);
    const Vec3 rotatedX{point.x, point.y * cosineX - point.z * sineX,
                        point.y * sineX + point.z * cosineX};
    return {rotatedX.x * cosineY + rotatedX.z * sineY, rotatedX.y,
            -rotatedX.x * sineY + rotatedX.z * cosineY};
}

void appendParticleVertex(std::vector<float>& output, Vec3 position, float u, float v, float red,
                          float green, float blue, float shade, float alpha, float tintMode) {
    output.insert(output.end(), {position.x, position.y, position.z, u, v, red, green, blue, alpha,
                                 tintMode, shade});
}

} // namespace

bool BlockBreakParticles::initializeRenderer() {
    if (program != 0 && vao != 0 && vbo != 0)
        return true;
    constexpr const char* vertexSource = R"(#version 330 core
layout (location = 0) in vec3 position;
layout (location = 1) in vec2 textureCoordinates;
layout (location = 2) in vec4 tint;
layout (location = 3) in vec2 tintModeAndShade;
uniform mat4 projection;
uniform mat4 view;
out vec2 uv;
out vec4 particleTint;
out vec2 particleTintMode;
void main() {
    uv = textureCoordinates;
    particleTint = tint;
    particleTintMode = tintModeAndShade;
    gl_Position = projection * view * vec4(position, 1.0);
})";
    constexpr const char* fragmentSource = R"(#version 330 core
in vec2 uv;
in vec4 particleTint;
in vec2 particleTintMode;
uniform sampler2D textureAtlas;
out vec4 fragmentColor;
vec3 tintGrassFringe(vec3 rgb, vec3 tint) {
    float luminance = dot(rgb, vec3(0.299, 0.587, 0.114));
    float greenness = clamp((rgb.g - max(rgb.r, rgb.b)) * 6.0, 0.0, 1.0);
    return mix(rgb, vec3(luminance * 1.4) * tint, greenness);
}
void main() {
    vec4 texel = texture(textureAtlas, uv);
    float tintMode = particleTintMode.x;
    // GRASS_PARTICLES: grass plants are mostly transparent; show those pixels as green bits.
    if (tintMode > 2.5) {
        tintMode -= 3.0;
        if (texel.a < 0.5) texel = vec4(0.78, 0.78, 0.78, 1.0);
    }
    if (tintMode > 1.5) texel.rgb = tintGrassFringe(texel.rgb, particleTint.rgb);
    else if (tintMode > 0.5) texel.rgb *= particleTint.rgb;
    fragmentColor = vec4(texel.rgb * particleTintMode.y,
                         texel.a * particleTint.a);
})";

    const GLuint vertexShader = compileShader(GL_VERTEX_SHADER, vertexSource);
    if (vertexShader == 0)
        return false;
    const GLuint fragmentShader = compileShader(GL_FRAGMENT_SHADER, fragmentSource);
    if (fragmentShader == 0) {
        glDeleteShader(vertexShader);
        return false;
    }
    program = glCreateProgram();
    glAttachShader(program, vertexShader);
    glAttachShader(program, fragmentShader);
    glLinkProgram(program);
    glDeleteShader(vertexShader);
    glDeleteShader(fragmentShader);
    GLint linked = GL_FALSE;
    glGetProgramiv(program, GL_LINK_STATUS, &linked);
    if (linked == GL_FALSE) {
        clearRenderer();
        return false;
    }

    glGenVertexArrays(1, &vao);
    glGenBuffers(1, &vbo);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(MaximumVertexFloats * sizeof(float)),
                 nullptr, GL_DYNAMIC_DRAW);
    constexpr GLsizei stride = static_cast<GLsizei>(FloatsPerVertex * sizeof(float));
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(2);
    glVertexAttribPointer(3, 2, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(9 * sizeof(float)));
    glEnableVertexAttribArray(3);
    glBindVertexArray(0);
    vertices.reserve(MaximumVertexFloats);
    particles.reserve(MaximumParticles);
    pendingParticles.reserve(MaximumParticles);
    return vao != 0 && vbo != 0;
}

void BlockBreakParticles::clearRenderer() {
    if (vbo != 0)
        glDeleteBuffers(1, &vbo);
    if (vao != 0)
        glDeleteVertexArrays(1, &vao);
    if (program != 0)
        glDeleteProgram(program);
    vbo = 0;
    vao = 0;
    program = 0;
}

void BlockBreakParticles::clearParticles() {
    particles.clear();
    pendingParticles.clear();
}

std::uint32_t BlockBreakParticles::nextRandom() {
    randomState ^= randomState << 13U;
    randomState ^= randomState >> 17U;
    randomState ^= randomState << 5U;
    return randomState;
}

std::size_t BlockBreakParticles::availableParticleSlots(bool itemBatch) const {
    const auto matchesBatch = [itemBatch](const BlockBreakParticle& particle) {
        return (particle.itemTile >= 0) == itemBatch;
    };
    const std::size_t used =
        static_cast<std::size_t>(std::count_if(particles.begin(), particles.end(), matchesBatch)) +
        static_cast<std::size_t>(
            std::count_if(pendingParticles.begin(), pendingParticles.end(), matchesBatch));
    return MaximumParticlesPerRenderType - std::min(used, MaximumParticlesPerRenderType);
}

bool BlockBreakParticles::queueParticle(BlockBreakParticle particle) {
    if (spawnHandler)
        return spawnHandler(std::move(particle));
    return queueParticleDirect(std::move(particle));
}

bool BlockBreakParticles::queueParticleDirect(BlockBreakParticle particle) {
    particle.previousPosition = particle.position;
    const bool itemBatch = particle.itemTile >= 0;
    const auto matchesBatch = [itemBatch](const BlockBreakParticle& existing) {
        return (existing.itemTile >= 0) == itemBatch;
    };
    const std::size_t currentSize =
        static_cast<std::size_t>(std::count_if(particles.begin(), particles.end(), matchesBatch)) +
        static_cast<std::size_t>(
            std::count_if(pendingParticles.begin(), pendingParticles.end(), matchesBatch));
    if (currentSize >= MaximumParticlesPerRenderType)
        return false;
    if (currentSize >= ReservoirStart) {
        const float freeSpace = static_cast<float>(MaximumParticlesPerRenderType - currentSize) /
                                static_cast<float>(MaximumParticlesPerRenderType - ReservoirStart);
        const float random = static_cast<float>(nextRandom() & 0x00ffffffU) / 16777216.0f;
        if (random >= freeSpace * freeSpace)
            return false;
    }
    pendingParticles.push_back(std::move(particle));
    return true;
}

bool BlockBreakParticles::spawnParticle(BlockBreakParticle particle) {
    return queueParticleDirect(std::move(particle));
}

// VANILLA_BREAK: like Minecraft, the broken block is cut into a 4x4x4 grid and every cell
// releases one particle that flies away from the block centre with a little random spread.
// Its life is 4 / (0.1..1.0) ticks, so most pieces vanish quickly and a few live up to two
// seconds. Pieces neither fade nor grow; transparent pixels of the texture stay transparent.
bool BlockBreakParticles::spawnBurst(Block type, Vec3 blockPosition,
                                     const std::array<float, 4>& tint) {
    if (!Inventory::isValidBlock(type) && !isPlantBlock(type))
        return false;
    constexpr int Cells = 4;
    constexpr float TicksPerSecond = 20.0f;
    std::size_t available = availableParticleSlots();
    std::size_t accepted = 0;
    const auto unit = [this]() {
        return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
    };
    for (int cellX = 0; cellX < Cells; ++cellX) {
        for (int cellY = 0; cellY < Cells; ++cellY) {
            for (int cellZ = 0; cellZ < Cells; ++cellZ) {
                if (available == 0)
                    return accepted > 0;
                --available;
                const float fx = (static_cast<float>(cellX) + 0.5f) / Cells;
                const float fy = (static_cast<float>(cellY) + 0.5f) / Cells;
                const float fz = (static_cast<float>(cellZ) + 0.5f) / Cells;
                // Direction away from the block centre plus random spread.
                const float dx = (fx - 0.5f) + (unit() * 2.0f - 1.0f) * 0.4f;
                const float dy = (fy - 0.5f) + (unit() * 2.0f - 1.0f) * 0.4f;
                const float dz = (fz - 0.5f) + (unit() * 2.0f - 1.0f) * 0.4f;
                const float length = std::max(0.0001f, std::sqrt(dx * dx + dy * dy + dz * dz));
                const float speed = (unit() + unit() + 1.0f) * 0.15f * 0.4f; // blocks per tick
                BlockBreakParticle particle;
                particle.type = type;
                particle.tintRed = tint[0];
                particle.tintGreen = tint[1];
                particle.tintBlue = tint[2];
                particle.tintMode = tint[3];
                particle.position = {blockPosition.x + fx, blockPosition.y + fy,
                                     blockPosition.z + fz};
                particle.velocity = {dx / length * speed * TicksPerSecond,
                                     dy / length * speed * TicksPerSecond + 2.0f, // MC_PARTICLES
                                     dz / length * speed * TicksPerSecond};
                const float sampledSize = 0.05f + unit() * 0.05f;
                particle.startSize = sampledSize;
                particle.targetSize = sampledSize;
                particle.size = sampledSize;
                particle.rotationX = unit() * 6.28318530718f;
                particle.rotationY = unit() * 6.28318530718f;
                particle.angularVelocityX = 0.0f;
                particle.angularVelocityY = 0.0f;
                const float ticks = std::min(40.0f, std::floor(4.0f / (unit() * 0.9f + 0.1f)));
                particle.lifetime = ticks / TicksPerSecond;
                particle.gravityScale = 16.0f / Gravity; // vanilla: 0.04 blocks/tick^2
                particle.airDrag = 0.404f;               // vanilla: x0.98 every tick
                particle.floorFriction = 0.7f;
                particle.restitution = 0.0f;
                particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
                particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
                accepted += queueParticle(std::move(particle)) ? 1U : 0U;
            }
        }
    }
    return accepted > 0;
}

// MC_PARTICLES: Minecraft's "crack" particle: a slow, small piece just outside the mined face.
bool BlockBreakParticles::spawnHit(Block type, Vec3 blockPosition, BlockFace face,
                                   const std::array<float, 4>& tint) {
    if ((!Inventory::isValidBlock(type) && !isPlantBlock(type)) || availableParticleSlots() == 0)
        return false;
    const auto unit = [this]() {
        return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
    };
    Vec3 at{0.1f + unit() * 0.8f, 0.1f + unit() * 0.8f, 0.1f + unit() * 0.8f};
    if (face == BlockFace::Left)
        at.x = -0.1f;
    else if (face == BlockFace::Right)
        at.x = 1.1f;
    else if (face == BlockFace::Bottom)
        at.y = -0.1f;
    else if (face == BlockFace::Top)
        at.y = 1.1f;
    else if (face == BlockFace::Back)
        at.z = -0.1f;
    else
        at.z = 1.1f;
    BlockBreakParticle particle;
    particle.type = type;
    particle.position = {blockPosition.x + at.x, blockPosition.y + at.y, blockPosition.z + at.z};
    Vec3 velocity = vanillaPieceVelocity((unit() * 2.0f - 1.0f) * 0.4f,
                                         (unit() * 2.0f - 1.0f) * 0.4f,
                                         (unit() * 2.0f - 1.0f) * 0.4f, unit(), unit());
    particle.velocity = {velocity.x * 0.2f, velocity.y * 0.2f + 2.0f, velocity.z * 0.2f};
    applyVanillaPiece(particle, unit(), unit());
    particle.startSize *= 0.6f;
    particle.targetSize = particle.size = particle.startSize;
    particle.tintRed = tint[0];
    particle.tintGreen = tint[1];
    particle.tintBlue = tint[2];
    particle.tintMode = tint[3];
    particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
    particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
    return queueParticle(std::move(particle));
}

// EATING_PARTICLES: small pieces of the food icon thrown out of the mouth while eating.
// VANILLA_PARTICLES: they hop up and out with a random spread, like Minecraft's item pieces.
bool BlockBreakParticles::spawnEatBurst(int uiTile, Vec3 mouth, Vec3 forward, std::size_t amount) {
    if (uiTile < 0)
        return false;
    amount = std::min(amount, availableParticleSlots(true));
    std::size_t accepted = 0;
    for (std::size_t i = 0; i < amount; ++i) {
        const auto unit = [this]() {
            return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
        };
        BlockBreakParticle particle;
        particle.type = Block::Air;
        particle.itemTile = uiTile;
        particle.position = {mouth.x + (unit() - 0.5f) * 0.3f, mouth.y + (unit() - 0.5f) * 0.1f,
                             mouth.z + (unit() - 0.5f) * 0.3f};
        particle.velocity =
            vanillaPieceVelocity((unit() * 2.0f - 1.0f) * 0.4f + forward.x * 0.1f,
                                 (unit() * 2.0f - 1.0f) * 0.4f + 0.15f + forward.y * 0.1f,
                                 (unit() * 2.0f - 1.0f) * 0.4f + forward.z * 0.1f, unit(), unit());
        applyVanillaPiece(particle, unit(), unit());
        particle.rotationX = unit() * 6.28318530718f;
        particle.rotationY = unit() * 6.28318530718f;
        particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
        particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
        accepted += queueParticle(std::move(particle)) ? 1U : 0U;
    }
    return accepted > 0;
}

// LANDING_DUST: a cloud of pieces of the block the player lands on. Minecraft spawns
// 150 * min(0.2 + fall / 15, 2.5) pieces flying in random directions from the feet.
bool BlockBreakParticles::spawnLandingDust(Block type, Vec3 feet, float fallDistance) {
    if (type == Block::Air || (!Inventory::isValidBlock(type) && !isPlantBlock(type)))
        return false;
    const float fall = std::clamp(fallDistance, 0.0f, 40.0f);
    const std::size_t wanted =
        static_cast<std::size_t>(150.0f * std::min(0.2f + fall / 15.0f, 2.5f));
    const std::size_t amount = std::min(wanted, availableParticleSlots());
    std::size_t accepted = 0;
    for (std::size_t i = 0; i < amount; ++i) {
        const auto unit = [this]() {
            return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
        };
        BlockBreakParticle particle;
        particle.type = type;
        particle.position = {feet.x, feet.y + 0.02f, feet.z};
        particle.velocity =
            vanillaPieceVelocity((unit() * 2.0f - 1.0f) * 0.4f, (unit() * 2.0f - 1.0f) * 0.4f,
                                 (unit() * 2.0f - 1.0f) * 0.4f, unit(), unit());
        applyVanillaPiece(particle, unit(), unit());
        particle.velocity.y += 2.0f; // MC_PARTICLES
        particle.rotationX = unit() * 6.28318530718f;
        particle.rotationY = unit() * 6.28318530718f;
        particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
        particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
        accepted += queueParticle(std::move(particle)) ? 1U : 0U;
    }
    return accepted > 0;
}

// LANDING_DUST: one piece kicked up behind the feet per call while sprinting. Minecraft
// spawns one per tick, aimed backwards (-4 x movement per tick) and up (1.5).
bool BlockBreakParticles::spawnSprintDust(Block type, Vec3 feet, Vec3 velocity) {
    if (type == Block::Air || (!Inventory::isValidBlock(type) && !isPlantBlock(type)))
        return false;
    if (availableParticleSlots() == 0)
        return false;
    const auto unit = [this]() {
        return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
    };
    BlockBreakParticle particle;
    particle.type = type;
    particle.position = {feet.x + (unit() - 0.5f) * 0.6f, feet.y + 0.1f,
                         feet.z + (unit() - 0.5f) * 0.6f};
    const float perTickX = velocity.x / 20.0f;
    const float perTickZ = velocity.z / 20.0f;
    particle.velocity = vanillaPieceVelocity(
        perTickX * -4.0f + (unit() * 2.0f - 1.0f) * 0.4f, 1.5f + (unit() * 2.0f - 1.0f) * 0.4f,
        perTickZ * -4.0f + (unit() * 2.0f - 1.0f) * 0.4f, unit(), unit());
    applyVanillaPiece(particle, unit(), unit());
    particle.velocity.y += 2.0f; // MC_PARTICLES
    particle.rotationX = unit() * 6.28318530718f;
    particle.rotationY = unit() * 6.28318530718f;
    particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
    particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
    return queueParticle(std::move(particle));
}

void BlockBreakParticles::update(float deltaTime,
                                 const std::function<bool(Vec3, float)>& collides) {
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    for (BlockBreakParticle& particle : particles) {
        particle.previousPosition = particle.position;
        particle.age += dt;
        const float growth = std::clamp(particle.age / SizeGrowthDuration, 0.0f, 1.0f);
        const float easedGrowth = growth * growth * (3.0f - 2.0f * growth);
        particle.size =
            particle.startSize + (particle.targetSize - particle.startSize) * easedGrowth;
        particle.velocity.y -= Gravity * std::max(0.0f, particle.gravityScale) * dt;
        const float airRetention = std::exp(-std::max(0.0f, particle.airDrag) * dt);
        particle.velocity = particle.velocity * airRetention;
        const Vec3 start = particle.position;
        Vec3 destination = start;
        const float radius = std::max(0.01f, particle.size * 0.5f);
        const auto blocked = [&collides, radius](Vec3 position) {
            return collides(position, radius);
        };
        const auto moveAxis = [&blocked, radius](Vec3& position, int axis, float distance) {
            const float maxSubstep = std::max(0.025f, radius * 0.5f);
            const int steps =
                std::max(1, static_cast<int>(std::ceil(std::fabs(distance) / maxSubstep)));
            const Vec3 origin = position;
            for (int step = 1; step <= steps; ++step) {
                const float offset =
                    distance * static_cast<float>(step) / static_cast<float>(steps);
                Vec3 candidate = origin;
                if (axis == 0)
                    candidate.x += offset;
                else if (axis == 1)
                    candidate.y += offset;
                else
                    candidate.z += offset;
                if (blocked(candidate))
                    return false;
                position = candidate;
            }
            return true;
        };
        const Vec3 displacement = particle.velocity * dt;
        if (!moveAxis(destination, 0, displacement.x))
            particle.velocity.x *= -std::clamp(particle.restitution, 0.0f, 0.5f);
        const bool hitVertical = !moveAxis(destination, 1, displacement.y);
        const bool wasFalling = particle.velocity.y < 0.0f;
        if (hitVertical) {
            const float bounce = std::clamp(particle.restitution, 0.0f, 0.5f);
            particle.velocity.y = wasFalling && std::fabs(particle.velocity.y) > 1.4f
                                      ? -particle.velocity.y * bounce
                                      : 0.0f;
        }
        if (!moveAxis(destination, 2, displacement.z))
            particle.velocity.z *= -std::clamp(particle.restitution, 0.0f, 0.5f);
        if (hitVertical && wasFalling) {
            const float friction = std::clamp(particle.floorFriction, 0.0f, 1.0f);
            particle.velocity.x *= friction;
            particle.velocity.z *= friction;
            particle.angularVelocityX *= friction;
            particle.angularVelocityY *= friction;
        }
        particle.position = destination;
        particle.rotationX += particle.angularVelocityX * dt;
        particle.rotationY += particle.angularVelocityY * dt;
    }
    particles.erase(std::remove_if(particles.begin(), particles.end(),
                                   [](const BlockBreakParticle& particle) {
                                       return particle.age >= particle.lifetime;
                                   }),
                    particles.end());
    for (BlockBreakParticle& pending : pendingParticles) {
        if (particles.size() >= MaximumParticles)
            break;
        particles.push_back(std::move(pending));
    }
    pendingParticles.clear();
}

void BlockBreakParticles::draw(const Mat4& projection, const Mat4& view, GLuint atlas,
                               GLuint uiAtlas, float partialTick) {
    drawBatch(projection, view, atlas, false, partialTick); // pieces of blocks: block atlas
    if (uiAtlas != 0)
        drawBatch(projection, view, uiAtlas, true, partialTick); // EATING_PARTICLES: food pieces
}

void BlockBreakParticles::drawBatch(const Mat4& projection, const Mat4& view, GLuint atlas,
                                    bool itemBatch, float partialTick) {
    if (particles.empty() || program == 0 || vao == 0 || vbo == 0)
        return;
    vertices.clear();
    // Minecraft-style: flat quads that face the camera and show a random
    // 4x4 pixel piece of the block texture (no spinning cubes).
    const float* viewData = view.value.data();
    const Vec3 cameraRight{viewData[0], viewData[4], viewData[8]};
    const Vec3 cameraUp{viewData[1], viewData[5], viewData[9]};
    constexpr int triangleOrder[6] = {0, 1, 2, 2, 3, 0};
    constexpr float quadCorners[4][2] = {{-1, -1}, {-1, 1}, {1, 1}, {1, -1}};
    constexpr float quadUv[4][2] = {{0, 0}, {0, 1}, {1, 1}, {1, 0}};
    constexpr float particleShade = 0.6f;

    for (const BlockBreakParticle& particle : particles) {
        if ((particle.itemTile >= 0) != itemBatch)
            continue; // EATING_PARTICLES
        const float normalizedAge =
            std::clamp((particle.age + partialTick) / particle.lifetime, 0.0f, 1.0f);
        const float alpha = 1.0f; // VANILLA_BREAK: pieces do not fade out
        (void)normalizedAge;
        const float half = particle.size; // JAVA_PARTICLES
        const AtlasUvRect uvRect =
            particle.itemTile >= 0
                ? TextureAtlasLayout::uiTileUv(particle.itemTile)
                : TextureAtlasLayout::blockTileUv(static_cast<int>(Chunk::textureForBlock(
                      particle.type, static_cast<int>(particle.textureFace))));
        const float light = lightSampler ? lightSampler(particle.position) : 1.0f;
        for (int index : triangleOrder) {
            const Vec3 interpolated =
                particle.previousPosition + (particle.position - particle.previousPosition) *
                                                std::clamp(partialTick, 0.0f, 1.0f);
            const Vec3 position = interpolated + cameraRight * (quadCorners[index][0] * half) +
                                  cameraUp * (quadCorners[index][1] * half);
            const float u =
                uvRect.u0 + (uvRect.u1 - uvRect.u0) * (particle.sampleU + 0.25f * quadUv[index][0]);
            const float v = uvRect.vBottom + (uvRect.vTop - uvRect.vBottom) *
                                                 (particle.sampleV + 0.25f * quadUv[index][1]);
            appendParticleVertex(vertices, position, u, v, particle.tintRed, particle.tintGreen,
                                 particle.tintBlue, (particle.itemTile >= 0 ? 1.0f : particleShade) * light,
                                 alpha, particle.tintMode);
        }
    }

    if (vertices.empty())
        return;

    GLint previousProgram = 0;
    GLint previousVao = 0;
    GLint previousArrayBuffer = 0;
    GLint previousActiveTexture = 0;
    GLint previousTexture = 0;
    GLint previousBlendSourceRgb = GL_ONE;
    GLint previousBlendDestinationRgb = GL_ZERO;
    GLint previousBlendSourceAlpha = GL_ONE;
    GLint previousBlendDestinationAlpha = GL_ZERO;
    GLboolean previousDepth = glIsEnabled(GL_DEPTH_TEST);
    GLboolean previousBlend = glIsEnabled(GL_BLEND);
    GLboolean previousCull = glIsEnabled(GL_CULL_FACE);
    GLboolean previousDepthMask = GL_TRUE;
    glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
    glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
    glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousArrayBuffer);
    glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
    glGetIntegerv(GL_BLEND_SRC_RGB, &previousBlendSourceRgb);
    glGetIntegerv(GL_BLEND_DST_RGB, &previousBlendDestinationRgb);
    glGetIntegerv(GL_BLEND_SRC_ALPHA, &previousBlendSourceAlpha);
    glGetIntegerv(GL_BLEND_DST_ALPHA, &previousBlendDestinationAlpha);
    glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);
    glActiveTexture(GL_TEXTURE0);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);

    glEnable(GL_DEPTH_TEST);
    glDepthMask(GL_FALSE);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glDisable(GL_CULL_FACE);
    glUseProgram(program);
    glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                       projection.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, view.value.data());
    glUniform1i(glGetUniformLocation(program, "textureAtlas"), 0);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, atlas);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferSubData(GL_ARRAY_BUFFER, 0, static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                    vertices.data());
    glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(vertices.size() / FloatsPerVertex));

    glBindVertexArray(static_cast<GLuint>(previousVao));
    glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousArrayBuffer));
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
    glActiveTexture(static_cast<GLenum>(previousActiveTexture));
    glUseProgram(static_cast<GLuint>(previousProgram));
    glBlendFuncSeparate(static_cast<GLenum>(previousBlendSourceRgb),
                        static_cast<GLenum>(previousBlendDestinationRgb),
                        static_cast<GLenum>(previousBlendSourceAlpha),
                        static_cast<GLenum>(previousBlendDestinationAlpha));
    glDepthMask(previousDepthMask);
    if (previousDepth == GL_TRUE)
        glEnable(GL_DEPTH_TEST);
    else
        glDisable(GL_DEPTH_TEST);
    if (previousBlend == GL_TRUE)
        glEnable(GL_BLEND);
    else
        glDisable(GL_BLEND);
    if (previousCull == GL_TRUE)
        glEnable(GL_CULL_FACE);
    else
        glDisable(GL_CULL_FACE);
}
