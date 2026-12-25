#!/usr/bin/env python3
"""apply_cartography_ui.py  (the cartography table screen)

Run from the project root, AFTER apply_maps_items.py and apply_maps_system.py:
    python3 apply_cartography_ui.py

Right click on a Cartography Table opens its screen (gui/cartography_table.png and the sprites of
gui/cartography_table/). Slot 1 takes a Map, slot 2 takes Paper, an Empty Map or Glass:
  * Map + Paper      -> the same map zoomed out one level (4 levels at most, 1 pixel = 2^level
                        blocks). The new map is blank and fills while you hold it.
  * Map + Empty Map  -> a copy of the map; the first map stays in the table
  * Map + Glass      -> a locked copy of the map (it never changes any more); the map is used up
(There is no glass pane in the game yet, so plain Glass is used.)
The items left in the table are given back when the table is broken.

Also updates src/MapSystem.* (zoom level, locked flag, copy / zoom functions, the new file format
MAP2; the old MAP1 map files are still read) and adds src/Cartography.hpp.

Each changed file first gets a copy named <file>.before_cartography_ui. Nothing is written unless
ALL anchors are found. Running it twice is safe.
"""
import os
import shutil
import sys

ROOT = os.getcwd()

CARTOGRAPHY_HPP = r'''#pragma once

#include "Inventory.hpp"
#include "MapSystem.hpp"

// CARTOGRAPHY: what the cartography table does with the map slot and the material slot.
//   map + paper      -> the same map one zoom level out (blank, it fills while you hold it)
//   map + empty map  -> a copy of the map (the first map stays in the table)
//   map + glass      -> a locked copy of the map (the map is used up)
enum class CartographyAction { None, Zoom, Copy, Lock };

inline bool cartographyIsMap(const ItemStack& stack) {
    return stack.isCraftItem() && stack.craftItem == CraftItem::FilledMap
        && stack.durability > 0 && stack.count == 1;
}

inline bool cartographyIsMaterial(const ItemStack& stack) {
    if (stack.empty()) return false;
    if (stack.isCraftItem()) {
        return stack.craftItem == CraftItem::Paper || stack.craftItem == CraftItem::EmptyMap;
    }
    return !stack.isTool() && !stack.isArmor() && stack.type == Block::Glass;
}

inline CartographyAction cartographyAction(const ItemStack& map, const ItemStack& material) {
    if (!cartographyIsMap(map) || !cartographyIsMaterial(material)) return CartographyAction::None;
    int scale = 0;
    bool locked = false;
    if (!MapSystem::mapInfo(map.durability, scale, locked)) return CartographyAction::None;
    if (material.isCraftItem() && material.craftItem == CraftItem::Paper) {
        return !locked && scale < 4 ? CartographyAction::Zoom : CartographyAction::None;
    }
    if (material.isCraftItem()) return CartographyAction::Copy;
    return locked ? CartographyAction::None : CartographyAction::Lock;
}

// Makes the result stack (a new map id is created). False when the map files can not be written.
inline bool cartographyMake(CartographyAction action, const ItemStack& map, ItemStack& result) {
    int id = 0;
    if (action == CartographyAction::Zoom) id = MapSystem::zoomOutMap(map.durability);
    else if (action == CartographyAction::Copy) id = MapSystem::cloneMap(map.durability, false);
    else if (action == CartographyAction::Lock) id = MapSystem::cloneMap(map.durability, true);
    if (id <= 0) return false;
    result = ItemStack{Block::Air, 1, ToolType::None, id, CraftItem::FilledMap};
    return true;
}
'''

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

// MAPS (cartography table). Scale 0..4: one pixel = 2^scale blocks.
bool mapInfo(int mapId, int& scale, bool& locked);   // false when the map does not exist
int cloneMap(int mapId, bool lock);                  // copy of the picture (new id), 0 on error
int zoomOutMap(int mapId);                           // blank map, scale + 1 (new id), 0 on error
// Draws the picture of a map at a place of the screen (no frame, no arrow).
void drawPreview(int framebufferWidth, int framebufferHeight, int mapId,
                 float x, float y, float size);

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
constexpr int MaximumScale = 4;    // scale s: 1 pixel = 2^s blocks

