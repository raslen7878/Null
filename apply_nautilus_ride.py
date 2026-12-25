#!/usr/bin/env python3
"""apply_nautilus_ride.py - fish items for the nautilus: follow, feed, tame, saddle, ride.

Run from the project root after apply_nautilus.py, apply_nautilus_exact.py and
apply_nautilus_shell.py:   python3 apply_nautilus_ride.py

NEW ITEMS (icons already in assets/textures/items): Pufferfish and Saddle
    Inventory.hpp/.cpp, the UI atlas, DroppedItems.cpp. A dead pufferfish now drops a
    Pufferfish item (it dropped nothing before; Fish.cpp).

NAUTILUS
  * FOLLOWS a player who holds a fish (raw/cooked cod or salmon, tropical fish, pufferfish)
    within 10 blocks.
  * RIGHT CLICK with a fish: heals it (pufferfish / tropical fish 2, raw cod / salmon 4,
    cooked cod 10, cooked salmon 12). A wild nautilus fed a PUFFERFISH is tamed with a 1/3
    chance. A tamed nautilus never attacks you and never despawns.
  * RIGHT CLICK a tamed adult with a Saddle: it is saddled.
  * RIGHT CLICK a saddled one: you ride it. W/A/S/D swims in the direction you look (it
    speeds up to 6.5 blocks/s), SPACE dashes (about 11 blocks, every 2 seconds), SHIFT
    dismounts. While riding you do not lose air (vanilla: Breath of the Nautilus).
  * Out of the water a ridden nautilus still moves, very slowly (0.88 blocks/s).
  * Sound: NautilusEat (eat1-2).

TESTING: key B gives you 1 saddle, 4 pufferfish and 4 raw cod (temporary, remove when you
have a real way to get a saddle).

Rewritten (backups *.before_nautilus_ride): Nautilus.hpp, Nautilus.cpp
Patched   (backups *.before_nautilus_ride): Inventory.hpp/.cpp, TextureAtlas.hpp,
          TextureAtlasLayout.hpp (only if the atlas needs a row), generate_atlas.py,
          DroppedItems.cpp, Fish.cpp, Player.hpp, MobSound.hpp, SoundManager.cpp, main.cpp
Nothing is written unless every edit can be applied.

AFTER running it you MUST regenerate the UI atlas, then rebuild:
    python3 assets/textures/generate_atlas.py
    cmake --build build -j
"""
import importlib.util
import re
import shutil
import sys
import tempfile
from pathlib import Path

SKIP_DIRS = {"savanna_pack", "tests", "tools", ".git", "__pycache__", "node_modules"}
NEW_ITEMS = ('Pufferfish', 'Saddle')


def find_one(name, marker, prefer=None):
    hits = []
    for p in Path(".").rglob(name):
        if set(p.parts[:-1]) & SKIP_DIRS:
            continue
        if any(part.startswith("build") for part in p.parts[:-1]):
            continue
        try:
            if marker in p.read_text(encoding="utf-8", errors="ignore"):
                hits.append(p)
        except OSError:
            pass
    if len(hits) > 1 and prefer:
        preferred = [h for h in hits if prefer in str(h)]
        if preferred:
            hits = preferred
    if len(hits) != 1:
        sys.exit("Expected exactly one %s containing '%s', found %d: %s"
                 % (name, marker, len(hits), [str(h) for h in hits]))
    return hits[0]


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        sys.exit('%s: anchor found %d times (expected 1):\n%s' % (label, text.count(old), old))
    return text.replace(old, new)


# ------------------------------------------------------------ item plumbing

def edit_inventory_h(text):
    start = text.find('enum class CraftItem')
    if start < 0:
        sys.exit('Inventory.hpp: enum class CraftItem not found')
    match = re.search(r'\n    Count = (\d+)\n\};', text[start:])
    if not match:
        sys.exit('Inventory.hpp: "Count = N" of CraftItem not found')
    value = int(match.group(1))
    lines = ''.join('\n    %s = %d,' % (name, value + index)
                    for index, name in enumerate(NEW_ITEMS))
    replacement = lines + '\n    Count = %d\n};' % (value + len(NEW_ITEMS))
    begin = start + match.start()
    end = start + match.end()
    return text[:begin] + replacement + text[end:]


def edit_inventory_cpp(text):
    for anchor in ('    case CraftItem::NautilusShell: return "Nautilus shell";\n',
                   '    case CraftItem::Egg: return "Egg";\n',
                   '    case CraftItem::Potato: return "Potato";\n'):
        if text.count(anchor) == 1:
            return text.replace(
                anchor, anchor + '    case CraftItem::Pufferfish: return "Pufferfish";\n'
                                 '    case CraftItem::Saddle: return "Saddle";\n')
    sys.exit('Inventory.cpp: could not find where the item names are listed')


