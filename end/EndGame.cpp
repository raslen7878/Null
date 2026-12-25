#include "EndChunk.hpp"
#include "EndCity.hpp"
#include "EndLoot.hpp"
#include "EndPlayer.hpp"
#include "EndPlayerModel.hpp"
#include "EndSave.hpp"
#include "EndSound.hpp"
#include "EndTextureAtlas.hpp"
#include "EndWorld.hpp"
#include "Chest.hpp"
#include "InventorySave.hpp"

#include "DragonBreath.hpp"
#include "DragonDeathRays.hpp"
#include "EnderDragon.hpp"
#include "EnderDragonModel.hpp"
#include "Enderman.hpp"
#include "EndermanModel.hpp"
#include "ShulkerBullet.hpp"
#include "Shulker.hpp"
#include "ShulkerModel.hpp"
#include "DragonHeadModel.hpp"
#include "BitmapFont.hpp"
#include "EntityManager.hpp"
#include "PngReader.hpp"
#include "TextureLoader.hpp"

#include "Math.hpp"
#include "TextureAtlas.hpp"

#include <GL/glew.h>
#include <GLFW/glfw3.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <future>
#include <iostream>
#include <limits>
#include <memory>
#include <set>
#include <sstream>
#include <string>
#include <system_error>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#ifndef END_ATLAS_PATH
#define END_ATLAS_PATH "end_atlas.png"
#endif
#ifndef END_CRYSTAL_TEXTURE_PATH
#define END_CRYSTAL_TEXTURE_PATH "end_crystal.png"
#endif
#ifndef END_CRYSTAL_BEAM_TEXTURE_PATH
#define END_CRYSTAL_BEAM_TEXTURE_PATH "end_crystal_beam.png"
#endif
#ifndef END_DRAGON_TEXTURE_DIR
#define END_DRAGON_TEXTURE_DIR "assets/textures/entity/enderdragon"
#endif
#ifndef END_ENDERMAN_TEXTURE_DIR
#define END_ENDERMAN_TEXTURE_DIR "assets/textures/entity/enderman"
#endif
#ifndef END_GATEWAY_BEAM_TEXTURE_PATH
#define END_GATEWAY_BEAM_TEXTURE_PATH "end_gateway_beam.png"
#endif
#ifndef END_FONT_PATH
#define END_FONT_PATH "assets/textures/font/ascii.png"
#endif
#ifndef END_BOSS_BAR_DIR
#define END_BOSS_BAR_DIR "assets/textures/gui/boss_bar"
#endif
#ifndef END_SHULKER_TEXTURE_DIR
#define END_SHULKER_TEXTURE_DIR "assets/textures/entity/shulker"
#endif
#ifndef END_AUDIO_DIR
#define END_AUDIO_DIR "assets/audio"
#endif
#ifndef END_WORLD_DIR
#define END_WORLD_DIR "worlds/end"
#endif

namespace ed = end_dim;

namespace {

constexpr float Pi = 3.14159265358979323846f;
constexpr int ViewDistanceChunks = 5;
// Falling this far below the world sends the player back to the spawn.
constexpr float VoidRespawnY = -20.0f;

using Vertex = ed::SkinVertex;

// How far the player can hit the Ender Dragon.
constexpr float DragonReach = 6.0f;

CraftItem craftItemForLoot(ed::LootItem item) {
    switch (item) {
    case ed::LootItem::Diamond: return CraftItem::Diamond;
    case ed::LootItem::IronIngot: return CraftItem::IronIngot;
    case ed::LootItem::Apple: return CraftItem::Apple;
    case ed::LootItem::CookedBeef: return CraftItem::CookedBeef;
    case ed::LootItem::Coal: return CraftItem::Coal;
    case ed::LootItem::Stick: return CraftItem::Stick;
    case ed::LootItem::Flint: return CraftItem::Flint;
    case ed::LootItem::Count: break;
    }
    return CraftItem::None;
}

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
    std::unique_ptr<ed::Chunk> data;
    GLuint vao{0};
    GLuint vbo{0};
    GLsizei vertexCount{0};
};

using ChunkMap = std::unordered_map<ChunkPosition, RenderChunk, ChunkPositionHash>;
using ChunkPositionSet = std::unordered_set<ChunkPosition, ChunkPositionHash>;

constexpr int ChunkGenerationBudgetPerFrame = 4;
constexpr int ChunkMeshBudgetPerFrame = 4;

struct BlockTarget {
    int x{0};
    int y{0};
    int z{0};

    bool operator==(const BlockTarget& other) const {
        return x == other.x && y == other.y && z == other.z;
    }
};

struct Application {
    float yaw{0.0f};
    float pitch{-5.0f};
    double previousMouseX{0.0};
    double previousMouseY{0.0};
    bool firstMouse{true};
    bool firstPerson{true};
    bool thirdPersonToggleDown{false};
    BlockTarget breakTarget{};
    bool hasBreakTarget{false};
    float breakProgress{0.0f};
};

int floorDivide(int value, int divisor) {
    const int quotient = value / divisor;
    return value % divisor < 0 ? quotient - 1 : quotient;
}

// Seconds of holding the mouse button; negative = cannot be broken.
float breakDuration(ed::Block block) {
    if (ed::isRod(block)) return 0.2f;
    if (ed::isLadder(block)) return 0.4f;
    if (ed::isPartialBlock(block)) return 1.5f;
    switch (block) {
    case ed::Block::EndStone: return 1.2f;
    case ed::Block::Obsidian: return 6.0f;
    case ed::Block::PurpurBlock:
    case ed::Block::PurpurPillar:
    case ed::Block::EndStoneBricks: return 1.5f;
    case ed::Block::MagentaGlass: return 0.4f;
    case ed::Block::EndRod: return 0.2f;
    case ed::Block::PurpurPillarX:
    case ed::Block::PurpurPillarZ: return 1.5f;
    case ed::Block::Chest: return 1.5f;
    case ed::Block::ChorusPlant:
    case ed::Block::ChorusFlower:
    case ed::Block::ChorusFlowerDead: return 0.4f;
    default: return -1.0f;
    }
}

ed::Block blockAt(const ChunkMap& chunks, int worldX, int y, int worldZ) {
    if (y < 0 || y >= ed::Chunk::Height) return ed::Block::Air;
    const int chunkX = floorDivide(worldX, ed::Chunk::Size);
    const int chunkZ = floorDivide(worldZ, ed::Chunk::Size);
    const auto found = chunks.find({chunkX, chunkZ});
    if (found == chunks.end()) return ed::Block::Air;
    return found->second.data->get(worldX - chunkX * ed::Chunk::Size, y,
                                   worldZ - chunkZ * ed::Chunk::Size);
}

bool raycastBlock(const ChunkMap& chunks, ed::Vec3 origin, ed::Vec3 direction,
                  float maximumDistance, BlockTarget& target, float& hitDistance) {
    constexpr float Step = 0.025f;
    const int steps = static_cast<int>(maximumDistance / Step);
    for (int stepIndex = 0; stepIndex <= steps; ++stepIndex) {
        const float distance = static_cast<float>(stepIndex) * Step;
        const int x = static_cast<int>(std::floor(origin.x + direction.x * distance));
        const int y = static_cast<int>(std::floor(origin.y + direction.y * distance));
        const int z = static_cast<int>(std::floor(origin.z + direction.z * distance));
        const ed::Block hitBlock = blockAt(chunks, x, y, z);
        if (!ed::isSolidBlock(hitBlock)) {
            if (!ed::isLadder(hitBlock)) continue;
            // A ladder is thin: only the part of the cell it fills can be aimed at.
            const ed::CellBox box = ed::ladderBox(hitBlock);
            const float localX = origin.x + direction.x * distance - static_cast<float>(x);
            const float localY = origin.y + direction.y * distance - static_cast<float>(y);
            const float localZ = origin.z + direction.z * distance - static_cast<float>(z);
            if (localX < box.x0 || localX > box.x1 || localY < box.y0 || localY > box.y1
                || localZ < box.z0 || localZ > box.z1) {
                continue;
            }
        }
        target = {x, y, z};
        hitDistance = distance;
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
        std::cerr << "End shader compilation failed: " << message << '\n';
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
        std::cerr << "End shader link failed: " << message << '\n';
        glDeleteProgram(program);
        return 0;
    }
    return program;
}

Mat4 lookAt(ed::Vec3 eye, ed::Vec3 target, ed::Vec3 up) {
    const auto subtract = [](ed::Vec3 a, ed::Vec3 b) {
        return ed::Vec3{a.x - b.x, a.y - b.y, a.z - b.z};
    };
    const auto dot = [](ed::Vec3 a, ed::Vec3 b) {
        return a.x * b.x + a.y * b.y + a.z * b.z;
    };
    const auto cross = [](ed::Vec3 a, ed::Vec3 b) {
        return ed::Vec3{a.y * b.z - a.z * b.y,
                        a.z * b.x - a.x * b.z,
                        a.x * b.y - a.y * b.x};
    };
    const auto normalize = [&](ed::Vec3 value) {
        const float length = std::sqrt(dot(value, value));
        return length > 0.0f
            ? ed::Vec3{value.x / length, value.y / length, value.z / length}
            : ed::Vec3{};
    };
    const ed::Vec3 forward = normalize(subtract(target, eye));
    const ed::Vec3 right = normalize(cross(forward, up));
    const ed::Vec3 cameraUp = cross(right, forward);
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
    if (app->firstMouse) {
        app->previousMouseX = x;
        app->previousMouseY = y;
        app->firstMouse = false;
        return;
    }
    app->yaw += static_cast<float>(x - app->previousMouseX) * 0.12f;
    app->pitch -= static_cast<float>(y - app->previousMouseY) * 0.12f;
    app->pitch = std::clamp(app->pitch, -89.0f, 89.0f);
    app->previousMouseX = x;
    app->previousMouseY = y;
}

constexpr float FaceCorners[6][4][3] = {
    {{0,0,0},{0,1,0},{0,1,1},{0,0,1}},
    {{1,0,1},{1,1,1},{1,1,0},{1,0,0}},
    {{0,1,1},{0,1,0},{1,1,0},{1,1,1}},
    {{0,0,0},{0,0,1},{1,0,1},{1,0,0}},
    {{1,0,0},{1,1,0},{0,1,0},{0,0,0}},
    {{0,0,1},{0,1,1},{1,1,1},{1,0,1}}
};
constexpr int FaceDirections[6][3] = {
    {-1,0,0}, {1,0,0}, {0,1,0}, {0,-1,0}, {0,0,-1}, {0,0,1}
};
constexpr float FaceBrightness[6] = {0.72f,0.72f,1.0f,0.48f,0.84f,0.84f};
constexpr int VertexOrder[6] = {0,1,2,2,3,0};
constexpr float CellSize = 20.0f;   // 16 px tile + 2 px padding on each side
constexpr float UOffsets[4] = {0.0f, 15.0f, 15.0f, 0.0f};
constexpr float VOffsets[4] = {17.0f, 17.0f, 2.0f, 2.0f};

void tileUv(int tileIndex, int vertexIndex, float& u, float& v) {
    const int tileColumn = tileIndex % ed::TextureAtlasColumns;
    const int tileRow = tileIndex / ed::TextureAtlasColumns;
    const float uvX = static_cast<float>(tileColumn * static_cast<int>(CellSize) + 2);
    u = (uvX + UOffsets[vertexIndex]) / (ed::TextureAtlasColumns * CellSize);
    v = (tileRow * CellSize + VOffsets[vertexIndex])
        / (ed::TextureAtlasRows * CellSize);
}

// A box inside a cell, textured from a part of a tile (uA..uB, vA..vB in pixels 0..15).
// faceMask: bit n is face n (-x, +x, +y, -y, -z, +z).
void appendCuboid(std::vector<Vertex>& out, float x0, float y0, float z0, float x1, float y1,
                  float z1, int tileIndex, unsigned faceMask, float uA, float uB, float vA,
                  float vB, ed::Vec3 tint = {1.0f, 1.0f, 1.0f}) {
    const int column = tileIndex % ed::TextureAtlasColumns;
    const int row = tileIndex / ed::TextureAtlasColumns;
    for (int face = 0; face < 6; ++face) {
        if ((faceMask & (1U << static_cast<unsigned>(face))) == 0U) continue;
        const float light = FaceBrightness[face];
        for (int vertexIndex : VertexOrder) {
            const float across = UOffsets[vertexIndex] / 15.0f;
            const float down = (VOffsets[vertexIndex] - 2.0f) / 15.0f;
            const float u = (static_cast<float>(column) * CellSize + 2.0f + uA + (uB - uA) * across)
                / (ed::TextureAtlasColumns * CellSize);
            const float v = (static_cast<float>(row) * CellSize + 2.0f + vA + (vB - vA) * down)
                / (ed::TextureAtlasRows * CellSize);
            out.push_back({x0 + FaceCorners[face][vertexIndex][0] * (x1 - x0),
                           y0 + FaceCorners[face][vertexIndex][1] * (y1 - y0),
                           z0 + FaceCorners[face][vertexIndex][2] * (z1 - z0),
                           u, v, light * tint.x, light * tint.y, light * tint.z});
        }
    }
}

constexpr std::uint64_t ChestWorldSeed = 937;   // the End's world seed (main() uses the same)

// A chest as a model: body 9 px + lid 5 px, each from its own part of the tile.
// facing as in the structure files: 0 +x, 1 -x, 2 +z, 3 -z (the side with the latch).
void appendChest(std::vector<Vertex>& out, int x, int y, int z, int facing) {
    const float fx = static_cast<float>(x);
    const float fy = static_cast<float>(y);
    const float fz = static_cast<float>(z);
    // face order: -x, +x, +y, -y, -z, +z
    int tiles[6] = {
        static_cast<int>(ed::TextureTile::ChestLeftSide),
        static_cast<int>(ed::TextureTile::ChestRightSide),
        static_cast<int>(ed::TextureTile::ChestLeftTop),     // lid top
        static_cast<int>(ed::TextureTile::ChestRightTop),    // underside
        static_cast<int>(ed::TextureTile::ChestLeftSide),
        static_cast<int>(ed::TextureTile::ChestLeftSide)
    };
    constexpr int FrontFace[4] = {1, 0, 5, 4};   // +x, -x, +z, -z
    constexpr int BackFace[4] = {0, 1, 4, 5};
    tiles[FrontFace[facing & 3]] = static_cast<int>(ed::TextureTile::ChestLeftFront);   // latch
    tiles[BackFace[facing & 3]] = static_cast<int>(ed::TextureTile::ChestRightFront);   // back
    constexpr float x0 = 0.0625f, x1 = 0.9375f;       // 14 px wide
    constexpr float bodyTop = 0.5625f, lidTop = 0.875f;
    constexpr float split = 5.33f;                    // lid rows of the tile
    for (int face = 0; face < 6; ++face) {
        const unsigned mask = 1U << static_cast<unsigned>(face);
        if (face == 2) {
            appendCuboid(out, fx + x0, fy + bodyTop, fz + x0, fx + x1, fy + lidTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 0.0f, 15.0f);
        } else if (face == 3) {
            appendCuboid(out, fx + x0, fy, fz + x0, fx + x1, fy + bodyTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 0.0f, 15.0f);
        } else {
            appendCuboid(out, fx + x0, fy, fz + x0, fx + x1, fy + bodyTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, split, 15.0f);
            appendCuboid(out, fx + x0, fy + bodyTop, fz + x0, fx + x1, fy + lidTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 0.0f, split);
        }
    }
}

// A ladder: a flat sheet 1/16 away from the wall it hangs on, looking the way it faces.
void appendLadder(std::vector<Vertex>& out, int x, int y, int z, int facing) {
    const float fx = static_cast<float>(x);
    const float fy = static_cast<float>(y);
    const float fz = static_cast<float>(z);
    constexpr float Thin = 0.0625f;
    const int tile = static_cast<int>(ed::TextureTile::Ladder);
    switch (facing & 3) {
    case 0:   // looks +x, hangs on the wall at -x
        appendCuboid(out, fx, fy, fz, fx + Thin, fy + 1.0f, fz + 1.0f, tile, 1U << 1U, 0.0f, 15.0f, 0.0f, 15.0f);
        break;
    case 1:
        appendCuboid(out, fx + 1.0f - Thin, fy, fz, fx + 1.0f, fy + 1.0f, fz + 1.0f, tile, 1U << 0U, 0.0f, 15.0f, 0.0f, 15.0f);
        break;
    case 2:
        appendCuboid(out, fx, fy, fz, fx + 1.0f, fy + 1.0f, fz + Thin, tile, 1U << 5U, 0.0f, 15.0f, 0.0f, 15.0f);
        break;
    default:
        appendCuboid(out, fx, fy, fz + 1.0f - Thin, fx + 1.0f, fy + 1.0f, fz + 1.0f, tile, 1U << 4U, 0.0f, 15.0f, 0.0f, 15.0f);
        break;
    }
}