struct MapData {
    int centerX{0};
    int centerZ{0};
    int scale{0};          // 0..MaximumScale
    bool locked{false};    // a locked map is never redrawn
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
    out.write("MAP2", 4);
    writeInt32(out, map.centerX);
    writeInt32(out, map.centerZ);
    writeInt32(out, map.scale);
    writeInt32(out, map.locked ? 1 : 0);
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
    const std::string kind(magic, 4);   // MAP1 = the first format (scale 0, not locked)
    if (!in || (kind != "MAP1" && kind != "MAP2") || !readInt32(in, centerX)
        || !readInt32(in, centerZ)) {
        return nullptr;
    }
    MapData map;
    map.centerX = centerX;
    map.centerZ = centerZ;
    if (kind == "MAP2") {
        std::int32_t scale = 0;
        std::int32_t locked = 0;
        if (!readInt32(in, scale) || !readInt32(in, locked)) return nullptr;
        map.scale = std::clamp(static_cast<int>(scale), 0, MaximumScale);
        map.locked = locked != 0;
    }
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

namespace {

int storeNewMap(MapData map) {
    const int id = nextMapId;
    if (!saveMap(id, map)) return 0;
    ++nextMapId;
    writeNextId();
    maps[id] = std::move(map);
    return id;
}

}   // namespace

int createMap(int blockX, int blockZ) {
    if (mapsDirectory.empty()) return 0;
    MapData map;
    map.centerX = floorDiv(blockX + HalfSize, MapSize) * MapSize;
    map.centerZ = floorDiv(blockZ + HalfSize, MapSize) * MapSize;
    fillParchment(map.pixels);
    return storeNewMap(std::move(map));
}

bool mapInfo(int mapId, int& scale, bool& locked) {
    const MapData* map = getMap(mapId);
    if (map == nullptr) return false;
    scale = map->scale;
    locked = map->locked;
    return true;
}

int cloneMap(int mapId, bool lock) {
    const MapData* source = getMap(mapId);
    if (source == nullptr || mapsDirectory.empty()) return 0;
    MapData copy = *source;
    copy.locked = lock || source->locked;
    copy.needsSave = false;
    copy.saveTimer = 0.0f;
    ++copy.version;
    return storeNewMap(std::move(copy));
}

int zoomOutMap(int mapId) {
    const MapData* source = getMap(mapId);
    if (source == nullptr || mapsDirectory.empty() || source->scale >= MaximumScale
        || source->locked) {
        return 0;
    }
    MapData zoomed;   // the new map is blank: it is drawn while somebody holds it
    zoomed.centerX = source->centerX;
    zoomed.centerZ = source->centerZ;
    zoomed.scale = source->scale + 1;
    fillParchment(zoomed.pixels);
    return storeNewMap(std::move(zoomed));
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
    if (map->locked) return;
    const int playerBlockX = static_cast<int>(std::floor(playerX));
    const int playerBlockZ = static_cast<int>(std::floor(playerZ));
    const int blocksPerPixel = 1 << map->scale;
    bool changed = false;
    for (int step = 0; step < RowsPerFrame; ++step) {
        const int row = map->nextRow;
        map->nextRow = (map->nextRow + 1) % MapSize;
        const int worldZ = map->centerZ + (row - HalfSize) * blocksPerPixel + blocksPerPixel / 2;
        if (std::abs(worldZ - playerBlockZ) > UpdateRadius) continue;
        for (int column = 0; column < MapSize; ++column) {
            const int worldX = map->centerX + (column - HalfSize) * blocksPerPixel
                + blocksPerPixel / 2;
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

namespace {

struct GlScope {
    GLboolean depthWasOn;
    GLboolean blendWasOn;
    GLboolean cullWasOn;
    GLint previousActiveTexture = GL_TEXTURE0;
    GLint previousTexture = 0;

    GlScope(int framebufferWidth, int framebufferHeight, int mapId, const MapData& map) {
        depthWasOn = glIsEnabled(GL_DEPTH_TEST);
        blendWasOn = glIsEnabled(GL_BLEND);
        cullWasOn = glIsEnabled(GL_CULL_FACE);
        glDisable(GL_DEPTH_TEST);
        glDisable(GL_CULL_FACE);
        glEnable(GL_BLEND);
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glUseProgram(program);
        glUniform2f(viewportLocation, static_cast<float>(framebufferWidth),
                    static_cast<float>(framebufferHeight));
        glUniform1i(samplerLocation, 0);
        glBindTexture(GL_TEXTURE_2D, texture);
        if (uploadedId != mapId || uploadedVersion != map.version) {
            glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, MapSize, MapSize, GL_RGBA, GL_UNSIGNED_BYTE,
                            map.pixels.data());
            uploadedId = mapId;
            uploadedVersion = map.version;
        }
        glBindVertexArray(vao);
    }

    ~GlScope() {
        glBindVertexArray(0);
        glUseProgram(0);
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActiveTexture));
        if (depthWasOn) glEnable(GL_DEPTH_TEST);
        if (cullWasOn) glEnable(GL_CULL_FACE);
        if (!blendWasOn) glDisable(GL_BLEND);
    }
};

}   // namespace

void drawPreview(int framebufferWidth, int framebufferHeight, int mapId,
                 float x, float y, float size) {
    if (framebufferWidth <= 0 || framebufferHeight <= 0 || size <= 0.0f) return;
    MapData* map = getMap(mapId);
    if (map == nullptr || !ensureGl()) return;
    GlScope scope(framebufferWidth, framebufferHeight, mapId, *map);
    glUniform1i(modeLocation, 0);
    drawQuad(x, y, size, size);
}

void draw(int framebufferWidth, int framebufferHeight, int mapId,
          float playerX, float playerZ, float forwardX, float forwardZ) {
    if (framebufferWidth <= 0 || framebufferHeight <= 0) return;
    MapData* map = getMap(mapId);
    if (map == nullptr || !ensureGl()) return;
    GlScope scope(framebufferWidth, framebufferHeight, mapId, *map);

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
    const float blocksPerPixel = static_cast<float>(1 << map->scale);
    const float column = (playerX - static_cast<float>(map->centerX)) / blocksPerPixel + HalfSize;
    const float row = (playerZ - static_cast<float>(map->centerZ)) / blocksPerPixel + HalfSize;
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
}

}
'''

UI_FUNCTIONS = r'''// CARTOGRAPHY: the cartography table screen (gui/cartography_table.png). Slots: 0 = map,
// 1 = paper / empty map / glass, 2 = result.
static Rect cartographySlotRect(const Layout& layout, int index) {
    static const float positions[3][2] = {{14.0f, 14.0f}, {14.0f, 51.0f}, {144.0f, 38.0f}};
    return guiRect(layout, positions[index][0], positions[index][1], 18.0f, 18.0f);
}

