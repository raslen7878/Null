#include "MapSystem.hpp"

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
constexpr int UpdateRadius = 70; // blocks around the player that are refreshed
constexpr int MaximumScale = 4;  // scale s: 1 pixel = 2^s blocks

struct MapData {
    int centerX{0};
    int centerZ{0};
    int scale{0};                     // 0..MaximumScale
    bool locked{false};               // a locked map is never redrawn
    std::vector<std::uint8_t> pixels; // RGBA, row 0 = smallest z
    bool needsSave{false};
    float saveTimer{0.0f};
    int nextRow{0};
    unsigned version{1}; // grows with every change (texture upload)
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
    if ((value % divisor != 0) && ((value < 0) != (divisor < 0)))
        --quotient;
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
    if (!out)
        return false;
    out.write("MAP2", 4);
    writeInt32(out, map.centerX);
    writeInt32(out, map.centerZ);
    writeInt32(out, map.scale);
    writeInt32(out, map.locked ? 1 : 0);
    out.write(reinterpret_cast<const char*>(map.pixels.data()),
              static_cast<std::streamsize>(map.pixels.size()));
    if (!out)
        return false;
    map.needsSave = false;
    return true;
}

MapData* getMap(int id) {
    if (id <= 0)
        return nullptr;
    const auto found = maps.find(id);
    if (found != maps.end())
        return &found->second;
    std::ifstream in(mapPath(id), std::ios::binary);
    if (!in)
        return nullptr;
    char magic[4] = {};
    in.read(magic, 4);
    std::int32_t centerX = 0;
    std::int32_t centerZ = 0;
    const std::string kind(magic, 4); // MAP1 = the first format (scale 0, not locked)
    if (!in || (kind != "MAP1" && kind != "MAP2") || !readInt32(in, centerX) ||
        !readInt32(in, centerZ)) {
        return nullptr;
    }
    MapData map;
    map.centerX = centerX;
    map.centerZ = centerZ;
    if (kind == "MAP2") {
        std::int32_t scale = 0;
        std::int32_t locked = 0;
        if (!readInt32(in, scale) || !readInt32(in, locked))
            return nullptr;
        map.scale = std::clamp(static_cast<int>(scale), 0, MaximumScale);
        map.locked = locked != 0;
    }
    map.pixels.resize(MapBytes);
    in.read(reinterpret_cast<char*>(map.pixels.data()), static_cast<std::streamsize>(MapBytes));
    if (!in)
        return nullptr;
    return &(maps[id] = std::move(map));
}

void writeNextId() {
    std::error_code error;
    std::filesystem::create_directories(mapsDirectory, error);
    std::ofstream out(mapsDirectory / "next_id.txt", std::ios::trunc);
    if (out)
        out << nextMapId << '\n';
}

// ---- colours --------------------------------------------------------------------------

std::array<std::uint8_t, 3> averageTileColor(int tile) {
    std::array<std::uint8_t, 3> fallback{128, 128, 128};
    if (atlasPixels.empty() || tile < 0)
        return fallback;
    const int cell = TextureAtlasLayout::BlockTileSize + 2 * TextureAtlasLayout::BlockPadding;
    const int originX =
        (tile % TextureAtlasLayout::BlockColumns) * cell + TextureAtlasLayout::BlockPadding;
    const int originY =
        (tile / TextureAtlasLayout::BlockColumns) * cell + TextureAtlasLayout::BlockPadding;
    long red = 0;
    long green = 0;
    long blue = 0;
    long count = 0;
    for (int y = 0; y < TextureAtlasLayout::BlockTileSize; ++y) {
        for (int x = 0; x < TextureAtlasLayout::BlockTileSize; ++x) {
            const int px = originX + x;
            const int py = originY + y;
            if (px >= atlasWidth || py >= atlasHeight)
                continue;
            const std::size_t index = (static_cast<std::size_t>(py) * atlasWidth + px) * 4;
            if (atlasPixels[index + 3] < 128)
                continue;
            red += atlasPixels[index];
            green += atlasPixels[index + 1];
            blue += atlasPixels[index + 2];
            ++count;
        }
    }
    if (count == 0)
        return fallback;
    return {static_cast<std::uint8_t>(red / count), static_cast<std::uint8_t>(green / count),
            static_cast<std::uint8_t>(blue / count)};
}

