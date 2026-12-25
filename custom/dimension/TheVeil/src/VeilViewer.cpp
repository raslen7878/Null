#include "VeilWorld.hpp"
#include "VeilMesh.hpp"
#include "VeilCreaturePhysics.hpp"
#include "VeilCreatureAI.hpp"
#include "VeilCreatureEmergence.hpp"
#include "VeilCreatureStalker.hpp"
#include "VeilCreatureSounds.hpp"
#include "VeilAudio.hpp"

#include <GL/glew.h>
#include <GLFW/glfw3.h>
#include <png.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <condition_variable>
#include <cstdint>
#include <cstdlib>
#include <deque>
#include <filesystem>
#include <iostream>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <set>
#include <string>
#include <thread>
#include <unordered_map>
#include <utility>
#include <vector>

namespace {

constexpr float Pi = 3.14159265358979323846f;
constexpr int ViewChunkRadius = 3;
constexpr int VertexStride = 8;
constexpr int TerrainVertexStride = 9;

struct Vec3 {
    float x;
    float y;
    float z;
};

Vec3 operator+(Vec3 a, Vec3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
Vec3 operator-(Vec3 a, Vec3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
Vec3 operator*(Vec3 a, float scalar) { return {a.x * scalar, a.y * scalar, a.z * scalar}; }
float dot(Vec3 a, Vec3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
Vec3 cross(Vec3 a, Vec3 b) {
    return {a.y * b.z - a.z * b.y,
            a.z * b.x - a.x * b.z,
            a.x * b.y - a.y * b.x};
}

Vec3 normalize(Vec3 value) {
    const float length = std::sqrt(dot(value, value));
    return length > 0.00001f ? value * (1.0f / length) : Vec3{0.0f, 0.0f, -1.0f};
}

struct Mat4 {
    std::array<float, 16> value{};
};

Mat4 perspective(float fovDegrees, float aspect, float nearPlane, float farPlane) {
    Mat4 result{};
    const float f = 1.0f / std::tan(fovDegrees * Pi / 360.0f);
    result.value[0] = f / aspect;
    result.value[5] = f;
    result.value[10] = (farPlane + nearPlane) / (nearPlane - farPlane);
    result.value[11] = -1.0f;
    result.value[14] = (2.0f * farPlane * nearPlane) / (nearPlane - farPlane);
    return result;
}

Mat4 lookAt(Vec3 eye, Vec3 target) {
    const Vec3 forward = normalize(target - eye);
    const Vec3 right = normalize(cross(forward, {0.0f, 1.0f, 0.0f}));
    const Vec3 up = cross(right, forward);
    Mat4 result{};
    result.value = {
        right.x, up.x, -forward.x, 0.0f,
        right.y, up.y, -forward.y, 0.0f,
        right.z, up.z, -forward.z, 0.0f,
        -dot(right, eye), -dot(up, eye), dot(forward, eye), 1.0f
    };
    return result;
}

struct Camera {
    Vec3 position{};
    float yaw{-90.0f};
    float pitch{-15.0f};

    Vec3 forward() const {
        const float yawRadians = yaw * Pi / 180.0f;
        const float pitchRadians = pitch * Pi / 180.0f;
        return normalize({std::cos(yawRadians) * std::cos(pitchRadians),
                          std::sin(pitchRadians),
                          std::sin(yawRadians) * std::cos(pitchRadians)});
    }
};

struct InputState {
    Camera camera;
    bool firstMouse{true};
    double lastMouseX{0.0};
    double lastMouseY{0.0};
    float speed{12.0f};
};

struct RenderBatch {
    veil_dim::Block block;
    GLuint vao{0};
    GLuint vbo{0};
    GLsizei vertexCount{0};
    GLuint texture{0};
};

struct EffectMesh {
    GLuint vao{0};
    GLuint vbo{0};
    GLsizei vertexCount{0};
};

struct DebrisChip {
    float x{0.0f};
    float y{0.0f};
    float z{0.0f};
    float vx{0.0f};
    float vy{0.0f};
    float vz{0.0f};
    float size{0.3f};
    float angleX{0.0f};
    float angleY{0.0f};
    float spin{0.0f};
    float life{0.0f};
    bool settled{false};
};

struct DustPuff {
    float x{0.0f};
    float y{0.0f};
    float z{0.0f};
    float vx{0.0f};
    float vy{0.0f};
    float vz{0.0f};
    float size{1.0f};
    float growth{0.6f};
    float age{0.0f};
    float life{3.0f};
};

struct EmergenceEffects {
    EffectMesh cracks;
    GLsizei crackVertices{0};        // all crack vertices
    GLsizei crackInnerVertices{0};   // the ones inside the future crater
    EffectMesh debris;
    EffectMesh dust;
    GLuint dustTexture{0};
    std::vector<DebrisChip> chips;
    std::vector<DustPuff> puffs;
    std::uint32_t random{0xA17E5EEDu};
    float centerX{0.0f};
    float centerZ{0.0f};
};

struct ChunkEntry {
    int x;
    int z;
    std::shared_ptr<veil_dim::Chunk> chunk;
    std::vector<RenderBatch> batches;
    bool meshDirty{false};
};

struct Face {
    Vec3 normal;
    std::array<Vec3, 4> corners;
};

const std::array<Face, 6> Faces{{
    {{0.0f, 0.0f, -1.0f}, {{{0, 0, 0}, {0, 1, 0}, {1, 1, 0}, {1, 0, 0}}}},
    {{0.0f, 0.0f, 1.0f},  {{{1, 0, 1}, {1, 1, 1}, {0, 1, 1}, {0, 0, 1}}}},
    {{-1.0f, 0.0f, 0.0f}, {{{0, 0, 1}, {0, 1, 1}, {0, 1, 0}, {0, 0, 0}}}},
    {{1.0f, 0.0f, 0.0f},  {{{1, 0, 0}, {1, 1, 0}, {1, 1, 1}, {1, 0, 1}}}},
    {{0.0f, 1.0f, 0.0f},  {{{0, 1, 0}, {0, 1, 1}, {1, 1, 1}, {1, 1, 0}}}},
    {{0.0f, -1.0f, 0.0f}, {{{0, 0, 1}, {0, 0, 0}, {1, 0, 0}, {1, 0, 1}}}}
}};

const std::array<std::array<float, 2>, 6> FaceUvs{{
    {{0, 0}}, {{0, 1}}, {{1, 1}}, {{0, 0}}, {{1, 1}}, {{1, 0}}
}};

InputState* activeInput = nullptr;
std::map<int, GLuint> textureCache;

void cursorPosition(GLFWwindow*, double x, double y) {
    if (activeInput == nullptr) return;
    if (activeInput->firstMouse) {
        activeInput->lastMouseX = x;
        activeInput->lastMouseY = y;
        activeInput->firstMouse = false;
        return;
    }

    constexpr float sensitivity = 0.10f;
    activeInput->camera.yaw += static_cast<float>(x - activeInput->lastMouseX) * sensitivity;
    activeInput->camera.pitch -= static_cast<float>(y - activeInput->lastMouseY) * sensitivity;
    activeInput->camera.pitch = std::clamp(activeInput->camera.pitch, -88.0f, 88.0f);
    activeInput->lastMouseX = x;
    activeInput->lastMouseY = y;
}

void focusChanged(GLFWwindow*, int focused) {
    if (focused && activeInput != nullptr) activeInput->firstMouse = true;
}

GLuint compileShader(GLenum type, const char* source) {
    const GLuint shader = glCreateShader(type);
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint success = GL_FALSE;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
    if (success == GL_FALSE) {
        GLint length = 0;
        glGetShaderiv(shader, GL_INFO_LOG_LENGTH, &length);
        std::string message(static_cast<std::size_t>(std::max(length, 1)), '\0');
        glGetShaderInfoLog(shader, length, nullptr, message.data());
        std::cerr << "Shader compilation failed: " << message << '\n';
        glDeleteShader(shader);
        return 0;
    }
    return shader;
}

GLuint createProgram() {
    constexpr const char* vertexSource = R"(#version 330 core
layout (location = 0) in vec3 positionIn;
layout (location = 3) in vec2 legData;
layout (location = 1) in vec2 uv;
layout (location = 2) in vec3 normal;
uniform mat4 projection;
uniform mat4 view;
uniform vec3 modelOffset;
uniform float modelYaw;
out vec2 fragmentUv;
out vec3 fragmentNormal;
out vec3 fragmentWorld;
out float fragmentDistance;
uniform float animTime;
uniform float animAmount;
uniform float walkBlend;
uniform float walkPhase;
uniform float turnAmount;
uniform float screamAmount;
uniform float modelHeight;
layout (location = 4) in float terrainGlowIn;
out float fragmentTerrainGlow;

// Procedural "skeleton-less" animation: the mesh is one rigid piece, so the
// vertices are bent by height. animAmount is 0 for terrain (no change).
vec3 animatePosition(vec3 pos) {
    if (animAmount <= 0.0) return pos;
    float h = clamp(pos.y / max(modelHeight, 0.001), 0.0, 1.0);
    float w = h * h;
    float t = animTime;
    vec3 p = pos;
    // breathing
    float breath = sin(t * 1.25);
    p.xz *= 1.0 + 0.012 * breath;
    p.y += breath * 0.018 * h;
    // Slow, asymmetric movement keeps the upper roots from looking rigid.
    p.x += sin(t * 0.83 + pos.z * 0.7 + pos.y * 0.45) * 0.075 * w;
    p.z += cos(t * 0.71 + pos.x * 0.65 + pos.y * 0.5) * 0.075 * w;
    // Flexible root tips trail behind the gait.
    float tipWeight = h * (0.25 + 0.75 * legData.x);
    float tipPhase = t * 2.1 + pos.y * 3.8 + pos.z * 2.4;
    p.x += sin(tipPhase) * (0.025 + 0.055 * walkBlend) * tipWeight;
    p.z += cos(tipPhase * 0.87 + pos.x * 1.7)
        * (0.025 + 0.07 * walkBlend) * tipWeight;
    // A soft body bob and forward lean sync to each crawling stride.
    float gait = walkPhase * 1.45;
    float bodyBob = abs(sin(gait * 2.0)) * 0.09 * walkBlend;
    p.y += bodyBob * (0.35 + 0.65 * h);
    p.z += walkBlend * 0.18 * w;
    p.x -= turnAmount * 0.12 * w;
    p.z += turnAmount * 0.16 * w;
    // Low roots alternate their reach and lift instead of sliding together.
    float lw = legData.x;
    float legCycle = gait + legData.y;
    float stride = sin(legCycle);
    float lift = max(cos(legCycle), 0.0);
    p.z += stride * 0.34 * lw * walkBlend;
    p.y += lift * 0.24 * lw * walkBlend;
    p.x += cos(legCycle * 0.5) * 0.11 * lw * walkBlend;
    p.x += turnAmount * sin(legData.y) * 0.16 * lw;
    // Scream: arches back, flares its roots and shudders.
    float sc = screamAmount;
    p.y *= 1.0 + 0.10 * sc;
    p.z -= sc * 0.55 * w;
    p.xz *= 1.0 + 0.16 * sc * (1.0 - 0.5 * h);
    p.x += sin(t * 41.0 + pos.y * 7.0) * 0.05 * sc * (0.3 + h);
    p.z += cos(t * 37.0 + pos.x * 6.0) * 0.045 * sc * (0.3 + h);
    return p;
}

void main() {
    vec3 position = animatePosition(positionIn);
    fragmentUv = uv;
    fragmentTerrainGlow = terrainGlowIn;
    float c = cos(modelYaw);
    float s = sin(modelYaw);
    vec3 rotated = vec3(c * position.x + s * position.z, position.y,
                        -s * position.x + c * position.z);
    fragmentNormal = vec3(c * normal.x + s * normal.z, normal.y,
                          -s * normal.x + c * normal.z);
    vec3 worldPos = rotated + modelOffset;
    fragmentWorld = worldPos;
    vec4 viewPos = view * vec4(worldPos, 1.0);
    fragmentDistance = length(viewPos.xyz);
    gl_Position = projection * viewPos;
})";
    constexpr const char* fragmentSource = R"(#version 330 core
in vec2 fragmentUv;
in vec3 fragmentNormal;
in vec3 fragmentWorld;
in float fragmentDistance;
in float fragmentTerrainGlow;
uniform sampler2D blockTexture;
uniform int isWater;
uniform int isEmissive;
uniform vec3 cameraPos;
uniform vec3 fogColor;
uniform float fogStart;
uniform float fogEnd;
uniform float rimAmount;
uniform float shadowAlpha;
uniform float effectFade;
out vec4 fragmentColor;
void main() {
    vec4 texel = texture(blockTexture, fragmentUv);
    if (texel.a < 0.12) discard;
    vec3 lightDirection = normalize(vec3(-0.4, 0.9, 0.3));
    float light = 0.43 + 0.57 * max(dot(normalize(fragmentNormal), lightDirection), 0.0);
    vec3 tint = isWater == 1 ? vec3(0.52, 0.65, 0.78) : vec3(0.76, 0.77, 0.84);
    float fog = smoothstep(fogStart, fogEnd, fragmentDistance);

    // Ground shadow: a soft dark disc, uv is the quad's 0..1 square.
    if (shadowAlpha > 0.0) {
        float d = length(fragmentUv - vec2(0.5)) * 2.0;
        float a = shadowAlpha * (1.0 - smoothstep(0.25, 1.0, d)) * (1.0 - fog);
        fragmentColor = vec4(0.0, 0.0, 0.0, a);
        return;
    }

    // Rim light: faint cold glow on silhouette edges (abs: winding unknown).
    vec3 viewDir = normalize(cameraPos - fragmentWorld);
    float facing = abs(dot(normalize(fragmentNormal), viewDir));
    float rim = pow(1.0 - clamp(facing, 0.0, 1.0), 3.0) * rimAmount;
    vec3 color = texel.rgb * tint * light + vec3(0.20, 0.30, 0.48) * rim
        + vec3(0.08, 0.42, 1.35) * fragmentTerrainGlow;
    if (isEmissive == 1) {
        color = texel.rgb * vec3(0.85, 1.55, 2.4)
            + vec3(0.03, 0.30, 0.95);
    }

    fragmentColor = vec4(mix(color, fogColor, fog), texel.a * (1.0 - effectFade));
})";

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
        GLint length = 0;
        glGetProgramiv(program, GL_INFO_LOG_LENGTH, &length);
        std::string message(static_cast<std::size_t>(std::max(length, 1)), '\0');
        glGetProgramInfoLog(program, length, nullptr, message.data());
        std::cerr << "Shader linking failed: " << message << '\n';
        glDeleteProgram(program);
        return 0;
    }
    return program;
}

bool loadPng(const std::filesystem::path& path, png_image& image,
             std::vector<png_byte>& pixels) {
    image = {};
    image.version = PNG_IMAGE_VERSION;
    if (png_image_begin_read_from_file(&image, path.c_str()) == 0) {
        std::cerr << "Could not read texture " << path << ": "
                  << image.message << '\n';
        return false;
    }
    image.format = PNG_FORMAT_RGBA;
    pixels.resize(PNG_IMAGE_SIZE(image));
    if (png_image_finish_read(&image, nullptr, pixels.data(), 0, nullptr) == 0) {
        std::cerr << "Could not decode texture " << path << ": "
                  << image.message << '\n';
        png_image_free(&image);
        return false;
    }
    return true;
}

GLuint loadTexture(veil_dim::Block block) {
    const int blockKey = static_cast<int>(block);
    const auto cached = textureCache.find(blockKey);
    if (cached != textureCache.end()) return cached->second;

    const std::filesystem::path textureRoot(VEIL_TEXTURE_ROOT);
    const std::filesystem::path path = textureRoot
        / (veil_dim::isFracturedPlainsBlock(block)
            ? std::filesystem::path("bioms/Fractured Plains")
            : std::filesystem::path("blocks"))
        / veil_dim::textureFile(block);
    png_image image{};
    std::vector<png_byte> pixels;
    if (!loadPng(path, image, pixels)) return 0;

    GLuint texture = 0;
    glGenTextures(1, &texture);
    glBindTexture(GL_TEXTURE_2D, texture);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, static_cast<GLsizei>(image.width),
                 static_cast<GLsizei>(image.height), 0, GL_RGBA,
                 GL_UNSIGNED_BYTE, pixels.data());
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT);
    png_image_free(&image);
    textureCache.emplace(blockKey, texture);
    return texture;
}