int InventoryUI::cartographySlotAt(int width, int height, double cursorX, double cursorY) const {
    if (width <= 0 || height <= 0) return -1;
    const Layout layout = makeLayout(width, height, false);
    for (int index = 0; index < 3; ++index) {
        if (cartographySlotRect(layout, index).contains(static_cast<float>(cursorX),
                                                        static_cast<float>(cursorY))) {
            return index;
        }
    }
    return -1;
}

void InventoryUI::drawCartography(int width, int height, const Inventory& inventory,
                                  const ItemStack& carried, double cursorX, double cursorY,
                                  const ChestState& state, GLuint atlas, GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0) return;
    blockAtlas = atlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();
    stonecutterRecipeTotal = 0;   // the scroll bar of the stonecutter is not used here

    if (!cartographyTried) {
        cartographyTried = true;
        static const char* const files[CartographyTextureCount] = {
            "assets/textures/gui/cartography_table.png",
            "assets/textures/gui/cartography_table/map.png",
            "assets/textures/gui/cartography_table/scaled_map.png",
            "assets/textures/gui/cartography_table/duplicated_map.png",
            "assets/textures/gui/cartography_table/locked.png",
            "assets/textures/gui/cartography_table/error.png"
        };
        for (int index = 0; index < CartographyTextureCount; ++index) {
            LoadedImage image;
            if (loadPngRgba(files[index], image)) {
                cartographyTextures[index] = createTexture(image);
                cartographySizes[index][0] = image.width;
                cartographySizes[index][1] = image.height;
            }
        }
    }
    enum { PanelTexture, MapTexture, ScaledTexture, DuplicatedTexture, LockedTexture, ErrorTexture };

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverTable = cartographySlotAt(width, height, cursorX, cursorY);
    const ItemStack& mapStack = state.slots[0];
    const ItemStack& materialStack = state.slots[1];
    const CartographyAction action = cartographyAction(mapStack, materialStack);
    const bool hasMap = cartographyIsMap(mapStack);
    int mapScale = 0;
    bool mapLocked = false;
    const bool mapKnown = hasMap && MapSystem::mapInfo(mapStack.durability, mapScale, mapLocked);

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height),
            0.06f, 0.06f, 0.06f, 0.72f, false);
    if (cartographyTextures[PanelTexture] != 0) {
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height,
                1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f,
                176.0f / static_cast<float>(std::max(1, cartographySizes[PanelTexture][0])),
                166.0f / static_cast<float>(std::max(1, cartographySizes[PanelTexture][1])));
        drawVertices(width, height, cartographyTextures[PanelTexture]);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < 3; ++index) {
            const Rect r = cartographySlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }
    const auto drawSprite = [&](int texture, float guiX, float guiY) {
        if (cartographyTextures[texture] == 0) return;
        vertices.clear();
        addQuad(layout.panel.x + guiX * s, layout.panel.y + guiY * s,
                static_cast<float>(cartographySizes[texture][0]) * s,
                static_cast<float>(cartographySizes[texture][1]) * s,
                1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
        drawVertices(width, height, cartographyTextures[texture]);
    };
    // the picture of the map in its frame; a smaller picture when it is zoomed out
    drawSprite(MapTexture, 67.0f, 13.0f);
    if (mapKnown) {
        const bool zooming = action == CartographyAction::Zoom;
        if (zooming) drawSprite(ScaledTexture, 67.0f, 13.0f);
        else if (action == CartographyAction::Copy) drawSprite(DuplicatedTexture, 67.0f, 13.0f);
        const float previewSize = (zooming ? 0.226f : 0.34f) * 128.0f * s;
        const float previewX = layout.panel.x + (zooming ? 85.0f : 86.0f) * s;
        const float previewY = layout.panel.y + (zooming ? 31.0f : 16.0f) * s;
        MapSystem::drawPreview(width, height, mapStack.durability, previewX, previewY, previewSize);
        if (mapLocked) drawSprite(LockedTexture, 35.0f, 31.0f);
    }
    if (hasMap && !materialStack.empty() && action == CartographyAction::None) {
        drawSprite(ErrorTexture, 35.0f, 31.0f);   // the map can not be zoomed / locked any more
    }
    vertices.clear();

    const float titleR = 0.25f;
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 6.0f * s, "Cartography Table", s,
            titleR, titleR, titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 73.0f * s, "Inventory", s,
            titleR, titleR, titleR, false);
    if (hoverSlot >= 0) {
        const Rect r = hoverSlot < static_cast<int>(Inventory::MainSlotCount)
            ? mainSlotRect(layout, hoverSlot)
            : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverTable == 0 || hoverTable == 1 || (hoverTable == 2 && action != CartographyAction::None)) {
        const Rect r = cartographySlotRect(layout, hoverTable);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    // The result is only shown as an icon: its map is created when it is taken.
    const ItemStack resultIcon = action == CartographyAction::None ? ItemStack{}
        : ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::FilledMap};
    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty()) return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool()) addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor()) addArmorIcon(r.x + pad, r.y + pad, size,
                                               stack.armor, stack.durability);
        else if (stack.isCraftItem()) addCraftItemIcon(r.x + pad, r.y + pad, size,
                                                       stack.craftItem, stack.durability);
        else addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawItem(cartographySlotRect(layout, 0), mapStack);
    drawItem(cartographySlotRect(layout, 1), materialStack);
    drawItem(cartographySlotRect(layout, 2), resultIcon);
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawCount(cartographySlotRect(layout, 1), materialStack);
    drawVertices(width, height, uiAtlas);

    // Tooltip (only while the cursor is empty).
    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0) hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverTable == 0) hovered = mapStack;
    else if (hoverTable == 1) hovered = materialStack;
    else if (hoverTable == 2) hovered = resultIcon;
    if (carried.empty() && !hovered.empty()) {
        std::string first = itemDisplayName(hovered);
        if (hoverTable == 2 || (hovered.isCraftItem() && hovered.craftItem == CraftItem::FilledMap)) {
            const char* what = hoverTable == 2
                ? (action == CartographyAction::Zoom ? "Zoomed out map"
                   : action == CartographyAction::Copy ? "Map copy" : "Locked map")
                : nullptr;
            if (what != nullptr) first = what;
        }
        const float lineAdvance = 10.0f * s;
        const float boxWidth = textWidth(first, s) + 8.0f * s;
        const float boxHeight = lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
            std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY = std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
            std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s,
                0.063f, 0.0f, 0.063f, 0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s,
                0.063f, 0.0f, 0.063f, 0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
    }
    drawVertices(width, height, uiAtlas);

    // Carried stack follows the cursor.
    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f,
                        slotBox, slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}

