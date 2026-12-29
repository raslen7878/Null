#pragma once

// THIRD_PERSON: the player's body (Steve skin) with Minecraft-style animation:
// walk/run limb swing, idle arm bob, attack/mining swing, crawl stroke and sitting.
// PLAYER_ANIM: formulas follow HumanoidModel.setupAnim / AnimationUtils.bobModelPart.

#include <GL/glew.h>

#include "Inventory.hpp"
#include "Math.hpp"

#include <array>
#include <map>
#include <memory>
#include <string>
#include <vector>

class SkinModel;

class PlayerAvatar {
  public:
    PlayerAvatar();
    ~PlayerAvatar();
    PlayerAvatar(const PlayerAvatar&) = delete;
    PlayerAvatar& operator=(const PlayerAvatar&) = delete;

    // Call only while the OpenGL context is current (also clear()).
    bool initialize(const std::string& skinPath);
    void clear();
    bool isValid() const;

    // Call every frame. swimming = lying in the water, crawl stroke.
    void update(float deltaTime, float cameraYawDegrees, float cameraPitchDegrees,
                float horizontalSpeed, bool swimming, bool sitting = false);
    // Call every frame BEFORE update(): held = attack/mine button held (the arm keeps
    // swinging), started = a single click happened this frame (right click / use).
    void setSwing(bool held, bool started);
    // Red hurt overlay for 0.5 s (Minecraft: 10 ticks). Call when the player loses health.
    void flashHurt();
    // SNEAK: crouch pose (call every frame).
    void setSneaking(bool value) {
        sneaking = value;
    }
    // EAT_DRINK: right arm to the mouth while eating / drinking (call every frame).
    void setUsing(bool eatingNow, bool drinkingNow) {
        eating = eatingNow;
        drinking = drinkingNow;
    }
    // BOW: aiming pose while the bow is drawn (call every frame).
    void setBowDrawn(bool value) {
        bowDrawn = value;
    }
    // SHIELD: the shield is raised (call every frame).
    void setBlocking(bool value) {
        blocking = value;
    }
    // Degrees that keep the shield plate upright when the arm is raised (0 at rest).
    float shieldTilt() const {
        return -angles[2] * blockBlend;
    }
    // REDSTONE_TRIDENT_CHARGE: right arm raised while a trident is charged (call every frame).
    void setTridentRaised(bool value) {
        tridentRaised = value;
    }
    // DEATH: the body falls over while dead (call every frame).
    void setDead(bool value) {
        dead = value;
    }
    // ITEM_IN_HAND: model matrix of the right arm from the last draw() (false before it).
    bool rightArmModel(Mat4& out) const {
        if (partModels.size() < 3)
            return false;
        out = partModels[2];
        return true;
    }
    // ARMOR: helmet, chestplate, leggings, boots (call every frame).
    void setArmor(const std::array<ItemStack, ArmorSlotCount>& equipped);
    void draw(GLuint program, Vec3 feetPosition) const;

  private:
    std::unique_ptr<SkinModel> model;
    // ARMOR: one layer per slot and material, made the first time it is worn.
    std::map<int, std::unique_ptr<SkinModel>> armorModels;
    std::array<const SkinModel*, ArmorSlotCount> wornArmor{};
    bool yawKnown{false};
    float bodyYaw{0.0f};
    float ageTicks{0.0f}; // time in Minecraft ticks (20 per second), drives the idle bob
    float walkSpeed{0.0f}; // smoothed 0..1 (WalkAnimationState.speed)
    float walkPos{0.0f};   // WalkAnimationState.position
    float swimPhase{0.0f};
    float swimBlend{0.0f};
    float sitBlend{0.0f}; // SIT
    float bodyPitch{0.0f};
    float swingTime{-1.0f}; // seconds into the current swing, -1 = not swinging
    bool swingHeld{false};
    bool swingQueued{false};
    float hurtTime{0.0f};
    bool sneaking{false};
    float sneakBlend{0.0f};
    bool eating{false}; // EAT_DRINK
    bool drinking{false};
    float eatBlend{0.0f};
    float drinkBlend{0.0f};
    float chewPhase{0.0f};
    bool bowDrawn{false}; // BOW
    float bowBlend{0.0f};
    bool blocking{false}; // SHIELD
    float blockBlend{0.0f};
    bool tridentRaised{false}; // REDSTONE_TRIDENT_CHARGE
    float tridentBlend{0.0f};
    bool dead{false}; // DEATH
    float deathTime{0.0f};
    mutable std::vector<Mat4> partModels; // ITEM_IN_HAND: filled by draw()
    std::array<float, 6> angles{}; // head, body, right arm, left arm, right leg, left leg
    std::array<float, 6> yawAngles{};
    std::array<float, 6> rollAngles{};
    std::array<Vec3, 6> partOffsets{}; // skin pixels
};
