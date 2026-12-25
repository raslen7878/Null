#!/usr/bin/env python3
"""apply_maps_system.py  (MAPS, part 2: the maps themselves)

Run from the project root, AFTER apply_maps_items.py:
    python3 apply_maps_system.py

Adds
  * src/MapSystem.hpp / src/MapSystem.cpp: a 128 x 128 map = a picture of the blocks seen from
    above (1 pixel = 1 block), saved in <world>/maps/map_<id>.bin
  * right click with an Empty Map: it becomes a Map centred on the 128 x 128 grid cell where you
    stand (with a stack of empty maps, one is used and the Map goes to a free slot)
  * while a Map is the selected hotbar item it is drawn in the bottom right corner with an arrow
    for you, and the part of the map near you (70 blocks) is redrawn from the loaded chunks
  * a dropped Map keeps its picture (the drop code is told about it)
  * the map colours come from the average colour of each block's top texture, with the
    Minecraft-like greens for grass / leaves and blue water that gets darker with depth

Each changed file first gets a copy named <file>.before_maps_system. Nothing is written unless
ALL anchors are found. Running it twice is safe. The new .cpp is added to CMakeLists.txt when its
source list is explicit (when it uses file(GLOB ...), run cmake again).
"""
import os
import re
import shutil
import sys

ROOT = os.getcwd()

MAP_HPP = r'''#pragma once

#include <filesystem>

class World;

// MAPS: filled maps. A map is a 128 x 128 picture of the blocks seen from above (1 pixel = 1
// block). Its id is kept in ItemStack::durability of a CraftItem::FilledMap stack; the pixels
// live in <world>/maps/map_<id>.bin.
namespace MapSystem {

bool initialize(const std::filesystem::path& worldDirectory);
void shutdown();   // saves every changed map and frees the OpenGL objects

// Creates a new map centred on the grid cell that contains (blockX, blockZ). Returns its id
// (> 0), or 0 when the file could not be written.
int createMap(int blockX, int blockZ);

// Called once while the block atlas image is loaded: the map colours are the average colours
// of the top-face tiles.
void captureBlockAtlas(const unsigned char* rgba, int width, int height);

// Fills a few rows of the held map per call (only the loaded chunks near the player).
void update(World& world, int mapId, float playerX, float playerZ, float deltaTime);

// Draws the map in the bottom right corner of the screen with a marker for the player.
// forwardX / forwardZ: horizontal direction the player looks at.
void draw(int framebufferWidth, int framebufferHeight, int mapId,
          float playerX, float playerZ, float forwardX, float forwardZ);

}
'''

