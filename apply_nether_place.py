#!/usr/bin/env python3
"""NETHER_PLACE: placing blocks inside the Nether (right click).
 * Right click on a block puts the block you hold in the hotbar on the face you aim at. One item is consumed.
 * Blocks that exist in BOTH worlds can be placed: Netherrack and Gravel (the Nether has no other overworld blocks;
   extend the two `if` lines in main.cpp when you add more shared blocks).
 * Not placed inside the player's body, outside loaded chunks, or on something that is not air / a plant.
 * The changed chunk (and its neighbour on a chunk border) is rebuilt; the chunk is marked edited so it is kept.
Adds one more optional callback to nether::runGame (works with the other nether scripts, any order).
Run from the project root. Options: --dry-run. Idempotent (marker NETHER_PLACE), backups *.before_nether_place."""
import sys
from pathlib import Path

MARK = "NETHER_PLACE"
BACKUP = ".before_nether_place"
PARAM_TYPE = "const std::function<int(bool)>&"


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


files = {"NetherGame.hpp": find("NetherGame.hpp", "damageSharedPlayer"),
         "NetherGame.cpp": find("NetherGame.cpp", "damageSharedPlayer"),
         "main.cpp": root / "src" / "main.cpp"}
text = {k: p.read_text(encoding="utf-8") for k, p in files.items()}
if any(MARK in t for t in text.values()):
    die("already applied.")


