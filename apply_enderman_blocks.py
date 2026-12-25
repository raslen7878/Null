#!/usr/bin/env python3
"""REDSTONE_ENDERMAN_BLOCKS: the enderman picks up and places blocks; spawn key becomes F1.

Run from the project root:   python3 apply_enderman_blocks.py [--dry-run]
Needs apply_enderman.py applied first.
  - when calm (no target) it sometimes takes a block within 2 blocks: grass, dirt, sand, red sand,
    gravel, podzol, coarse dirt, mycelium, cactus, dandelion, poppy, pumpkin, melon, TNT
  - it sometimes puts the block back down on a free spot next to it (floor, free cell)
  - the block is drawn in front of its arms (a second DroppedItems renderer in main.cpp)
  - if it dies it drops the block it carries
  - debug spawn key: F1 (was ' apostrophe)
Backups: *.before_enderman_blocks. Writes nothing unless every anchor is found.
"""
import sys
from pathlib import Path

MARK = "REDSTONE_ENDERMAN_BLOCKS"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


D = Path("src/entities/mobs/hostile/enderman")
hpp_p, cpp_p = D / "Enderman.hpp", D / "Enderman.cpp"
main_p = Path("src/main.cpp")
for p in (hpp_p, cpp_p, main_p):
    if not p.is_file():
        die(f"{p} not found. Run from the project root (apply_enderman.py first).")
texts = {p: p.read_text(encoding="utf-8") for p in (hpp_p, cpp_p, main_p)}
if MARK in texts[main_p] or MARK in texts[cpp_p]:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "REDSTONE_ENDERMAN" not in texts[main_p]:
    die("apply_enderman.py has not been applied yet.")


def rep(p, old, new, label):
    if texts[p].count(old) != 1:
        die(f"anchor not found exactly once in {p.name}: {label}")
    texts[p] = texts[p].replace(old, new, 1)


# ---- Enderman.hpp -----------------------------------------------------------------------
rep(hpp_p, "    bool teleportRandom();        // somewhere within 24 blocks\n",
    "    // REDSTONE_ENDERMAN_BLOCKS: the block in its hands (Air = none) and where to draw it.\n"
    "    Block carriedBlock() const { return carried; }\n"
    "    Vec3 carriedPosition() const;\n\n"
    "    bool teleportRandom();        // somewhere within 24 blocks\n", "hpp public")
rep(hpp_p, "    bool wantTeleport{false};\n};",
    "    bool wantTeleport{false};\n    Block carried{Block::Air};   // REDSTONE_ENDERMAN_BLOCKS\n"
    "    void tryPickUp();\n    void tryPlace();\n};", "hpp members")

# ---- Enderman.cpp -----------------------------------------------------------------------
rep(cpp_p, "    if (!died && AiMath::randomFloat() < 0.3f) wantTeleport = true;\n",
    "    if (died && carried != Block::Air) {   // REDSTONE_ENDERMAN_BLOCKS\n"
    "        pendingDrops.push_back({carried, 1});\n        carried = Block::Air;\n    }\n"
    "    if (!died && AiMath::randomFloat() < 0.3f) wantTeleport = true;\n", "onHurt")
