// MOBAI-FRAMEWORK
#pragma once

#include "Math.hpp"

#include <cstddef>
#include <optional>
#include <vector>

class Mob;

struct NavPath {
    std::vector<Vec3> nodes; // cell centres at feet level
    std::size_t next{0};
    Vec3 target{0.0f, 0.0f, 0.0f};

    bool isDone() const {
        return next >= nodes.size();
    }
    bool sameAs(const NavPath& other) const {
        if (nodes.size() != other.nodes.size())
            return false;
        for (std::size_t i = 0; i < nodes.size(); ++i) {
            if (nodes[i].x != other.nodes[i].x || nodes[i].y != other.nodes[i].y ||
                nodes[i].z != other.nodes[i].z) {
                return false;
            }
        }
        return true;
    }
};

// Ground navigation: asks Pathfinder (A*) for a path and walks it node by node.
// Same job as the vanilla PathNavigation: waypoint reach scaled by body width, corner
// cutting, stuck detection and a per-node timeout. Bodies are in entities/core/MobImpl.hpp.
class PathNavigation {
  public:
    static constexpr int MaxExpansions = 900;

    explicit PathNavigation(Mob& owner) : mob(owner) {}

    // reachRange: the path may end this many cells (Manhattan) before the target.
    std::optional<NavPath> createPath(Vec3 targetFeet, int reachRange);
    bool moveTo(std::optional<NavPath> newPath, float speedModifier);
    bool moveTo(Vec3 targetFeet, int reachRange, float speedModifier) {
        return moveTo(createPath(targetFeet, reachRange), speedModifier);
    }

    void tick();
    bool isDone() const {
        return !path || path->isDone();
    }
    void stop() {
        path.reset();
    }
    // True when the next node is clearly higher than the mob (used for wall climbing).
    bool nextNodeIsAbove(float minimumRise) const;

  private:
    Mob& mob;
    std::optional<NavPath> path;
    float speedModifier{1.0f};
    long tickCount{0};
    long lastStuckCheck{0};
    Vec3 lastStuckPosition{0.0f, 0.0f, 0.0f};
    std::size_t timeoutNode{static_cast<std::size_t>(-1)};
    long timeoutTimer{0};
    long lastTimeoutCheck{0};
    double timeoutLimit{0.0};

    bool canUpdatePath() const;
    void followThePath();
    bool shouldTargetNextNodeInDirection(Vec3 mobPosition) const;
    void doStuckDetection(Vec3 mobPosition);
};