MAP_CPP = r'''#include "MapSystem.hpp"

#include "Chunk.hpp"
#include "TextureAtlasLayout.hpp"
#include "World.hpp"

#include <GL/glew.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
#include <unordered_map>
#include <vector>

namespace MapSystem {
namespace {

constexpr int MapSize = 128;
constexpr int HalfSize = 64;
constexpr std::size_t MapBytes = static_cast<std::size_t>(MapSize) * MapSize * 4;
constexpr int RowsPerFrame = 3;
constexpr int UpdateRadius = 70;   // blocks around the player that are refreshed

struct MapData {
    int centerX{0};
    int centerZ{0};
    std::vector<std::uint8_t> pixels;   // RGBA, row 0 = smallest z
    bool needsSave{false};
    float saveTimer{0.0f};
    int nextRow{0};
    unsigned version{1};   // grows with every change (texture upload)
};

std::filesystem::path mapsDirectory;
int nextMapId = 1;
std::unordered_map<int, MapData> maps;

std::vector<std::uint8_t> atlasPixels;
int atlasWidth = 0;
int atlasHeight = 0;
std::unordered_map<int, std::array<std::uint8_t, 3>> colorCache;

GLuint program = 0;
GLuint vao = 0;
GLuint vbo = 0;
GLuint texture = 0;
int uploadedId = -1;
unsigned uploadedVersion = 0;
GLint viewportLocation = -1;
GLint modeLocation = -1;
GLint colorLocation = -1;
GLint samplerLocation = -1;
bool glFailed = false;

constexpr std::uint8_t Parchment[3] = {214, 196, 150};

std::filesystem::path mapPath(int id) {
    return mapsDirectory / ("map_" + std::to_string(id) + ".bin");
}

int floorDiv(int value, int divisor) {
    int quotient = value / divisor;
    if ((value % divisor != 0) && ((value < 0) != (divisor < 0))) --quotient;
    return quotient;
}

void fillParchment(std::vector<std::uint8_t>& pixels) {
    pixels.assign(MapBytes, 255);
    for (std::size_t index = 0; index < pixels.size(); index += 4) {
        pixels[index] = Parchment[0];
        pixels[index + 1] = Parchment[1];
        pixels[index + 2] = Parchment[2];
    }
}

void writeInt32(std::ofstream& out, std::int32_t value) {
    out.write(reinterpret_cast<const char*>(&value), sizeof(value));
}

bool readInt32(std::ifstream& in, std::int32_t& value) {
    in.read(reinterpret_cast<char*>(&value), sizeof(value));
    return static_cast<bool>(in);
}

bool saveMap(int id, MapData& map) {
    std::error_code error;
    std::filesystem::create_directories(mapsDirectory, error);
    std::ofstream out(mapPath(id), std::ios::binary | std::ios::trunc);
    if (!out) return false;
    out.write("MAP1", 4);
    writeInt32(out, map.centerX);
    writeInt32(out, map.centerZ);
    out.write(reinterpret_cast<const char*>(map.pixels.data()),
              static_cast<std::streamsize>(map.pixels.size()));
    if (!out) return false;
    map.needsSave = false;
    return true;
}

MapData* getMap(int id) {
    if (id <= 0) return nullptr;
    const auto found = maps.find(id);
    if (found != maps.end()) return &found->second;
    std::ifstream in(mapPath(id), std::ios::binary);
    if (!in) return nullptr;
    char magic[4] = {};
    in.read(magic, 4);
    std::int32_t centerX = 0;
    std::int32_t centerZ = 0;
    if (!in || std::string(magic, 4) != "MAP1" || !readInt32(in, centerX)
        || !readInt32(in, centerZ)) {
        return nullptr;
    }
    MapData map;
    map.centerX = centerX;
    map.centerZ = centerZ;
    map.pixels.resize(MapBytes);
    in.read(reinterpret_cast<char*>(map.pixels.data()), static_cast<std::streamsize>(MapBytes));
    if (!in) return nullptr;
    return &(maps[id] = std::move(map));
}

void writeNextId() {
    std::error_code error;
    std::filesystem::create_directories(mapsDirectory, error);
    std::ofstream out(mapsDirectory / "next_id.txt", std::ios::trunc);
    if (out) out << nextMapId << '\n';
}

// ---- colours --------------------------------------------------------------------------

std::array<std::uint8_t, 3> averageTileColor(int tile) {
    std::array<std::uint8_t, 3> fallback{128, 128, 128};
    if (atlasPixels.empty() || tile < 0) return fallback;
    const int cell = TextureAtlasLayout::BlockTileSize + 2 * TextureAtlasLayout::BlockPadding;
    const int originX = (tile % TextureAtlasLayout::BlockColumns) * cell
        + TextureAtlasLayout::BlockPadding;
    const int originY = (tile / TextureAtlasLayout::BlockColumns) * cell
        + TextureAtlasLayout::BlockPadding;
    long red = 0;
    long green = 0;
    long blue = 0;
    long count = 0;
    for (int y = 0; y < TextureAtlasLayout::BlockTileSize; ++y) {
        for (int x = 0; x < TextureAtlasLayout::BlockTileSize; ++x) {
            const int px = originX + x;
            const int py = originY + y;
            if (px >= atlasWidth || py >= atlasHeight) continue;
            const std::size_t index = (static_cast<std::size_t>(py) * atlasWidth + px) * 4;
            if (atlasPixels[index + 3] < 128) continue;
            red += atlasPixels[index];
            green += atlasPixels[index + 1];
            blue += atlasPixels[index + 2];
            ++count;
        }
    }
    if (count == 0) return fallback;
    return {static_cast<std::uint8_t>(red / count), static_cast<std::uint8_t>(green / count),
            static_cast<std::uint8_t>(blue / count)};
}

std::array<std::uint8_t, 3> colorForBlock(Block block) {
    const int key = static_cast<int>(block);
    const auto cached = colorCache.find(key);
    if (cached != colorCache.end()) return cached->second;
    std::array<std::uint8_t, 3> color;
    if (block == Block::Grass) {
        color = {127, 178, 56};
    } else if (block == Block::Leaves || block == Block::JungleLeaves
               || block == Block::AcaciaLeaves || block == Block::MangroveLeaves) {
        color = {0, 124, 0};
    } else {
        const int top = static_cast<int>(BlockFace::Top);
        color = averageTileColor(static_cast<int>(Chunk::textureForBlock(block, top)));
    }
    colorCache[key] = color;
    return color;
}

// Colour of the surface at (x, z); false while the column is not loaded.
bool sampleColumn(World& world, int x, int z, std::array<std::uint8_t, 3>& out) {
    if (!world.isChunkLoadedAt(x, z)) return false;
    const int surface = world.terrainHeightAt(x, z);
    Block block = Block::Air;
    int foundY = 0;
    bool found = false;
    for (int y = surface + 24; y >= surface - 6; --y) {
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, here)) continue;
        if (here == Block::Air || isPlantBlock(here)) continue;
        block = here;
        foundY = y;
        found = true;
        break;
    }
    if (!found) return false;

    if (isWaterBlock(block)) {
        int depth = 0;
        for (int y = foundY - 1; y >= foundY - 12; --y) {
            Block below = Block::Air;
            if (!world.tryGetBlockAtWorld(x, y, z, below) || !isWaterBlock(below)) break;
            ++depth;
        }
        const float shade = 1.0f - std::min(depth, 10) * 0.05f;
        out = {static_cast<std::uint8_t>(40 * shade), static_cast<std::uint8_t>(70 * shade),
               static_cast<std::uint8_t>(210 * shade)};
        return true;
    }

    const std::array<std::uint8_t, 3> base = colorForBlock(block);
    float relief = 0.86f;
    if (world.isChunkLoadedAt(x, z - 1)) {
        const int northHeight = world.terrainHeightAt(x, z - 1);
        if (foundY > northHeight) relief = 1.0f;
        else if (foundY < northHeight) relief = 0.71f;
    }
    out = {static_cast<std::uint8_t>(base[0] * relief), static_cast<std::uint8_t>(base[1] * relief),
           static_cast<std::uint8_t>(base[2] * relief)};
    return true;
}

// ---- OpenGL ---------------------------------------------------------------------------

bool compileShader(GLuint shader, const char* source) {
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint ok = 0;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
    return ok != 0;
}

bool ensureGl() {
    if (program != 0) return true;
    if (glFailed) return false;
    constexpr const char* vertexSource = R"(#version 330 core
layout(location = 0) in vec2 aPos;
layout(location = 1) in vec2 aUv;
uniform vec2 uViewport;
out vec2 vUv;
void main() {
    vec2 ndc = vec2(aPos.x / uViewport.x * 2.0 - 1.0, 1.0 - aPos.y / uViewport.y * 2.0);
    gl_Position = vec4(ndc, 0.0, 1.0);
    vUv = aUv;
}
)";
    constexpr const char* fragmentSource = R"(#version 330 core
in vec2 vUv;
uniform sampler2D uTexture;
uniform int uMode;
uniform vec4 uColor;
out vec4 fragColor;
void main() {
    fragColor = uMode == 0 ? texture(uTexture, vUv) : uColor;
}
)";
    const GLuint vertex = glCreateShader(GL_VERTEX_SHADER);
    const GLuint fragment = glCreateShader(GL_FRAGMENT_SHADER);
    if (!compileShader(vertex, vertexSource) || !compileShader(fragment, fragmentSource)) {
        std::cerr << "Could not compile the map shader\n";
        glDeleteShader(vertex);
        glDeleteShader(fragment);
        glFailed = true;
        return false;
    }
    program = glCreateProgram();
    glAttachShader(program, vertex);
    glAttachShader(program, fragment);
    glLinkProgram(program);
    glDeleteShader(vertex);
    glDeleteShader(fragment);
    GLint linked = 0;
    glGetProgramiv(program, GL_LINK_STATUS, &linked);
    if (linked == 0) {
        std::cerr << "Could not link the map shader\n";
        glDeleteProgram(program);
        program = 0;
        glFailed = true;
        return false;
    }
    viewportLocation = glGetUniformLocation(program, "uViewport");
    modeLocation = glGetUniformLocation(program, "uMode");
    colorLocation = glGetUniformLocation(program, "uColor");
    samplerLocation = glGetUniformLocation(program, "uTexture");

    glGenVertexArrays(1, &vao);
    glGenBuffers(1, &vbo);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 4 * sizeof(float), nullptr);
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 4 * sizeof(float),
                          reinterpret_cast<void*>(2 * sizeof(float)));
    glBindVertexArray(0);

    glGenTextures(1, &texture);
    glBindTexture(GL_TEXTURE_2D, texture);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, MapSize, MapSize, 0, GL_RGBA, GL_UNSIGNED_BYTE,
                 nullptr);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    glBindTexture(GL_TEXTURE_2D, 0);
    uploadedId = -1;
    return true;
}

void drawTriangles(const float* data, int vertexCount) {
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertexCount) * 4 * sizeof(float), data,
                 GL_DYNAMIC_DRAW);
    glDrawArrays(GL_TRIANGLES, 0, vertexCount);
}

void drawQuad(float x, float y, float width, float height) {
    const float data[] = {
        x, y, 0.0f, 0.0f,
        x + width, y, 1.0f, 0.0f,
        x + width, y + height, 1.0f, 1.0f,
        x, y, 0.0f, 0.0f,
        x + width, y + height, 1.0f, 1.0f,
        x, y + height, 0.0f, 1.0f,
    };
    drawTriangles(data, 6);
}

void drawSolidQuad(float x, float y, float width, float height, float r, float g, float b) {
    glUniform1i(modeLocation, 1);
    glUniform4f(colorLocation, r, g, b, 1.0f);
    drawQuad(x, y, width, height);
}

void drawSolidTriangle(float ax, float ay, float bx, float by, float cx, float cy,
                       float r, float g, float b) {
    glUniform1i(modeLocation, 1);
    glUniform4f(colorLocation, r, g, b, 1.0f);
    const float data[] = {ax, ay, 0.0f, 0.0f, bx, by, 0.0f, 0.0f, cx, cy, 0.0f, 0.0f};
    drawTriangles(data, 3);
}

}   // namespace

bool initialize(const std::filesystem::path& worldDirectory) {
    mapsDirectory = worldDirectory / "maps";
    maps.clear();
    nextMapId = 1;
    std::error_code error;
    std::ifstream in(mapsDirectory / "next_id.txt");
    int stored = 0;
    if (in && (in >> stored) && stored > 0) nextMapId = stored;
    // never reuse an id that already has a file
    if (std::filesystem::is_directory(mapsDirectory, error)) {
        for (const auto& entry : std::filesystem::directory_iterator(mapsDirectory, error)) {
            const std::string name = entry.path().filename().string();
            if (name.rfind("map_", 0) != 0) continue;
            const int id = std::atoi(name.c_str() + 4);
            if (id >= nextMapId) nextMapId = id + 1;
        }
    }
    return true;
}

void shutdown() {
    for (auto& entry : maps) {
        if (entry.second.needsSave) saveMap(entry.first, entry.second);
    }
    maps.clear();
    if (texture != 0) glDeleteTextures(1, &texture);
    if (vbo != 0) glDeleteBuffers(1, &vbo);
    if (vao != 0) glDeleteVertexArrays(1, &vao);
    if (program != 0) glDeleteProgram(program);
    texture = vbo = vao = program = 0;
    uploadedId = -1;
}

int createMap(int blockX, int blockZ) {
    if (mapsDirectory.empty()) return 0;
    MapData map;
    map.centerX = floorDiv(blockX + HalfSize, MapSize) * MapSize;
    map.centerZ = floorDiv(blockZ + HalfSize, MapSize) * MapSize;
    fillParchment(map.pixels);
    const int id = nextMapId;
    if (!saveMap(id, map)) return 0;
    ++nextMapId;
    writeNextId();
    maps[id] = std::move(map);
    return id;
}

void captureBlockAtlas(const unsigned char* rgba, int width, int height) {
    if (rgba == nullptr || width <= 0 || height <= 0) return;
    atlasWidth = width;
    atlasHeight = height;
    atlasPixels.assign(rgba, rgba + static_cast<std::size_t>(width) * height * 4);
    colorCache.clear();
}

void update(World& world, int mapId, float playerX, float playerZ, float deltaTime) {
    MapData* map = getMap(mapId);
    if (map == nullptr) return;
    const int playerBlockX = static_cast<int>(std::floor(playerX));
    const int playerBlockZ = static_cast<int>(std::floor(playerZ));
    bool changed = false;
    for (int step = 0; step < RowsPerFrame; ++step) {
        const int row = map->nextRow;
        map->nextRow = (map->nextRow + 1) % MapSize;
        const int worldZ = map->centerZ - HalfSize + row;
        if (std::abs(worldZ - playerBlockZ) > UpdateRadius) continue;
        for (int column = 0; column < MapSize; ++column) {
            const int worldX = map->centerX - HalfSize + column;
            if (std::abs(worldX - playerBlockX) > UpdateRadius) continue;
            std::array<std::uint8_t, 3> color{};
            if (!sampleColumn(world, worldX, worldZ, color)) continue;
            std::uint8_t* pixel = &map->pixels[(static_cast<std::size_t>(row) * MapSize + column) * 4];
            if (pixel[0] == color[0] && pixel[1] == color[1] && pixel[2] == color[2]) continue;
            pixel[0] = color[0];
            pixel[1] = color[1];
            pixel[2] = color[2];
            pixel[3] = 255;
            changed = true;
        }
    }
    if (changed) {
        ++map->version;
        map->needsSave = true;
    }
    map->saveTimer += deltaTime;
    if (map->needsSave && map->saveTimer > 10.0f) {
        map->saveTimer = 0.0f;
        saveMap(mapId, *map);
    }
}

void draw(int framebufferWidth, int framebufferHeight, int mapId,
          float playerX, float playerZ, float forwardX, float forwardZ) {
    if (framebufferWidth <= 0 || framebufferHeight <= 0) return;
    MapData* map = getMap(mapId);
    if (map == nullptr || !ensureGl()) return;

    const GLboolean depthWasOn = glIsEnabled(GL_DEPTH_TEST);
    const GLboolean blendWasOn = glIsEnabled(GL_BLEND);
    const GLboolean cullWasOn = glIsEnabled(GL_CULL_FACE);
    glDisable(GL_DEPTH_TEST);
    glDisable(GL_CULL_FACE);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);

    GLint previousActiveTexture = GL_TEXTURE0;
    GLint previousTexture = 0;
    glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
    glActiveTexture(GL_TEXTURE0);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);

    glUseProgram(program);
    glUniform2f(viewportLocation, static_cast<float>(framebufferWidth),
                static_cast<float>(framebufferHeight));
    glUniform1i(samplerLocation, 0);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, texture);
    if (uploadedId != mapId || uploadedVersion != map->version) {
        glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, MapSize, MapSize, GL_RGBA, GL_UNSIGNED_BYTE,
                        map->pixels.data());
        uploadedId = mapId;
        uploadedVersion = map->version;
    }
    glBindVertexArray(vao);

    const int scale = std::max(1, framebufferHeight / 480);
    const float size = static_cast<float>(MapSize * scale);
    const float margin = 12.0f * static_cast<float>(scale);
    const float x = static_cast<float>(framebufferWidth) - size - margin;
    const float y = static_cast<float>(framebufferHeight) - size - margin;
    const float border = 3.0f * static_cast<float>(scale);
    drawSolidQuad(x - border, y - border, size + 2.0f * border, size + 2.0f * border,
                  0.24f, 0.16f, 0.08f);
    glUniform1i(modeLocation, 0);
    drawQuad(x, y, size, size);

    // the player: a small arrow that points where the player looks
    const float column = playerX - static_cast<float>(map->centerX - HalfSize);
    const float row = playerZ - static_cast<float>(map->centerZ - HalfSize);
    if (column >= 0.0f && column < MapSize && row >= 0.0f && row < MapSize) {
        float dx = forwardX;
        float dz = forwardZ;
        const float length = std::sqrt(dx * dx + dz * dz);
        if (length > 0.0001f) {
            dx /= length;
            dz /= length;
        } else {
            dx = 0.0f;
            dz = -1.0f;
        }
        const float unit = static_cast<float>(scale);
        const float centerX = x + column * unit;
        const float centerY = y + row * unit;
        const float perpX = -dz;
        const float perpY = dx;
        const auto arrow = [&](float grow, float r, float g, float b) {
            drawSolidTriangle(centerX + dx * (5.0f + grow) * unit, centerY + dz * (5.0f + grow) * unit,
                              centerX - dx * (3.0f + grow) * unit + perpX * (3.0f + grow) * unit,
                              centerY - dz * (3.0f + grow) * unit + perpY * (3.0f + grow) * unit,
                              centerX - dx * (3.0f + grow) * unit - perpX * (3.0f + grow) * unit,
                              centerY - dz * (3.0f + grow) * unit - perpY * (3.0f + grow) * unit,
                              r, g, b);
        };
        arrow(1.0f, 0.0f, 0.0f, 0.0f);
        arrow(0.0f, 1.0f, 1.0f, 1.0f);
    }

    glBindVertexArray(0);
    glUseProgram(0);
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
    glActiveTexture(static_cast<GLenum>(previousActiveTexture));
    if (depthWasOn) glEnable(GL_DEPTH_TEST);
    if (cullWasOn) glEnable(GL_CULL_FACE);
    if (!blendWasOn) glDisable(GL_BLEND);
}

}
'''

