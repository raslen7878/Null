#!/usr/bin/env python3
"""
apply_entity_splash.py - arrows and mobs splash when they cross the water surface.

Run it from the project root (the folder that contains src/):
    python3 apply_entity_splash.py             # apply
    python3 apply_entity_splash.py --dry-run   # only check that the change matches
    python3 apply_entity_splash.py --undo      # restore the .splash.bak file

What it changes
  src/main.cpp   one block in the AMBIENT_PARTICLES section, next to the player's own splash.
                 It reuses AmbientParticleKind::Droplet / Bubble: no new class, no new texture.

Rules (all numbers are in the block, easy to tune)
  - a splash needs a change of "in water" AND a speed above 2 blocks/s
  - arrows (fast) give a big splash, slow mobs give none
  - 0.5 s cooldown per entity, only entities within 48 blocks of the camera
  - an entity seen for the first time never splashes (no splash on spawn)

Nothing is written unless the change matches. A .splash.bak copy is made the first time.
"""
import re
import sys
from pathlib import Path

MARK = "ENTITY_SPLASH"


class PatchError(Exception):
    pass


def regex_once(text, pattern, what):
    found = list(re.finditer(pattern, text, flags=re.M))
    if len(found) != 1:
        raise PatchError(f"{what}: expected exactly 1 match, found {len(found)}")
    return found[0]


BLOCK = '''{i}// ENTITY_SPLASH: arrows and mobs splash when they cross the water surface fast enough.
{i}{{
{i}    struct SplashState {{
{i}        bool inWater;
{i}        Vec3 position;
{i}        float cooldown;
{i}        unsigned long long seen;
{i}    }};
{i}    static std::unordered_map<const Entity*, SplashState> splashStates;
{i}    static unsigned long long splashFrame = 0;
{i}    ++splashFrame;
{i}    for (const auto& other : entityManager.entities()) {{
{i}        Entity* body = other.get();
{i}        if (body->dead || body->dying || body->mobType() == MobType::Frogspawn) continue;
{i}        const float awayX = body->position.x - camera.position.x;
{i}        const float awayZ = body->position.z - camera.position.z;
{i}        if (awayX * awayX + awayZ * awayZ > 48.0f * 48.0f) continue;
{i}        const int bodyX = static_cast<int>(std::floor(body->position.x));
{i}        const int bodyY = static_cast<int>(std::floor(body->position.y + 0.1f));
{i}        const int bodyZ = static_cast<int>(std::floor(body->position.z));
{i}        const bool bodyInWater = isWaterAt(bodyX, bodyY, bodyZ);
{i}        const auto known = splashStates.find(body);
{i}        if (known == splashStates.end()) {{
{i}            splashStates.emplace(body, SplashState{{bodyInWater, body->position, 0.0f, splashFrame}});
{i}            continue;
{i}        }}
{i}        SplashState& state = known->second;
{i}        state.seen = splashFrame;
{i}        state.cooldown -= deltaTime;
{i}        const float moveX = body->position.x - state.position.x;
{i}        const float moveY = body->position.y - state.position.y;
{i}        const float moveZ = body->position.z - state.position.z;
{i}        const float speed = deltaTime > 0.0001f
{i}            ? std::sqrt(moveX * moveX + moveY * moveY + moveZ * moveZ) / deltaTime : 0.0f;
{i}        if (bodyInWater != state.inWater && state.cooldown <= 0.0f && speed > 2.0f
{i}            && (bodyInWater || isWaterAt(bodyX, bodyY - 1, bodyZ))) {{
{i}            const float scale = std::clamp(speed / 6.0f, 0.3f, 1.6f);
{i}            int cellY = bodyInWater ? bodyY : bodyY - 1;
{i}            for (int guard = 0; guard < 4 && isWaterAt(bodyX, cellY + 1, bodyZ); ++guard) ++cellY;
{i}            const float surfaceY = static_cast<float>(cellY) + 14.0f / 16.0f;
{i}            const float radius = 0.15f + body->width * 0.4f;
{i}            const int drops = bodyInWater ? 4 + static_cast<int>(10.0f * scale)
{i}                                          : 3 + static_cast<int>(4.0f * scale);
{i}            for (int i = 0; i < drops; ++i) {{
{i}                const float angle = unit() * 6.28318530718f;
{i}                const float spread = 0.3f + unit() * (0.4f + scale * 0.3f);
{i}                ambientParticles.spawn(AmbientParticleKind::Droplet,
{i}                    Vec3{{body->position.x + (unit() - 0.5f) * 2.0f * radius, surfaceY + 0.05f,
{i}                         body->position.z + (unit() - 0.5f) * 2.0f * radius}},
{i}                    Vec3{{std::cos(angle) * spread, 1.4f + unit() * (0.8f + scale * 0.5f),
{i}                         std::sin(angle) * spread}},
{i}                    0.72f, 0.86f, 1.0f, 0.05f + unit() * 0.04f, 0.5f + unit() * 0.35f);
{i}            }}
{i}            if (bodyInWater) {{
{i}                const int bubbles = 2 + static_cast<int>(3.0f * scale);
{i}                for (int i = 0; i < bubbles; ++i) {{
{i}                    ambientParticles.spawn(AmbientParticleKind::Bubble,
{i}                        Vec3{{body->position.x + (unit() - 0.5f) * 2.0f * radius,
{i}                             surfaceY - 0.15f - unit() * 0.5f,
{i}                             body->position.z + (unit() - 0.5f) * 2.0f * radius}},
{i}                        Vec3{{0.0f, 0.6f, 0.0f}}, 1.0f, 1.0f, 1.0f,
{i}                        0.07f + unit() * 0.06f, 1.5f + unit() * 1.5f);
{i}                }}
{i}            }}
{i}            state.cooldown = 0.5f;
{i}        }}
{i}        state.inWater = bodyInWater;
{i}        state.position = body->position;
{i}    }}
{i}    for (auto it = splashStates.begin(); it != splashStates.end();) {{
{i}        if (it->second.seen != splashFrame) it = splashStates.erase(it);
{i}        else ++it;
{i}    }}
{i}}}

'''


