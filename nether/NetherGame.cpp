#include "NetherChunk.hpp"
#include "NetherGame.hpp"
#include "NetherLavaFlow.hpp"   // NETHER_LAVA_FLOW
#include "NetherPlayer.hpp"
#include "NetherPlayerModel.hpp"
#include "NetherTextureAtlas.hpp"
#include "NetherWorld.hpp"
#include "entity/hostile/zombifiedpiglin/NetherZombifiedPiglin.hpp"
#include "entity/hostile/Piglin/NetherPiglin.hpp" // PIGLIN_BARTER
#include "entities/NetherEntityManager.hpp"
#include "entities/NetherMobRenderer.hpp"
#include "entities/NetherTextureCache.hpp"
#include "entities/EntityRegistry.hpp"
#include "entities/EntityRenderRegistry.hpp"
#include "entities/NetherEntityRegistration.hpp"
#include "entities/NetherAI.hpp"
#include "entity/projectile/fireball/NetherFireballModel.hpp"

#include "Math.hpp"
#include "TextureAtlas.hpp"

#include <GL/glew.h>
#include <GLFW/glfw3.h>

#include "NetherSound.hpp"

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <string>
#include <system_error>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <deque>
#include <unordered_set>
#include <iostream>
#include <limits>
#include <memory>
#include <unordered_map>
#include <vector>

#ifndef NETHER_ATLAS_PATH
#define NETHER_ATLAS_PATH "nether_atlas.png"
#endif

namespace {

constexpr float Pi = 3.14159265358979323846f;
constexpr int ViewDistanceChunks = 4;

struct Vertex {
    float x;
    float y;
    float z;
    float u;
    float v;
    float r;
    float g;
    float b;
};

struct ChunkPosition {
    int x;
    int z;

    bool operator==(const ChunkPosition& other) const {
        return x == other.x && z == other.z;
    }
};

struct ChunkPositionHash {
    std::size_t operator()(ChunkPosition position) const {
        const auto x = static_cast<std::uint32_t>(position.x);
        const auto z = static_cast<std::uint32_t>(position.z);
        return static_cast<std::size_t>((x * 0x9e3779b9U) ^ (z * 0x85ebca6bU));
    }
};

struct RenderChunk {
    std::unique_ptr<nether::Chunk> data;
    bool edited{false};  // changed by the player: kept in memory when unloaded
    GLuint vao{0};
    GLuint vbo{0};
    GLsizei vertexCount{0};
};

struct BlockTarget {
    int x{0};
    int y{0};
    int z{0};

    bool operator==(const BlockTarget& other) const {
        return x == other.x && y == other.y && z == other.z;
    }
};

struct Application {
    float yaw{-90.0f};
    float pitch{-5.0f};
    double previousMouseX{0.0};
    double previousMouseY{0.0};
    bool firstMouse{true};
    bool firstPerson{true};
    bool thirdPersonToggleDown{false};
    BlockTarget breakTarget{};
    bool hasBreakTarget{false};
    float breakProgress{0.0f};
    GLuint crackVao{0};
    GLuint crackVbo{0};
    GLsizei crackVertexCount{0};
};

int floorDivide(int value, int divisor) {
    const int quotient = value / divisor;
    return value % divisor < 0 ? quotient - 1 : quotient;
}

// REDSTONE_NETHER_LINK2: the portals of the Nether. (x, y, z) is the lowest interior block; the frame lies in
// the plane z = const, interior x..x+1, y..y+2. (ox, oy, oz) is the overworld portal it leads to.
struct PortalSite {
    int x, y, z;
    float ox, oy, oz;
    bool built;
};
std::vector<PortalSite>& portalSites() {
    static std::vector<PortalSite> sites;
    return sites;
}
int findPortalSite(int x, int z, int radius) {
    int best = -1;
    int bestDistance = radius + 1;
    const auto& sites = portalSites();
    for (std::size_t i = 0; i < sites.size(); ++i) {
        const int distance = std::max(std::abs(sites[i].x - x), std::abs(sites[i].z - z));
        if (distance < bestDistance) {
            best = static_cast<int>(i);
            bestDistance = distance;
        }
    }
    return best;
}
// A column near (tx, tz) with a floor above the lava sea; the platform is built around it.
bool pickPortalStand(std::uint64_t seed, int tx, int tz, int& outX, int& outY, int& outZ) {
    for (int ring = 0; ring <= 48; ++ring) {
        for (int dz = -ring; dz <= ring; ++dz) {
            for (int dx = -ring; dx <= ring; ++dx) {
                if (std::max(std::abs(dx), std::abs(dz)) != ring) continue;
                const int floor = nether::World::floorHeightAt(tx + dx, tz + dz, seed);
                if (floor > nether::World::LavaSeaLevel && floor < nether::Chunk::Height - 14) {
                    outX = tx + dx;
                    outY = floor + 1;
                    outZ = tz + dz;
                    return true;
                }
            }
        }
    }
    return false;
}

nether::Block blockAt(
    const std::unordered_map<ChunkPosition, RenderChunk, ChunkPositionHash>& chunks,
    int worldX, int y, int worldZ) {
    if (y < 0 || y >= nether::Chunk::Height) return nether::Block::Air;
    const int chunkX = floorDivide(worldX, nether::Chunk::Size);
    const int chunkZ = floorDivide(worldZ, nether::Chunk::Size);
    const auto found = chunks.find({chunkX, chunkZ});
    if (found == chunks.end()) return nether::Block::Air;
    const int localX = worldX - chunkX * nether::Chunk::Size;
    const int localZ = worldZ - chunkZ * nether::Chunk::Size;
    return found->second.data->get(localX, y, localZ);
}

bool raycastBlock(
    const std::unordered_map<ChunkPosition, RenderChunk, ChunkPositionHash>& chunks,
    nether::Vec3 origin, nether::Vec3 direction, float maximumDistance,
    BlockTarget& target) {
    constexpr float Step = 0.025f;
    const int steps = static_cast<int>(maximumDistance / Step);
    for (int stepIndex = 0; stepIndex <= steps; ++stepIndex) {
        const float distance = static_cast<float>(stepIndex) * Step;
        const int x = static_cast<int>(std::floor(origin.x + direction.x * distance));
        const int y = static_cast<int>(std::floor(origin.y + direction.y * distance));
        const int z = static_cast<int>(std::floor(origin.z + direction.z * distance));
        if (!nether::isTargetable(blockAt(chunks, x, y, z))) continue;
        target = {x, y, z};
        return true;
    }
    return false;
}

GLuint compileShader(GLenum type, const char* source) {
    const GLuint shader = glCreateShader(type);
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint success = GL_FALSE;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
    if (success == GL_FALSE) {
        char message[1024]{};
        glGetShaderInfoLog(shader, sizeof(message), nullptr, message);
        std::cerr << "Nether shader compilation failed: " << message << '\n';
        glDeleteShader(shader);
        return 0;
    }
    return shader;
}

GLuint createProgram(const char* vertexSource, const char* fragmentSource) {
    const GLuint vertex = compileShader(GL_VERTEX_SHADER, vertexSource);
    if (vertex == 0) return 0;
    const GLuint fragment = compileShader(GL_FRAGMENT_SHADER, fragmentSource);
    if (fragment == 0) {
        glDeleteShader(vertex);
        return 0;
    }
    const GLuint program = glCreateProgram();
    glAttachShader(program, vertex);
    glAttachShader(program, fragment);
    glLinkProgram(program);
    glDeleteShader(vertex);
    glDeleteShader(fragment);
    GLint success = GL_FALSE;
    glGetProgramiv(program, GL_LINK_STATUS, &success);
    if (success == GL_FALSE) {
        char message[1024]{};
        glGetProgramInfoLog(program, sizeof(message), nullptr, message);
        std::cerr << "Nether shader link failed: " << message << '\n';
        glDeleteProgram(program);
        return 0;
    }
    return program;
}

// Ambient particles: glowing spores in warped forests, ash in the basalt deltas
// and soul sand valleys. Nothing is stored: every particle's position is a pure
// function of time, wrapped around the camera, so there is nothing to update.
void appendAmbientParticles(std::vector<Vertex>& vertices, nether::Vec3 eye,
                            nether::Vec3 forward, float time,
                            const nether::Atmosphere& atmosphere) {
    constexpr int ParticleCount = 300;
    constexpr float BoxWidth = 38.0f;
    constexpr float BoxHeight = 24.0f;
    const float horizontal = std::sqrt(forward.x * forward.x + forward.z * forward.z);
    if (horizontal < 0.0001f) return;
    const nether::Vec3 right{-forward.z / horizontal, 0.0f, forward.x / horizontal};
    const nether::Vec3 up{right.y * forward.z - right.z * forward.y,
                          right.z * forward.x - right.x * forward.z,
                          right.x * forward.y - right.y * forward.x};
    const auto hash = [](std::uint32_t value) {
        value ^= value >> 16U;
        value *= 0x7feb352dU;
        value ^= value >> 15U;
        value *= 0x846ca68bU;
        value ^= value >> 16U;
        return value;
    };
    const auto fraction = [](std::uint32_t value) {
        return static_cast<float>(value & 0x00ffffffU) / 16777216.0f;
    };
    const auto wrap = [](float value, float center, float size) {
        const float scaled = (value - center) / size;
        return center + (scaled - std::floor(scaled) - 0.5f) * size;
    };
    for (int i = 0; i < ParticleCount; ++i) {
        const std::uint32_t seed = hash(static_cast<std::uint32_t>(i) * 0x9e3779b9U + 17U);
        const float pick = fraction(seed);
        float velocityX = 0.0f;
        float velocityY = 0.0f;
        float velocityZ = 0.0f;
        float size = 0.05f;
        nether::Vec3 color{};
        if (pick < atmosphere.warped) {            // spores drift upwards
            velocityX = 0.10f; velocityY = 0.45f; velocityZ = 0.06f;
            color = {0.35f, 0.95f, 1.0f};
        } else if (pick < atmosphere.warped + atmosphere.deltas) {  // grey ash falls
            velocityX = 0.28f; velocityY = -0.55f; velocityZ = 0.12f;
            color = {0.80f, 0.80f, 0.84f};
            size = 0.045f;
        } else if (pick < atmosphere.warped + atmosphere.deltas
                              + 0.6f * atmosphere.valley) {  // faint teal ash
            velocityX = 0.20f; velocityY = -0.35f; velocityZ = 0.10f;
            color = {0.55f, 0.85f, 0.85f};
            size = 0.04f;
        } else if (pick < atmosphere.warped + atmosphere.deltas
                              + 0.6f * atmosphere.valley + atmosphere.crimson) {
            // crimson spores sink slowly
            velocityX = 0.12f; velocityY = -0.14f; velocityZ = 0.08f;
            color = {1.0f, 0.34f, 0.30f};
        } else {
            continue;
        }
        const float sway = 0.5f * std::sin(time * 0.7f
                                           + static_cast<float>(seed % 97U));
        const float x = wrap(fraction(hash(seed + 1U)) * BoxWidth + velocityX * time + sway,
                             eye.x, BoxWidth);
        const float y = wrap(fraction(hash(seed + 2U)) * BoxHeight + velocityY * time,
                             eye.y, BoxHeight);
        const float z = wrap(fraction(hash(seed + 3U)) * BoxWidth + velocityZ * time + sway,
                             eye.z, BoxWidth);
        const nether::Vec3 corners[4] = {
            {x - right.x * size - up.x * size, y - up.y * size,
             z - right.z * size - up.z * size},
            {x - right.x * size + up.x * size, y + up.y * size,
             z - right.z * size + up.z * size},
            {x + right.x * size + up.x * size, y + up.y * size,
             z + right.z * size + up.z * size},
            {x + right.x * size - up.x * size, y - up.y * size,
             z + right.z * size - up.z * size},
        };
        for (int index : {0, 1, 2, 2, 3, 0}) {
            vertices.push_back({corners[index].x, corners[index].y, corners[index].z,
                                0.0f, 0.0f, color.x, color.y, color.z});
        }
    }
}

Mat4 lookAt(nether::Vec3 eye, nether::Vec3 target, nether::Vec3 up) {
    const auto subtract = [](nether::Vec3 a, nether::Vec3 b) {
        return nether::Vec3{a.x - b.x, a.y - b.y, a.z - b.z};
    };
    const auto dot = [](nether::Vec3 a, nether::Vec3 b) {
        return a.x * b.x + a.y * b.y + a.z * b.z;
    };
    const auto cross = [](nether::Vec3 a, nether::Vec3 b) {
        return nether::Vec3{a.y * b.z - a.z * b.y,
                            a.z * b.x - a.x * b.z,
                            a.x * b.y - a.y * b.x};
    };
    const auto normalize = [&](nether::Vec3 value) {
        const float length = std::sqrt(dot(value, value));
        return length > 0.0f
            ? nether::Vec3{value.x / length, value.y / length, value.z / length}
            : nether::Vec3{};
    };
    const nether::Vec3 forward = normalize(subtract(target, eye));
    const nether::Vec3 right = normalize(cross(forward, up));
    const nether::Vec3 cameraUp = cross(right, forward);
    Mat4 result{};
    result.value = {right.x, cameraUp.x, -forward.x, 0.0f,
                    right.y, cameraUp.y, -forward.y, 0.0f,
                    right.z, cameraUp.z, -forward.z, 0.0f,
                    -dot(right, eye), -dot(cameraUp, eye), dot(forward, eye), 1.0f};
    return result;
}

void mouseCallback(GLFWwindow* window, double x, double y) {
    auto* app = static_cast<Application*>(glfwGetWindowUserPointer(window));
    if (app == nullptr) return;
    if (glfwGetInputMode(window, GLFW_CURSOR) != GLFW_CURSOR_DISABLED) {
        app->previousMouseX = x;
        app->previousMouseY = y;
        app->firstMouse = true;
        return;
    }
    if (app->firstMouse) {
        app->previousMouseX = x;
        app->previousMouseY = y;
        app->firstMouse = false;
        return;
    }
    app->yaw += static_cast<float>(x - app->previousMouseX) * 0.12f;
    app->pitch -= static_cast<float>(y - app->previousMouseY) * 0.12f;
    app->pitch = std::clamp(app->pitch, -65.0f, 20.0f);
    app->previousMouseX = x;
    app->previousMouseY = y;
}

// Map each face corner to upright texture coordinates.
void faceUv(int face, float x, float y, float z, float& u, float& v) {
    switch (face) {
    case 0: u = z;       v = 1.0f - y; break;
    case 1: u = 1.0f-z;  v = 1.0f - y; break;
    case 4: u = 1.0f-x;  v = 1.0f - y; break;
    case 5: u = x;       v = 1.0f - y; break;
    default: u = x;      v = z;       break;
    }
}

void appendPlantVertices(std::vector<Vertex>& vertices, int x, int y,
                         int z, int tileIndex, float marker = 2.0f) {
    constexpr float cell = 20.0f;
    const int col = tileIndex % nether::TextureAtlasColumns;
    const int row = tileIndex / nether::TextureAtlasColumns;
    const float x0[2] = {0.12f, 0.88f};
    const float x1[2] = {0.88f, 0.12f};
    const int order[6] = {0, 1, 2, 2, 3, 0};
    const float py[4] = {0.0f, 1.0f, 1.0f, 0.0f};
    const float uvs[4][2] = {{0,1},{0,0},{1,0},{1,1}};

    for (int plane = 0; plane < 2; ++plane) {
        const float px[4] = {x0[plane], x0[plane], x1[plane], x1[plane]};
        const float pz[4] = {0.12f, 0.12f, 0.88f, 0.88f};
        for (int i : order) {
            const float u = (col * cell + 2.0f + uvs[i][0] * 15.0f)
                / (nether::TextureAtlasColumns * cell);
            const float v = (row * cell + 2.0f + uvs[i][1] * 15.0f)
                / (nether::TextureAtlasRows * cell);
            vertices.push_back({x + px[i], y + py[i], z + pz[i],
                                u, v, marker, marker, marker});  // tint above 1: plant (3: animated soul fire)
        }
    }
}

std::vector<Vertex> buildChunkVertices(
    const std::unordered_map<ChunkPosition, RenderChunk, ChunkPositionHash>& chunks,
    int chunkX, int chunkZ) {
    constexpr float corners[6][4][3] = {
        {{0,0,0},{0,1,0},{0,1,1},{0,0,1}},
        {{1,0,1},{1,1,1},{1,1,0},{1,0,0}},
        {{0,1,1},{0,1,0},{1,1,0},{1,1,1}},
        {{0,0,0},{0,0,1},{1,0,1},{1,0,0}},
        {{1,0,0},{1,1,0},{0,1,0},{0,0,0}},
        {{0,0,1},{0,1,1},{1,1,1},{1,0,1}}
    };
    constexpr int directions[6][3] = {
        {-1,0,0}, {1,0,0}, {0,1,0}, {0,-1,0}, {0,0,-1}, {0,0,1}
    };
    constexpr float brightness[6] = {0.72f,0.72f,1.0f,0.48f,0.84f,0.84f};
    constexpr float cellSize = 20.0f;
    std::vector<Vertex> vertices;
    const int originX = chunkX * nether::Chunk::Size;
    const int originZ = chunkZ * nether::Chunk::Size;
    const auto& chunk = *chunks.at({chunkX, chunkZ}).data;

    for (int z = 0; z < nether::Chunk::Size; ++z) {
        for (int x = 0; x < nether::Chunk::Size; ++x) {
            for (int y = 0; y < nether::Chunk::Height; ++y) {
                const nether::Block block = chunk.get(x, y, z);
                const nether::TextureTile tile = nether::textureForBlock(block);
                if (tile == nether::TextureTile::None) continue;
                if (nether::isPlant(block)) {
                    appendPlantVertices(vertices, originX + x, y, originZ + z,
                                        static_cast<int>(tile),
                                        block == nether::Block::SoulFire ? 3.0f : 2.0f);
                    continue;
                }
                const bool lowerSurface = nether::isLiquid(block)
                    && blockAt(chunks, originX + x, y + 1, originZ + z)
                        == nether::Block::Air;
                for (int face = 0; face < 6; ++face) {
                    const nether::Block neighbour = blockAt(
                        chunks, originX + x + directions[face][0],
                        y + directions[face][1],
                        originZ + z + directions[face][2]);
                    // A blaze spawner's cage is see-through: the faces next to it stay.
                    if ((nether::isSolidBlock(neighbour)
                         && neighbour != nether::Block::BlazeSpawner)
                        || (nether::isLiquid(neighbour)
                            && nether::isLiquid(block))) continue;
                    const int tileIndex =
                        static_cast<int>(nether::textureForBlockFace(block, face));
                    const int order[6] = {0,1,2,2,3,0};
                    for (int vertexIndex : order) {
                        const float px = static_cast<float>(originX + x)
                            + corners[face][vertexIndex][0];
                        float cornerY = corners[face][vertexIndex][1];
                        if (lowerSurface && cornerY > 0.5f) cornerY = 0.88f;
                        const float py = static_cast<float>(y) + cornerY;
                        const float pz = static_cast<float>(originZ + z)
                            + corners[face][vertexIndex][2];
                        const int tileColumn = tileIndex % nether::TextureAtlasColumns;
                        const int tileRow = tileIndex / nether::TextureAtlasColumns;
                        const float uvX = static_cast<float>(
                            tileColumn * static_cast<int>(cellSize) + 2);
                        // texture coordinates of this corner: see faceUv
                        float faceU = 0.0f, faceV = 0.0f;
                        faceUv(face, corners[face][vertexIndex][0],
                               corners[face][vertexIndex][1],
                               corners[face][vertexIndex][2], faceU, faceV);
                        const float u = (uvX + faceU * 15.0f)
                            / (nether::TextureAtlasColumns * cellSize);
                        const float v = (tileRow * cellSize + 2.0f + faceV * 15.0f)
                            / (nether::TextureAtlasRows * cellSize);
                        const float light = nether::isLiquid(block) ? 4.0f   // NETHER_LAVA_ANIM: lava marker
                            : nether::emitsLight(block) ? 1.0f : brightness[face];
                        vertices.push_back({px, py, pz, u, v, light, light, light});
                    }
                }
            }
        }
    }
    return vertices;
}

std::vector<Vertex> buildCrackVertices(
    const std::unordered_map<ChunkPosition, RenderChunk, ChunkPositionHash>& chunks,
    BlockTarget target, int stage) {
    constexpr float corners[6][4][3] = {
        {{0,0,0},{0,1,0},{0,1,1},{0,0,1}},
        {{1,0,1},{1,1,1},{1,1,0},{1,0,0}},
        {{0,1,1},{0,1,0},{1,1,0},{1,1,1}},
        {{0,0,0},{0,0,1},{1,0,1},{1,0,0}},
        {{1,0,0},{1,1,0},{0,1,0},{0,0,0}},
        {{0,0,1},{0,1,1},{1,1,1},{1,0,1}}
    };
    constexpr int directions[6][3] = {
        {-1,0,0}, {1,0,0}, {0,1,0}, {0,-1,0}, {0,0,-1}, {0,0,1}
    };
    constexpr int order[6] = {0,1,2,2,3,0};
    constexpr float brightness[6] = {0.72f,0.72f,1.0f,0.48f,0.84f,0.84f};
    constexpr float cellSize = 20.0f;
    const int tileIndex = static_cast<int>(nether::destroyStageTexture(stage));
    const int tileColumn = tileIndex % nether::TextureAtlasColumns;
    const int tileRow = tileIndex / nether::TextureAtlasColumns;
    const float uvX = static_cast<float>(tileColumn * 20 + 2);
    constexpr float uOffsets[4] = {0.0f, 15.0f, 15.0f, 0.0f};
    constexpr float vOffsets[4] = {17.0f, 17.0f, 2.0f, 2.0f};
    const float offset = 0.003f;
    std::vector<Vertex> vertices;

    for (int face = 0; face < 6; ++face) {
        if (nether::isSolidBlock(blockAt(chunks, target.x + directions[face][0],
                                         target.y + directions[face][1],
                                         target.z + directions[face][2]))) {
            continue;
        }
        for (int vertexIndex : order) {
            const float u = (uvX + uOffsets[vertexIndex])
                / (nether::TextureAtlasColumns * cellSize);
            const float v = (tileRow * cellSize + vOffsets[vertexIndex])
                / (nether::TextureAtlasRows * cellSize);
            const float light = brightness[face];
            vertices.push_back({
                target.x + corners[face][vertexIndex][0]
                    + directions[face][0] * offset,
                target.y + corners[face][vertexIndex][1]
                    + directions[face][1] * offset,
                target.z + corners[face][vertexIndex][2]
                    + directions[face][2] * offset,
                u, v, light, light, light
            });
        }
    }
    return vertices;
}

bool uploadChunk(RenderChunk& chunk, const std::vector<Vertex>& vertices) {
    if (chunk.vao == 0) glGenVertexArrays(1, &chunk.vao);
    if (chunk.vbo == 0) glGenBuffers(1, &chunk.vbo);
    glBindVertexArray(chunk.vao);
    glBindBuffer(GL_ARRAY_BUFFER, chunk.vbo);
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>(vertices.size() * sizeof(Vertex)),
                 vertices.empty() ? nullptr : vertices.data(), GL_STATIC_DRAW);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex), nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(2);
    chunk.vertexCount = static_cast<GLsizei>(vertices.size());
    glBindVertexArray(0);
    return glGetError() == GL_NO_ERROR;
}

