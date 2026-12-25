#!/usr/bin/env python3
"""Minecarts do not despawn when you walk away, and they wait while their chunk is unloaded.

Run from the project root:  python3 apply_minecart_no_despawn.py          (apply)
                            python3 apply_minecart_no_despawn.py --undo   (restore)
"""
import shutil
import sys
from pathlib import Path

SUFFIX = ".before_no_despawn"


def one(name):
    found = list(Path("src").rglob(name))
    if len(found) != 1:
        sys.exit(f"Run from the project root ({name}: {len(found)} found).")
    return found[0]


main, cart = one("main.cpp"), one("Minecart.cpp")

if "--undo" in sys.argv:
    for path in (main, cart):
        backup = Path(str(path) + SUFFIX)
        if backup.is_file():
            shutil.move(backup, path)
            path.touch()
            print("restored", path)
    sys.exit()

text = {p: p.read_text(encoding="utf-8") for p in (main, cart)}
if any("MINECART_NO_DESPAWN" in t for t in text.values()):
    sys.exit("Already applied.")

EDITS = [
    (main,
     "            const Vec3 despawnCenter = player.position();\n"
     "            for (const auto& entity : entityManager.entities()) {\n"
     "                if (entity->dead || entity->dying || entity->mobType() == MobType::LlamaSpit ||\n"
     "                    entity->mobType() == MobType::Arrow)\n",
     "            const Vec3 despawnCenter = player.position();\n"
     "            for (const auto& entity : entityManager.entities()) {\n"
     "                if (entity->dead || entity->dying || entity->mobType() == MobType::LlamaSpit ||\n"
     "                    entity->mobType() == MobType::Arrow ||\n"
     "                    entity->mobType() == MobType::Minecart)   // MINECART_NO_DESPAWN\n"),
    (cart,
     "    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);\n",
     "    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);\n"
     "    // MINECART_NO_DESPAWN: wait while the chunk under the cart is not loaded.\n"
     "    if (!world.isChunkLoadedAt(static_cast<int>(std::floor(position.x)),\n"
     "                               static_cast<int>(std::floor(position.z)))) {\n"
     "        return;\n"
     "    }\n"),
]
for path, old, new in EDITS:
    if text[path].count(old) != 1:
        sys.exit(f"{path}: code not found. Nothing was changed.")
    text[path] = text[path].replace(old, new)
for path, content in text.items():
    shutil.copy2(path, str(path) + SUFFIX)
    path.write_text(content, encoding="utf-8")
    print("patched", path)
