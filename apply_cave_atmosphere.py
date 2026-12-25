#!/usr/bin/env python3
"""CAVE_ATMOSPHERE: life and sound in dark caves.
 * Cave ambience: while you are underground (8+ blocks under the surface) a random cave sound (cave1..N.ogg,
   found under assets/audio) plays every 25-70 seconds.
 * Dark-cave spawns: even in daytime, every 6-12 s, if you are underground a skeleton (60%) or zombie (40%)
   may appear 12-28 blocks away on a dark floor (no light source within 3 blocks, 8+ blocks under the surface),
   at most 5 hostile mobs near you.
Patches MobSound.hpp, SoundManager.cpp, src/main.cpp. Run from the project root. Options: --dry-run.
Idempotent (marker CAVE_ATMOSPHERE), backups <file>.before_cave_atmosphere. Nothing is written unless all edits apply."""
import re
import sys
from pathlib import Path

MARK = "CAVE_ATMOSPHERE"
BACKUP = ".before_cave_atmosphere"
dry = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: {msg} Nothing changed.")


root = next((c for c in (Path.cwd(), Path(__file__).resolve().parent) if (c / "src" / "main.cpp").exists()), None)
if root is None:
    die("src/main.cpp not found - run from the project root.")


def find(name, must):
    hits = [h for h in root.rglob(name) if not any(p.startswith("build") for p in h.parts)
            and ".before" not in h.name and must in h.read_text(encoding="utf-8", errors="ignore")]
    if len(hits) != 1:
        die(f"{name}: expected one file, found {len(hits)}.")
    return hits[0]


files = {"MobSound.hpp": find("MobSound.hpp", "WaterAmbient"),
         "SoundManager.cpp": find("SoundManager.cpp", "WaterAmbient"),
         "main.cpp": root / "src" / "main.cpp"}
text = {k: p.read_text(encoding="utf-8") for k, p in files.items()}
if any(MARK in t for t in text.values()):
    die("already applied.")

# where are the cave sounds?
audio = root / "assets" / "audio"
found = sorted(audio.rglob("cave1.ogg")) if audio.exists() else []
if not found:
    die("cave1.ogg not found under assets/audio. Copy the vanilla 'ambient/cave' sounds (cave1.ogg .. cave19.ogg) "
        "to assets/audio/ambient/cave/ and run again.")
folder = found[0].parent
count = 0
while (folder / f"cave{count + 1}.ogg").exists():
    count += 1
rel = folder.relative_to(audio).as_posix()


def edit(key, old, new):
    n = text[key].count(old)
    if n != 1:
        die(f"{key}: anchor found {n} times (expected 1): {old.strip()[:70]!r}")
    text[key] = text[key].replace(old, new)


T = f"// {MARK}"
edit("MobSound.hpp", "    WaterAmbient,\n", f"    WaterAmbient,\n    CaveAmbient,   {T}\n")
edit("SoundManager.cpp", "    case MobSound::WaterAmbient: return 0.5f;\n",
     f"    case MobSound::WaterAmbient: return 0.5f;\n    case MobSound::CaveAmbient: return 0.8f;   {T}\n")
edit("SoundManager.cpp", '        {MobSound::WaterAmbient, "environment/water", {"water.ogg"}},\n',
     '        {MobSound::WaterAmbient, "environment/water", {"water.ogg"}},\n'
     f'        {{MobSound::CaveAmbient, "{rel}", numberedNames("cave", {count})}},   {T}\n')