INIT_ANCHOR = "    World world(worldDirectory, requestedSeed);\n"
INIT_NEW = INIT_ANCHOR + "    MapSystem::initialize(worldDirectory);   // MAPS\n"
SHUTDOWN_ANCHOR = "    SquidModel::shutdown();\n"
SHUTDOWN_NEW = "    MapSystem::shutdown();   // MAPS\n" + SHUTDOWN_ANCHOR
INCLUDE_ANCHOR = '#include "World.hpp"\n'
INCLUDE_NEW = INCLUDE_ANCHOR + '#include "MapSystem.hpp"   // MAPS\n'

UPDATE_ANCHOR = "        camelSpawnTimer -= deltaTime;\n"
UPDATE_NEW = '''        {   // MAPS: the held map is redrawn from the chunks around the player
            const ItemStack& updatedMap = inventory.selectedStack();
            if (updatedMap.isCraftItem() && updatedMap.craftItem == CraftItem::FilledMap
                && updatedMap.durability > 0) {
                MapSystem::update(world, updatedMap.durability, player.position().x,
                                  player.position().z, deltaTime);
            }
        }
''' + UPDATE_ANCHOR

DRAW_ANCHOR = "            sceneBuffer.end(width, height);   // RENDER_SCALE\n"
DRAW_NEW = DRAW_ANCHOR + '''            {   // MAPS: the held map is shown in the bottom right corner
                const ItemStack& shownMap = inventory.selectedStack();
                if (shownMap.isCraftItem() && shownMap.craftItem == CraftItem::FilledMap
                    && shownMap.durability > 0 && !inventoryOpen && !craftingOpen) {
                    const Vec3 mapLook = camera.forward();
                    MapSystem::draw(width, height, shownMap.durability, player.position().x,
                                    player.position().z, mapLook.x, mapLook.z);
                }
            }
'''