void appendModelVertex(std::vector<Vertex>& vertices,
                       const nether::PlayerModelVertex& vertex) {
    vertices.push_back({vertex.position.x, vertex.position.y, vertex.position.z,
                        0.0f, 0.0f,
                        vertex.color.x, vertex.color.y, vertex.color.z});
}

bool uploadModel(GLuint& vao, GLuint& vbo, std::vector<Vertex>& vertices,
                 const std::vector<nether::PlayerModelVertex>& model) {
    vertices.clear();
    vertices.reserve(model.size());
    for (const auto& vertex : model) appendModelVertex(vertices, vertex);
    if (vao == 0) glGenVertexArrays(1, &vao);
    if (vbo == 0) glGenBuffers(1, &vbo);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>(vertices.size() * sizeof(Vertex)),
                 vertices.data(), GL_DYNAMIC_DRAW);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex), nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(2);
    glBindVertexArray(0);
    return glGetError() == GL_NO_ERROR;
}

}

// NETHER_SAVE: every chunk the player changed, kept for the whole session and written to disk.
using NetherChunkMap =
    std::unordered_map<ChunkPosition, std::unique_ptr<nether::Chunk>, ChunkPositionHash>;

NetherChunkMap& netherEditedChunks() {
    static NetherChunkMap chunks;
    return chunks;
}

constexpr std::uint32_t NetherSaveMagic = 0x3148544E; // "NTH1"
constexpr std::uint32_t NetherSaveLimit = 100000;     // sanity limit for a damaged file

template <typename T> void netherWrite(std::ostream& out, const T& value) {
    out.write(reinterpret_cast<const char*>(&value), sizeof(T));
}

template <typename T> bool netherRead(std::istream& in, T& value) {
    return static_cast<bool>(in.read(reinterpret_cast<char*>(&value), sizeof(T)));
}

bool readNetherSave(const std::filesystem::path& path, std::vector<PortalSite>& sites,
                    NetherChunkMap& chunks) {
    std::ifstream in(path, std::ios::binary);
    std::uint32_t magic = 0, siteCount = 0, chunkCount = 0;
    if (!netherRead(in, magic) || magic != NetherSaveMagic || !netherRead(in, siteCount) ||
        siteCount > NetherSaveLimit)
        return false;
    for (std::uint32_t i = 0; i < siteCount; ++i) {
        PortalSite site{};
        std::uint8_t built = 0;
        if (!netherRead(in, site.x) || !netherRead(in, site.y) || !netherRead(in, site.z) ||
            !netherRead(in, site.ox) || !netherRead(in, site.oy) || !netherRead(in, site.oz) ||
            !netherRead(in, built))
            return false;
        site.built = built != 0;
        sites.push_back(site);
    }
    if (!netherRead(in, chunkCount) || chunkCount > NetherSaveLimit)
        return false;
    std::vector<char> blocks(static_cast<std::size_t>(nether::Chunk::Size) * nether::Chunk::Height *
                             nether::Chunk::Size);
    for (std::uint32_t i = 0; i < chunkCount; ++i) {
        std::int32_t cx = 0, cz = 0;
        if (!netherRead(in, cx) || !netherRead(in, cz) ||
            !in.read(blocks.data(), static_cast<std::streamsize>(blocks.size())))
            return false;
        auto chunk = std::make_unique<nether::Chunk>(cx, cz);
        std::size_t next = 0;
        for (int y = 0; y < nether::Chunk::Height; ++y)
            for (int z = 0; z < nether::Chunk::Size; ++z)
                for (int x = 0; x < nether::Chunk::Size; ++x)
                    chunk->set(x, y, z,
                               static_cast<nether::Block>(
                                   static_cast<unsigned char>(blocks[next++])));
        chunks[{cx, cz}] = std::move(chunk);
    }
    return true;
}

// Called on entering: reads the file of this world once per world.
void loadNether(const std::string& directory) {
    static std::string loaded;
    if (directory.empty() || directory == loaded)
        return;
    loaded = directory;
    portalSites().clear();
    netherEditedChunks().clear();
    const std::filesystem::path path = std::filesystem::path(directory) / "nether.dat";
    std::error_code error;
    if (!std::filesystem::exists(path, error))
        return;
    std::vector<PortalSite> sites;
    NetherChunkMap chunks;
    if (!readNetherSave(path, sites, chunks)) {
        // keep the damaged file aside, so the next save does not destroy it
        std::cerr << "[Nether] could not read " << path.string() << " (kept as nether.dat.bad)\n";
        std::filesystem::rename(path, path.string() + ".bad", error);
        return;
    }
    portalSites() = std::move(sites);
    netherEditedChunks() = std::move(chunks);
}

// Called on leaving. Writes to a temporary file first, then replaces the old one.
void saveNether(const std::string& directory) {
    if (directory.empty())
        return;
    const std::filesystem::path path = std::filesystem::path(directory) / "nether.dat";
    const std::filesystem::path temporary = path.string() + ".tmp";
    {
        std::ofstream out(temporary, std::ios::binary | std::ios::trunc);
        netherWrite(out, NetherSaveMagic);
        netherWrite(out, static_cast<std::uint32_t>(portalSites().size()));
        for (const PortalSite& site : portalSites()) {
            netherWrite(out, site.x);
            netherWrite(out, site.y);
            netherWrite(out, site.z);
            netherWrite(out, site.ox);
            netherWrite(out, site.oy);
            netherWrite(out, site.oz);
            netherWrite(out, static_cast<std::uint8_t>(site.built ? 1 : 0));
        }
        netherWrite(out, static_cast<std::uint32_t>(netherEditedChunks().size()));
        for (const auto& [position, chunk] : netherEditedChunks()) {
            netherWrite(out, static_cast<std::int32_t>(position.x));
            netherWrite(out, static_cast<std::int32_t>(position.z));
            for (int y = 0; y < nether::Chunk::Height; ++y)
                for (int z = 0; z < nether::Chunk::Size; ++z)
                    for (int x = 0; x < nether::Chunk::Size; ++x)
                        netherWrite(out, static_cast<std::uint8_t>(chunk->get(x, y, z)));
        }
        if (!out.flush()) {
            std::cerr << "[Nether] could not save " << temporary.string() << "\n";
            return;
        }
    }
    std::error_code error;
    std::filesystem::rename(temporary, path, error);
    if (error)
        std::cerr << "[Nether] could not save " << path.string() << ": " << error.message() << "\n";
}

