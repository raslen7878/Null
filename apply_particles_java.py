#!/usr/bin/env python3
"""Particle values matched to Java Edition: critical / magic hits, death cloud, explosion spread,
block piece size. Run once from the project root, after apply_particles_mc.py."""
import re
import sys
from pathlib import Path

M, C = "src/main.cpp", "src/BlockBreakParticles.cpp"
files = {p: Path(p).read_text(encoding="utf-8") for p in (M, C)}


def sub(path, pattern, replacement, count=1):
    files[path], n = re.subn(pattern, lambda _: replacement, files[path], count=count, flags=re.S)
    if not n:
        sys.exit(f"{path}: pattern not found ({pattern[:60]}); nothing changed")


if "JAVA_PARTICLES" in files[M]:
    sys.exit("already applied")
if "MC_PARTICLES" not in files[M]:
    sys.exit("run apply_particles_mc.py first")

# block pieces: half size 0.05 .. 0.1 blocks
sub(C, r"0\.055f \+ sizeRandom \* 0\.06f", "0.05f + sizeRandom * 0.05f")
sub(C, r"0\.055f \+ unit\(\) \* 0\.06f", "0.05f + unit() * 0.05f")
sub(C, r"particle\.size \* 0\.9f;", "particle.size; // JAVA_PARTICLES")


def hit_emitter(name, red, green):
    # 16 per tick for 3 ticks; speed = a point in the unit sphere * 0.4 per tick;
    # friction 0.7, gravity 0.5, life 6 / (r * 0.8 + 0.6) ticks
    return f"""for (int particle = 0; particle < 48; ++particle) {{ // JAVA_PARTICLES
                    Vec3 aim{{}};
                    do {{
                        aim = {{unit() * 2.0f - 1.0f, unit() * 2.0f - 1.0f, unit() * 2.0f - 1.0f}};
                    }} while (dot(aim, aim) > 1.0f);
                    const float grey = 0.6f + unit() * 0.3f;
                    const float ticks = std::floor(6.0f / (unit() * 0.8f + 0.6f));
                    spawnDescribedParticle("{name}", hitCenter + aim * 0.25f, aim * 8.0f,
                                           grey * {red}f, grey * {green}f, grey,
                                           0.15f + unit() * 0.15f, ticks / 20.0f, 8.0f, 7.13f,
                                           0.0f, false, 0.0f, 0.7f, false, false,
                                           -static_cast<float>(particle / 16) * 0.05f);
                }}"""


loop = r"for \(int particle = 0; particle < {n}; \+\+particle\) \{{.*?spawnDescribedParticle\(\"{name}\".*?false, false\);\s*\}}"
sub(M, loop.format(n=14, name="crit"), hit_emitter("crit", "1.0", "1.0"))
sub(M, loop.format(n=6, name="enchanted_hit"), hit_emitter("enchanted_hit", "0.3", "0.8"))

# death cloud: 20 puffs, rising (gravity -0.1), friction 0.9, size 0.2 .. 1.4
sub(M, r"const int count = std::clamp\(\s*static_cast<int>\(6\.0f \+ track\.width.*?0\.7f, true\);\s*\}",
    """for (int index = 0; index < 20; ++index) { // JAVA_PARTICLES
                        const auto roll = [&ambientParticles]() {
                            return ambientParticles.random01();
                        };
                        const Vec3 at{track.position.x + (roll() - 0.5f) * track.width * 2.0f,
                                      track.position.y + roll() * track.height,
                                      track.position.z + (roll() - 0.5f) * track.width * 2.0f};
                        const auto speed = [&roll]() { // blocks per second
                            return (roll() - roll()) * 0.4f + (roll() * 2.0f - 1.0f);
                        };
                        const float grey = 0.7f + roll() * 0.3f;
                        const float shape = roll() * roll();
                        const float ticks = std::floor(16.0f / (roll() * 0.8f + 0.2f)) + 2.0f;
                        spawnDescribedParticle("poof", at, Vec3{speed(), speed(), speed()}, grey,
                                               grey, grey, 0.2f * (shape * 6.0f + 1.0f),
                                               ticks / 20.0f, -1.6f, 2.11f, 0.0f, false, 0.0f,
                                               0.7f, true);
                    }""")

# explosion: the frames are spread (random - random) * 4 around the centre
sub(M, r"center \+ around\(spread \* 1\.4f\), Vec3\{\}",
    "center + around(2.0f) + around(2.0f), Vec3{}")

for path, text in files.items():
    Path(path).write_text(text, encoding="utf-8")
print("done:", ", ".join(files))
