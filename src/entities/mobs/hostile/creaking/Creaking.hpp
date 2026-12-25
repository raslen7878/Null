#pragma once

#include "entities/core/Mob.hpp"

// CREAKING: the Creaking of the Pale Garden. It stands completely still while a player looks at
// it and walks fast towards the player when nobody does; it hits for 3. It cannot be killed by
// hitting it (a huge health pool): it dies when its creaking heart is gone, or collapse() is called
// (day time). The CreakingSpawner (CreakingSpawner.hpp) wakes the hearts at night and spawns one.
class Creaking : public Mob {
  public:
    explicit Creaking(Vec3 feetPosition);

    MobType mobType() const override {
        return MobType::Creaking;
    }

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    // main calls this every frame: true when the Creaking landed a hit since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        const bool hit = takeAttack();
        if (hit)
            pendingSounds.push_back(MobSound::CreakingAttack); // CREAKING_SOUNDS
        return hit;
    }

    // main calls this every frame before EntityManager::update: where the player's eyes are and
    // which way they look (a unit vector). The Creaking freezes while it is in view.
    static void setViewer(Vec3 eye, Vec3 direction) {
        viewerEye = eye;
        viewerDirection = direction;
        viewerKnown = true;
    }
    static void clearViewer() {
        viewerKnown = false;
    }

    // The Creaking falls to pieces (the heart is gone, or it is day).
    void collapse();
    bool isFrozen() const {
        return frozen;
    }

    // Tuning: how far away it can be looked at, and how central the player's gaze must be
    // (cosine of the angle between the view direction and the direction to the Creaking).
    static constexpr float WatchRange = 32.0f;
    static constexpr float GazeCosine = 0.75f; // about 41 degrees

  protected:
    bool isAiFrozen() const override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;
    bool isBeingWatched() const;

    static inline Vec3 viewerEye{0.0f, 0.0f, 0.0f};
    static inline Vec3 viewerDirection{0.0f, 0.0f, 1.0f};
    static inline bool viewerKnown{false};

    mutable bool frozen{false};
    mutable bool wasFrozen{false}; // CREAKING_SOUNDS
    mutable int soundDelay{0};
    float sayTimer{5.0f};
    int lastStepIndex{0};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float animTime{0.0f};
};