def edit_atlas_hpp(text):
    start = text.find('enum class UiTextureTile')
    end = text.find('\n};', start) if start >= 0 else -1
    if end < 0:
        sys.exit('TextureAtlas.hpp: end of UiTextureTile not found')
    return text[:end] + '\n    Pufferfish,\n    Saddle,' + text[end:]


def edit_generate_atlas(text):
    start = text.find('UI_TILES = (')
    end = text.find('\n)\n', start) if start >= 0 else -1
    if end < 0:
        sys.exit('generate_atlas.py: end of UI_TILES not found')
    text = (text[:end] + '\n    ("items/pufferfish.png", "Pufferfish"),'
            '\n    ("items/saddle.png", "Saddle"),' + text[end:])
    start = text.find('CENTERED_UI_TILES = {')
    end = text.find('\n}\n', start) if start >= 0 else -1
    if end < 0:
        sys.exit('generate_atlas.py: end of CENTERED_UI_TILES not found')
    return text[:end] + '\n    "items/pufferfish.png", "items/saddle.png",' + text[end:]


def edit_dropped_items(text):
    shell = ('    case CraftItem::NautilusShell:'
             ' return static_cast<int>(UiTextureTile::NautilusShell);\n')
    for anchor in (shell,
                   '    case CraftItem::Egg: return static_cast<int>(UiTextureTile::Egg);\n',
                   '    case CraftItem::Potato: return static_cast<int>(UiTextureTile::Potato);\n'):
        if text.count(anchor) == 1:
            return text.replace(
                anchor, anchor
                + '    case CraftItem::Pufferfish: return static_cast<int>(UiTextureTile::Pufferfish);\n'
                + '    case CraftItem::Saddle: return static_cast<int>(UiTextureTile::Saddle);\n')
    sys.exit('DroppedItems.cpp: could not find the item tile table')


