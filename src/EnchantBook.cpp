#include "EnchantBook.hpp"

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>

namespace {

constexpr double Pi = 3.14159265358979323846;

struct Mat {
    double m[16];
};

Mat identity() {
    return {{1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1}};
}
Mat multiply(const Mat& a, const Mat& b) {
    Mat r{};
    for (int row = 0; row < 4; ++row) {
        for (int col = 0; col < 4; ++col) {
            double sum = 0.0;
            for (int k = 0; k < 4; ++k)
                sum += a.m[row * 4 + k] * b.m[k * 4 + col];
            r.m[row * 4 + col] = sum;
        }
    }
    return r;
}
Mat translation(double x, double y, double z) {
    Mat r = identity();
    r.m[3] = x;
    r.m[7] = y;
    r.m[11] = z;
    return r;
}
Mat scaling(double x, double y, double z) {
    Mat r = identity();
    r.m[0] = x;
    r.m[5] = y;
    r.m[10] = z;
    return r;
}
Mat rotationX(double degrees) { // Axis.XP.rotationDegrees
    const double a = degrees * Pi / 180.0, c = std::cos(a), s = std::sin(a);
    return {{1, 0, 0, 0, 0, c, -s, 0, 0, s, c, 0, 0, 0, 0, 1}};
}
Mat rotationY(double degrees) { // Axis.YP.rotationDegrees
    const double a = degrees * Pi / 180.0, c = std::cos(a), s = std::sin(a);
    return {{c, 0, s, 0, 0, 1, 0, 0, -s, 0, c, 0, 0, 0, 0, 1}};
}
void transformPoint(const Mat& m, const double in[3], double out[3]) {
    for (int row = 0; row < 3; ++row) {
        out[row] = m.m[row * 4] * in[0] + m.m[row * 4 + 1] * in[1] + m.m[row * 4 + 2] * in[2] +
                   m.m[row * 4 + 3];
    }
}
void transformDirection(const Mat& m, const double in[3], double out[3]) {
    for (int row = 0; row < 3; ++row) {
        out[row] = m.m[row * 4] * in[0] + m.m[row * 4 + 1] * in[1] + m.m[row * 4 + 2] * in[2];
    }
}

// One ModelPart box, exactly the arguments of BookModel.createBodyLayer.
struct Cube {
    float u, v;    // texOffs
    float x, y, z; // addBox origin (pixels)
    float w, h, d; // size (pixels)
};

// ModelPart.Cube: vertex order and texture region of the six faces.
struct Face {
    int corner[4];              // indexes into the 8 box corners
    int uMin, vMin, uMax, vMax; // which of u0..u5 / v0..v2 the region uses
    double normal[3];
};

constexpr float TextureWidth = 64.0f;
constexpr float TextureHeight = 32.0f;

float frac(float value) {
    return value - std::floor(value);
}

} // namespace

EnchantBook::EnchantBook() {
    const auto now = std::chrono::steady_clock::now().time_since_epoch().count();
    random.setSeed(static_cast<std::int64_t>(now));
}

void EnchantBook::reset() {
    open = oOpen = flip = oFlip = flipT = flipA = 0.0f;
    lastKey = 0;
    lastSeconds = -1.0;
    tickClock = 0.0;
    partial = 0.0f;
}

// EnchantmentScreen.tickBook
void EnchantBook::tick(std::uint64_t itemKey, bool anyOffer) {
    if (itemKey != lastKey) {
        lastKey = itemKey;
        do {
            const int first = random.nextInt(4);
            const int second = random.nextInt(4);
            flipT += static_cast<float>(first - second);
        } while (flip <= flipT + 1.0f && flip >= flipT - 1.0f);
    }
    oFlip = flip;
    oOpen = open;
    open = anyOffer ? open + 0.2f : open - 0.2f;
    open = std::clamp(open, 0.0f, 1.0f);
    float diff = (flipT - flip) * 0.4f;
    diff = std::clamp(diff, -0.2f, 0.2f);
    flipA += (diff - flipA) * 0.9f;
    flip += flipA;
}

void EnchantBook::update(double seconds, std::uint64_t itemKey, bool anyOffer) {
    // A gap means the screen was closed: the game builds a new screen (book shut) on reopen.
    if (lastSeconds < 0.0 || seconds - lastSeconds > 0.25) {
        reset();
        lastSeconds = seconds;
        return tick(itemKey, anyOffer);
    }
    tickClock += seconds - lastSeconds;
    lastSeconds = seconds;
    int ticks = 0;
    while (tickClock >= 0.05 && ticks < 5) {
        tick(itemKey, anyOffer);
        tickClock -= 0.05;
        ++ticks;
    }
    if (tickClock > 0.05)
        tickClock = 0.05;
    partial = static_cast<float>(tickClock / 0.05);
}

