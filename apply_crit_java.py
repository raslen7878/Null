#!/usr/bin/env python3
"""Critical / magic hit stars like TrackingEmitter.java and CritParticle.java: 16 tries per tick
inside a sphere (about 25 stars in 3 ticks), and colors that fade with age.
Run once from the project root, after apply_particles_java.py."""
import re
import sys
from pathlib import Path

M, A = "src/main.cpp", "src/AmbientParticles.hpp"
files = {p: Path(p).read_text(encoding="utf-8") for p in (M, A)}
if "CRIT_FADE" in files[A]:
    sys.exit("already applied")

emitter = re.compile(
    r'for \(int particle = 0; particle < 48; \+\+particle\) \{ // JAVA_PARTICLES.*?'
    r'spawnDescribedParticle\("(crit|enchanted_hit)".*?\* 0\.05f\);\s*\}', re.S)


def build(match):
    name = match[1]
    red, green = ("1.0", "1.0") if name == "crit" else ("0.3", "0.8")
    return f"""for (int particle = 0; particle < 48; ++particle) {{ // JAVA_PARTICLES
                    const Vec3 aim{{unit() * 2.0f - 1.0f, unit() * 2.0f - 1.0f,
                                   unit() * 2.0f - 1.0f}};
                    if (dot(aim, aim) > 1.0f)
                        continue; // Java skips the tries outside the sphere
                    // x/z: a quarter of the width, y: a quarter of the height from the middle
                    const Vec3 at{{meleeTarget->position.x + aim.x * 0.25f * meleeTarget->width,
                                  meleeTarget->position.y +
                                      meleeTarget->height * (0.5f + aim.y * 0.25f),
                                  meleeTarget->position.z + aim.z * 0.25f * meleeTarget->width}};
                    const float grey = 0.6f + unit() * 0.3f;
                    const float ticks = std::floor(6.0f / (unit() * 0.8f + 0.6f));
                    spawnDescribedParticle("{name}", at,
                                           Vec3{{aim.x * 8.0f, (aim.y + 0.2f) * 8.0f, aim.z * 8.0f}},
                                           grey * {red}f, grey * {green}f, grey,
                                           0.15f + unit() * 0.15f, ticks / 20.0f, 8.0f, 7.13f,
                                           0.0f, false, 0.0f, 0.7f, false, false,
                                           -static_cast<float>(particle / 16) * 0.05f);
                }}"""


files[M], n = emitter.subn(build, files[M])
if n != 2:
    sys.exit("src/main.cpp: run apply_particles_java.py first; nothing changed")

mark = "                particle.velocity.y -= particle.gravityAcceleration * dt;\n"
if files[A].count(mark) != 1:
    sys.exit("src/AmbientParticles.hpp: expected text not found; nothing changed")
files[A] = files[A].replace(mark, """                if (particle.descriptionName == "crit" ||
                    particle.descriptionName == "enchanted_hit") { // CRIT_FADE
                    particle.green *= std::exp(-0.816f * dt); // x0.96 per tick
                    particle.blue *= std::exp(-2.107f * dt);  // x0.90 per tick
                }
""" + mark)

for path, text in files.items():
    Path(path).write_text(text, encoding="utf-8")
print("done:", ", ".join(files))
