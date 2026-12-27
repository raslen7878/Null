#!/usr/bin/env python3
"""REDSTONE_NETHER_OBSIDIAN: the Nether gets an Obsidian block (texture, sound, placing, drop, 6 s to
mine) and the return portal's frame is built from it (the floor stays Blackstone).
Needs apply_nether_link.py applied first. Edits nether/NetherChunk.hpp, NetherTextureAtlas.hpp,
NetherSound.cpp, NetherGame.cpp, generate_atlas.py and src/main.cpp. --dry-run supported.
The texture: nether/assets/textures/block/obsidian.png, else the overworld obsidian.png
(assets/textures/blocks|block), else a generated dark-purple one. Re-run cmake / cbuild: the atlas is rebuilt."""
import sys, shutil
from pathlib import Path
MARK = "REDSTONE_NETHER_OBSIDIAN"
P = {"chunk": "nether/NetherChunk.hpp", "atlas": "nether/NetherTextureAtlas.hpp",
     "sound": "nether/NetherSound.cpp", "game": "nether/NetherGame.cpp",
     "gen": "nether/generate_atlas.py", "main": "src/main.cpp"}
paths = {k: Path(v) for k, v in P.items()}
for p in paths.values():
    if not p.exists():
        print(f"{MARK}: nothing changed. {p} not found (run from the project root)."); sys.exit(1)
T = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
if all(MARK in t for t in T.values()):
    print(f"{MARK}: already applied."); sys.exit(0)
if any(MARK in t for t in T.values()):
    print(f"{MARK}: nothing changed. partly applied; restore the .before_nether_obsidian backups first."); sys.exit(1)
if "REDSTONE_NETHER_LINK2" not in T["game"]:
    print(f"{MARK}: nothing changed. apply apply_nether_link.py first."); sys.exit(1)

def rep(k, old, new):
    c = T[k].count(old)
    if c != 1:
        print(f"{MARK}: nothing changed. anchor {old[:70]!r} found {c} times in {paths[k]} (expected 1)."); sys.exit(1)
    T[k] = T[k].replace(old, new, 1)

rep("chunk", "    LavaFall     // falling lava\n};", f"    LavaFall,    // falling lava\n    Obsidian     // {MARK}\n}};")
rep("chunk", "    if (block == Block::BlazeSpawner) return 2.5f;\n    return 0.9f;",
    f"    if (block == Block::BlazeSpawner) return 2.5f;\n    if (block == Block::Obsidian) return 6.0f;   // {MARK}\n    return 0.9f;")
rep("atlas", "    Count = LavaFrame0 + LavaFrameCount\n};",
    f"    Obsidian = LavaFrame0 + LavaFrameCount,   // {MARK}: must stay the last tile before Count\n    Count\n}};")
rep("atlas", "    case Block::BlazeSpawner: return TextureTile::SpawnerCage;",
    f"    case Block::BlazeSpawner: return TextureTile::SpawnerCage;\n    case Block::Obsidian: return TextureTile::Obsidian;   // {MARK}")
rep("sound", "    case Block::BlazeSpawner:\n        material = SoundMaterial::Stone;",
    f"    case Block::BlazeSpawner:\n    case Block::Obsidian:   // {MARK}\n        material = SoundMaterial::Stone;")
rep("game", "put(x, y, site.z, lamp ? nether::Block::Glowstone : nether::Block::Blackstone);",
    f"put(x, y, site.z, lamp ? nether::Block::Glowstone : nether::Block::Obsidian);   // {MARK}")
# generator: tile list + fallbacks
rep("gen", '       for step in range(40) ),\n)',
    f'       for step in range(40) ),\n    ("block/obsidian.png", "Obsidian"),   # {MARK}: last tile\n)')
rep("gen", "        source_path = TEXTURE_DIR / relative_path\n        if not source_path.is_file():\n            raise FileNotFoundError(f\"Missing Nether texture: {source_path}\")\n        source = png.read_rgba_png(source_path)\n",
f'''        source_path = TEXTURE_DIR / relative_path
        if relative_path == "block/obsidian.png" and not source_path.is_file():   # {MARK}
            for candidate in (ROOT / "assets/textures/blocks/obsidian.png",
                              ROOT / "assets/textures/block/obsidian.png"):
                if candidate.is_file():
                    source_path = candidate
                    break
            else:
                source_path = None
        if source_path is None:
            source = generated_obsidian()
        else:
            if not source_path.is_file():
                raise FileNotFoundError(f"Missing Nether texture: {{source_path}}")
            source = png.read_rgba_png(source_path)
''')
rep("gen", "def atlas_tools():",
f'''def generated_obsidian():   # {MARK}: used only when no obsidian.png exists anywhere
    import random
    rng = random.Random(7)
    rows = []
    for _ in range(16):
        row = bytearray()
        for _ in range(16):
            shade = rng.randint(0, 3)
            base = (20 + shade * 9, 10 + shade * 5, 38 + shade * 16)
            if rng.random() < 0.06:
                base = (60, 30, 100)
            row += bytes((*base, 255))
        rows.append(row)
    return rows


def atlas_tools():''')
# main.cpp: placing and drops
rep("main", "                    else if (held.type == Block::Blackstone)\n                        result = static_cast<int>(nether::Block::Blackstone);",
    f"                    else if (held.type == Block::Blackstone)\n                        result = static_cast<int>(nether::Block::Blackstone);\n                    else if (held.type == Block::Obsidian) // {MARK}\n                        result = static_cast<int>(nether::Block::Obsidian);")
rep("main", "                    case nether::Block::Blackstone:\n                        return droppedItems.spawnNether(Block::Blackstone, position);",
    f"                    case nether::Block::Blackstone:\n                        return droppedItems.spawnNether(Block::Blackstone, position);\n                    case nether::Block::Obsidian: // {MARK}\n                        return droppedItems.spawnNether(Block::Obsidian, position);")
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK."); sys.exit(0)
for k, p in paths.items():
    shutil.copy2(p, str(p) + ".before_nether_obsidian")
    p.write_text(T[k], encoding="utf-8")
print(f"{MARK}: done. cd build && cmake .. && cbuild (the Nether atlas is regenerated).")
