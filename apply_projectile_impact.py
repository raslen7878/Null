#!/usr/bin/env python3
"""
apply_projectile_impact.py - thrown snowballs splash in water and burst into snow elsewhere.

Needs apply_eating_particles.py applied first (it uses the food/item pieces of that patch).

Run it from the project root (the folder that contains src/):
    python3 apply_projectile_impact.py             # apply
    python3 apply_projectile_impact.py --dry-run   # only check that every change matches
    python3 apply_projectile_impact.py --undo      # restore the .impact.bak files

How it works
  A snowball disappears the moment it touches any block (water included) or hits a mob.
  DroppedItems now remembers where each one ended (ProjectileImpact: position + velocity),
  and main.cpp asks for them once per frame:
    - the snowball ended next to water  -> droplets + a few bubbles (same look as the other splashes)
    - anything else (wall, ground, mob) -> small pieces of the snowball icon fly back from the hit
  DroppedItems itself never touches particles.

Files: src/DroppedItems.hpp, src/DroppedItems.cpp, src/main.cpp
Nothing is written unless ALL the changes match. A .impact.bak copy is made the first time.
"""
import re
import sys
from pathlib import Path

MARK = "PROJECTILE_IMPACT"
FILES = ["DroppedItems.hpp", "DroppedItems.cpp", "main.cpp"]


class PatchError(Exception):
    pass


def replace_once(text, old, new, what):
    count = text.count(old)
    if count != 1:
        raise PatchError(f"{what}: expected exactly 1 match, found {count}")
    return text.replace(old, new)


def regex_once(text, pattern, what):
    found = list(re.finditer(pattern, text, flags=re.M))
    if len(found) != 1:
        raise PatchError(f"{what}: expected exactly 1 match, found {len(found)}")
    return found[0]


# ---------------------------------------------------------------- DroppedItems.hpp
UPDATE_DECL = '''    void updateProjectiles(const World& world, float deltaTime,
                           const std::function<bool(Vec3, Vec3)>& hitEntity);
'''
IMPACT_DECL = '''    // PROJECTILE_IMPACT: where thrown snowballs ended (block, water or mob) since the last call.
    struct ProjectileImpact {
        Vec3 position;
        Vec3 velocity;
    };
    std::vector<ProjectileImpact> takeProjectileImpacts();
'''


def patch_hpp(t):
    t = replace_once(t, UPDATE_DECL, UPDATE_DECL + IMPACT_DECL, "hpp: updateProjectiles declaration")
    cut = t.index(IMPACT_DECL) + len(IMPACT_DECL)
    m = re.search(r"^private:[ \t]*$", t[cut:], flags=re.M)
    if not m:
        raise PatchError("hpp: no 'private:' section after updateProjectiles")
    pos = cut + m.end()
    return (t[:pos] + "\n    std::vector<ProjectileImpact> projectileImpacts;   // PROJECTILE_IMPACT" + t[pos:])


# ---------------------------------------------------------------- DroppedItems.cpp
HIT_OLD = '''            if (collides(world, item.position)) {
                finished = true;
            } else if (hitEntity && hitEntity(item.position, item.velocity)) {
                finished = true;
            }
'''
HIT_NEW = '''            if (collides(world, item.position)) {
                finished = true;
                projectileImpacts.push_back({item.position, item.velocity});   // PROJECTILE_IMPACT
            } else if (hitEntity && hitEntity(item.position, item.velocity)) {
                finished = true;
                projectileImpacts.push_back({item.position, item.velocity});   // PROJECTILE_IMPACT
            }
'''
TAKE_DEF = '''
// PROJECTILE_IMPACT: where thrown snowballs ended since the last call.
std::vector<DroppedItems::ProjectileImpact> DroppedItems::takeProjectileImpacts() {
    std::vector<ProjectileImpact> impacts;
    impacts.swap(projectileImpacts);
    return impacts;
}
'''


def patch_cpp(t):
    t = replace_once(t, HIT_OLD, HIT_NEW, "cpp: snowball collision")
    return t.rstrip("\n") + "\n" + TAKE_DEF