std::array<std::uint8_t, 3> colorForBlock(Block block) {
    const int key = static_cast<int>(block);
    const auto cached = colorCache.find(key);
    if (cached != colorCache.end())
        return cached->second;
    std::array<std::uint8_t, 3> color;
    if (block == Block::Grass) {
        color = {127, 178, 56};
    } else if (block == Block::Leaves || block == Block::JungleLeaves ||
               block == Block::AcaciaLeaves || block == Block::MangroveLeaves) {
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
    if (!world.isChunkLoadedAt(x, z))
        return false;
    const int surface = world.terrainHeightAt(x, z);
    Block block = Block::Air;
    int foundY = 0;
    bool found = false;
    for (int y = surface + 24; y >= surface - 6; --y) {
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, here))
            continue;
        if (here == Block::Air || isPlantBlock(here))
            continue;
        block = here;
        foundY = y;
        found = true;
        break;
    }
    if (!found)
        return false;

    if (isWaterBlock(block)) {
        int depth = 0;
        for (int y = foundY - 1; y >= foundY - 12; --y) {
            Block below = Block::Air;
            if (!world.tryGetBlockAtWorld(x, y, z, below) || !isWaterBlock(below))
                break;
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
        if (foundY > northHeight)
            relief = 1.0f;
        else if (foundY < northHeight)
            relief = 0.71f;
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
    if (program != 0)
        return true;
    if (glFailed)
        return false;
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
        x, y, 0.0f, 0.0f, x + width, y,          1.0f, 0.0f, x + width, y + height, 1.0f, 1.0f,
        x, y, 0.0f, 0.0f, x + width, y + height, 1.0f, 1.0f, x,         y + height, 0.0f, 1.0f,
    };
    drawTriangles(data, 6);
}

void drawSolidQuad(float x, float y, float width, float height, float r, float g, float b) {
    glUniform1i(modeLocation, 1);
    glUniform4f(colorLocation, r, g, b, 1.0f);
    drawQuad(x, y, width, height);
}

void drawSolidTriangle(float ax, float ay, float bx, float by, float cx, float cy, float r, float g,
                       float b) {
    glUniform1i(modeLocation, 1);
    glUniform4f(colorLocation, r, g, b, 1.0f);
    const float data[] = {ax, ay, 0.0f, 0.0f, bx, by, 0.0f, 0.0f, cx, cy, 0.0f, 0.0f};
    drawTriangles(data, 3);
}

} // namespace

bool initialize(const std::filesystem::path& worldDirectory) {
    mapsDirectory = worldDirectory / "maps";
    maps.clear();
    nextMapId = 1;
    std::error_code error;
    std::ifstream in(mapsDirectory / "next_id.txt");
    int stored = 0;
    if (in && (in >> stored) && stored > 0)
        nextMapId = stored;
    // never reuse an id that already has a file
    if (std::filesystem::is_directory(mapsDirectory, error)) {
        for (const auto& entry : std::filesystem::directory_iterator(mapsDirectory, error)) {
            const std::string name = entry.path().filename().string();
            if (name.rfind("map_", 0) != 0)
                continue;
            const int id = std::atoi(name.c_str() + 4);
            if (id >= nextMapId)
                nextMapId = id + 1;
        }
    }
    return true;
}

void shutdown() {
    for (auto& entry : maps) {
        if (entry.second.needsSave)
            saveMap(entry.first, entry.second);
    }
    maps.clear();
    if (texture != 0)
        glDeleteTextures(1, &texture);
    if (vbo != 0)
        glDeleteBuffers(1, &vbo);
    if (vao != 0)
        glDeleteVertexArrays(1, &vao);
    if (program != 0)
        glDeleteProgram(program);
    texture = vbo = vao = program = 0;
    uploadedId = -1;
}

