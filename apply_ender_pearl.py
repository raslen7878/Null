#!/usr/bin/env python3
"""REDSTONE_ENDER_PEARL: the ender pearl item.

Run from the project root:   python3 apply_ender_pearl.py [--dry-run]
Needs apply_enderman.py applied first. Afterwards run
    python3 assets/textures/generate_atlas.py      then      cbuild
  Inventory.hpp/.cpp   CraftItem::EnderPearl = 205 (Count 206), stack limit 16, name "Ender Pearl"
  TextureAtlas.hpp     UiTextureTile::EnderPearl (appended last)
  generate_atlas.py    next free tile from entity/ender_pearl/ender_pearl.png
  DroppedItems.hpp/cpp icon, spawnProjectile(item, pos, vel), ProjectileImpact::item
  HandRenderer.hpp     icon in the hand (skipped with a warning if its line is not found)
  main.cpp             right click throws it like a snowball; where it lands the player teleports
                       (a free spot is searched backwards along the flight), takes 5 damage, and
                       portal particles appear at both places (if apply_enderman_particles was applied)
  Enderman.cpp         an enderman drops 0-1 pearl when it dies
Backups: *.before_ender_pearl. Writes nothing unless every required anchor is found.
"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_ENDER_PEARL"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name, must=True):
    hits = [h for h in Path(".").rglob(name) if ".before" not in h.name and "build" not in h.parts]
    for h in hits:
        if h.parts[:1] == ("src",) and len(h.parts) == 2:   # prefer src/<name>
            return h
    for h in hits:
        if h.parts[:3] == ("assets", "textures", name):      # generate_atlas.py lives here
            return h
    if len(hits) > 1:   # stray copies outside src/ (backups, old folders) are ignored
        in_src = [h for h in hits if h.parts[:1] == ("src",)]
        if len(in_src) == 1:
            hits = in_src
    if len(hits) == 1:
        return hits[0]
    if must:
        listing = ", ".join(str(h) for h in hits)
        die(f"{name} not found exactly once ({len(hits)} found: {listing}). Run from the project root.")
    return None


inv_h, inv_c = find("Inventory.hpp"), find("Inventory.cpp")
atl_h, gen_p = find("TextureAtlas.hpp"), find("generate_atlas.py")
dr_h, dr_c = find("DroppedItems.hpp"), find("DroppedItems.cpp")
hand_h = find("HandRenderer.hpp", False)
main_p = find("main.cpp")
end_c = find("Enderman.cpp")
amb_h = find("AmbientParticles.hpp", False)

files = [inv_h, inv_c, atl_h, gen_p, dr_h, dr_c, main_p, end_c] + ([hand_h] if hand_h else [])
texts = {p: p.read_text(encoding="utf-8") for p in files}
if any(MARK in t for t in texts.values()) or "EnderPearl" in texts[inv_h]:
    print(f"{MARK}: already applied.")
    sys.exit(0)
have_portal = bool(amb_h) and "spawnEndermanPortal" in amb_h.read_text(encoding="utf-8")
warnings = []


def rep(p, old, new, label):
    if texts[p].count(old) != 1:
        die(f"anchor not found exactly once in {p.name}: {label}")
    texts[p] = texts[p].replace(old, new, 1)


# ---- Inventory (next free ids are detected, other items may have been appended meanwhile) ----
m_cnt = re.search(r"^([ \t]*)Count = (\d+)\n", texts[inv_h][texts[inv_h].index("enum class CraftItem"):], re.M)
if not m_cnt:
    die("Inventory.hpp: 'Count = N' of CraftItem not found.")
base = texts[inv_h].index("enum class CraftItem")
cnt_start = base + m_cnt.start()
ID = int(m_cnt.group(2))
ind = m_cnt.group(1)
texts[inv_h] = (texts[inv_h][:cnt_start] + f"{ind}EnderPearl = {ID},   // REDSTONE_ENDER_PEARL\n{ind}Count = {ID + 1}\n"
                + texts[inv_h][base + m_cnt.end():])
rep(inv_h, "inline int craftItemStackLimit(CraftItem item) {\n",
    "inline int craftItemStackLimit(CraftItem item) {\n"
    "    if (item == CraftItem::EnderPearl) return 16;   // REDSTONE_ENDER_PEARL\n", "stack limit")
rep(inv_c, '    case CraftItem::Snowball: return "Snowball";   // SNOWBALL\n',
    '    case CraftItem::Snowball: return "Snowball";   // SNOWBALL\n'
    '    case CraftItem::EnderPearl: return "Ender Pearl";   // REDSTONE_ENDER_PEARL\n', "display name")

# ---- atlas: tile index = highest PATCHED_UI_TILES index + 1 --------------------------------------
g = texts[gen_p]
blk0 = g.find("PATCHED_UI_TILES = (")
if blk0 < 0:
    die("generate_atlas.py: PATCHED_UI_TILES not found.")
blk1 = g.index("\n)\n", blk0)
entries = list(re.finditer(r"^[ \t]*\((\d+), \"[^\n]*\n", g[blk0:blk1 + 1], re.M))
if not entries:
    die("generate_atlas.py: PATCHED_UI_TILES is empty.")
TILE = max(int(e.group(1)) for e in entries) + 1
last_end = blk0 + entries[-1].end()
texts[gen_p] = (g[:last_end] + f'    ({TILE}, "entity/ender_pearl/ender_pearl.png", "Ender pearl"),   # REDSTONE_ENDER_PEARL\n'
                + g[last_end:])
m_rows = re.search(r"^UI_ROWS = (\d+)", g, re.M)
if not m_rows or int(m_rows.group(1)) * 6 <= TILE:
    die(f"generate_atlas.py: UI_ROWS too small for tile {TILE}.")
# enum: append after the last enumerator of UiTextureTile
t = texts[atl_h]
e0 = t.find("enum class UiTextureTile")
e1 = t.find("\n};", e0)
if e0 < 0 or e1 < 0:
    die("TextureAtlas.hpp: UiTextureTile enum not found.")
body = t[e0:e1]
mm = list(re.finditer(r"^([ \t]*)(\w+)(,?)([ \t]*//[^\n]*)?$", body, re.M))
if not mm:
    die("TextureAtlas.hpp: no enumerator found.")
lm = mm[-1]
start = e0 + lm.start()
texts[atl_h] = (t[:start] + f"{lm.group(1)}{lm.group(2)},{lm.group(4) or ''}\n{lm.group(1)}EnderPearl   // REDSTONE_ENDER_PEARL (tile {TILE})"
                + t[e0 + lm.end():])
warnings.append(f"Pearl tile index {TILE} (last UiTextureTile enumerator was {lm.group(2)}); "
                f"CraftItem id {ID}.")


# ---- icon mapping (indent is copied from the Snowball line) ------------------------------------
def add_icon(p, required):
    pat = re.compile(r"^([ \t]*)case CraftItem::Snowball: return static_cast<int>\(UiTextureTile::Snowball\);[^\n]*\n", re.M)
    ms = pat.findall(texts[p])
    if len(ms) != 1:
        if required:
            die(f"{p.name}: the Snowball icon line was not found exactly once.")
        warnings.append(f"{p.name}: Snowball icon line not found - the hand icon of the pearl is missing.")
        return
    texts[p] = pat.sub(lambda m: m.group(0) + f"{m.group(1)}case CraftItem::EnderPearl: return "
                       f"static_cast<int>(UiTextureTile::EnderPearl);   // REDSTONE_ENDER_PEARL\n", texts[p], 1)


add_icon(dr_c, True)
if hand_h:
    add_icon(hand_h, False)

# ---- DroppedItems -----------------------------------------------------------------------------
rep(dr_h, "    void spawnSnowballProjectile(Vec3 position, Vec3 velocity);\n",
    "    void spawnSnowballProjectile(Vec3 position, Vec3 velocity);\n"
    "    void spawnProjectile(CraftItem type, Vec3 position, Vec3 velocity);   // REDSTONE_ENDER_PEARL\n", "hpp spawn")
rep(dr_h, "        Vec3 velocity;\n    };\n    std::vector<ProjectileImpact> takeProjectileImpacts();",
    "        Vec3 velocity;\n        CraftItem item{CraftItem::Snowball};   // REDSTONE_ENDER_PEARL: what was thrown\n    };\n"
    "    std::vector<ProjectileImpact> takeProjectileImpacts();", "impact struct")
rep(dr_c, "// SNOWBALL_THROW\nvoid DroppedItems::spawnSnowballProjectile(Vec3 position, Vec3 velocity) {",
    "// REDSTONE_ENDER_PEARL\nvoid DroppedItems::spawnProjectile(CraftItem type, Vec3 position, Vec3 velocity) {\n"
    "    DroppedItem item;\n    item.craftItem = type;\n    item.count = 1;\n    item.position = position;\n"
    "    item.velocity = velocity;\n    item.pickupDelay = 1000.0f;\n    item.projectile = true;\n"
    "    dropped.push_back(item);\n}\n\n"
    "// SNOWBALL_THROW\nvoid DroppedItems::spawnSnowballProjectile(Vec3 position, Vec3 velocity) {", "cpp spawn")
old_push = "projectileImpacts.push_back({item.position, item.velocity});   // PROJECTILE_IMPACT"
if texts[dr_c].count(old_push) != 2:
    die("DroppedItems.cpp: the two projectile impact lines were not found.")
texts[dr_c] = texts[dr_c].replace(old_push,
    "projectileImpacts.push_back({item.position, item.velocity, item.craftItem});   // PROJECTILE_IMPACT")

# ---- main.cpp ---------------------------------------------------------------------------------
rep(main_p, "            const ItemStack& snowHeld = inventory.slot(snowSlot);\n"
            "            if (snowHeld.isCraftItem() && snowHeld.craftItem == CraftItem::Snowball\n",
    "            const ItemStack& snowHeld = inventory.slot(snowSlot);\n"
    "            const CraftItem thrownItem = snowHeld.craftItem;   // REDSTONE_ENDER_PEARL\n"
    "            if (snowHeld.isCraftItem()\n"
    "                && (thrownItem == CraftItem::Snowball || thrownItem == CraftItem::EnderPearl)\n", "throw condition")
rep(main_p, "                droppedItems.spawnSnowballProjectile(\n"
            "                    Vec3{camera.position.x + f.x * 0.5f, camera.position.y - 0.12f + f.y * 0.5f,",
    "                droppedItems.spawnProjectile(thrownItem,\n"
    "                    Vec3{camera.position.x + f.x * 0.5f, camera.position.y - 0.12f + f.y * 0.5f,", "throw spawn")

PORTAL_BEFORE = ("                    ambientParticles.spawnEndermanPortal(player.position(), 24);\n" if have_portal else "")
PORTAL_AFTER = ("                    ambientParticles.spawnEndermanPortal(landing, 24);\n" if have_portal else "")
PEARL = (
    "            if (impact.item == CraftItem::EnderPearl) {   // REDSTONE_ENDER_PEARL\n"
    "                // Search a free spot (2 cells high) backwards along the flight, from the impact.\n"
    "                const Vec3 flight = impact.velocity;\n"
    "                const float speed = std::sqrt(flight.x * flight.x + flight.y * flight.y + flight.z * flight.z);\n"
    "                const Vec3 back = speed > 0.001f\n"
    "                    ? Vec3{-flight.x / speed, -flight.y / speed, -flight.z / speed} : Vec3{0.0f, 0.0f, 0.0f};\n"
    "                bool found = false;\n"
    "                Vec3 landing{};\n"
    "                for (int step = 0; step <= 12 && !found; ++step) {\n"
    "                    const Vec3 p{impact.position.x + back.x * 0.25f * static_cast<float>(step),\n"
    "                                 impact.position.y + back.y * 0.25f * static_cast<float>(step),\n"
    "                                 impact.position.z + back.z * 0.25f * static_cast<float>(step)};\n"
    "                    const int cellX = static_cast<int>(std::floor(p.x));\n"
    "                    const int cellZ = static_cast<int>(std::floor(p.z));\n"
    "                    if (!world.isChunkLoadedAt(cellX, cellZ)) continue;\n"
    "                    for (int drop = 0; drop <= 1 && !found; ++drop) {\n"
    "                        const int feetY = static_cast<int>(std::floor(p.y)) - drop;\n"
    "                        if (feetY < 1) continue;\n"
    "                        if (!world.isSolidAtBlock(cellX, feetY, cellZ)\n"
    "                            && !world.isSolidAtBlock(cellX, feetY + 1, cellZ)) {\n"
    "                            landing = Vec3{p.x, static_cast<float>(feetY), p.z};\n"
    "                            found = true;\n"
    "                        }\n"
    "                    }\n"
    "                }\n"
    "                if (found) {\n"
    + PORTAL_BEFORE +
    "                    player.teleport(landing);\n"
    "                    player.syncCamera(camera);\n"
    + PORTAL_AFTER +
    "                    if (survival.damage(5.0f, inventory)) {\n"
    "                        soundManager.playGlobalSound(MobSound::PlayerHurt);\n"
    "                    }\n"
    "                }\n"
    "                continue;\n"
    "            }\n")
rep(main_p, "        for (const DroppedItems::ProjectileImpact& impact : droppedItems.takeProjectileImpacts()) {\n",
    "        for (const DroppedItems::ProjectileImpact& impact : droppedItems.takeProjectileImpacts()) {\n" + PEARL,
    "impact loop")

# ---- Enderman.cpp -------------------------------------------------------------------------------
# apply_enderman_vanilla.py already drops the pearl itself; only the older enderman needs this.
if "REDSTONE_ENDERMAN_VANILLA" not in texts[end_c]:
    rep(end_c, "#include <cmath>\n", "#include <cmath>\n#include <random>   // REDSTONE_ENDER_PEARL\n", "include")
    rep(end_c, "    // Hurt: sometimes it blinks away (done in the next AI tick, where the world is at hand).\n",
        "    if (died) {   // REDSTONE_ENDER_PEARL: 0 or 1 ender pearl\n"
        "        static std::mt19937 lootRandom{std::random_device{}()};\n"
        "        const int count = std::uniform_int_distribution<int>(0, 1)(lootRandom);\n"
        "        if (count > 0) {\n"
        "            pendingDrops.push_back({Block::Air, count, ToolType::None, 0, CraftItem::EnderPearl});\n"
        "        }\n"
        "    }\n"
        "    // Hurt: sometimes it blinks away (done in the next AI tick, where the world is at hand).\n", "drop")

if DRY:
    print(f"{MARK}: would patch " + ", ".join(str(p) for p in files)
          + f" (portal particles: {'yes' if have_portal else 'no'}).")
    for w in warnings:
        print("  warning:", w)
    sys.exit(0)
for p, t in texts.items():
    bk = p.with_name(p.name + ".before_ender_pearl")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(t, encoding="utf-8")
print(f"{MARK}: done (portal particles: {'yes' if have_portal else 'no'}). "
      "Now run: python3 assets/textures/generate_atlas.py   and   cbuild.")
for w in warnings:
    print("  warning:", w)
