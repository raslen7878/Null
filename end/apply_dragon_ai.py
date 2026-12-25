#!/usr/bin/env python3
"""Applies the Ender Dragon phase-based AI. Run from the project root (where EndGame.cpp is)."""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(".")
DRAGON_DIR = ROOT / "entities" / "ender_dragon"
HPP = DRAGON_DIR / "EnderDragon.hpp"
CPP = DRAGON_DIR / "EnderDragon.cpp"
GAME = ROOT / "EndGame.cpp"
PHASE_HPP = DRAGON_DIR / "EnderDragonPhase.hpp"
MARK = "DragonPhase"

PHASE_HEADER = r'''#pragma once

#include <cstdint>

namespace end_dim {

// Behaviour states of the Ender Dragon (state machine lives in EnderDragon.cpp).
enum class DragonPhase : std::uint8_t {
    Holding,          // circles above the island
    Strafe,           // circles the player and spits fireballs
    Charge,           // dives straight at the player
    LandingApproach,  // heads for the exit portal
    Sitting,          // perched on the portal, fires fireballs at close range
    TakeOff,          // climbs back up
    Dying
};

}
'''

NEW_FLIGHT = r'''void EnderDragon::setPhase(DragonPhase next) {
    phase = next;
    phaseTimer = 0.0f;
    if (next == DragonPhase::Sitting) {
        velocity = {};
        flightSpeed = 0.0f;
        position = arena;
    } else if (next == DragonPhase::TakeOff) {
        velocity = {0.0f, 4.0f, 0.0f};
        flightSpeed = 4.0f;
    } else if (next == DragonPhase::Dying) {
        pendingSounds.push_back(EntitySound::DragonDeath);
    }
}

void EnderDragon::onHurt(bool died) {
    if (died) {
        setPhase(DragonPhase::Dying);
    } else {
        pendingSounds.push_back(EntitySound::DragonHit);
        // Getting hurt while perched makes the dragon flee upwards.
        if (phase == DragonPhase::Sitting) setPhase(DragonPhase::TakeOff);
    }
}

void EnderDragon::steer(Vec3 target, float speed, float turnRate, float dt) {
    const Vec3 desired = normalized({target.x - position.x, target.y - position.y,
                                     target.z - position.z});
    Vec3 current = flightSpeed > 0.05f ? normalized(velocity) : Vec3{};
    if (length(current) < 0.001f) {
        const float rad = yaw * DragonPi / 180.0f;
        current = {std::sin(rad), 0.0f, std::cos(rad)};
    }
    const float t = std::clamp(turnRate * dt, 0.0f, 1.0f);
    Vec3 dir = normalized({current.x + (desired.x - current.x) * t,
                           current.y + (desired.y - current.y) * t,
                           current.z + (desired.z - current.z) * t});
    if (length(dir) < 0.001f) dir = desired;

    flightSpeed = approach(flightSpeed, speed, 12.0f * dt);
    velocity = {dir.x * flightSpeed, dir.y * flightSpeed, dir.z * flightSpeed};
    position.x += velocity.x * dt;
    position.y += velocity.y * dt;
    position.z += velocity.z * dt;
    if (length(dir) > 0.001f) yaw = std::atan2(dir.x, dir.z) * 180.0f / DragonPi;
}

void EnderDragon::updateFlight(Vec3 playerPosition, float deltaTime) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);
    phaseTimer += dt;
    fireballCooldown -= dt;

    // End crystals slowly heal the dragon.
    if (phase != DragonPhase::Dying && crystalsAlive > 0 && health < maxHealth) {
        healTimer += dt;
        if (healTimer >= 0.5f) {
            healTimer = 0.0f;
            health = std::min(maxHealth, health + 1.0f);
        }
    }

    const Vec3 aim{playerPosition.x, playerPosition.y + 1.0f, playerPosition.z};
    const Vec3 toPlayer{aim.x - position.x, aim.y - position.y, aim.z - position.z};
    const float distance = length(toPlayer);
    const float horizontal = std::sqrt(toPlayer.x * toPlayer.x + toPlayer.z * toPlayer.z);
    const Vec3 heading = flightSpeed > 0.05f ? normalized(velocity) : Vec3{};
    const Vec3 toPlayerDir = normalized(toPlayer);
    const bool facingPlayer = heading.x * toPlayerDir.x + heading.y * toPlayerDir.y
                              + heading.z * toPlayerDir.z > 0.4f;

    const auto fire = [&](float cooldown) {
        const Vec3 origin{position.x, position.y + 2.0f, position.z};
        const Vec3 dir = normalized({aim.x - origin.x, aim.y - origin.y, aim.z - origin.z});
        pendingFireballs.push_back({origin, {dir.x * 13.0f, dir.y * 13.0f, dir.z * 13.0f},
                                    5.0f});
        fireballCooldown = cooldown;
    };

    Vec3 target = position;
    float speed = 0.0f;
    float turn = 1.5f;
    bool fly = true;
    animSpeed = 1.0f;

    switch (phase) {
    case DragonPhase::Holding: {
        orbitAngle += 0.25f * dt;
        constexpr float Radius = 38.0f;
        target = {arena.x + Radius * std::cos(orbitAngle),
                  arena.y + 28.0f + 6.0f * std::sin(orbitAngle * 2.0f),
                  arena.z + Radius * std::sin(orbitAngle)};
        speed = 14.0f;
        turn = 1.4f;
        if (phaseTimer > 8.0f && horizontal < 120.0f) {
            ++holdCount;
            setPhase(holdCount % 3 == 0 ? DragonPhase::LandingApproach
                                        : DragonPhase::Strafe);
        }
        break;
    }
    case DragonPhase::Strafe: {
        const float a = phaseTimer * 0.8f;
        target = {aim.x + 14.0f * std::cos(a), aim.y + 8.0f, aim.z + 14.0f * std::sin(a)};
        speed = 15.0f;
        turn = 1.8f;
        if (fireballCooldown <= 0.0f && facingPlayer && distance > 6.0f && distance < 45.0f) {
            fire(1.4f);
        }
        if (phaseTimer > 7.0f) {
            ++strafeCount;
            setPhase(strafeCount % 2 == 1 ? DragonPhase::Charge : DragonPhase::Holding);
        }
        break;
    }
    case DragonPhase::Charge: {
        target = aim;
        speed = 22.0f;
        turn = 2.2f;
        if (distance < 3.5f) {
            diveHitPending = true;
            setPhase(DragonPhase::Holding);
        } else if (phaseTimer > 5.0f) {
            setPhase(DragonPhase::Holding);
        }
        break;
    }
    case DragonPhase::LandingApproach: {
        target = {arena.x, arena.y + 2.0f, arena.z};
        const float dx = arena.x - position.x;
        const float dz = arena.z - position.z;
        const float distToPortal = std::sqrt(dx * dx + dz * dz);
        speed = std::clamp(distToPortal * 0.8f, 4.0f, 12.0f);
        turn = distToPortal < 20.0f ? 3.0f : 1.6f;
        if (distToPortal < 3.0f && position.y < arena.y + 4.0f) {
            setPhase(DragonPhase::Sitting);
            fly = false;
        } else if (phaseTimer > 20.0f) {
            setPhase(DragonPhase::TakeOff);
        }
        break;
    }
    case DragonPhase::Sitting: {
        fly = false;
        animSpeed = 0.35f;
        if (horizontal > 0.001f) yaw = std::atan2(toPlayer.x, toPlayer.z) * 180.0f / DragonPi;
        if (fireballCooldown <= 0.0f && distance < 30.0f) fire(1.2f);
        if (phaseTimer > 10.0f) setPhase(DragonPhase::TakeOff);
        break;
    }
    case DragonPhase::TakeOff: {
        target = {arena.x, arena.y + 40.0f, arena.z};
        speed = 14.0f;
        turn = 1.2f;
        if (position.y > arena.y + 22.0f) setPhase(DragonPhase::Holding);
        break;
    }
    case DragonPhase::Dying: {
        fly = false;
        animSpeed = 0.5f;
        break;
    }
    }

    if (fly) {
        steer(target, speed, turn, dt);
        position.y = std::clamp(position.y, 8.0f,
                                static_cast<float>(Chunk::Height) - height - 2.0f);
    }
    previewTime += dt * animSpeed;
}

'''