namespace {

int storeNewMap(MapData map) {
    const int id = nextMapId;
    if (!saveMap(id, map))
        return 0;
    ++nextMapId;
    writeNextId();
    maps[id] = std::move(map);
    return id;
}

} // namespace

// BURIED_TREASURE: maps/mark_<id>.txt holds the block of the X.
void setTreasureMark(int mapId, int blockX, int blockZ) {
    std::ofstream(mapsDirectory / ("mark_" + std::to_string(mapId) + ".txt"), std::ios::trunc)
        << blockX << ' ' << blockZ << '\n';
}

int createMap(int blockX, int blockZ) {
    if (mapsDirectory.empty())
        return 0;
    MapData map;
    map.centerX = floorDiv(blockX + HalfSize, MapSize) * MapSize;
    map.centerZ = floorDiv(blockZ + HalfSize, MapSize) * MapSize;
    fillParchment(map.pixels);
    return storeNewMap(std::move(map));
}

bool mapInfo(int mapId, int& scale, bool& locked) {
    const MapData* map = getMap(mapId);
    if (map == nullptr)
        return false;
    scale = map->scale;
    locked = map->locked;
    return true;
}

int cloneMap(int mapId, bool lock) {
    const MapData* source = getMap(mapId);
    if (source == nullptr || mapsDirectory.empty())
        return 0;
    MapData copy = *source;
    copy.locked = lock || source->locked;
    copy.needsSave = false;
    copy.saveTimer = 0.0f;
    ++copy.version;
    return storeNewMap(std::move(copy));
}

int zoomOutMap(int mapId) {
    const MapData* source = getMap(mapId);
    if (source == nullptr || mapsDirectory.empty() || source->scale >= MaximumScale ||
        source->locked) {
        return 0;
    }
    MapData zoomed; // the new map is blank: it is drawn while somebody holds it
    zoomed.centerX = source->centerX;
    zoomed.centerZ = source->centerZ;
    zoomed.scale = source->scale + 1;
    fillParchment(zoomed.pixels);
    return storeNewMap(std::move(zoomed));
}

void captureBlockAtlas(const unsigned char* rgba, int width, int height) {
    if (rgba == nullptr || width <= 0 || height <= 0)
        return;
    atlasWidth = width;
    atlasHeight = height;
    atlasPixels.assign(rgba, rgba + static_cast<std::size_t>(width) * height * 4);
    colorCache.clear();
}

void update(World& world, int mapId, float playerX, float playerZ, float deltaTime) {
    MapData* map = getMap(mapId);
    if (map == nullptr)
        return;
    if (map->locked)
        return;
    const int playerBlockX = static_cast<int>(std::floor(playerX));
    const int playerBlockZ = static_cast<int>(std::floor(playerZ));
    const int blocksPerPixel = 1 << map->scale;
    bool changed = false;
    for (int step = 0; step < RowsPerFrame; ++step) {
        const int row = map->nextRow;
        map->nextRow = (map->nextRow + 1) % MapSize;
        const int worldZ = map->centerZ + (row - HalfSize) * blocksPerPixel + blocksPerPixel / 2;
        if (std::abs(worldZ - playerBlockZ) > UpdateRadius)
            continue;
        for (int column = 0; column < MapSize; ++column) {
            const int worldX =
                map->centerX + (column - HalfSize) * blocksPerPixel + blocksPerPixel / 2;
            if (std::abs(worldX - playerBlockX) > UpdateRadius)
                continue;
            std::array<std::uint8_t, 3> color{};
            if (!sampleColumn(world, worldX, worldZ, color))
                continue;
            std::uint8_t* pixel =
                &map->pixels[(static_cast<std::size_t>(row) * MapSize + column) * 4];
            if (pixel[0] == color[0] && pixel[1] == color[1] && pixel[2] == color[2])
                continue;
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
        if (depthWasOn)
            glEnable(GL_DEPTH_TEST);
        if (cullWasOn)
            glEnable(GL_CULL_FACE);
        if (!blendWasOn)
            glDisable(GL_BLEND);
    }
};

} // namespace

