#!/usr/bin/env python3
"""
apply_landing_dust.py - dust when the player lands from a fall and while sprinting.

Run it from the project root (the folder that contains src/):
    python3 apply_landing_dust.py             # apply
    python3 apply_landing_dust.py --dry-run   # only check that every change matches
    python3 apply_landing_dust.py --undo      # restore the .bak files

What it changes
  src/BlockBreakParticles.hpp/.cpp  spawnLandingDust() (a ring of pieces of the block you land on,
                                    bigger for longer falls) and spawnSprintDust() (2 pieces
                                    kicked up behind the feet)
  src/main.cpp                      landing: right after takeLandingDistance()
                                    sprinting: before the SWIMMING footstep block

Works with or without the eating particles patch.
Every file is checked first. Nothing is written unless ALL the changes match.
Each changed file gets a .bak copy (only the first time).
"""
import re
import sys
from pathlib import Path

MARK = "LANDING_DUST"
FILES = ["BlockBreakParticles.hpp", "BlockBreakParticles.cpp", "main.cpp"]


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


# ---------------------------------------------------------------- BlockBreakParticles.hpp
def patch_hpp(t):
    return replace_once(
        t,
        "    bool spawnBurst(Block type, Vec3 blockPosition);\n",
        "    bool spawnBurst(Block type, Vec3 blockPosition);\n"
        "    // LANDING_DUST: pieces of the block under the feet (a ring on landing, a trail while sprinting).\n"
        "    bool spawnLandingDust(Block type, Vec3 feet, float fallDistance);\n"
        "    bool spawnSprintDust(Block type, Vec3 feet, Vec3 velocity);\n",
        "hpp: declarations")


# ---------------------------------------------------------------- BlockBreakParticles.cpp
DUST_CPP = '''// LANDING_DUST: pieces of the block the player lands on, thrown out in a ring (more for longer falls).
bool BlockBreakParticles::spawnLandingDust(Block type, Vec3 feet, float fallDistance) {
    if (type == Block::Air || (!Inventory::isValidBlock(type) && !isPlantBlock(type))) return false;
    const std::size_t used = std::min(particles.size(), MaximumParticles);
    const float fall = std::clamp(fallDistance, 0.0f, 10.0f);
    const std::size_t amount = std::min(static_cast<std::size_t>(4.0f + fall * 2.0f),
                                        MaximumParticles - used);
    const float speedScale = 1.0f + fall * 0.1f;
    for (std::size_t i = 0; i < amount; ++i) {
        const auto unit = [this]() {
            return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
        };
        const float angle = unit() * 6.28318530718f;
        const float radius = 0.2f + unit() * 0.25f;
        const float outward = (1.0f + unit() * 1.5f) * speedScale;
        BlockBreakParticle particle;
        particle.type = type;
        particle.position = {feet.x + std::cos(angle) * radius,
                             feet.y + 0.05f,
                             feet.z + std::sin(angle) * radius};
        particle.velocity = {std::cos(angle) * outward,
                             0.8f + unit() * 1.4f,
                             std::sin(angle) * outward};
        const float sampledSize = 0.05f + unit() * 0.05f;
        particle.startSize = sampledSize * 1.10f;
        particle.targetSize = sampledSize * 1.25f;
        particle.size = particle.startSize;
        particle.rotationX = unit() * 6.28318530718f;
        particle.rotationY = unit() * 6.28318530718f;
        particle.angularVelocityX = (unit() - 0.5f) * 10.0f;
        particle.angularVelocityY = (unit() - 0.5f) * 10.0f;
        particle.lifetime = 0.35f + unit() * 0.35f;
        particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
        particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
        particles.push_back(particle);
    }
    return amount > 0;
}

// LANDING_DUST: two small pieces kicked up behind the feet while sprinting.
bool BlockBreakParticles::spawnSprintDust(Block type, Vec3 feet, Vec3 velocity) {
    if (type == Block::Air || (!Inventory::isValidBlock(type) && !isPlantBlock(type))) return false;
    const std::size_t used = std::min(particles.size(), MaximumParticles);
    const std::size_t amount = std::min<std::size_t>(2, MaximumParticles - used);
    for (std::size_t i = 0; i < amount; ++i) {
        const auto unit = [this]() {
            return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
        };
        BlockBreakParticle particle;
        particle.type = type;
        particle.position = {feet.x + (unit() - 0.5f) * 0.5f,
                             feet.y + 0.05f,
                             feet.z + (unit() - 0.5f) * 0.5f};
        particle.velocity = {-velocity.x * 0.12f + (unit() - 0.5f) * 0.8f,
                             0.8f + unit() * 0.9f,
                             -velocity.z * 0.12f + (unit() - 0.5f) * 0.8f};
        const float sampledSize = 0.035f + unit() * 0.04f;
        particle.startSize = sampledSize * 1.10f;
        particle.targetSize = sampledSize * 1.25f;
        particle.size = particle.startSize;
        particle.rotationX = unit() * 6.28318530718f;
        particle.rotationY = unit() * 6.28318530718f;
        particle.angularVelocityX = (unit() - 0.5f) * 10.0f;
        particle.angularVelocityY = (unit() - 0.5f) * 10.0f;
        particle.lifetime = 0.25f + unit() * 0.25f;
        particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
        particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
        particles.push_back(particle);
    }
    return amount > 0;
}

'''