int floorDivide(int value, int divisor) {
    const int quotient = value / divisor;
    return value % divisor < 0 ? quotient - 1 : quotient;
}

std::uint64_t chunkKey(int chunkX, int chunkZ) {
    return (static_cast<std::uint64_t>(static_cast<std::uint32_t>(chunkX)) << 32U)
        | static_cast<std::uint32_t>(chunkZ);
}

class ChunkGenerator {
public:
    struct Result {
        int x;
        int z;
        std::shared_ptr<veil_dim::Chunk> chunk;
    };

    ChunkGenerator() : worker(&ChunkGenerator::run, this) {}
    ~ChunkGenerator() { stop(); }

    ChunkGenerator(const ChunkGenerator&) = delete;
    ChunkGenerator& operator=(const ChunkGenerator&) = delete;

    void setDesired(const std::vector<std::pair<int, int>>& coordinates) {
        std::lock_guard<std::mutex> lock(mutex);
        desired.clear();
        for (const auto& [x, z] : coordinates) desired.insert(chunkKey(x, z));
        for (auto job = jobs.begin(); job != jobs.end();) {
            if (desired.count(chunkKey(job->x, job->z)) == 0U) {
                queued.erase(chunkKey(job->x, job->z));
                job = jobs.erase(job);
            } else {
                ++job;
            }
        }
        condition.notify_one();
    }

    void enqueue(int x, int z, std::uint64_t seed) {
        std::lock_guard<std::mutex> lock(mutex);
        const std::uint64_t key = chunkKey(x, z);
        if (desired.count(key) == 0U || !queued.insert(key).second) return;
        jobs.push_back({x, z, seed});
        condition.notify_one();
    }

    std::vector<Result> takeCompleted() {
        std::lock_guard<std::mutex> lock(mutex);
        std::vector<Result> completed;
        completed.reserve(results.size());
        while (!results.empty()) {
            completed.push_back(std::move(results.front()));
            results.pop_front();
        }
        return completed;
    }

private:
    struct Job {
        int x;
        int z;
        std::uint64_t seed;
    };

    std::mutex mutex;
    std::condition_variable condition;
    std::deque<Job> jobs;
    std::deque<Result> results;
    std::set<std::uint64_t> desired;
    std::set<std::uint64_t> queued;
    bool stopping{false};
    std::thread worker;

    void stop() {
        {
            std::lock_guard<std::mutex> lock(mutex);
            stopping = true;
        }
        condition.notify_one();
        if (worker.joinable()) worker.join();
    }

    void run() {
        for (;;) {
            Job job{};
            {
                std::unique_lock<std::mutex> lock(mutex);
                condition.wait(lock, [this] { return stopping || !jobs.empty(); });
                if (stopping) return;

                bool foundDesiredJob = false;
                while (!jobs.empty()) {
                    job = jobs.front();
                    jobs.pop_front();
                    const std::uint64_t key = chunkKey(job.x, job.z);
                    queued.erase(key);
                    if (desired.count(key) != 0U) {
                        foundDesiredJob = true;
                        break;
                    }
                }
                if (!foundDesiredJob) continue;
            }

            auto chunk = std::make_shared<veil_dim::Chunk>(job.x, job.z);
            veil_dim::World::generateChunkData(*chunk, job.seed);
            {
                std::lock_guard<std::mutex> lock(mutex);
                if (!stopping && desired.count(chunkKey(job.x, job.z)) != 0U) {
                    results.push_back({job.x, job.z, std::move(chunk)});
                }
            }
        }
    }
};

veil_dim::Block blockAt(const std::unordered_map<std::uint64_t,
                        const veil_dim::Chunk*>& chunkLookup,
                        int worldX, int y, int worldZ) {
    if (y < 0 || y >= veil_dim::Chunk::Height) return veil_dim::Block::Air;
    const int chunkX = floorDivide(worldX, veil_dim::Chunk::Size);
    const int chunkZ = floorDivide(worldZ, veil_dim::Chunk::Size);
    const auto found = chunkLookup.find(chunkKey(chunkX, chunkZ));
    if (found == chunkLookup.end()) return veil_dim::Block::Air;
    const int localX = worldX - chunkX * veil_dim::Chunk::Size;
    const int localZ = worldZ - chunkZ * veil_dim::Chunk::Size;
    return found->second->get(localX, y, localZ);
}

void appendVertex(std::vector<float>& vertices, Vec3 position, float u, float v,
                  Vec3 normal, float terrainGlow) {
    vertices.insert(vertices.end(), {position.x, position.y, position.z,
                                     u, v, normal.x, normal.y, normal.z,
                                     terrainGlow});
}

void appendFace(std::vector<float>& vertices, const Face& face,
                int x, int y, int z, float terrainGlow,
                bool alignTextureToWorld) {
    constexpr std::array<int, 6> order{0, 1, 2, 0, 2, 3};
    for (int cornerIndex : order) {
        const Vec3 offset = face.corners[static_cast<std::size_t>(cornerIndex)];
        float u = 0.0f;
        float v = 0.0f;
        if (alignTextureToWorld) {
            if (face.normal.y != 0.0f) {
                u = offset.x;
                v = offset.z;
            } else if (face.normal.x != 0.0f) {
                u = offset.z;
                v = offset.y;
            } else {
                u = offset.x;
                v = offset.y;
            }
        } else {
            const auto& uv = FaceUvs[static_cast<std::size_t>(
                cornerIndex == 0 ? 0 : cornerIndex == 1 ? 1 :
                cornerIndex == 2 ? 2 : 5)];
            u = uv[0];
            v = uv[1];
        }
        appendVertex(vertices,
                     {static_cast<float>(x) + offset.x,
                      static_cast<float>(y) + offset.y,
                      static_cast<float>(z) + offset.z},
                     u, v, face.normal, terrainGlow);
    }
}

void appendEffectTriangle(std::vector<float>& vertices, Vec3 a, Vec3 b, Vec3 c,
                          Vec3 normal, float terrainGlow) {
    appendVertex(vertices, a, 0.0f, 0.0f, normal, terrainGlow);
    appendVertex(vertices, b, 1.0f, 0.0f, normal, terrainGlow);
    appendVertex(vertices, c, 1.0f, 1.0f, normal, terrainGlow);
}

void appendCrackSegment(std::vector<float>& vertices, Vec3 start, Vec3 end,
                        float width) {
    const float dx = end.x - start.x;
    const float dz = end.z - start.z;
    const float length = std::hypot(dx, dz);
    if (length < 0.001f) return;
    const float sideX = -dz / length * width;
    const float sideZ = dx / length * width;
    const Vec3 a{start.x + sideX, start.y, start.z + sideZ};
    const Vec3 b{start.x - sideX, start.y, start.z - sideZ};
    const Vec3 c{end.x - sideX, end.y, end.z - sideZ};
    const Vec3 d{end.x + sideX, end.y, end.z + sideZ};
    appendEffectTriangle(vertices, a, c, b, {0.0f, 1.0f, 0.0f}, 1.0f);
    appendEffectTriangle(vertices, a, d, c, {0.0f, 1.0f, 0.0f}, 1.0f);
}

void rotateEffectPoint(Vec3& point, float angleX, float angleY) {
    const float cosX = std::cos(angleX);
    const float sinX = std::sin(angleX);
    const float rotatedY = point.y * cosX - point.z * sinX;
    const float rotatedZ = point.y * sinX + point.z * cosX;
    const float cosY = std::cos(angleY);
    const float sinY = std::sin(angleY);
    point = {point.x * cosY + rotatedZ * sinY,
             rotatedY,
             -point.x * sinY + rotatedZ * cosY};
}