BLOCK = f'''        // {MARK}: dark-cave spawns and ambient cave sounds.
        {{
            const Vec3 cavePlayer = player.position();
            const int caveSurface = world.terrainHeightAt(static_cast<int>(std::floor(cavePlayer.x)),
                                                          static_cast<int>(std::floor(cavePlayer.z)));
            const bool deepUnderground = caveSurface - static_cast<int>(std::floor(cavePlayer.y)) >= 8;
            static float caveSoundTimer = 30.0f;
            static float caveSpawnTimer = 10.0f;
            if (deepUnderground) {{
                caveSoundTimer -= deltaTime;
                if (caveSoundTimer <= 0.0f) {{
                    caveSoundTimer = std::uniform_real_distribution<float>(25.0f, 70.0f)(naturalMobSpawnRandom);
                    soundManager.playGlobalSound(MobSound::CaveAmbient);
                }}
                caveSpawnTimer -= deltaTime;
                if (caveSpawnTimer <= 0.0f) {{
                    caveSpawnTimer = std::uniform_real_distribution<float>(6.0f, 12.0f)(naturalMobSpawnRandom);
                    int nearbyHostiles = 0;
                    for (const auto& entity : entityManager.entities()) {{
                        const MobType kind = entity->mobType();
                        if (kind != MobType::Zombie && kind != MobType::Skeleton && kind != MobType::Spider) continue;
                        const float dx = entity->position.x - cavePlayer.x;
                        const float dy = entity->position.y - cavePlayer.y;
                        const float dz = entity->position.z - cavePlayer.z;
                        if (dx * dx + dy * dy + dz * dz < 48.0f * 48.0f) ++nearbyHostiles;
                    }}
                    if (nearbyHostiles < 5) {{
                        for (int attempt = 0; attempt < 30; ++attempt) {{
                            const float angle = std::uniform_real_distribution<float>(0.0f, 6.28318530718f)(naturalMobSpawnRandom);
                            const float distance = std::uniform_real_distribution<float>(12.0f, 28.0f)(naturalMobSpawnRandom);
                            const int x = static_cast<int>(std::floor(cavePlayer.x + std::cos(angle) * distance));
                            const int z = static_cast<int>(std::floor(cavePlayer.z + std::sin(angle) * distance));
                            if (!world.isChunkLoadedAt(x, z)) continue;
                            const int columnSurface = world.terrainHeightAt(x, z);
                            const int startY = static_cast<int>(std::floor(cavePlayer.y))
                                + std::uniform_int_distribution<int>(-6, 6)(naturalMobSpawnRandom);
                            // walk down from startY to the first floor: air, air above, solid below
                            int floorY = -1;
                            for (int y = startY; y > startY - 14 && y > 6; --y) {{
                                Block feet = Block::Air, head = Block::Air, below = Block::Air;
                                if (!world.tryGetBlockAtWorld(x, y, z, feet)
                                    || !world.tryGetBlockAtWorld(x, y + 1, z, head)
                                    || !world.tryGetBlockAtWorld(x, y - 1, z, below)) break;
                                if (feet == Block::Air && head == Block::Air && below != Block::Air
                                    && !isAnyWater(below) && !isAnyLava(below)) {{
                                    floorY = y;
                                    break;
                                }}
                            }}
                            if (floorY < 0 || columnSurface - floorY < 8) continue;
                            bool lit = false;
                            for (int dy = -3; dy <= 3 && !lit; ++dy) {{
                                for (int dz = -3; dz <= 3 && !lit; ++dz) {{
                                    for (int dx = -3; dx <= 3; ++dx) {{
                                        Block around = Block::Air;
                                        if (world.tryGetBlockAtWorld(x + dx, floorY + dy, z + dz, around)
                                            && blockLightEmission(around) > 0.0f) {{
                                            lit = true;
                                            break;
                                        }}
                                    }}
                                }}
                            }}
                            if (lit) continue;
                            const Vec3 spawnAt{{static_cast<float>(x) + 0.5f, static_cast<float>(floorY),
                                               static_cast<float>(z) + 0.5f}};
                            if (std::uniform_real_distribution<float>(0.0f, 1.0f)(naturalMobSpawnRandom) < 0.6f) {{
                                entityManager.spawn(std::make_unique<Skeleton>(spawnAt));
                            }} else {{
                                entityManager.spawn(std::make_unique<Zombie>(spawnAt, ZombieModel::Skin::Zombie));
                            }}
                            break;
                        }}
                    }}
                }}
            }}
        }}
'''
edit("main.cpp", "        spiderSpawnTimer -= deltaTime;\n", BLOCK + "        spiderSpawnTimer -= deltaTime;\n")

print(f"{MARK}: all {len(files)} files ok; cave sounds: {count} files in assets/audio/{rel}"
      + (" (dry run, nothing written)" if dry else ""))
if not dry:
    for key, path in files.items():
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        path.write_text(text[key], encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Rebuild: cbuild")