void EnchantBook::build(float guiScale, float openValue, float oOpenValue, float flipValue,
                        float oFlipValue, float partialTick, std::vector<BookTriangle>& out) {
    out.clear();
    // EnchantmentScreen.extractBook: interpolate between the last two ticks.
    const float open = oOpenValue + (openValue - oOpenValue) * partialTick;
    const float flip = oFlipValue + (flipValue - oFlipValue) * partialTick;

    // GuiBookModelRenderer.renderToTexture
    const float pageFlip1 = std::clamp(frac(flip + 0.25f) * 1.6f - 0.3f, 0.0f, 1.0f);
    const float pageFlip2 = std::clamp(frac(flip + 0.75f) * 1.6f - 0.3f, 0.0f, 1.0f);
    // BookModel.State.forAnimation(0, ...): (sin(0) * 0.1 + 1.25) * open
    const float openness = 1.25f * open;

    // PictureInPictureRenderer: origin at (box centre, 17 GUI px), 40 px per model unit.
    const double scale = static_cast<double>(guiScale) * 40.0;
    Mat pose = translation(BoxWidth * guiScale * 0.5, 17.0 * guiScale, 0.0);
    pose = multiply(pose, scaling(scale, scale, -scale));
    pose = multiply(pose, rotationY(180.0));
    pose = multiply(pose, rotationX(25.0));
    pose = multiply(pose,
                    translation((1.0f - open) * 0.2f, (1.0f - open) * 0.1f, (1.0f - open) * 0.25f));
    pose = multiply(pose, rotationY(-(1.0f - open) * 90.0f - 90.0f));
    pose = multiply(pose, rotationX(180.0));

    struct Part {
        Cube cube;
        float offsetX, offsetY, offsetZ; // PartPose.offset, pixels
        float yRot;                      // radians
    };
    const float slide = std::sin(openness); // leftPages.x etc., pixels
    const std::array<Part, 7> parts{{
        {{0, 0, -6, -5, -0.005f, 6, 10, 0.005f}, 0, 0, -1, static_cast<float>(Pi) + openness},
        {{16, 0, 0, -5, -0.005f, 6, 10, 0.005f}, 0, 0, 1, -openness},
        {{12, 0, -1, -5, 0, 2, 10, 0.005f}, 0, 0, 0, static_cast<float>(Pi / 2.0)},
        {{0, 10, 0, -4, -0.99f, 5, 8, 1}, slide, 0, 0, openness},
        {{12, 10, 0, -4, -0.01f, 5, 8, 1}, slide, 0, 0, -openness},
        {{24, 10, 0, -4, 0, 5, 8, 0.005f}, slide, 0, 0, openness - openness * 2.0f * pageFlip1},
        {{24, 10, 0, -4, 0, 5, 8, 0.005f}, slide, 0, 0, openness - openness * 2.0f * pageFlip2},
    }};

    struct Pending {
        BookTriangle first, second;
        float depth;
    };
    std::vector<Pending> faces;
    faces.reserve(parts.size() * 6);

    for (const Part& part : parts) {
        const Cube& c = part.cube;
        Mat model = multiply(
            pose, translation(part.offsetX / 16.0, part.offsetY / 16.0, part.offsetZ / 16.0));
        model = multiply(model, rotationY(static_cast<double>(part.yRot) * 180.0 / Pi));

        const double x1 = c.x / 16.0, y1 = c.y / 16.0, z1 = c.z / 16.0;
        const double x2 = (c.x + c.w) / 16.0, y2 = (c.y + c.h) / 16.0, z2 = (c.z + c.d) / 16.0;
        const double corners[8][3] = {
            {x1, y1, z1}, {x2, y1, z1}, {x2, y2, z1}, {x1, y2, z1},  // t0..t3 (north)
            {x1, y1, z2}, {x2, y1, z2}, {x2, y2, z2}, {x1, y2, z2}}; // l0..l3 (south)
        const float u0 = c.u, u1 = c.u + c.d, u2 = c.u + c.d + c.w, u3 = c.u + c.d + c.w + c.w;
        const float u4 = c.u + c.d + c.w + c.d, u5 = c.u + c.d + c.w + c.d + c.w;
        const float v0 = c.v, v1 = c.v + c.d, v2 = c.v + c.d + c.h;
        struct FaceDef {
            int corner[4];
            float regionU0, regionV0, regionU1, regionV1; // arguments of the Polygon constructor
            double normal[3];
        };
        const FaceDef defs[6] = {
            {{5, 4, 0, 1}, u1, v0, u2, v1, {0, -1, 0}}, // down
            {{2, 3, 7, 6}, u2, v1, u3, v0, {0, 1, 0}},  // up
            {{0, 4, 7, 3}, u0, v1, u1, v2, {-1, 0, 0}}, // west
            {{1, 0, 3, 2}, u1, v1, u2, v2, {0, 0, -1}}, // north
            {{5, 1, 2, 6}, u2, v1, u4, v2, {1, 0, 0}},  // east
            {{4, 5, 6, 7}, u4, v1, u5, v2, {0, 0, 1}},  // south
        };
        for (const FaceDef& face : defs) {
            // Polygon constructor: corner 0 -> (u1,v0), 1 -> (u0,v0), 2 -> (u0,v1), 3 -> (u1,v1)
            const float faceU[4] = {face.regionU1, face.regionU0, face.regionU0, face.regionU1};
            const float faceV[4] = {face.regionV0, face.regionV0, face.regionV1, face.regionV1};
            double eyeNormal[3];
            transformDirection(model, face.normal, eyeNormal);
            // The camera looks down -z in eye space: only faces turned towards +z show
            // (entity render types cull the back faces).
            if (eyeNormal[2] <= 1e-9)
                continue;
            const double length =
                std::sqrt(eyeNormal[0] * eyeNormal[0] + eyeNormal[1] * eyeNormal[1] +
                          eyeNormal[2] * eyeNormal[2]);
            Pending pending{};
            BookVertex projected[4];
            double depthSum = 0.0;
            for (int k = 0; k < 4; ++k) {
                double eye[3];
                transformPoint(model, corners[face.corner[k]], eye);
                projected[k] = {static_cast<float>(eye[0]), static_cast<float>(eye[1]),
                                faceU[k] / TextureWidth, faceV[k] / TextureHeight,
                                static_cast<float>(eye[2])};
                depthSum += eye[2];
            }
            const float shade = 0.62f + 0.38f * static_cast<float>(eyeNormal[2] / length);
            pending.first = {{projected[0], projected[1], projected[2]}, shade};
            pending.second = {{projected[0], projected[2], projected[3]}, shade};
            pending.depth = static_cast<float>(depthSum / 4.0);
            faces.push_back(pending);
        }
    }
    // Far to near (smaller eye z is farther).
    std::stable_sort(faces.begin(), faces.end(),
                     [](const Pending& a, const Pending& b) { return a.depth < b.depth; });
    for (const Pending& pending : faces) {
        out.push_back(pending.first);
        out.push_back(pending.second);
    }
}

