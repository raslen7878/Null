#!/usr/bin/env python3
"""REDSTONE_ENDERMAN_PARTICLES: purple portal particles for the enderman.

Run from the project root:   python3 apply_enderman_particles.py [--dry-run]
Needs apply_enderman.py applied first (apply_enderman_blocks.py is optional).
  AmbientParticles.hpp : new kind Portal, sprites glitter_0..7 (102..109; SpriteCount 110),
                         spawnEndermanPortal(feet, count) - purple, tinted, around the body
  Enderman.hpp/.cpp    : takeTeleport(from, to) - true once after every teleport
  main.cpp             : every frame a few particles around each enderman; a burst at the
                         place it left and the place it arrived
Needs assets/textures/particle/glitter_0..7.png (you have them).
Backups: *.before_enderman_particles. Writes nothing unless every anchor is found.
"""
import sys
from pathlib import Path

MARK = "REDSTONE_ENDERMAN_PARTICLES"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name):
    hits = [h for h in Path(".").rglob(name) if ".before" not in h.name and "build" not in h.parts]
    return hits[0] if len(hits) == 1 else None


D = Path("src/entities/mobs/hostile/enderman")
amb_p = find("AmbientParticles.hpp")
hpp_p, cpp_p, main_p = D / "Enderman.hpp", D / "Enderman.cpp", Path("src/main.cpp")
if not amb_p:
    die("AmbientParticles.hpp not found. Run from the project root.")
for p in (hpp_p, cpp_p, main_p):
    if not p.is_file():
        die(f"{p} not found (apply_enderman.py first).")
texts = {p: p.read_text(encoding="utf-8") for p in (amb_p, hpp_p, cpp_p, main_p)}
if MARK in texts[amb_p] or MARK in texts[main_p]:
    print(f"{MARK}: already applied.")
    sys.exit(0)


def rep(p, old, new, label):
    if texts[p].count(old) != 1:
        die(f"anchor not found exactly once in {p.name}: {label}")
    texts[p] = texts[p].replace(old, new, 1)


# ---- AmbientParticles.hpp ---------------------------------------------------------------
rep(amb_p, "    Sweep = 20   // SWEEP_FX: sword sweep arc\n};",
    "    Sweep = 20,   // SWEEP_FX: sword sweep arc\n    Portal = 21   // REDSTONE_ENDERMAN_PARTICLES: purple glitter\n};", "enum")
rep(amb_p, '"sweep_4.png", "sweep_5.png", "sweep_6.png", "sweep_7.png"\n        };',
    '"sweep_4.png", "sweep_5.png", "sweep_6.png", "sweep_7.png",\n'
    '            // REDSTONE_ENDERMAN_PARTICLES: glitter_0..7\n'
    '            "glitter_0.png", "glitter_1.png", "glitter_2.png", "glitter_3.png",\n'
    '            "glitter_4.png", "glitter_5.png", "glitter_6.png", "glitter_7.png"\n        };', "names")
rep(amb_p, "    static constexpr int SpriteCount = 102;  // SWEEP_FX: 94 + 8 sweep\n",
    "    static constexpr int SpriteCount = 110;  // 102 + 8 glitter (REDSTONE_ENDERMAN_PARTICLES)\n", "SpriteCount")
rep(amb_p, "    static constexpr int SweepSprite = 94;      // SWEEP_FX\n",
    "    static constexpr int SweepSprite = 94;      // SWEEP_FX\n    static constexpr int PortalSprite = 102;    // REDSTONE_ENDERMAN_PARTICLES\n", "PortalSprite")
rep(amb_p, "    // isWater / isSolid take integer block coordinates.\n",
    '''    // REDSTONE_ENDERMAN_PARTICLES: purple glitter around a 0.6 x 2.9 body (feet position).
    void spawnEndermanPortal(Vec3 feet, int count = 2) {
        for (int i = 0; i < count; ++i) {
            const float brightness = 0.6f + random01() * 0.4f;
            spawn(AmbientParticleKind::Portal,
                  Vec3{feet.x + (random01() - 0.5f) * 0.9f, feet.y + random01() * 2.9f,
                       feet.z + (random01() - 0.5f) * 0.9f},
                  Vec3{(random01() - 0.5f) * 0.8f, (random01() - 0.5f) * 0.8f,
                       (random01() - 0.5f) * 0.8f},
                  brightness * 0.9f, brightness * 0.3f, brightness,
                  0.16f + random01() * 0.14f, 0.5f + random01() * 0.7f);
        }
    }

    // isWater / isSolid take integer block coordinates.
''', "spawn helper")
rep(amb_p, "            case AmbientParticleKind::Sweep:   // SWEEP_FX: stays where it appeared\n                break;\n",
    "            case AmbientParticleKind::Sweep:   // SWEEP_FX: stays where it appeared\n                break;\n"
    "            case AmbientParticleKind::Portal:   // REDSTONE_ENDERMAN_PARTICLES: drifts and slows\n"
    "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 1.2f * dt));\n"
    "                break;\n", "update switch")
