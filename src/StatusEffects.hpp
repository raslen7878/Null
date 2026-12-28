#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>

// Every timed status effect in the game. To add a new one:
//   1. add it here (before Count) and give it a name in effectInfo(),
//   2. give it an icon in effectIcon() (InventoryUI.cpp),
//   3. read it where it matters, e.g. statusEffects.active(EffectType::X).
// Instant potions (Healing) are not effects: they act once when drunk.
enum class EffectType : std::size_t {
    Speed = 0,
    FireResistance,
    NightVision,
    Regeneration,
    WaterBreathing,
    JumpBoost,
    Hunger,
    Poison,
    Nausea,
    Slowness,
    Weakness,
    Invisibility,
    DolphinsGrace,
    Absorption,
    SlowFalling, // REDSTONE_SLOW_FALLING
    Strength,    // REDSTONE_STRENGTH_POTION
    Count
};

struct EffectInfo {
    const char* name;
    bool beneficial;
};

constexpr EffectInfo effectInfo(EffectType type) {
    switch (type) {
    case EffectType::Speed:
        return {"Speed", true};
    case EffectType::FireResistance:
        return {"Fire Resistance", true};
    case EffectType::NightVision:
        return {"Night Vision", true};
    case EffectType::Regeneration:
        return {"Regeneration", true};
    case EffectType::WaterBreathing:
        return {"Water Breathing", true};
    case EffectType::JumpBoost:
        return {"Jump Boost", true};
    case EffectType::Hunger:
        return {"Hunger", false};
    case EffectType::Poison:
        return {"Poison", false};
    case EffectType::Nausea:
        return {"Nausea", false};
    case EffectType::Slowness:
        return {"Slowness", false};
    case EffectType::Weakness:
        return {"Weakness", false};
    case EffectType::Invisibility:
        return {"Invisibility", true};
    case EffectType::DolphinsGrace:
        return {"Dolphin's Grace", true};
    case EffectType::Absorption:
        return {"Absorption", true};
    case EffectType::SlowFalling:
        return {"Slow Falling", true};
    case EffectType::Strength:   // REDSTONE_STRENGTH_POTION
        return {"Strength", true};
    default:
        return {"", true};
    }
}

class StatusEffects {
  public:
    static constexpr std::size_t TypeCount = static_cast<std::size_t>(EffectType::Count);

    // Vanilla rule: a stronger (or, at equal strength, longer) effect replaces
    // the current one; a weaker one is ignored. amplifier 0 = level I.
    void add(EffectType type, float seconds, int amplifier = 0) {
        Entry& entry = entries_[index(type)];
        const bool replace = entry.seconds <= 0.0f || amplifier > entry.amplifier ||
                             (amplifier == entry.amplifier && seconds > entry.seconds);
        if (replace) {
            entry.seconds = seconds;
            entry.amplifier = amplifier;
        }
    }

    void update(float deltaTime) {
        for (Entry& entry : entries_) {
            entry.seconds = std::max(0.0f, entry.seconds - deltaTime);
            if (entry.seconds <= 0.0f)
                entry.amplifier = 0;
        }
    }

    // Removes every effect (call this on death, or when drinking milk).
    void clear() {
        entries_ = {};
        regenerationTimer_ = 0.0f;
        poisonTimer_ = 0.0f;
    }
    void remove(EffectType type) {
        entries_[index(type)] = {};
    }

    bool active(EffectType type) const {
        return entries_[index(type)].seconds > 0.0f;
    }
    float secondsLeft(EffectType type) const {
        return entries_[index(type)].seconds;
    }
    int amplifier(EffectType type) const {
        return entries_[index(type)].amplifier;
    }