def atlas_needs_rows(generate_text):
    """Returns (tiles, capacity, columns, rows) of the patched generator."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'generate_atlas_check.py'
        path.write_text(generate_text, encoding='utf-8')
        saved = sys.argv
        sys.argv = ['x']
        try:
            spec = importlib.util.spec_from_file_location('generate_atlas_check', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        finally:
            sys.argv = saved
        return (len(module.UI_TILES), module.UI_COLUMNS * module.UI_ROWS,
                module.UI_COLUMNS, module.UI_ROWS)


# ------------------------------------------------------------------- Fish.cpp

FISH_OLD = '        else if (variant == FishModel::Variant::Pufferfish) drop.count = 0;\n'
FISH_NEW = ('        else if (variant == FishModel::Variant::Pufferfish) '
            'drop.craftItem = CraftItem::Pufferfish;\n')

# ------------------------------------------------------------------- Player.hpp

PLAYER_OLD = '    bool headUnderwater() const { return headUnderwaterFlag; }\n'
PLAYER_NEW = ('    // Breath of the Nautilus: no air is lost while riding a nautilus.\n'
              '    bool headUnderwater() const { return headUnderwaterFlag && !riding; }\n'
              '    void setRiding(bool value) { riding = value; }\n'
              '    bool isRiding() const { return riding; }\n')
PLAYER_MEMBER_OLD = '    bool headUnderwaterFlag{false};\n'
PLAYER_MEMBER_NEW = '    bool headUnderwaterFlag{false};\n    bool riding{false};\n'

# ------------------------------------------------------------------- sounds

SOUND_ENUM_OLD = '    NautilusDeathLand,\n'
SOUND_ENUM_NEW = '    NautilusDeathLand,\n    NautilusEat,\n'
SOUND_GAIN_OLD = '    case MobSound::NautilusDeathLand: return 1.0f;\n'
SOUND_GAIN_NEW = SOUND_GAIN_OLD + '    case MobSound::NautilusEat: return 0.8f;\n'
SOUND_SRC_OLD = '        {MobSound::NautilusDeathLand, "entities/nautilus", {"death_land.ogg"}},\n'
SOUND_SRC_NEW = SOUND_SRC_OLD + '        {MobSound::NautilusEat, "entities/nautilus", numberedNames("eat", 2)},\n'

# ------------------------------------------------------------------- Nautilus

NAUTILUS_HPP = r'''#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/nautilus/NautilusModel.hpp"

class Nautilus : public Entity {
public:
    explicit Nautilus(Vec3 feetPosition, bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Nautilus; }

    // main.cpp calls this every frame: true once, on the frame a dashing nautilus
    // touches the player (then main hurts the player and applies the knockback).
    bool attackPlayer(Vec3 playerPosition);
    Vec3 attackDirection() const { return dashDirection; }

    // main.cpp: bubbles to spawn this frame (a burst while dashing, a few while swimming).
    int takeBubbles() {
        const int count = pendingBubbles;
        pendingBubbles = 0;
        return count;
    }
    Vec3 bubbleOrigin() const {
        return Vec3{position.x, position.y + height * 0.5f, position.z};
    }

    // main.cpp, every frame: the player holds a fish (a calm nautilus follows them).
    void setPlayerHoldsFish(bool holds) { playerHoldsFish = holds; }
    // Right click with an item. True if the nautilus took it (the item is used up): a fish
    // heals it; a pufferfish may tame a wild one (1/3).
    bool feed(CraftItem item);
    // Right click with a saddle. True if it was equipped (tamed adults only).
    bool saddle();
    bool isTamed() const { return tamed; }
    bool isSaddled() const { return saddled; }

    // Riding: main.cpp gives the rider's wish every frame: the world direction to swim in
    // (zero = none) and whether SPACE was pressed this frame (dash).
    void setRiderInput(Vec3 wish, bool dash) {
        riderActive = true;
        riderWish = wish;
        riderDash = dash;
    }

private:
    enum class State { Swim, Ready, Dash, Rest };

    State state{State::Swim};
    float stateTimer{0.0f};
    float angerSeconds{0.0f};
    bool hitThisDash{false};
    bool inWater{true};
    float outOfWaterTimer{0.0f};

    bool tamed{false};
    bool saddled{false};
    bool persistent{false};
    bool playerHoldsFish{false};

    bool riderActive{false};
    Vec3 riderWish{0.0f, 0.0f, 0.0f};
    bool riderDash{false};
    float rideSpeed{0.0f};
    float dashCooldown{0.0f};

    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    Vec3 dashDirection{0.0f, 0.0f, 1.0f};
    float directionTimer{0.0f};
    float pulseTimer{0.0f};
    float thrust{0.0f};
    float soundTimer{0.0f};
    float landSoundTimer{0.0f};
    float bubbleAccumulator{0.0f};
    int pendingBubbles{0};
    float bodyPitch{0.0f};
    float finPhase{0.0f};
};
'''

NAUTILUS_CPP = r'''#include "entities/mobs/passive/nautilus/Nautilus.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float MaximumHealth = 15.0f;
constexpr float SwimSpeed = 1.6f;        // blocks per second at the top of a pulse
constexpr float ChaseSpeed = 2.6f;
constexpr float FollowSpeed = 1.8f;      // towards a player holding a fish
constexpr float FollowRange = 10.0f;
constexpr float DashSpeed = 9.0f;
constexpr float AngerSeconds = 12.0f;
constexpr float DashStartRange = 6.0f;   // how close it must be to get ready to dash
constexpr float ReadySeconds = 0.8f;
constexpr float DashSeconds = 0.7f;
constexpr float RestSeconds = 1.6f;
constexpr float HitRange = 1.4f;
constexpr float RideTopSpeed = 6.5f;     // vanilla: up to 6.5 blocks per second
constexpr float RideAcceleration = 2.5f;
constexpr float RiderDashSpeed = 16.0f;  // 0.7 s at 16 = about 11 blocks
constexpr float RiderDashCooldown = 2.0f;
constexpr float RideLandSpeed = 0.88f;   // vanilla: on land it crawls
constexpr float RadToDeg = 57.29577951f;
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool chance(float probability) {
    static std::mt19937 generator{std::random_device{}()};
    return std::bernoulli_distribution(probability)(generator);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int footY = static_cast<int>(std::floor(position.y + 0.08f));
    const int headY = static_cast<int>(std::floor(position.y + height * 0.85f));
    Block foot = Block::Air;
    Block head = Block::Air;
    return world.tryGetBlockAtWorld(x, footY, z, foot)
        && world.tryGetBlockAtWorld(x, headY, z, head)
        && isWaterBlock(foot) && isWaterBlock(head);
}

float lengthOf(Vec3 v) { return std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z); }

Vec3 normalized(Vec3 v) {
    const float length = lengthOf(v);
    if (length < 0.0001f) return Vec3{0.0f, 0.0f, 1.0f};
    return Vec3{v.x / length, v.y / length, v.z / length};
}

}

Nautilus::Nautilus(Vec3 feetPosition, bool baby)
    : Entity(feetPosition, 0.875f, 0.95f, MaximumHealth) {
    if (baby) startAsBaby(1200.0f);   // a baby nautilus grows up in 20 minutes
    yaw = randomRange(-180.0f, 180.0f);
    directionTimer = randomRange(0.5f, 2.0f);
    pulseTimer = randomRange(0.2f, 2.0f);
    soundTimer = randomRange(4.0f, 10.0f);
    landSoundTimer = randomRange(1.0f, 3.0f);
}

void Nautilus::onHurt(bool died) {
    if (died) {
        pendingSounds.push_back(inWater ? MobSound::NautilusDeath : MobSound::NautilusDeathLand);
        if (!isBaby() && chance(0.05f)) {
            // Vanilla: 5% chance of one nautilus shell.
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::NautilusShell});
        }
        if (saddled) {
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Saddle});
        }
        return;
    }
    pendingSounds.push_back(inWater ? MobSound::NautilusHurt : MobSound::NautilusHurtLand);
    persistent = true;   // any interaction makes it stay
    if (!tamed) angerSeconds = AngerSeconds;   // provoked: it chases and dashes at the player
    state = State::Swim;
}

bool Nautilus::feed(CraftItem item) {
    float heal = 0.0f;
    switch (item) {
    case CraftItem::Pufferfish:
    case CraftItem::TropicalFish:
        heal = 2.0f;
        break;
    case CraftItem::RawCod:
    case CraftItem::RawSalmon:
        heal = 4.0f;
        break;
    case CraftItem::CookedCod:
        heal = 10.0f;
        break;
    case CraftItem::CookedSalmon:
        heal = 12.0f;
        break;
    default:
        return false;
    }
    const bool taming = !tamed && item == CraftItem::Pufferfish;
    if (!taming && health >= MaximumHealth) return false;   // nothing to heal
    health = std::min(MaximumHealth, health + heal);
    persistent = true;
    pendingSounds.push_back(MobSound::NautilusEat);
    pendingBubbles += 3;
    if (taming && chance(1.0f / 3.0f)) {
        tamed = true;
        angerSeconds = 0.0f;
        state = State::Swim;
        pendingBubbles += 8;   // a little celebration
    }
    return true;
}

bool Nautilus::saddle() {
    if (!tamed || saddled || isBaby()) return false;
    saddled = true;
    pendingBubbles += 4;
    return true;
}

bool Nautilus::attackPlayer(Vec3 playerPosition) {
    if (dying || tamed || state != State::Dash || hitThisDash) return false;
    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    const float dy = playerPosition.y - (position.y + height * 0.5f);
    if (dx * dx + dz * dz > HitRange * HitRange || std::abs(dy) > 2.5f) return false;
    hitThisDash = true;
    state = State::Rest;
    stateTimer = RestSeconds;
    return true;
}

void Nautilus::update(World& world, Vec3 playerPosition, float deltaTime) {
    const bool ridden = riderActive;   // main.cpp sets this every frame while riding
    riderActive = false;

    const float farX = position.x - playerPosition.x;
    const float farZ = position.z - playerPosition.z;
    if (!tamed && !persistent && farX * farX + farZ * farZ > 80.0f * 80.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);
    dashCooldown = std::max(0.0f, dashCooldown - deltaTime);

    inWater = submergedAt(world, position, height);
    if (!inWater) {
        if (ridden) {
            // Out of the water a ridden nautilus still crawls, slowly.
            const float wishLength = std::sqrt(riderWish.x * riderWish.x
                                               + riderWish.z * riderWish.z);
            if (wishLength > 0.01f) {
                velocity.x = riderWish.x / wishLength * RideLandSpeed;
                velocity.z = riderWish.z / wishLength * RideLandSpeed;
                yaw = std::atan2(riderWish.x, riderWish.z) * RadToDeg;
            } else {
                velocity.x = 0.0f;
                velocity.z = 0.0f;
            }
            state = State::Swim;
            rideSpeed = 0.0f;
            EntityPhysics::step(world, *this, deltaTime);
            return;
        }
        // Out of the water it flops around and cannot breathe for long.
        outOfWaterTimer += deltaTime;
        velocity.x *= 0.9f;
        velocity.z *= 0.9f;
        state = State::Swim;
        thrust = 0.0f;
        landSoundTimer -= deltaTime;
        if (landSoundTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::NautilusAmbientLand);
            landSoundTimer = randomRange(2.0f, 5.0f);
        }
        EntityPhysics::step(world, *this, deltaTime);
        if (outOfWaterTimer > 10.0f && !tamed) dead = true;
        return;
    }
    outOfWaterTimer = 0.0f;

    angerSeconds = std::max(0.0f, angerSeconds - deltaTime);
    stateTimer -= deltaTime;

    const Vec3 toPlayer{playerPosition.x - position.x,
                        playerPosition.y + 0.9f - (position.y + height * 0.5f),
                        playerPosition.z - position.z};
    const float distanceToPlayer = lengthOf(toPlayer);

    Vec3 moveDirection = swimDirection;
    float speed = 0.0f;

    if (ridden) {
        // The rider steers: W/S/A/D swim in the direction they look, SPACE dashes.
        angerSeconds = 0.0f;
        const float wishLength = lengthOf(riderWish);
        if (riderDash && dashCooldown <= 0.0f && state != State::Dash) {
            dashDirection = wishLength > 0.01f ? normalized(riderWish)
                : normalized(Vec3{std::sin(yaw / RadToDeg), 0.0f, std::cos(yaw / RadToDeg)});
            state = State::Dash;
            stateTimer = DashSeconds;
            dashCooldown = RiderDashCooldown;
            hitThisDash = true;   // a ridden dash never hurts the rider
            pendingSounds.push_back(MobSound::NautilusDash);
            pendingBubbles += 8;
        }
        if (state == State::Dash) {
            moveDirection = dashDirection;
            speed = RiderDashSpeed;
            bubbleAccumulator += deltaTime * 30.0f;
            while (bubbleAccumulator >= 1.0f) {
                bubbleAccumulator -= 1.0f;
                ++pendingBubbles;
            }
            if (stateTimer <= 0.0f) {
                state = State::Swim;
                rideSpeed = RideTopSpeed * 0.5f;
            }
        } else {
            state = State::Swim;
            if (wishLength > 0.01f) {
                // It gains speed while it keeps swimming in a straight line.
                rideSpeed = std::min(RideTopSpeed, rideSpeed + RideAcceleration * deltaTime);
                moveDirection = normalized(riderWish);
                swimDirection = moveDirection;
            } else {
                rideSpeed = std::max(0.0f, rideSpeed - 4.0f * deltaTime);
            }
            speed = rideSpeed;
        }
    } else {
        switch (state) {
        case State::Swim: {
            directionTimer -= deltaTime;
            if (angerSeconds > 0.0f) {
                // Provoked: swim towards the player; when close, get ready to dash.
                moveDirection = normalized(toPlayer);
                thrust = std::max(thrust, 0.5f);
                speed = ChaseSpeed * thrust;
                if (distanceToPlayer < DashStartRange) {
                    state = State::Ready;
                    stateTimer = ReadySeconds;
                    pendingSounds.push_back(MobSound::NautilusDashReady);
                    pendingBubbles += 2;
                }
            } else if (playerHoldsFish && distanceToPlayer < FollowRange
                       && distanceToPlayer > 2.0f) {
                // Tempted by a fish: swim up to the player.
                moveDirection = normalized(toPlayer);
                thrust = std::max(thrust, 0.5f);
                speed = FollowSpeed * thrust;
                swimDirection = moveDirection;
                pulseTimer -= deltaTime;
                if (pulseTimer <= 0.0f) {
                    thrust = 1.0f;
                    pulseTimer = randomRange(1.5f, 2.5f);
                    if (chance(0.5f)) pendingSounds.push_back(MobSound::NautilusSwim);
                }
                thrust *= std::pow(0.93f, deltaTime * 20.0f);
            } else {
                if (directionTimer <= 0.0f) {
                    const float angle = randomRange(-Pi, Pi);
                    swimDirection = normalized(Vec3{std::sin(angle),
                                                    randomRange(-0.25f, 0.25f),
                                                    std::cos(angle)});
                    directionTimer = randomRange(3.0f, 7.0f);
                }
                pulseTimer -= deltaTime;
                if (pulseTimer <= 0.0f) {
                    // One gentle pulse of the siphon.
                    thrust = 1.0f;
                    pulseTimer = randomRange(2.0f, 3.5f);
                    if (chance(0.5f)) pendingSounds.push_back(MobSound::NautilusSwim);
                    if (chance(0.45f)) {
                        pendingBubbles += 1 + static_cast<int>(randomRange(0.0f, 2.5f));
                    }
                }
                thrust *= std::pow(0.93f, deltaTime * 20.0f);
                speed = SwimSpeed * thrust;
                moveDirection = swimDirection;
            }
            break;
        }
        case State::Ready:
            // Hold still and face the player.
            moveDirection = normalized(toPlayer);
            speed = 0.0f;
            if (stateTimer <= 0.0f) {
                dashDirection = normalized(toPlayer);
                state = State::Dash;
                stateTimer = DashSeconds;
                hitThisDash = false;
                pendingSounds.push_back(MobSound::NautilusDash);
                pendingBubbles += 8;
            }
            break;
        case State::Dash:
            moveDirection = dashDirection;
            speed = DashSpeed;
            // A stream of bubbles behind it.
            bubbleAccumulator += deltaTime * 30.0f;
            while (bubbleAccumulator >= 1.0f) {
                bubbleAccumulator -= 1.0f;
                ++pendingBubbles;
            }
            if (stateTimer <= 0.0f) {
                state = State::Rest;
                stateTimer = RestSeconds;
            }
            break;
        case State::Rest:
            moveDirection = swimDirection;
            speed = SwimSpeed * 0.3f;
            if (stateTimer <= 0.0f) state = State::Swim;
            break;
        }
    }

    velocity.x = moveDirection.x * speed;
    velocity.y = moveDirection.y * speed;
    velocity.z = moveDirection.z * speed;

    const Vec3 previous = position;
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, velocity.x * dt, width, height);
    EntityPhysics::moveAxis(world, position, 1, velocity.y * dt, width, height);
    EntityPhysics::moveAxis(world, position, 2, velocity.z * dt, width, height);
    if (!submergedAt(world, position, height)) {
        // Do not leave the water: turn back (a ridden one simply stops).
        position = previous;
        if (ridden) {
            rideSpeed = 0.0f;
            if (state == State::Dash) state = State::Swim;
        } else {
            swimDirection = Vec3{-swimDirection.x, -swimDirection.y, -swimDirection.z};
            directionTimer = randomRange(1.0f, 3.0f);
            if (state == State::Dash) {
                state = State::Rest;
                stateTimer = RestSeconds;
            }
        }
    }

    // Face the way it moves and tilt up or down with the vertical part of the move.
    const float horizontal = std::sqrt(moveDirection.x * moveDirection.x
                                       + moveDirection.z * moveDirection.z);
    if (horizontal > 0.05f && (speed > 0.05f || state == State::Ready)) {
        const float targetYaw = std::atan2(moveDirection.x, moveDirection.z) * RadToDeg;
        float difference = targetYaw - yaw;
        while (difference > 180.0f) difference -= 360.0f;
        while (difference < -180.0f) difference += 360.0f;
        const float turnRate = (state == State::Dash || ridden) ? 10.0f : 3.0f;
        yaw += difference * std::min(1.0f, deltaTime * turnRate);
    }
    const float targetPitch = -std::clamp(moveDirection.y, -1.0f, 1.0f) * 30.0f
        * std::clamp(speed / SwimSpeed, 0.0f, 1.0f);
    bodyPitch += (targetPitch - bodyPitch) * std::min(1.0f, deltaTime * 4.0f);
    finPhase += deltaTime * (state == State::Dash ? 22.0f
                             : 4.0f + std::max(thrust, speed / RideTopSpeed) * 4.0f);

    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::NautilusAmbient);
        soundTimer = randomRange(6.0f, 16.0f);
    }
}

void Nautilus::draw(GLuint shaderProgram) const {
    const SkinModel* babyModel = isBaby() ? NautilusModel::getBaby() : nullptr;
    const SkinModel* model = babyModel != nullptr ? babyModel : NautilusModel::get();
    if (model == nullptr) return;

    // Minecraft's swimming animation: once per cycle the mouth opens (upper +30 degrees,
    // lower -30) and closes again.
    float cycle = finPhase / 6.2831853f;
    cycle -= std::floor(cycle);
    const float open = cycle < 0.5f ? cycle / 0.5f
        : (cycle < 0.75f ? 1.0f - (cycle - 0.5f) / 0.25f : 0.0f);
    std::array<float, NautilusModel::PartCount> angles{};
    angles[NautilusModel::UpperMouth] = 30.0f * open;
    angles[NautilusModel::LowerMouth] = -30.0f * open;

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    // The baby model is already half the adult's size: 1x at birth, 2x when grown.
    const float scale = babyModel != nullptr ? modelScale() * 2.0f : modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                nullptr, nullptr, bodyPitch, Vec3{0.0f, 0.45f * scale, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
'''

# ------------------------------------------------------------------- main.cpp

STATE_OLD = '    float squidSpawnTimer = 14.0f;\n'
STATE_NEW = (STATE_OLD
             + '    Nautilus* riddenNautilus = nullptr;   // NAUTILUS_RIDE\n'
             + '    bool nautilusDashKeyWasDown = false;\n')

UPDATE_OLD = ('            player.update(window, world, camera, deltaTime);\n'
              '            playerUpdated = true;\n')
UPDATE_NEW = ('            // NAUTILUS_RIDE: the nautilus carries the rider, so the player does not walk.\n'
              '            if (riddenNautilus == nullptr) {\n'
              '                player.update(window, world, camera, deltaTime);\n'
              '            }\n'
              '            playerUpdated = true;\n')

BUCKET_OLD = '// BUCKET: scoop water with an empty bucket, pour it with a full one.\n'
INTERACT_NEW = r'''        // NAUTILUS: a fish heals it (a pufferfish may tame it), a saddle equips a tamed one,
        // and a saddled one can be ridden. The click is used up like the shears on a sheep.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen
            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr
            && meleeTarget->mobType() == MobType::Nautilus && riddenNautilus == nullptr) {
            Nautilus* nautilus = static_cast<Nautilus*>(meleeTarget);
            const std::size_t nautilusSlot =
                Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& nautilusHand = inventory.slot(nautilusSlot);
            if (nautilusHand.isCraftItem() && nautilusHand.count > 0
                && nautilus->feed(nautilusHand.craftItem)) {
                inventory.remove(nautilusSlot, 1);
                shearedSheep = true;
            } else if (nautilusHand.isCraftItem() && nautilusHand.count > 0
                       && nautilusHand.craftItem == CraftItem::Saddle && nautilus->saddle()) {
                inventory.remove(nautilusSlot, 1);
                shearedSheep = true;
            } else if (nautilus->isTamed() && nautilus->isSaddled() && !nautilus->isBaby()) {
                riddenNautilus = nautilus;
                player.setRiding(true);
                shearedSheep = true;
            }
        }
'''

ENTITY_UPDATE_OLD = '        entityManager.update(world, player.position(), deltaTime);\n'
ENTITY_UPDATE_NEW = r'''        // NAUTILUS: a calm nautilus follows a player holding a fish; the rider steers.
        {
            const CraftItem heldCraft = inventory.selectedStack().craftItem;
            const bool holdsFish = !inventoryOpen && !craftingOpen
                && (heldCraft == CraftItem::RawCod || heldCraft == CraftItem::RawSalmon
                    || heldCraft == CraftItem::TropicalFish || heldCraft == CraftItem::CookedCod
                    || heldCraft == CraftItem::CookedSalmon || heldCraft == CraftItem::Pufferfish);
            bool riderStillThere = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::Nautilus) continue;
                Nautilus* nautilus = static_cast<Nautilus*>(entity.get());
                nautilus->setPlayerHoldsFish(holdsFish);
                if (nautilus == riddenNautilus && !entity->dying && !entity->dead) {
                    riderStillThere = true;
                }
            }
            if (riddenNautilus != nullptr) {
                const bool dismountKey = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
                if (!riderStillThere || dismountKey) {
                    if (riderStillThere) {
                        const Vec3 p = riddenNautilus->position;
                        player.teleport({p.x, p.y + riddenNautilus->height + 0.2f, p.z});
                    }
                    player.setRiding(false);
                    riddenNautilus = nullptr;
                } else {
                    const Vec3 f = camera.forward();
                    const float yawRadians = camera.yaw * 0.01745329251994329577f;
                    const Vec3 rideRight{-std::sin(yawRadians), 0.0f, std::cos(yawRadians)};
                    float forwardInput = 0.0f;
                    float rightInput = 0.0f;
                    if (glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS) forwardInput += 1.0f;
                    if (glfwGetKey(window, GLFW_KEY_S) == GLFW_PRESS) forwardInput -= 1.0f;
                    if (glfwGetKey(window, GLFW_KEY_D) == GLFW_PRESS) rightInput += 1.0f;
                    if (glfwGetKey(window, GLFW_KEY_A) == GLFW_PRESS) rightInput -= 1.0f;
                    const Vec3 wish{f.x * forwardInput + rideRight.x * rightInput,
                                    f.y * forwardInput,
                                    f.z * forwardInput + rideRight.z * rightInput};
                    const bool dashKeyDown = glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS;
                    riddenNautilus->setRiderInput(wish, dashKeyDown && !nautilusDashKeyWasDown);
                    nautilusDashKeyWasDown = dashKeyDown;
                }
            }
        }
''' + ENTITY_UPDATE_OLD + r'''        if (riddenNautilus != nullptr) {
            // The rider sits on top of the nautilus.
            const Vec3 ridePosition = riddenNautilus->position;
            player.teleport({ridePosition.x, ridePosition.y + 0.95f, ridePosition.z});
            player.syncCamera(camera);
        }
'''

DEBUG_OLD = '        spawnDrownedKeyWasDown = spawnDrownedKeyDown;\n'
DEBUG_NEW = DEBUG_OLD + r'''        // TEST (remove later): B gives a saddle, pufferfish and raw cod for the nautilus.
        static bool giveFishKeyWasDown = false;
        const bool giveFishKeyDown = glfwGetKey(window, GLFW_KEY_B) == GLFW_PRESS;
        if (giveFishKeyDown && !giveFishKeyWasDown && !inventoryOpen && !craftingOpen) {
            inventory.add(CraftItem::Saddle, 1);
            inventory.add(CraftItem::Pufferfish, 4);
            inventory.add(CraftItem::RawCod, 4);
        }
        giveFishKeyWasDown = giveFishKeyDown;
'''


def main():
    nautilus = [p for p in Path('.').rglob('entities/mobs/passive/nautilus/Nautilus.cpp')
                if not (set(p.parts) & SKIP_DIRS)]
    if len(nautilus) > 1:
        preferred = [p for p in nautilus if p.parts[0] == 'src']
        if len(preferred) == 1:
            nautilus = preferred
    if len(nautilus) != 1:
        sys.exit('Nautilus.cpp not found (or several copies) - run apply_nautilus.py first')
    folder = nautilus[0].parent
    if 'ShellUpper' not in (folder / 'NautilusModel.hpp').read_text(encoding='utf-8'):
        sys.exit('Run apply_nautilus_exact.py first (the real model); nothing changed.')

    paths = {
        'inventory_h': find_one('Inventory.hpp', 'enum class CraftItem'),
        'inventory_cpp': find_one('Inventory.cpp', 'craftItemDisplayName'),
        'atlas_hpp': find_one('TextureAtlas.hpp', 'enum class UiTextureTile'),
        'layout_h': find_one('TextureAtlasLayout.hpp', 'UiRows'),
        'generate': find_one('generate_atlas.py', 'CENTERED_UI_TILES', prefer='textures'),
        'dropped': find_one('DroppedItems.cpp', 'craftItemTile'),
        'fish': find_one('Fish.cpp', 'FISH_ITEMS'),
        'player_h': find_one('Player.hpp', 'headUnderwaterFlag'),
        'sound_h': find_one('MobSound.hpp', 'NautilusDeathLand'),
        'sound_cpp': find_one('SoundManager.cpp', 'NautilusDeathLand'),
        'main': find_one('main.cpp', 'Nautilus>('),
        'nautilus_hpp': folder / 'Nautilus.hpp',
        'nautilus_cpp': folder / 'Nautilus.cpp',
    }
    texts = {key: path.read_text(encoding='utf-8') for key, path in paths.items()}
    if 'NautilusShell' not in texts['inventory_h']:
        sys.exit('Run apply_nautilus_shell.py first; nothing changed.')
    if 'Pufferfish' in texts['inventory_h'] or 'riddenNautilus' in texts['main']:
        sys.exit('The nautilus riding update was already applied; nothing changed.')

    texts['inventory_h'] = edit_inventory_h(texts['inventory_h'])
    texts['inventory_cpp'] = edit_inventory_cpp(texts['inventory_cpp'])
    texts['atlas_hpp'] = edit_atlas_hpp(texts['atlas_hpp'])
    texts['generate'] = edit_generate_atlas(texts['generate'])
    texts['dropped'] = edit_dropped_items(texts['dropped'])
    texts['fish'] = replace_once(texts['fish'], FISH_OLD, FISH_NEW, 'Fish.cpp')
    texts['player_h'] = replace_once(texts['player_h'], PLAYER_OLD, PLAYER_NEW, 'Player.hpp')
    texts['player_h'] = replace_once(texts['player_h'], PLAYER_MEMBER_OLD, PLAYER_MEMBER_NEW,
                                     'Player.hpp')
    texts['sound_h'] = replace_once(texts['sound_h'], SOUND_ENUM_OLD, SOUND_ENUM_NEW,
                                    'MobSound.hpp')
    texts['sound_cpp'] = replace_once(texts['sound_cpp'], SOUND_GAIN_OLD, SOUND_GAIN_NEW,
                                      'SoundManager.cpp')
    texts['sound_cpp'] = replace_once(texts['sound_cpp'], SOUND_SRC_OLD, SOUND_SRC_NEW,
                                      'SoundManager.cpp')
    texts['main'] = replace_once(texts['main'], STATE_OLD, STATE_NEW, 'main.cpp')
    texts['main'] = replace_once(texts['main'], UPDATE_OLD, UPDATE_NEW, 'main.cpp')
    texts['main'] = replace_once(texts['main'], '        ' + BUCKET_OLD,
                                 INTERACT_NEW + '        ' + BUCKET_OLD, 'main.cpp') \
        if texts['main'].count('        ' + BUCKET_OLD) == 1 else \
        replace_once(texts['main'], BUCKET_OLD, INTERACT_NEW + BUCKET_OLD, 'main.cpp')
    texts['main'] = replace_once(texts['main'], ENTITY_UPDATE_OLD, ENTITY_UPDATE_NEW, 'main.cpp')
    texts['main'] = replace_once(texts['main'], DEBUG_OLD, DEBUG_NEW, 'main.cpp')
    texts['nautilus_hpp'] = NAUTILUS_HPP
    texts['nautilus_cpp'] = NAUTILUS_CPP

    # The UI atlas must have room for the two new icons.
    tiles, capacity, columns, rows = atlas_needs_rows(texts['generate'])
    if tiles > capacity:
        new_rows = -(-tiles // columns)
        texts['generate'] = replace_once(texts['generate'], 'UI_ROWS = %d\n' % rows,
                                         'UI_ROWS = %d\n' % new_rows, 'generate_atlas.py')
        texts['layout_h'] = replace_once(texts['layout_h'], 'constexpr int UiRows = %d;\n' % rows,
                                         'constexpr int UiRows = %d;\n' % new_rows,
                                         'TextureAtlasLayout.hpp')
        print('The UI atlas was full: rows %d -> %d' % (rows, new_rows))

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_nautilus_ride')
    for key, path in paths.items():
        path.write_text(texts[key], encoding='utf-8')

    print('Patched:', *paths.values())
    print()
    print('Now regenerate the UI atlas and rebuild:')
    print('    python3 %s' % paths['generate'])
    print('    cmake --build build -j')
    print('Test: press B (saddle, pufferfish, cod), hold a pufferfish near a nautilus, right')
    print('click it until it is tamed, right click with the saddle, right click to ride.')


if __name__ == '__main__':
    main()