USE_ANCHOR = "// BUCKET: scoop water with an empty bucket, pour it with a full one.\n"
USE_NEW = '''        // MAPS: right click with an empty map makes a map of the area around the player.
        if (!axolotlCaptured && rightClicked && !inventoryOpen && !craftingOpen
            && !worldMouseBlockedUntilRelease) {
            const std::size_t mapSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack mapHeld = inventory.slot(mapSlot);
            if (mapHeld.isCraftItem() && mapHeld.craftItem == CraftItem::EmptyMap
                && mapHeld.count > 0) {
                const int mapId = MapSystem::createMap(
                    static_cast<int>(std::floor(player.position().x)),
                    static_cast<int>(std::floor(player.position().z)));
                if (mapId > 0) {
                    const ItemStack filledMap{Block::Air, 1, ToolType::None, mapId,
                                              CraftItem::FilledMap};
                    Inventory candidate = inventory;
                    bool made = false;
                    if (mapHeld.count == 1) {
                        made = candidate.setSlot(mapSlot, filledMap);
                    } else if (candidate.remove(mapSlot, 1)) {
                        for (std::size_t index = 0; index < Inventory::SlotCount && !made; ++index) {
                            if (candidate.slot(index).empty()) {
                                made = candidate.setSlot(index, filledMap);
                            }
                        }
                    }
                    if (made) {
                        inventory = candidate;
                        axolotlCaptured = true;   // the click is used up
                        shearedSheep = true;
                    }
                }
            }
        }
''' + USE_ANCHOR