'''

MARK = "CARTOGRAPHY"

# ---- InventoryUI.hpp ------------------------------------------------------------------------
HPP_DECL_OLD = "    void drawChest(int width, int height, const Inventory& inventory,\n"
HPP_DECL_NEW = '''    // CARTOGRAPHY: 0 = map, 1 = paper / empty map / glass, 2 = result, -1 = none.
    int cartographySlotAt(int width, int height, double cursorX, double cursorY) const;
    void drawCartography(int width, int height, const Inventory& inventory,
                         const ItemStack& carried, double cursorX, double cursorY,
                         const ChestState& state, GLuint atlas, GLuint uiAtlas);
''' + HPP_DECL_OLD
HPP_MEMBER_OLD = "    bool nautilusPanelTried{false};\n"
HPP_MEMBER_NEW = HPP_MEMBER_OLD + '''    // CARTOGRAPHY: panel, map frame, scaled / duplicated map, locked, error (loaded on first use)
    static constexpr int CartographyTextureCount = 6;
    GLuint cartographyTextures[CartographyTextureCount]{};
    int cartographySizes[CartographyTextureCount][2]{};
    bool cartographyTried{false};
'''

# ---- InventoryUI.cpp ------------------------------------------------------------------------
CPP_INCLUDE_OLD = '#include "RecipeBook.hpp"\n'
CPP_INCLUDE_NEW = CPP_INCLUDE_OLD + '#include "Cartography.hpp"   // CARTOGRAPHY\n'
CPP_CLEAR_OLD = "    if (nautilusPanel != 0) {\n        glDeleteTextures(1, &nautilusPanel);\n"
CPP_CLEAR_NEW = '''    for (int index = 0; index < CartographyTextureCount; ++index) {   // CARTOGRAPHY
        if (cartographyTextures[index] != 0) glDeleteTextures(1, &cartographyTextures[index]);
        cartographyTextures[index] = 0;
    }
    cartographyTried = false;