int nether::runGame(GLFWwindow* window,
                    const std::function<void(std::size_t)>& selectSharedHotbar,
                    const std::function<void(bool, double, double)>& drawSharedHud,
                    const std::function<void(double, double, bool)>& clickSharedInventory,
                    const std::function<void(bool)>& setSharedInventoryOpen,
                    const std::function<bool(int, ::Vec3)>& spawnSharedDrop,
                    const std::function<void(::Vec3, float,
                        const std::function<bool(::Vec3)>&)>& updateSharedDrops,
                    const std::function<void(const Mat4&, const Mat4&)>& drawSharedDrops,
                    const std::function<SharedWeaponStats()>& getSharedWeaponStats,
                    const std::function<void()>& damageSharedWeapon,
                    const std::function<bool()>& sharedPlayerWearsGold,
                    const std::function<void(float, ::Vec3)>& damageSharedPlayer,
                    const std::function<void(float, float, bool, bool)>& drawSharedHand,
                    const std::function<void(double, double, int, ::Vec3, ::Vec3)>& dropSharedStack,
                    const std::function<int(bool)>& sharedPlaceBlock,
                    const std::function<void(bool, float,
                const std::function<bool(float, float, float)>&)>& sharedLavaTick,
                    const std::function<void(int, ::Vec3, bool)>& onMobKilled,   // REDSTONE_NETHER_MOBS
                    const std::function<void(float)>& sharedStatusTick,
                    NetherLink* link) {   // NETHER_HAND, REDSTONE_NETHER_LINK2
    if (window == nullptr) return 1;
    glfwMakeContextCurrent(window);
    while (glGetError() != GL_NO_ERROR) {}
    glEnable(GL_DEPTH_TEST);
    glDisable(GL_CULL_FACE);

    constexpr const char* vertexShader = R"(#version 330 core
layout(location=0) in vec3 position;
layout(location=1) in vec2 uv;
layout(location=2) in vec3 tint;
uniform mat4 projection;
uniform mat4 view;
out vec2 textureUv;
out vec3 vertexTint;
out float fogDistance;
void main() {
    textureUv = uv;
    vertexTint = tint;
    vec4 viewPosition = view * vec4(position, 1.0);
    fogDistance = length(viewPosition.xyz);
    gl_Position = projection * viewPosition;
})";
    constexpr const char* fragmentShader = R"(#version 330 core
