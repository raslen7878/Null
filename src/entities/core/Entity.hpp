#pragma once

#include <GL/glew.h>

#include "Inventory.hpp"
#include "Math.hpp"
#include "MobSound.hpp"

#include <vector>

class World;

enum class MobType {
    Zombie,
    Sheep,
    Cow,
    Villager,
    Rabbit,
    Camel,
    Spider,
    Creeper,
    Pig,
    Fish,
    Squid,
    Armadillo,
    Horse,
    Donkey,
    Llama,
    LlamaSpit,
    Chicken,
    Wolf,
    Bee,
    Fox,
    PolarBear, // POLAR_BEAR
    Goat,
    Nautilus,
    Slime, // SLIME_FROG
    Frog,
    Tadpole, // TADPOLE
    Frogspawn,
    Skeleton, // SKELETON
    Axolotl,  // AXOLOTL
    Arrow,
    Turtle,   // TURTLE
    Dolphin,  // DOLPHIN
    Creaking, // CREAKING
    Enderman, // REDSTONE_ENDERMAN
    Phantom,  // REDSTONE_PHANTOM
    Minecart, // RAILS
    Parrot, // PARROT_V1
    Ocelot, // OCELOT_V1
    Panda,    // PANDA_V1
    Witch, // REDSTONE_WITCH
    CaveSpider, // CAVE_SPIDER
    Mule, // MULE
    IronGolem, // IRON_GOLEM
    Silverfish, // SILVERFISH
    Endermite,  // ENDERMITE
    Pillager, // PILLAGER
    Cat, // CAT
    Snowman, // SNOWMAN
    Boat, // BOAT
    Ravager, // RAID
    Vex,     // RAID
    Bat,     // BAT
    ArmorStand, // ARMOR_STAND
    ItemFrame,  // ITEM_FRAME
    WanderingTrader,
    Unknown
};

// Base class for every mob. `position` is the point at the entity's feet.
class Entity {
  public:
    static constexpr float HurtDuration = 0.4f;
    static constexpr float DeathDuration = 1.0f;

    Entity(Vec3 feetPosition, float width, float height, float maxHealth);
    virtual ~Entity() = default;

    void startAsBaby(float growthSeconds = 300.0f, float initialScale = 0.5f);
    void advanceGrowth(float deltaTime);
    bool raider{false};  // RAID: part of the current wave
    bool captain{false}; // RAID: killing it gives Bad Omen
    float growthRemaining() const { // VILLAGER-SAVE
        return growthDuration - growthElapsed;
    }
    bool isBaby() const {
        return baby;
    }
    float modelScale() const {
        return currentScale;
    }

    virtual void update(World& world, Vec3 playerPosition, float deltaTime) = 0;
    // Default: draws nothing. Mobs with a model override this.
    virtual void draw(GLuint shaderProgram) const {
        (void)shaderProgram;
    }
    // Called from hurt(); mobs queue their hurt/death sound here.
    virtual void onHurt(bool died) {
        (void)died;
    }
    // HERD_FLEE: called by EntityManager on the other animals of a herd when one of
    // them is hurt. awayDirection is the direction (x/z) the hurt animal was pushed.
    virtual void onHerdAlarm(Vec3 awayDirection) {
        (void)awayDirection;
    }

    virtual MobType mobType() const {
        return MobType::Unknown;
    }

    // impulse.x/z = horizontal knockback (decays over time), impulse.y = upward kick.
    void hurt(float damage, Vec3 impulse);
    // byPlayer = true when the hit comes from the player: lets mobs retaliate
    // (HurtByTargetGoal).
    void hurt(float damage, Vec3 impulse, bool byPlayer);
    unsigned hurtByPlayerStamp{0}; // increases every time the player hits this entity
    void tickTimers(float deltaTime);
    // 0 at the moment of death, 1 when the body is about to disappear.
    float deathProgress() const {
        return dying ? 1.0f - deathTimer / DeathDuration : 0.0f;
    }

    Vec3 position;
    Vec3 velocity{0.0f, 0.0f, 0.0f};
    Vec3 knockback{0.0f, 0.0f, 0.0f};
    float yaw{0.0f}; // degrees
    float width;
    float height;
    float health;
    float hurtTimer{0.0f};
    float deathTimer{0.0f};
    bool grounded{false};
    // LEADS: see Leads.hpp
    bool leashed{false};
    bool leashTied{false};
    const Entity* leashHolder{nullptr};
    Vec3 leashAnchor{0.0f, 0.0f, 0.0f};
    Vec3 leashEnd{0.0f, 0.0f, 0.0f};
    bool collidedHorizontally{false};
    bool dying{false};
    bool dead{false};

    // ENCHANT_FIRE: Fire Aspect sets a creature alight: 1 damage every second, no knockback.
    float burnTimer{0.0f}; // seconds of fire left
    float burnTick{0.0f};
    void ignite(float seconds) {
        if (dead || dying)
            return;
        if (seconds > burnTimer)
            burnTimer = seconds;
    }
    bool burning() const {
        return burnTimer > 0.0f;
    }
    void burnDamage(float damage);
    void tickBurning(float deltaTime);

  private:
    float adultWidth;
    float adultHeight;
    float growthDuration{0.0f};
    float growthElapsed{0.0f};
    float initialBabyScale{0.5f};
    float currentScale{1.0f};
    bool baby{false};

  public:
    // Sounds waiting to be played at this entity's position (drained by main each frame).
    std::vector<MobSound> pendingSounds;
    std::vector<ItemStack> pendingDrops;
    // WOLF_TAME: an animal that cannot breed right now (a wild wolf) says so here.
    virtual bool breedingBlocked() const {
        return false;
    }

    // HERD: filled by EntityManager every frame for horses and donkeys: the
    // position of the nearest animal of the same kind (if there is one).
    bool hasHerdMate{false};
    Vec3 herdMatePosition{0.0f, 0.0f, 0.0f};
    // HERD_FLEE: set by a herd animal when it is hurt, cleared by EntityManager.
    bool herdAlarm{false};
    Vec3 herdAlarmDirection{0.0f, 0.0f, 0.0f};

    // BREEDING: seconds left in love, seconds before it can breed again, hearts to
    // show (drained by main), timer between heart puffs.
    float loveTimer{0.0f};
    float breedCooldown{0.0f};
    int heartBurst{0};
    float heartEmitTimer{0.0f};

    // FROG_BREED: face this point after the update (partner / water), and the pregnancy
    // of a frog that must lay frogspawn.
    bool hasMate{false};
    float meetTimer{0.0f}; // BREED_PAUSE
    Vec3 matePosition{0.0f, 0.0f, 0.0f};
    float pregnantTimer{0.0f};
    float pregnantSearch{0.0f};
    bool hasSpawnTarget{false};
    Vec3 spawnTarget{0.0f, 0.0f, 0.0f};
};