''' + CPP_CLEAR_OLD
CPP_FUNC_OLD = "void InventoryUI::drawChest(int width, int height, const Inventory& inventory,\n"

# ---- main.cpp ---------------------------------------------------------------------------------
MAIN_INCLUDE_OLD = '#include "MapSystem.hpp"   // MAPS\n'
MAIN_INCLUDE_NEW = MAIN_INCLUDE_OLD + '#include "Cartography.hpp"   // CARTOGRAPHY\n'
MAIN_GLOBAL_OLD = "bool stonecutterOpen = false;\n"
MAIN_GLOBAL_NEW = MAIN_GLOBAL_OLD + "bool cartographyScreen = false;   // CARTOGRAPHY: the stonecutter screen slot is the table's\n"
MAIN_CLOSE_OLD = "        stonecutterOpen = false;\n        recipeBook.close();\n"
MAIN_CLOSE_NEW = "        stonecutterOpen = false;\n        cartographyScreen = false;   // CARTOGRAPHY\n        recipeBook.close();\n"
MAIN_TARGET_OLD = "                const bool stonecutterTarget = target.blockType == Block::Stonecutter;\n"
MAIN_TARGET_NEW = ("                const bool stonecutterTarget = target.blockType == Block::Stonecutter\n"
                   "                    || target.blockType == Block::CartographyTable;   // CARTOGRAPHY\n")
MAIN_CLICK_OLD = '''                const int stationSlot = inventoryUI.stonecutterSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY, hasStoneInput);
'''
MAIN_CLICK_NEW = '''                int stationSlot = inventoryUI.stonecutterSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY, hasStoneInput);
                if (cartographyScreen) {   // CARTOGRAPHY: slots 0 = map, 1 = material, 2 = result
                    const int tableSlot = inventoryUI.cartographySlotAt(
                        framebufferWidth, framebufferHeight, cursorX, cursorY);
                    stationSlot = tableSlot >= 0 ? 99 : -1;   // 99: no stonecutter branch runs
                    if (tableSlot == 0 || tableSlot == 1) {
                        ItemStack& target = tableSlot == 0 ? input : table.slots[1];
                        const bool accepted = tableSlot == 0 ? cartographyIsMap(carried)
                                                             : cartographyIsMaterial(carried);
                        if (shiftDown && carried.empty()) {
                            ItemStack moving = target;
                            insertStack(inventory, moving);
                            target = moving;
                        } else if (carried.empty()) {
                            if (leftClicked) placeCarried(target, carried);
                            else splitCarried(target, carried);
                        } else if (accepted) {
                            if (leftClicked) placeCarried(target, carried);
                            else splitCarried(target, carried);
                        }
                    } else if (tableSlot == 2 && carried.empty()) {
                        const CartographyAction action = cartographyAction(input, table.slots[1]);
                        ItemStack made;
                        if (action != CartographyAction::None
                            && cartographyMake(action, input, made)) {
                            if (action != CartographyAction::Copy) input = {};
                            ItemStack& material = table.slots[1];
                            if (--material.count <= 0) material = {};
                            carried = made;
                        }
                    }
                }
