#pragma once

#include "Entity.hpp"

#include <cstddef>
#include <memory>
#include <utility>
#include <vector>

namespace end_dim {

class EntityManager {
public:
    template <class T, class... Args>
    T& spawn(Args&&... args) {
        auto entity = std::make_unique<T>(std::forward<Args>(args)...);
        T& reference = *entity;
        entities.push_back(std::move(entity));
        return reference;
    }

    void update(float deltaTime, const EntityContext& context);
    // Calls fn(T&) for every creature of type T (or derived from it).
    template <class T, class Fn>
    void forEach(Fn&& fn) const {
        for (const auto& entity : entities) {
            if (T* typed = dynamic_cast<T*>(entity.get())) fn(*typed);
        }
    }
    // Deletes the creatures that report removable(). Call it after handling
    // their last moments, so no pointer is left dangling.
    void removeFinished();
    std::size_t size() const { return entities.size(); }

private:
    std::vector<std::unique_ptr<Entity>> entities;
};

}