rep(cpp_p, "void Enderman::afterPhysics(float deltaTime) {",
    '''// REDSTONE_ENDERMAN_BLOCKS
namespace {
bool endermanLikes(Block block) {
    switch (block) {
    case Block::Grass: case Block::Dirt: case Block::Sand: case Block::RedSand:
    case Block::Gravel: case Block::Podzol: case Block::CoarseDirt: case Block::Mycelium:
    case Block::Cactus: case Block::Dandelion: case Block::Poppy: case Block::Pumpkin:
    case Block::Melon: case Block::Tnt:
        return true;
    default:
        return false;
    }
}
}

Vec3 Enderman::carriedPosition() const {
    const float radians = yaw * (Pi / 180.0f);
    return {position.x + std::sin(radians) * 0.5f, position.y + 1.5f,
            position.z + std::cos(radians) * 0.5f};
}

void Enderman::tryPickUp() {
    World& level = world();
    const int x = static_cast<int>(std::floor(position.x)) + AiMath::randomInt(5) - 2;
    const int y = static_cast<int>(std::floor(position.y)) + AiMath::randomInt(3);
    const int z = static_cast<int>(std::floor(position.z)) + AiMath::randomInt(5) - 2;
    Block block = Block::Air;
    if (!level.isChunkLoadedAt(x, z) || !level.tryGetBlockAtWorld(x, y, z, block)
        || !endermanLikes(block)) {
        return;
    }
    if (level.setBlockAtWorld(x, y, z, Block::Air)) carried = block;
}

void Enderman::tryPlace() {
    World& level = world();
    const int ownX = static_cast<int>(std::floor(position.x));
    const int ownZ = static_cast<int>(std::floor(position.z));
    const int x = ownX + AiMath::randomInt(5) - 2;
    const int y = static_cast<int>(std::floor(position.y)) + AiMath::randomInt(2);
    const int z = ownZ + AiMath::randomInt(5) - 2;
    if (x == ownX && z == ownZ) return;   // never inside its own cell
    Block here = Block::Air;
    Block below = Block::Air;
    if (!level.isChunkLoadedAt(x, z) || !level.tryGetBlockAtWorld(x, y, z, here)
        || here != Block::Air || !level.tryGetBlockAtWorld(x, y - 1, z, below)
        || !level.isSolidAtBlock(x, y - 1, z)) {
        return;
    }
    if (level.setBlockAtWorld(x, y, z, carried)) carried = Block::Air;
}

void Enderman::afterPhysics(float deltaTime) {''', "afterPhysics")
rep(cpp_p, "    // Far from its target: sometimes it blinks next to it.\n",
    "    // REDSTONE_ENDERMAN_BLOCKS: calm endermen rearrange the landscape.\n"
    "    if (!hasTarget() && !dying) {\n"
    "        if (carried == Block::Air) {\n"
    "            if (AiMath::randomInt(40) == 0) tryPickUp();\n"
    "        } else if (AiMath::randomInt(500) == 0) {\n"
    "            tryPlace();\n"
    "        }\n"
    "    }\n\n"
    "    // Far from its target: sometimes it blinks next to it.\n", "ai step")

# ---- main.cpp ---------------------------------------------------------------------------
rep(main_p, "    DroppedItems droppedItems;\n",
    "    DroppedItems droppedItems;\n    DroppedItems carriedBlockRenderer;   // REDSTONE_ENDERMAN_BLOCKS: blocks in enderman hands\n",
    "droppedItems declaration")
rep(main_p, "    if (!droppedItems.initializeRenderer()) {",
    "    if (!carriedBlockRenderer.initializeRenderer()) {   // REDSTONE_ENDERMAN_BLOCKS\n"
    '        std::cerr << "Carried-block renderer unavailable\\n";\n    }\n'
    "    if (!droppedItems.initializeRenderer()) {", "initializeRenderer")
rep(main_p, "            droppedItems.draw(program, projection, view, textureAtlas, uiAtlas);\n            entityManager.draw(program);\n",
    "            droppedItems.draw(program, projection, view, textureAtlas, uiAtlas);\n"
    "            entityManager.draw(program);\n"
    "            {   // REDSTONE_ENDERMAN_BLOCKS: the block in an enderman's hands\n"
    "                bool anyCarried = false;\n"
    "                for (const auto& entity : entityManager.entities()) {\n"
    "                    if (entity->mobType() != MobType::Enderman) continue;\n"
    "                    const Enderman* enderman = static_cast<const Enderman*>(entity.get());\n"
    "                    if (enderman->carriedBlock() == Block::Air) continue;\n"
    "                    carriedBlockRenderer.spawn(enderman->carriedBlock(), enderman->carriedPosition());\n"
    "                    anyCarried = true;\n"
    "                }\n"
    "                if (anyCarried) {\n"
    "                    carriedBlockRenderer.draw(program, projection, view, textureAtlas, uiAtlas);\n"
    "                    while (!carriedBlockRenderer.items().empty()) carriedBlockRenderer.removeLast();\n"
    "                }\n"
    "            }\n", "draw")
rep(main_p, "        // REDSTONE_ENDERMAN: ' (apostrophe) puts an enderman where you look.\n",
    "        // REDSTONE_ENDERMAN: F1 puts an enderman where you look (REDSTONE_ENDERMAN_BLOCKS).\n", "key comment")
rep(main_p, "glfwGetKey(window, GLFW_KEY_APOSTROPHE) == GLFW_PRESS;\n            if (spawnEndermanKeyDown",
    "glfwGetKey(window, GLFW_KEY_F1) == GLFW_PRESS;\n            if (spawnEndermanKeyDown", "key")

if DRY:
    print(f"{MARK}: would patch {hpp_p}, {cpp_p}, {main_p}.")
    sys.exit(0)
for p, t in texts.items():
    bk = p.with_name(p.name + ".before_enderman_blocks")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. Now run cbuild. F1 spawns an enderman.")
