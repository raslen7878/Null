// RAID: what the evoker's spells do in the world (fangs, vexes) and the vex attacks.
#pragma once

#include "Math.hpp"
#include "entities/core/EntityManager.hpp"

#include <vector>

class World;

class IllagerMagic {
  public:
    struct Hit {
        Vec3 source;
        float damage;
    };

    bool initialize(); // fang model; call while the OpenGL context is current
    void shutdown();
    // Casts the pending spells, moves vexes and fangs; returns what hits the player.
    std::vector<Hit> update(float deltaTime, const World& world, EntityManager& entities,
                            Vec3 playerPosition, bool& fangSound);
    void draw(GLuint shaderProgram) const;

  private:
    struct Fang {
        Vec3 position;
        float yaw;
        float delay; // before it comes out of the ground
        float age{0.0f};
        bool bitten{false};
    };
    std::vector<Fang> fangs;
};