void appendDebrisCube(std::vector<float>& vertices, Vec3 center, float size,
                      float angleX, float angleY) {
    constexpr std::array<int, 6> order{0, 1, 2, 0, 2, 3};
    for (const Face& face : Faces) {
        Vec3 normal = face.normal;
        rotateEffectPoint(normal, angleX, angleY);
        for (int cornerIndex : order) {
            Vec3 offset = face.corners[static_cast<std::size_t>(cornerIndex)];
            offset = (offset - Vec3{0.5f, 0.5f, 0.5f}) * size;
            rotateEffectPoint(offset, angleX, angleY);
            const std::size_t uvIndex = static_cast<std::size_t>(
                cornerIndex == 0 ? 0 : cornerIndex == 1 ? 1 :
                cornerIndex == 2 ? 2 : 5);
            const auto& uv = FaceUvs[uvIndex];
            appendVertex(vertices, center + offset, uv[0], uv[1], normal, 0.0f);
        }
    }
}

EffectMesh createEffectMesh(const std::vector<float>& vertices, GLenum usage) {
    EffectMesh mesh;
    if (vertices.empty()) return mesh;
    glGenVertexArrays(1, &mesh.vao);
    glGenBuffers(1, &mesh.vbo);
    glBindVertexArray(mesh.vao);
    glBindBuffer(GL_ARRAY_BUFFER, mesh.vbo);
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                 vertices.data(), usage);
    constexpr GLsizei stride = TerrainVertexStride * sizeof(float);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(2);
    glVertexAttribPointer(4, 1, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(8 * sizeof(float)));
    glEnableVertexAttribArray(4);
    glBindVertexArray(0);
    mesh.vertexCount = static_cast<GLsizei>(
        vertices.size() / TerrainVertexStride);
    return mesh;
}

float emergenceRandom(EmergenceEffects& effects) {
    effects.random = effects.random * 1664525U + 1013904223U;
    return static_cast<float>(effects.random >> 8U) / 16777216.0f;
}

void initializeEmergenceEffects(EmergenceEffects& effects, int centerX,
                                int centerZ, std::uint64_t seed) {
    effects.centerX = static_cast<float>(centerX) + 0.5f;
    effects.centerZ = static_cast<float>(centerZ) + 0.5f;
    effects.random = static_cast<std::uint32_t>(seed)
        ^ static_cast<std::uint32_t>(seed >> 32U) ^ 0xA17E5EEDU;

    // Cracks creep outward from the spot. The vertices are ordered by segment
    // (all rays' first segments, then all second segments...), so drawing the
    // first N of them shows the cracks growing.
    constexpr int RayCount = 12;
    constexpr int SegmentsPerRay = 9;
    constexpr float InnerReach = 3.8f;   // the crater will swallow these
    std::array<Vec3, RayCount> previous{};
    std::array<float, RayCount> baseAngle{};
    const auto groundY = [&](float x, float z) {
        return static_cast<float>(veil_dim::World::surfaceHeightAt(
            static_cast<int>(std::floor(x)), static_cast<int>(std::floor(z)), seed))
            + 1.025f;
    };
    for (int ray = 0; ray < RayCount; ++ray) {
        baseAngle[static_cast<std::size_t>(ray)] = 2.0f * Pi * static_cast<float>(ray)
            / static_cast<float>(RayCount) + (emergenceRandom(effects) - 0.5f) * 0.3f;
        const float angle = baseAngle[static_cast<std::size_t>(ray)];
        Vec3 start{effects.centerX + std::cos(angle) * 0.5f, 0.0f,
                   effects.centerZ + std::sin(angle) * 0.5f};
        start.y = groundY(start.x, start.z);
        previous[static_cast<std::size_t>(ray)] = start;
    }
    std::vector<float> crackVertices;
    GLsizei innerVertices = 0;
    for (int segment = 1; segment <= SegmentsPerRay; ++segment) {
        const float distance = 0.5f + static_cast<float>(segment) * 0.78f;
        for (int ray = 0; ray < RayCount; ++ray) {
            const std::size_t r = static_cast<std::size_t>(ray);
            const float bend = std::sin(static_cast<float>(ray * 17 + segment * 29))
                * 0.16f;
            Vec3 next{effects.centerX + std::cos(baseAngle[r] + bend) * distance, 0.0f,
                      effects.centerZ + std::sin(baseAngle[r] + bend) * distance};
            next.y = groundY(next.x, next.z);
            appendCrackSegment(crackVertices, previous[r], next,
                               0.06f + 0.05f / static_cast<float>(segment));
            previous[r] = next;
        }
        if (distance <= InnerReach) {
            innerVertices = static_cast<GLsizei>(crackVertices.size() / TerrainVertexStride);
        }
    }
    effects.cracks = createEffectMesh(crackVertices, GL_STATIC_DRAW);
    effects.crackVertices = effects.cracks.vertexCount;
    effects.crackInnerVertices = innerVertices;

    const std::vector<float> emptyStorage(TerrainVertexStride, 0.0f);
    effects.debris = createEffectMesh(emptyStorage, GL_DYNAMIC_DRAW);
    effects.debris.vertexCount = 0;
    effects.dust = createEffectMesh(emptyStorage, GL_DYNAMIC_DRAW);
    effects.dust.vertexCount = 0;
    effects.chips.reserve(96);
    effects.puffs.reserve(192);

    // A soft round puff for the dust billboards.
    constexpr int PuffSize = 32;
    std::vector<unsigned char> pixels(static_cast<std::size_t>(PuffSize * PuffSize * 4));
    for (int y = 0; y < PuffSize; ++y) {
        for (int x = 0; x < PuffSize; ++x) {
            const float dx = (static_cast<float>(x) + 0.5f - PuffSize * 0.5f) / (PuffSize * 0.5f);
            const float dy = (static_cast<float>(y) + 0.5f - PuffSize * 0.5f) / (PuffSize * 0.5f);
            const float d = std::sqrt(dx * dx + dy * dy);
            float a = std::clamp(1.0f - d, 0.0f, 1.0f);
            a = a * a * (3.0f - 2.0f * a);
            const float mottled = 0.82f + 0.18f * std::sin(static_cast<float>(x) * 1.7f
                + static_cast<float>(y) * 2.3f);
            const std::size_t i = static_cast<std::size_t>((y * PuffSize + x) * 4);
            pixels[i] = 168;
            pixels[i + 1] = 164;
            pixels[i + 2] = 178;
            pixels[i + 3] = static_cast<unsigned char>(a * mottled * 0.85f * 255.0f);
        }
    }
    glGenTextures(1, &effects.dustTexture);
    glBindTexture(GL_TEXTURE_2D, effects.dustTexture);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, PuffSize, PuffSize, 0, GL_RGBA,
                 GL_UNSIGNED_BYTE, pixels.data());
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
}

void updateEffectMesh(EffectMesh& mesh, const std::vector<float>& vertices) {
    if (mesh.vao == 0 || mesh.vbo == 0) return;
    glBindBuffer(GL_ARRAY_BUFFER, mesh.vbo);
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                 vertices.empty() ? nullptr : vertices.data(), GL_DYNAMIC_DRAW);
    mesh.vertexCount = static_cast<GLsizei>(
        vertices.size() / TerrainVertexStride);
}

void drawEffectMesh(GLuint program, const EffectMesh& mesh, GLuint texture,
                    bool emissive, GLint first = 0, GLsizei count = -1) {
    if (mesh.vao == 0 || mesh.vertexCount <= 0 || texture == 0) return;
    glUniform3f(glGetUniformLocation(program, "modelOffset"), 0.0f, 0.0f, 0.0f);
    glUniform1f(glGetUniformLocation(program, "modelYaw"), 0.0f);
    glUniform1f(glGetUniformLocation(program, "animAmount"), 0.0f);
    glUniform1f(glGetUniformLocation(program, "rimAmount"), 0.0f);
    glUniform1f(glGetUniformLocation(program, "shadowAlpha"), 0.0f);
    glUniform1i(glGetUniformLocation(program, "isWater"), 0);
    glUniform1i(glGetUniformLocation(program, "isEmissive"), emissive ? 1 : 0);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, texture);
    glBindVertexArray(mesh.vao);
    const GLsizei drawCount = count < 0 ? mesh.vertexCount - first
        : std::min(count, mesh.vertexCount - first);
    if (drawCount > 0) glDrawArrays(GL_TRIANGLES, first, drawCount);
    glBindVertexArray(0);
}

void releaseEffectMesh(EffectMesh& mesh) {
    if (mesh.vbo != 0) glDeleteBuffers(1, &mesh.vbo);
    if (mesh.vao != 0) glDeleteVertexArrays(1, &mesh.vao);
    mesh = {};
}

float blueVeinGlow(const std::unordered_map<std::uint64_t,
                   const veil_dim::Chunk*>& chunkLookup,
                   int worldX, int y, int worldZ) {
    constexpr std::array<std::array<int, 3>, 6> directions{{
        {{1, 0, 0}}, {{-1, 0, 0}}, {{0, 1, 0}},
        {{0, -1, 0}}, {{0, 0, 1}}, {{0, 0, -1}}
    }};
    float glow = 0.0f;
    for (int distance = 1; distance <= 3; ++distance) {
        for (const auto& direction : directions) {
            if (blockAt(chunkLookup, worldX + direction[0] * distance,
                        y + direction[1] * distance,
                        worldZ + direction[2] * distance)
                == veil_dim::Block::BlueVeinStone) {
                glow = std::max(glow, 1.15f - 0.30f * distance);
            }
        }
    }
    return glow;
}

bool faceVisible(veil_dim::Block block, veil_dim::Block neighbor) {
    if (neighbor == veil_dim::Block::VeilRoots) return false;
    if (block == veil_dim::Block::PaleVeilWater) {
        return neighbor == veil_dim::Block::Air || veil_dim::isPlant(neighbor);
    }
    return neighbor == veil_dim::Block::Air || veil_dim::isLiquid(neighbor)
        || veil_dim::isPlant(neighbor);
}

std::vector<RenderBatch> buildBatches(const std::vector<ChunkEntry>& chunks,
                                      int targetChunkX, int targetChunkZ) {
    std::map<int, std::vector<float>> verticesByBlock;
    std::unordered_map<std::uint64_t, const veil_dim::Chunk*> chunkLookup;
    chunkLookup.reserve(chunks.size());
    for (const auto& entry : chunks) {
        if (entry.chunk != nullptr) {
            chunkLookup.emplace(chunkKey(entry.x, entry.z), entry.chunk.get());
        }
    }

    constexpr std::array<std::array<int, 3>, 6> directions{{
        {{0, 0, -1}}, {{0, 0, 1}}, {{-1, 0, 0}},
        {{1, 0, 0}}, {{0, 1, 0}}, {{0, -1, 0}}
    }};

    for (const auto& entry : chunks) {
        if (entry.x != targetChunkX || entry.z != targetChunkZ
            || entry.chunk == nullptr) continue;
        const int startX = entry.x * veil_dim::Chunk::Size;
        const int startZ = entry.z * veil_dim::Chunk::Size;
        for (int y = 0; y < veil_dim::Chunk::Height; ++y) {
            for (int z = 0; z < veil_dim::Chunk::Size; ++z) {
                for (int x = 0; x < veil_dim::Chunk::Size; ++x) {
                    const veil_dim::Block block = entry.chunk->get(x, y, z);
                    if (block == veil_dim::Block::Air) continue;
                    const int worldX = startX + x;
                    const int worldZ = startZ + z;
                    auto& vertices = verticesByBlock[static_cast<int>(block)];
                    float terrainGlow = 0.0f;
                    bool glowCalculated = false;
                    for (std::size_t faceIndex = 0; faceIndex < Faces.size(); ++faceIndex) {
                        const auto& direction = directions[faceIndex];
                        const auto neighbor = blockAt(chunkLookup,
                                                      worldX + direction[0],
                                                      y + direction[1],
                                                      worldZ + direction[2]);
                        if (faceVisible(block, neighbor)) {
                            if (!glowCalculated) {
                                terrainGlow = blueVeinGlow(
                                    chunkLookup, worldX, y, worldZ);
                                glowCalculated = true;
                            }
                            appendFace(vertices, Faces[faceIndex], worldX, y,
                                       worldZ, terrainGlow,
                                       block == veil_dim::Block::BlueVeinStone);
                        }
                    }
                }
            }
        }
    }

    std::vector<RenderBatch> batches;
    batches.reserve(verticesByBlock.size());
    for (auto& [blockIndex, vertices] : verticesByBlock) {
        if (vertices.empty()) continue;
        const auto block = static_cast<veil_dim::Block>(blockIndex);
        const GLuint texture = loadTexture(block);
        if (texture == 0) {
            for (auto& batch : batches) {
                glDeleteBuffers(1, &batch.vbo);
                glDeleteVertexArrays(1, &batch.vao);
            }
            return {};
        }

        RenderBatch batch;
        batch.block = block;
        batch.texture = texture;
        batch.vertexCount = static_cast<GLsizei>(
            vertices.size() / TerrainVertexStride);
        glGenVertexArrays(1, &batch.vao);
        glGenBuffers(1, &batch.vbo);
        glBindVertexArray(batch.vao);
        glBindBuffer(GL_ARRAY_BUFFER, batch.vbo);
        glBufferData(GL_ARRAY_BUFFER,
                     static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                     vertices.data(), GL_STATIC_DRAW);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE,
                              TerrainVertexStride * static_cast<GLsizei>(sizeof(float)),
                              nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE,
                              TerrainVertexStride * static_cast<GLsizei>(sizeof(float)),
                              reinterpret_cast<void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE,
                              TerrainVertexStride * static_cast<GLsizei>(sizeof(float)),
                              reinterpret_cast<void*>(5 * sizeof(float)));
        glEnableVertexAttribArray(2);
        glVertexAttribPointer(4, 1, GL_FLOAT, GL_FALSE,
                              TerrainVertexStride * static_cast<GLsizei>(sizeof(float)),
                              reinterpret_cast<void*>(8 * sizeof(float)));
        glEnableVertexAttribArray(4);
        batches.push_back(batch);
    }
    glBindVertexArray(0);
    return batches;
}