in vec2 textureUv;
in vec3 vertexTint;
in float fogDistance;
uniform vec3 fogColor;
uniform float fogStart;
uniform float fogEnd;
uniform sampler2D atlas;
uniform int useTexture;
uniform float animTime;
uniform float fireFps;
uniform int fireBase;
uniform int fireFrames;
uniform ivec2 atlasTiles;
uniform int lavaBase;   // NETHER_LAVA_ANIM
uniform int lavaHome;
uniform int lavaFrames;
uniform float lavaFps;
out vec4 color;
void main() {
    vec2 uv = textureUv;
    // Soul fire (tint marker 3.0) steps through its frame tiles, which follow each
    // other in the atlas, by moving the texture coordinates by whole tiles.
    // NETHER_LAVA_ANIM: lava (tint marker 4.0) steps through its frame tiles
    bool lavaTile = vertexTint.r > 3.5;
    if (lavaTile && lavaFrames > 1) {
        int tile = lavaBase + int(floor(animTime * lavaFps)) % lavaFrames;
        uv += vec2(float(tile % atlasTiles.x - lavaHome % atlasTiles.x) / float(atlasTiles.x),
                   float(tile / atlasTiles.x - lavaHome / atlasTiles.x) / float(atlasTiles.y));
    }
    if (!lavaTile && vertexTint.r > 2.5 && fireFrames > 1) {
        int tile = fireBase + int(floor(animTime * fireFps)) % fireFrames;
        uv += vec2(float(tile % atlasTiles.x - fireBase % atlasTiles.x) / float(atlasTiles.x),
                   float(tile / atlasTiles.x - fireBase / atlasTiles.x) / float(atlasTiles.y));
    }
    vec4 texel = useTexture == 1 ? texture(atlas, uv) : vec4(1.0);
    // Plants carry a tint above 1.0 as a marker. Their transparent texels are cut
    // out; if the atlas lost its alpha channel, pure black texels are cut out too.
    bool cutout = vertexTint.r > 1.5 && !lavaTile;
    vec3 tintColor = lavaTile ? vec3(1.0)
        : (cutout ? vec3(vertexTint.r > 2.5 ? 1.0 : 0.95) : vertexTint);
    if (texel.a < 0.1
        || (cutout && max(max(texel.r, texel.g), texel.b) < 0.04)) discard;
    float fogAmount = clamp((fogDistance - fogStart) / max(fogEnd - fogStart, 0.001),
                            0.0, 1.0);
    color = vec4(mix(texel.rgb * tintColor, fogColor, fogAmount), texel.a);
})";
    const GLuint program = createProgram(vertexShader, fragmentShader);
    if (program == 0) {
        std::cerr << "Could not create the Nether shader program\n";
        return 1;
    }
    const GLuint atlas = loadTextureAtlas(NETHER_ATLAS_PATH);
    if (atlas == 0) {
        std::cerr << "Could not load the Nether texture atlas: "
                  << NETHER_ATLAS_PATH << '\n';
        glDeleteProgram(program);
        return 1;
    }

    if (link != nullptr) loadNether(link->saveDirectory); // NETHER_SAVE

    Application application;
    constexpr std::uint64_t Seed = 937;
    int linkedSite = -1;   // REDSTONE_NETHER_LINK2: index in portalSites() when we came through a portal
    const nether::SpawnPoint spawn = [&]() -> nether::SpawnPoint {
        if (link != nullptr && link->hasEntry) {
            link->exitedByPortal = false;
            const int targetX = static_cast<int>(std::floor(link->entryX / 8.0f));
            const int targetZ = static_cast<int>(std::floor(link->entryZ / 8.0f));
            linkedSite = findPortalSite(targetX, targetZ, 16);
            if (linkedSite < 0) {
                int sx = 0, sy = 0, sz = 0;
                if (!pickPortalStand(Seed, targetX, targetZ, sx, sy, sz)) {
                    const nether::SpawnPoint fallback = nether::World::findSpawnPoint(Seed);
                    sx = fallback.x;
                    sy = fallback.y;
                    sz = fallback.z;
                }
                portalSites().push_back({sx, sy, sz, link->entryX, link->entryY, link->entryZ, false});
                linkedSite = static_cast<int>(portalSites().size()) - 1;
            }
            const PortalSite& site = portalSites()[static_cast<std::size_t>(linkedSite)];
            return {site.x, site.y, site.z + 2};
        }
        return nether::World::findSpawnPoint(Seed);
    }();
    {
        const nether::SpawnPoint fortress = nether::World::fortressStandPoint(Seed);
        std::cout << "[Nether] a Nether Fortress stands at " << fortress.x << ", "
                  << fortress.y << ", " << fortress.z << " (press U to go there)\n";
    }
    nether::Player player({
        static_cast<float>(spawn.x) + 0.5f,
        static_cast<float>(spawn.y) + 0.02f,
        static_cast<float>(spawn.z) + 0.5f
    });
    std::unordered_map<ChunkPosition, RenderChunk, ChunkPositionHash> chunks;
    int lastChunkX = std::numeric_limits<int>::max();
    float masterVolume = 0.35f;
    if (const char* volumeText = std::getenv("MINI_VOXEL_MASTER_VOLUME")) {
        char* volumeEnd = nullptr;
        const float parsedVolume = std::strtof(volumeText, &volumeEnd);
        if (volumeEnd != volumeText && *volumeEnd == '\0' && std::isfinite(parsedVolume)) {
            masterVolume = std::clamp(parsedVolume, 0.0f, 1.0f);
        }
    }
    nether::BlockSoundPlayer blockSounds;
    blockSounds.initialize(NETHER_AUDIO_DIR, OVERWORLD_AUDIO_DIR, masterVolume);
    nether::Vec3 previousFeet = player.position();
    float footstepDistance = 0.0f;
    // Chunk streaming state.
    constexpr int ChunksPerFrame = 2;
    constexpr int MeshesPerFrame = 4;
    // REDSTONE_NETHER_LINK2: kept between visits, so the Nether is no longer rebuilt every time you enter it.
    auto& editedChunks = netherEditedChunks(); // NETHER_SAVE
    std::vector<ChunkPosition> pendingChunks;
    std::deque<ChunkPosition> meshQueue;
    std::unordered_set<ChunkPosition, ChunkPositionHash> meshQueued;
    bool initialLoad = true;
    const auto queueMesh = [&](ChunkPosition position) {
        if (meshQueued.insert(position).second) meshQueue.push_back(position);
    };
    nether::LavaFlow lavaFlow;   // NETHER_LAVA_FLOW
    int lastChunkZ = std::numeric_limits<int>::max();
    GLuint playerVao = 0;
    GLuint playerVbo = 0;
    GLuint crackVao = 0;
    GLuint crackVbo = 0;
    RenderChunk particleMesh;
    std::vector<Vertex> particleVertices;
    nether::FogColor currentFog =
        nether::World::atmosphereAt(spawn.x, spawn.z, Seed).fog;
    std::vector<Vertex> playerVertices;
    bool failed = false;
    int displayedCrackStage = -1;
    BlockTarget displayedCrackTarget{};
    bool hasDisplayedCrackTarget = false;

    nether::NetherEntityManager entities;
    entities.onRemoved = [&](const nether::NetherEntity& gone) {   // REDSTONE_NETHER_MOBS
        if (!onMobKilled || !gone.wasHitByPlayer()) return;
        const nether::Vec3 where = gone.position();
        onMobKilled(static_cast<int>(gone.type()), {where.x, where.y, where.z}, true);
    };
    bool previousAttackButton = false;
    float meleeCooldown = 0.0f;
    float mobSpawnTimer = 2.0f;
    float ghastSpawnTimer = 6.0f;
    float witherSkeletonTimer = 3.0f;
    bool previousSpawnWitherKey = false;
    bool previousSpawnBlazeKey = false;
    float blazeScanTimer = 0.0f;
    bool blazeSpawnersEnabled = true;
    bool previousToggleSpawnersKey = false;
    bool previousForceSpawnKey = false;
    struct BlazeSpawnerState { int x; int y; int z; float timer; };
    std::vector<BlazeSpawnerState> blazeSpawners;
    bool previousSpawnGhastKey = false;
    bool previousFortressKey = false;
    std::uint32_t mobSpawnRandom = 2463534242u;
    bool previousSpawnPiglinKey = false;
    bool previousSpawnHoglinKey = false;
    bool previousClearMobsKey = false;
    nether::NetherMobRenderer mobRenderer;
    nether::TextureCache mobTextures;
    nether::EntityRegistry entityRegistry;
    nether::EntityRenderRegistry entityRenderRegistry;
    nether::registerNetherEntities(entityRegistry, entityRenderRegistry);

    if (!mobRenderer.initialize()) {
        std::cerr << "Could not initialize Nether mob renderer\n";
        return 1;
    }

    void* previousUserPointer = glfwGetWindowUserPointer(window);
    const GLFWcursorposfun previousCursorCallback =
        glfwSetCursorPosCallback(window, mouseCallback);
    const int previousCursorMode = glfwGetInputMode(window, GLFW_CURSOR);
    glfwSetWindowUserPointer(window, &application);
    glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_DISABLED);

    // Piglins are spawned after the first chunks exist (see the main loop).
    bool initialMobsSpawned = false;
    std::array<bool, 9> numberKeyWasDown{};

    bool leaveDimension = false;
    bool inventoryOpen = false;
    bool inventoryKeyWasDown = false;
    bool escapeKeyWasDown = false;
    bool previousInventoryLeft = false;
    bool previousInventoryRight = false;
    if (link != nullptr && linkedSite >= 0)
        application.yaw = -90.0f; // face the portal (it lies towards -z)
    // REDSTONE_NETHER_LINK2: builds the portal platform once the chunks around it exist.
    const auto buildPortal = [&](PortalSite& site) {
        const auto put = [&](int x, int y, int z, nether::Block block) {
            if (y < 0 || y >= nether::Chunk::Height) return;
            const int cx = floorDivide(x, nether::Chunk::Size);
            const int cz = floorDivide(z, nether::Chunk::Size);
            const auto it = chunks.find({cx, cz});
            if (it == chunks.end()) return;
            const int lx = x - cx * nether::Chunk::Size;
            const int lz = z - cz * nether::Chunk::Size;
            if (!it->second.data->set(lx, y, lz, block)) return;
            it->second.edited = true;
            queueMesh({cx, cz});
            if (lx == 0) queueMesh({cx - 1, cz});
            if (lx == nether::Chunk::Size - 1) queueMesh({cx + 1, cz});
            if (lz == 0) queueMesh({cx, cz - 1});
            if (lz == nether::Chunk::Size - 1) queueMesh({cx, cz + 1});
        };
        for (int z = site.z - 1; z <= site.z + 3; ++z) {
            for (int x = site.x - 2; x <= site.x + 3; ++x) {
                for (int y = site.y; y <= site.y + 4; ++y) put(x, y, z, nether::Block::Air);
                if (!nether::isSolidBlock(blockAt(chunks, x, site.y - 1, z)))
                    put(x, site.y - 1, z, nether::Block::Blackstone);
            }
        }
        for (int x = site.x - 1; x <= site.x + 2; ++x) {
            for (int y = site.y - 1; y <= site.y + 3; ++y) {
                const bool edge = x == site.x - 1 || x == site.x + 2 || y == site.y - 1 || y == site.y + 3;
                if (!edge) continue;
                const bool lamp = y == site.y + 3 && (x == site.x || x == site.x + 1);
                put(x, y, site.z, lamp ? nether::Block::Glowstone : nether::Block::Blackstone);
            }
        }
        site.built = true;
        std::cout << "[Nether] return portal built at " << site.x << ", " << site.y << ", "
                  << site.z << "\n";
    };
    float portalGrace = 1.5f;
    while (!leaveDimension && glfwWindowShouldClose(window) == GLFW_FALSE) {
        glfwPollEvents();
        const bool escapeDown = glfwGetKey(window, GLFW_KEY_ESCAPE) == GLFW_PRESS;
        if (escapeDown && !escapeKeyWasDown) {
            if (inventoryOpen) {
                inventoryOpen = false;
                if (setSharedInventoryOpen) setSharedInventoryOpen(false);
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_DISABLED);
                application.firstMouse = true;
            } else {
                leaveDimension = true;
            }
        }
        escapeKeyWasDown = escapeDown;
        const bool inventoryKeyDown = glfwGetKey(window, GLFW_KEY_E) == GLFW_PRESS;
        if (inventoryKeyDown && !inventoryKeyWasDown) {
            inventoryOpen = !inventoryOpen;
            if (setSharedInventoryOpen) setSharedInventoryOpen(inventoryOpen);
            glfwSetInputMode(window, GLFW_CURSOR, inventoryOpen
                ? GLFW_CURSOR_NORMAL : GLFW_CURSOR_DISABLED);
            application.firstMouse = true;
        }
        inventoryKeyWasDown = inventoryKeyDown;
        const bool thirdPersonToggle =
            glfwGetKey(window, GLFW_KEY_F5) == GLFW_PRESS;
        if (!inventoryOpen && thirdPersonToggle && !application.thirdPersonToggleDown) {
            application.firstPerson = !application.firstPerson;
        }
        application.thirdPersonToggleDown = thirdPersonToggle;
        const double currentTime = glfwGetTime();
        static double previousTime = currentTime;
        const float deltaTime = static_cast<float>(
            std::clamp(currentTime - previousTime, 0.0, 0.05));
        previousTime = currentTime;
        meleeCooldown = std::max(0.0f, meleeCooldown - deltaTime);
        if (sharedStatusTick) sharedStatusTick(deltaTime);   // REDSTONE_NETHER_MOBS

        for (std::size_t slot = 0; slot < numberKeyWasDown.size(); ++slot) {
            const bool keyDown = glfwGetKey(
                window, GLFW_KEY_1 + static_cast<int>(slot)) == GLFW_PRESS;
            if (!inventoryOpen && keyDown && !numberKeyWasDown[slot] && selectSharedHotbar) {
                selectSharedHotbar(slot);
            }
            numberKeyWasDown[slot] = keyDown;
        }

        const bool inventoryLeft = glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_LEFT) == GLFW_PRESS;
        const bool inventoryRight = glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS;
        if (inventoryOpen && clickSharedInventory) {
            double cursorX = 0.0;
            double cursorY = 0.0;
            glfwGetCursorPos(window, &cursorX, &cursorY);
            if (inventoryLeft && !previousInventoryLeft)
                clickSharedInventory(cursorX, cursorY, true);
            if (inventoryRight && !previousInventoryRight)
                clickSharedInventory(cursorX, cursorY, false);
        }
        // NETHER_DROPS: throwing stacks out of the inventory.
        {
            const bool dropKeyDown = glfwGetKey(window, GLFW_KEY_Q) == GLFW_PRESS;
            static bool previousDropKey = false;
            if (inventoryOpen && dropSharedStack) {
                double dropCursorX = 0.0;
                double dropCursorY = 0.0;
                glfwGetCursorPos(window, &dropCursorX, &dropCursorY);
                const float dropYaw = application.yaw * Pi / 180.0f;
                const float dropPitch = application.pitch * Pi / 180.0f;
                const float lookX = std::cos(dropYaw) * std::cos(dropPitch);
                const float lookY = std::sin(dropPitch);
                const float lookZ = std::sin(dropYaw) * std::cos(dropPitch);
                const nether::Vec3 body = player.position();
                const ::Vec3 dropOrigin{body.x + lookX * 0.6f,
                                        body.y + nether::Player::EyeHeight - 0.25f + lookY * 0.6f,
                                        body.z + lookZ * 0.6f};
                const ::Vec3 dropDirection{lookX, lookY, lookZ};
                if (inventoryLeft && !previousInventoryLeft)
                    dropSharedStack(dropCursorX, dropCursorY, 0, dropOrigin, dropDirection);
                if (inventoryRight && !previousInventoryRight)
                    dropSharedStack(dropCursorX, dropCursorY, 1, dropOrigin, dropDirection);
                if (dropKeyDown && !previousDropKey) {
                    const bool ctrl = glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS
                        || glfwGetKey(window, GLFW_KEY_RIGHT_CONTROL) == GLFW_PRESS;
                    dropSharedStack(dropCursorX, dropCursorY, ctrl ? 3 : 2, dropOrigin, dropDirection);
                }
            }
            previousDropKey = dropKeyDown;
        }
        previousInventoryLeft = inventoryLeft;
        previousInventoryRight = inventoryRight;

        const nether::Vec3 position = player.position();
        const int centerX = floorDivide(static_cast<int>(std::floor(position.x)),
                                        nether::Chunk::Size);
        const int centerZ = floorDivide(static_cast<int>(std::floor(position.z)),
                                        nether::Chunk::Size);
        if (centerX != lastChunkX || centerZ != lastChunkZ) {
            // Unload the chunks that are now out of range. Chunks the player changed
            // are kept in memory (editedChunks) so the changes are still there when
            // the chunk comes back into range.
            for (auto it = chunks.begin(); it != chunks.end();) {
                const bool inRange =
                    std::abs(it->first.x - centerX) <= ViewDistanceChunks
                    && std::abs(it->first.z - centerZ) <= ViewDistanceChunks;
                if (inRange) {
                    ++it;
                    continue;
                }
                if (it->second.vbo != 0) glDeleteBuffers(1, &it->second.vbo);
                if (it->second.vao != 0) glDeleteVertexArrays(1, &it->second.vao);
                if (it->second.edited) editedChunks[it->first] = std::move(it->second.data);
                it = chunks.erase(it);
            }
            // Queue the chunks that are missing, nearest first.
            pendingChunks.clear();
            for (int z = centerZ - ViewDistanceChunks; z <= centerZ + ViewDistanceChunks; ++z) {
                for (int x = centerX - ViewDistanceChunks; x <= centerX + ViewDistanceChunks; ++x) {
                    if (chunks.find({x, z}) == chunks.end()) pendingChunks.push_back({x, z});
                }
            }
            std::sort(pendingChunks.begin(), pendingChunks.end(),
                      [&](const ChunkPosition& first, const ChunkPosition& second) {
                          const int firstDistance = (first.x - centerX) * (first.x - centerX)
                              + (first.z - centerZ) * (first.z - centerZ);
                          const int secondDistance = (second.x - centerX) * (second.x - centerX)
                              + (second.z - centerZ) * (second.z - centerZ);
                          return firstDistance < secondDistance;
                      });
            lastChunkX = centerX;
            lastChunkZ = centerZ;
        }
        {
            // Stream chunks in a few per frame instead of rebuilding the whole map.
            // The very first load is done in one go so the player does not start
            // standing in the void.
            int chunkBudget = initialLoad ? static_cast<int>(pendingChunks.size())
                                          : ChunksPerFrame;
            while (chunkBudget-- > 0 && !pendingChunks.empty()) {
                const ChunkPosition position = pendingChunks.front();
                pendingChunks.erase(pendingChunks.begin());
                if (std::abs(position.x - lastChunkX) > ViewDistanceChunks
                    || std::abs(position.z - lastChunkZ) > ViewDistanceChunks
                    || chunks.find(position) != chunks.end()) {
                    continue;  // the player moved on, or it is already loaded
                }
                RenderChunk chunk;
                const auto edited = editedChunks.find(position);
                if (edited != editedChunks.end()) {
                    chunk.data = std::move(edited->second);
                    chunk.edited = true;
                    editedChunks.erase(edited);
                } else {
                    chunk.data = std::make_unique<nether::Chunk>(position.x, position.z);
                    nether::World::generateChunkData(*chunk.data, Seed);
                }
                chunks.emplace(position, std::move(chunk));
                // The new chunk and its four neighbours need a new mesh: faces on
                // their shared border were drawn or hidden without knowing each other.
                queueMesh(position);
                queueMesh({position.x - 1, position.z});
                queueMesh({position.x + 1, position.z});
                queueMesh({position.x, position.z - 1});
                queueMesh({position.x, position.z + 1});
            }
            int meshBudget = initialLoad ? static_cast<int>(meshQueue.size()) : MeshesPerFrame;
            while (meshBudget-- > 0 && !meshQueue.empty()) {
                const ChunkPosition position = meshQueue.front();
                meshQueue.pop_front();
                meshQueued.erase(position);
                const auto found = chunks.find(position);
                if (found == chunks.end()) continue;
                const auto vertices = buildChunkVertices(chunks, position.x, position.z);
                if (!uploadChunk(found->second, vertices)) {
                    std::cerr << "Could not upload Nether chunk mesh\n";
                    failed = true;
                    break;
                }
            }
            initialLoad = false;
            if (link != nullptr && linkedSite >= 0 &&
                !portalSites()[static_cast<std::size_t>(linkedSite)].built)
                buildPortal(portalSites()[static_cast<std::size_t>(linkedSite)]);   // REDSTONE_NETHER_LINK2
        }
        if (failed) break;

        if (!initialMobsSpawned && !initialLoad) {
            // Put Piglins and Hoglins on solid ground around the player.
            initialMobsSpawned = true;
            const nether::Vec3 center = player.position();

            // Standing room for a mob of this width at a column, if any.
            const auto findFeetY = [&](int blockX, int blockZ, float mobWidth, int& feetY) {
                const int floorY = nether::World::floorHeightAt(blockX, blockZ, Seed);
                if (floorY <= nether::World::LavaSeaLevel) return false;
                const int ring = mobWidth > 1.0f ? 1 : 0;
                for (int y = floorY + 3; y >= std::max(1, floorY - 3); --y) {
                    bool fits = nether::isSolidBlock(blockAt(chunks, blockX, y - 1, blockZ));
                    for (int dx = -ring; dx <= ring && fits; ++dx) {
                        for (int dz = -ring; dz <= ring && fits; ++dz) {
                            if (nether::isSolidBlock(blockAt(chunks, blockX + dx, y, blockZ + dz))
                                || nether::isSolidBlock(blockAt(chunks, blockX + dx, y + 1, blockZ + dz))
                                || nether::isLiquid(blockAt(chunks, blockX + dx, y, blockZ + dz))) {
                                fits = false;
                            }
                        }
                    }
                    if (fits) {
                        feetY = y;
                        return true;
                    }
                }
                return false;
            };

            const auto spawnMobs = [&](nether::EntityType type, float mobWidth, int wanted,
                                       float minRadius, float maxRadius, bool crimsonOnly) {
                int spawned = 0;
                for (int attempt = 0; attempt < 240 && spawned < wanted; ++attempt) {
                    const float angle = static_cast<float>(attempt) * 2.399963f;
                    const float radius = minRadius + (maxRadius - minRadius)
                        * static_cast<float>((attempt * 37) % 100) / 100.0f;
                    const int blockX = static_cast<int>(std::floor(center.x + std::cos(angle) * radius));
                    const int blockZ = static_cast<int>(std::floor(center.z + std::sin(angle) * radius));
                    if (crimsonOnly
                        && nether::World::biomeAt(blockX, blockZ, Seed) != nether::Biome::CrimsonForest) {
                        continue;
                    }
                    int feetY = 0;
                    if (!findFeetY(blockX, blockZ, mobWidth, feetY)) continue;
                    auto mob = entityRegistry.create(
                        type,
                        nether::Vec3{static_cast<float>(blockX) + 0.5f,
                                     static_cast<float>(feetY) + 0.02f,
                                     static_cast<float>(blockZ) + 0.5f});
                    if (mob) {
                        entities.add(std::move(mob));
                        ++spawned;
                    }
                }
                return spawned;
            };

            const int piglins = spawnMobs(nether::EntityType::Piglin, 0.6f, 4, 12.0f, 24.0f, false);
            spawnMobs(nether::EntityType::MagmaCube, 1.1f, 2, 14.0f, 40.0f, false);
            spawnMobs(nether::EntityType::ZombifiedPiglin, 0.6f, 4, 10.0f, 30.0f, false);
            // Hoglins live in the Crimson Forest only (more appear while you explore).
            const int hoglins = spawnMobs(nether::EntityType::Hoglin, 1.4f, 3, 10.0f, 60.0f, true);
            std::cout << "[Nether] spawned " << piglins << " Piglin(s), "
                      << hoglins << " Hoglin(s)\n";
        }

        nether::PlayerInput input;
        input.forward = !inventoryOpen
            ? (glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS ? 1.0f : 0.0f)
                - (glfwGetKey(window, GLFW_KEY_S) == GLFW_PRESS ? 1.0f : 0.0f) : 0.0f;
        input.sideways = !inventoryOpen
            ? (glfwGetKey(window, GLFW_KEY_D) == GLFW_PRESS ? 1.0f : 0.0f)
                - (glfwGetKey(window, GLFW_KEY_A) == GLFW_PRESS ? 1.0f : 0.0f) : 0.0f;
        input.jump = !inventoryOpen && glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS;
        input.sprint = !inventoryOpen && glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
        const auto solidAt = [&](int x, int y, int z) {
            const int chunkX = floorDivide(x, nether::Chunk::Size);
            const int chunkZ = floorDivide(z, nether::Chunk::Size);
            if (chunks.find({chunkX, chunkZ}) == chunks.end()) return true;
            return nether::isSolidBlock(blockAt(chunks, x, y, z));
        };
        const nether::Vec3 bodyPosition = player.position();
        const bool inLiquid = nether::isLiquid(blockAt(
            chunks, static_cast<int>(std::floor(bodyPosition.x)),
            static_cast<int>(std::floor(bodyPosition.y + 0.6f)),
            static_cast<int>(std::floor(bodyPosition.z))));
        player.update(input, deltaTime, application.yaw, solidAt, inLiquid);
        if (link != nullptr && !initialLoad) {   // REDSTONE_NETHER_LINK2: walking into a portal frame
            portalGrace = std::max(0.0f, portalGrace - deltaTime);
            const nether::Vec3 feet = player.position();
            for (const PortalSite& site : portalSites()) {
                if (!site.built || portalGrace > 0.0f) continue;
                if (feet.x >= static_cast<float>(site.x) && feet.x < static_cast<float>(site.x + 2) &&
                    feet.z >= static_cast<float>(site.z) && feet.z < static_cast<float>(site.z + 1) &&
                    feet.y >= static_cast<float>(site.y) - 0.3f && feet.y < static_cast<float>(site.y + 3)) {
                    link->exitedByPortal = true;
                    link->exitX = site.ox;
                    link->exitY = site.oy;
                    link->exitZ = site.oz;
                    leaveDimension = true;
                    break;
                }
            }
        }
        {   // NETHER_LAVA_FLOW: lava flows, changed chunks are re-meshed
            lavaFlow.update(
                deltaTime,
                [&](int x, int y, int z) { return blockAt(chunks, x, y, z); },
                [&](int x, int y, int z, nether::Block block) {
                    if (y < 0 || y >= nether::Chunk::Height) return false;
                    const int cx = floorDivide(x, nether::Chunk::Size);
                    const int cz = floorDivide(z, nether::Chunk::Size);
                    const auto it = chunks.find({cx, cz});
                    if (it == chunks.end()) return false;
                    const int lx = x - cx * nether::Chunk::Size;
                    const int lz = z - cz * nether::Chunk::Size;
                    if (!it->second.data->set(lx, y, lz, block)) return false;
                    it->second.edited = true;
                    queueMesh({cx, cz});
                    if (lx == 0) queueMesh({cx - 1, cz});
                    if (lx == nether::Chunk::Size - 1) queueMesh({cx + 1, cz});
                    if (lz == 0) queueMesh({cx, cz - 1});
                    if (lz == nether::Chunk::Size - 1) queueMesh({cx, cz + 1});
                    return true;
                });
        }
        if (link != nullptr && link->standOnMagma && player.grounded()) { // MAGMA_DAMAGE
            const nether::Vec3 at = player.position();
            bool onMagma = false;
            for (const float dx : {-0.29f, 0.29f})
                for (const float dz : {-0.29f, 0.29f})
                    onMagma = onMagma || blockAt(chunks,
                        static_cast<int>(std::floor(at.x + dx)),
                        static_cast<int>(std::floor(at.y - 0.1f)),
                        static_cast<int>(std::floor(at.z + dz))) == nether::Block::MagmaBlock;
            if (onMagma) link->standOnMagma();
        }
        if (sharedLavaTick) {   // NETHER_LAVA
            const auto lavaAtPoint = [&](float x, float y, float z) {
                return nether::isLiquid(blockAt(chunks, static_cast<int>(std::floor(x)),
                                                static_cast<int>(std::floor(y)),
                                                static_cast<int>(std::floor(z))));
            };
            const bool bodyInLava = inLiquid || lavaAtPoint(bodyPosition.x, bodyPosition.y + 0.05f,
                                                            bodyPosition.z);
            sharedLavaTick(bodyInLava, deltaTime, lavaAtPoint);
        }
        const auto droppedItemCollides = [&](::Vec3 center) {
            constexpr float halfSize = 0.16f;
            constexpr float halfHeight = 0.16f;
            const int minX = static_cast<int>(std::floor(center.x - halfSize));
            const int maxX = static_cast<int>(std::floor(center.x + halfSize));
            const int minY = static_cast<int>(std::floor(center.y - halfHeight));
            const int maxY = static_cast<int>(std::floor(center.y + halfHeight));
            const int minZ = static_cast<int>(std::floor(center.z - halfSize));
            const int maxZ = static_cast<int>(std::floor(center.z + halfSize));
            for (int x = minX; x <= maxX; ++x) {
                for (int y = minY; y <= maxY; ++y) {
                    for (int z = minZ; z <= maxZ; ++z) {
                        if (y < 0 || y >= nether::Chunk::Height || solidAt(x, y, z)) return true;
                    }
                }
            }
            return false;
        };
        if (updateSharedDrops) {
            updateSharedDrops({bodyPosition.x, bodyPosition.y, bodyPosition.z},
                              deltaTime, droppedItemCollides);
        }
        {
            // Mobs get the world and the player through one context.
            nether::EntityContext entityContext;
            const nether::Vec3 playerFeet = player.position();
            entityContext.playerPosition = playerFeet;
            entityContext.playerEye = {playerFeet.x,
                                       playerFeet.y + nether::Player::EyeHeight,
                                       playerFeet.z};
            entityContext.playerWearsGold = sharedPlayerWearsGold
                ? sharedPlayerWearsGold() : false;
            entityContext.solidAt = solidAt;
            entityContext.liquidAt = [&](int x, int y, int z) {
                return nether::isLiquid(blockAt(chunks, x, y, z));
            };
            entityContext.damagePlayer = [&](float amount, nether::Vec3 impulse) {
                if (damageSharedPlayer) {
                    damageSharedPlayer(amount, ::Vec3{impulse.x, impulse.y, impulse.z});
                }
            };
            // --- explosion blocks begin ---------------------------------------------
            // A blast breaks the blocks around it and says where fire can burn.
            entityContext.explodeBlocks = [&](nether::Vec3 at, float radius) {
                std::vector<nether::Vec3> fires;
                struct BrokenBlock {
                    int x;
                    int y;
                    int z;
                };
                std::vector<BrokenBlock> broken;
                std::unordered_set<ChunkPosition, ChunkPositionHash> touched;

                const auto random01 = [&]() {
                    mobSpawnRandom = mobSpawnRandom * 1664525u + 1013904223u;
                    return static_cast<float>(mobSpawnRandom >> 8) / 16777216.0f;
                };
                // Removes one block and remembers which meshes need a rebuild.
                const auto removeBlock = [&](int blockX, int blockY, int blockZ) {
                    const int chunkX = floorDivide(blockX, nether::Chunk::Size);
                    const int chunkZ = floorDivide(blockZ, nether::Chunk::Size);
                    const auto chunkIt = chunks.find({chunkX, chunkZ});
                    if (chunkIt == chunks.end()) return false;
                    const int localX = blockX - chunkX * nether::Chunk::Size;
                    const int localZ = blockZ - chunkZ * nether::Chunk::Size;
                    if (!chunkIt->second.data->set(localX, blockY, localZ, nether::Block::Air)) {
                        return false;
                    }
                    lavaFlow.notify(blockX, blockY, blockZ);   // NETHER_LAVA_FLOW
                    chunkIt->second.edited = true;
                    touched.insert({chunkX, chunkZ});
                    if (localX == 0) touched.insert({chunkX - 1, chunkZ});
                    if (localX == nether::Chunk::Size - 1) touched.insert({chunkX + 1, chunkZ});
                    if (localZ == 0) touched.insert({chunkX, chunkZ - 1});
                    if (localZ == nether::Chunk::Size - 1) touched.insert({chunkX, chunkZ + 1});
                    return true;
                };

                int soundsPlayed = 0;
                const int minX = static_cast<int>(std::floor(at.x - radius));
                const int maxX = static_cast<int>(std::floor(at.x + radius));
                const int minY = std::max(0, static_cast<int>(std::floor(at.y - radius)));
                const int maxY = std::min(nether::Chunk::Height - 1,
                                          static_cast<int>(std::floor(at.y + radius)));
                const int minZ = static_cast<int>(std::floor(at.z - radius));
                const int maxZ = static_cast<int>(std::floor(at.z + radius));
                for (int x = minX; x <= maxX; ++x) {
                    for (int y = minY; y <= maxY; ++y) {
                        for (int z = minZ; z <= maxZ; ++z) {
                            const float dx = static_cast<float>(x) + 0.5f - at.x;
                            const float dy = static_cast<float>(y) + 0.5f - at.y;
                            const float dz = static_cast<float>(z) + 0.5f - at.z;
                            const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                            if (distance > radius) continue;

                            const nether::Block block = blockAt(chunks, x, y, z);
                            if (block == nether::Block::Air || block == nether::Block::Bedrock
                                || block == nether::Block::AncientDebris
                                || nether::isLiquid(block)) {
                                continue;
                            }
                            // Sure at the centre, rarer towards the edge; hard rock resists.
                            float chance = 1.0f - (distance / radius) * (distance / radius) * 0.85f;
                            if (block == nether::Block::Basalt || block == nether::Block::Blackstone) {
                                chance *= 0.5f;
                            }
                            if (random01() >= chance) continue;
                            if (removeBlock(x, y, z)) {
                                broken.push_back({x, y, z});
                                if (soundsPlayed < 2) {
                                    blockSounds.playBreak(block);
                                    ++soundsPlayed;
                                }
                            }
                        }
                    }
                }

                // Plants that stood on a broken block fall with it.
                for (const BrokenBlock& spot : broken) {
                    for (int plantY = spot.y + 1;
                         plantY < nether::Chunk::Height
                         && nether::isPlant(blockAt(chunks, spot.x, plantY, spot.z));
                         ++plantY) {
                        removeBlock(spot.x, plantY, spot.z);
                    }
                }

                // About a third of the broken spots with ground below catch fire.
                for (const BrokenBlock& spot : broken) {
                    if (fires.size() >= 10) break;
                    if (random01() > 0.35f) continue;
                    const nether::Block below = blockAt(chunks, spot.x, spot.y - 1, spot.z);
                    const nether::Block here = blockAt(chunks, spot.x, spot.y, spot.z);
                    if (!nether::isSolidBlock(below) || nether::isLiquid(below)) continue;
                    if (nether::isSolidBlock(here) || nether::isLiquid(here)) continue;
                    fires.push_back({static_cast<float>(spot.x) + 0.5f,
                                     static_cast<float>(spot.y),
                                     static_cast<float>(spot.z) + 0.5f});
                }

                for (const ChunkPosition& position : touched) {
                    if (chunks.find(position) != chunks.end()) queueMesh(position);
                }
                return fires;
            };
            // --- explosion blocks end -----------------------------------------------

            entities.update(deltaTime, entityContext);
            nether::alertZombifiedPiglins(entities); // ZOMBIFIED_PIGLIN

            // Play what the mobs queued: hurt, death, steps, grunts...
            for (std::size_t i = 0; i < entities.size(); ++i) {
                auto* mob = entities.at(i);
                if (mob == nullptr) continue;
                for (const nether::MobSound sound : mob->takeSounds()) {
                    blockSounds.playMob(mob->type(), sound, mob->position(),
                                        entityContext.playerEye, application.yaw);
                }
            }
        }
        {
            // A footstep sound every couple of blocks walked on solid ground.
            const nether::Vec3 stepFeet = player.position();
            const float movedX = stepFeet.x - previousFeet.x;
            const float movedZ = stepFeet.z - previousFeet.z;
            const float moved = std::sqrt(movedX * movedX + movedZ * movedZ);
            previousFeet = stepFeet;
            if (player.grounded() && deltaTime > 0.0f && moved / deltaTime > 0.15f
                && moved < 2.0f) {
                footstepDistance += moved;
                const float stepDistance = input.sprint ? 2.15f : 1.65f;
                if (footstepDistance >= stepDistance) {
                    footstepDistance = std::fmod(footstepDistance, stepDistance);
                    blockSounds.playFootstep(blockAt(
                        chunks, static_cast<int>(std::floor(stepFeet.x)),
                        static_cast<int>(std::floor(stepFeet.y - 0.04f)),
                        static_cast<int>(std::floor(stepFeet.z))));
                }
            } else {
                footstepDistance = 0.0f;
            }
        }

        const nether::Vec3 feet = player.position();
        const float yawRadians = application.yaw * Pi / 180.0f;
        const float pitchRadians = application.pitch * Pi / 180.0f;
        const nether::Vec3 viewDirection{
            std::cos(yawRadians) * std::cos(pitchRadians),
            std::sin(pitchRadians),
            std::sin(yawRadians) * std::cos(pitchRadians)
        };
        nether::Vec3 eye{feet.x, feet.y + nether::Player::EyeHeight, feet.z};
        BlockTarget aimedBlock{};
        const bool hasAimedBlock =
            raycastBlock(chunks, eye, viewDirection, 6.0f, aimedBlock);
        const bool breakButtonDown = !inventoryOpen &&
            glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_LEFT) == GLFW_PRESS;
        if (!inventoryOpen && breakButtonDown && !previousAttackButton
            && meleeCooldown <= 0.0f) {
            // A click hits the nearest mob in reach, if no block is in the way.
            nether::NetherEntity* target = nullptr;
            float targetDistance = 3.4f;
            for (std::size_t i = 0; i < entities.size(); ++i) {
                auto* candidate = entities.at(i);
                if (candidate == nullptr || !candidate->isAlive() || !candidate->canBeHit()) continue;
                const nether::Vec3 base = candidate->position();
                const float half = candidate->width() * 0.5f;
                const float boxMin[3] = {base.x - half, base.y, base.z - half};
                const float boxMax[3] = {base.x + half, base.y + candidate->height(), base.z + half};
                const float origin[3] = {eye.x, eye.y, eye.z};
                const float direction[3] = {viewDirection.x, viewDirection.y, viewDirection.z};
                float tNear = 0.0f;
                float tFar = targetDistance;
                bool hit = true;
                for (int axis = 0; axis < 3 && hit; ++axis) {
                    if (std::abs(direction[axis]) < 1.0e-6f) {
                        hit = origin[axis] >= boxMin[axis] && origin[axis] <= boxMax[axis];
                        continue;
                    }
                    float t0 = (boxMin[axis] - origin[axis]) / direction[axis];
                    float t1 = (boxMax[axis] - origin[axis]) / direction[axis];
                    if (t0 > t1) std::swap(t0, t1);
                    tNear = std::max(tNear, t0);
                    tFar = std::min(tFar, t1);
                    hit = tNear <= tFar;
                }
                if (!hit) continue;
                const nether::Vec3 hitPoint{eye.x + viewDirection.x * tNear,
                                            eye.y + viewDirection.y * tNear,
                                            eye.z + viewDirection.z * tNear};
                if (!nether::ai::canSee(solidAt, eye, hitPoint)) continue;
                target = candidate;
                targetDistance = tNear;
            }
            if (target != nullptr) {
                const SharedWeaponStats weapon = getSharedWeaponStats
                    ? getSharedWeaponStats() : SharedWeaponStats{};
                const nether::Vec3 velocity = player.velocity();
                const bool criticalHit = !player.grounded() && velocity.y < -0.5f
                    && !inLiquid && !input.sprint;
                const float horizontal = std::sqrt(viewDirection.x * viewDirection.x
                                                   + viewDirection.z * viewDirection.z);
                nether::Vec3 knockback{0.0f, 0.0f, 0.0f};
                if (horizontal > 0.001f) {
                    knockback = {viewDirection.x / horizontal * weapon.knockback,
                                 viewDirection.y * weapon.knockback,
                                 viewDirection.z / horizontal * weapon.knockback};
                }
                const float damage = weapon.damage * (criticalHit ? 1.5f : 1.0f);
                if (target->hurt(damage, knockback)) {
                    target->markHitByPlayer();   // REDSTONE_NETHER_MOBS
                    meleeCooldown = std::max(0.05f, weapon.cooldown);
                    if (damageSharedWeapon) damageSharedWeapon();
                    if (weapon.sword && player.grounded() && !criticalHit
                        && !input.sprint && !inLiquid) {
                        for (std::size_t i = 0; i < entities.size(); ++i) {
                            auto* nearby = entities.at(i);
                            if (nearby == nullptr || nearby == target || !nearby->isAlive()
                                || !nearby->canBeHit()) continue;
                            const nether::Vec3 otherPosition = nearby->position();
                            const float dx = otherPosition.x - feet.x;
                            const float dy = otherPosition.y - feet.y;
                            const float dz = otherPosition.z - feet.z;
                            if (dx * dx + dy * dy + dz * dz >= 9.0f
                                || std::abs(dy) > 1.0f) continue;
                            const float length = std::sqrt(dx * dx + dz * dz);
                            const float push = length > 0.001f ? 2.0f / length : 0.0f;
                            if (nearby->hurt(1.0f, {dx * push, 0.5f, dz * push}))
                                nearby->markHitByPlayer();   // REDSTONE_NETHER_MOBS
                        }
                    }
                }
            }
        }
        previousAttackButton = breakButtonDown;

        // --- zombified piglin spawner begin -------------------------------------
        {
            // Small groups keep appearing around the player, outside the Warped Forest.
            static float timer = 5.0f;
            timer -= deltaTime;
            if (timer <= 0.0f) {
                timer = 6.0f;
                int near = 0;
                for (std::size_t i = 0; i < entities.size(); ++i) {
                    auto* mob = entities.at(i);
                    if (mob == nullptr || !mob->isAlive()
                        || mob->type() != nether::EntityType::ZombifiedPiglin) continue;
                    const float dx = mob->position().x - feet.x;
                    const float dz = mob->position().z - feet.z;
                    if (dx * dx + dz * dz < 64.0f * 64.0f) ++near;
                }
                const auto random01 = [&]() {
                    mobSpawnRandom = mobSpawnRandom * 1664525u + 1013904223u;
                    return static_cast<float>(mobSpawnRandom >> 8) / 16777216.0f;
                };
                for (int attempt = 0; attempt < 24 && near < 6; ++attempt) {
                    const float angle = random01() * 6.2831853f;
                    const float radius = 24.0f + random01() * 24.0f;
                    const int x = static_cast<int>(std::floor(feet.x + std::cos(angle) * radius));
                    const int z = static_cast<int>(std::floor(feet.z + std::sin(angle) * radius));
                    if (nether::World::biomeAt(x, z, Seed) == nether::Biome::WarpedForest) continue;
                    const int floorY = nether::World::floorHeightAt(x, z, Seed);
                    if (floorY <= nether::World::LavaSeaLevel) continue;
                    for (int y = floorY + 3; y >= std::max(1, floorY - 3); --y) {
                        if (!nether::isSolidBlock(blockAt(chunks, x, y - 1, z))
                            || nether::isSolidBlock(blockAt(chunks, x, y, z))
                            || nether::isSolidBlock(blockAt(chunks, x, y + 1, z))
                            || nether::isLiquid(blockAt(chunks, x, y, z))) continue;
                        auto mob = entityRegistry.create(
                            nether::EntityType::ZombifiedPiglin,
                            nether::Vec3{static_cast<float>(x) + 0.5f,
                                         static_cast<float>(y) + 0.02f,
                                         static_cast<float>(z) + 0.5f});
                        if (mob) {
                            entities.add(std::move(mob));
                            ++near;
                        }
                        break;
                    }
                }
            }
        }
        // --- zombified piglin spawner end ---------------------------------------

        // --- magma cube spawner begin -------------------------------------------
        {
            // Magma Cubes live in the Wastes and the Basalt Deltas.
            static float timer = 8.0f;
            timer -= deltaTime;
            if (timer <= 0.0f) {
                timer = 10.0f;
                int near = 0;
                for (std::size_t i = 0; i < entities.size(); ++i) {
                    auto* mob = entities.at(i);
                    if (mob == nullptr || !mob->isAlive()
                        || mob->type() != nether::EntityType::MagmaCube) continue;
                    const float dx = mob->position().x - feet.x;
                    const float dz = mob->position().z - feet.z;
                    if (dx * dx + dz * dz < 64.0f * 64.0f) ++near;
                }
                const auto random01 = [&]() {
                    mobSpawnRandom = mobSpawnRandom * 1664525u + 1013904223u;
                    return static_cast<float>(mobSpawnRandom >> 8) / 16777216.0f;
                };
                for (int attempt = 0; attempt < 24 && near < 4; ++attempt) {
                    const float angle = random01() * 6.2831853f;
                    const float radius = 20.0f + random01() * 24.0f;
                    const int x = static_cast<int>(std::floor(feet.x + std::cos(angle) * radius));
                    const int z = static_cast<int>(std::floor(feet.z + std::sin(angle) * radius));
                    const nether::Biome biome = nether::World::biomeAt(x, z, Seed);
                    if (biome != nether::Biome::NetherWastes
                        && biome != nether::Biome::BasaltDeltas) continue;
                    const int floorY = nether::World::floorHeightAt(x, z, Seed);
                    if (floorY <= nether::World::LavaSeaLevel) continue;
                    for (int y = floorY + 3; y >= std::max(1, floorY - 3); --y) {
                        if (!nether::isSolidBlock(blockAt(chunks, x, y - 1, z))) continue;
                        bool fits = true; // room for the biggest cube (2.1 blocks)
                        for (int dx = -1; dx <= 1; ++dx)
                            for (int dz = -1; dz <= 1; ++dz)
                                for (int dy = 0; dy <= 2; ++dy)
                                    fits = fits
                                        && !nether::isSolidBlock(blockAt(chunks, x + dx, y + dy, z + dz));
                        if (!fits) continue;
                        auto mob = entityRegistry.create(
                            nether::EntityType::MagmaCube,
                            nether::Vec3{static_cast<float>(x) + 0.5f,
                                         static_cast<float>(y) + 0.02f,
                                         static_cast<float>(z) + 0.5f});
                        if (mob) {
                            entities.add(std::move(mob));
                            ++near;
                        }
                        break;
                    }
                }
            }
        }
        // --- magma cube spawner end ---------------------------------------------

        if (link != nullptr && link->takeHeldGold && link->takeThrownGold && link->giveBarter) {
            // --- PIGLIN_BARTER -----------------------------------------------------
            static bool previousBarterButton = false;
            const bool barterButton = !inventoryOpen
                && glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS;
            const bool clicked = barterButton && !previousBarterButton;
            previousBarterButton = barterButton;
            nether::NetherPiglin* aimed = nullptr;
            float aimedDistance = 3.4f;
            for (std::size_t i = 0; i < entities.size(); ++i) {
                auto* mob = entities.at(i);
                if (mob == nullptr || !mob->isAlive()
                    || mob->type() != nether::EntityType::Piglin) continue;
                auto* piglin = static_cast<nether::NetherPiglin*>(mob);
                const nether::Vec3 at = piglin->position();
                if (piglin->takeBarterReward()) {
                    const float dx = feet.x - at.x;
                    const float dz = feet.z - at.z;
                    const float length = std::max(0.001f, std::sqrt(dx * dx + dz * dz));
                    link->giveBarter(::Vec3{at.x, at.y + 1.3f, at.z},
                                     ::Vec3{dx / length, 0.0f, dz / length});
                }
                if (!piglin->wantsBarter()) continue;
                if (link->takeThrownGold(::Vec3{at.x, at.y, at.z})) {
                    piglin->startAdmiring();
                    continue;
                }
                // The nearest Piglin under the crosshair: walk the view ray to its body.
                for (float t = 0.0f; t < aimedDistance; t += 0.05f) {
                    const float x = eye.x + viewDirection.x * t;
                    const float y = eye.y + viewDirection.y * t;
                    const float z = eye.z + viewDirection.z * t;
                    if (std::abs(x - at.x) <= piglin->width() * 0.5f
                        && std::abs(z - at.z) <= piglin->width() * 0.5f
                        && y >= at.y && y <= at.y + piglin->height()) {
                        aimed = piglin;
                        aimedDistance = t;
                        break;
                    }
                }
            }
            if (clicked && aimed != nullptr && link->takeHeldGold()) aimed->startAdmiring();
        }

        // --- crimson hoglin spawner begin ---------------------------------------
        {
            // Hoglins live in the Crimson Forest: while you explore, a few appear
            // there around you. Mobs left far behind are removed.
            constexpr float SpawnInterval = 3.0f;
            constexpr int MaxHoglinsNear = 4;
            constexpr float NearDistance = 64.0f;
            constexpr float DespawnDistance = 110.0f;
            mobSpawnTimer -= deltaTime;
            if (mobSpawnTimer <= 0.0f) {
                mobSpawnTimer = SpawnInterval;

                int hoglinsNear = 0;
                for (std::size_t i = 0; i < entities.size(); ++i) {
                    auto* mob = entities.at(i);
                    if (mob == nullptr || !mob->isAlive()) continue;
                    const float dx = mob->position().x - feet.x;
                    const float dz = mob->position().z - feet.z;
                    const float distance = std::sqrt(dx * dx + dz * dz);
                    if (distance > DespawnDistance) {
                        mob->kill();
                    } else if (mob->type() == nether::EntityType::Hoglin && distance < NearDistance) {
                        ++hoglinsNear;
                    }
                }

                const auto random01 = [&]() {
                    mobSpawnRandom = mobSpawnRandom * 1664525u + 1013904223u;
                    return static_cast<float>(mobSpawnRandom >> 8) / 16777216.0f;
                };

                if (hoglinsNear < MaxHoglinsNear) {
                    for (int attempt = 0; attempt < 24; ++attempt) {
                        const float angle = random01() * 6.2831853f;
                        const float radius = 24.0f + random01() * 24.0f;
                        const int blockX = static_cast<int>(std::floor(feet.x + std::cos(angle) * radius));
                        const int blockZ = static_cast<int>(std::floor(feet.z + std::sin(angle) * radius));
                        if (nether::World::biomeAt(blockX, blockZ, Seed) != nether::Biome::CrimsonForest) continue;
                        const int floorY = nether::World::floorHeightAt(blockX, blockZ, Seed);
                        if (floorY <= nether::World::LavaSeaLevel) continue;

                        // Room for a 1.4 block wide body: ground below, clear 3x3 around.
                        int feetY = -1;
                        for (int y = floorY + 3; y >= std::max(1, floorY - 3) && feetY < 0; --y) {
                            bool fits = nether::isSolidBlock(blockAt(chunks, blockX, y - 1, blockZ));
                            for (int dx = -1; dx <= 1 && fits; ++dx) {
                                for (int dz = -1; dz <= 1 && fits; ++dz) {
                                    if (nether::isSolidBlock(blockAt(chunks, blockX + dx, y, blockZ + dz))
                                        || nether::isSolidBlock(blockAt(chunks, blockX + dx, y + 1, blockZ + dz))
                                        || nether::isLiquid(blockAt(chunks, blockX + dx, y, blockZ + dz))) {
                                        fits = false;
                                    }
                                }
                            }
                            if (fits) feetY = y;
                        }
                        if (feetY < 0) continue;

                        auto mob = entityRegistry.create(
                            nether::EntityType::Hoglin,
                            nether::Vec3{static_cast<float>(blockX) + 0.5f,
                                         static_cast<float>(feetY) + 0.02f,
                                         static_cast<float>(blockZ) + 0.5f});
                        if (mob) {
                            entities.add(std::move(mob));
                            std::cout << "[Nether] a Hoglin appeared in the Crimson Forest\n";
                        }
                        break;
                    }
                }
            }
        }
        // --- crimson hoglin spawner end -----------------------------------------

        // --- ghast spawner begin ------------------------------------------------
        {
            // Ghasts float in the open caves of the Wastes, the Soul Sand Valley and
            // the Basalt Deltas (not in the Crimson or Warped forests).
            constexpr float GhastInterval = 8.0f;
            constexpr int MaxGhastsNear = 2;
            constexpr float GhastNearDistance = 120.0f;
            ghastSpawnTimer -= deltaTime;
            if (ghastSpawnTimer <= 0.0f) {
                ghastSpawnTimer = GhastInterval;

                int ghastsNear = 0;
                for (std::size_t i = 0; i < entities.size(); ++i) {
                    auto* mob = entities.at(i);
                    if (mob == nullptr || !mob->isAlive()
                        || mob->type() != nether::EntityType::Ghast) continue;
                    const float dx = mob->position().x - feet.x;
                    const float dz = mob->position().z - feet.z;
                    if (std::sqrt(dx * dx + dz * dz) < GhastNearDistance) ++ghastsNear;
                }

                if (ghastsNear < MaxGhastsNear) {
                    const auto random01 = [&]() {
                        mobSpawnRandom = mobSpawnRandom * 1664525u + 1013904223u;
                        return static_cast<float>(mobSpawnRandom >> 8) / 16777216.0f;
                    };
                    for (int attempt = 0; attempt < 20; ++attempt) {
                        const float angle = random01() * 6.2831853f;
                        const float radius = 36.0f + random01() * 28.0f;
                        const int blockX = static_cast<int>(std::floor(feet.x + std::cos(angle) * radius));
                        const int blockZ = static_cast<int>(std::floor(feet.z + std::sin(angle) * radius));
                        const nether::Biome biome = nether::World::biomeAt(blockX, blockZ, Seed);
                        if (biome == nether::Biome::CrimsonForest || biome == nether::Biome::WarpedForest) continue;
                        const int blockY = nether::World::LavaSeaLevel + 8
                            + static_cast<int>(random01() * 40.0f);

                        // A free 5x5x5 space (unloaded chunks count as solid).
                        bool roomFree = true;
                        for (int dx = -2; dx <= 2 && roomFree; ++dx) {
                            for (int dz = -2; dz <= 2 && roomFree; ++dz) {
                                for (int dy = 0; dy <= 4 && roomFree; ++dy) {
                                    if (solidAt(blockX + dx, blockY + dy, blockZ + dz)
                                        || nether::isLiquid(blockAt(chunks, blockX + dx, blockY + dy, blockZ + dz))) {
                                        roomFree = false;
                                    }
                                }
                            }
                        }
                        if (!roomFree) continue;

                        auto ghast = entityRegistry.create(
                            nether::EntityType::Ghast,
                            nether::Vec3{static_cast<float>(blockX) + 0.5f,
                                         static_cast<float>(blockY),
                                         static_cast<float>(blockZ) + 0.5f});
                        if (ghast) {
                            entities.add(std::move(ghast));
                            std::cout << "[Nether] a Ghast appeared\n";
                        }
                        break;
                    }
                }
            }
        }
        // --- ghast spawner end --------------------------------------------------

        // --- blaze spawner begin ------------------------------------------------
        {
            // Blaze spawner blocks (in the towers of the Nether Fortress) release blazes
            // while the player is close. All the numbers are here.
            struct BlazeSpawnerSettings {
                int activationRange = 16;    // blocks: a spawner works while you are this close
                float firstDelay = 1.5f;     // seconds after it wakes up
                float minDelay = 8.0f;       // seconds between two releases
                float maxDelay = 20.0f;
                int minCount = 1;            // blazes per release
                int maxCount = 3;
                int spawnRadius = 3;         // blocks around the spawner, horizontally
                int maxNearSpawner = 6;      // blazes within 10 blocks of one spawner
                int maxInWorld = 12;         // blazes alive anywhere, all spawners together
            };
            constexpr BlazeSpawnerSettings settings{};

            const auto random01 = [&]() {
                mobSpawnRandom = mobSpawnRandom * 1664525u + 1013904223u;
                return static_cast<float>(mobSpawnRandom >> 8) / 16777216.0f;
            };
            const auto isEntity = [](nether::NetherEntity* mob, nether::EntityType type) {
                return mob != nullptr && mob->isAlive() && mob->type() == type;
            };

            // The spawners near the player are looked for once a second; each one keeps its
            // own timer. A little blaze spins inside the cage of every spawner in range.
            blazeScanTimer -= deltaTime;
            if (blazeScanTimer <= 0.0f) {
                blazeScanTimer = 1.0f;
                std::vector<BlazeSpawnerState> found;
                if (blazeSpawnersEnabled) {
                    const int range = settings.activationRange;
                    const int centerX = static_cast<int>(std::floor(feet.x));
                    const int centerY = static_cast<int>(std::floor(feet.y));
                    const int centerZ = static_cast<int>(std::floor(feet.z));
                    for (int x = centerX - range; x <= centerX + range; ++x) {
                        for (int z = centerZ - range; z <= centerZ + range; ++z) {
                            for (int y = std::max(1, centerY - range);
                                 y <= std::min(nether::Chunk::Height - 2, centerY + range); ++y) {
                                if (blockAt(chunks, x, y, z) != nether::Block::BlazeSpawner) continue;
                                const float dx = static_cast<float>(x) + 0.5f - feet.x;
                                const float dy = static_cast<float>(y) + 0.5f - feet.y;
                                const float dz = static_cast<float>(z) + 0.5f - feet.z;
                                if (dx * dx + dy * dy + dz * dz > static_cast<float>(range * range)) continue;
                                float timer = settings.firstDelay;   // a spawner that has just woken up
                                for (const BlazeSpawnerState& known : blazeSpawners) {
                                    if (known.x == x && known.y == y && known.z == z) timer = known.timer;
                                }
                                found.push_back({x, y, z, timer});
                            }
                        }
                    }
                }
                blazeSpawners.swap(found);

                // The little blazes: one per spawner in range, none without a spawner.
                const auto sitsIn = [](const nether::NetherEntity* mob, const BlazeSpawnerState& spawner) {
                    return std::abs(mob->position().x - (static_cast<float>(spawner.x) + 0.5f)) < 0.6f
                        && std::abs(mob->position().z - (static_cast<float>(spawner.z) + 0.5f)) < 0.6f
                        && std::abs(mob->position().y - (static_cast<float>(spawner.y) + 0.05f)) < 0.6f;
                };
                for (std::size_t i = 0; i < entities.size(); ++i) {
                    auto* mob = entities.at(i);
                    if (!isEntity(mob, nether::EntityType::SpawnerBlaze)) continue;
                    bool stillThere = false;
                    for (const BlazeSpawnerState& spawner : blazeSpawners) {
                        stillThere = stillThere || sitsIn(mob, spawner);
                    }
                    if (!stillThere) mob->kill();
                }
                for (const BlazeSpawnerState& spawner : blazeSpawners) {
                    bool hasCageBlaze = false;
                    for (std::size_t i = 0; i < entities.size() && !hasCageBlaze; ++i) {
                        auto* mob = entities.at(i);
                        hasCageBlaze = isEntity(mob, nether::EntityType::SpawnerBlaze) && sitsIn(mob, spawner);
                    }
                    if (hasCageBlaze) continue;
                    auto cageBlaze = entityRegistry.create(
                        nether::EntityType::SpawnerBlaze,
                        nether::Vec3{static_cast<float>(spawner.x) + 0.5f,
                                     static_cast<float>(spawner.y) + 0.05f,
                                     static_cast<float>(spawner.z) + 0.5f});
                    if (cageBlaze) entities.add(std::move(cageBlaze));
                }
            }

            if (blazeSpawnersEnabled) {
                for (BlazeSpawnerState& spawner : blazeSpawners) {
                    spawner.timer -= deltaTime;
                    if (spawner.timer > 0.0f) continue;
                    spawner.timer = settings.minDelay + random01() * (settings.maxDelay - settings.minDelay);

                    int blazesNear = 0;
                    int blazesInWorld = 0;
                    for (std::size_t i = 0; i < entities.size(); ++i) {
                        auto* mob = entities.at(i);
                        if (!isEntity(mob, nether::EntityType::Blaze)) continue;
                        ++blazesInWorld;
                        const float dx = mob->position().x - (static_cast<float>(spawner.x) + 0.5f);
                        const float dy = mob->position().y - static_cast<float>(spawner.y);
                        const float dz = mob->position().z - (static_cast<float>(spawner.z) + 0.5f);
                        if (std::abs(dx) < 10.0f && std::abs(dz) < 10.0f && std::abs(dy) < 6.0f) ++blazesNear;
                    }
                    const int room = std::min(settings.maxNearSpawner - blazesNear,
                                              settings.maxInWorld - blazesInWorld);
                    if (room <= 0) continue;
                    const int wanted = std::min(
                        settings.minCount + static_cast<int>(
                            random01() * static_cast<float>(settings.maxCount - settings.minCount + 1)),
                        room);
                    const int side = 2 * settings.spawnRadius + 1;
                    int released = 0;
                    for (int attempt = 0; attempt < 24 && released < wanted; ++attempt) {
                        const int x = spawner.x - settings.spawnRadius
                            + static_cast<int>(random01() * static_cast<float>(side));
                        const int z = spawner.z - settings.spawnRadius
                            + static_cast<int>(random01() * static_cast<float>(side));
                        const int y = spawner.y - 1 + static_cast<int>(random01() * 4.0f);
                        if (solidAt(x, y, z) || solidAt(x, y + 1, z)
                            || nether::isLiquid(blockAt(chunks, x, y, z))
                            || nether::isLiquid(blockAt(chunks, x, y + 1, z))) continue;
                        auto blaze = entityRegistry.create(
                            nether::EntityType::Blaze,
                            nether::Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.05f,
                                         static_cast<float>(z) + 0.5f});
                        if (blaze) {
                            entities.add(std::move(blaze));
                            ++released;
                        }
                    }
                    if (released > 0) {
                        std::cout << "[Nether] a blaze spawner released " << released << " blaze(s) ("
                                  << blazesInWorld + released << " in the world)\n";
                    }
                }
            }
        }
        // --- blaze spawner end --------------------------------------------------

        // --- wither skeleton spawner begin --------------------------------------
        {
            // Wither Skeletons live in Nether Fortresses: while you are near one, a few
            // appear on the brick floors around you (never in the open, never close).
            constexpr float SpawnInterval = 4.0f;
            constexpr int MaxNearby = 6;
            constexpr float NearDistance = 64.0f;
            witherSkeletonTimer -= deltaTime;
            if (witherSkeletonTimer <= 0.0f) {
                witherSkeletonTimer = SpawnInterval;

                int skeletonsNearby = 0;
                for (std::size_t i = 0; i < entities.size(); ++i) {
                    auto* mob = entities.at(i);
                    if (mob == nullptr || !mob->isAlive()
                        || mob->type() != nether::EntityType::WitherSkeleton) continue;
                    const float dx = mob->position().x - feet.x;
                    const float dz = mob->position().z - feet.z;
                    if (std::sqrt(dx * dx + dz * dz) < NearDistance) ++skeletonsNearby;
                }

                const auto random01 = [&]() {
                    mobSpawnRandom = mobSpawnRandom * 1664525u + 1013904223u;
                    return static_cast<float>(mobSpawnRandom >> 8) / 16777216.0f;
                };

                if (skeletonsNearby < MaxNearby) {
                    for (int attempt = 0; attempt < 24; ++attempt) {
                        const float angle = random01() * 6.2831853f;
                        const float radius = 12.0f + random01() * 28.0f;
                        const int blockX = static_cast<int>(std::floor(feet.x + std::cos(angle) * radius));
                        const int blockZ = static_cast<int>(std::floor(feet.z + std::sin(angle) * radius));

                        // The lowest brick floor in this column with 3 blocks of room above it.
                        int feetY = -1;
                        for (int y = 2; y < nether::Chunk::Height - 4 && feetY < 0; ++y) {
                            if (blockAt(chunks, blockX, y - 1, blockZ) != nether::Block::NetherBricks) continue;
                            bool room = true;
                            for (int up = 0; up < 3 && room; ++up) {
                                const nether::Block above = blockAt(chunks, blockX, y + up, blockZ);
                                room = !nether::isSolidBlock(above) && !nether::isLiquid(above);
                            }
                            if (room) feetY = y;
                        }
                        if (feetY < 0) continue;

                        auto mob = entityRegistry.create(
                            nether::EntityType::WitherSkeleton,
                            nether::Vec3{static_cast<float>(blockX) + 0.5f,
                                         static_cast<float>(feetY) + 0.02f,
                                         static_cast<float>(blockZ) + 0.5f});
                        if (mob) {
                            entities.add(std::move(mob));
                            std::cout << "[Nether] a Wither Skeleton appeared in the fortress\n";
                        }
                        break;
                    }
                }
            }
        }
        // --- wither skeleton spawner end ----------------------------------------

        // --- spawn keys begin -------------------------------------------------
        // N: Piglin, M: Hoglin, K: remove all mobs. They appear in front of you.
        {
            const auto spawnInFront = [&](nether::EntityType type, float mobWidth,
                                          float distance) {
                const float flat = std::sqrt(viewDirection.x * viewDirection.x
                                             + viewDirection.z * viewDirection.z);
                if (flat < 0.001f) return;
                const float forwardX = viewDirection.x / flat;
                const float forwardZ = viewDirection.z / flat;
                const float rightX = -forwardZ;
                const float rightZ = forwardX;
                const int ring = mobWidth > 1.0f ? 1 : 0;
                const int baseY = static_cast<int>(std::floor(feet.y));
                const float sideOffsets[3] = {0.0f, 2.0f, -2.0f};

                // Try the wanted distance first, then further away and to the sides.
                for (int extra = 0; extra <= 6; ++extra) {
                    for (const float side : sideOffsets) {
                        const float along = distance + static_cast<float>(extra);
                        const int blockX = static_cast<int>(
                            std::floor(feet.x + forwardX * along + rightX * side));
                        const int blockZ = static_cast<int>(
                            std::floor(feet.z + forwardZ * along + rightZ * side));
                        // Standing room at about the player's own height, nearest first.
                        for (const int dy : {0, -1, 1, -2, 2}) {
                            const int y = baseY + dy;
                            bool fits = nether::isSolidBlock(blockAt(chunks, blockX, y - 1, blockZ));
                            for (int dx = -ring; dx <= ring && fits; ++dx) {
                                for (int dz = -ring; dz <= ring && fits; ++dz) {
                                    if (nether::isSolidBlock(blockAt(chunks, blockX + dx, y, blockZ + dz))
                                        || nether::isSolidBlock(blockAt(chunks, blockX + dx, y + 1, blockZ + dz))
                                        || nether::isLiquid(blockAt(chunks, blockX + dx, y, blockZ + dz))) {
                                        fits = false;
                                    }
                                }
                            }
                            if (!fits) continue;
                            auto mob = entityRegistry.create(
                                type,
                                nether::Vec3{static_cast<float>(blockX) + 0.5f,
                                             static_cast<float>(y) + 0.02f,
                                             static_cast<float>(blockZ) + 0.5f});
                            if (mob) {
                                entities.add(std::move(mob));
                                std::cout << "[Nether] mob spawned in front of you ("
                                          << entities.size() << " total)\n";
                            }
                            return;
                        }
                    }
                }
                std::cout << "[Nether] no room to spawn a mob in front of you\n";
            };

            const bool spawnPiglinKey = glfwGetKey(window, GLFW_KEY_N) == GLFW_PRESS;
            const bool spawnHoglinKey = glfwGetKey(window, GLFW_KEY_M) == GLFW_PRESS;
            const bool clearMobsKey = glfwGetKey(window, GLFW_KEY_K) == GLFW_PRESS;
            const bool spawnGhastKey = glfwGetKey(window, GLFW_KEY_G) == GLFW_PRESS;
            const bool spawnBlazeKey = glfwGetKey(window, GLFW_KEY_B) == GLFW_PRESS;
            const bool spawnWitherKey = glfwGetKey(window, GLFW_KEY_H) == GLFW_PRESS;
            const bool toggleSpawnersKey = glfwGetKey(window, GLFW_KEY_V) == GLFW_PRESS;
            const bool forceSpawnKey = glfwGetKey(window, GLFW_KEY_J) == GLFW_PRESS;
            const bool fortressKey = glfwGetKey(window, GLFW_KEY_U) == GLFW_PRESS;
            if (spawnPiglinKey && !previousSpawnPiglinKey) {
                spawnInFront(nether::EntityType::Piglin, 0.6f, 4.0f);
            }
            if (spawnHoglinKey && !previousSpawnHoglinKey) {
                spawnInFront(nether::EntityType::Hoglin, 1.4f, 5.0f);
            }
            if (spawnBlazeKey && !previousSpawnBlazeKey) {
                spawnInFront(nether::EntityType::Blaze, 0.6f, 5.0f);
            }
            if (spawnWitherKey && !previousSpawnWitherKey) {
                spawnInFront(nether::EntityType::WitherSkeleton, 0.7f, 4.0f);
            }
            // V: blaze spawners on/off. J: the spawners in range release blazes now.
            if (toggleSpawnersKey && !previousToggleSpawnersKey) {
                blazeSpawnersEnabled = !blazeSpawnersEnabled;
                blazeScanTimer = 0.0f;   // apply at once
                std::cout << "[Nether] blaze spawners " << (blazeSpawnersEnabled ? "ON" : "OFF")
                          << " (" << blazeSpawners.size() << " in range)\n";
            }
            if (forceSpawnKey && !previousForceSpawnKey) {
                for (BlazeSpawnerState& spawner : blazeSpawners) spawner.timer = 0.0f;
                std::cout << "[Nether] " << blazeSpawners.size()
                          << " blaze spawner(s) in range release blazes now\n";
            }
            if (clearMobsKey && !previousClearMobsKey) {
                entities.clear();
                std::cout << "[Nether] all mobs removed\n";
            }
            if (spawnGhastKey && !previousSpawnGhastKey) {
                // A Ghast needs a free 5x5x5 space: look for one in front of you, higher up.
                bool placed = false;
                const float ghastFlat = std::sqrt(viewDirection.x * viewDirection.x
                                                  + viewDirection.z * viewDirection.z);
                if (ghastFlat >= 0.001f) {
                    const float ghastForwardX = viewDirection.x / ghastFlat;
                    const float ghastForwardZ = viewDirection.z / ghastFlat;
                    for (int lift = 5; lift <= 17 && !placed; lift += 4) {
                        for (int along = 14; along <= 26 && !placed; along += 4) {
                            const int blockX = static_cast<int>(std::floor(feet.x + ghastForwardX * along));
                            const int blockZ = static_cast<int>(std::floor(feet.z + ghastForwardZ * along));
                            const int blockY = static_cast<int>(std::floor(feet.y)) + lift;
                            bool roomFree = true;
                            for (int dx = -2; dx <= 2 && roomFree; ++dx) {
                                for (int dz = -2; dz <= 2 && roomFree; ++dz) {
                                    for (int dy = 0; dy <= 4 && roomFree; ++dy) {
                                        if (solidAt(blockX + dx, blockY + dy, blockZ + dz)
                                            || nether::isLiquid(blockAt(chunks, blockX + dx, blockY + dy, blockZ + dz))) {
                                            roomFree = false;
                                        }
                                    }
                                }
                            }
                            if (!roomFree) continue;
                            auto ghast = entityRegistry.create(
                                nether::EntityType::Ghast,
                                nether::Vec3{static_cast<float>(blockX) + 0.5f,
                                             static_cast<float>(blockY),
                                             static_cast<float>(blockZ) + 0.5f});
                            if (ghast) {
                                entities.add(std::move(ghast));
                                placed = true;
                                std::cout << "[Nether] a Ghast appeared in front of you\n";
                            }
                        }
                    }
                }
                if (!placed) std::cout << "[Nether] no room for a Ghast in front of you\n";
            }
            if (fortressKey && !previousFortressKey) {
                // Onto the middle platform of the fortress near the start.
                const nether::SpawnPoint stand = nether::World::fortressStandPoint(Seed);
                player = nether::Player(nether::Vec3{static_cast<float>(stand.x) + 0.5f,
                                                     static_cast<float>(stand.y) + 0.05f,
                                                     static_cast<float>(stand.z) + 0.5f});
                std::cout << "[Nether] teleported to the fortress\n";
            }
            previousFortressKey = fortressKey;
            previousSpawnGhastKey = spawnGhastKey;
            previousSpawnBlazeKey = spawnBlazeKey;
            previousSpawnWitherKey = spawnWitherKey;
            previousToggleSpawnersKey = toggleSpawnersKey;
            previousForceSpawnKey = forceSpawnKey;
            previousSpawnPiglinKey = spawnPiglinKey;
            previousSpawnHoglinKey = spawnHoglinKey;
            previousClearMobsKey = clearMobsKey;
        }
        // --- spawn keys end ---------------------------------------------------
        if (!breakButtonDown) {
            application.breakProgress = 0.0f;
            application.hasBreakTarget = false;
        } else if (hasAimedBlock
                   && blockAt(chunks, aimedBlock.x, aimedBlock.y, aimedBlock.z)
                       != nether::Block::Bedrock) {
            if (!application.hasBreakTarget || !(application.breakTarget == aimedBlock)) {
                application.breakTarget = aimedBlock;
                application.breakProgress = 0.0f;
                application.hasBreakTarget = true;
            }
            application.breakProgress += deltaTime;
            const float BreakDuration = nether::breakDurationFor(blockAt(
                chunks, aimedBlock.x, aimedBlock.y, aimedBlock.z));
            if (application.breakProgress >= BreakDuration) {
                const int chunkX = floorDivide(aimedBlock.x, nether::Chunk::Size);
                const int chunkZ = floorDivide(aimedBlock.z, nether::Chunk::Size);
                const auto chunkIt = chunks.find({chunkX, chunkZ});
                if (chunkIt != chunks.end()) {
                    const int localX = aimedBlock.x - chunkX * nether::Chunk::Size;
                    const int localZ = aimedBlock.z - chunkZ * nether::Chunk::Size;
                    const nether::Block brokenBlock =
                        chunkIt->second.data->get(localX, aimedBlock.y, localZ);
                    if (chunkIt->second.data->set(localX, aimedBlock.y, localZ,
                                                  nether::Block::Air)) {
                        blockSounds.playBreak(brokenBlock);
                        lavaFlow.notify(aimedBlock.x, aimedBlock.y, aimedBlock.z);   // NETHER_LAVA_FLOW
                        if (spawnSharedDrop) {
                            (void)spawnSharedDrop(
                                static_cast<int>(brokenBlock),
                                {aimedBlock.x + 0.5f, aimedBlock.y + 0.5f,
                                 aimedBlock.z + 0.5f});
                        }
                        // Plants standing on the broken block break with it.
                        for (int plantY = aimedBlock.y + 1;
                             plantY < nether::Chunk::Height
                             && nether::isPlant(chunkIt->second.data->get(
                                    localX, plantY, localZ));
                             ++plantY) {
                            chunkIt->second.data->set(localX, plantY, localZ,
                                                      nether::Block::Air);
                        }
                        // Rebuild only the chunk that changed, and the neighbour on the
                        // other side when the broken block was on a chunk border.
                        chunkIt->second.edited = true;
                        const ChunkPosition affected[5] = {
                            {chunkX, chunkZ}, {chunkX - 1, chunkZ}, {chunkX + 1, chunkZ},
                            {chunkX, chunkZ - 1}, {chunkX, chunkZ + 1}};
                        for (int index = 0; index < 5; ++index) {
                            if (index == 1 && localX != 0) continue;
                            if (index == 2 && localX != nether::Chunk::Size - 1) continue;
                            if (index == 3 && localZ != 0) continue;
                            if (index == 4 && localZ != nether::Chunk::Size - 1) continue;
                            const auto target = chunks.find(affected[index]);
                            if (target == chunks.end()) continue;
                            const auto vertices = buildChunkVertices(
                                chunks, affected[index].x, affected[index].z);
                            if (!uploadChunk(target->second, vertices)) {
                                std::cerr << "Could not update Nether chunk after mining\n";
                                failed = true;
                                break;
                            }
                        }
                    }
                }
                application.breakProgress = 0.0f;
                application.hasBreakTarget = false;
            }
        } else {
            application.breakProgress = 0.0f;
            application.hasBreakTarget = false;
        }
        if (failed) break;

        {   // NETHER_PLACE
            static bool previousPlaceButton = false;
            const bool placeButtonDown = !inventoryOpen
                && glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS;
            if (placeButtonDown && !previousPlaceButton && sharedPlaceBlock && hasAimedBlock
                && sharedPlaceBlock(false) >= 0) {
                // walk the same ray again: the last cell before the targeted block is the one to fill
                BlockTarget placeCell{aimedBlock.x, aimedBlock.y, aimedBlock.z};
                bool haveCell = false;
                for (int stepIndex = 0; stepIndex <= 240; ++stepIndex) {
                    const float distance = static_cast<float>(stepIndex) * 0.025f;
                    const BlockTarget cell{
                        static_cast<int>(std::floor(eye.x + viewDirection.x * distance)),
                        static_cast<int>(std::floor(eye.y + viewDirection.y * distance)),
                        static_cast<int>(std::floor(eye.z + viewDirection.z * distance))};
                    if (cell == aimedBlock) break;
                    placeCell = cell;
                    haveCell = true;
                }
                const int touching = std::abs(placeCell.x - aimedBlock.x)
                    + std::abs(placeCell.y - aimedBlock.y) + std::abs(placeCell.z - aimedBlock.z);
                const nether::Vec3 bodyFeet = player.position();
                const bool overlapsBody =
                    static_cast<float>(placeCell.x) + 1.0f > bodyFeet.x - nether::Player::Width * 0.5f
                    && static_cast<float>(placeCell.x) < bodyFeet.x + nether::Player::Width * 0.5f
                    && static_cast<float>(placeCell.y) + 1.0f > bodyFeet.y
                    && static_cast<float>(placeCell.y) < bodyFeet.y + nether::Player::Height
                    && static_cast<float>(placeCell.z) + 1.0f > bodyFeet.z - nether::Player::Width * 0.5f
                    && static_cast<float>(placeCell.z) < bodyFeet.z + nether::Player::Width * 0.5f;
                if (haveCell && touching == 1 && !overlapsBody
                    && placeCell.y >= 0 && placeCell.y < nether::Chunk::Height) {
                    const nether::Block existing = blockAt(chunks, placeCell.x, placeCell.y, placeCell.z);
                    const int placeChunkX = floorDivide(placeCell.x, nether::Chunk::Size);
                    const int placeChunkZ = floorDivide(placeCell.z, nether::Chunk::Size);
                    const auto placeIt = chunks.find({placeChunkX, placeChunkZ});
                    if ((existing == nether::Block::Air || nether::isPlant(existing))
                        && placeIt != chunks.end()) {
                        const int placed = sharedPlaceBlock(true);   // takes one item from the hotbar
                        const int placeLocalX = placeCell.x - placeChunkX * nether::Chunk::Size;
                        const int placeLocalZ = placeCell.z - placeChunkZ * nether::Chunk::Size;
                        if (placed >= 0 && placeIt->second.data->set(
                                placeLocalX, placeCell.y, placeLocalZ, static_cast<nether::Block>(placed))) {
                            blockSounds.playBreak(static_cast<nether::Block>(placed));
                            placeIt->second.edited = true;
                            lavaFlow.notify(placeCell.x, placeCell.y, placeCell.z);   // NETHER_LAVA_FLOW
                            const ChunkPosition affectedPlace[5] = {
                                {placeChunkX, placeChunkZ}, {placeChunkX - 1, placeChunkZ},
                                {placeChunkX + 1, placeChunkZ}, {placeChunkX, placeChunkZ - 1},
                                {placeChunkX, placeChunkZ + 1}};
                            for (int index = 0; index < 5; ++index) {
                                if (index == 1 && placeLocalX != 0) continue;
                                if (index == 2 && placeLocalX != nether::Chunk::Size - 1) continue;
                                if (index == 3 && placeLocalZ != 0) continue;
                                if (index == 4 && placeLocalZ != nether::Chunk::Size - 1) continue;
                                const auto target = chunks.find(affectedPlace[index]);
                                if (target == chunks.end()) continue;
                                const auto vertices = buildChunkVertices(
                                    chunks, affectedPlace[index].x, affectedPlace[index].z);
                                if (!uploadChunk(target->second, vertices)) {
                                    std::cerr << "Could not update Nether chunk after placing\n";
                                    failed = true;
                                    break;
                                }
                            }
                        }
                    }
                }
            }
            previousPlaceButton = placeButtonDown;
        }
        if (failed) break;

        int crackStage = -1;
        if (breakButtonDown && hasAimedBlock && application.hasBreakTarget) {
            const float BreakDuration = std::max(0.05f, nether::breakDurationFor(blockAt(
                chunks, application.breakTarget.x, application.breakTarget.y,
                application.breakTarget.z)));
            crackStage = std::clamp(
                static_cast<int>(application.breakProgress / BreakDuration * 10.0f),
                0, 9);
        }
        if (crackStage >= 0) {
            if (!hasDisplayedCrackTarget
                || !(displayedCrackTarget == application.breakTarget)
                || displayedCrackStage != crackStage) {
                const auto vertices = buildCrackVertices(
                    chunks, application.breakTarget, crackStage);
                RenderChunk crackMesh;
                crackMesh.vao = crackVao;
                crackMesh.vbo = crackVbo;
                if (!uploadChunk(crackMesh, vertices)) {
                    std::cerr << "Could not upload Nether block damage overlay\n";
                    failed = true;
                    break;
                }
                crackVao = crackMesh.vao;
                crackVbo = crackMesh.vbo;
                application.crackVertexCount =
                    static_cast<GLsizei>(vertices.size());
                displayedCrackStage = crackStage;
                displayedCrackTarget = application.breakTarget;
                hasDisplayedCrackTarget = true;
            }
        } else {
            displayedCrackStage = -1;
            hasDisplayedCrackTarget = false;
        }

        nether::Vec3 target{
            eye.x + viewDirection.x * 10.0f,
            eye.y + viewDirection.y * 10.0f,
            eye.z + viewDirection.z * 10.0f
        };
        if (!application.firstPerson) {
            const nether::Vec3 focus{feet.x, feet.y + 0.95f, feet.z};
            eye = {
                focus.x - viewDirection.x * 5.2f,
                focus.y - viewDirection.y * 5.2f + 1.1f,
                focus.z - viewDirection.z * 5.2f
            };
            target = focus;
        }
        const Mat4 view = lookAt(eye, target, {0.0f, 1.0f, 0.0f});
        int width = 0;
        int height = 0;
        glfwGetFramebufferSize(window, &width, &height);
        glViewport(0, 0, width, height);
        const nether::Atmosphere atmosphere = nether::World::atmosphereAt(
            static_cast<int>(std::floor(eye.x)), static_cast<int>(std::floor(eye.z)),
            Seed);
        {
            // Ease towards the fog of the place we are in.
            const float ease = std::min(1.0f, deltaTime * 2.0f);
            currentFog.r += (atmosphere.fog.r - currentFog.r) * ease;
            currentFog.g += (atmosphere.fog.g - currentFog.g) * ease;
            currentFog.b += (atmosphere.fog.b - currentFog.b) * ease;
        }
        const bool eyeInLava = nether::isLiquid(blockAt(
            chunks, static_cast<int>(std::floor(eye.x)),
            static_cast<int>(std::floor(eye.y)), static_cast<int>(std::floor(eye.z))));
        const nether::FogColor fog =
            eyeInLava ? nether::FogColor{0.75f, 0.27f, 0.04f} : currentFog;
        const float fogStart = eyeInLava ? 0.0f : 6.0f;
        const float fogEnd = eyeInLava
            ? 3.5f : static_cast<float>(ViewDistanceChunks * 16) - 8.0f;
        glClearColor(fog.r, fog.g, fog.b, 1.0f);
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
        glUseProgram(program);
        const Mat4 projection = Mat4::perspective(
            70.0f * Pi / 180.0f,
            height > 0 ? static_cast<float>(width) / height : 1.0f,
            0.05f, 180.0f);
        glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                           projection.value.data());
        glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE,
                           view.value.data());
        glUniform1i(glGetUniformLocation(program, "atlas"), 0);
        glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
        glUniform1f(glGetUniformLocation(program, "animTime"),
                    static_cast<float>(currentTime));
        glUniform1f(glGetUniformLocation(program, "fireFps"),
                    nether::SoulFireFramesPerSecond);
        glUniform1i(glGetUniformLocation(program, "fireBase"), nether::SoulFireFrameBase);
        glUniform1i(glGetUniformLocation(program, "fireFrames"),
                    nether::SoulFireFrameCount);
        glUniform2i(glGetUniformLocation(program, "atlasTiles"),
                    nether::TextureAtlasColumns, nether::TextureAtlasRows);
        glUniform1i(glGetUniformLocation(program, "lavaBase"), nether::LavaFrameBase);   // NETHER_LAVA_ANIM
        glUniform1i(glGetUniformLocation(program, "lavaHome"),
                    static_cast<int>(nether::TextureTile::Lava));
        glUniform1i(glGetUniformLocation(program, "lavaFrames"), nether::LavaFrameCount);
        glUniform1f(glGetUniformLocation(program, "lavaFps"), nether::LavaFramesPerSecond);
        glUniform3f(glGetUniformLocation(program, "fogColor"), fog.r, fog.g, fog.b);
        glUniform1f(glGetUniformLocation(program, "fogStart"), fogStart);
        glUniform1f(glGetUniformLocation(program, "fogEnd"), fogEnd);
        glActiveTexture(GL_TEXTURE0);
        glBindTexture(GL_TEXTURE_2D, atlas);
        for (const auto& entry : chunks) {
            if (entry.second.vertexCount == 0) continue;  // not meshed yet
            glBindVertexArray(entry.second.vao);
            glDrawArrays(GL_TRIANGLES, 0, entry.second.vertexCount);
        }
        if (crackStage >= 0 && crackVao != 0) {
            glEnable(GL_BLEND);
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
            glDepthMask(GL_FALSE);
            glBindVertexArray(crackVao);
            glDrawArrays(GL_TRIANGLES, 0, application.crackVertexCount);
            glDepthMask(GL_TRUE);
            glDisable(GL_BLEND);
        }

        if (!eyeInLava) {
            particleVertices.clear();
            appendAmbientParticles(particleVertices, eye, viewDirection,
                                   static_cast<float>(currentTime), atmosphere);
            if (!particleVertices.empty() && uploadChunk(particleMesh, particleVertices)) {
                glUniform1i(glGetUniformLocation(program, "useTexture"), 0);
                glBindVertexArray(particleMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, particleMesh.vertexCount);
            }
        }

        if (!application.firstPerson) {
            const auto model = nether::PlayerModel::buildVertices(feet, application.yaw);
            if (!uploadModel(playerVao, playerVbo, playerVertices, model)) {
                std::cerr << "Could not upload Nether player model\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), 0);
            glBindVertexArray(playerVao);
            glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(playerVertices.size()));
        }
        // The fireball sprite turns to face the camera.
        nether::NetherFireballModel::setViewer(eye);

        // Draw registered entities after the world and player.
        glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
        for (std::size_t i = 0; i < entities.size(); ++i) {
            auto* entity = entities.at(i);
            if (!entity || !entity->isAlive()) continue;
            const auto* definition = entityRenderRegistry.find(entity->type());
            if (!definition) continue;

            std::string texturePath = definition->texturePath;
            if (definition->texturePathFor) texturePath = definition->texturePathFor(*entity);
            auto texture = mobTextures.get(texturePath);
            if (texture == 0 && texturePath != definition->texturePath) {
                texture = mobTextures.get(definition->texturePath);   // missing variant: default
            }
            if (texture == 0) {
                std::cerr << "Could not load entity texture: "
                          << definition->texturePath << '\n';
                failed = true;
                break;
            }

            const auto vertices = definition->buildVertices(*entity);
            if (!mobRenderer.upload(vertices)) {
                std::cerr << "Could not upload entity mesh\n";
                failed = true;
                break;
            }
            mobRenderer.draw(program, texture,
                             static_cast<GLsizei>(vertices.size()));
        }
        if (failed) break;

        if (drawSharedDrops) drawSharedDrops(projection, view);
        if (drawSharedHand) {   // NETHER_HAND
            static bool previousRightHand = false;
            const bool rightDownHand = !inventoryOpen
                && glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS;
            const bool leftDownHand = !inventoryOpen
                && glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_LEFT) == GLFW_PRESS;
            drawSharedHand(deltaTime, height > 0 ? static_cast<float>(width) / height : 1.0f,
                           leftDownHand, rightDownHand && !previousRightHand);
            previousRightHand = rightDownHand;
        }

        if (drawSharedHud) {
            double cursorX = 0.0;
            double cursorY = 0.0;
            glfwGetCursorPos(window, &cursorX, &cursorY);
            drawSharedHud(inventoryOpen, cursorX, cursorY);
        }

        glfwSwapBuffers(window);
    }

    for (auto& entry : chunks) {   // REDSTONE_NETHER_LINK2: keep the player's changes for the next visit
        if (entry.second.edited && entry.second.data) editedChunks[entry.first] = std::move(entry.second.data);
    }
    if (link != nullptr) saveNether(link->saveDirectory); // NETHER_SAVE
    for (auto& entry : chunks) {
        if (entry.second.vbo != 0) glDeleteBuffers(1, &entry.second.vbo);
        if (entry.second.vao != 0) glDeleteVertexArrays(1, &entry.second.vao);
    }
    if (playerVbo != 0) glDeleteBuffers(1, &playerVbo);
    if (playerVao != 0) glDeleteVertexArrays(1, &playerVao);
    if (crackVbo != 0) glDeleteBuffers(1, &crackVbo);
    if (crackVao != 0) glDeleteVertexArrays(1, &crackVao);
    if (particleMesh.vbo != 0) glDeleteBuffers(1, &particleMesh.vbo);
    if (particleMesh.vao != 0) glDeleteVertexArrays(1, &particleMesh.vao);
    glDeleteTextures(1, &atlas);
    glDeleteProgram(program);
    glfwSetWindowUserPointer(window, previousUserPointer);
    glfwSetCursorPosCallback(window, previousCursorCallback);
    glfwSetInputMode(window, GLFW_CURSOR, previousCursorMode);
    if (setSharedInventoryOpen) setSharedInventoryOpen(false);
    return failed ? 1 : 0;
}