// Chorus blocks are thinner than a cell: a flower is a cube a pixel smaller on every
// side; a stem is a small core with an arm towards every chorus block next to it
// (and down to the end stone it grows from).
void appendChorus(std::vector<Vertex>& out, const ChunkMap& chunks, ed::Block block, int x, int y,
                  int z) {
    const int tileIndex = static_cast<int>(ed::textureForBlock(block));
    const float fx = static_cast<float>(x);
    const float fy = static_cast<float>(y);
    const float fz = static_cast<float>(z);
    if (block != ed::Block::ChorusPlant) {
        const unsigned mask = blockAt(chunks, x, y - 1, z) == ed::Block::Air ? 0x3FU : 0x37U;
        appendCuboid(out, fx + 0.0625f, fy, fz + 0.0625f, fx + 0.9375f, fy + 0.9375f, fz + 0.9375f,
                     tileIndex, mask, 0.0f, 15.0f, 0.0f, 15.0f);
        return;
    }
    const auto connects = [&](int dx, int dy, int dz) {
        const ed::Block other = blockAt(chunks, x + dx, y + dy, z + dz);
        return ed::isChorus(other) || (dy < 0 && other == ed::Block::EndStone);
    };
    const bool arms[6] = {connects(-1, 0, 0), connects(1, 0, 0), connects(0, 1, 0),
                          connects(0, -1, 0), connects(0, 0, -1), connects(0, 0, 1)};
    unsigned coreMask = 0x3FU;
    for (int face = 0; face < 6; ++face) {
        if (arms[face]) coreMask &= ~(1U << static_cast<unsigned>(face));
    }
    appendCuboid(out, fx + 0.25f, fy + 0.25f, fz + 0.25f, fx + 0.75f, fy + 0.75f, fz + 0.75f,
                 tileIndex, coreMask, 4.0f, 11.0f, 4.0f, 11.0f);
    for (int face = 0; face < 6; ++face) {
        if (!arms[face]) continue;
        float low[3] = {0.25f, 0.25f, 0.25f};
        float high[3] = {0.75f, 0.75f, 0.75f};
        const int axis = face / 2;
        if (face == 1 || face == 2 || face == 5) {
            low[axis] = 0.75f;
            high[axis] = 1.0f;
        } else {
            low[axis] = 0.0f;
            high[axis] = 0.25f;
        }
        const unsigned mask = 0x3FU & ~(3U << static_cast<unsigned>(axis * 2));   // open at both ends
        appendCuboid(out, fx + low[0], fy + low[1], fz + low[2], fx + high[0], fy + high[1],
                     fz + high[2], tileIndex, mask, 4.0f, 11.0f, 4.0f, 11.0f);
    }
}

// An end rod: a stick on a small base plate, pointing up, down or sideways.
void appendEndRod(std::vector<Vertex>& out, ed::Block block, int x, int y, int z, int tileIndex) {
    ed::CellBox boxes[4];
    const int count = ed::partialBoxes(block, boxes);   // the stick first, then the plate
    const float fx = static_cast<float>(x);
    const float fy = static_cast<float>(y);
    const float fz = static_cast<float>(z);
    for (int i = 0; i < count; ++i) {
        const ed::CellBox& box = boxes[i];
        if (i == 0) {
            appendCuboid(out, fx + box.x0, fy + box.y0, fz + box.z0, fx + box.x1, fy + box.y1, fz + box.z1,
                         tileIndex, 0x3FU, 0.0f, 2.0f, 0.0f, 15.0f);
        } else {
            appendCuboid(out, fx + box.x0, fy + box.y0, fz + box.z0, fx + box.x1, fy + box.y1, fz + box.z1,
                         tileIndex, 0x3FU, 0.0f, 6.0f, 2.0f, 6.0f);
        }
    }
}

// One box inside a cell (low/high in 0..1), textured by position like a whole block.
// hidden[face]: the neighbour on that side covers the face (only used on the border of the cell).
void appendBlockBox(std::vector<Vertex>& out, float fx, float fy, float fz, const float low[3],
                    const float high[3], int tileIndex, unsigned faceMask, const bool hidden[6]) {
    const int column = tileIndex % ed::TextureAtlasColumns;
    const int row = tileIndex / ed::TextureAtlasColumns;
    for (int face = 0; face < 6; ++face) {
        if ((faceMask & (1U << static_cast<unsigned>(face))) == 0U) continue;
        const bool onBorder = (face == 0 && low[0] <= 0.0f) || (face == 1 && high[0] >= 1.0f)
            || (face == 2 && high[1] >= 1.0f) || (face == 3 && low[1] <= 0.0f)
            || (face == 4 && low[2] <= 0.0f) || (face == 5 && high[2] >= 1.0f);
        if (onBorder && hidden[face]) continue;
        // The cell axes that carry the tile's u and v on this face (same orientation as whole blocks).
        int axisU = 0;
        int axisV = 0;
        for (int axis = 0; axis < 3; ++axis) {
            if (FaceCorners[face][0][axis] != FaceCorners[face][1][axis]) axisU = axis;
            if (FaceCorners[face][0][axis] != FaceCorners[face][3][axis]) axisV = axis;
        }
        const bool uForward = FaceCorners[face][1][axisU] > FaceCorners[face][0][axisU];
        const bool vFromLow = FaceCorners[face][0][axisV] < 0.5f;
        const float light = FaceBrightness[face];
        for (int vertexIndex : VertexOrder) {
            float q[3];
            for (int axis = 0; axis < 3; ++axis) {
                q[axis] = low[axis] + FaceCorners[face][vertexIndex][axis] * (high[axis] - low[axis]);
            }
            const float across = uForward ? q[axisU] : 1.0f - q[axisU];
            const float down = vFromLow ? 1.0f - q[axisV] : q[axisV];
            const float u = (static_cast<float>(column) * CellSize + 2.0f + 15.0f * across)
                / (ed::TextureAtlasColumns * CellSize);
            const float v = (static_cast<float>(row) * CellSize + 2.0f + 15.0f * down)
                / (ed::TextureAtlasRows * CellSize);
            out.push_back({fx + q[0], fy + q[1], fz + q[2], u, v, light, light, light});
        }
    }
}

// Slabs and stairs are drawn as the eight half-size cubes of the cell that their boxes fill:
// a face is drawn when the cube next to it (in this cell, or the block next door) does not cover it.
void appendPartial(std::vector<Vertex>& out, const ChunkMap& chunks, ed::Block block, int x, int y,
                   int z) {
    const int tileIndex = static_cast<int>(ed::textureForBlock(block));
    ed::CellBox boxes[4];
    const int count = ed::partialBoxes(block, boxes);
    bool filled[2][2][2];
    for (int oy = 0; oy < 2; ++oy) {
        for (int oz = 0; oz < 2; ++oz) {
            for (int ox = 0; ox < 2; ++ox) {
                const float cx = static_cast<float>(ox) * 0.5f + 0.25f;
                const float cy = static_cast<float>(oy) * 0.5f + 0.25f;
                const float cz = static_cast<float>(oz) * 0.5f + 0.25f;
                filled[ox][oy][oz] = false;
                for (int i = 0; i < count; ++i) {
                    const ed::CellBox& box = boxes[i];
                    if (cx > box.x0 && cx < box.x1 && cy > box.y0 && cy < box.y1 && cz > box.z0 && cz < box.z1) {
                        filled[ox][oy][oz] = true;
                    }
                }
            }
        }
    }
    bool covered[6];
    for (int face = 0; face < 6; ++face) {
        covered[face] = ed::hidesFaces(blockAt(chunks, x + FaceDirections[face][0],
                                               y + FaceDirections[face][1], z + FaceDirections[face][2]));
    }
    const bool open[6] = {false, false, false, false, false, false};
    const float fx = static_cast<float>(x);
    const float fy = static_cast<float>(y);
    const float fz = static_cast<float>(z);
    for (int oy = 0; oy < 2; ++oy) {
        for (int oz = 0; oz < 2; ++oz) {
            for (int ox = 0; ox < 2; ++ox) {
                if (!filled[ox][oy][oz]) continue;
                const float low[3] = {static_cast<float>(ox) * 0.5f, static_cast<float>(oy) * 0.5f,
                                      static_cast<float>(oz) * 0.5f};
                const float high[3] = {low[0] + 0.5f, low[1] + 0.5f, low[2] + 0.5f};
                for (int face = 0; face < 6; ++face) {
                    const int nx = ox + FaceDirections[face][0];
                    const int ny = oy + FaceDirections[face][1];
                    const int nz = oz + FaceDirections[face][2];
                    if (nx >= 0 && nx < 2 && ny >= 0 && ny < 2 && nz >= 0 && nz < 2) {
                        if (filled[nx][ny][nz]) continue;
                    } else if (covered[face]) {
                        continue;
                    }
                    appendBlockBox(out, fx, fy, fz, low, high, tileIndex, 1U << static_cast<unsigned>(face), open);
                }
            }
        }
    }
}

std::vector<Vertex> buildChunkVertices(const ChunkMap& chunks, int chunkX, int chunkZ) {
    std::vector<Vertex> vertices;
    const int originX = chunkX * ed::Chunk::Size;
    const int originZ = chunkZ * ed::Chunk::Size;
    const auto& chunk = *chunks.at({chunkX, chunkZ}).data;

    for (int z = 0; z < ed::Chunk::Size; ++z) {
        for (int x = 0; x < ed::Chunk::Size; ++x) {
            for (int y = 0; y < ed::Chunk::Height; ++y) {
                const ed::Block block = chunk.get(x, y, z);
                if (ed::isLadder(block)) {
                    appendLadder(vertices, originX + x, y, originZ + z, ed::ladderFacing(block));
                    continue;
                }
                if (block == ed::Block::Chest) {
                    appendChest(vertices, originX + x, y, originZ + z,
                            ed::EndCity::chestFacing(originX + x, y, originZ + z, ChestWorldSeed));
                    continue;
                }
                if (ed::textureForBlock(block) == ed::TextureTile::None) continue;
                if (ed::isChorus(block)) {
                    appendChorus(vertices, chunks, block, originX + x, y, originZ + z);
                    continue;
                }
                if (ed::isRod(block)) {
                    appendEndRod(vertices, block, originX + x, y, originZ + z,
                                 static_cast<int>(ed::textureForBlock(block)));
                    continue;
                }
                if (ed::isPartialBlock(block)) {
                    appendPartial(vertices, chunks, block, originX + x, y, originZ + z);
                    continue;
                }
                for (int face = 0; face < 6; ++face) {
                    const ed::Block neighbour = blockAt(
                        chunks, originX + x + FaceDirections[face][0],
                        y + FaceDirections[face][1],
                        originZ + z + FaceDirections[face][2]);
                    if (ed::hidesFaces(neighbour)) continue;
                    if (block == ed::Block::MagentaGlass && neighbour == block) continue;
                    const int tileIndex =
                        static_cast<int>(ed::textureForBlockFace(block, face));
                    const float light = FaceBrightness[face];
                    for (int vertexIndex : VertexOrder) {
                        float u = 0.0f;
                        float v = 0.0f;
                        tileUv(tileIndex, vertexIndex, u, v);
                        vertices.push_back({
                            static_cast<float>(originX + x) + FaceCorners[face][vertexIndex][0],
                            static_cast<float>(y) + FaceCorners[face][vertexIndex][1],
                            static_cast<float>(originZ + z) + FaceCorners[face][vertexIndex][2],
                            u, v, light, light, light});
                    }
                }
            }
        }
    }
    return vertices;
}

std::vector<Vertex> buildCrackVertices(const ChunkMap& chunks, BlockTarget target,
                                       int stage) {
    const int tileIndex = static_cast<int>(ed::destroyStageTexture(stage));
    constexpr float Offset = 0.003f;
    std::vector<Vertex> vertices;
    if (ed::isLadder(blockAt(chunks, target.x, target.y, target.z))) return vertices;   // a thin sheet: no cracks
    for (int face = 0; face < 6; ++face) {
        if (ed::isSolidBlock(blockAt(chunks, target.x + FaceDirections[face][0],
                                     target.y + FaceDirections[face][1],
                                     target.z + FaceDirections[face][2]))) {
            continue;
        }
        const float light = FaceBrightness[face];
        for (int vertexIndex : VertexOrder) {
            float u = 0.0f;
            float v = 0.0f;
            tileUv(tileIndex, vertexIndex, u, v);
            vertices.push_back({
                target.x + FaceCorners[face][vertexIndex][0] + FaceDirections[face][0] * Offset,
                target.y + FaceCorners[face][vertexIndex][1] + FaceDirections[face][1] * Offset,
                target.z + FaceCorners[face][vertexIndex][2] + FaceDirections[face][2] * Offset,
                u, v, light, light, light});
        }
    }
    return vertices;
}

bool uploadChunk(RenderChunk& chunk, const std::vector<Vertex>& vertices) {
    bool hadPreviousError = false;
    for (int i = 0; i < 16; ++i) {
        const GLenum previousError = glGetError();
        if (previousError == GL_NO_ERROR) break;
        if (!hadPreviousError) {
            std::cerr << "OpenGL reported previous error(s) before mesh upload:";
            hadPreviousError = true;
        }
        std::cerr << " 0x" << std::hex << previousError << std::dec;
    }
    if (hadPreviousError) std::cerr << "; checking upload independently\n";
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
    bool uploadFailed = false;
    for (int i = 0; i < 16; ++i) {
        const GLenum uploadError = glGetError();
        if (uploadError == GL_NO_ERROR) break;
        if (!uploadFailed) {
            std::cerr << "OpenGL mesh upload failed with error(s):";
            uploadFailed = true;
        }
        std::cerr << " 0x" << std::hex << uploadError << std::dec;
    }
    if (uploadFailed) std::cerr << '\n';
    return !uploadFailed;
}

void destroyMesh(RenderChunk& chunk) {
    if (chunk.vbo != 0) glDeleteBuffers(1, &chunk.vbo);
    if (chunk.vao != 0) glDeleteVertexArrays(1, &chunk.vao);
    chunk.vbo = 0;
    chunk.vao = 0;
}

bool rebuildChunk(ChunkMap& chunks, int chunkX, int chunkZ) {
    const auto found = chunks.find({chunkX, chunkZ});
    if (found == chunks.end()) return true;
    return uploadChunk(found->second, buildChunkVertices(chunks, chunkX, chunkZ));
}