struct Creature {
    GLuint vao{0};
    GLuint vbo{0};
    GLuint texture{0};
    GLsizei vertexCount{0};
    float width{1.0f};
    float height{3.0f};
    GLuint shadowVao{0};
    GLuint shadowVbo{0};
};

#ifndef VEIL_MODEL_DIR
#define VEIL_MODEL_DIR "custom/dimension/TheVeil/models"
#endif

Creature loadCreature(const std::string& path, float heightBlocks) {
    Creature creature;
    veil_dim::CreatureMesh mesh;
    if (!veil_dim::loadAssimpJsonMesh(path, heightBlocks, mesh)) return creature;

    glGenVertexArrays(1, &creature.vao);
    glGenBuffers(1, &creature.vbo);
    glBindVertexArray(creature.vao);
    glBindBuffer(GL_ARRAY_BUFFER, creature.vbo);
    // Per-vertex leg data for the shader. x: how strongly the vertex follows a
    // leg (1 on the ground, 0 above the leg zone or near the body centre).
    // y: leg phase from the angle around the body; the factor 3 is odd, so
    // opposite sides step alternately.
    constexpr std::size_t step = static_cast<std::size_t>(VertexStride);
    const float legTop = heightBlocks * 0.45f;
    std::vector<float> packed;
    packed.reserve(mesh.vertices.size() / step * (step + 2));
    for (std::size_t i = 0; i + step <= mesh.vertices.size(); i += step) {
        for (std::size_t k = 0; k < step; ++k) packed.push_back(mesh.vertices[i + k]);
        const float vx = mesh.vertices[i];
        const float vy = mesh.vertices[i + 1];
        const float vz = mesh.vertices[i + 2];
        const float radius = std::sqrt(vx * vx + vz * vz);
        float weight = std::clamp(1.0f - vy / legTop, 0.0f, 1.0f);
        weight *= std::min(1.0f, radius / 0.6f);
        packed.push_back(weight);
        packed.push_back(std::atan2(vz, vx) * 3.0f);
    }
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>(packed.size() * sizeof(float)),
                 packed.data(), GL_STATIC_DRAW);
    const GLsizei stride = (VertexStride + 2) * static_cast<GLsizei>(sizeof(float));
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(2);
    glVertexAttribPointer(3, 2, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(8 * sizeof(float)));
    glEnableVertexAttribArray(3);
    glBindVertexArray(0);

    // Keep the creature's body black; the cold rim light defines its silhouette.
    const unsigned char pixel[4] = {3, 3, 5, 255};
    glGenTextures(1, &creature.texture);
    glBindTexture(GL_TEXTURE_2D, creature.texture);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, 1, 1, 0, GL_RGBA,
                 GL_UNSIGNED_BYTE, pixel);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);

    creature.vertexCount = static_cast<GLsizei>(mesh.vertices.size() / VertexStride);

    // Collision box from the mesh size (average of its X and Z extent).
    float halfX = 0.0f;
    float halfZ = 0.0f;
    for (std::size_t i = 0; i + 7 < mesh.vertices.size(); i += 8) {
        halfX = std::max(halfX, std::fabs(mesh.vertices[i]));
        halfZ = std::max(halfZ, std::fabs(mesh.vertices[i + 2]));
    }
    creature.width = std::clamp(halfX + halfZ, 0.6f, 2.4f);
    creature.height = heightBlocks;

    // Shadow disc: a flat quad under the feet, drawn with the shadow uniform.
    {
        const float r = creature.width * 0.9f + 0.4f;
        const float quad[48] = {
            -r, 0, -r, 0, 0, 0, 1, 0,
             r, 0, -r, 1, 0, 0, 1, 0,
             r, 0,  r, 1, 1, 0, 1, 0,
            -r, 0, -r, 0, 0, 0, 1, 0,
             r, 0,  r, 1, 1, 0, 1, 0,
            -r, 0,  r, 0, 1, 0, 1, 0};
        glGenVertexArrays(1, &creature.shadowVao);
        glGenBuffers(1, &creature.shadowVbo);
        glBindVertexArray(creature.shadowVao);
        glBindBuffer(GL_ARRAY_BUFFER, creature.shadowVbo);
        glBufferData(GL_ARRAY_BUFFER, sizeof(quad), quad, GL_STATIC_DRAW);
        const GLsizei shadowStride = VertexStride * static_cast<GLsizei>(sizeof(float));
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, shadowStride, nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, shadowStride,
                              reinterpret_cast<void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, shadowStride,
                              reinterpret_cast<void*>(5 * sizeof(float)));
        glEnableVertexAttribArray(2);
        glBindVertexArray(0);
    }
    return creature;
}

bool creatureWireframe = false;

// Added to the body's heading when drawing. If the creature walks sideways or
// backwards, set this to 90, 180 or -90.
constexpr float CreatureModelYawOffset =180.0f;

struct CreatureAnim {
    float time;
    float walkBlend;
    float walkPhase;
    float turnAmount;
    float scream{0.0f};
};

void drawCreature(GLuint program, const Creature& creature, Vec3 position,
                  float yawDegrees, const CreatureAnim& anim) {
    if (creature.vao == 0 || creature.vertexCount <= 0) return;
    glUniform3f(glGetUniformLocation(program, "modelOffset"),
                position.x, position.y, position.z);
    glUniform1f(glGetUniformLocation(program, "modelYaw"),
                (yawDegrees + CreatureModelYawOffset) * Pi / 180.0f);
    glUniform1f(glGetUniformLocation(program, "animAmount"), 1.0f);
    glUniform1f(glGetUniformLocation(program, "animTime"), anim.time);
    glUniform1f(glGetUniformLocation(program, "walkBlend"), anim.walkBlend);
    glUniform1f(glGetUniformLocation(program, "walkPhase"), anim.walkPhase);
    glUniform1f(glGetUniformLocation(program, "turnAmount"), anim.turnAmount);
    glUniform1f(glGetUniformLocation(program, "screamAmount"), anim.scream);
    glUniform1f(glGetUniformLocation(program, "modelHeight"), creature.height);
    glUniform1f(glGetUniformLocation(program, "rimAmount"), 1.0f);
    if (creatureWireframe) glPolygonMode(GL_FRONT_AND_BACK, GL_LINE);
    glUniform1i(glGetUniformLocation(program, "isWater"), 0);
    glUniform1i(glGetUniformLocation(program, "isEmissive"), 0);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, creature.texture);
    glBindVertexArray(creature.vao);
    glDisable(GL_CULL_FACE);  // winding of the imported mesh is unknown
    glDrawArrays(GL_TRIANGLES, 0, creature.vertexCount);
    glEnable(GL_CULL_FACE);
    glPolygonMode(GL_FRONT_AND_BACK, GL_FILL);
    // Terrain and water draw with no model transform.
    glUniform3f(glGetUniformLocation(program, "modelOffset"), 0.0f, 0.0f, 0.0f);
    glUniform1f(glGetUniformLocation(program, "modelYaw"), 0.0f);
    glUniform1f(glGetUniformLocation(program, "animAmount"), 0.0f);
    glUniform1f(glGetUniformLocation(program, "rimAmount"), 0.0f);
    glBindVertexArray(0);
}

void releaseCreature(Creature& creature) {
    if (creature.vbo != 0) glDeleteBuffers(1, &creature.vbo);
    if (creature.vao != 0) glDeleteVertexArrays(1, &creature.vao);
    if (creature.texture != 0) glDeleteTextures(1, &creature.texture);
    if (creature.shadowVbo != 0) glDeleteBuffers(1, &creature.shadowVbo);
    if (creature.shadowVao != 0) glDeleteVertexArrays(1, &creature.shadowVao);
    creature = {};
}

// Soft shadow under the creature. groundPosition = centre of the feet, just
// above the block top.
void drawCreatureShadow(GLuint program, const Creature& creature,
                        Vec3 groundPosition) {
    if (creature.shadowVao == 0) return;
    glUniform3f(glGetUniformLocation(program, "modelOffset"),
                groundPosition.x, groundPosition.y, groundPosition.z);
    glUniform1f(glGetUniformLocation(program, "shadowAlpha"), 0.6f);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, creature.texture);
    glDisable(GL_CULL_FACE);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glDepthMask(GL_FALSE);
    glBindVertexArray(creature.shadowVao);
    glDrawArrays(GL_TRIANGLES, 0, 6);
    glBindVertexArray(0);
    glDepthMask(GL_TRUE);
    glDisable(GL_BLEND);
    glEnable(GL_CULL_FACE);
    glUniform1f(glGetUniformLocation(program, "shadowAlpha"), 0.0f);
    glUniform3f(glGetUniformLocation(program, "modelOffset"), 0.0f, 0.0f, 0.0f);
}

const char* biomeName(veil_dim::Biome biome) {
    switch (biome) {
    case veil_dim::Biome::OpenOcean: return "Open Ocean";
    case veil_dim::Biome::WitheredForest: return "Withered Forest";
    case veil_dim::Biome::AshenWaste: return "Ashen Waste";
    case veil_dim::Biome::ShatteredHighlands: return "Shattered Highlands";
    case veil_dim::Biome::HollowMarsh: return "Hollow Marsh";
    case veil_dim::Biome::ForgottenRuins: return "Forgotten Ruins";
    case veil_dim::Biome::FracturedPlains: return "Fractured Plains";
    }
    return "Unknown";
}

std::optional<veil_dim::SpawnPoint> findNearbyFracturedPlainsCreatureSpawn(
    const veil_dim::SpawnPoint& origin, std::uint64_t seed) {
    constexpr int MaximumRadius = 512;
    for (int radius = 6; radius <= MaximumRadius; radius += 2) {
        for (int dz = -radius; dz <= radius; dz += 2) {
            for (int dx = -radius; dx <= radius; dx += 2) {
                if (std::abs(dx) != radius && std::abs(dz) != radius) continue;

                const int x = origin.x + dx;
                const int z = origin.z + dz;
                if (!veil_dim::World::isLandAt(x, z, seed)
                    || veil_dim::World::biomeAt(
                           x, z, seed) != veil_dim::Biome::FracturedPlains) {
                    continue;
                }
                const int surface = veil_dim::World::surfaceHeightAt(x, z, seed);
                if (surface >= veil_dim::World::PaleWaterLevel) {
                    return veil_dim::SpawnPoint{x, surface + 1, z};
                }
            }
        }
    }
    return std::nullopt;
}