rep(amb_p, "                sprite = SweepSprite + std::min(7, static_cast<int>(t * 8.0f));\n                break;\n",
    "                sprite = SweepSprite + std::min(7, static_cast<int>(t * 8.0f));\n                break;\n"
    "            case AmbientParticleKind::Portal:   // REDSTONE_ENDERMAN_PARTICLES\n"
    "                alpha = 1.0f - smooth(0.6f, 1.0f, t);\n"
    "                sprite = PortalSprite + std::min(7, static_cast<int>(t * 8.0f));\n"
    "                break;\n", "draw switch")
rep(amb_p, "                               || particle.kind == AmbientParticleKind::Sweep)) continue;   // SWEEP_FX",
    "                               || particle.kind == AmbientParticleKind::Portal   // REDSTONE_ENDERMAN_PARTICLES\n"
    "                               || particle.kind == AmbientParticleKind::Sweep)) continue;   // SWEEP_FX", "skip list")
rep(amb_p, "                                 || particle.kind == AmbientParticleKind::Sweep;   // SWEEP_FX\n",
    "                                 || particle.kind == AmbientParticleKind::Portal   // REDSTONE_ENDERMAN_PARTICLES\n"
    "                                 || particle.kind == AmbientParticleKind::Sweep;   // SWEEP_FX\n", "tint list")

# ---- Enderman ---------------------------------------------------------------------------
rep(hpp_p, "    bool teleportRandom();",
    "    // REDSTONE_ENDERMAN_PARTICLES: true once after each teleport (main spawns the particles).\n"
    "    bool takeTeleport(Vec3& from, Vec3& to) {\n"
    "        if (!teleported) return false;\n"
    "        teleported = false;\n        from = lastTeleportFrom;\n        to = position;\n        return true;\n    }\n\n"
    "    bool teleportRandom();", "hpp public")
rep(hpp_p, "    bool wantTeleport{false};\n",
    "    bool wantTeleport{false};\n    bool teleported{false};   // REDSTONE_ENDERMAN_PARTICLES\n"
    "    Vec3 lastTeleportFrom{0.0f, 0.0f, 0.0f};\n", "hpp members")
rep(cpp_p, "    position = {static_cast<float>(x) + 0.5f, static_cast<float>(feet), static_cast<float>(z) + 0.5f};\n",
    "    lastTeleportFrom = position;   // REDSTONE_ENDERMAN_PARTICLES\n    teleported = true;\n"
    "    position = {static_cast<float>(x) + 0.5f, static_cast<float>(feet), static_cast<float>(z) + 0.5f};\n",
    "teleportTo")

# ---- main.cpp ---------------------------------------------------------------------------
rep(main_p, "        Enderman::setViewer(camera.position, camera.forward());   // REDSTONE_ENDERMAN\n",
    "        Enderman::setViewer(camera.position, camera.forward());   // REDSTONE_ENDERMAN\n"
    "        for (const auto& entity : entityManager.entities()) {   // REDSTONE_ENDERMAN_PARTICLES\n"
    "            if (entity->mobType() != MobType::Enderman) continue;\n"
    "            Enderman* enderman = static_cast<Enderman*>(entity.get());\n"
    "            if (ambientParticles.particleCount() < 380) {\n"
    "                const float chance = deltaTime * 40.0f;   // about 40 per second per enderman\n"
    "                int count = static_cast<int>(chance);\n"
    "                if (ambientParticles.random01() < chance - static_cast<float>(count)) ++count;\n"
    "                ambientParticles.spawnEndermanPortal(enderman->position, count);\n"
    "            }\n"
    "            Vec3 from{};\n            Vec3 to{};\n"
    "            if (enderman->takeTeleport(from, to)) {\n"
    "                ambientParticles.spawnEndermanPortal(from, 32);\n"
    "                ambientParticles.spawnEndermanPortal(to, 32);\n"
    "            }\n"
    "        }\n", "main")

if DRY:
    print(f"{MARK}: would patch {amb_p}, {hpp_p}, {cpp_p}, {main_p}.")
    sys.exit(0)
for p, t in texts.items():
    bk = p.with_name(p.name + ".before_enderman_particles")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. Now run cbuild.")