# ---------------------------------------------------------------- main.cpp
BLOCK = '''{i}// PROJECTILE_IMPACT: a snowball that ended next to water splashes, anywhere else it bursts into snow.
{i}for (const DroppedItems::ProjectileImpact& impact : droppedItems.takeProjectileImpacts()) {{
{i}    const auto waterAt = [&](float x, float y, float z) {{
{i}        Block cell = Block::Air;
{i}        return world.tryGetBlockAtWorld(static_cast<int>(std::floor(x)), static_cast<int>(std::floor(y)),
{i}                                        static_cast<int>(std::floor(z)), cell) && isWaterBlock(cell);
{i}    }};
{i}    const float offsets[3] = {{-0.16f, 0.0f, 0.16f}};
{i}    bool hitWater = false;
{i}    for (float ox : offsets) {{
{i}        for (float oy : offsets) {{
{i}            for (float oz : offsets) {{
{i}                hitWater = hitWater || waterAt(impact.position.x + ox, impact.position.y + oy,
{i}                                               impact.position.z + oz);
{i}            }}
{i}        }}
{i}    }}
{i}    const Vec3 flight = impact.velocity;
{i}    const float flightSpeed = std::sqrt(flight.x * flight.x + flight.y * flight.y + flight.z * flight.z);
{i}    if (hitWater) {{
{i}        const auto unit = [&]() {{ return ambientParticles.random01(); }};
{i}        const float scale = std::clamp(flightSpeed / 10.0f, 0.3f, 1.0f);
{i}        int cellY = static_cast<int>(std::floor(impact.position.y));
{i}        if (!waterAt(impact.position.x, impact.position.y, impact.position.z)) {{
{i}            if (waterAt(impact.position.x, impact.position.y - 1.0f, impact.position.z)) --cellY;
{i}            else if (waterAt(impact.position.x, impact.position.y + 1.0f, impact.position.z)) ++cellY;
{i}        }}
{i}        for (int guard = 0; guard < 4 && waterAt(impact.position.x, static_cast<float>(cellY) + 1.5f,
{i}                                                 impact.position.z); ++guard) {{
{i}            ++cellY;
{i}        }}
{i}        const float surfaceY = waterAt(impact.position.x, static_cast<float>(cellY) + 0.5f,
{i}                                       impact.position.z)
{i}            ? static_cast<float>(cellY) + 14.0f / 16.0f : impact.position.y;
{i}        const int drops = 4 + static_cast<int>(8.0f * scale);
{i}        for (int i = 0; i < drops; ++i) {{
{i}            const float angle = unit() * 6.28318530718f;
{i}            const float spread = 0.3f + unit() * (0.4f + scale * 0.3f);
{i}            ambientParticles.spawn(AmbientParticleKind::Droplet,
{i}                Vec3{{impact.position.x + (unit() - 0.5f) * 0.3f, surfaceY + 0.05f,
{i}                     impact.position.z + (unit() - 0.5f) * 0.3f}},
{i}                Vec3{{std::cos(angle) * spread, 1.4f + unit() * (0.8f + scale * 0.5f),
{i}                     std::sin(angle) * spread}},
{i}                0.72f, 0.86f, 1.0f, 0.05f + unit() * 0.04f, 0.5f + unit() * 0.35f);
{i}        }}
{i}        for (int i = 0; i < 2; ++i) {{
{i}            ambientParticles.spawn(AmbientParticleKind::Bubble,
{i}                Vec3{{impact.position.x + (unit() - 0.5f) * 0.3f, surfaceY - 0.15f - unit() * 0.4f,
{i}                     impact.position.z + (unit() - 0.5f) * 0.3f}},
{i}                Vec3{{0.0f, 0.6f, 0.0f}}, 1.0f, 1.0f, 1.0f,
{i}                0.07f + unit() * 0.06f, 1.5f + unit() * 1.5f);
{i}        }}
{i}    }} else {{
{i}        const int snowTile = craftItemUiTile(CraftItem::Snowball);
{i}        if (snowTile >= 0) {{
{i}            const float inverse = flightSpeed > 0.001f ? 1.0f / flightSpeed : 0.0f;
{i}            const Vec3 back{{-flight.x * inverse, -flight.y * inverse, -flight.z * inverse}};
{i}            breakParticles.spawnEatBurst(snowTile, impact.position, back, 6);
{i}        }}
{i}    }}
{i}}}
'''


def patch_main(t):
    m = regex_once(
        t,
        r"^([ \t]*)if \(droppedItems\.update\(world, inventory, player\.position\(\), deltaTime\)\) \{[ \t]*$",
        "main.cpp: droppedItems.update line")
    before = t[:m.start()]
    if "craftItemUiTile" not in t:
        raise PatchError("main.cpp: craftItemUiTile not found: run apply_eating_particles.py first")
    for name in ("droppedItems.updateProjectiles(", "ambientParticles", "breakParticles"):
        if name not in before:
            raise PatchError(f"main.cpp: '{name}' is not found before the anchor")
    if "isWaterBlock(" not in t:
        raise PatchError("main.cpp: isWaterBlock() is not used anywhere")
    return t[:m.start()] + BLOCK.format(i=m.group(1)) + t[m.start():]


PATCHERS = {"DroppedItems.hpp": patch_hpp, "DroppedItems.cpp": patch_cpp, "main.cpp": patch_main}


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    src = Path("src")
    if not src.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1

    if "--undo" in args:
        restored = 0
        for name in FILES:
            path = src / name
            backup = path.with_name(path.name + ".impact.bak")
            if backup.exists():
                path.write_bytes(backup.read_bytes())
                backup.unlink()
                restored += 1
                print(f"restored {path}")
        print(f"{restored} file(s) restored." if restored else "No .impact.bak files found.")
        return 0

    results = {}
    try:
        for name in FILES:
            path = src / name
            if not path.is_file():
                raise PatchError(f"{path} not found")
            text = path.read_text(encoding="utf-8")
            if "\r" in text:
                raise PatchError(f"{path} uses Windows line endings (CRLF), not supported")
            if MARK in text:
                raise PatchError(f"{path} already has the {MARK} change")
            results[path] = PATCHERS[name](text)
        if "spawnEatBurst" not in (src / "BlockBreakParticles.hpp").read_text(encoding="utf-8"):
            raise PatchError("BlockBreakParticles.hpp has no spawnEatBurst: run apply_eating_particles.py first")
    except (PatchError, OSError) as error:
        print(f"STOPPED, nothing was written: {error}")
        return 1

    if dry:
        print("All changes match. Nothing written (--dry-run):")
        for path in results:
            print(f"  would patch {path}")
        return 0

    for path, new_text in results.items():
        backup = path.with_name(path.name + ".impact.bak")
        if not backup.exists():
            backup.write_bytes(path.read_bytes())
        path.write_text(new_text, encoding="utf-8")
        print(f"patched {path}   (backup: {backup.name})")
    print("Done. Rebuild, then throw a snowball at a wall and into a lake.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