float nearbyBlueVeinHum(float worldX, float worldZ, std::uint64_t seed) {
    constexpr int SearchRadius = 14;
    constexpr int SampleSpacing = 2;
    float nearestDistance = static_cast<float>(SearchRadius);
    const int centerX = static_cast<int>(std::floor(worldX));
    const int centerZ = static_cast<int>(std::floor(worldZ));
    for (int dz = -SearchRadius; dz <= SearchRadius; dz += SampleSpacing) {
        for (int dx = -SearchRadius; dx <= SearchRadius; dx += SampleSpacing) {
            if (veil_dim::World::biomeAt(centerX + dx, centerZ + dz, seed)
                    != veil_dim::Biome::FracturedPlains
                || veil_dim::World::surfaceMaterialAt(
                       centerX + dx, centerZ + dz, seed)
                    != veil_dim::Block::BlueVeinStone) {
                continue;
            }
            nearestDistance = std::min(nearestDistance,
                std::hypot(static_cast<float>(dx), static_cast<float>(dz)));
        }
    }

    const float attenuation = std::clamp(
        1.0f - nearestDistance / static_cast<float>(SearchRadius), 0.0f, 1.0f);
    return attenuation * attenuation * 0.9f;
}

void releaseBatches(std::vector<RenderBatch>& batches) {
    for (const auto& batch : batches) {
        glDeleteBuffers(1, &batch.vbo);
        glDeleteVertexArrays(1, &batch.vao);
    }
    batches.clear();
}

ChunkEntry* findChunk(std::vector<ChunkEntry>& chunks, int x, int z) {
    const auto found = std::find_if(chunks.begin(), chunks.end(),
        [x, z](const ChunkEntry& entry) { return entry.x == x && entry.z == z; });
    return found == chunks.end() ? nullptr : &*found;
}

bool insideViewRadius(const ChunkEntry& chunk, int centerX, int centerZ) {
    return std::abs(chunk.x - centerX) <= ViewChunkRadius
        && std::abs(chunk.z - centerZ) <= ViewChunkRadius;
}

void updateLoadedChunks(std::vector<ChunkEntry>& chunks, int centerX, int centerZ,
                        std::uint64_t seed, ChunkGenerator& generator) {
    for (auto it = chunks.begin(); it != chunks.end();) {
        if (insideViewRadius(*it, centerX, centerZ)) {
            ++it;
            continue;
        }
        releaseBatches(it->batches);
        it = chunks.erase(it);
    }

    std::vector<std::pair<int, int>> desired;
    std::vector<std::pair<int, int>> missing;
    desired.reserve(static_cast<std::size_t>(
        (ViewChunkRadius * 2 + 1) * (ViewChunkRadius * 2 + 1)));
    for (int z = centerZ - ViewChunkRadius; z <= centerZ + ViewChunkRadius; ++z) {
        for (int x = centerX - ViewChunkRadius; x <= centerX + ViewChunkRadius; ++x) {
            desired.emplace_back(x, z);
            if (findChunk(chunks, x, z) == nullptr) {
                chunks.push_back({x, z, nullptr, {}, false});
                missing.emplace_back(x, z);
            }
        }
    }
    generator.setDesired(desired);
    std::sort(missing.begin(), missing.end(),
        [centerX, centerZ](const auto& left, const auto& right) {
            const int leftDistance = std::abs(left.first - centerX)
                + std::abs(left.second - centerZ);
            const int rightDistance = std::abs(right.first - centerX)
                + std::abs(right.second - centerZ);
            return leftDistance < rightDistance;
        });
    for (const auto& [x, z] : missing) generator.enqueue(x, z, seed);
}

void markChunkAndNeighborsDirty(std::vector<ChunkEntry>& chunks, int x, int z) {
    constexpr std::array<std::array<int, 2>, 5> offsets{{
        {{0, 0}}, {{-1, 0}}, {{1, 0}}, {{0, -1}}, {{0, 1}}
    }};
    for (const auto& offset : offsets) {
        ChunkEntry* entry = findChunk(chunks, x + offset[0], z + offset[1]);
        if (entry != nullptr && entry->chunk != nullptr) entry->meshDirty = true;
    }
}

// y of the highest solid block at or below fromY in a loaded chunk, else -1.
int topSolidBelow(std::vector<ChunkEntry>& chunks, int worldX, int worldZ, int fromY) {
    const int chunkX = floorDivide(worldX, veil_dim::Chunk::Size);
    const int chunkZ = floorDivide(worldZ, veil_dim::Chunk::Size);
    ChunkEntry* entry = findChunk(chunks, chunkX, chunkZ);
    if (entry == nullptr || entry->chunk == nullptr) return -1;
    const int localX = worldX - chunkX * veil_dim::Chunk::Size;
    const int localZ = worldZ - chunkZ * veil_dim::Chunk::Size;
    for (int y = std::min(fromY, veil_dim::Chunk::Height - 1); y >= 0; --y) {
        if (veil_dim::isSolidBlock(entry->chunk->get(localX, y, localZ))) return y;
    }
    return -1;
}

bool carveColumn(std::vector<ChunkEntry>& chunks, int worldX, int worldZ, int topY,
                 int bottomY, std::set<std::pair<int, int>>& touched) {
    const int chunkX = floorDivide(worldX, veil_dim::Chunk::Size);
    const int chunkZ = floorDivide(worldZ, veil_dim::Chunk::Size);
    ChunkEntry* entry = findChunk(chunks, chunkX, chunkZ);
    if (entry == nullptr || entry->chunk == nullptr) return false;
    const int localX = worldX - chunkX * veil_dim::Chunk::Size;
    const int localZ = worldZ - chunkZ * veil_dim::Chunk::Size;
    bool changed = false;
    for (int y = std::min(topY, veil_dim::Chunk::Height - 1); y >= std::max(bottomY, 1); --y) {
        if (entry->chunk->get(localX, y, localZ) != veil_dim::Block::Air) {
            changed |= entry->chunk->set(localX, y, localZ, veil_dim::Block::Air);
        }
    }
    if (changed) touched.insert({chunkX, chunkZ});
    return changed;
}

void spawnEmergenceChip(EmergenceEffects& effects, Vec3 position, Vec3 velocity,
                        float size, float life) {
    constexpr std::size_t MaxChips = 96;
    if (effects.chips.size() >= MaxChips) return;
    DebrisChip chip;
    chip.x = position.x;
    chip.y = position.y;
    chip.z = position.z;
    chip.vx = velocity.x;
    chip.vy = velocity.y;
    chip.vz = velocity.z;
    chip.size = size;
    chip.angleX = emergenceRandom(effects) * 6.28f;
    chip.angleY = emergenceRandom(effects) * 6.28f;
    chip.spin = (emergenceRandom(effects) - 0.5f) * 16.0f;
    chip.life = life;
    effects.chips.push_back(chip);
}

void spawnEmergencePuff(EmergenceEffects& effects, Vec3 position, Vec3 velocity,
                        float size, float life) {
    constexpr std::size_t MaxPuffs = 200;
    if (effects.puffs.size() >= MaxPuffs) return;
    DustPuff puff;
    puff.x = position.x;
    puff.y = position.y;
    puff.z = position.z;
    puff.vx = velocity.x;
    puff.vy = velocity.y;
    puff.vz = velocity.z;
    puff.size = size;
    puff.growth = 0.55f + emergenceRandom(effects) * 0.5f;
    puff.life = life;
    effects.puffs.push_back(puff);
}

// One puff drifting out from the shaft rim; `groundTop` is the surface height.
void emitEmergenceDust(EmergenceEffects& effects, float groundTop, float strength) {
    const float angle = emergenceRandom(effects) * 2.0f * Pi;
    const float radius = 0.5f + emergenceRandom(effects) * 3.2f;
    const float speed = (0.6f + emergenceRandom(effects) * 1.6f) * strength;
    spawnEmergencePuff(
        effects,
        {effects.centerX + std::cos(angle) * radius, groundTop + 0.15f,
         effects.centerZ + std::sin(angle) * radius},
        {std::cos(angle) * speed, 0.35f + emergenceRandom(effects) * 1.1f,
         std::sin(angle) * speed},
        0.7f + emergenceRandom(effects) * 0.8f, 2.2f + emergenceRandom(effects) * 1.6f);
}

void spawnEmergencePebble(EmergenceEffects& effects, std::uint64_t seed) {
    const float angle = emergenceRandom(effects) * 2.0f * Pi;
    const float radius = 1.0f + emergenceRandom(effects) * 4.6f;
    const float x = effects.centerX + std::cos(angle) * radius;
    const float z = effects.centerZ + std::sin(angle) * radius;
    const int blockX = static_cast<int>(std::floor(x));
    const int blockZ = static_cast<int>(std::floor(z));
    if (veil_dim::World::biomeAt(blockX, blockZ, seed)
        != veil_dim::Biome::FracturedPlains) {
        return;
    }
    const float y = static_cast<float>(
        veil_dim::World::surfaceHeightAt(blockX, blockZ, seed)) + 1.1f;
    spawnEmergenceChip(
        effects, {x, y, z},
        {(emergenceRandom(effects) - 0.5f) * 1.2f, 2.4f + emergenceRandom(effects) * 2.6f,
         (emergenceRandom(effects) - 0.5f) * 1.2f},
        0.08f + emergenceRandom(effects) * 0.08f, 1.6f + emergenceRandom(effects) * 1.2f);
}

// The ground bursts: a narrow shaft where it climbs out, a bowl around it and a
// ragged crater rim. Chunks of rock fly out of the opening.
void breakEmergenceCrater(std::vector<ChunkEntry>& chunks, int centerX, int centerZ,
                          std::uint64_t seed, EmergenceEffects& effects) {
    constexpr float ShaftRadius = 1.75f;
    constexpr float BowlRadius = 2.8f;
    constexpr float CraterRadius = 4.2f;
    std::set<std::pair<int, int>> touched;
    for (int dz = -5; dz <= 5; ++dz) {
        for (int dx = -5; dx <= 5; ++dx) {
            const float r = std::hypot(static_cast<float>(dx), static_cast<float>(dz));
            if (r > CraterRadius) continue;
            const int worldX = centerX + dx;
            const int worldZ = centerZ + dz;
            if (veil_dim::World::biomeAt(worldX, worldZ, seed)
                != veil_dim::Biome::FracturedPlains) {
                continue;
            }
            const int surface = veil_dim::World::surfaceHeightAt(worldX, worldZ, seed);
            int depth = 0;
            float chipChance = 0.0f;
            if (r <= ShaftRadius) {
                depth = 3;
                chipChance = 0.9f;
            } else if (r <= BowlRadius) {
                depth = emergenceRandom(effects) < 0.45f ? 2 : 1;
                chipChance = 0.7f;
            } else {
                const float skip = (r - BowlRadius) / (CraterRadius - BowlRadius);
                if (emergenceRandom(effects) < skip * 0.85f) continue;
                depth = emergenceRandom(effects) < 0.3f ? 1 : 0;
                chipChance = 0.45f;
            }
            if (!carveColumn(chunks, worldX, worldZ, surface + 1, surface - depth, touched)) {
                continue;
            }
            if (emergenceRandom(effects) < chipChance) {
                const float ox = r > 0.05f ? static_cast<float>(dx) / r : 0.0f;
                const float oz = r > 0.05f ? static_cast<float>(dz) / r : 0.0f;
                const float power = 3.0f + emergenceRandom(effects) * 6.0f
                    + (r <= ShaftRadius ? 2.0f : 0.0f);
                spawnEmergenceChip(
                    effects,
                    {static_cast<float>(worldX) + 0.5f, static_cast<float>(surface) + 1.2f,
                     static_cast<float>(worldZ) + 0.5f},
                    {ox * power + (emergenceRandom(effects) - 0.5f) * 2.0f,
                     6.0f + emergenceRandom(effects) * 8.0f,
                     oz * power + (emergenceRandom(effects) - 0.5f) * 2.0f},
                    0.22f + emergenceRandom(effects) * 0.34f,
                    7.0f + emergenceRandom(effects) * 4.0f);
            }
        }
    }
    for (const auto& cell : touched) {
        markChunkAndNeighborsDirty(chunks, cell.first, cell.second);
    }

    // A big cloud boils out of the opening.
    const float groundTop = static_cast<float>(
        veil_dim::World::surfaceHeightAt(centerX, centerZ, seed)) + 1.0f;
    for (int i = 0; i < 40; ++i) emitEmergenceDust(effects, groundTop, 2.4f);
}

