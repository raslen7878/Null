#include "entities/core/EndEntityManager.hpp"
#include "entities/core/EndEntityRegistry.hpp"

#include <cassert>
#include <memory>

namespace {

class TestEntity final : public end_dim::Entity {
public:
    explicit TestEntity(end_dim::Vec3 position)
        : Entity(position, 1.0f, 2.0f, 10.0f) {}

    void update(end_dim::EntityWorldView&, end_dim::Vec3, float) override {}
    end_dim::EntityType entityType() const override {
        return end_dim::EntityType::Enderman;
    }
};

}

int main() {
    using namespace end_dim;

    EntityRegistry registry;
    assert(!registry.contains(EntityType::Enderman));
    assert(!registry.registerType(EntityType::Enderman, {}));
    const bool registered = registry.registerType(EntityType::Enderman, [](Vec3 position) {
        return std::make_unique<TestEntity>(position);
    });
    assert(registered);
    assert(!registry.registerType(EntityType::Enderman, [](Vec3 position) {
        return std::make_unique<TestEntity>(position);
    }));
    assert(registry.contains(EntityType::Enderman));
    assert(!registry.create(EntityType::Shulker, {}));

    const Vec3 position{3.0f, 4.0f, 5.0f};
    std::unique_ptr<Entity> created = registry.create(EntityType::Enderman, position);
    assert(created);
    assert(created->entityType() == EntityType::Enderman);
    assert(created->position.x == position.x);
    assert(created->position.y == position.y);
    assert(created->position.z == position.z);

    EntityManager manager;
    Entity* spawned = manager.spawn(EntityType::Enderman, position, registry);
    assert(spawned);
    assert(spawned->entityType() == EntityType::Enderman);
    assert(manager.entities().size() == 1);
    assert(manager.spawn(EntityType::Shulker, position, registry) == nullptr);
    assert(manager.entities().size() == 1);
}