bool uploadModel(GLuint& vao, GLuint& vbo, std::vector<Vertex>& vertices,
                 const std::vector<ed::PlayerModelVertex>& model) {
    vertices.clear();
    vertices.reserve(model.size());
    for (const auto& vertex : model) {
        vertices.push_back({vertex.position.x, vertex.position.y, vertex.position.z,
                            0.0f, 0.0f,
                            vertex.color.x, vertex.color.y, vertex.color.z});
    }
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


// ---- End crystals ---------------------------------------------------------

struct Crystal {
    float x;       // centre of the block it stands on
    float y;       // feet: the top of the bedrock cap
    float z;
    bool alive;
};

struct Burst {     // one bit of debris from an explosion
    ed::Vec3 position;
    ed::Vec3 velocity;
    float age;
};

constexpr float CrystalReach = 6.0f;
constexpr float ExplosionRadius = 5.0f;
constexpr float BurstLife = 0.9f;

std::uint32_t mixHash(std::uint32_t value) {
    value ^= value >> 16U;
    value *= 0x7feb352dU;
    value ^= value >> 15U;
    value *= 0x846ca68bU;
    value ^= value >> 16U;
    return value;
}

float hash01(std::uint32_t value) {
    return static_cast<float>(mixHash(value) & 0x00ffffffU) / 16777216.0f;
}

ed::Vec3 rotateY(ed::Vec3 v, float angle) {
    const float c = std::cos(angle);
    const float s = std::sin(angle);
    return ed::Vec3{v.x * c + v.z * s, v.y, -v.x * s + v.z * c};
}

// The crystal's fixed 60 degree tilt about the diagonal axis (1, 0, 1).
ed::Vec3 tiltRotate(ed::Vec3 v) {
    constexpr float K = 0.70710678f;
    constexpr float C = 0.5f;
    constexpr float S = 0.8660254f;
    const float dot = K * (v.x + v.z);
    const float crossX = -K * v.y;
    const float crossY = K * (v.x - v.z);
    const float crossZ = K * v.y;
    return ed::Vec3{v.x * C + crossX * S + K * dot * (1.0f - C),
                    v.y * C + crossY * S,
                    v.z * C + crossZ * S + K * dot * (1.0f - C)};
}

ed::Vec3 scaled(ed::Vec3 v, float factor) {
    return ed::Vec3{v.x * factor, v.y * factor, v.z * factor};
}

// A box texture in the 64x32 entity layout: sizes in texels, origin u0/v0.
// (end_crystal.png is a 2x version of that layout; UVs are normalised.)
struct BoxUv {
    float u0;
    float v0;
    float w;
    float h;
    float d;
};

// Corner signs per face (-x, +x, +y, -y, -z, +z), seen from outside:
// bottom-left, bottom-right, top-right, top-left.
constexpr int BoxCorners[6][4][3] = {
    {{-1,-1,-1},{-1,-1, 1},{-1, 1, 1},{-1, 1,-1}},
    {{ 1,-1, 1},{ 1,-1,-1},{ 1, 1,-1},{ 1, 1, 1}},
    {{-1, 1, 1},{ 1, 1, 1},{ 1, 1,-1},{-1, 1,-1}},
    {{-1,-1,-1},{ 1,-1,-1},{ 1,-1, 1},{-1,-1, 1}},
    {{ 1,-1,-1},{-1,-1,-1},{-1, 1,-1},{ 1, 1,-1}},
    {{-1,-1, 1},{ 1,-1, 1},{ 1, 1, 1},{-1, 1, 1}}
};

template <class Transform>
void appendBox(std::vector<Vertex>& out, float halfX, float halfY, float halfZ,
               const BoxUv& box, ed::Vec3 tint, bool shade, Transform transform) {
    // u, v, width, height of each face in the texture.
    const float regions[6][4] = {
        {box.u0, box.v0 + box.d, box.d, box.h},
        {box.u0 + box.d + box.w, box.v0 + box.d, box.d, box.h},
        {box.u0 + box.d, box.v0, box.w, box.d},
        {box.u0 + box.d + box.w, box.v0, box.w, box.d},
        {box.u0 + box.d, box.v0 + box.d, box.w, box.h},
        {box.u0 + 2.0f * box.d + box.w, box.v0 + box.d, box.w, box.h}
    };
    for (int face = 0; face < 6; ++face) {
        const float* r = regions[face];
        const float us[4] = {r[0], r[0] + r[2], r[0] + r[2], r[0]};
        const float vs[4] = {r[1] + r[3], r[1] + r[3], r[1], r[1]};
        const float light = shade ? FaceBrightness[face] : 1.0f;
        for (int index : VertexOrder) {
            const ed::Vec3 local{static_cast<float>(BoxCorners[face][index][0]) * halfX,
                                 static_cast<float>(BoxCorners[face][index][1]) * halfY,
                                 static_cast<float>(BoxCorners[face][index][2]) * halfZ};
            const ed::Vec3 p = transform(local);
            out.push_back({p.x, p.y, p.z, us[index] / 64.0f, vs[index] / 32.0f,
                           tint.x * light, tint.y * light, tint.z * light});
        }
    }
}

// Base slab and spinning core go into `opaque`; the two glass cubes into
// `glass` (drawn afterwards with blending). Without a texture the parts get
// plain colours instead.
void buildCrystalVertices(const std::vector<Crystal>& crystals, float time,
                          bool textured, std::vector<Vertex>& opaque,
                          std::vector<Vertex>& glass) {
    constexpr float RadiansPerDegree = Pi / 180.0f;
    const float spin = time * 60.0f * RadiansPerDegree;
    const ed::Vec3 white{1.0f, 1.0f, 1.0f};
    for (std::size_t i = 0; i < crystals.size(); ++i) {
        const Crystal& crystal = crystals[i];
        if (!crystal.alive) continue;
        const float centerY = 1.7f + 0.2f * std::sin(time * 2.0f + static_cast<float>(i) * 0.9f);
        const auto place = [&](ed::Vec3 v) {
            v = rotateY(v, spin);
            return ed::Vec3{v.x + crystal.x, v.y + crystal.y, v.z + crystal.z};
        };
        const auto lift = [&](ed::Vec3 v) { return ed::Vec3{v.x, v.y + centerY, v.z}; };

        appendBox(opaque, 0.75f, 0.25f, 0.75f, BoxUv{0.0f, 16.0f, 12.0f, 4.0f, 12.0f},
                  textured ? white : ed::Vec3{0.45f, 0.45f, 0.5f}, true,
                  [&](ed::Vec3 v) {
                      return ed::Vec3{v.x + crystal.x, v.y + crystal.y + 0.25f,
                                      v.z + crystal.z};
                  });
        appendBox(opaque, 0.5f, 0.5f, 0.5f, BoxUv{32.0f, 0.0f, 8.0f, 8.0f, 8.0f},
                  textured ? white : ed::Vec3{0.85f, 0.3f, 0.95f}, false,
                  [&](ed::Vec3 v) {
                      v = scaled(tiltRotate(rotateY(v, spin)), 0.875f);
                      v = scaled(tiltRotate(rotateY(v, spin)), 0.875f);
                      return place(lift(tiltRotate(v)));
                  });
        appendBox(glass, 0.5f, 0.5f, 0.5f, BoxUv{0.0f, 0.0f, 8.0f, 8.0f, 8.0f},
                  textured ? white : ed::Vec3{0.7f, 0.85f, 1.0f}, false,
                  [&](ed::Vec3 v) {
                      v = scaled(tiltRotate(rotateY(v, spin)), 0.875f);
                      return place(lift(tiltRotate(v)));
                  });
        appendBox(glass, 0.5f, 0.5f, 0.5f, BoxUv{0.0f, 0.0f, 8.0f, 8.0f, 8.0f},
                  textured ? white : ed::Vec3{0.7f, 0.85f, 1.0f}, false,
                  [&](ed::Vec3 v) { return place(lift(tiltRotate(v))); });
    }
}

bool rayAabb(ed::Vec3 origin, ed::Vec3 direction, ed::Vec3 low, ed::Vec3 high,
             float& hitDistance) {
    const float o[3] = {origin.x, origin.y, origin.z};
    const float d[3] = {direction.x, direction.y, direction.z};
    const float lo[3] = {low.x, low.y, low.z};
    const float hi[3] = {high.x, high.y, high.z};
    float nearest = 0.0f;
    float farthest = 1.0e9f;
    for (int axis = 0; axis < 3; ++axis) {
        if (std::abs(d[axis]) < 1.0e-8f) {
            if (o[axis] < lo[axis] || o[axis] > hi[axis]) return false;
            continue;
        }
        float t1 = (lo[axis] - o[axis]) / d[axis];
        float t2 = (hi[axis] - o[axis]) / d[axis];
        if (t1 > t2) std::swap(t1, t2);
        nearest = std::max(nearest, t1);
        farthest = std::min(farthest, t2);
        if (nearest > farthest) return false;
    }
    hitDistance = nearest;
    return true;
}

// A chorus plant stands on end stone. When the ground under all of a connected
// plant is gone (mined or blown away), or a stem is cut, what is left hanging
// breaks off. `changed` are the cells that just turned into air.
bool collapseUnsupportedChorus(ChunkMap& chunks, const std::vector<BlockTarget>& changed) {
    std::vector<BlockTarget> visited;
    std::vector<ChunkPosition> touched;
    const auto seen = [&visited](int x, int y, int z) {
        for (const BlockTarget& cell : visited) {
            if (cell.x == x && cell.y == y && cell.z == z) return true;
        }
        return false;
    };
    const auto touch = [&touched](ChunkPosition position) {
        for (const ChunkPosition& known : touched) {
            if (known == position) return;
        }
        touched.push_back(position);
    };
    for (const BlockTarget& origin : changed) {
        for (int face = 0; face < 6; ++face) {
            const int startX = origin.x + FaceDirections[face][0];
            const int startY = origin.y + FaceDirections[face][1];
            const int startZ = origin.z + FaceDirections[face][2];
            if (!ed::isChorus(blockAt(chunks, startX, startY, startZ)) || seen(startX, startY, startZ)) {
                continue;
            }
            std::vector<BlockTarget> plant{{startX, startY, startZ}};
            visited.push_back(plant.front());
            bool rooted = false;
            for (std::size_t i = 0; i < plant.size() && plant.size() < 800; ++i) {
                const BlockTarget cell = plant[i];
                if (blockAt(chunks, cell.x, cell.y - 1, cell.z) == ed::Block::EndStone) rooted = true;
                for (int f = 0; f < 6; ++f) {
                    const int nx = cell.x + FaceDirections[f][0];
                    const int ny = cell.y + FaceDirections[f][1];
                    const int nz = cell.z + FaceDirections[f][2];
                    if (!ed::isChorus(blockAt(chunks, nx, ny, nz)) || seen(nx, ny, nz)) continue;
                    visited.push_back({nx, ny, nz});
                    plant.push_back({nx, ny, nz});
                }
            }
            if (rooted) continue;
            for (const BlockTarget& cell : plant) {
                const int chunkX = floorDivide(cell.x, ed::Chunk::Size);
                const int chunkZ = floorDivide(cell.z, ed::Chunk::Size);
                const auto found = chunks.find({chunkX, chunkZ});
                if (found == chunks.end()) continue;
                found->second.data->set(cell.x - chunkX * ed::Chunk::Size, cell.y,
                                        cell.z - chunkZ * ed::Chunk::Size, ed::Block::Air);
                touch({chunkX, chunkZ});
                touch({chunkX - 1, chunkZ});
                touch({chunkX + 1, chunkZ});
                touch({chunkX, chunkZ - 1});
                touch({chunkX, chunkZ + 1});
            }
        }
    }
    bool ok = true;
    for (const ChunkPosition& position : touched) ok = rebuildChunk(chunks, position.x, position.z) && ok;
    return ok;
}

// Crystal blast: removes end stone around the centre with a ragged edge.
// Obsidian and bedrock survive, like in the real game.
bool explodeAt(ChunkMap& chunks, ed::Vec3 center, float radius) {
    const int minX = static_cast<int>(std::floor(center.x - radius));
    const int maxX = static_cast<int>(std::floor(center.x + radius));
    const int minY = static_cast<int>(std::floor(center.y - radius));
    const int maxY = static_cast<int>(std::floor(center.y + radius));
    const int minZ = static_cast<int>(std::floor(center.z - radius));
    const int maxZ = static_cast<int>(std::floor(center.z + radius));
    std::vector<BlockTarget> removed;
    for (int x = minX; x <= maxX; ++x) {
        for (int y = minY; y <= maxY; ++y) {
            for (int z = minZ; z <= maxZ; ++z) {
                const float dx = static_cast<float>(x) + 0.5f - center.x;
                const float dy = static_cast<float>(y) + 0.5f - center.y;
                const float dz = static_cast<float>(z) + 0.5f - center.z;
                const float jitter = 0.7f + 0.3f * hash01(
                    static_cast<std::uint32_t>(x) * 73856093U
                    ^ static_cast<std::uint32_t>(y) * 19349663U
                    ^ static_cast<std::uint32_t>(z) * 83492791U);
                const float reach = radius * jitter;
                if (dx * dx + dy * dy + dz * dz > reach * reach) continue;
                if (blockAt(chunks, x, y, z) != ed::Block::EndStone) continue;
                const int chunkX = floorDivide(x, ed::Chunk::Size);
                const int chunkZ = floorDivide(z, ed::Chunk::Size);
                const auto found = chunks.find({chunkX, chunkZ});
                if (found == chunks.end()) continue;
                found->second.data->set(x - chunkX * ed::Chunk::Size, y,
                                        z - chunkZ * ed::Chunk::Size, ed::Block::Air);
                removed.push_back({x, y, z});
            }
        }
    }
    // Chorus plants that lost their ground fall apart.
    bool ok = collapseUnsupportedChorus(chunks, removed);
    for (int cz = floorDivide(minZ - 1, ed::Chunk::Size);
         cz <= floorDivide(maxZ + 1, ed::Chunk::Size); ++cz) {
        for (int cx = floorDivide(minX - 1, ed::Chunk::Size);
             cx <= floorDivide(maxX + 1, ed::Chunk::Size); ++cx) {
            ok = rebuildChunk(chunks, cx, cz) && ok;
        }
    }
    return ok;
}

void spawnBurst(std::vector<Burst>& bursts, ed::Vec3 center, std::uint32_t seed,
                std::uint32_t count = 60U) {
    for (std::uint32_t i = 0; i < count; ++i) {
        const std::uint32_t h = mixHash(seed * 2654435761U + i * 40503U + 7U);
        const float theta = hash01(h) * 2.0f * Pi;
        const float cosPhi = hash01(h + 1U) * 2.0f - 1.0f;
        const float sinPhi = std::sqrt(std::max(0.0f, 1.0f - cosPhi * cosPhi));
        const float speed = 2.0f + hash01(h + 2U) * 6.0f;
        bursts.push_back({center,
                          ed::Vec3{std::cos(theta) * sinPhi * speed, cosPhi * speed,
                                   std::sin(theta) * sinPhi * speed},
                          0.0f});
    }
}

// The healing beam: two crossed ribbons between a crystal and the dragon,
// with the texture scrolling along them.
void buildBeamVertices(ed::Vec3 from, ed::Vec3 to, float time, std::vector<Vertex>& out) {
    const float dx = to.x - from.x;
    const float dy = to.y - from.y;
    const float dz = to.z - from.z;
    const float length = std::sqrt(dx * dx + dy * dy + dz * dz);
    if (length < 0.01f) return;
    const ed::Vec3 direction{dx / length, dy / length, dz / length};
    const ed::Vec3 helper = std::fabs(direction.y) > 0.95f ? ed::Vec3{1.0f, 0.0f, 0.0f}
                                                          : ed::Vec3{0.0f, 1.0f, 0.0f};
    ed::Vec3 sideA{direction.y * helper.z - direction.z * helper.y,
                   direction.z * helper.x - direction.x * helper.z,
                   direction.x * helper.y - direction.y * helper.x};
    const float sideLength = std::sqrt(sideA.x * sideA.x + sideA.y * sideA.y + sideA.z * sideA.z);
    sideA = ed::Vec3{sideA.x / sideLength, sideA.y / sideLength, sideA.z / sideLength};
    const ed::Vec3 sideB{direction.y * sideA.z - direction.z * sideA.y,
                         direction.z * sideA.x - direction.x * sideA.z,
                         direction.x * sideA.y - direction.y * sideA.x};
    constexpr float HalfWidth = 0.3f;
    const float v0 = -time * 1.2f;
    const float v1 = v0 + length / 8.0f;
    for (const ed::Vec3& side : {sideA, sideB}) {
        const ed::Vec3 corners[4] = {
            {from.x + side.x * HalfWidth, from.y + side.y * HalfWidth, from.z + side.z * HalfWidth},
            {from.x - side.x * HalfWidth, from.y - side.y * HalfWidth, from.z - side.z * HalfWidth},
            {to.x - side.x * HalfWidth, to.y - side.y * HalfWidth, to.z - side.z * HalfWidth},
            {to.x + side.x * HalfWidth, to.y + side.y * HalfWidth, to.z + side.z * HalfWidth}};
        const float us[4] = {0.0f, 1.0f, 1.0f, 0.0f};
        const float vs[4] = {v0, v0, v1, v1};
        for (int index : VertexOrder) {
            out.push_back({corners[index].x, corners[index].y, corners[index].z,
                           us[index], vs[index], 1.0f, 0.55f, 1.0f});
        }
    }
}

// Same, showing the texture area u0,v0 .. u1,v1.
void appendRectUv(std::vector<Vertex>& out, float left, float bottom, float right, float top,
                  float u0, float v0, float u1, float v1) {
    const float xs[4] = {left, right, right, left};
    const float ys[4] = {bottom, bottom, top, top};
    const float us[4] = {u0, u1, u1, u0};
    const float vs[4] = {v1, v1, v0, v0};
    for (int index : VertexOrder) {
        out.push_back({xs[index], ys[index], 0.0f, us[index], vs[index], 1.0f, 1.0f, 1.0f});
    }
}

// A flat rectangle in screen space (-1..1), used by the boss health bar.
void appendRect(std::vector<Vertex>& out, float left, float bottom, float right, float top,
                float r, float g, float b) {
    const float xs[4] = {left, right, right, left};
    const float ys[4] = {bottom, bottom, top, top};
    for (int index : VertexOrder) {
        out.push_back({xs[index], ys[index], 0.0f, 0.0f, 0.0f, r, g, b});
    }
}

// Right and up vectors that make a flat sprite face the camera.
void billboardAxes(ed::Vec3 forward, ed::Vec3& right, ed::Vec3& up) {
    const float horizontal = std::sqrt(forward.x * forward.x + forward.z * forward.z);
    right = horizontal < 0.0001f ? ed::Vec3{1.0f, 0.0f, 0.0f}
                                 : ed::Vec3{-forward.z / horizontal, 0.0f, forward.x / horizontal};
    up = ed::Vec3{right.y * forward.z - right.z * forward.y,
                  right.z * forward.x - right.x * forward.z,
                  right.x * forward.y - right.y * forward.x};
}

// A camera-facing square of half-size `half` around `centre`, showing the
// texture area u0,v0 .. u1,v1.
void appendBillboard(std::vector<Vertex>& out, ed::Vec3 centre, ed::Vec3 right, ed::Vec3 up,
                     float half, float u0, float v0, float u1, float v1,
                     float r, float g, float b) {
    const ed::Vec3 corners[4] = {
        {centre.x - (right.x + up.x) * half, centre.y - (right.y + up.y) * half,
         centre.z - (right.z + up.z) * half},
        {centre.x + (right.x - up.x) * half, centre.y + (right.y - up.y) * half,
         centre.z + (right.z - up.z) * half},
        {centre.x + (right.x + up.x) * half, centre.y + (right.y + up.y) * half,
         centre.z + (right.z + up.z) * half},
        {centre.x - (right.x - up.x) * half, centre.y - (right.y - up.y) * half,
         centre.z - (right.z - up.z) * half}};
    const float us[4] = {u0, u1, u1, u0};
    const float vs[4] = {v1, v1, v0, v0};
    for (int index : VertexOrder) {
        out.push_back({corners[index].x, corners[index].y, corners[index].z,
                       us[index], vs[index], r, g, b});
    }
}

// Opens a gateway: its bedrock frame and portal block go into the chunks that
// are loaded (the others get them when they are generated).
bool placeGatewayStructures(ChunkMap& chunks, int index, std::uint64_t seed) {
    std::vector<ChunkPosition> touched;
    const auto touch = [&touched](ChunkPosition position) {
        for (const ChunkPosition& known : touched) {
            if (known == position) return;
        }
        touched.push_back(position);
    };
    const ed::GatewayInfo gateways[2] = {ed::World::gatewayMain(index),
                                         ed::World::gatewayExit(index, seed)};
    for (const ed::GatewayInfo& gateway : gateways) {
        for (const ed::GatewayBlock& entry : ed::World::gatewayBlocks(gateway)) {
            const int chunkX = floorDivide(entry.x, ed::Chunk::Size);
            const int chunkZ = floorDivide(entry.z, ed::Chunk::Size);
            const auto found = chunks.find({chunkX, chunkZ});
            if (found == chunks.end()) continue;
            found->second.data->set(entry.x - chunkX * ed::Chunk::Size, entry.y,
                                    entry.z - chunkZ * ed::Chunk::Size, entry.block);
            touch({chunkX, chunkZ});
            touch({chunkX - 1, chunkZ});
            touch({chunkX + 1, chunkZ});
            touch({chunkX, chunkZ - 1});
            touch({chunkX, chunkZ + 1});
        }
    }
    bool ok = true;
    for (const ChunkPosition& position : touched) ok = rebuildChunk(chunks, position.x, position.z) && ok;
    return ok;
}

// The portal block of a gateway: a slightly larger translucent cube that pulses.
void appendGatewayCube(std::vector<Vertex>& out, const ed::GatewayInfo& gate, float time) {
    const float pulse = 0.75f + 0.25f * std::sin(time * 2.0f + static_cast<float>(gate.x) * 0.3f);
    constexpr float Grow = 0.002f;
    for (int face = 0; face < 6; ++face) {
        for (int index : VertexOrder) {
            out.push_back({static_cast<float>(gate.x) - Grow + FaceCorners[face][index][0] * (1.0f + 2.0f * Grow),
                           static_cast<float>(gate.y) - Grow + FaceCorners[face][index][1] * (1.0f + 2.0f * Grow),
                           static_cast<float>(gate.z) - Grow + FaceCorners[face][index][2] * (1.0f + 2.0f * Grow),
                           0.8f, 0.0f, 0.1f + 0.35f * pulse, 0.12f * pulse, 0.3f + 0.6f * pulse});
        }
    }
}

// The beam of light rising from a gateway: two crossed ribbons, brightest at the
// bottom. The first coordinate of each vertex carries its opacity.
void appendGatewayBeam(std::vector<Vertex>& out, const ed::GatewayInfo& gate, float time) {
    const float centreX = static_cast<float>(gate.x) + 0.5f;
    const float centreZ = static_cast<float>(gate.z) + 0.5f;
    const float bottom = static_cast<float>(gate.y) + 3.0f;
    const float top = bottom + 280.0f;
    const float half = 0.28f + 0.04f * std::sin(time * 3.0f + static_cast<float>(gate.x));
    for (int plane = 0; plane < 2; ++plane) {
        const float ax = plane == 0 ? half : 0.0f;
        const float az = plane == 0 ? 0.0f : half;
        const float xs[4] = {centreX - ax, centreX + ax, centreX + ax, centreX - ax};
        const float zs[4] = {centreZ - az, centreZ + az, centreZ + az, centreZ - az};
        const float ys[4] = {bottom, bottom, top, top};
        const float alphas[4] = {0.6f, 0.6f, 0.2f, 0.2f};
        for (int index : VertexOrder) {
            out.push_back({xs[index], ys[index], zs[index], alphas[index], 0.0f, 0.85f, 0.55f, 1.0f});
        }
    }
}

// The gateway beam like the beacon's: a square column of the given radius whose
// texture scrolls upwards. (The caller tints it purple.)
void appendGatewayPrism(std::vector<Vertex>& out, const ed::GatewayInfo& gate, float time,
                        float radius, float r, float g, float b) {
    const float centreX = static_cast<float>(gate.x) + 0.5f;
    const float centreZ = static_cast<float>(gate.z) + 0.5f;
    const float bottom = static_cast<float>(gate.y) + 3.0f;
    const float height = 280.0f;
    const float scroll = time * 2.0f - std::floor(time * 2.0f);
    const float v0 = -scroll;
    const float v1 = v0 + height * 1.667f;
    const float cornersX[4] = {centreX - radius, centreX + radius, centreX + radius, centreX - radius};
    const float cornersZ[4] = {centreZ - radius, centreZ - radius, centreZ + radius, centreZ + radius};
    for (int side = 0; side < 4; ++side) {
        const int next = (side + 1) % 4;
        const float xs[4] = {cornersX[side], cornersX[next], cornersX[next], cornersX[side]};
        const float zs[4] = {cornersZ[side], cornersZ[next], cornersZ[next], cornersZ[side]};
        const float ys[4] = {bottom, bottom, bottom + height, bottom + height};
        const float us[4] = {0.0f, 1.0f, 1.0f, 0.0f};
        const float vs[4] = {v0, v0, v1, v1};
        for (int index : VertexOrder) {
            out.push_back({xs[index], ys[index], zs[index], us[index], vs[index], r, g, b});
        }
    }
}

void buildBurstVertices(const std::vector<Burst>& bursts, ed::Vec3 forward,
                        std::vector<Vertex>& out) {
    const float horizontal = std::sqrt(forward.x * forward.x + forward.z * forward.z);
    const ed::Vec3 right = horizontal < 0.0001f
        ? ed::Vec3{1.0f, 0.0f, 0.0f}
        : ed::Vec3{-forward.z / horizontal, 0.0f, forward.x / horizontal};
    const ed::Vec3 up{right.y * forward.z - right.z * forward.y,
                      right.z * forward.x - right.x * forward.z,
                      right.x * forward.y - right.y * forward.x};
    for (const Burst& burst : bursts) {
        const float life = burst.age / BurstLife;
        const float size = 0.3f * (1.0f - life);
        const ed::Vec3 tint{1.0f - 0.4f * life, 0.65f - 0.35f * life, 0.2f + 0.2f * life};
        const ed::Vec3 corners[4] = {
            {burst.position.x - right.x * size - up.x * size,
             burst.position.y - right.y * size - up.y * size,
             burst.position.z - right.z * size - up.z * size},
            {burst.position.x - right.x * size + up.x * size,
             burst.position.y - right.y * size + up.y * size,
             burst.position.z - right.z * size + up.z * size},
            {burst.position.x + right.x * size + up.x * size,
             burst.position.y + right.y * size + up.y * size,
             burst.position.z + right.z * size + up.z * size},
            {burst.position.x + right.x * size - up.x * size,
             burst.position.y + right.y * size - up.y * size,
             burst.position.z + right.z * size - up.z * size},
        };
        for (int index : VertexOrder) {
            out.push_back({corners[index].x, corners[index].y, corners[index].z,
                           0.0f, 0.0f, tint.x, tint.y, tint.z});
        }
    }
}

}