// Puts ground back under its feet once it stands on the surface, so it can
// walk away from the crater instead of falling back into the shaft.
void refillEmergenceShaft(std::vector<ChunkEntry>& chunks, int centerX, int centerZ,
                          std::uint64_t seed) {
    constexpr float ShaftRadius = 1.75f;
    std::set<std::pair<int, int>> touched;
    for (int dz = -2; dz <= 2; ++dz) {
        for (int dx = -2; dx <= 2; ++dx) {
            if (std::hypot(static_cast<float>(dx), static_cast<float>(dz)) > ShaftRadius) {
                continue;
            }
            const int worldX = centerX + dx;
            const int worldZ = centerZ + dz;
            if (veil_dim::World::biomeAt(worldX, worldZ, seed)
                != veil_dim::Biome::FracturedPlains) {
                continue;
            }
            const int chunkX = floorDivide(worldX, veil_dim::Chunk::Size);
            const int chunkZ = floorDivide(worldZ, veil_dim::Chunk::Size);
            ChunkEntry* entry = findChunk(chunks, chunkX, chunkZ);
            if (entry == nullptr || entry->chunk == nullptr) continue;
            const int localX = worldX - chunkX * veil_dim::Chunk::Size;
            const int localZ = worldZ - chunkZ * veil_dim::Chunk::Size;
            const int surface = veil_dim::World::surfaceHeightAt(worldX, worldZ, seed);
            const veil_dim::Block material =
                veil_dim::World::surfaceMaterialAt(worldX, worldZ, seed);
            bool changed = false;
            for (int y = surface - 3; y <= surface; ++y) {
                if (y >= 1 && entry->chunk->get(localX, y, localZ) == veil_dim::Block::Air) {
                    changed |= entry->chunk->set(localX, y, localZ, material);
                }
            }
            if (changed) touched.insert({chunkX, chunkZ});
        }
    }
    for (const auto& cell : touched) {
        markChunkAndNeighborsDirty(chunks, cell.first, cell.second);
    }
}

void updateEmergenceEffects(EmergenceEffects& effects, std::vector<ChunkEntry>& chunks,
                            float deltaTime) {
    const float dt = std::min(deltaTime, 0.05f);
    for (auto it = effects.chips.begin(); it != effects.chips.end();) {
        DebrisChip& chip = *it;
        chip.life -= dt;
        if (chip.life <= 0.0f) {
            it = effects.chips.erase(it);
            continue;
        }
        if (!chip.settled) {
            chip.vy -= 22.0f * dt;
            const float drag = std::exp(-0.35f * dt);
            chip.vx *= drag;
            chip.vz *= drag;
            const float nextX = chip.x + chip.vx * dt;
            const float nextY = chip.y + chip.vy * dt;
            const float nextZ = chip.z + chip.vz * dt;
            const int below = topSolidBelow(
                chunks, static_cast<int>(std::floor(nextX)),
                static_cast<int>(std::floor(nextZ)),
                static_cast<int>(std::floor(chip.y)) + 1);
            const float floorY = below >= 0
                ? static_cast<float>(below) + 1.0f + chip.size * 0.5f : -1000.0f;
            chip.x = nextX;
            chip.z = nextZ;
            if (nextY <= floorY && chip.vy < 0.0f) {
                chip.y = floorY;
                if (std::fabs(chip.vy) > 3.0f) {
                    chip.vy = -chip.vy * 0.32f;
                    chip.vx *= 0.6f;
                    chip.vz *= 0.6f;
                    chip.spin *= 0.6f;
                } else {
                    chip.vy = 0.0f;
                    chip.settled = true;
                }
            } else {
                chip.y = nextY;
            }
            chip.angleX += chip.spin * dt;
            chip.angleY += chip.spin * 0.71f * dt;
        }
        ++it;
    }
    for (auto it = effects.puffs.begin(); it != effects.puffs.end();) {
        it->age += dt;
        if (it->age >= it->life) {
            it = effects.puffs.erase(it);
            continue;
        }
        const float drag = std::exp(-1.1f * dt);
        it->vx *= drag;
        it->vz *= drag;
        it->vy = it->vy * std::exp(-0.6f * dt) + 0.12f * dt;
        it->x += it->vx * dt;
        it->y += it->vy * dt;
        it->z += it->vz * dt;
        ++it;
    }
}

std::vector<float> buildEmergenceDebris(const EmergenceEffects& effects) {
    std::vector<float> vertices;
    vertices.reserve(effects.chips.size() * 36U * TerrainVertexStride);
    for (const DebrisChip& chip : effects.chips) {
        // Shrink away at the end of its life instead of popping out.
        const float size = chip.size * std::clamp(chip.life / 0.7f, 0.0f, 1.0f);
        if (size < 0.02f) continue;
        appendDebrisCube(vertices, {chip.x, chip.y, chip.z}, size, chip.angleX,
                         chip.angleY);
    }
    return vertices;
}

// Camera-facing, soft, translucent puffs. Several alpha tiers = several draws.
void drawEmergenceDust(GLuint program, EmergenceEffects& effects, Vec3 right, Vec3 up) {
    if (effects.puffs.empty() || effects.dust.vao == 0 || effects.dustTexture == 0) {
        return;
    }
    constexpr int Tiers = 5;
    std::array<std::vector<float>, Tiers> tiers;
    const Vec3 normal{0.0f, 1.0f, 0.0f};
    for (const DustPuff& puff : effects.puffs) {
        const float t = puff.age / puff.life;
        const float fadeIn = std::min(1.0f, puff.age / 0.30f);
        const float fadeOut = 1.0f - std::clamp((t - 0.40f) / 0.60f, 0.0f, 1.0f);
        const float alpha = fadeIn * fadeOut;
        if (alpha < 0.04f) continue;
        const std::size_t tier = static_cast<std::size_t>(
            std::clamp(static_cast<int>(alpha * Tiers), 0, Tiers - 1));
        const float s = puff.size * (1.0f + puff.growth * puff.age) * 0.5f;
        const Vec3 center{puff.x, puff.y, puff.z};
        const Vec3 a = center - right * s - up * s;
        const Vec3 b = center + right * s - up * s;
        const Vec3 c = center + right * s + up * s;
        const Vec3 d = center - right * s + up * s;
        auto& v = tiers[tier];
        appendVertex(v, a, 0.0f, 0.0f, normal, 0.0f);
        appendVertex(v, b, 1.0f, 0.0f, normal, 0.0f);
        appendVertex(v, c, 1.0f, 1.0f, normal, 0.0f);
        appendVertex(v, a, 0.0f, 0.0f, normal, 0.0f);
        appendVertex(v, c, 1.0f, 1.0f, normal, 0.0f);
        appendVertex(v, d, 0.0f, 1.0f, normal, 0.0f);
    }
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glDepthMask(GL_FALSE);
    glDisable(GL_CULL_FACE);
    const GLint fadeLocation = glGetUniformLocation(program, "effectFade");
    for (std::size_t tier = 0; tier < tiers.size(); ++tier) {
        if (tiers[tier].empty()) continue;
        glUniform1f(fadeLocation, 1.0f - (static_cast<float>(tier) + 0.5f) / Tiers);
        updateEffectMesh(effects.dust, tiers[tier]);
        drawEffectMesh(program, effects.dust, effects.dustTexture, false);
    }
    glUniform1f(fadeLocation, 0.0f);
    glEnable(GL_CULL_FACE);
    glDepthMask(GL_TRUE);
    glDisable(GL_BLEND);
}

void acceptGeneratedChunks(std::vector<ChunkEntry>& chunks,
                           ChunkGenerator& generator,
                           int centerX, int centerZ) {
    for (auto& result : generator.takeCompleted()) {
        if (std::abs(result.x - centerX) > ViewChunkRadius
            || std::abs(result.z - centerZ) > ViewChunkRadius) {
            continue;
        }
        ChunkEntry* entry = findChunk(chunks, result.x, result.z);
        if (entry == nullptr) continue;
        entry->chunk = std::move(result.chunk);
        markChunkAndNeighborsDirty(chunks, result.x, result.z);
    }
}

void buildOneDirtyChunk(std::vector<ChunkEntry>& chunks) {
    const auto entry = std::find_if(chunks.begin(), chunks.end(),
        [](const ChunkEntry& chunk) {
            return chunk.chunk != nullptr && chunk.meshDirty;
        });
    if (entry == chunks.end()) return;

    releaseBatches(entry->batches);
    entry->batches = buildBatches(chunks, entry->x, entry->z);
    entry->meshDirty = false;
}

bool allChunksReady(const std::vector<ChunkEntry>& chunks) {
    return std::all_of(chunks.begin(), chunks.end(),
        [](const ChunkEntry& chunk) {
            return chunk.chunk != nullptr && !chunk.meshDirty;
        });
}

void deleteCachedTextures() {
    for (const auto& [block, texture] : textureCache) {
        static_cast<void>(block);
        glDeleteTextures(1, &texture);
    }
    textureCache.clear();
}

void updateCamera(GLFWwindow* window, InputState& input, float deltaTime) {
    const Vec3 forward = input.camera.forward();
    const Vec3 horizontalForward = normalize({forward.x, 0.0f, forward.z});
    const Vec3 right = normalize(cross(horizontalForward, {0.0f, 1.0f, 0.0f}));
    float speed = input.speed;
    if (glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS) speed *= 2.5f;
    if (glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS)
        input.camera.position = input.camera.position + horizontalForward * (speed * deltaTime);
    if (glfwGetKey(window, GLFW_KEY_S) == GLFW_PRESS)
        input.camera.position = input.camera.position - horizontalForward * (speed * deltaTime);
    if (glfwGetKey(window, GLFW_KEY_D) == GLFW_PRESS)
        input.camera.position = input.camera.position + right * (speed * deltaTime);
    if (glfwGetKey(window, GLFW_KEY_A) == GLFW_PRESS)
        input.camera.position = input.camera.position - right * (speed * deltaTime);
    if (glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS)
        input.camera.position.y += speed * deltaTime;
    if (glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS)
        input.camera.position.y -= speed * deltaTime;

    input.camera.position.x = std::clamp(input.camera.position.x,
        static_cast<float>(veil_dim::World::WorldMin),
        static_cast<float>(veil_dim::World::WorldMax - 1));
    input.camera.position.z = std::clamp(input.camera.position.z,
        static_cast<float>(veil_dim::World::WorldMin),
        static_cast<float>(veil_dim::World::WorldMax - 1));
    input.camera.position.y = std::clamp(input.camera.position.y, 1.0f,
        static_cast<float>(veil_dim::Chunk::Height - 2));
}

}

