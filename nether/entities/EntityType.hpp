#pragma once

#include <cstddef>
#include <cstdint>

namespace nether {

enum class EntityType {
    Piglin,
    Hoglin,
    Ghast,
    Fireball,
    Flame,
    Blaze,
    BlazeFireball,
    SpawnerBlaze,
    WitherSkeleton,
    ZombifiedPiglin, // ZOMBIFIED_PIGLIN
    MagmaCube, // MAGMA_CUBE
    Count
};

constexpr std::size_t EntityTypeCount = static_cast<std::size_t>(EntityType::Count);

// What a mob can say or do that makes a noise. Which sample files back each
// one is decided by the sound player, per entity type.
enum class MobSound : std::uint8_t {
    Idle,
    Angry,
    Attack,
    Hurt,
    Death,
    Step,
    Charge,     // a Ghast warming up a fireball
    Explode,
    Count
};

constexpr std::size_t MobSoundCount = static_cast<std::size_t>(MobSound::Count);

} // namespace nether