'''
MAIN_CLICK_ANCHOR_BEFORE = "                ChestState& stonecutter = chests.open(\n                    stonecutterX, stonecutterY, stonecutterZ);\n"
MAIN_CLICK_ANCHOR_AFTER = ("                ChestState& stonecutter = chests.open(\n"
                           "                    stonecutterX, stonecutterY, stonecutterZ);\n"
                           "                ChestState& table = stonecutter;   // CARTOGRAPHY\n")
MAIN_OPEN_OLD = "            } else if (target.blockType == Block::Stonecutter) {\n                stonecutterX = target.block.x;\n"
MAIN_OPEN_NEW = '''            } else if (target.blockType == Block::CartographyTable) {   // CARTOGRAPHY
                stonecutterX = target.block.x;
                stonecutterY = target.block.y;
                stonecutterZ = target.block.z;
                chests.open(stonecutterX, stonecutterY, stonecutterZ);
                selectedStonecutterRecipe = -1;
                stonecutterOpen = true;
                cartographyScreen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
''' + MAIN_OPEN_OLD + "                cartographyScreen = false;   // CARTOGRAPHY\n"
MAIN_DRAW_OLD = '''                inventoryUI.drawStonecutter(width, height, inventory, carried,
                    cursorX, cursorY,
                    station != nullptr ? *station : emptyStation,
                    selectedStonecutterRecipe, textureAtlas, uiAtlas);
'''
MAIN_DRAW_NEW = '''                if (cartographyScreen) {   // CARTOGRAPHY
                    inventoryUI.drawCartography(width, height, inventory, carried,
                        cursorX, cursorY,
                        station != nullptr ? *station : emptyStation, textureAtlas, uiAtlas);
                } else {
                    inventoryUI.drawStonecutter(width, height, inventory, carried,
                        cursorX, cursorY,
                        station != nullptr ? *station : emptyStation,
                        selectedStonecutterRecipe, textureAtlas, uiAtlas);
                }
'''


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1
    needed = ["src/main.cpp", "src/InventoryUI.cpp", "src/InventoryUI.hpp", "src/MapSystem.cpp",
              "src/MapSystem.hpp"]
    texts = {}
    for path in needed:
        if not os.path.exists(os.path.join(ROOT, path)):
            print("Missing %s: run apply_maps_items.py and apply_maps_system.py first." % path)
            return 1
        texts[path] = read(os.path.join(ROOT, path))
    if "CartographyTable" not in read(os.path.join(ROOT, "src/Chunk.hpp")):
        print("Block::CartographyTable does not exist: run apply_cartography_table.py first.")
        return 1

    errors = []

    def replace_once(path, old, new, marker):
        text = texts[path]
        if marker in text:
            return
        count = text.count(old)
        if count != 1:
            errors.append("%s: anchor found %d times (expected 1): %r" % (path, count, old[:70]))
            return
        texts[path] = text.replace(old, new, 1)

    ui_hpp, ui_cpp, main_cpp = "src/InventoryUI.hpp", "src/InventoryUI.cpp", "src/main.cpp"
    replace_once(ui_hpp, HPP_DECL_OLD, HPP_DECL_NEW, "drawCartography(")
    replace_once(ui_hpp, HPP_MEMBER_OLD, HPP_MEMBER_NEW, "CartographyTextureCount")
    replace_once(ui_cpp, CPP_INCLUDE_OLD, CPP_INCLUDE_NEW, '#include "Cartography.hpp"')
    replace_once(ui_cpp, CPP_CLEAR_OLD, CPP_CLEAR_NEW, "cartographyTextures[index] = 0;")
    replace_once(ui_cpp, CPP_FUNC_OLD, UI_FUNCTIONS + CPP_FUNC_OLD, "InventoryUI::drawCartography(")
    replace_once(main_cpp, MAIN_INCLUDE_OLD, MAIN_INCLUDE_NEW, '#include "Cartography.hpp"')
    replace_once(main_cpp, MAIN_GLOBAL_OLD, MAIN_GLOBAL_NEW, "bool cartographyScreen")
    replace_once(main_cpp, MAIN_CLOSE_OLD, MAIN_CLOSE_NEW, "cartographyScreen = false;   // CARTOGRAPHY\n        recipeBook")
    replace_once(main_cpp, MAIN_TARGET_OLD, MAIN_TARGET_NEW, "target.blockType == Block::CartographyTable;   // CARTOGRAPHY")
    replace_once(main_cpp, MAIN_CLICK_ANCHOR_BEFORE, MAIN_CLICK_ANCHOR_AFTER, "ChestState& table = stonecutter;")
    replace_once(main_cpp, MAIN_CLICK_OLD, MAIN_CLICK_NEW, "cartographySlotAt(")
    replace_once(main_cpp, MAIN_OPEN_OLD, MAIN_OPEN_NEW, "Block::CartographyTable) {   // CARTOGRAPHY")
    replace_once(main_cpp, MAIN_DRAW_OLD, MAIN_DRAW_NEW, "inventoryUI.drawCartography(")

    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1

    texts["src/Cartography.hpp"] = CARTOGRAPHY_HPP
    texts["src/MapSystem.hpp"] = MAP_HPP
    texts["src/MapSystem.cpp"] = MAP_CPP

    changed = []
    for path, text in texts.items():
        full = os.path.join(ROOT, path)
        old = read(full) if os.path.exists(full) else None
        if old == text:
            continue
        if old is not None:
            backup = full + ".before_cartography_ui"
            if not os.path.exists(backup):
                shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)
    print("Cartography table screen applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
