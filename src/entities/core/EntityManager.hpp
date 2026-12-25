#pragma once

#include <GL/glew.h>

#include "Math.hpp"
#include "entities/core/Breeding.hpp" // BREEDING
#include "entities/core/Entity.hpp"

#include <memory>
#include <vector>

class World;

class EntityManager {
  public:
    Entity* spawn(std::unique_ptr<Entity> entity);
    void update(World& world, Vec3 playerPosition, float deltaTime);
    void draw(GLuint shaderProgram) const;
    // Call while the OpenGL context is still current (mob models own GL objects).
    void clear();

    // Nearest living entity hit by the ray within maxDistance.
    bool raycast(Vec3 origin, Vec3 direction, float maxDistance, Entity*& hit,
                 float& distance) const;
    // Ray vs axis-aligned box (slab test). Writes the entry distance.
    static bool rayBox(Vec3 origin, Vec3 direction, Vec3 minimum, Vec3 maximum, float& distance);

    const std::vector<std::unique_ptr<Entity>>& entities() const {
        return list;
    }
    // BREEDING: makes the baby of a species when two animals mate.
    void setBabyFactory(Breeding::BabyFactory factory) {
        babyFactory = std::move(factory);
    }

  private:
    std::vector<std::unique_ptr<Entity>> list;
    Breeding::BabyFactory babyFactory; // BREEDING
};
