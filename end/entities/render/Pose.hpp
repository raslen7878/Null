#pragma once

#include "EndPlayer.hpp"

#include <cmath>

namespace end_dim {

constexpr float Pi = 3.14159265358979323846f;

inline float wrapAngle(float angle) {
    while (angle > Pi) angle -= 2.0f * Pi;
    while (angle < -Pi) angle += 2.0f * Pi;
    return angle;
}

// Direction of travel: yaw 0 = +x, yaw 90 degrees = +z; pitch > 0 = nose up.
inline Vec3 forwardVector(float yaw, float pitch) {
    const float horizontal = std::cos(pitch);
    return Vec3{std::cos(yaw) * horizontal, std::sin(pitch), std::sin(yaw) * horizontal};
}

// A rigid transform (rotation + translation). `a * b` applies b first, then a,
// so child poses are written parent * local.
struct Pose {
    float m[3][3]{{1.0f, 0.0f, 0.0f}, {0.0f, 1.0f, 0.0f}, {0.0f, 0.0f, 1.0f}};
    Vec3 t{};

    Vec3 apply(Vec3 v) const {
        return Vec3{m[0][0] * v.x + m[0][1] * v.y + m[0][2] * v.z + t.x,
                    m[1][0] * v.x + m[1][1] * v.y + m[1][2] * v.z + t.y,
                    m[2][0] * v.x + m[2][1] * v.y + m[2][2] * v.z + t.z};
    }

    Pose operator*(const Pose& local) const {
        Pose result;
        for (int row = 0; row < 3; ++row) {
            for (int column = 0; column < 3; ++column) {
                float sum = 0.0f;
                for (int k = 0; k < 3; ++k) sum += m[row][k] * local.m[k][column];
                result.m[row][column] = sum;
            }
        }
        result.t = apply(local.t);
        return result;
    }

    static Pose translation(Vec3 offset) {
        Pose pose;
        pose.t = offset;
        return pose;
    }
    static Pose rotationX(float angle) {
        Pose pose;
        const float c = std::cos(angle);
        const float s = std::sin(angle);
        pose.m[1][1] = c; pose.m[1][2] = -s;
        pose.m[2][1] = s; pose.m[2][2] = c;
        return pose;
    }
    static Pose rotationY(float angle) {
        Pose pose;
        const float c = std::cos(angle);
        const float s = std::sin(angle);
        pose.m[0][0] = c; pose.m[0][2] = s;
        pose.m[2][0] = -s; pose.m[2][2] = c;
        return pose;
    }
    static Pose rotationZ(float angle) {
        Pose pose;
        const float c = std::cos(angle);
        const float s = std::sin(angle);
        pose.m[0][0] = c; pose.m[0][1] = -s;
        pose.m[1][0] = s; pose.m[1][1] = c;
        return pose;
    }

    // A model part: offset in texture pixels (1 block = 16 px), then the
    // rotations in the order Z, Y, X (X is applied to the points first).
    static Pose part(Vec3 offsetPixels, float rx, float ry, float rz) {
        return translation(Vec3{offsetPixels.x / 16.0f, offsetPixels.y / 16.0f,
                                offsetPixels.z / 16.0f})
            * rotationZ(rz) * rotationY(ry) * rotationX(rx);
    }
};

// Where a creature stands in the world: its model faces local -z, which this
// turns to the travel direction (yaw/pitch), with an optional roll.
inline Pose entityPose(Vec3 position, float yaw, float pitch, float roll) {
    return Pose::translation(position) * Pose::rotationY(-(yaw + Pi * 0.5f))
        * Pose::rotationX(pitch) * Pose::rotationZ(roll);
}

}