void drawPreview(int framebufferWidth, int framebufferHeight, int mapId, float x, float y,
                 float size) {
    if (framebufferWidth <= 0 || framebufferHeight <= 0 || size <= 0.0f)
        return;
    MapData* map = getMap(mapId);
    if (map == nullptr || !ensureGl())
        return;
    GlScope scope(framebufferWidth, framebufferHeight, mapId, *map);
    glUniform1i(modeLocation, 0);
    drawQuad(x, y, size, size);
}

void draw(int framebufferWidth, int framebufferHeight, int mapId, float playerX, float playerZ,
          float forwardX, float forwardZ) {
    if (framebufferWidth <= 0 || framebufferHeight <= 0)
        return;
    MapData* map = getMap(mapId);
    if (map == nullptr || !ensureGl())
        return;
    GlScope scope(framebufferWidth, framebufferHeight, mapId, *map);

    const int scale = std::max(1, framebufferHeight / 480);
    const float size = static_cast<float>(MapSize * scale);
    const float margin = 12.0f * static_cast<float>(scale);
    const float x = static_cast<float>(framebufferWidth) - size - margin;
    const float y = static_cast<float>(framebufferHeight) - size - margin;
    const float border = 3.0f * static_cast<float>(scale);
    drawSolidQuad(x - border, y - border, size + 2.0f * border, size + 2.0f * border, 0.24f, 0.16f,
                  0.08f);
    glUniform1i(modeLocation, 0);
    drawQuad(x, y, size, size);

    // the player: a small arrow that points where the player looks
    const float blocksPerPixel = static_cast<float>(1 << map->scale);
    float column = (playerX - static_cast<float>(map->centerX)) / blocksPerPixel + HalfSize;
    float row = (playerZ - static_cast<float>(map->centerZ)) / blocksPerPixel + HalfSize;
    // BURIED_TREASURE: the red X. Off the map, the arrow stays on the edge to show the way.
    static std::unordered_map<std::string, std::pair<bool, std::pair<int, int>>> marks;
    const std::string markFile =
        (mapsDirectory / ("mark_" + std::to_string(mapId) + ".txt")).string();
    auto found = marks.find(markFile);
    if (found == marks.end()) {
        std::pair<int, int> at{0, 0};
        std::ifstream in(markFile);
        const bool has = static_cast<bool>(in >> at.first >> at.second);
        found = marks.emplace(markFile, std::make_pair(has, at)).first;
    }
    if (found->second.first) {
        const float unit = static_cast<float>(scale);
        const float markX =
            x + ((static_cast<float>(found->second.second.first - map->centerX)) / blocksPerPixel +
                 HalfSize) * unit;
        const float markY =
            y + ((static_cast<float>(found->second.second.second - map->centerZ)) / blocksPerPixel +
                 HalfSize) * unit;
        for (float side : {-1.0f, 1.0f}) {
            const float a = 4.0f * unit;
            const float t = 1.5f * unit;
            drawSolidTriangle(markX - a, markY - side * a, markX - a + t, markY - side * a,
                              markX + a, markY + side * a, 0.85f, 0.05f, 0.05f);
            drawSolidTriangle(markX - a, markY - side * a, markX + a, markY + side * a,
                              markX + a - t, markY + side * a, 0.85f, 0.05f, 0.05f);
        }
        column = std::clamp(column, 3.0f, static_cast<float>(MapSize) - 4.0f);
        row = std::clamp(row, 3.0f, static_cast<float>(MapSize) - 4.0f);
    }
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
            drawSolidTriangle(
                centerX + dx * (5.0f + grow) * unit, centerY + dz * (5.0f + grow) * unit,
                centerX - dx * (3.0f + grow) * unit + perpX * (3.0f + grow) * unit,
                centerY - dz * (3.0f + grow) * unit + perpY * (3.0f + grow) * unit,
                centerX - dx * (3.0f + grow) * unit - perpX * (3.0f + grow) * unit,
                centerY - dz * (3.0f + grow) * unit - perpY * (3.0f + grow) * unit, r, g, b);
        };
        arrow(1.0f, 0.0f, 0.0f, 0.0f);
        arrow(0.0f, 1.0f, 1.0f, 1.0f);
    }
}

} // namespace MapSystem