def patch_cpp(t):
    return replace_once(
        t,
        "void BlockBreakParticles::update(float deltaTime) {",
        DUST_CPP + "void BlockBreakParticles::update(float deltaTime) {",
        "cpp: dust functions")


# ---------------------------------------------------------------- main.cpp
def patch_main(t):
    # 1) sprint dust, right before the SWIMMING footstep block
    m = regex_once(
        t,
        r"^([ \t]*)if \(playerUpdated && player\.isGrounded\(\) && !player\.inWater\(\)\) \{[ \t]*// SWIMMING[ \t]*$",
        "main.cpp: SWIMMING footstep block")
    ind = m.group(1)
    before = t[:m.start()]
    for name in ("breakParticles", "world.tryGetBlockAtWorld("):
        if name not in before:
            raise PatchError(f"main.cpp: '{name}' is not used before the footstep block")
    if "isWaterBlock(" not in t:   # a function from a header: it only has to exist
        raise PatchError("main.cpp: isWaterBlock() is not used anywhere")
    sprint = (
        f"{ind}// LANDING_DUST: pieces of the block under the feet are kicked up while sprinting.\n"
        f"{ind}if (playerUpdated && player.isGrounded() && !player.inWater()) {{\n"
        f"{ind}    static float sprintDustTimer = 0.0f;\n"
        f"{ind}    sprintDustTimer -= deltaTime;\n"
        f"{ind}    const Vec3 sprintMove = player.velocity();\n"
        f"{ind}    const float sprintSpeed =\n"
        f"{ind}        std::sqrt(sprintMove.x * sprintMove.x + sprintMove.z * sprintMove.z);\n"
        f"{ind}    if (sprintSpeed > 5.5f && sprintDustTimer <= 0.0f) {{\n"
        f"{ind}        sprintDustTimer = 0.08f;\n"
        f"{ind}        const Vec3 sprintFeet = player.position();\n"
        f"{ind}        Block sprintBlock = Block::Air;\n"
        f"{ind}        if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(sprintFeet.x)),\n"
        f"{ind}                                     static_cast<int>(std::floor(sprintFeet.y - 0.05f)),\n"
        f"{ind}                                     static_cast<int>(std::floor(sprintFeet.z)), sprintBlock)\n"
        f"{ind}            && !isWaterBlock(sprintBlock)) {{\n"
        f"{ind}            breakParticles.spawnSprintDust(sprintBlock, sprintFeet, sprintMove);\n"
        f"{ind}        }}\n"
        f"{ind}    }}\n"
        f"{ind}}}\n"
    )
    t = t[:m.start()] + sprint + t[m.start():]

    # 2) landing dust, right after the landing distance is read
    m = regex_once(
        t,
        r"^([ \t]*)float landingDistance = player\.takeLandingDistance\(\);[ \t]*$",
        "main.cpp: takeLandingDistance")
    ind = m.group(1)
    landing = (
        f"\n{ind}if (landingDistance > 0.8f && !player.inWater()) {{   // LANDING_DUST\n"
        f"{ind}    const Vec3 landFeet = player.position();\n"
        f"{ind}    Block landBlock = Block::Air;\n"
        f"{ind}    if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(landFeet.x)),\n"
        f"{ind}                                 static_cast<int>(std::floor(landFeet.y - 0.05f)),\n"
        f"{ind}                                 static_cast<int>(std::floor(landFeet.z)), landBlock)\n"
        f"{ind}        && !isWaterBlock(landBlock)) {{\n"
        f"{ind}        breakParticles.spawnLandingDust(landBlock, landFeet, landingDistance);\n"
        f"{ind}    }}\n"
        f"{ind}}}"
    )
    return t[:m.end()] + landing + t[m.end():]


PATCHERS = {
    "BlockBreakParticles.hpp": patch_hpp,
    "BlockBreakParticles.cpp": patch_cpp,
    "main.cpp": patch_main,
}


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    undo = "--undo" in args
    src = Path("src")
    if not src.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1

    if undo:
        restored = 0
        for name in FILES:
            path = src / name
            backup = path.with_name(path.name + ".dust.bak")
            if backup.exists():
                path.write_bytes(backup.read_bytes())
                backup.unlink()
                restored += 1
                print(f"restored {path}")
        print(f"{restored} file(s) restored." if restored else "No .dust.bak files found.")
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
    except PatchError as error:
        print(f"STOPPED, nothing was written: {error}")
        return 1

    if dry:
        print("All changes match. Nothing written (--dry-run):")
        for path in results:
            print(f"  would patch {path}")
        return 0

    for path, new_text in results.items():
        backup = path.with_name(path.name + ".dust.bak")
        if not backup.exists():
            backup.write_bytes(path.read_bytes())
        path.write_text(new_text, encoding="utf-8")
        print(f"patched {path}   (backup: {backup.name})")
    print("Done. Rebuild, then sprint and jump from a high place.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