def patch_main(t):
    m = regex_once(t, r"^([ \t]*)// Bubbles rise from the face while the head is under water\.[ \t]*$",
                   "main.cpp: 'Bubbles rise from the face' anchor")
    ind = m.group(1)
    before = t[:m.start()]
    for name in ("const auto isWaterAt", "const auto unit", "ambientParticles",
                 "entityManager", "AmbientParticleKind::Droplet"):
        if name not in before:
            raise PatchError(f"main.cpp: '{name}' is not found before the anchor")
    if "MobType::Frogspawn" not in t:
        raise PatchError("main.cpp: MobType::Frogspawn not found")
    t = t[:m.start()] + BLOCK.format(i=ind) + t[m.start():]
    if "#include <unordered_map>" not in t:
        lines = t.split("\n")
        includes = [n for n, line in enumerate(lines[:300]) if line.startswith("#include")]
        if not includes:
            raise PatchError("main.cpp: no #include found at the top")
        lines.insert(includes[-1] + 1, "#include <unordered_map>   // ENTITY_SPLASH")
        t = "\n".join(lines)
    return t


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    path = Path("src") / "main.cpp"
    backup = path.with_name(path.name + ".splash.bak")
    if not path.parent.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1
    if "--undo" in args:
        if backup.exists():
            path.write_bytes(backup.read_bytes())
            backup.unlink()
            print(f"restored {path}")
        else:
            print("No .splash.bak file found.")
        return 0
    try:
        if not path.is_file():
            raise PatchError(f"{path} not found")
        text = path.read_text(encoding="utf-8")
        if "\r" in text:
            raise PatchError(f"{path} uses Windows line endings (CRLF), not supported")
        if MARK in text:
            raise PatchError(f"{path} already has the {MARK} change")
        new_text = patch_main(text)
    except PatchError as error:
        print(f"STOPPED, nothing was written: {error}")
        return 1
    if dry:
        print(f"The change matches. Nothing written (--dry-run): would patch {path}")
        return 0
    if not backup.exists():
        backup.write_bytes(path.read_bytes())
    path.write_text(new_text, encoding="utf-8")
    print(f"patched {path}   (backup: {backup.name})")
    print("Done. Rebuild, then shoot an arrow into a lake.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