def backup(path: Path) -> None:
    bak = path.with_suffix(path.suffix + ".bak")
    if not bak.exists():
        shutil.copy2(path, bak)


def die(msg: str) -> None:
    print(f"[خطأ] {msg}")
    sys.exit(1)


def patch_hpp() -> None:
    text = HPP.read_text(encoding="utf-8")
    if MARK in text:
        print("[=] EnderDragon.hpp مطبّق من قبل")
        return
    backup(HPP)
    text = text.replace('#include "entities/render/EndSkinModel.hpp"',
                        '#include "entities/ender_dragon/EnderDragonPhase.hpp"\n'
                        '#include "entities/render/EndSkinModel.hpp"', 1)
    text = text.replace("    bool consumeDiveHit();\n",
                        "    bool consumeDiveHit();\n"
                        "    void onHurt(bool died) override;\n"
                        "    void setPhase(DragonPhase next);\n"
                        "    DragonPhase currentPhase() const { return phase; }\n"
                        "    // Top of the exit portal (feet position when the dragon lands).\n"
                        "    void setArena(Vec3 portalTop) { arena = portalTop; }\n"
                        "    void setCrystalsAlive(int count) { crystalsAlive = count; }\n", 1)
    new_private = '''private:
    void steer(Vec3 target, float speed, float turnRate, float dt);

    DragonRig rig;
    SkinModel model;
    float previewTime{0.0f};
    float fireballCooldown{1.5f};
    bool diveHitPending{false};
    std::vector<DragonFireball> pendingFireballs;

    DragonPhase phase{DragonPhase::Holding};
    float phaseTimer{0.0f};
    float orbitAngle{0.0f};
    float flightSpeed{0.0f};
    float animSpeed{1.0f};
    int strafeCount{0};
    int holdCount{0};
    int crystalsAlive{10};
    float healTimer{0.0f};
    float maxHealth{200.0f};
    Vec3 arena{0.0f, 65.0f, 0.0f};
};'''
    text, n = re.subn(r"private:\n    DragonRig rig;.*?\n};", lambda m: new_private,
                      text, count=1, flags=re.DOTALL)
    if n == 0:
        die("ما لقيتش private section في EnderDragon.hpp")
    HPP.write_text(text, encoding="utf-8")
    print("[+] EnderDragon.hpp تبدّل")