int main(int argc, char** argv) {
    std::uint64_t seed = 1337;
    if (argc > 1) {
        try {
            seed = std::stoull(argv[1]);
        } catch (const std::exception&) {
            std::cerr << "Seed must be an unsigned integer.\n";
            return 2;
        }
    }

    if (glfwInit() == GLFW_FALSE) {
        std::cerr << "Could not initialize GLFW. Check that a graphical display is available.\n";
        return 1;
    }

    glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 3);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 3);
    glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);
    GLFWwindow* window = glfwCreateWindow(1100, 720, "The Veil - World Preview",
                                          nullptr, nullptr);
    if (window == nullptr) {
        std::cerr << "Could not create the preview window. OpenGL 3.3 is required.\n";
        glfwTerminate();
        return 1;
    }

    glfwMakeContextCurrent(window);
    glfwSwapInterval(1);
    glewExperimental = GL_TRUE;
    const GLenum glewStatus = glewInit();
    if (glewStatus != GLEW_OK) {
        std::cerr << "Could not initialize GLEW: "
                  << reinterpret_cast<const char*>(glewGetErrorString(glewStatus))
                  << '\n';
        glfwDestroyWindow(window);
        glfwTerminate();
        return 1;
    }
    glGetError();
    glEnable(GL_DEPTH_TEST);
    glEnable(GL_CULL_FACE);
    glCullFace(GL_BACK);

    const GLuint program = createProgram();
    if (program == 0) {
        glfwDestroyWindow(window);
        glfwTerminate();
        return 1;
    }

    const auto previewSpawn = veil_dim::World::findSpawnPointInBiome(
        veil_dim::Biome::FracturedPlains, seed);
    if (!previewSpawn) {
        std::cerr << "Could not find a safe Fractured Plains preview spawn "
                     "for seed " << seed << ".\n";
        glDeleteProgram(program);
        glfwDestroyWindow(window);
        glfwTerminate();
        return 1;
    }
    const auto spawn = *previewSpawn;
    const auto blueVeinMountain =
        veil_dim::World::findBlueVeinMountain(seed);
    const auto creatureSpawn = findNearbyFracturedPlainsCreatureSpawn(spawn, seed);
    if (!creatureSpawn) {
        std::cerr << "Could not find a nearby Fractured Plains spawn for "
                     "Alien_Roots with seed " << seed << ".\n";
        glDeleteProgram(program);
        glfwDestroyWindow(window);
        glfwTerminate();
        return 1;
    }
    InputState input;
    input.camera.position = {static_cast<float>(spawn.x) + 0.5f,
                             static_cast<float>(spawn.y) + 2.5f,
                             static_cast<float>(spawn.z) + 0.5f};
    if (blueVeinMountain) {
        const float towardMountainX =
            static_cast<float>(blueVeinMountain->x - spawn.x);
        const float towardMountainZ =
            static_cast<float>(blueVeinMountain->z - spawn.z);
        input.camera.yaw = std::atan2(towardMountainZ, towardMountainX)
            * 180.0f / Pi;
    }
    activeInput = &input;
    glfwSetCursorPosCallback(window, cursorPosition);
    glfwSetWindowFocusCallback(window, focusChanged);
    glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_DISABLED);

    // First Veil creature: Alien_Roots, placed a few blocks from the spawn.
    const int creatureX = creatureSpawn->x;
    const int creatureZ = creatureSpawn->z;
    const int creatureGround = creatureSpawn->y - 1;
    Creature alienRoots = loadCreature(
        std::string(VEIL_MODEL_DIR) + "/alien_roots.json", 3.0f);
    veil_dim::CreatureBody creatureBody;
    creatureBody.x = static_cast<float>(creatureX) + 0.5f;
    creatureBody.y = static_cast<float>(creatureSpawn->y)
        - veil_dim::CreatureEmergence::Depth;
    creatureBody.z = static_cast<float>(creatureZ) + 0.5f;
    creatureBody.width = alienRoots.width;
    creatureBody.height = alienRoots.height;
    bool keyFWas = false;
    bool keyVWas = false;
    bool keyRWas = false;
    bool keyEWas = false;
    bool keyNWas = false;
    bool creatureAiEnabled = true;
    veil_dim::CreatureBrain creatureBrain;
    creatureBrain.seed(seed ^ 0x9E3779B97F4A7C15ULL);
    veil_dim::StalkerBrain stalker;
    veil_dim::Audio audio;
    if (!audio.initialize(VEIL_SOUND_DIR, 0.6f)) {
        std::cerr << "Audio disabled (run tools/generate_veil_sounds.py first).\n";
    }
    veil_dim::CreatureSoundTracker soundTracker;
    soundTracker.seed(seed ^ 0xC2B2AE3D27D4EB4FULL);
    veil_dim::CreatureEmergence emergence;
    EmergenceEffects emergenceEffects;
    bool emergenceBegun = false;
    veil_dim::EmergenceFrame emergenceFrame;
    float emergenceShake = 0.0f;
    float emergenceFov = 0.0f;
    float emergenceDustCarry = 0.0f;
    float emergencePebbleCarry = 0.0f;
    bool craterOpened = false;
    float previousCreatureYaw = creatureBody.yawDegrees;
    float creatureTurnAmount = 0.0f;

    std::cout << "Generating The Veil preview (seed " << seed << ")...\n";
    std::cout << "Starting in Fractured Plains at "
              << spawn.x << ", " << spawn.y << ", " << spawn.z << ".\n";
    if (blueVeinMountain) {
        std::cout << "Blue Vein mountain with an Echo Stone core at "
                  << blueVeinMountain->x << ", " << blueVeinMountain->y
                  << ", " << blueVeinMountain->z << ".\n";
    }
    std::vector<ChunkEntry> chunks;
    const int diameter = ViewChunkRadius * 2 + 1;
    chunks.reserve(static_cast<std::size_t>(diameter * diameter));
    ChunkGenerator generator;
    int loadedCenterX = floorDivide(spawn.x, veil_dim::Chunk::Size);
    int loadedCenterZ = floorDivide(spawn.z, veil_dim::Chunk::Size);
    updateLoadedChunks(chunks, loadedCenterX, loadedCenterZ, seed, generator);
    glfwSetWindowTitle(window, "The Veil | Loading nearby chunks...");
    double previousTime = glfwGetTime();
    double lastTitleUpdate = 0.0;
    double lastVeinHumUpdate = -1.0;
    bool escapeWasDown = false;
    bool reportedReady = false;
    while (glfwWindowShouldClose(window) == GLFW_FALSE) {
        const double currentTime = glfwGetTime();
        const float deltaTime = static_cast<float>(
            std::clamp(currentTime - previousTime, 0.0, 0.05));
        previousTime = currentTime;

        const bool escapeDown = glfwGetKey(window, GLFW_KEY_ESCAPE) == GLFW_PRESS;
        if (escapeDown && !escapeWasDown) glfwSetWindowShouldClose(window, GLFW_TRUE);
        escapeWasDown = escapeDown;
        updateCamera(window, input, deltaTime);
        if (currentTime - lastVeinHumUpdate >= 0.25) {
            const int cameraX = static_cast<int>(
                std::floor(input.camera.position.x));
            const int cameraZ = static_cast<int>(
                std::floor(input.camera.position.z));
            const float hum = veil_dim::World::biomeAt(cameraX, cameraZ, seed)
                    == veil_dim::Biome::FracturedPlains
                ? nearbyBlueVeinHum(input.camera.position.x,
                                    input.camera.position.z, seed)
                : 0.0f;
            audio.setVeinHum(hum);
            lastVeinHumUpdate = currentTime;
        }

        // --- Creature: inspection keys (F focus, V wireframe, R drop, E shove) ---
        {
            auto justPressed = [&](int key, bool& was) {
                const bool down = glfwGetKey(window, key) == GLFW_PRESS;
                const bool fired = down && !was;
                was = down;
                return fired;
            };
            if (emergenceBegun) {
                updateEmergenceEffects(emergenceEffects, chunks, deltaTime);
            }
            if (emergenceBegun && emergence.active()) {
                const veil_dim::EmergenceFrame frame = emergence.advance(deltaTime);
                emergenceFrame = frame;
                creatureBody.y = static_cast<float>(creatureSpawn->y) + frame.riseOffset;
                creatureBody.vx = creatureBody.vy = creatureBody.vz = 0.0f;
                creatureBody.grounded = false;
                const Vec3 look = input.camera.forward();
                const Vec3 flat = normalize({look.x, 0.0f, look.z});
                const veil_dim::Listener listener{
                    input.camera.position.x, input.camera.position.y,
                    input.camera.position.z, flat.x, flat.z};
                const float groundTop = static_cast<float>(creatureGround) + 1.0f;

                if (frame.burst) {
                    breakEmergenceCrater(chunks, creatureX, creatureZ, seed,
                                         emergenceEffects);
                    craterOpened = true;
                }
                if (frame.finishedClimb) {
                    refillEmergenceShaft(chunks, creatureX, creatureZ, seed);
                }
                if (frame.playBreak) {
                    audio.play(veil_dim::SoundId::EmergenceBreak,
                               creatureBody.x, groundTop, creatureBody.z, listener);
                }
                if (frame.playScream) {
                    audio.play(veil_dim::SoundId::EmergenceScream,
                               creatureBody.x, groundTop, creatureBody.z, listener, 1.0f);
                }
                if (frame.playRoots) {
                    audio.play(veil_dim::SoundId::Roots, creatureBody.x,
                               groundTop - 1.0f, creatureBody.z, listener, 1.4f);
                }

                // Dust drifting up and hopping pebbles, rates set by the timeline.
                emergenceDustCarry += frame.dust * 26.0f * deltaTime;
                while (emergenceDustCarry >= 1.0f) {
                    emergenceDustCarry -= 1.0f;
                    emitEmergenceDust(emergenceEffects, groundTop,
                                      frame.underground ? 0.6f : 1.4f);
                }
                emergencePebbleCarry += frame.pebbles * deltaTime;
                while (emergencePebbleCarry >= 1.0f) {
                    emergencePebbleCarry -= 1.0f;
                    spawnEmergencePebble(emergenceEffects, seed);
                }

                // Limbs thrash while it climbs; it turns to face the player.
                creatureBrain.moveBlend = frame.thrash;
                creatureBrain.walkPhase += deltaTime * 11.0f * frame.thrash;
                if (!frame.underground) {
                    const float towardX = input.camera.position.x - creatureBody.x;
                    const float towardZ = input.camera.position.z - creatureBody.z;
                    const float wanted = std::atan2(towardX, towardZ) * 57.29578f;
                    const float turn = veil_dim::wrapDegrees(wanted - creatureBody.yawDegrees);
                    const float maxTurn = 260.0f * deltaTime;
                    creatureBody.yawDegrees = veil_dim::wrapDegrees(
                        creatureBody.yawDegrees + std::clamp(turn, -maxTurn, maxTurn));
                }
                audio.setWhisper(0.0f);
            }
            const bool introDone = emergenceBegun && !emergence.active();
            const Vec3 look = input.camera.forward();
            const Vec3 flat = normalize({look.x, 0.0f, look.z});
            if (introDone && justPressed(GLFW_KEY_F, keyFWas)) {
                const Vec3 center{creatureBody.x,
                                  creatureBody.y + creatureBody.height * 0.5f,
                                  creatureBody.z};
                input.camera.position =
                    center - look * std::max(6.0f, creatureBody.height * 2.5f);
            }
            if (introDone && justPressed(GLFW_KEY_V, keyVWas)) creatureWireframe = !creatureWireframe;
            if (introDone && justPressed(GLFW_KEY_N, keyNWas)) {
                creatureAiEnabled = !creatureAiEnabled;
                std::cout << "Creature AI " << (creatureAiEnabled ? "on" : "off") << '\n';
            }
            if (introDone && justPressed(GLFW_KEY_R, keyRWas)) {
                const int targetX = static_cast<int>(std::floor(
                    input.camera.position.x + flat.x * 8.0f));
                const int targetZ = static_cast<int>(std::floor(
                    input.camera.position.z + flat.z * 8.0f));
                if (veil_dim::World::biomeAt(targetX, targetZ, seed)
                    == veil_dim::Biome::FracturedPlains) {
                    creatureBody.x = static_cast<float>(targetX) + 0.5f;
                    creatureBody.z = static_cast<float>(targetZ) + 0.5f;
                    creatureBody.y = input.camera.position.y + 2.0f;
                    creatureBody.vx = creatureBody.vy = creatureBody.vz = 0.0f;
                } else {
                    std::cout << "Alien_Roots only appears in Fractured Plains.\n";
                }
            }
            if (introDone && justPressed(GLFW_KEY_E, keyEWas)) {
                creatureBody.vx += flat.x * 14.0f;
                creatureBody.vz += flat.z * 14.0f;
                creatureBody.vy += 4.0f;
            }

            // Physics: only while the chunk under the creature is loaded.
            if (introDone) {
                const int bodyChunkX = floorDivide(
                    static_cast<int>(std::floor(creatureBody.x)),
                    veil_dim::Chunk::Size);
                const int bodyChunkZ = floorDivide(
                    static_cast<int>(std::floor(creatureBody.z)),
                    veil_dim::Chunk::Size);
                const ChunkEntry* bodyChunk = findChunk(
                    chunks, bodyChunkX, bodyChunkZ);
                if (bodyChunk != nullptr && bodyChunk->chunk != nullptr) {
                    const veil_dim::SolidQuery solid =
                        [&chunks, seed](int bx, int by, int bz) {
                            if (by < 0) return true;
                            if (by >= veil_dim::Chunk::Height) return false;
                            if (veil_dim::World::biomeAt(bx, bz, seed)
                                != veil_dim::Biome::FracturedPlains) {
                                return true;
                            }
                            const int cx = floorDivide(bx, veil_dim::Chunk::Size);
                            const int cz = floorDivide(bz, veil_dim::Chunk::Size);
                            const ChunkEntry* entry = findChunk(chunks, cx, cz);
                            if (entry == nullptr || entry->chunk == nullptr) return true;
                            const veil_dim::Block block = entry->chunk->get(
                                bx - cx * veil_dim::Chunk::Size, by,
                                bz - cz * veil_dim::Chunk::Size);
                            return block != veil_dim::Block::Air
                                && !veil_dim::isLiquid(block)
                                && !veil_dim::isPlant(block);
                        };
                    if (creatureAiEnabled) {
                        veil_dim::thinkStalker(stalker, creatureBrain, creatureBody,
                                               deltaTime,
                                               input.camera.position.x,
                                               input.camera.position.z,
                                               flat.x, flat.z, solid);
                    }
                    veil_dim::stepBody(creatureBody, deltaTime, solid);
                    const float yawDelta = veil_dim::wrapDegrees(
                        creatureBody.yawDegrees - previousCreatureYaw);
                    const float wantedTurn = std::clamp(
                        yawDelta / std::max(deltaTime * 120.0f, 0.001f),
                        -1.0f, 1.0f);
                    creatureTurnAmount += (wantedTurn - creatureTurnAmount)
                        * std::min(1.0f, deltaTime * 9.0f);
                    previousCreatureYaw = creatureBody.yawDegrees;

                    {
                        const float awayX =
                            input.camera.position.x - creatureBody.x;
                        const float awayZ =
                            input.camera.position.z - creatureBody.z;
                        const veil_dim::SoundFrame sounds = soundTracker.update(
                            stalker.phase, creatureBrain.walkPhase,
                            creatureBody.grounded, deltaTime,
                            std::sqrt(awayX * awayX + awayZ * awayZ));
                        const veil_dim::Listener listener{
                            input.camera.position.x, input.camera.position.y,
                            input.camera.position.z, flat.x, flat.z};
                        for (int i = 0; i < sounds.count; ++i) {
                            audio.play(
                                sounds.events[static_cast<std::size_t>(i)],
                                creatureBody.x,
                                creatureBody.y + creatureBody.height * 0.3f,
                                creatureBody.z, listener);
                        }
                        audio.setWhisper(sounds.whisperGain);
                    }
                }
            }
        }
        const int cameraChunkX = floorDivide(
            static_cast<int>(std::floor(input.camera.position.x)), veil_dim::Chunk::Size);
        const int cameraChunkZ = floorDivide(
            static_cast<int>(std::floor(input.camera.position.z)), veil_dim::Chunk::Size);
        if (cameraChunkX != loadedCenterX || cameraChunkZ != loadedCenterZ) {
            updateLoadedChunks(chunks, cameraChunkX, cameraChunkZ, seed, generator);
            loadedCenterX = cameraChunkX;
            loadedCenterZ = cameraChunkZ;
        }
        acceptGeneratedChunks(chunks, generator, loadedCenterX, loadedCenterZ);
        buildOneDirtyChunk(chunks);
        if (!reportedReady && allChunksReady(chunks)) {
            std::cout << "Preview ready. Streaming nearby chunks in a "
                         "1,000,000 x 1,000,000 block world. Use WASD to move, "
                         "mouse to look, Space/Ctrl to fly, Shift to move faster, "
                         "and Escape to exit.\n";
            reportedReady = true;
            emergence.begin();
            emergenceBegun = true;
            creatureBody.y = static_cast<float>(creatureSpawn->y)
                - veil_dim::CreatureEmergence::Depth;
            creatureBody.vx = creatureBody.vy = creatureBody.vz = 0.0f;
            initializeEmergenceEffects(
                emergenceEffects, creatureX, creatureZ, seed);

            const float towardX = creatureBody.x - input.camera.position.x;
            const float towardZ = creatureBody.z - input.camera.position.z;
            const float horizontalDistance = std::hypot(towardX, towardZ);
            input.camera.yaw = std::atan2(towardZ, towardX) * 180.0f / Pi;
            input.camera.pitch = std::clamp(
                std::atan2(static_cast<float>(creatureSpawn->y) + 1.4f
                               - input.camera.position.y,
                           std::max(horizontalDistance, 0.1f))
                    * 180.0f / Pi,
                -35.0f, 20.0f);
        }

        int width = 0;
        int height = 0;
        glfwGetFramebufferSize(window, &width, &height);
        if (width > 0 && height > 0) {
            const auto fog = veil_dim::World::skyColor();
            Vec3 renderCameraPosition = input.camera.position;
            Vec3 renderCameraLook = input.camera.forward();
            if (emergenceBegun) {
                const bool running = emergence.active();
                emergenceShake += ((running ? emergenceFrame.shake : 0.0f) - emergenceShake)
                    * std::min(1.0f, 16.0f * deltaTime);
                emergenceFov += ((running ? emergenceFrame.fovKick : 0.0f) - emergenceFov)
                    * std::min(1.0f, 10.0f * deltaTime);
                if (emergenceShake > 0.0005f) {
                    const float st = static_cast<float>(currentTime);
                    renderCameraPosition.x += (std::sin(st * 31.0f)
                        + 0.5f * std::sin(st * 67.0f + 1.3f)) * emergenceShake;
                    renderCameraPosition.y += (std::cos(st * 27.0f)
                        + 0.5f * std::sin(st * 59.0f + 0.7f)) * emergenceShake * 0.7f;
                    renderCameraPosition.z += std::sin(st * 37.0f + 2.1f) * emergenceShake;
                    renderCameraLook.x += std::sin(st * 23.0f + 0.4f) * emergenceShake * 0.10f;
                    renderCameraLook.y += std::sin(st * 29.0f + 1.9f) * emergenceShake * 0.08f;
                }
            }
            glViewport(0, 0, width, height);
            glClearColor(fog.r, fog.g, fog.b, 1.0f);
            glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
            glUseProgram(program);

            const Mat4 projection = perspective(
                72.0f + emergenceFov, static_cast<float>(width) / static_cast<float>(height),
                0.1f, 360.0f);
            const Mat4 view = lookAt(renderCameraPosition,
                                     renderCameraPosition + renderCameraLook);
            glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1,
                               GL_FALSE, projection.value.data());
            glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1,
                               GL_FALSE, view.value.data());
            glUniform1i(glGetUniformLocation(program, "blockTexture"), 0);

            // Fog: fades into the sky colour, complete at the loaded edge.
            const float fogEnd = static_cast<float>(
                ViewChunkRadius * veil_dim::Chunk::Size) * 0.95f;
            const float fogStart = fogEnd * 0.25f;
            glUniform3f(glGetUniformLocation(program, "fogColor"),
                        fog.r, fog.g, fog.b);
            glUniform1f(glGetUniformLocation(program, "fogStart"), fogStart);
            glUniform1f(glGetUniformLocation(program, "fogEnd"), fogEnd);
            glUniform3f(glGetUniformLocation(program, "cameraPos"),
                        renderCameraPosition.x, renderCameraPosition.y,
                        renderCameraPosition.z);
            glUniform1f(glGetUniformLocation(program, "rimAmount"), 0.0f);
            glUniform1f(glGetUniformLocation(program, "shadowAlpha"), 0.0f);

            glDisable(GL_BLEND);
            glDepthMask(GL_TRUE);
            for (const auto& chunk : chunks) {
                for (const auto& batch : chunk.batches) {
                    if (batch.block == veil_dim::Block::PaleVeilWater) continue;
                    glUniform1i(glGetUniformLocation(program, "isWater"), 0);
                    glUniform1i(glGetUniformLocation(program, "isEmissive"),
                                veil_dim::isEmissive(batch.block) ? 1 : 0);
                    glActiveTexture(GL_TEXTURE0);
                    glBindTexture(GL_TEXTURE_2D, batch.texture);
                    glBindVertexArray(batch.vao);
                    glDrawArrays(GL_TRIANGLES, 0, batch.vertexCount);
                }
            }

            if (emergenceBegun) {
                // Cracks creep out while it rumbles; the inner ones are gone
                // once the crater opens.
                const float shown = emergence.active() ? emergenceFrame.crackProgress : 1.0f;
                const GLsizei visible = static_cast<GLsizei>(
                    shown * static_cast<float>(emergenceEffects.crackVertices)) / 3 * 3;
                const GLsizei firstCrack = craterOpened
                    ? emergenceEffects.crackInnerVertices : 0;
                drawEffectMesh(program, emergenceEffects.cracks,
                               loadTexture(veil_dim::Block::BlueVeinStone), true,
                               firstCrack, std::max(0, visible - firstCrack));
                updateEffectMesh(emergenceEffects.debris,
                                 buildEmergenceDebris(emergenceEffects));
                drawEffectMesh(program, emergenceEffects.debris,
                               loadTexture(veil_dim::Block::FracturedVeilstone), false);
            }

            const int creatureBlockX = static_cast<int>(
                std::floor(creatureBody.x));
            const int creatureBlockZ = static_cast<int>(
                std::floor(creatureBody.z));
            const bool creatureInBiome = veil_dim::World::biomeAt(
                creatureBlockX, creatureBlockZ, seed)
                == veil_dim::Biome::FracturedPlains;
            if (creatureInBiome) {
                drawCreature(program, alienRoots,
                           {creatureBody.x, creatureBody.y, creatureBody.z},
                           creatureBody.yawDegrees,
                           {static_cast<float>(currentTime), creatureBrain.moveBlend,
                            creatureBrain.walkPhase, creatureTurnAmount,
                            emergence.active() ? emergenceFrame.scream : 0.0f});
                if (creatureBody.grounded) {
                    drawCreatureShadow(program, alienRoots,
                                       {creatureBody.x, creatureBody.y + 0.03f,
                                        creatureBody.z});
                }
            }
            glUniform1i(glGetUniformLocation(program, "isEmissive"), 0);

            glEnable(GL_BLEND);
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
            glDepthMask(GL_FALSE);
            for (const auto& chunk : chunks) {
                for (const auto& batch : chunk.batches) {
                    if (batch.block != veil_dim::Block::PaleVeilWater) continue;
                    glUniform1i(glGetUniformLocation(program, "isWater"), 1);
                    glUniform1i(glGetUniformLocation(program, "isEmissive"), 0);
                    glBindTexture(GL_TEXTURE_2D, batch.texture);
                    glBindVertexArray(batch.vao);
                    glDrawArrays(GL_TRIANGLES, 0, batch.vertexCount);
                }
            }
            glDepthMask(GL_TRUE);
            glDisable(GL_BLEND);

            if (emergenceBegun && !emergenceEffects.puffs.empty()) {
                const Vec3 forward = input.camera.forward();
                const Vec3 right = normalize(cross(forward, {0.0f, 1.0f, 0.0f}));
                const Vec3 up = cross(right, forward);
                drawEmergenceDust(program, emergenceEffects, right, up);
            }

            if (currentTime - lastTitleUpdate > 0.25) {
                const int blockX = static_cast<int>(std::floor(input.camera.position.x));
                const int blockZ = static_cast<int>(std::floor(input.camera.position.z));
                const std::size_t loadedCount = static_cast<std::size_t>(
                    std::count_if(chunks.begin(), chunks.end(),
                        [](const ChunkEntry& chunk) {
                            return chunk.chunk != nullptr && !chunk.meshDirty;
                        }));
                const std::string title = "The Veil | "
                    + std::string(biomeName(veil_dim::World::biomeAt(blockX, blockZ, seed)))
                    + (reportedReady ? "" : " | Loading "
                        + std::to_string(loadedCount) + "/"
                        + std::to_string(chunks.size()))
                    + " | Seed " + std::to_string(seed)
                    + " | WASD move, Space/Ctrl fly, Shift boost, Esc exit";
                glfwSetWindowTitle(window, title.c_str());
                lastTitleUpdate = currentTime;
            }
        }

        glfwSwapBuffers(window);
        glfwPollEvents();
    }

    for (auto& chunk : chunks) releaseBatches(chunk.batches);
    audio.shutdown();
    releaseEffectMesh(emergenceEffects.cracks);
    releaseEffectMesh(emergenceEffects.debris);
    releaseEffectMesh(emergenceEffects.dust);
    if (emergenceEffects.dustTexture != 0) {
        glDeleteTextures(1, &emergenceEffects.dustTexture);
    }
    releaseCreature(alienRoots);
    deleteCachedTextures();
    glDeleteProgram(program);
    glfwDestroyWindow(window);
    glfwTerminate();
    return 0;
}