def edit(key, old, new):
    n = text[key].count(old)
    if n != 1:
        die(f"{key}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    text[key] = text[key].replace(old, new)


def add_param(key, start_marker, end_marker, param):
    t = text[key]
    if t.count(start_marker) != 1:
        die(f"{key}: {start_marker!r} found {t.count(start_marker)} times (expected 1).")
    s = t.index(start_marker)
    e = t.find(end_marker, s)
    if e < 0:
        die(f"{key}: end of the runGame parameter list not found.")
    text[key] = t[:e] + param + t[e:]


add_param("NetherGame.hpp", "int runGame(", ");", f",\n            {PARAM_TYPE} sharedPlaceBlock = {{}}")
add_param("NetherGame.cpp", "int nether::runGame(", ") {", f",\n                    {PARAM_TYPE} sharedPlaceBlock")

edit("NetherGame.cpp", "        if (failed) break;\n\n        int crackStage = -1;\n",
     "        if (failed) break;\n\n"
     f"        {{   // {MARK}\n"
     "            static bool previousPlaceButton = false;\n"
     "            const bool placeButtonDown = !inventoryOpen\n"
     "                && glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS;\n"
     "            if (placeButtonDown && !previousPlaceButton && sharedPlaceBlock && hasAimedBlock\n"
     "                && sharedPlaceBlock(false) >= 0) {\n"
     "                // walk the same ray again: the last cell before the targeted block is the one to fill\n"
     "                BlockTarget placeCell{aimedBlock.x, aimedBlock.y, aimedBlock.z};\n"
     "                bool haveCell = false;\n"
     "                for (int stepIndex = 0; stepIndex <= 240; ++stepIndex) {\n"
     "                    const float distance = static_cast<float>(stepIndex) * 0.025f;\n"
     "                    const BlockTarget cell{\n"
     "                        static_cast<int>(std::floor(eye.x + viewDirection.x * distance)),\n"
     "                        static_cast<int>(std::floor(eye.y + viewDirection.y * distance)),\n"
     "                        static_cast<int>(std::floor(eye.z + viewDirection.z * distance))};\n"
     "                    if (cell == aimedBlock) break;\n"
     "                    placeCell = cell;\n"
     "                    haveCell = true;\n"
     "                }\n"
     "                const int touching = std::abs(placeCell.x - aimedBlock.x)\n"
     "                    + std::abs(placeCell.y - aimedBlock.y) + std::abs(placeCell.z - aimedBlock.z);\n"
     "                const nether::Vec3 bodyFeet = player.position();\n"
     "                const bool overlapsBody =\n"
     "                    static_cast<float>(placeCell.x) + 1.0f > bodyFeet.x - nether::Player::Width * 0.5f\n"
     "                    && static_cast<float>(placeCell.x) < bodyFeet.x + nether::Player::Width * 0.5f\n"
     "                    && static_cast<float>(placeCell.y) + 1.0f > bodyFeet.y\n"
     "                    && static_cast<float>(placeCell.y) < bodyFeet.y + nether::Player::Height\n"
     "                    && static_cast<float>(placeCell.z) + 1.0f > bodyFeet.z - nether::Player::Width * 0.5f\n"
     "                    && static_cast<float>(placeCell.z) < bodyFeet.z + nether::Player::Width * 0.5f;\n"
     "                if (haveCell && touching == 1 && !overlapsBody\n"
     "                    && placeCell.y >= 0 && placeCell.y < nether::Chunk::Height) {\n"
     "                    const nether::Block existing = blockAt(chunks, placeCell.x, placeCell.y, placeCell.z);\n"
     "                    const int placeChunkX = floorDivide(placeCell.x, nether::Chunk::Size);\n"
     "                    const int placeChunkZ = floorDivide(placeCell.z, nether::Chunk::Size);\n"
     "                    const auto placeIt = chunks.find({placeChunkX, placeChunkZ});\n"
     "                    if ((existing == nether::Block::Air || nether::isPlant(existing))\n"
     "                        && placeIt != chunks.end()) {\n"
     "                        const int placed = sharedPlaceBlock(true);   // takes one item from the hotbar\n"
     "                        const int placeLocalX = placeCell.x - placeChunkX * nether::Chunk::Size;\n"
     "                        const int placeLocalZ = placeCell.z - placeChunkZ * nether::Chunk::Size;\n"
     "                        if (placed >= 0 && placeIt->second.data->set(\n"
     "                                placeLocalX, placeCell.y, placeLocalZ, static_cast<nether::Block>(placed))) {\n"
     "                            blockSounds.playBreak(static_cast<nether::Block>(placed));\n"
     "                            placeIt->second.edited = true;\n"
     "                            const ChunkPosition affectedPlace[5] = {\n"
     "                                {placeChunkX, placeChunkZ}, {placeChunkX - 1, placeChunkZ},\n"
     "                                {placeChunkX + 1, placeChunkZ}, {placeChunkX, placeChunkZ - 1},\n"
     "                                {placeChunkX, placeChunkZ + 1}};\n"
     "                            for (int index = 0; index < 5; ++index) {\n"
     "                                if (index == 1 && placeLocalX != 0) continue;\n"
     "                                if (index == 2 && placeLocalX != nether::Chunk::Size - 1) continue;\n"
     "                                if (index == 3 && placeLocalZ != 0) continue;\n"
     "                                if (index == 4 && placeLocalZ != nether::Chunk::Size - 1) continue;\n"
     "                                const auto target = chunks.find(affectedPlace[index]);\n"
     "                                if (target == chunks.end()) continue;\n"
     "                                const auto vertices = buildChunkVertices(\n"
     "                                    chunks, affectedPlace[index].x, affectedPlace[index].z);\n"
     "                                if (!uploadChunk(target->second, vertices)) {\n"
     "                                    std::cerr << \"Could not update Nether chunk after placing\\n\";\n"
     "                                    failed = true;\n"
     "                                    break;\n"
     "                                }\n"
     "                            }\n"
     "                        }\n"
     "                    }\n"
     "                }\n"
     "            }\n"
     "            previousPlaceButton = placeButtonDown;\n"
     "        }\n"
     "        if (failed) break;\n\n"
     "        int crackStage = -1;\n")

edit("main.cpp", "                const int netherResult = nether::runGame(\n",
     f"                const auto sharedPlaceBlock = [&](bool consume) -> int {{   // {MARK}\n"
     "                    const ItemStack& held = inventory.selectedStack();\n"
     "                    if (held.empty() || held.isCraftItem() || held.isTool() || held.isArmor()) return -1;\n"
     "                    int result = -1;\n"
     "                    if (held.type == Block::Netherrack) result = static_cast<int>(nether::Block::Netherrack);\n"
     "                    else if (held.type == Block::Gravel) result = static_cast<int>(nether::Block::Gravel);\n"
     "                    if (result < 0) return -1;\n"
     "                    if (consume && !inventory.remove(Inventory::MainSlotCount + inventory.selectedHotbar(), 1)) {\n"
     "                        return -1;\n"
     "                    }\n"
     "                    return result;\n"
     "                };\n"
     "                const int netherResult = nether::runGame(\n")
add_param("main.cpp", "nether::runGame(", ");", ", sharedPlaceBlock")

if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK ({len(files)} files)")
    sys.exit(0)
for key, path in files.items():
    backup = path.with_name(path.name + BACKUP)
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(text[key], encoding="utf-8")
    print(f"  {path.relative_to(root)}: patched")
print(f"{MARK}: done. Rebuild: cbuild")