void EnchantBook::rasterize(const std::vector<BookTriangle>& triangles, const std::uint8_t* texture,
                            int textureWidth, int textureHeight, int width, int height,
                            std::vector<std::uint8_t>& out) {
    out.assign(static_cast<std::size_t>(std::max(width, 0)) *
                   static_cast<std::size_t>(std::max(height, 0)) * 4U,
               0);
    if (width <= 0 || height <= 0 || texture == nullptr || textureWidth <= 0 || textureHeight <= 0)
        return;
    std::vector<float> depth(static_cast<std::size_t>(width) * static_cast<std::size_t>(height),
                             -1e30f);
    for (const BookTriangle& triangle : triangles) {
        const BookVertex& a = triangle.vertex[0];
        const BookVertex& b = triangle.vertex[1];
        const BookVertex& c = triangle.vertex[2];
        const float denominator = (b.y - c.y) * (a.x - c.x) + (c.x - b.x) * (a.y - c.y);
        if (std::fabs(denominator) < 1e-9f)
            continue;
        const int x0 = std::max(0, static_cast<int>(std::floor(std::min({a.x, b.x, c.x}))));
        const int x1 = std::min(width - 1, static_cast<int>(std::ceil(std::max({a.x, b.x, c.x}))));
        const int y0 = std::max(0, static_cast<int>(std::floor(std::min({a.y, b.y, c.y}))));
        const int y1 = std::min(height - 1, static_cast<int>(std::ceil(std::max({a.y, b.y, c.y}))));
        for (int y = y0; y <= y1; ++y) {
            for (int x = x0; x <= x1; ++x) {
                const float px = static_cast<float>(x) + 0.5f;
                const float py = static_cast<float>(y) + 0.5f;
                const float w0 =
                    ((b.y - c.y) * (px - c.x) + (c.x - b.x) * (py - c.y)) / denominator;
                const float w1 =
                    ((c.y - a.y) * (px - c.x) + (a.x - c.x) * (py - c.y)) / denominator;
                const float w2 = 1.0f - w0 - w1;
                if (w0 < 0.0f || w1 < 0.0f || w2 < 0.0f)
                    continue;
                const float z = w0 * a.depth + w1 * b.depth + w2 * c.depth;
                const std::size_t index =
                    static_cast<std::size_t>(y) * static_cast<std::size_t>(width) +
                    static_cast<std::size_t>(x);
                if (z <= depth[index])
                    continue;
                const float u = w0 * a.u + w1 * b.u + w2 * c.u;
                const float v = w0 * a.v + w1 * b.v + w2 * c.v;
                const int tx =
                    std::clamp(static_cast<int>(std::floor(u * static_cast<float>(textureWidth))),
                               0, textureWidth - 1);
                const int ty =
                    std::clamp(static_cast<int>(std::floor(v * static_cast<float>(textureHeight))),
                               0, textureHeight - 1);
                const std::uint8_t* texel = texture + (static_cast<std::size_t>(ty) *
                                                           static_cast<std::size_t>(textureWidth) +
                                                       static_cast<std::size_t>(tx)) *
                                                          4U;
                if (texel[3] == 0)
                    continue;
                depth[index] = z;
                std::uint8_t* pixel = out.data() + index * 4U;
                for (int k = 0; k < 3; ++k) {
                    pixel[k] = static_cast<std::uint8_t>(
                        std::min(255.0f, static_cast<float>(texel[k]) * triangle.shade + 0.5f));
                }
                pixel[3] = 255;
            }
        }
    }
}
