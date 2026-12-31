#!/usr/bin/env python3
"""Particles closer to Minecraft: mining cracks, block burst, dust, death cloud, explosion.
Run once from the project root; all or nothing."""
import re
import sys
from pathlib import Path

files = {}


def read(path):
    return files.get(path) or Path(path).read_text(encoding="utf-8")


def sub(path, pattern, replacement, count=1):
    text, n = re.subn(pattern, replacement, read(path), count=count, flags=re.S)
    if not n:
        sys.exit(f"{path}: pattern not found ({pattern}); nothing changed")
    files[path] = text


H, C = "src/BlockBreakParticles.hpp", "src/BlockBreakParticles.cpp"
A, M = "src/AmbientParticles.hpp", "src/main.cpp"
if "spawnHit" in read(H):
    sys.exit("already applied")

# 1. crack particles on the face being mined (Minecraft makes one every tick)
sub(H, r"(\n    bool spawnParticle\(BlockBreakParticle particle\);)",
    r"\n    // MC_PARTICLES: one small piece from the face that is being mined."
    r"\n    bool spawnHit(Block type, Vec3 blockPosition, BlockFace face,"
    r"\n                  const std::array<float, 4>& tint);\1")
sub(C, r"(\n// EATING_PARTICLES: small pieces of the food icon)", r"""
// MC_PARTICLES: Minecraft's "crack" particle: a slow, small piece just outside the mined face.
bool BlockBreakParticles::spawnHit(Block type, Vec3 blockPosition, BlockFace face,
                                   const std::array<float, 4>& tint) {
    if ((!Inventory::isValidBlock(type) && !isPlantBlock(type)) || availableParticleSlots() == 0)
        return false;
    const auto unit = [this]() {
        return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
    };
    Vec3 at{0.1f + unit() * 0.8f, 0.1f + unit() * 0.8f, 0.1f + unit() * 0.8f};
    if (face == BlockFace::Left)
        at.x = -0.1f;
    else if (face == BlockFace::Right)
        at.x = 1.1f;
    else if (face == BlockFace::Bottom)
        at.y = -0.1f;
    else if (face == BlockFace::Top)
        at.y = 1.1f;
    else if (face == BlockFace::Back)
        at.z = -0.1f;
    else
        at.z = 1.1f;
    BlockBreakParticle particle;
    particle.type = type;
    particle.position = {blockPosition.x + at.x, blockPosition.y + at.y, blockPosition.z + at.z};
    Vec3 velocity = vanillaPieceVelocity((unit() * 2.0f - 1.0f) * 0.4f,
                                         (unit() * 2.0f - 1.0f) * 0.4f,
                                         (unit() * 2.0f - 1.0f) * 0.4f, unit(), unit());
    particle.velocity = {velocity.x * 0.2f, velocity.y * 0.2f + 2.0f, velocity.z * 0.2f};
    applyVanillaPiece(particle, unit(), unit());
    particle.startSize *= 0.6f;
    particle.targetSize = particle.size = particle.startSize;
    particle.tintRed = tint[0];
    particle.tintGreen = tint[1];
    particle.tintBlue = tint[2];
    particle.tintMode = tint[3];
    particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
    particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
    return queueParticle(std::move(particle));
}
\1""")

# 2. the burst of a broken block also jumps up (+0.1 block per tick), pieces are a bit darker
sub(C, r"dy / length \* speed \* TicksPerSecond,",
    r"dy / length * speed * TicksPerSecond + 2.0f, // MC_PARTICLES")
sub(C, r"particleShade = 0\.7f;", r"particleShade = 0.6f;")
# sprint and landing dust get the same hop
sub(C, r"(bool BlockBreakParticles::spawnLandingDust.*?)(\n        particle\.rotationX =)",
    r"\1\n        particle.velocity.y += 2.0f; // MC_PARTICLES\2")
sub(C, r"(bool BlockBreakParticles::spawnSprintDust.*?)(\n    particle\.rotationX =)",
    r"\1\n    particle.velocity.y += 2.0f; // MC_PARTICLES\2")

sub(M, r"(miningModifiers\{\s*selectedTool\.isTool\(\).*?player\.isGrounded\(\)\};\n)",
    r"""\1            static float crackTimer = 0.0f; // MC_PARTICLES: 20 cracks per second
            crackTimer += deltaTime;
            if (crackTimer >= 0.05f) {
                crackTimer = 0.0f;
                breakParticles.spawnHit(
                    target.blockType,
                    {static_cast<float>(target.block.x), static_cast<float>(target.block.y),
                     static_cast<float>(target.block.z)},
                    target.face,
                    world.breakParticleTint(target.blockType, target.block.x, target.block.z));
            }
""")

# 3. death cloud: 20 puffs in shades of white and grey
sub(A, r"const int count = std::clamp\(static_cast<int>\(6\.0f \+ width \* height \* 4\.0f\), 8, 16\);",
    "const int count = 20; // MC_PARTICLES")
sub(A, r"(spawnMobDeathPoof.*?)1\.0f, 1\.0f, 1\.0f, 0\.24f",
    r"\1grey, grey, grey, 0.24f")
sub(A, r"(spawnMobDeathPoof.*?for \(int i = 0; i < count; \+\+i\) \{\n)",
    r"\1            const float grey = 0.7f + random01() * 0.3f;\n")

# 4. explosion like Minecraft's emitter: 6 big grey frames per tick for 8 ticks
sub(M, r"(const auto spawnDescribedExplosion = .*?)        spawnDescribedParticle\(\"flash\".*?(?=        const int puffs)",
    r"""\1        for (int tick = 0; tick < 8; ++tick) { // MC_PARTICLES
            const float size = 4.0f * scale * (1.0f - static_cast<float>(tick) / 16.0f);
            for (int index = 0; index < 6; ++index) {
                const float grey = 0.4f + ambientParticles.random01() * 0.6f;
                spawnDescribedParticle("explosion", center + around(spread * 1.4f), Vec3{}, grey,
                                       grey, grey, size,
                                       0.3f + ambientParticles.random01() * 0.15f, 0.0f, 0.0f,
                                       0.0f, false, 0.0f, 0.7f, false, true,
                                       -static_cast<float>(tick) * 0.05f);
            }
        }
""")

for path, content in files.items():
    Path(path).write_text(content, encoding="utf-8")
print("done:", ", ".join(files))
