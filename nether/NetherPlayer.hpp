#pragma once

#include <functional>

namespace nether {

struct Vec3 {
    float x{0.0f};
    float y{0.0f};
    float z{0.0f};
};

struct PlayerInput {
    float forward{0.0f};
    float sideways{0.0f};
    bool jump{false};
    bool sprint{false};
};

class Player {
public:
    using SolidBlockQuery = std::function<bool(int, int, int)>;

    explicit Player(Vec3 feetPosition = {8.0f, 48.0f, 8.0f});

    void update(const PlayerInput& input, float deltaTime, float yawDegrees,
                const SolidBlockQuery& isSolid, bool inLiquid = false);

    Vec3 position() const { return feetPosition; }
    Vec3 velocity() const { return movementVelocity; }
    bool grounded() const { return isGrounded; }

    static constexpr float Width = 0.6f;
    static constexpr float Height = 1.8f;
    static constexpr float EyeHeight = 1.55f;

private:
    Vec3 feetPosition;
    Vec3 movementVelocity{};
    bool isGrounded{false};

    bool collidesAt(Vec3 feet, const SolidBlockQuery& isSolid) const;
    bool moveAxis(int axis, float distance, const SolidBlockQuery& isSolid);
};

}
