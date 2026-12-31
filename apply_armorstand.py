#!/usr/bin/env python3
# Armor stand: aimed piece, two hits, held item, sounds. Run from the project root.
import pathlib, sys

files = {}
def load(p):
    if p not in files:
        files[p] = pathlib.Path(p).read_text()
    return files[p]

def replace(p, old, new):
    s = load(p)
    if s.count(old) != 1:
        sys.exit(f"{p}: expected 1 match, found {s.count(old)}:\n{old}\nNothing was changed.")
    files[p] = s.replace(old, new)

M = "src/main.cpp"
if "ArmorStandHit" in load("src/MobSound.hpp"):
    sys.exit("Already applied.")

replace("src/MobSound.hpp", "    Count\n};", "    ArmorStandHit, // ARMOR_STAND\n    ArmorStandBreak,\n    Count\n};")
replace("src/SoundManager.cpp", "    case MobSound::Count:\n",
        "    case MobSound::ArmorStandHit:\n    case MobSound::ArmorStandBreak:\n        return 0.8f;\n    case MobSound::Count:\n")
replace("src/SoundManager.cpp", '        {MobSound::BatTakeoff, "entities/bat", {"takeoff.ogg"}},\n',
        '        {MobSound::BatTakeoff, "entities/bat", {"takeoff.ogg"}},\n'
        '        {MobSound::ArmorStandHit, "entities/armorstand", numberedNames("hit", 4)},\n'
        '        {MobSound::ArmorStandBreak, "entities/armorstand", numberedNames("break", 4)},\n')

replace(M, "                stand->dead = true;\n                removed = true;\n",
"""                if (!stand->handItem.empty())
                    (void)droppedItems.spawnStack(stand->handItem, spot, Vec3{0.0f, 2.0f, 0.0f},
                                                  false, 0.0f, 0.5f);
                soundManager.playMobSound(MobSound::ArmorStandBreak, spot, camera.position,
                                          camera.yaw);
                stand->dead = true;
                removed = true;
""")

start = "            if (usable && mobInFront && meleeTarget->mobType() == MobType::ArmorStand) {\n"
end = "            } else if (usable && !mobInFront && hasTarget &&\n                       held.craftItem == CraftItem::ArmorStand"
s = load(M)
if s.count(start) != 1 or s.count(end) != 1:
    sys.exit("main.cpp: armor stand right click block not found. Nothing was changed.")
block = """            if (usable && mobInFront && meleeTarget->mobType() == MobType::ArmorStand) {
                auto* stand = static_cast<ArmorStand*>(meleeTarget);
                bool changed = false;
                if (held.isArmor()) {
                    ItemStack& piece =
                        stand->armor[static_cast<std::size_t>(armorSlotFor(held.armor))];
                    if (inventory.setSlot(heldSlot, piece)) {
                        piece = held;
                        changed = true;
                    }
                } else if (held.empty()) {
                    // The height the view ray reaches on the stand picks the piece.
                    const Vec3 look = camera.forward();
                    const float flat = std::sqrt(look.x * look.x + look.z * look.z);
                    const float dx = stand->position.x - camera.position.x;
                    const float dz = stand->position.z - camera.position.z;
                    const float along = flat > 0.001f ? std::sqrt(dx * dx + dz * dz) / flat : 0.0f;
                    const float height = camera.position.y + look.y * along - stand->position.y;
                    // slots: 0 helmet, 1 chestplate, 2 leggings, 3 boots
                    const std::size_t aimed = height >= 1.5f    ? 0
                                              : height >= 0.9f  ? 1
                                              : height >= 0.35f ? 2
                                                                : 3;
                    ItemStack* piece = &stand->armor[aimed];
                    if (piece->empty() && (aimed == 1 || aimed == 2))
                        piece = &stand->handItem;
                    if (!piece->empty() && inventory.setSlot(heldSlot, *piece)) {
                        *piece = ItemStack{};
                        changed = true;
                    }
                } else if (stand->handItem.empty()) {
                    ItemStack rest = held;
                    if (--rest.count <= 0)
                        rest = ItemStack{};
                    if (inventory.setSlot(heldSlot, rest)) {
                        stand->handItem = held;
                        stand->handItem.count = 1;
                        changed = true;
                    }
                }
                if (changed)
                    ArmorStand::saveAll(worldDirectory, entityManager);
"""
files[M] = s[:s.index(start)] + block + s[s.index(end):]

replace(M, "                    (void)inventory.remove(heldSlot, 1);\n                    ArmorStand::saveAll",
        "                    (void)inventory.remove(heldSlot, 1);\n                    soundManager.playPlace(Block::Wood);\n                    ArmorStand::saveAll")

replace(M, "            entityManager.draw(program);\n",
"""            entityManager.draw(program);
            // ARMOR_STAND: the item in its hand
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::ArmorStand || entity->dead)
                    continue;
                const auto* stand = static_cast<const ArmorStand*>(entity.get());
                if (!stand->handItem.empty())
                    droppedItems.drawHeld(program, projection, view, textureAtlas, uiAtlas,
                                          stand->handItem, stand->handModel());
            }
""")

for p, text in files.items():
    path = pathlib.Path(p)
    backup = path.with_name(path.name + ".before_armorstand")
    backup.write_text(path.read_text())
    path.write_text(text)
    print("patched", p)