    // ---- What the effects do (gameplay hooks) ----
    // Speed: +20% movement per level, Slowness: -15% per level. They add up like in
    // vanilla (Speed I + Slowness I = +5%) and never go below 10%.
    float speedMultiplier() const {
        float change = 0.0f;
        if (active(EffectType::Speed)) {
            change += 0.2f * static_cast<float>(amplifier(EffectType::Speed) + 1);
        }
        if (active(EffectType::Slowness)) {
            change -= 0.15f * static_cast<float>(amplifier(EffectType::Slowness) + 1);
        }
        return std::max(0.1f, 1.0f + change);
    }
    // Dolphin's Grace: much faster swimming. main applies it only while the player is in
    // the water; on land it does nothing.
    float swimSpeedMultiplier() const {
        return active(EffectType::DolphinsGrace) ? 2.0f : 1.0f;
    }
    // Weakness: your melee hits do 4 damage less per level (never below 0).
    float weaknessPenalty() const {
        return active(EffectType::Weakness)
                   ? 4.0f * static_cast<float>(amplifier(EffectType::Weakness) + 1)
                   : 0.0f;
    }
    // Strength (REDSTONE_STRENGTH_POTION): your melee hits do 3 damage more per level.
    float strengthBonus() const {
        return active(EffectType::Strength)
                   ? 3.0f * static_cast<float>(amplifier(EffectType::Strength) + 1)
                   : 0.0f;
    }
    // Invisibility: mobs only notice you from 70% of their range times the share of armor
    // slots you wear (at least 10%), like vanilla: no armor = 7% (2 blocks for a zombie).
    float mobDetectionScale(int armorPieces) const {
        if (!active(EffectType::Invisibility))
            return 1.0f;
        const float cover = std::max(0.1f, static_cast<float>(armorPieces) / 4.0f);
        return 0.7f * std::min(1.0f, cover);
    }
    // Fire Resistance: no burn damage.
    bool fireImmune() const {
        return active(EffectType::FireResistance);
    }
    // Water Breathing: no air is used up under water.
    bool canBreatheUnderwater() const {
        return active(EffectType::WaterBreathing);
    }
    // Jump Boost: extra launch speed as a fraction of a normal jump. Vanilla adds
    // 0.1 blocks/tick to the 0.42 launch speed for every level.
    float jumpBoostExtra() const {
        return active(EffectType::JumpBoost)
                   ? 0.1f / 0.42f * static_cast<float>(amplifier(EffectType::JumpBoost) + 1)
                   : 0.0f;
    }
    // Night Vision: 0..1 brightness boost for the shader. During the last 10
    // seconds it flickers, like vanilla.
    float nightVisionScale() const {
        if (!active(EffectType::NightVision))
            return 0.0f;
        const float seconds = secondsLeft(EffectType::NightVision);
        if (seconds > 10.0f)
            return 1.0f;
        return 0.7f + std::sin(seconds * 12.566371f) * 0.3f;
    }
    // Regeneration: one health point every 2.5 s at level I (halved per level).
    // Returns the health to give this frame; call it once per frame after update().
    float regenerationHealing(float deltaTime) {
        if (!active(EffectType::Regeneration)) {
            regenerationTimer_ = 0.0f;
            return 0.0f;
        }
        const float interval =
            2.5f / static_cast<float>(1 << std::min(amplifier(EffectType::Regeneration), 4));
        regenerationTimer_ += deltaTime;
        float healed = 0.0f;
        while (regenerationTimer_ >= interval) {
            regenerationTimer_ -= interval;
            healed += 1.0f;
        }
        return healed;
    }

    // Hunger: 0.1 exhaustion per second per level, i.e. one hunger point every 40/level s.
    float hungerExhaustion(float deltaTime) const {
        return active(EffectType::Hunger)
                   ? 0.1f * static_cast<float>(amplifier(EffectType::Hunger) + 1) * deltaTime
                   : 0.0f;
    }
    // Poison: one health point every 1.25 s at level I (halved per level). Returns the
    // damage to deal this frame; the caller must never let it kill (vanilla leaves 1 HP).
    float poisonDamage(float deltaTime) {
        if (!active(EffectType::Poison)) {
            poisonTimer_ = 0.0f;
            return 0.0f;
        }
        const float interval =
            1.25f / static_cast<float>(1 << std::min(amplifier(EffectType::Poison), 4));
        poisonTimer_ += deltaTime;
        float damage = 0.0f;
        while (poisonTimer_ >= interval) {
            poisonTimer_ -= interval;
            damage += 1.0f;
        }
        return damage;
    }
    // Nausea: 0..1 strength of the screen sway; it fades out over the last 2 seconds.
    float nauseaStrength() const {
        return active(EffectType::Nausea) ? std::min(1.0f, secondsLeft(EffectType::Nausea) / 2.0f)
                                          : 0.0f;
    }

  private:
    struct Entry {
        float seconds{0.0f};
        int amplifier{0};
    };
    std::array<Entry, TypeCount> entries_{};
    float regenerationTimer_{0.0f};
    float poisonTimer_{0.0f};

    static std::size_t index(EffectType type) {
        return static_cast<std::size_t>(type);
    }
};