DROP_OLD = ("        if (stack.isCraftItem()) {\n"
            "            return droppedItems.spawnCraftStack(stack.craftItem, stack.count,\n")
DROP_NEW = ("        if (stack.isCraftItem() && stack.craftItem != CraftItem::FilledMap) {   // MAPS\n"
            "            return droppedItems.spawnCraftStack(stack.craftItem, stack.count,\n")

ATLAS_CAPTURE = re.compile(
    r'([ \t]*if \(!patchBlockAtlas\(image, [^\n]*"blocks"\)\) \{\s*return 0;\s*\}\n)')


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def replace_once(texts, path, old, new, errors, marker=None):
    text = texts.get(path)
    if text is None:
        errors.append("missing file: " + path)
        return
    if (marker or new) in text:
        return
    count = text.count(old)
    if count != 1:
        errors.append("%s: anchor found %d times (expected 1): %r" % (path, count, old[:70]))
        return
    texts[path] = text.replace(old, new, 1)


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1
    texts = {}
    errors = []
    for path in ("src/main.cpp", "src/TextureAtlas.cpp"):
        full = os.path.join(ROOT, path)
        if os.path.exists(full):
            texts[path] = read(full)
    if "src/main.cpp" not in texts or "src/TextureAtlas.cpp" not in texts:
        print("Missing src/main.cpp or src/TextureAtlas.cpp")
        return 1
    inventory_hpp = os.path.join(ROOT, "src/Inventory.hpp")
    if not os.path.exists(inventory_hpp) or "FilledMap" not in read(inventory_hpp):
        print("Run apply_maps_items.py first (CraftItem::FilledMap does not exist yet).")
        return 1

    main_path = "src/main.cpp"
    replace_once(texts, main_path, INCLUDE_ANCHOR, INCLUDE_NEW, errors, '#include "MapSystem.hpp"')
    replace_once(texts, main_path, INIT_ANCHOR, INIT_NEW, errors, "MapSystem::initialize(")
    replace_once(texts, main_path, SHUTDOWN_ANCHOR, SHUTDOWN_NEW, errors, "MapSystem::shutdown(")
    replace_once(texts, main_path, UPDATE_ANCHOR, UPDATE_NEW, errors, "MapSystem::update(")
    replace_once(texts, main_path, DRAW_ANCHOR, DRAW_NEW, errors, "MapSystem::draw(")
    replace_once(texts, main_path, USE_ANCHOR, USE_NEW, errors, "MapSystem::createMap(")
    replace_once(texts, main_path, DROP_OLD, DROP_NEW, errors,
                 "stack.craftItem != CraftItem::FilledMap")

    atlas = "src/TextureAtlas.cpp"
    text = texts[atlas]
    if "MapSystem::captureBlockAtlas" not in text:
        found = ATLAS_CAPTURE.findall(text)
        if len(found) != 1:
            errors.append("src/TextureAtlas.cpp: the patchBlockAtlas(...) check was found %d times "
                          "(expected 1)" % len(found))
        else:
            text = ATLAS_CAPTURE.sub(
                lambda m: m.group(1)
                + "        MapSystem::captureBlockAtlas(   // MAPS\n"
                  "            reinterpret_cast<const unsigned char*>(image.rgba.data()),\n"
                  "            image.width, image.height);\n", text, 1)
        if '#include "MapSystem.hpp"' not in text:
            first = text.find('#include "')
            if first < 0:
                errors.append("src/TextureAtlas.cpp: no #include line found")
            else:
                text = text[:first] + '#include "MapSystem.hpp"   // MAPS\n' + text[first:]
        texts[atlas] = text

    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1

    notes = []
    changed = []

    def save(path, text):
        full = os.path.join(ROOT, path)
        old = read(full) if os.path.exists(full) else None
        if old == text:
            return
        if old is not None:
            backup = full + ".before_maps_system"
            if not os.path.exists(backup):
                shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)

    save("src/MapSystem.hpp", MAP_HPP)
    save("src/MapSystem.cpp", MAP_CPP)
    for path, text in texts.items():
        save(path, text)

    cmake = os.path.join(ROOT, "CMakeLists.txt")
    if os.path.exists(cmake):
        cmake_text = read(cmake)
        if "MapSystem.cpp" in cmake_text:
            pass
        else:
            match = re.search(r"(?m)^([ \t]*)((?:\S*/)?)World\.cpp([ \t\)]*)$", cmake_text)
            if match:
                line = match.group(0).replace("World.cpp", "MapSystem.cpp")
                cmake_text = cmake_text[:match.end()] + "\n" + line + cmake_text[match.end():]
                backup = cmake + ".before_maps_system"
                if not os.path.exists(backup):
                    shutil.copy2(cmake, backup)
                write(cmake, cmake_text)
                changed.append("CMakeLists.txt")
            elif re.search(r"GLOB", cmake_text):
                notes.append("CMakeLists.txt uses GLOB: run cmake again so that src/MapSystem.cpp "
                             "is picked up")
            else:
                notes.append("add src/MapSystem.cpp to the source list of CMakeLists.txt yourself")
    else:
        notes.append("CMakeLists.txt not found here: add src/MapSystem.cpp to your build")

    print("Maps applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    for note in notes:
        print("note: " + note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
