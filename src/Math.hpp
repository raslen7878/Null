#pragma once

#include <array>
#include <cmath>
#include <cstddef>

struct Vec3 {
    float x;
    float y;
    float z;

    Vec3 operator+(Vec3 other) const {
        return {x + other.x, y + other.y, z + other.z};
    }
    Vec3 operator-(Vec3 other) const {
        return {x - other.x, y - other.y, z - other.z};
    }
    Vec3 operator*(float scalar) const {
        return {x * scalar, y * scalar, z * scalar};
    }
};

inline float dot(Vec3 a, Vec3 b) {
    return a.x * b.x + a.y * b.y + a.z * b.z;
}

inline Vec3 cross(Vec3 a, Vec3 b) {
    return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}

inline Vec3 normalize(Vec3 value) {
    const float length = std::sqrt(dot(value, value));
    return length > 0.0f ? value * (1.0f / length) : Vec3{0.0f, 0.0f, 0.0f};
}

struct Mat4 {
    std::array<float, 16> value{};

    static Mat4 identity() {
        Mat4 result{};
        result.value = {1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f, 0.0f, 0.0f,
                        0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f};
        return result;
    }

    static Mat4 translationYaw(Vec3 position, float yawDegrees) {
        constexpr float radians = 0.01745329251994329577f;
        const float cosine = std::cos(yawDegrees * radians);
        const float sine = std::sin(yawDegrees * radians);
        Mat4 result{};
        result.value = {cosine, 0.0f, -sine,  0.0f, 0.0f,       1.0f,       0.0f,       0.0f,
                        sine,   0.0f, cosine, 0.0f, position.x, position.y, position.z, 1.0f};
        return result;
    }

    static Mat4 perspective(float fovRadians, float aspect, float nearPlane, float farPlane) {
        Mat4 result{};
        const float f = 1.0f / std::tan(fovRadians / 2.0f);
        result.value[0] = f / aspect;
        result.value[5] = f;
        result.value[10] = (farPlane + nearPlane) / (nearPlane - farPlane);
        result.value[11] = -1.0f;
        result.value[14] = (2.0f * farPlane * nearPlane) / (nearPlane - farPlane);
        return result;
    }

    static Mat4 orthographic(float left, float right, float bottom, float top, float nearPlane,
                             float farPlane) {
        Mat4 result = identity();
        result.value[0] = 2.0f / (right - left);
        result.value[5] = 2.0f / (top - bottom);
        result.value[10] = -2.0f / (farPlane - nearPlane);
        result.value[12] = -(right + left) / (right - left);
        result.value[13] = -(top + bottom) / (top - bottom);
        result.value[14] = -(farPlane + nearPlane) / (farPlane - nearPlane);
        return result;
    }

    static Mat4 lookAt(Vec3 eye, Vec3 target, Vec3 up) {
        const Vec3 forward = normalize(target - eye);
        const Vec3 right = normalize(cross(forward, up));
        const Vec3 cameraUp = cross(right, forward);
        Mat4 result{};
        result.value = {right.x,          cameraUp.x,          -forward.x,        0.0f,
                        right.y,          cameraUp.y,          -forward.y,        0.0f,
                        right.z,          cameraUp.z,          -forward.z,        0.0f,
                        -dot(right, eye), -dot(cameraUp, eye), dot(forward, eye), 1.0f};
        return result;
    }
};

// Column-major product: (left * right) applies `right` first, then `left`.
inline Mat4 operator*(const Mat4& left, const Mat4& right) {
    Mat4 result{};
    for (int column = 0; column < 4; ++column) {
        for (int row = 0; row < 4; ++row) {
            float sum = 0.0f;
            for (int k = 0; k < 4; ++k) {
                sum += left.value[static_cast<std::size_t>(k * 4 + row)] *
                       right.value[static_cast<std::size_t>(column * 4 + k)];
            }
            result.value[static_cast<std::size_t>(column * 4 + row)] = sum;
        }
    }
    return result;
}

// The six clip planes of a view frustum, taken from projection * view.
// A point is inside when dot(plane.xyz, point) + plane.w >= 0 for every plane.
struct Frustum {
    std::array<std::array<float, 4>, 6> planes{};

    static Frustum fromViewProjection(const Mat4& m) {
        const auto row = [&m](int r) {
            return std::array<float, 4>{m.value[static_cast<std::size_t>(r)],
                                        m.value[static_cast<std::size_t>(4 + r)],
                                        m.value[static_cast<std::size_t>(8 + r)],
                                        m.value[static_cast<std::size_t>(12 + r)]};
        };
        const auto r0 = row(0);
        const auto r1 = row(1);
        const auto r2 = row(2);
        const auto r3 = row(3);
        Frustum frustum;
        for (std::size_t i = 0; i < 4; ++i) {
            frustum.planes[0][i] = r3[i] + r0[i]; // left
            frustum.planes[1][i] = r3[i] - r0[i]; // right
            frustum.planes[2][i] = r3[i] + r1[i]; // bottom
            frustum.planes[3][i] = r3[i] - r1[i]; // top
            frustum.planes[4][i] = r3[i] + r2[i]; // near
            frustum.planes[5][i] = r3[i] - r2[i]; // far
        }
        return frustum;
    }

    // False only when the axis-aligned box is completely outside one plane.
    // May report true for a box that is just outside a corner: that is safe,
    // it only means an occasional chunk is drawn that did not need to be.
    bool intersectsBox(Vec3 minimum, Vec3 maximum) const {
        for (const auto& plane : planes) {
            const float x = plane[0] >= 0.0f ? maximum.x : minimum.x;
            const float y = plane[1] >= 0.0f ? maximum.y : minimum.y;
            const float z = plane[2] >= 0.0f ? maximum.z : minimum.z;
            if (plane[0] * x + plane[1] * y + plane[2] * z + plane[3] < 0.0f)
                return false;
        }
        return true;
    }
};

struct Camera {
    Vec3 position{8.0f, 42.0f, 20.0f};
    float yaw{-90.0f};
    float pitch{-22.0f};

    Vec3 forward() const {
        constexpr float radians = 0.01745329251994329577f;
        return normalize({std::cos(yaw * radians) * std::cos(pitch * radians),
                          std::sin(pitch * radians),
                          std::sin(yaw * radians) * std::cos(pitch * radians)});
    }
};

// Helpers used by the mob renderer (SkinModel).
inline Mat4 multiply(const Mat4& a, const Mat4& b) {
    return a * b;
}

inline Mat4 translationMatrix(Vec3 offset) {
    Mat4 result = Mat4::identity();
    result.value[12] = offset.x;
    result.value[13] = offset.y;
    result.value[14] = offset.z;
    return result;
}

inline Mat4 rotationXMatrix(float degrees) {
    const float radians = degrees * 0.01745329251994329577f;
    const float c = std::cos(radians);
    const float s = std::sin(radians);
    Mat4 result{};
    result.value = {1.0f, 0.0f, 0.0f, 0.0f, 0.0f, c,    s,    0.0f,
                    0.0f, -s,   c,    0.0f, 0.0f, 0.0f, 0.0f, 1.0f};
    return result;
}

inline Mat4 rotationZMatrix(float degrees) {
    const float radians = degrees * 0.01745329251994329577f;
    const float c = std::cos(radians);
    const float s = std::sin(radians);
    Mat4 result{};
    result.value = {c,    s,    0.0f, 0.0f, -s,   c,    0.0f, 0.0f,
                    0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f};
    return result;
}
