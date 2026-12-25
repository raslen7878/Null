#pragma once

#include "EndChunk.hpp"

#include <functional>
#include <utility>

namespace end_dim {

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
    // For slabs and stairs: fills up to two boxes (inside the cell) and returns how many.
    using CellBoxQuery = std::function<int(int, int, int, CellBox*)>;
    // True when the cell holds a ladder: inside one the player climbs.
    using LadderQuery = std::function<bool(int, int, int)>;

    explicit Player(Vec3 feetPosition = {8.0f, 48.0f, 8.0f});

    void update(const PlayerInput& input, float deltaTime, float yawDegrees,
                const SolidBlockQuery& isSolid, bool inLiquid = false);

    Vec3 position() const { return feetPosition; }
    Vec3 velocity() const { return movementVelocity; }
    bool grounded() const { return isGrounded; }
    // Optional: the partial blocks (slabs, stairs) the player collides with and steps up onto.
    void setCellBoxQuery(CellBoxQuery query) { cellBoxes = std::move(query); }
    void setLadderQuery(LadderQuery query) { ladderCells = std::move(query); }
    bool onLadder() const { return touchesLadder(); }
    // Used to bring the player back after falling into the void.
    void teleport(Vec3 feet) {
        feetPosition = feet;
        movementVelocity = {};
        isGrounded = false;
    }

    static constexpr float Width = 0.6f;
    static constexpr float Height = 1.8f;
    static constexpr float EyeHeight = 1.55f;

private:
    Vec3 feetPosition;
    Vec3 movementVelocity{};
    bool isGrounded{false};
    CellBoxQuery cellBoxes;
    LadderQuery ladderCells;

    bool collidesAt(Vec3 feet, const SolidBlockQuery& isSolid) const;
    bool touchesLadder() const;
    bool moveAxis(int axis, float distance, const SolidBlockQuery& isSolid);
    bool tryStepUp(Vec3& candidate, const SolidBlockQuery& isSolid) const;
};

}
