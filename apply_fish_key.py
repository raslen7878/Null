#!/usr/bin/env python3
"""Adds the J key: spawns a fish in front of the player (cycles through all 15 variants).
Run from the project root. Backup: src/main.cpp.before_fish_key"""
import shutil, sys, os

path = sys.argv[1] if len(sys.argv) > 1 else "src/main.cpp"
text = open(path, encoding="utf-8").read()
if "spawnFishKeyWasDown" in text:
    print("already applied"); sys.exit(0)
shutil.copyfile(path, path + ".before_fish_key")

decl_anchor = "    bool spawnSquidKeyWasDown = false;\n"
assert decl_anchor in text, "declaration anchor not found"
text = text.replace(decl_anchor, decl_anchor
    + "    bool spawnFishKeyWasDown = false;\n"
    + "    std::size_t nextFishVariant = 0;\n", 1)

code_anchor = "        spawnSquidKeyWasDown = spawnSquidKeyDown;\n"
assert code_anchor in text, "key anchor not found"
block = r'''        // FISH_KEY: J spawns a fish in the water you look at (or 3 blocks ahead),
        // cycling Cod, Salmon, Pufferfish and the 12 tropical fish.
        const bool spawnFishKeyDown = glfwGetKey(window, GLFW_KEY_J) == GLFW_PRESS;
        if (spawnFishKeyDown && !spawnFishKeyWasDown && !inventoryOpen && !craftingOpen) {
            int fx = 0, fy = 0, fz = 0;
            bool haveSpot = false;
            const auto waterColumn = [&](int x, int y, int z) {
                Block lower = Block::Air;
                Block upper = Block::Air;
                return world.tryGetBlockAtWorld(x, y, z, lower)
                    && world.tryGetBlockAtWorld(x, y + 1, z, upper)
                    && isWaterBlock(lower) && isWaterBlock(upper);
            };
            if (hasTarget && waterColumn(target.placement.x, target.placement.y,
                                         target.placement.z)) {
                fx = target.placement.x; fy = target.placement.y; fz = target.placement.z;
                haveSpot = true;
            }
            for (int step = 2; step <= 6 && !haveSpot; ++step) {
                const Vec3 ahead = camera.position + camera.forward() * static_cast<float>(step);
                const int ax = static_cast<int>(std::floor(ahead.x));
                const int ay = static_cast<int>(std::floor(ahead.y));
                const int az = static_cast<int>(std::floor(ahead.z));
                if (waterColumn(ax, ay, az)) {
                    fx = ax; fy = ay; fz = az; haveSpot = true;
                }
            }
            if (haveSpot) {
                const auto variant = static_cast<FishModel::Variant>(nextFishVariant);
                nextFishVariant = (nextFishVariant + 1)
                    % static_cast<std::size_t>(FishModel::Variant::Count);
                entityManager.spawn(std::make_unique<Fish>(
                    Vec3{static_cast<float>(fx) + 0.5f, static_cast<float>(fy) + 0.1f,
                         static_cast<float>(fz) + 0.5f}, variant));
            } else {
                std::cerr << "J: no water in front of you - look at water\n";
            }
        }
        spawnFishKeyWasDown = spawnFishKeyDown;
'''
text = text.replace(code_anchor, code_anchor + block, 1)
open(path, "w", encoding="utf-8").write(text)
print("OK: J key added to", path)