def patch_cpp() -> None:
    text = CPP.read_text(encoding="utf-8")
    if MARK in text:
        print("[=] EnderDragon.cpp مطبّق من قبل")
        return
    start = text.find("void EnderDragon::updateFlight")
    end = text.find("std::vector<DragonFireball> EnderDragon::takeFireballs()")
    if start < 0 or end < 0 or end < start:
        die("ما لقيتش updateFlight / takeFireballs في EnderDragon.cpp")
    backup(CPP)
    text = text[:start] + NEW_FLIGHT + text[end:]
    CPP.write_text(text, encoding="utf-8")
    print("[+] EnderDragon.cpp تبدّل")


def patch_game() -> None:
    if not GAME.exists():
        print("[!] EndGame.cpp ما لقيتوش، تخطّيت")
        return
    text = GAME.read_text(encoding="utf-8")
    if "setCrystalsAlive" in text:
        print("[=] EndGame.cpp مطبّق من قبل")
        return
    backup(GAME)
    spawn_anchor = "            if (!showcaseDragon->modelIsValid()) {"
    update_anchor = "            showcaseDragon->updateFlight(feet, deltaTime);"
    if spawn_anchor not in text or update_anchor not in text:
        print("[!] ما لقيتش المواضع في EndGame.cpp، زيد الأسطر يدوياً (شوف README تحت)")
        return
    text = text.replace(
        spawn_anchor,
        "            showcaseDragon->setArena({0.0f, static_cast<float>(\n"
        "                ed::World::surfaceHeightAt(0, 0, Seed)) + 1.0f, 0.0f});\n"
        + spawn_anchor, 1)
    text = text.replace(
        update_anchor,
        "            int aliveCrystals = 0;\n"
        "            for (const Crystal& c : crystals) if (c.alive) ++aliveCrystals;\n"
        "            showcaseDragon->setCrystalsAlive(aliveCrystals);\n"
        + update_anchor, 1)
    GAME.write_text(text, encoding="utf-8")
    print("[+] EndGame.cpp تبدّل")


def main() -> None:
    if not HPP.exists() or not CPP.exists():
        die("لانسي السكربت من root المشروع (اللي فيه entities/ و EndGame.cpp)")
    DRAGON_DIR.mkdir(parents=True, exist_ok=True)
    if not PHASE_HPP.exists():
        PHASE_HPP.write_text(PHASE_HEADER, encoding="utf-8")
        print(f"[+] أنشأت {PHASE_HPP}")
    patch_hpp()
    patch_cpp()
    patch_game()
    print("\nتمّ. أعد البناء: cmake --build build")


if __name__ == "__main__":
    main()