int main() {
    if (glfwInit() != GLFW_TRUE) {
        std::cerr << "Could not initialize GLFW\n";
        return 1;
    }
    glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 3);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 3);
    glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);
    GLFWwindow* window = glfwCreateWindow(1100, 700, "Mini Voxel - The End", nullptr, nullptr);
    if (window == nullptr) {
        std::cerr << "Could not create the End window\n";
        glfwTerminate();
        return 1;
    }
    glfwMakeContextCurrent(window);
    glfwSwapInterval(1);
    if (glewInit() != GLEW_OK) {
        std::cerr << "Could not initialize GLEW\n";
        glfwDestroyWindow(window);
        glfwTerminate();
        return 1;
    }
    glGetError();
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
uniform sampler2D mask;      // dragon_exploding.png: its alpha is a dissolve pattern
uniform float dissolve;      // 0 = solid ... 1 = everything gone
uniform float alphaScale;    // makes textured beams fainter (mode 4)
uniform int alphaPass;       // 0 = everything, 1 = only opaque texels, 2 = only translucent ones
uniform int useTexture;
out vec4 color;
void main() {
    vec4 texel = (useTexture == 1 || useTexture == 4) ? texture(atlas, textureUv) : vec4(1.0);
    if (dissolve > 0.0 && texture(mask, textureUv).a < dissolve) discard;
    float fogAmount = clamp((fogDistance - fogStart) / max(fogEnd - fogStart, 0.001),
                            0.0, 1.0);
    if (useTexture == 4) {
        // Textured beams (gateway): the texture tinted, not faded by the fog.
        color = vec4(texel.rgb * vertexTint, texel.a * alphaScale);
        return;
    }
    if (useTexture == 3) {
        // Gateway beams: like the rays, but never faded by the fog, so they show from far away.
        color = vec4(vertexTint, textureUv.x);
        return;
    }
    if (useTexture == 2) {
        // Light rays: the colour is the tint, the u coordinate carries the opacity.
        color = vec4(vertexTint * (1.0 - fogAmount), textureUv.x);
        return;
    }
    if (useTexture == 1) {
        if (alphaPass == 1 && texel.a < 0.99) discard;
        if (alphaPass == 2 && texel.a >= 0.99) discard;
    }
    color = vec4(mix(texel.rgb * vertexTint, fogColor, fogAmount), texel.a);
})";
    const GLuint program = createProgram(vertexShader, fragmentShader);
    if (program == 0) {
        glfwDestroyWindow(window);
        glfwTerminate();
        return 1;
    }
    const GLuint atlas = loadTextureAtlas(END_ATLAS_PATH);
    if (atlas == 0) {
        glDeleteProgram(program);
        glfwDestroyWindow(window);
        glfwTerminate();
        return 1;
    }

    // Crystal skin (optional): without it the crystals are drawn in plain colours.
    const GLuint crystalTexture = ed::loadPngTexture(END_CRYSTAL_TEXTURE_PATH);
    if (crystalTexture == 0) {
        std::cerr << "End crystals will be drawn without a texture\n";
    }

    // Dragon skin, glowing eyes and healing beam (all optional).
    const std::string dragonDirectory = END_DRAGON_TEXTURE_DIR;
    const GLuint dragonTexture = ed::loadPngTexture((dragonDirectory + "/dragon.png").c_str());
    const GLuint dragonEyesTexture =
        dragonTexture != 0 ? ed::loadPngTexture((dragonDirectory + "/dragon_eyes.png").c_str(), false) : 0;
    const GLuint beamTexture = ed::loadPngTexture(END_CRYSTAL_BEAM_TEXTURE_PATH, true);
    const GLuint gatewayBeamTexture = ed::loadPngTexture(END_GATEWAY_BEAM_TEXTURE_PATH, true);
    // The bitmap font for on-screen text (ascii.png).
    ed::BitmapFont font;
    GLuint fontTexture = 0;
    {
        std::vector<unsigned char> fontPixels;
        int fontWidth = 0;
        int fontHeight = 0;
        if (ed::readPngRgba(END_FONT_PATH, fontPixels, fontWidth, fontHeight)) {
            if (font.build(fontPixels, fontWidth, fontHeight)) {
                fontTexture = ed::createTextureRgba(fontPixels.data(), fontWidth, fontHeight);
            } else {
                std::cerr << "ascii.png must be a square sheet of 16x16 glyph cells\n";
            }
        } else {
            std::cerr << "There will be no text on screen without ascii.png\n";
        }
    }
    // The boss health bar: background and progress strip (sizes are read from the pictures).
    int barWidth = 0;
    int barHeight = 0;
    const std::string barDirectory = END_BOSS_BAR_DIR;
    const GLuint barBackgroundTexture =
        ed::loadPngTexture((barDirectory + "/purple_background.png").c_str(), false, &barWidth, &barHeight);
    const GLuint barProgressTexture =
        ed::loadPngTexture((barDirectory + "/purple_progress.png").c_str());
    const GLuint dragonExplodingTexture =
        dragonTexture != 0 ? ed::loadPngTexture((dragonDirectory + "/dragon_exploding.png").c_str()) : 0;
    // Fireball sprite, and the eight breath-cloud frames (generic_0 .. generic_7).
    const GLuint fireballTexture =
        ed::loadPngTexture((dragonDirectory + "/dragon_fireball.png").c_str());
    std::vector<std::string> breathPaths;
    for (int i = 0; i < ed::BreathFrames; ++i) {
        breathPaths.push_back(dragonDirectory + "/generic_" + std::to_string(i) + ".png");
    }
    const GLuint breathTexture = ed::loadPngStrip(breathPaths);
    // Shulker skin and its bullet (optional).
    const std::string shulkerDirectory = END_SHULKER_TEXTURE_DIR;
    const GLuint shulkerTexture = ed::loadPngTexture((shulkerDirectory + "/shulker.png").c_str());
    const GLuint sparkTexture = ed::loadPngTexture((shulkerDirectory + "/spark.png").c_str());
    if (shulkerTexture == 0) std::cerr << "Shulkers will be drawn without a texture\n";

    // Enderman skin and glowing eyes (optional).
    const std::string endermanDirectory = END_ENDERMAN_TEXTURE_DIR;
    const GLuint endermanTexture =
        ed::loadPngTexture((endermanDirectory + "/enderman.png").c_str());
    const GLuint endermanEyesTexture =
        endermanTexture != 0 ? ed::loadPngTexture((endermanDirectory + "/enderman_eyes.png").c_str()) : 0;
    if (endermanTexture == 0) {
        std::cerr << "Endermen will be drawn without a texture\n";
    }
    if (dragonTexture == 0) {
        std::cerr << "The Ender Dragon will be drawn without a texture\n";
    } else {
        std::cout << (dragonExplodingTexture != 0
                          ? "Dragon death effect: dragon_exploding.png loaded\n"
                          : "Dragon death effect: dragon_exploding.png NOT loaded (no dissolve)\n");
    }

    // Sounds (optional): MINI_VOXEL_MASTER_VOLUME=0..1 sets the volume.
    float masterVolume = 0.35f;
    if (const char* volumeText = std::getenv("MINI_VOXEL_MASTER_VOLUME")) {
        char* volumeEnd = nullptr;
        const float parsedVolume = std::strtof(volumeText, &volumeEnd);
        if (volumeEnd != volumeText && *volumeEnd == '\0' && std::isfinite(parsedVolume)) {
            masterVolume = std::clamp(parsedVolume, 0.0f, 1.0f);
        }
    }
    ed::SoundPlayer sounds;
    sounds.initialize(END_AUDIO_DIR, masterVolume);

    Application application;
    glfwSetWindowUserPointer(window, &application);
    glfwSetCursorPosCallback(window, mouseCallback);
    glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_DISABLED);

    constexpr std::uint64_t Seed = ChestWorldSeed;
    const ed::SpawnPoint spawn = ed::World::findSpawnPoint(Seed);
    const ed::Vec3 spawnPosition{static_cast<float>(spawn.x) + 0.5f,
                                 static_cast<float>(spawn.y) + 0.02f,
                                 static_cast<float>(spawn.z) + 0.5f};
    ed::Player player(spawnPosition);
    ChunkMap chunks;
    std::vector<ChunkPosition> pendingChunkLoads;
    ChunkPositionSet dirtyChunks;
    std::future<std::shared_ptr<const ed::EndCityPlan>> citySearch;
    int lastChunkX = std::numeric_limits<int>::max();
    int lastChunkZ = std::numeric_limits<int>::max();
    GLuint playerVao = 0;
    GLuint playerVbo = 0;
    RenderChunk crackMesh;
    std::vector<Vertex> playerVertices;
    const ed::FogColor sky = ed::World::skyColor();
    bool failed = false;
    int displayedCrackStage = -1;
    BlockTarget displayedCrackTarget{};
    bool hasDisplayedCrackTarget = false;
    double previousTime = glfwGetTime();

    std::vector<Crystal> crystals;
    for (const ed::Pillar& tower : ed::World::pillars()) {
        crystals.push_back(Crystal{static_cast<float>(tower.x) + 0.5f,
                                   static_cast<float>(tower.crystalY()),
                                   static_cast<float>(tower.z) + 0.5f, true});
    }
    std::vector<Burst> bursts;
    std::vector<Vertex> crystalOpaqueVertices;
    std::vector<Vertex> crystalGlassVertices;
    std::vector<Vertex> burstVertices;
    RenderChunk crystalOpaqueMesh;
    RenderChunk crystalGlassMesh;
    RenderChunk burstMesh;
    bool previousBreakButtonDown = false;
    std::uint32_t explosionCounter = 0;
    ChestManager chests;
    Inventory playerInventory;
    std::string lootMessage;
    float lootMessageTimer = 0.0f;
    bool previousOpenButtonDown = false;

    // End chests live in worlds/end/chests.dat: loaded now, saved every 5 minutes and on exit.
    const std::filesystem::path endWorldDirectory(END_WORLD_DIR);
    {
        std::string chestError;
        if (!loadChests(endWorldDirectory, chests, chestError)) {
            std::cerr << "End chests not loaded: " << chestError << '\n';
            std::error_code ignored;
            std::filesystem::rename(endWorldDirectory / "chests.dat",
                                    endWorldDirectory / "chests.dat.broken", ignored);
            chests.clear();
        } else {
            std::cout << "End chests loaded: " << chests.all().size() << '\n';
        }
    }
    // The rest of the End's progress: changed blocks, inventory, position, fight, ...
    ed::WorldEdits worldEdits;
    ed::EndPlayerState endSaved;
    {
        const auto keepBroken = [&](const char* name) {
            std::error_code ignored;
            std::filesystem::rename(endWorldDirectory / name,
                                    endWorldDirectory / (std::string(name) + ".broken"), ignored);
        };
        std::string loadError;
        if (!ed::loadBlockEdits(endWorldDirectory, worldEdits, loadError)) {
            std::cerr << "End blocks not loaded: " << loadError << '\n';
            keepBroken("end_blocks.dat");
            worldEdits.clear();
        } else if (worldEdits.editCount() > 0) {
            std::cout << "End blocks loaded: " << worldEdits.editCount() << " changes\n";
        }
        loadError.clear();
        if (!ed::loadEndPlayer(endWorldDirectory, endSaved, loadError)) {
            std::cerr << "End player not loaded: " << loadError << '\n';
            keepBroken("end_player.dat");
            endSaved = ed::EndPlayerState{};
        }
        loadError.clear();
        ItemStack carriedOnLoad;
        if (!loadInventory(endWorldDirectory, playerInventory, carriedOnLoad, loadError)) {
            std::cerr << "End inventory not loaded: " << loadError << '\n';
            keepBroken("player_inventory.dat");
            playerInventory = Inventory{};
        }
        if (endSaved.found) {
            if (endSaved.position.y >= VoidRespawnY) player.teleport(endSaved.position);
            application.yaw = endSaved.yaw;
            application.pitch = endSaved.pitch;
            for (std::size_t i = 0; i < crystals.size() && i < 32; ++i) {
                if (((endSaved.destroyedCrystals >> i) & 1U) != 0U) crystals[i].alive = false;
            }
            std::cout << "End world loaded\n";
        }
    }
    constexpr float AutosaveSeconds = 300.0f;
    float autosaveTimer = 0.0f;
    const auto saveEndWorld = [&]() {
        std::string saveError;
        if (!saveChests(endWorldDirectory, chests, saveError)) {
            std::cerr << "Could not save End chests: " << saveError << '\n';
        }
    };
    // A chest nobody has opened has no contents yet: give it its loot (the same as opening it).
    const auto ensureChestLoot = [&](int x, int y, int z) {
        if (chests.find(x, y, z) != nullptr) return;
        ChestState& chest = chests.open(x, y, z);
        const auto loot = ed::generateChestLoot(x, y, z, Seed);
        for (std::size_t i = 0; i < loot.size(); ++i) {
            chest.slots[i] = ItemStack{
                Block::Air, loot[i].count, ToolType::None, 0,
                craftItemForLoot(loot[i].item), ArmorType::None};
        }
    };

    // Gateways: none until the dragon dies. END_GATEWAYS=1 opens all twenty at once.
    int gatewaysOpen = std::max(endSaved.gatewaysOpen,
                                std::getenv("END_GATEWAYS") != nullptr ? ed::World::GatewayCount : 0);
    float gatewayCooldown = 0.0f;
    bool flying = endSaved.found && endSaved.flying;
    bool flyKeyDown = false;
    bool cityTeleportKeyDown = false;
    std::vector<ed::GatewayInfo> ringGateways;
    std::vector<ed::GatewayInfo> islandGateways;
    for (int i = 0; i < ed::World::GatewayCount; ++i) {
        ringGateways.push_back(ed::World::gatewayMain(i));
        islandGateways.push_back(ed::World::gatewayExit(i, Seed));
    }
    std::vector<Vertex> gatewayCubeVertices;
    std::vector<Vertex> gatewayBeamVertices;
    std::vector<Vertex> gatewayGlowVertices;
    RenderChunk gatewayCubeMesh;
    RenderChunk gatewayBeamMesh;
    RenderChunk gatewayGlowMesh;
    if (std::getenv("END_GATEWAYS") != nullptr) {
        std::cout << "END_GATEWAYS: all gateways are open (press F to fly up to one)\n";
    }
    std::cout << "Press B to teleport to the nearest End City\n";

    ed::EntityManager entities;
    // Saving: a chunk is only compared with its generated version when it changed since it was made.
    std::unordered_map<ChunkPosition, std::uint64_t, ChunkPositionHash> pristineHashes;
    const auto recordChunkEdits = [&](const ChunkPosition& position, const ed::Chunk& chunk) {
        const auto known = pristineHashes.find(position);
        if (known != pristineHashes.end() && known->second == ed::chunkFingerprint(chunk)) {
            worldEdits.forget(position.x, position.z);
            return;
        }
        ed::Chunk pristine(position.x, position.z);
        ed::World::generateChunkData(pristine, Seed, gatewaysOpen);
        worldEdits.record(chunk, pristine);
    };
    std::set<std::array<int, 3>> killedShulkers(endSaved.killedShulkers.begin(),
                                                endSaved.killedShulkers.end());
    const auto saveEndAll = [&]() {
        saveEndWorld();   // chests
        std::string saveError;
        for (const auto& entry : chunks) recordChunkEdits(entry.first, *entry.second.data);
        if (!ed::saveBlockEdits(endWorldDirectory, worldEdits, saveError)) {
            std::cerr << "Could not save End blocks: " << saveError << '\n';
        }
        saveError.clear();
        if (!saveInventory(endWorldDirectory, playerInventory, ItemStack{}, saveError)) {
            std::cerr << "Could not save the End inventory: " << saveError << '\n';
        }
        saveError.clear();
        ed::EndPlayerState state;
        state.found = true;
        state.position = player.position();
        state.yaw = application.yaw;
        state.pitch = application.pitch;
        state.flying = flying;
        state.gatewaysOpen = gatewaysOpen;
        for (std::size_t i = 0; i < crystals.size() && i < 32; ++i) {
            if (!crystals[i].alive) state.destroyedCrystals |= 1U << i;
        }
        state.killedShulkers.assign(killedShulkers.begin(), killedShulkers.end());
        if (!ed::saveEndPlayer(endWorldDirectory, state, saveError)) {
            std::cerr << "Could not save the End player: " << saveError << '\n';
        }
    };
    // Shulkers: the Sentry spots of the cities near the player wait here until their chunk exists.
    std::vector<std::array<int, 3>> pendingShulkers;
    std::vector<std::array<int, 4>> pendingHeads;   // x, y, z, facing
    std::set<std::pair<int, int>> shulkerCities;
    float shulkerScanTimer = 0.0f;
    // A shulker bullet makes you float for a short while.
    constexpr float LevitationSeconds = 2.5f;
    constexpr float LevitationSpeed = 1.2f;   // blocks per second
    float levitationTime = 0.0f;
    // A defeated dragon stays defeated; a living one starts again.
    const bool dragonDefeated = endSaved.found && endSaved.gatewaysOpen > 0;
    ed::EnderDragon* dragon = dragonDefeated
        ? nullptr
        : &entities.spawn<ed::EnderDragon>(ed::Vec3{50.0f, 95.0f, 0.0f}, Seed);

    // A few endermen strolling about the island.
    for (int i = 0; i < 4; ++i) {
        const float angle = 0.9f + static_cast<float>(i) * 1.7f;
        const float radius = 20.0f + static_cast<float>(i) * 5.0f;
        const int x = static_cast<int>(std::lround(std::cos(angle) * radius));
        const int z = static_cast<int>(std::lround(std::sin(angle) * radius));
        const int surface = ed::World::surfaceHeightAt(x, z, Seed);
        if (surface < 0) continue;
        entities.spawn<ed::Enderman>(
            ed::Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(surface) + 1.0f,
                     static_cast<float>(z) + 0.5f},
            Seed + 31U * static_cast<std::uint64_t>(i) + 1U);
    }
    std::vector<Vertex> dragonVertices;
    std::vector<Vertex> beamVertices;
    std::vector<Vertex> hudVertices;
    RenderChunk dragonMesh;
    RenderChunk rayMesh;
    RenderChunk fireballMesh;
    RenderChunk endermanMesh;
    RenderChunk shulkerMesh;
    RenderChunk dragonHeadMesh;
    std::vector<Vertex> dragonHeadVertices;
    RenderChunk bulletMesh;
    std::vector<Vertex> shulkerVertices;
    std::vector<Vertex> bulletVertices;
    std::vector<Vertex> endermanVertices;
    RenderChunk puffMesh;
    std::vector<Vertex> fireballVertices;
    std::vector<Vertex> puffVertices;
    std::vector<Vertex> rayVertices;
    RenderChunk beamMesh;
    RenderChunk hudMesh;
    float dragonFlapCycles = 0.0f;
    float dragonGrowlTimer = 6.0f;
    ed::DragonPhase dragonPreviousPhase = ed::DragonPhase::Circling;
    bool dragonDeathStarted = false;

    // END_DEMO=1: after 5 s every crystal blows up, the dragon drops to half
    // health, lands on the podium next to you and dies. Handy to see the whole
    // fight without being able to reach the towers.
    const bool demoMode = std::getenv("END_DEMO") != nullptr;
    float demoTime = 0.0f;
    float demoPerchedTime = 0.0f;
    int demoStage = 0;
    // END_FIREBALL=1: a fireball lands near you every 4 seconds, to look at it.
    const bool fireballDemo = std::getenv("END_FIREBALL") != nullptr;
    float fireballDemoTimer = 2.0f;
    if (demoMode) {
        std::cout << "END_DEMO: in 5 seconds the crystals explode, then the dragon lands and dies\n";
    }

    while (glfwWindowShouldClose(window) == GLFW_FALSE) {
        glfwPollEvents();
        if (glfwGetKey(window, GLFW_KEY_ESCAPE) == GLFW_PRESS) {
            glfwSetWindowShouldClose(window, GLFW_TRUE);
        }
        const bool thirdPersonToggle = glfwGetKey(window, GLFW_KEY_F5) == GLFW_PRESS;
        if (thirdPersonToggle && !application.thirdPersonToggleDown) {
            application.firstPerson = !application.firstPerson;
        }
        application.thirdPersonToggleDown = thirdPersonToggle;
        const bool flyKey = glfwGetKey(window, GLFW_KEY_F) == GLFW_PRESS;
        if (flyKey && !flyKeyDown) {
            flying = !flying;
            std::cout << (flying ? "Flying on: Space up, Ctrl down, Shift faster\n" : "Flying off\n");
        }
        flyKeyDown = flyKey;
        const bool cityTeleportKey = glfwGetKey(window, GLFW_KEY_B) == GLFW_PRESS;
        if (cityTeleportKey && !cityTeleportKeyDown && !citySearch.valid()) {
            const ed::Vec3 position = player.position();
            const int searchX = static_cast<int>(std::floor(position.x));
            const int searchZ = static_cast<int>(std::floor(position.z));
            citySearch = std::async(std::launch::async, [searchX, searchZ] {
                return ed::EndCity::nearestCity(searchX, searchZ, Seed);
            });
            std::cout << "Searching for the nearest End City...\n";
        }
        cityTeleportKeyDown = cityTeleportKey;
        if (citySearch.valid()
            && citySearch.wait_for(std::chrono::milliseconds(0)) == std::future_status::ready) {
            const auto city = citySearch.get();
            if (city && !city->pieces.empty()) {
                int floorX = 0;
                int floorY = 0;
                int floorZ = 0;
                ed::EndCity::toWorld(city->pieces.front(), 4, 0, 4,
                                     floorX, floorY, floorZ);
                player.teleport(ed::Vec3{static_cast<float>(floorX) + 0.5f,
                                         static_cast<float>(floorY) + 1.02f,
                                         static_cast<float>(floorZ) + 0.5f});
                gatewayCooldown = 0.0f;
                application.breakProgress = 0.0f;
                application.hasBreakTarget = false;
                std::cout << "Teleported to End City at "
                          << city->x << ", " << city->z << '\n';
            } else {
                std::cout << "No End City found within 16 structure cells\n";
            }
        }
        const double currentTime = glfwGetTime();
        const float deltaTime = static_cast<float>(
            std::clamp(currentTime - previousTime, 0.0, 0.05));
        previousTime = currentTime;
        lootMessageTimer = std::max(0.0f, lootMessageTimer - deltaTime);
        autosaveTimer += deltaTime;
        if (autosaveTimer >= AutosaveSeconds) {
            autosaveTimer = 0.0f;
            saveEndAll();
        }

        // Stream chunks around the player: keep the ones still in range,
        // drop the far ones, generate the missing ones.
        const ed::Vec3 position = player.position();
        const int centerX = floorDivide(static_cast<int>(std::floor(position.x)),
                                        ed::Chunk::Size);
        const int centerZ = floorDivide(static_cast<int>(std::floor(position.z)),
                                        ed::Chunk::Size);
        if (centerX != lastChunkX || centerZ != lastChunkZ) {
            for (auto it = chunks.begin(); it != chunks.end();) {
                if (std::abs(it->first.x - centerX) > ViewDistanceChunks
                    || std::abs(it->first.z - centerZ) > ViewDistanceChunks) {
                    dirtyChunks.erase(it->first);
                    recordChunkEdits(it->first, *it->second.data);
                    pristineHashes.erase(it->first);
                    destroyMesh(it->second);
                    it = chunks.erase(it);
                } else {
                    ++it;
                }
            }
            pendingChunkLoads.clear();
            for (int z = centerZ - ViewDistanceChunks; z <= centerZ + ViewDistanceChunks; ++z) {
                for (int x = centerX - ViewDistanceChunks; x <= centerX + ViewDistanceChunks; ++x) {
                    if (chunks.find({x, z}) != chunks.end()) continue;
                    pendingChunkLoads.push_back({x, z});
                }
            }
            std::sort(pendingChunkLoads.begin(), pendingChunkLoads.end(),
                      [centerX, centerZ](ChunkPosition a, ChunkPosition b) {
                const int ax = a.x - centerX;
                const int az = a.z - centerZ;
                const int bx = b.x - centerX;
                const int bz = b.z - centerZ;
                return ax * ax + az * az < bx * bx + bz * bz;
            });
            for (const auto& entry : chunks) {
                dirtyChunks.insert(entry.first);
            }
            lastChunkX = centerX;
            lastChunkZ = centerZ;
        }

        for (int loaded = 0;
             loaded < ChunkGenerationBudgetPerFrame && !pendingChunkLoads.empty();
             ++loaded) {
            const ChunkPosition requested = pendingChunkLoads.front();
            pendingChunkLoads.erase(pendingChunkLoads.begin());
            if (chunks.find(requested) != chunks.end()) continue;

            RenderChunk chunk;
            chunk.data = std::make_unique<ed::Chunk>(requested.x, requested.z);
            ed::World::generateChunkData(*chunk.data, Seed, gatewaysOpen);
            pristineHashes[requested] = ed::chunkFingerprint(*chunk.data);
            worldEdits.apply(*chunk.data);
            chunks.emplace(requested, std::move(chunk));
            dirtyChunks.insert(requested);
            constexpr int NeighborOffsets[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
            for (const auto& offset : NeighborOffsets) {
                const ChunkPosition neighbor{requested.x + offset[0], requested.z + offset[1]};
                if (chunks.find(neighbor) != chunks.end()) dirtyChunks.insert(neighbor);
            }
        }

        for (int uploaded = 0;
             uploaded < ChunkMeshBudgetPerFrame && !dirtyChunks.empty();
             ++uploaded) {
            const auto nearest = std::min_element(
                dirtyChunks.begin(), dirtyChunks.end(),
                [centerX, centerZ](ChunkPosition a, ChunkPosition b) {
                    const int ax = a.x - centerX;
                    const int az = a.z - centerZ;
                    const int bx = b.x - centerX;
                    const int bz = b.z - centerZ;
                    return ax * ax + az * az < bx * bx + bz * bz;
                });
            const ChunkPosition dirty = *nearest;
            dirtyChunks.erase(nearest);
            const auto found = chunks.find(dirty);
            if (found == chunks.end()) continue;
            if (!uploadChunk(found->second, buildChunkVertices(chunks, dirty.x, dirty.z))) {
                std::cerr << "Could not upload End chunk mesh\n";
                failed = true;
                break;
            }
        }
        if (failed) break;

        ed::PlayerInput input;
        input.forward = (glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS ? 1.0f : 0.0f)
            - (glfwGetKey(window, GLFW_KEY_S) == GLFW_PRESS ? 1.0f : 0.0f);
        input.sideways = (glfwGetKey(window, GLFW_KEY_D) == GLFW_PRESS ? 1.0f : 0.0f)
            - (glfwGetKey(window, GLFW_KEY_A) == GLFW_PRESS ? 1.0f : 0.0f);
        input.jump = glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS;
        input.sprint = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
        const auto solidAt = [&](int x, int y, int z) {
            const int chunkX = floorDivide(x, ed::Chunk::Size);
            const int chunkZ = floorDivide(z, ed::Chunk::Size);
            if (chunks.find({chunkX, chunkZ}) == chunks.end()) return true;
            return ed::isSolidBlock(blockAt(chunks, x, y, z));
        };
        // The player walks through the empty half of slabs and stairs: they are not whole blocks
        // for him. Their boxes are tested separately (and he steps up onto them).
        const auto playerSolidAt = [&](int x, int y, int z) {
            if (!solidAt(x, y, z)) return false;
            return !ed::isPartialBlock(blockAt(chunks, x, y, z));
        };
        player.setCellBoxQuery([&](int x, int y, int z, ed::CellBox* boxes) {
            return ed::partialBoxes(blockAt(chunks, x, y, z), boxes);
        });
        player.setLadderQuery([&](int x, int y, int z) {
            return ed::isLadder(blockAt(chunks, x, y, z));
        });
        if (flying) {
            // Creative-style flight: no gravity, one axis at a time so it slides along walls.
            const float yawRadians = application.yaw * Pi / 180.0f;
            const float flySpeed = input.sprint ? 30.0f : 12.0f;
            float wishX = std::cos(yawRadians) * input.forward - std::sin(yawRadians) * input.sideways;
            float wishZ = std::sin(yawRadians) * input.forward + std::cos(yawRadians) * input.sideways;
            const float wishLength = std::sqrt(wishX * wishX + wishZ * wishZ);
            if (wishLength > 1.0f) {
                wishX /= wishLength;
                wishZ /= wishLength;
            }
            const float rise = (input.jump ? 1.0f : 0.0f)
                - (glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS ? 1.0f : 0.0f);
            ed::Vec3 at = player.position();
            const float moves[3] = {wishX * flySpeed * deltaTime, rise * flySpeed * deltaTime,
                                    wishZ * flySpeed * deltaTime};
            for (int axis = 0; axis < 3; ++axis) {
                ed::Vec3 next = at;
                if (axis == 0) next.x += moves[0];
                else if (axis == 1) next.y += moves[1];
                else next.z += moves[2];
                if (ed::boxFree(next, ed::Player::Width, ed::Player::Height, solidAt)) at = next;
            }
            player.teleport(at);
        } else {
            player.update(input, deltaTime, application.yaw, playerSolidAt, false);
        }
        if (player.position().y < VoidRespawnY) player.teleport(spawnPosition);

        // Stepping into a gateway's portal block takes you to the other end.
        gatewayCooldown = std::max(0.0f, gatewayCooldown - deltaTime);
        if (gatewayCooldown <= 0.0f && gatewaysOpen > 0) {
            const ed::Vec3 body = player.position();
            const int cellX = static_cast<int>(std::floor(body.x));
            const int cellY = static_cast<int>(std::floor(body.y + 0.9f));
            const int cellZ = static_cast<int>(std::floor(body.z));
            const int open = std::min(gatewaysOpen, ed::World::GatewayCount);
            for (int i = 0; i < open; ++i) {
                const ed::GatewayInfo& ringGate = ringGateways[static_cast<std::size_t>(i)];
                const ed::GatewayInfo& islandGate = islandGateways[static_cast<std::size_t>(i)];
                const bool inRing = ringGate.x == cellX && ringGate.z == cellZ
                    && (cellY == ringGate.y || cellY == ringGate.y + 1);
                const bool inIsland = islandGate.x == cellX && islandGate.z == cellZ
                    && (cellY == islandGate.y || cellY == islandGate.y + 1);
                if (!inRing && !inIsland) continue;
                const ed::SpawnPoint landing = inRing ? ed::World::gatewayLanding(i, Seed)
                                                      : ed::World::gatewayReturn(i);
                player.teleport(ed::Vec3{static_cast<float>(landing.x) + 0.5f,
                                         static_cast<float>(landing.y),
                                         static_cast<float>(landing.z) + 0.5f});
                gatewayCooldown = 2.0f;
                application.breakProgress = 0.0f;
                application.hasBreakTarget = false;
                std::cout << (inRing ? "Through the gateway: an island far out in the void\n"
                                     : "Back through the gateway\n");
                break;
            }
        }

        const ed::Vec3 feet = player.position();
        const float yawRadians = application.yaw * Pi / 180.0f;
        const float pitchRadians = application.pitch * Pi / 180.0f;
        const ed::Vec3 viewDirection{
            std::cos(yawRadians) * std::cos(pitchRadians),
            std::sin(pitchRadians),
            std::sin(yawRadians) * std::cos(pitchRadians)
        };
        ed::Vec3 eye{feet.x, feet.y + ed::Player::EyeHeight, feet.z};
        if (demoMode && dragon != nullptr) {
            demoTime += deltaTime;
            if (demoStage == 0 && demoTime >= 5.0f) {
                demoStage = 1;
                for (Crystal& crystal : crystals) {
                    if (!crystal.alive) continue;
                    crystal.alive = false;
                    spawnBurst(bursts, ed::Vec3{crystal.x, crystal.y + 1.0f, crystal.z},
                               ++explosionCounter);
                    sounds.play(ed::Sound::CrystalExplosion, 0.5f);
                }
                dragon->debugSetHealth(ed::EnderDragon::MaxHealth * 0.5f);
                dragon->debugLandNow();
            } else if (demoStage == 1) {
                if (dragon->phase() == ed::DragonPhase::Perched) demoPerchedTime += deltaTime;
                if (demoPerchedTime >= 3.0f || demoTime >= 50.0f) {
                    demoStage = 2;
                    dragon->debugSetHealth(0.0f);
                }
            }
        }

        if (fireballDemo) {
            fireballDemoTimer -= deltaTime;
            if (fireballDemoTimer <= 0.0f) {
                fireballDemoTimer = 4.0f;
                entities.spawn<ed::DragonFireball>(
                    ed::Vec3{feet.x + 28.0f, feet.y + 26.0f, feet.z + 14.0f},
                    ed::Vec3{feet.x + 7.0f, feet.y - 0.5f, feet.z + 3.0f});
            }
        }

        // The creatures think: the dragon looks at the player and the crystals.
        ed::EntityContext context;
        context.playerPosition = ed::Vec3{feet.x, feet.y + 1.0f, feet.z};
        context.islandCentre = ed::Vec3{0.0f, 0.0f, 0.0f};
        context.isSolid = solidAt;
        context.playerEye = eye;
        context.playerLook = viewDirection;
        context.perchPoint = ed::Vec3{0.0f, static_cast<float>(ed::World::IslandTop) + 4.6f, 0.0f};
        std::vector<std::size_t> crystalOfContext;
        for (std::size_t i = 0; i < crystals.size(); ++i) {
            if (!crystals[i].alive) continue;
            context.crystalPositions.push_back(
                ed::Vec3{crystals[i].x, crystals[i].y + 1.7f, crystals[i].z});
            crystalOfContext.push_back(i);
        }
        entities.update(deltaTime, context);

        // Shulkers appear at the Sentry spots of the End Cities you come near.
        shulkerScanTimer -= deltaTime;
        if (shulkerScanTimer <= 0.0f) {
            shulkerScanTimer = 1.5f;
            const int playerX = static_cast<int>(std::floor(feet.x));
            const int playerZ = static_cast<int>(std::floor(feet.z));
            if (static_cast<long long>(playerX) * playerX + static_cast<long long>(playerZ) * playerZ
                >= 900LL * 900LL) {
                const int cellX = floorDivide(playerX, ed::EndCity::CellSize);
                const int cellZ = floorDivide(playerZ, ed::EndCity::CellSize);
                for (int dz = -1; dz <= 1; ++dz) {
                    for (int dx = -1; dx <= 1; ++dx) {
                        const auto plan = ed::EndCity::planInCell(cellX + dx, cellZ + dz, Seed);
                        if (!plan || shulkerCities.count({cellX + dx, cellZ + dz}) > 0) continue;
                        if (playerX < plan->minX - 96 || playerX > plan->maxX + 96
                            || playerZ < plan->minZ - 96 || playerZ > plan->maxZ + 96) {
                            continue;
                        }
                        shulkerCities.insert({cellX + dx, cellZ + dz});
                        for (const ed::EndCityMarkerWorld& marker : ed::EndCity::markers(*plan)) {
                            if (marker.kind == ed::MarkerSentry) {
                                pendingShulkers.push_back({marker.x, marker.y, marker.z});
                            }
                            if (marker.kind == ed::MarkerDragonHead) {
                                pendingHeads.push_back({marker.x, marker.y, marker.z, marker.data});
                            }
                        }
                    }
                }
            }
        }
        for (std::size_t i = 0; i < pendingShulkers.size();) {
            const std::array<int, 3> spot = pendingShulkers[i];
            if (chunks.find({floorDivide(spot[0], ed::Chunk::Size),
                             floorDivide(spot[2], ed::Chunk::Size)}) == chunks.end()) {
                ++i;
                continue;
            }
            const auto realSolid = [&](int x, int y, int z) {
                return ed::isSolidBlock(blockAt(chunks, x, y, z));
            };
            if (!realSolid(spot[0], spot[1], spot[2]) && killedShulkers.count(spot) == 0) {
                entities.spawn<ed::Shulker>(spot[0], spot[1], spot[2],
                                            ed::Shulker::chooseAttach(realSolid, spot[0], spot[1], spot[2]),
                                            Seed);
            }
            pendingShulkers.erase(pendingShulkers.begin() + static_cast<std::ptrdiff_t>(i));
        }

        for (std::size_t i = 0; i < pendingHeads.size();) {
            const std::array<int, 4> spot = pendingHeads[i];
            if (chunks.find({floorDivide(spot[0], ed::Chunk::Size),
                             floorDivide(spot[2], ed::Chunk::Size)}) == chunks.end()) {
                ++i;
                continue;
            }
            entities.spawn<ed::DragonHeadBlock>(spot[0], spot[1], spot[2], spot[3]);
            pendingHeads.erase(pendingHeads.begin() + static_cast<std::ptrdiff_t>(i));
        }

        // Shulker sounds (quieter the farther away) and bullets that reached the player.
        entities.forEach<ed::Shulker>([&](ed::Shulker& shell) {
            const ed::ShulkerEvents shulkerEvents = shell.takeEvents();
            const ed::Vec3 at = shell.position();
            const float away = std::sqrt((at.x - eye.x) * (at.x - eye.x) + (at.y - eye.y) * (at.y - eye.y)
                                         + (at.z - eye.z) * (at.z - eye.z));
            const float hearing = std::clamp(1.0f - away / 40.0f, 0.0f, 1.0f);
            if (shulkerEvents.teleport) sounds.play(ed::Sound::EndermanPortal, std::max(0.3f, hearing));
            if (shulkerEvents.open) sounds.play(ed::Sound::ShulkerOpen, hearing);
            if (shulkerEvents.close) sounds.play(ed::Sound::ShulkerClose, hearing);
            if (shulkerEvents.shoot) sounds.play(ed::Sound::ShulkerShoot, hearing);
            if (shulkerEvents.ambient) sounds.play(ed::Sound::ShulkerAmbient, hearing);
            if (shulkerEvents.hurt) sounds.play(ed::Sound::ShulkerHurt, std::max(0.4f, hearing));
            if (shulkerEvents.hurtClosed) sounds.play(ed::Sound::ShulkerHurtClosed, std::max(0.4f, hearing));
            if (shulkerEvents.death) {
                sounds.play(ed::Sound::ShulkerDeath, std::max(0.4f, hearing));
                killedShulkers.insert({shell.homeX(), shell.homeY(), shell.homeZ()});
            }
        });
        entities.forEach<ed::ShulkerBullet>([&](ed::ShulkerBullet& bullet) {
            if (bullet.takeHit()) {
                levitationTime = LevitationSeconds;
                lootMessage = "Levitation";
                lootMessageTimer = 1.5f;
            }
        });
        if (levitationTime > 0.0f && !flying) {
            levitationTime = std::max(0.0f, levitationTime - deltaTime);
            ed::Vec3 risen = player.position();
            risen.y += LevitationSpeed * deltaTime;
            if (ed::boxFree(risen, ed::Player::Width, ed::Player::Height, solidAt)) {
                player.teleport(risen);
            } else {
                levitationTime = 0.0f;   // the head hit a ceiling
            }
        }

        // A fireball landing: a thud, quieter the farther away it is.
        entities.forEach<ed::DragonFireball>([&](ed::DragonFireball& ball) {
            ed::Vec3 landed;
            if (!ball.takeImpact(landed)) return;
            const float away = std::sqrt((landed.x - feet.x) * (landed.x - feet.x)
                                         + (landed.y - feet.y) * (landed.y - feet.y)
                                         + (landed.z - feet.z) * (landed.z - feet.z));
            sounds.play(ed::Sound::CrystalExplosion, std::clamp(0.6f - away / 150.0f, 0.1f, 0.6f));
        });

        // Enderman sounds: quieter the farther away it is.
        entities.forEach<ed::Enderman>([&](ed::Enderman& man) {
            const ed::EndermanEvents ev = man.takeEvents();
            const auto hearingAt = [&](ed::Vec3 spot) {
                const float away = std::sqrt((spot.x - feet.x) * (spot.x - feet.x)
                                             + (spot.y - feet.y) * (spot.y - feet.y)
                                             + (spot.z - feet.z) * (spot.z - feet.z));
                return std::clamp(1.0f - away / 64.0f, 0.0f, 1.0f);
            };
            const float hearing = hearingAt(man.position());
            if (ev.idle) sounds.play(ed::Sound::EndermanIdle, hearing);
            if (ev.stare) sounds.play(ed::Sound::EndermanStare, std::max(0.6f, hearing));
            if (ev.scream) sounds.play(ed::Sound::EndermanScream, hearing);
            if (ev.hurt && !ev.death) sounds.play(ed::Sound::EndermanHit, std::max(0.4f, hearing));
            if (ev.death) sounds.play(ed::Sound::EndermanDeath, std::max(0.5f, hearing));
            if (ev.teleport) {
                sounds.play(ed::Sound::EndermanPortal, hearingAt(ev.from));
                sounds.play(ed::Sound::EndermanPortal, hearingAt(ev.to));
            }
        });

        // Dragon sounds: wings once per flap, growls when it attacks or lands and
        // now and then, a cry when it dies. Quieter the farther away it is.
        if (dragon != nullptr) {
            const ed::Vec3 at = dragon->position();
            const float away = std::sqrt((at.x - feet.x) * (at.x - feet.x)
                                         + (at.y - feet.y) * (at.y - feet.y)
                                         + (at.z - feet.z) * (at.z - feet.z));
            const float hearing = std::clamp(1.0f - away / 140.0f, 0.0f, 1.0f);
            const float cycles = std::floor(dragon->flapPhase() / (2.0f * Pi));
            if (cycles > dragonFlapCycles) sounds.play(ed::Sound::DragonWings, 0.9f * hearing);
            dragonFlapCycles = cycles;
            const ed::DragonPhase nowPhase = dragon->phase();
            if (nowPhase != dragonPreviousPhase) {
                if (nowPhase == ed::DragonPhase::Charging || nowPhase == ed::DragonPhase::Landing) {
                    sounds.play(ed::Sound::DragonGrowl, hearing);
                }
                dragonPreviousPhase = nowPhase;
            }
            if (dragon->deathAnimating() && !dragonDeathStarted) {
                dragonDeathStarted = true;
                sounds.play(ed::Sound::DragonDeath, 1.0f);
                std::cout << "The Ender Dragon is dying\n";
            }
            if (dragon->takeFireEvent()) sounds.play(ed::Sound::DragonGrowl, std::max(0.4f, hearing));
            dragonGrowlTimer -= deltaTime;
            if (dragonGrowlTimer <= 0.0f) {
                dragonGrowlTimer = 9.0f + 8.0f * hash01(++explosionCounter);
                if (nowPhase != ed::DragonPhase::Dying) {
                    sounds.play(ed::Sound::DragonGrowl, 0.7f * hearing);
                }
            }
        }
        int healingCrystalIndex = -1;
        if (dragon != nullptr && dragon->healingCrystal() >= 0
            && static_cast<std::size_t>(dragon->healingCrystal()) < crystalOfContext.size()) {
            healingCrystalIndex = static_cast<int>(
                crystalOfContext[static_cast<std::size_t>(dragon->healingCrystal())]);
        }
        if (dragon != nullptr && dragon->removable()) {
            std::cout << "The Ender Dragon has been defeated!\n";
            if (gatewaysOpen < 1) {
                gatewaysOpen = 1;
                if (!placeGatewayStructures(chunks, 0, Seed)) {
                    std::cerr << "Could not update the chunks around the gateway\n";
                    failed = true;
                }
                std::cout << "A gateway has opened in the void (press F to fly to it)\n";
            }
            dragon = nullptr;
            entities.removeFinished();
        }
        entities.removeFinished();   // spent fireballs and clouds

        BlockTarget aimedBlock{};
        float blockDistance = 1000.0f;
        bool hasAimedBlock = raycastBlock(chunks, eye, viewDirection, 6.0f, aimedBlock,
                                          blockDistance);
        const bool breakButtonDown =
            glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_LEFT) == GLFW_PRESS;
        const bool clicked = breakButtonDown && !previousBreakButtonDown;
        previousBreakButtonDown = breakButtonDown;
        const bool openButtonDown =
            glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS;
        const bool chestClicked = openButtonDown && !previousOpenButtonDown;
        previousOpenButtonDown = openButtonDown;

        // A crystal in front of every block is hit instead of the block:
        // one click and it explodes.
        int aimedCrystal = -1;
        float crystalDistance = CrystalReach + 1.0f;
        for (std::size_t i = 0; i < crystals.size(); ++i) {
            if (!crystals[i].alive) continue;
            float hit = 0.0f;
            const ed::Vec3 low{crystals[i].x - 1.0f, crystals[i].y, crystals[i].z - 1.0f};
            const ed::Vec3 high{crystals[i].x + 1.0f, crystals[i].y + 2.0f,
                                crystals[i].z + 1.0f};
            if (rayAabb(eye, viewDirection, low, high, hit) && hit <= CrystalReach
                && hit < crystalDistance) {
                crystalDistance = hit;
                aimedCrystal = static_cast<int>(i);
            }
        }
        if (aimedCrystal >= 0 && crystalDistance < blockDistance) {
            hasAimedBlock = false;
            if (clicked) {
                Crystal& crystal = crystals[static_cast<std::size_t>(aimedCrystal)];
                crystal.alive = false;
                if (dragon != nullptr && aimedCrystal == healingCrystalIndex) {
                    dragon->crystalBlast();
                }
                const ed::Vec3 blast{crystal.x, crystal.y + 1.0f, crystal.z};
                if (!explodeAt(chunks, blast, ExplosionRadius)) {
                    std::cerr << "Could not update End chunks after an explosion\n";
                    failed = true;
                }
                spawnBurst(bursts, blast, ++explosionCounter);
                // One of the explosion sounds, quieter the farther away it is.
                const float dx = blast.x - eye.x;
                const float dy = blast.y - eye.y;
                const float dz = blast.z - eye.z;
                const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                sounds.play(ed::Sound::CrystalExplosion,
                            std::clamp(1.0f - distance / 60.0f, 0.15f, 1.0f));
            }
        }

        // Endermen: hold the button to hit the one in front of everything else.
        {
            ed::Enderman* aimedMan = nullptr;
            float manDistance = DragonReach + 1.0f;
            entities.forEach<ed::Enderman>([&](ed::Enderman& man) {
                float hit = 0.0f;
                if (man.raycast(eye, viewDirection, DragonReach, hit) && hit < manDistance) {
                    manDistance = hit;
                    aimedMan = &man;
                }
            });
            if (aimedMan != nullptr && manDistance < blockDistance
                && (aimedCrystal < 0 || manDistance < crystalDistance)) {
                hasAimedBlock = false;
                if (breakButtonDown && aimedMan->damage(3.0f)) {
                    const ed::Vec3 spot{eye.x + viewDirection.x * manDistance,
                                        eye.y + viewDirection.y * manDistance,
                                        eye.z + viewDirection.z * manDistance};
                    spawnBurst(bursts, spot, ++explosionCounter, 10U);
                }
            }
        }

        // Shulkers: hold the button to hit the one in front of everything else.
        {
            ed::Shulker* aimedShell = nullptr;
            float shellDistance = DragonReach + 1.0f;
            entities.forEach<ed::Shulker>([&](ed::Shulker& shell) {
                float hit = 0.0f;
                if (shell.raycast(eye, viewDirection, DragonReach, hit) && hit < shellDistance) {
                    shellDistance = hit;
                    aimedShell = &shell;
                }
            });
            if (aimedShell != nullptr && shellDistance < blockDistance
                && (aimedCrystal < 0 || shellDistance < crystalDistance)) {
                hasAimedBlock = false;
                if (breakButtonDown) aimedShell->damage(3.0f);
            }
        }

        // Shulker bullets can be knocked out of the air.
        if (breakButtonDown) {
            ed::ShulkerBullet* knocked = nullptr;
            float knockedDistance = DragonReach + 1.0f;
            entities.forEach<ed::ShulkerBullet>([&](ed::ShulkerBullet& bullet) {
                float hit = 0.0f;
                if (bullet.raycast(eye, viewDirection, DragonReach, hit) && hit < knockedDistance) {
                    knockedDistance = hit;
                    knocked = &bullet;
                }
            });
            if (knocked != nullptr && knockedDistance < blockDistance) {
                const ed::Vec3 spot{eye.x + viewDirection.x * knockedDistance,
                                    eye.y + viewDirection.y * knockedDistance,
                                    eye.z + viewDirection.z * knockedDistance};
                knocked->pop();
                spawnBurst(bursts, spot, ++explosionCounter, 6U);
            }
        }

        // The dragon: hold the button to hit it while it is in front of everything else.
        if (dragon != nullptr) {
            float dragonDistance = 0.0f;
            bool headHit = false;
            if (dragon->raycast(eye, viewDirection, DragonReach, dragonDistance, headHit)
                && dragonDistance < blockDistance
                && (aimedCrystal < 0 || dragonDistance < crystalDistance)) {
                hasAimedBlock = false;
                if (breakButtonDown && dragon->damage(3.0f, headHit)) {
                    sounds.play(ed::Sound::DragonHit, 1.0f);
                    const ed::Vec3 spot{eye.x + viewDirection.x * dragonDistance,
                                        eye.y + viewDirection.y * dragonDistance,
                                        eye.z + viewDirection.z * dragonDistance};
                    spawnBurst(bursts, spot, ++explosionCounter, 14U);
                }
            }
        }
        if (chestClicked && hasAimedBlock
            && blockAt(chunks, aimedBlock.x, aimedBlock.y, aimedBlock.z) == ed::Block::Chest) {
            const bool chestWasKnown =
                chests.find(aimedBlock.x, aimedBlock.y, aimedBlock.z) != nullptr;
            ChestState& chest = chests.open(aimedBlock.x, aimedBlock.y, aimedBlock.z);
            if (!chestWasKnown) {
                const auto loot = ed::generateChestLoot(
                    aimedBlock.x, aimedBlock.y, aimedBlock.z, Seed);
                for (std::size_t i = 0; i < loot.size(); ++i) {
                    chest.slots[i] = ItemStack{
                        Block::Air, loot[i].count, ToolType::None, 0,
                        craftItemForLoot(loot[i].item), ArmorType::None};
                }
            }

            std::ostringstream message;
            message << "Loot: ";
            bool collectedAny = false;
            for (std::size_t i = 0; i < ChestSlotCount; ++i) {
                const ItemStack before = chest.slots[i];
                if (before.empty()) continue;
                chestQuickMoveOut(chest, i, playerInventory);
                const int collected = before.count - chest.slots[i].count;
                if (collected <= 0) continue;
                if (collectedAny) message << ", ";
                message << itemDisplayName(before) << " x" << collected;
                collectedAny = true;
            }
            if (collectedAny) {
                lootMessage = message.str();
                lootMessageTimer = 5.0f;
                std::cout << lootMessage << '\n';
            } else if (chestWasKnown && std::all_of(
                           chest.slots.begin(), chest.slots.end(),
                           [](const ItemStack& stack) { return stack.empty(); })) {
                lootMessage = "This chest is empty";
                lootMessageTimer = 3.0f;
                std::cout << lootMessage << '\n';
            } else {
                lootMessage = "Inventory full; chest loot remains";
                lootMessageTimer = 3.0f;
                std::cout << lootMessage << '\n';
            }
        }
        float currentBreakDuration = -1.0f;
        if (hasAimedBlock) {
            currentBreakDuration = breakDuration(
                blockAt(chunks, aimedBlock.x, aimedBlock.y, aimedBlock.z));
        }
        if (!breakButtonDown || !hasAimedBlock || currentBreakDuration < 0.0f) {
            application.breakProgress = 0.0f;
            application.hasBreakTarget = false;
        } else {
            if (!application.hasBreakTarget || !(application.breakTarget == aimedBlock)) {
                application.breakTarget = aimedBlock;
                application.breakProgress = 0.0f;
                application.hasBreakTarget = true;
            }
            application.breakProgress += deltaTime;
            if (application.breakProgress >= currentBreakDuration) {
                const int chunkX = floorDivide(aimedBlock.x, ed::Chunk::Size);
                const int chunkZ = floorDivide(aimedBlock.z, ed::Chunk::Size);
                const auto chunkIt = chunks.find({chunkX, chunkZ});
                if (chunkIt != chunks.end()) {
                    bool chestBlocked = false;
                    if (blockAt(chunks, aimedBlock.x, aimedBlock.y, aimedBlock.z) == ed::Block::Chest) {
                        ensureChestLoot(aimedBlock.x, aimedBlock.y, aimedBlock.z);
                        if (chests.canRelease(aimedBlock.x, aimedBlock.y, aimedBlock.z, playerInventory)) {
                            chests.release(aimedBlock.x, aimedBlock.y, aimedBlock.z, playerInventory);
                        } else {
                            chestBlocked = true;
                            lootMessage = "Inventory full; make room to break the chest";
                            lootMessageTimer = 3.0f;
                        }
                    }
                    const int localX = aimedBlock.x - chunkX * ed::Chunk::Size;
                    const int localZ = aimedBlock.z - chunkZ * ed::Chunk::Size;
                    if (!chestBlocked && chunkIt->second.data->set(localX, aimedBlock.y, localZ,
                                                  ed::Block::Air)) {
                        // Only this chunk and the neighbours it touches change.
                        bool ok = rebuildChunk(chunks, chunkX, chunkZ);
                        if (localX == 0) ok = rebuildChunk(chunks, chunkX - 1, chunkZ) && ok;
                        if (localX == ed::Chunk::Size - 1) ok = rebuildChunk(chunks, chunkX + 1, chunkZ) && ok;
                        if (localZ == 0) ok = rebuildChunk(chunks, chunkX, chunkZ - 1) && ok;
                        if (localZ == ed::Chunk::Size - 1) ok = rebuildChunk(chunks, chunkX, chunkZ + 1) && ok;
                        // Mining the end stone under a chorus plant, or a stem, brings the rest down.
                        ok = collapseUnsupportedChorus(chunks, {aimedBlock}) && ok;
                        if (!ok) {
                            std::cerr << "Could not update End chunk after mining\n";
                            failed = true;
                        }
                    }
                }
                application.breakProgress = 0.0f;
                application.hasBreakTarget = false;
            }
        }
        if (failed) break;

        int crackStage = -1;
        if (application.hasBreakTarget && currentBreakDuration > 0.0f) {
            crackStage = std::clamp(
                static_cast<int>(application.breakProgress / currentBreakDuration * 10.0f),
                0, 9);
        }
        if (crackStage >= 0) {
            if (!hasDisplayedCrackTarget || !(displayedCrackTarget == application.breakTarget)
                || displayedCrackStage != crackStage) {
                if (!uploadChunk(crackMesh,
                                 buildCrackVertices(chunks, application.breakTarget, crackStage))) {
                    std::cerr << "Could not upload End block damage overlay\n";
                    failed = true;
                    break;
                }
                displayedCrackStage = crackStage;
                displayedCrackTarget = application.breakTarget;
                hasDisplayedCrackTarget = true;
            }
        } else {
            displayedCrackStage = -1;
            hasDisplayedCrackTarget = false;
        }

        ed::Vec3 target{
            eye.x + viewDirection.x * 10.0f,
            eye.y + viewDirection.y * 10.0f,
            eye.z + viewDirection.z * 10.0f
        };
        if (!application.firstPerson) {
            const ed::Vec3 focus{feet.x, feet.y + 0.95f, feet.z};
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
        // The void fades into the sky colour, so far islands dissolve into it.
        const float fogStart = 24.0f;
        const float fogEnd = static_cast<float>(ViewDistanceChunks * 16) - 8.0f;
        glClearColor(sky.r, sky.g, sky.b, 1.0f);
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
        glUseProgram(program);
        const Mat4 projection = Mat4::perspective(
            70.0f * Pi / 180.0f,
            height > 0 ? static_cast<float>(width) / static_cast<float>(height) : 1.0f,
            0.05f, 250.0f);
        glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                           projection.value.data());
        glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE,
                           view.value.data());
        glUniform1i(glGetUniformLocation(program, "atlas"), 0);
        glUniform1i(glGetUniformLocation(program, "mask"), 1);
        glUniform1f(glGetUniformLocation(program, "alphaScale"), 1.0f);
        glUniform1f(glGetUniformLocation(program, "dissolve"), 0.0f);
        glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
        glUniform3f(glGetUniformLocation(program, "fogColor"), sky.r, sky.g, sky.b);
        glUniform1f(glGetUniformLocation(program, "fogStart"), fogStart);
        glUniform1f(glGetUniformLocation(program, "fogEnd"), fogEnd);
        glActiveTexture(GL_TEXTURE0);
        glBindTexture(GL_TEXTURE_2D, atlas);
        glUniform1i(glGetUniformLocation(program, "alphaPass"), 1);
        for (const auto& entry : chunks) {
            if (entry.second.vao == 0 || entry.second.vertexCount == 0) continue;
            glBindVertexArray(entry.second.vao);
            glDrawArrays(GL_TRIANGLES, 0, entry.second.vertexCount);
        }
        // Stained glass: the translucent texels, blended over everything drawn so far.
        glUniform1i(glGetUniformLocation(program, "alphaPass"), 2);
        glEnable(GL_BLEND);
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
        glDepthMask(GL_FALSE);
        for (const auto& entry : chunks) {
            if (entry.second.vao == 0 || entry.second.vertexCount == 0) continue;
            glBindVertexArray(entry.second.vao);
            glDrawArrays(GL_TRIANGLES, 0, entry.second.vertexCount);
        }
        glDepthMask(GL_TRUE);
        glDisable(GL_BLEND);
        glUniform1i(glGetUniformLocation(program, "alphaPass"), 0);
        if (crackStage >= 0 && crackMesh.vao != 0) {
            glEnable(GL_BLEND);
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
            glDepthMask(GL_FALSE);
            glBindVertexArray(crackMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, crackMesh.vertexCount);
            glDepthMask(GL_TRUE);
            glDisable(GL_BLEND);
        }

        // End crystals: opaque parts first, then the glass with blending.
        crystalOpaqueVertices.clear();
        crystalGlassVertices.clear();
        buildCrystalVertices(crystals, static_cast<float>(currentTime),
                             crystalTexture != 0, crystalOpaqueVertices,
                             crystalGlassVertices);
        if (!crystalOpaqueVertices.empty()) {
            if (!uploadChunk(crystalOpaqueMesh, crystalOpaqueVertices)) {
                std::cerr << "Could not upload the opaque End crystal mesh\n";
                failed = true;
                break;
            }
            if (!uploadChunk(crystalGlassMesh, crystalGlassVertices)) {
                std::cerr << "Could not upload the glass End crystal mesh\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"),
                        crystalTexture != 0 ? 1 : 0);
            if (crystalTexture != 0) glBindTexture(GL_TEXTURE_2D, crystalTexture);
            glBindVertexArray(crystalOpaqueMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, crystalOpaqueMesh.vertexCount);
            glEnable(GL_BLEND);
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
            glDepthMask(GL_FALSE);
            glBindVertexArray(crystalGlassMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, crystalGlassMesh.vertexCount);
            glDepthMask(GL_TRUE);
            glDisable(GL_BLEND);
        }

        // Explosion debris.
        for (Burst& burst : bursts) {
            burst.age += deltaTime;
            burst.velocity.y -= 9.0f * deltaTime;
            burst.position.x += burst.velocity.x * deltaTime;
            burst.position.y += burst.velocity.y * deltaTime;
            burst.position.z += burst.velocity.z * deltaTime;
        }
        bursts.erase(std::remove_if(bursts.begin(), bursts.end(),
                                    [](const Burst& burst) { return burst.age >= BurstLife; }),
                     bursts.end());
        if (!bursts.empty()) {
            burstVertices.clear();
            buildBurstVertices(bursts, viewDirection, burstVertices);
            if (!uploadChunk(burstMesh, burstVertices)) {
                std::cerr << "Could not upload explosion debris\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), 0);
            glBindVertexArray(burstMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, burstMesh.vertexCount);
        }

        // The Ender Dragon, then its glowing eyes on top (additive).
        if (dragon != nullptr) {
            dragonVertices.clear();
            ed::buildEnderDragonVertices(*dragon, dragonTexture != 0, dragonVertices);
            if (!uploadChunk(dragonMesh, dragonVertices)) {
                std::cerr << "Could not upload the Ender Dragon mesh\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), dragonTexture != 0 ? 1 : 0);
            // Dying: the skin dissolves away following the noise in dragon_exploding.png.
            if (dragon->deathAnimating() && dragonExplodingTexture != 0) {
                glActiveTexture(GL_TEXTURE1);
                glBindTexture(GL_TEXTURE_2D, dragonExplodingTexture);
                glActiveTexture(GL_TEXTURE0);
                // Starts at 25% so the first holes show right away.
                glUniform1f(glGetUniformLocation(program, "dissolve"),
                            std::min(1.0f, 0.25f + 0.75f * dragon->dyingProgress()));
            }
            if (dragonTexture != 0) glBindTexture(GL_TEXTURE_2D, dragonTexture);
            glBindVertexArray(dragonMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, dragonMesh.vertexCount);
            if (dragonEyesTexture != 0) {
                glEnable(GL_BLEND);
                glBlendFunc(GL_ONE, GL_ONE);
                glDepthFunc(GL_LEQUAL);
                glDepthMask(GL_FALSE);
                glBindTexture(GL_TEXTURE_2D, dragonEyesTexture);
                glDrawArrays(GL_TRIANGLES, 0, dragonMesh.vertexCount);
                glDepthMask(GL_TRUE);
                glDepthFunc(GL_LESS);
                glDisable(GL_BLEND);
            }
        }

        glUniform1f(glGetUniformLocation(program, "dissolve"), 0.0f);

        // Gateways: a pulsing portal block and a beam of light reaching the sky.
        if (gatewaysOpen > 0) {
            gatewayCubeVertices.clear();
            gatewayBeamVertices.clear();
            gatewayGlowVertices.clear();
            const float now = static_cast<float>(currentTime);
            const int open = std::min(gatewaysOpen, ed::World::GatewayCount);
            for (int i = 0; i < open; ++i) {
                for (const ed::GatewayInfo* gate : {&ringGateways[static_cast<std::size_t>(i)],
                                                    &islandGateways[static_cast<std::size_t>(i)]}) {
                    const float dx = static_cast<float>(gate->x) + 0.5f - feet.x;
                    const float dz = static_cast<float>(gate->z) + 0.5f - feet.z;
                    const float flat = dx * dx + dz * dz;
                    if (flat > 400.0f * 400.0f) continue;
                    if (gatewayBeamTexture != 0) {
                        // Purple, like the original (a dye colour), a little brightened.
                        appendGatewayPrism(gatewayGlowVertices, *gate, now, 0.175f, 0.68f, 0.25f, 0.9f);
                        appendGatewayPrism(gatewayBeamVertices, *gate, now, 0.15f, 0.68f, 0.25f, 0.9f);
                    } else {
                        appendGatewayBeam(gatewayBeamVertices, *gate, now);
                    }
                    if (flat < 160.0f * 160.0f) {
                        appendGatewayCube(gatewayCubeVertices, *gate, now);
                        appendGatewayCube(gatewayCubeVertices, ed::GatewayInfo{gate->x, gate->y + 1, gate->z}, now);
                    }
                }
            }
            glEnable(GL_BLEND);
            glDepthMask(GL_FALSE);
            if (!gatewayCubeVertices.empty()) {
                if (!uploadChunk(gatewayCubeMesh, gatewayCubeVertices)) {
                    std::cerr << "Could not upload the gateway blocks\n";
                    failed = true;
                    break;
                }
                glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                glUniform1i(glGetUniformLocation(program, "useTexture"), 2);
                glBindVertexArray(gatewayCubeMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, gatewayCubeMesh.vertexCount);
            }
            if (gatewayBeamTexture != 0) {
                // The textured beam: a faint wider glow first, then the beam itself.
                glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                glUniform1i(glGetUniformLocation(program, "useTexture"), 4);
                glBindTexture(GL_TEXTURE_2D, gatewayBeamTexture);
                if (!gatewayGlowVertices.empty()) {
                    if (!uploadChunk(gatewayGlowMesh, gatewayGlowVertices)) {
                        std::cerr << "Could not upload the gateway glow\n";
                        failed = true;
                        break;
                    }
                    glUniform1f(glGetUniformLocation(program, "alphaScale"), 0.25f);
                    glBindVertexArray(gatewayGlowMesh.vao);
                    glDrawArrays(GL_TRIANGLES, 0, gatewayGlowMesh.vertexCount);
                }
                if (!gatewayBeamVertices.empty()) {
                    if (!uploadChunk(gatewayBeamMesh, gatewayBeamVertices)) {
                        std::cerr << "Could not upload the gateway beams\n";
                        failed = true;
                        break;
                    }
                    glUniform1f(glGetUniformLocation(program, "alphaScale"), 1.0f);
                    glBindVertexArray(gatewayBeamMesh.vao);
                    glDrawArrays(GL_TRIANGLES, 0, gatewayBeamMesh.vertexCount);
                }
            } else if (!gatewayBeamVertices.empty()) {
                if (!uploadChunk(gatewayBeamMesh, gatewayBeamVertices)) {
                    std::cerr << "Could not upload the gateway beams\n";
                    failed = true;
                    break;
                }
                glBlendFunc(GL_SRC_ALPHA, GL_ONE);
                glUniform1i(glGetUniformLocation(program, "useTexture"), 3);
                glBindVertexArray(gatewayBeamMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, gatewayBeamMesh.vertexCount);
            }
            glDepthMask(GL_TRUE);
            glDisable(GL_BLEND);
        }

        // Endermen, then their glowing eyes on top (additive).
        endermanVertices.clear();
        entities.forEach<ed::Enderman>([&](ed::Enderman& man) {
            ed::buildEndermanVertices(man, endermanTexture != 0, endermanVertices);
        });
        if (!endermanVertices.empty()) {
            if (!uploadChunk(endermanMesh, endermanVertices)) {
                std::cerr << "Could not upload the endermen\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), endermanTexture != 0 ? 1 : 0);
            if (endermanTexture != 0) glBindTexture(GL_TEXTURE_2D, endermanTexture);
            glBindVertexArray(endermanMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, endermanMesh.vertexCount);
            if (endermanEyesTexture != 0) {
                glEnable(GL_BLEND);
                glBlendFunc(GL_ONE, GL_ONE);
                glDepthFunc(GL_LEQUAL);
                glDepthMask(GL_FALSE);
                glBindTexture(GL_TEXTURE_2D, endermanEyesTexture);
                glDrawArrays(GL_TRIANGLES, 0, endermanMesh.vertexCount);
                glDepthMask(GL_TRUE);
                glDepthFunc(GL_LESS);
                glDisable(GL_BLEND);
            }
        }

        // Shulkers (own skin) and their bullets (translucent sparks).
        shulkerVertices.clear();
        entities.forEach<ed::Shulker>([&](ed::Shulker& shell) {
            ed::buildShulkerVertices(shell, shulkerTexture != 0, shulkerVertices);
        });
        if (!shulkerVertices.empty()) {
            if (!uploadChunk(shulkerMesh, shulkerVertices)) {
                std::cerr << "Could not upload the shulkers\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), shulkerTexture != 0 ? 1 : 0);
            if (shulkerTexture != 0) glBindTexture(GL_TEXTURE_2D, shulkerTexture);
            // The skin has see-through texels (inside the shell): skip them instead of drawing black.
            glUniform1i(glGetUniformLocation(program, "alphaPass"), 1);
            glBindVertexArray(shulkerMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, shulkerMesh.vertexCount);
            glUniform1i(glGetUniformLocation(program, "alphaPass"), 0);
        }
        // Dragon heads on the walls of the ships (dragon.png).
        dragonHeadVertices.clear();
        entities.forEach<ed::DragonHeadBlock>([&](ed::DragonHeadBlock& head) {
            ed::buildDragonHeadVertices(head, dragonTexture != 0, dragonHeadVertices);
        });
        if (!dragonHeadVertices.empty()) {
            if (!uploadChunk(dragonHeadMesh, dragonHeadVertices)) {
                std::cerr << "Could not upload the dragon heads\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), dragonTexture != 0 ? 1 : 0);
            if (dragonTexture != 0) glBindTexture(GL_TEXTURE_2D, dragonTexture);
            glBindVertexArray(dragonHeadMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, dragonHeadMesh.vertexCount);
        }
        bulletVertices.clear();
        entities.forEach<ed::ShulkerBullet>([&](ed::ShulkerBullet& bullet) {
            ed::buildShulkerBulletVertices(bullet, sparkTexture != 0, bulletVertices);
        });
        if (!bulletVertices.empty()) {
            if (!uploadChunk(bulletMesh, bulletVertices)) {
                std::cerr << "Could not upload the shulker bullets\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), sparkTexture != 0 ? 1 : 0);
            if (sparkTexture != 0) glBindTexture(GL_TEXTURE_2D, sparkTexture);
            glEnable(GL_BLEND);
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
            glDepthMask(GL_FALSE);
            glBindVertexArray(bulletMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, bulletMesh.vertexCount);
            glDepthMask(GL_TRUE);
            glDisable(GL_BLEND);
        }

        // Death: beams of light burst out of the dragon (additive, no depth writes).
        if (dragon != nullptr && dragon->deathAnimating()) {
            std::vector<ed::RayVertex> rays;
            ed::buildDragonDeathRays(dragon->beamTarget(), dragon->dyingProgress(), rays);
            rayVertices.clear();
            for (const ed::RayVertex& ray : rays) {
                rayVertices.push_back({ray.x, ray.y, ray.z, ray.alpha, 0.0f, ray.r, ray.g, ray.b});
            }
            if (!rayVertices.empty()) {
                if (!uploadChunk(rayMesh, rayVertices)) {
                    std::cerr << "Could not upload the death rays\n";
                    failed = true;
                    break;
                }
                glUniform1i(glGetUniformLocation(program, "useTexture"), 2);
                glEnable(GL_BLEND);
                glBlendFunc(GL_SRC_ALPHA, GL_ONE);
                glDepthMask(GL_FALSE);
                glBindVertexArray(rayMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, rayMesh.vertexCount);
                glDepthMask(GL_TRUE);
                glDisable(GL_BLEND);
            }
        }

        // Fireballs and breath clouds: sprites that always face the camera.
        {
            ed::Vec3 right{1.0f, 0.0f, 0.0f};
            ed::Vec3 up{0.0f, 1.0f, 0.0f};
            billboardAxes(viewDirection, right, up);
            fireballVertices.clear();
            puffVertices.clear();
            const auto addPuffs = [&](const std::vector<ed::Puff>& list, float tintR = 0.82f,
                                      float tintG = 0.45f, float tintB = 1.0f) {
                for (const ed::Puff& puff : list) {
                    const int frame = ed::breathFrame(puff);
                    const float fraction = puff.age / puff.life;
                    appendBillboard(puffVertices, puff.position, right, up,
                                    puff.size * 0.5f * (1.0f - 0.25f * fraction),
                                    0.0f, static_cast<float>(frame) / ed::BreathFrames,
                                    1.0f, static_cast<float>(frame + 1) / ed::BreathFrames,
                                    tintR, tintG, tintB);
                }
            };
            entities.forEach<ed::DragonFireball>([&](ed::DragonFireball& ball) {
                if (ball.flying()) {
                    appendBillboard(fireballVertices, ball.position(), right, up, 0.8f,
                                    0.0f, 0.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f);
                }
                addPuffs(ball.trail());
            });
            entities.forEach<ed::DragonBreathCloud>(
                [&](ed::DragonBreathCloud& cloud) { addPuffs(cloud.cloud()); });
            entities.forEach<ed::Enderman>([&](ed::Enderman& man) {
                addPuffs(man.portalParticles(), 0.72f, 0.25f, 1.0f);   // teleport sparks
            });
            if (!fireballVertices.empty() || !puffVertices.empty()) {
                glEnable(GL_BLEND);
                glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                glDepthMask(GL_FALSE);
                if (!fireballVertices.empty()) {
                    if (!uploadChunk(fireballMesh, fireballVertices)) {
                        std::cerr << "Could not upload the fireball\n";
                        failed = true;
                        break;
                    }
                    glUniform1i(glGetUniformLocation(program, "useTexture"), fireballTexture != 0 ? 1 : 0);
                    if (fireballTexture != 0) glBindTexture(GL_TEXTURE_2D, fireballTexture);
                    glBindVertexArray(fireballMesh.vao);
                    glDrawArrays(GL_TRIANGLES, 0, fireballMesh.vertexCount);
                }
                if (!puffVertices.empty()) {
                    if (!uploadChunk(puffMesh, puffVertices)) {
                        std::cerr << "Could not upload the breath cloud\n";
                        failed = true;
                        break;
                    }
                    glUniform1i(glGetUniformLocation(program, "useTexture"), breathTexture != 0 ? 1 : 0);
                    if (breathTexture != 0) glBindTexture(GL_TEXTURE_2D, breathTexture);
                    glBindVertexArray(puffMesh.vao);
                    glDrawArrays(GL_TRIANGLES, 0, puffMesh.vertexCount);
                }
                glDepthMask(GL_TRUE);
                glDisable(GL_BLEND);
            }
        }

        // The healing beam from the crystal to the dragon.
        if (dragon != nullptr && healingCrystalIndex >= 0) {
            const Crystal& source = crystals[static_cast<std::size_t>(healingCrystalIndex)];
            beamVertices.clear();
            buildBeamVertices(ed::Vec3{source.x, source.y + 1.7f, source.z}, dragon->beamTarget(),
                              static_cast<float>(currentTime), beamVertices);
            if (!beamVertices.empty()) {
                if (!uploadChunk(beamMesh, beamVertices)) {
                    std::cerr << "Could not upload the healing beam\n";
                    failed = true;
                    break;
                }
                glUniform1i(glGetUniformLocation(program, "useTexture"), beamTexture != 0 ? 1 : 0);
                if (beamTexture != 0) glBindTexture(GL_TEXTURE_2D, beamTexture);
                glEnable(GL_BLEND);
                glBlendFunc(GL_SRC_ALPHA, GL_ONE);
                glDepthMask(GL_FALSE);
                glBindVertexArray(beamMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, beamMesh.vertexCount);
                glDepthMask(GL_TRUE);
                glDisable(GL_BLEND);
            }
        }

        if (!application.firstPerson) {
            const auto model = ed::PlayerModel::buildVertices(feet, application.yaw);
            if (!uploadModel(playerVao, playerVbo, playerVertices, model)) {
                std::cerr << "Could not upload End player model\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), 0);
            glBindVertexArray(playerVao);
            glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(playerVertices.size()));
        }
        // Boss health bar at the top of the screen (flat, no depth, no fog).
        if (dragon != nullptr) {
            const float fraction =
                std::clamp(dragon->health() / ed::EnderDragon::MaxHealth, 0.0f, 1.0f);
            const bool barTextured = barBackgroundTexture != 0 && barProgressTexture != 0
                && barWidth > 0 && barHeight > 0 && width > 0 && height > 0;
            const float identity[16] = {1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f, 0.0f, 0.0f,
                                        0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f};
            glDisable(GL_DEPTH_TEST);
            glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE, identity);
            glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, identity);
            if (barTextured) {
                // Pixel-exact like the original: the GUI scale is the biggest whole
                // number that fits a 320x240 screen; the bar sits 12 pixels from the top.
                const int guiScale = std::max(1, std::min(width / 320, height / 240));
                const float fullWidth = 2.0f * static_cast<float>(barWidth * guiScale) / static_cast<float>(width);
                const float barTall = 2.0f * static_cast<float>(barHeight * guiScale) / static_cast<float>(height);
                const float top = 1.0f - 2.0f * 12.0f * static_cast<float>(guiScale) / static_cast<float>(height);
                const float left = -fullWidth * 0.5f;
                glEnable(GL_BLEND);
                glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
                const struct {
                    GLuint texture;
                    float shown;   // how much of the strip to draw (the progress is cut short)
                } layers[2] = {{barBackgroundTexture, 1.0f}, {barProgressTexture, fraction}};
                for (const auto& layer : layers) {
                    if (layer.shown <= 0.0f) continue;
                    hudVertices.clear();
                    appendRectUv(hudVertices, left, top - barTall, left + fullWidth * layer.shown, top,
                                 0.0f, 0.0f, layer.shown, 1.0f);
                    if (!uploadChunk(hudMesh, hudVertices)) {
                        std::cerr << "Could not upload the boss bar\n";
                        failed = true;
                        break;
                    }
                    glBindTexture(GL_TEXTURE_2D, layer.texture);
                    glBindVertexArray(hudMesh.vao);
                    glDrawArrays(GL_TRIANGLES, 0, hudMesh.vertexCount);
                }
                glDisable(GL_BLEND);
            } else {
                hudVertices.clear();
                appendRect(hudVertices, -0.46f, 0.885f, 0.46f, 0.94f, 0.05f, 0.02f, 0.08f);
                if (fraction > 0.0f) {
                    appendRect(hudVertices, -0.45f, 0.895f, -0.45f + 0.90f * fraction, 0.93f,
                               0.78f, 0.12f, 0.88f);
                }
                if (!uploadChunk(hudMesh, hudVertices)) {
                    std::cerr << "Could not upload the boss bar\n";
                    failed = true;
                }
                glUniform1i(glGetUniformLocation(program, "useTexture"), 0);
                glBindVertexArray(hudMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, hudMesh.vertexCount);
            }
            // The dragon's name above the bar, white with a dark shadow like the original.
            if (fontTexture != 0 && width > 0 && height > 0) {
                const int textScale = std::max(1, std::min(width / 320, height / 240));
                const std::string title = "Ender Dragon";
                const float titleWidth = font.textWidth(title) * static_cast<float>(textScale);
                const float titleX = (static_cast<float>(width) - titleWidth) * 0.5f;
                const float titleY = 2.0f * static_cast<float>(textScale);
                hudVertices.clear();
                font.appendText(hudVertices, title, titleX + static_cast<float>(textScale),
                                titleY + static_cast<float>(textScale), static_cast<float>(textScale),
                                width, height, 0.25f, 0.25f, 0.25f);
                font.appendText(hudVertices, title, titleX, titleY, static_cast<float>(textScale),
                                width, height, 1.0f, 1.0f, 1.0f);
                if (!hudVertices.empty()) {
                    if (!uploadChunk(hudMesh, hudVertices)) {
                        std::cerr << "Could not upload the boss name\n";
                        failed = true;
                    }
                    glEnable(GL_BLEND);
                    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                    glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
                    glBindTexture(GL_TEXTURE_2D, fontTexture);
                    glBindVertexArray(hudMesh.vao);
                    glDrawArrays(GL_TRIANGLES, 0, hudMesh.vertexCount);
                    glDisable(GL_BLEND);
                }
            }
            glEnable(GL_DEPTH_TEST);
            if (failed) break;
        }
        if (lootMessageTimer > 0.0f && fontTexture != 0 && width > 0 && height > 0) {
            const float identity[16] = {1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f, 0.0f, 0.0f,
                                        0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f};
            glDisable(GL_DEPTH_TEST);
            glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE, identity);
            glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, identity);
            const int textScale = std::max(1, std::min(width / 320, height / 240));
            const float textY = static_cast<float>(height) - 24.0f * static_cast<float>(textScale);
            hudVertices.clear();
            font.appendText(hudVertices, lootMessage, 12.0f * static_cast<float>(textScale),
                            textY, static_cast<float>(textScale), width, height,
                            0.95f, 0.82f, 0.45f);
            if (!uploadChunk(hudMesh, hudVertices)) {
                std::cerr << "Could not upload the chest loot message\n";
                failed = true;
            } else {
                glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
                glBindTexture(GL_TEXTURE_2D, fontTexture);
                glEnable(GL_BLEND);
                glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                glBindVertexArray(hudMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, hudMesh.vertexCount);
                glDisable(GL_BLEND);
            }
            glEnable(GL_DEPTH_TEST);
            if (failed) break;
        }
        glfwSwapBuffers(window);
    }

    saveEndAll();
    for (auto& entry : chunks) destroyMesh(entry.second);
    destroyMesh(crackMesh);
    destroyMesh(crystalOpaqueMesh);
    destroyMesh(crystalGlassMesh);
    destroyMesh(burstMesh);
    destroyMesh(dragonMesh);
    destroyMesh(rayMesh);
    destroyMesh(fireballMesh);
    destroyMesh(endermanMesh);
    destroyMesh(shulkerMesh);
    destroyMesh(dragonHeadMesh);
    destroyMesh(bulletMesh);
    destroyMesh(gatewayCubeMesh);
    destroyMesh(gatewayBeamMesh);
    destroyMesh(gatewayGlowMesh);
    if (fontTexture != 0) glDeleteTextures(1, &fontTexture);
    if (barBackgroundTexture != 0) glDeleteTextures(1, &barBackgroundTexture);
    if (barProgressTexture != 0) glDeleteTextures(1, &barProgressTexture);
    if (gatewayBeamTexture != 0) glDeleteTextures(1, &gatewayBeamTexture);
    if (endermanTexture != 0) glDeleteTextures(1, &endermanTexture);
    if (shulkerTexture != 0) glDeleteTextures(1, &shulkerTexture);
    if (sparkTexture != 0) glDeleteTextures(1, &sparkTexture);
    if (endermanEyesTexture != 0) glDeleteTextures(1, &endermanEyesTexture);
    destroyMesh(puffMesh);
    if (fireballTexture != 0) glDeleteTextures(1, &fireballTexture);
    if (breathTexture != 0) glDeleteTextures(1, &breathTexture);
    destroyMesh(beamMesh);
    destroyMesh(hudMesh);
    if (dragonTexture != 0) glDeleteTextures(1, &dragonTexture);
    if (dragonEyesTexture != 0) glDeleteTextures(1, &dragonEyesTexture);
    if (dragonExplodingTexture != 0) glDeleteTextures(1, &dragonExplodingTexture);
    if (beamTexture != 0) glDeleteTextures(1, &beamTexture);
    if (crystalTexture != 0) glDeleteTextures(1, &crystalTexture);
    if (playerVbo != 0) glDeleteBuffers(1, &playerVbo);
    if (playerVao != 0) glDeleteVertexArrays(1, &playerVao);
    glDeleteTextures(1, &atlas);
    glDeleteProgram(program);
    glfwDestroyWindow(window);
    glfwTerminate();
    return failed ? 1 : 0;
}
