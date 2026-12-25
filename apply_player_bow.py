#!/usr/bin/env python3
"""apply_player_bow.py - PLAYER_BOW: a bow the player can use.

 * New item CraftItem::Bow (icon items/bow.png, appended to the enums like Bone/Arrow were).
 * Hold the right mouse button with a bow in your hand and arrows in the inventory: the bow draws
   (1 second = full power). Release: an arrow flies (full power = 9 damage, less when half drawn).
   Each shot uses one arrow. Arrows hit any mob (flash, knockback, hit sound, kill XP, the mob gets
   angry like with a sword) and stick into blocks.
 * Skeletons drop a bow now and then (1 in 12).
 * Test kit: every launch tops you up to 1 bow and 16 arrows (marker STARTER_BOW, delete it later).
 * No recipe yet (separate script) - take it from the kit or kill skeletons.

Run from the project root, after apply_skeleton.py and its follow-ups. Idempotent (marker PLAYER_BOW),
backups <file>.before_player_bow, --dry-run only checks. Afterwards: python3 generate_atlas.py, cbuild.
"""
import math
import re
import sys
from pathlib import Path

MARK = "PLAYER_BOW"
BACKUP = ".before_player_bow"
ITEMS = [("Bow", "Bow", "items/bow.png")]
STATE = {}


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "main.cpp").exists() and (c / "src" / "Inventory.hpp").exists():
            return c
    sys.exit(f"{MARK}: nothing changed. src/main.cpp not found - run from the project root.")


def locate(root, name, preferred):
    for rel in preferred:
        if (root / rel).exists():
            return root / rel
    hits = [h for h in root.rglob(name)
            if "build" not in h.parts and ".git" not in h.parts and ".before" not in h.name]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"{MARK}: nothing changed. {name}: cannot find it ({len(hits)} candidates).")


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:90]!r}")


def after(t, anchor, addition, label):
    once(t, anchor, label)
    return t.replace(anchor, anchor + addition, 1)


def before(t, anchor, addition, label):
    once(t, anchor, label)
    return t.replace(anchor, addition + anchor, 1)


def replace_once(t, old, new, label):
    once(t, old, label)
    return t.replace(old, new, 1)


def duplicate_block(text, pattern, old, new, label):
    matches = list(re.finditer(pattern, text, re.M))
    if len(matches) != 1:
        raise ValueError(f"{label}: block found {len(matches)} times (expected 1)")
    start = matches[0].start()
    i = text.index("{", start)
    depth = 0
    while True:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    end = i + 1
    return text[:end] + "\n" + text[start:end].replace(old, new) + "   // " + MARK + text[end:]


# ---------------------------------------------------------------- item plumbing
def t_inventory_hpp(t):
    start = t.index("enum class CraftItem")
    m = re.search(r"\n    Count = (\d+)\n\};", t[start:])
    if m is None:
        raise ValueError("Inventory.hpp: 'Count = N' at the end of CraftItem not found")
    number = int(m.group(1))
    lines = "".join(f"\n    {n} = {number + i},   // {MARK}" for i, (n, _, _) in enumerate(ITEMS))
    at, end = start + m.start(), start + m.end()
    return t[:at] + lines + f"\n    Count = {number + len(ITEMS)}\n}};" + t[end:]


def t_inventory_cpp(t):
    a = '    case CraftItem::SweetBerries: return "Sweet Berries";\n'
    return after(t, a, "".join(f'    case CraftItem::{n}: return "{d}";   // {MARK}\n' for n, d, _ in ITEMS),
                 "Inventory.cpp")


def enum_names(text):
    m = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", text, re.S)
    if m is None:
        raise ValueError("TextureAtlas.hpp: enum UiTextureTile not found")
    return m, [x.strip() for x in re.sub(r"//[^\n]*", "", m.group(1)).split(",") if x.strip()]


def t_atlas_hpp(t):
    m, names = enum_names(t)
    STATE["ui_cells"] = len(names) + len(ITEMS)
    group = m.group(1)
    blanked = re.sub(r"//[^\n]*", lambda x: " " * len(x.group(0)), group)
    last = list(re.finditer(r"[A-Za-z_]\w*", blanked))[-1]
    if not re.match(r"\s*,", blanked[last.end():]):
        group = group[:last.end()] + "," + group[last.end():]
    add = "".join(f"    {n},   // {MARK}\n" for n, _, _ in ITEMS)
    return t[:m.start(1)] + group + "\n" + add.rstrip("\n") + t[m.end(1):]


def t_layout(t):
    m = re.search(r"constexpr int UiRows = (\d+);", t)
    if m is None:
        raise ValueError("TextureAtlasLayout.hpp: UiRows not found")
    need = math.ceil(STATE["ui_cells"] / 6)
    if int(m.group(1)) < need:
        t = t.replace(m.group(0), f"constexpr int UiRows = {need};   // {MARK} (was {m.group(1)})", 1)
    return t


def t_atlas_cpp(t):
    b = "    return true;\n}\n\n} // namespace"
    once(t, b, "end of patchUiAtlas")
    ui = f"    // {MARK}: bow icon, by enum index. A missing file only blanks its tile.\n"
    ui += ("    struct PlayerBowIcon {\n        int tile;\n        const char* file;\n    };\n"
           "    const PlayerBowIcon playerBowIcons[] = {\n")
    for n, _, icon in ITEMS:
        ui += f'        {{static_cast<int>(UiTextureTile::{n}), "{icon.split("/", 1)[1]}"}},\n'
    ui += ("    };\n    for (const PlayerBowIcon& bowEntry : playerBowIcons) {\n"
           "        LoadedImage bowIcon;\n"
           "        const std::filesystem::path bowIconPath = directory / \"items\" / bowEntry.file;\n"
           "        if (!loadPngRgba(bowIconPath.string(), bowIcon)\n"
           "            || !copyAtlasTile(atlas, bowIcon, bowEntry.tile, TextureAtlasLayout::UiTileSize,\n"
           "                              TextureAtlasLayout::UiPadding,\n"
           "                              TextureAtlasLayout::UiColumns)) {\n"
           "            std::cerr << \"Could not add item texture '\" << bowIconPath << \"'\\n\";\n"
           "        }\n    }\n")
    return t.replace(b, ui + b, 1)


def t_dropped_cpp(t):
    a = "    case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);\n"
    return after(t, a, "".join(
        f"    case CraftItem::{n}: return static_cast<int>(UiTextureTile::{n});   // {MARK}\n"
        for n, _, _ in ITEMS), "DroppedItems.cpp")


def t_hand(t):
    a = "            case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);\n"
    return after(t, a, "".join(
        f"            case CraftItem::{n}: return static_cast<int>(UiTextureTile::{n});   // {MARK}\n"
        for n, _, _ in ITEMS), "HandRenderer.hpp")


def t_inventory_ui(t):
    for n, _, _ in ITEMS:
        t = duplicate_block(t, r"^[ \t]*if \(item == CraftItem::SweetBerries\) \{", "SweetBerries", n,
                            "InventoryUI.cpp")
    return t


# ---------------------------------------------------------------- arrow
def t_arrow_hpp(t):
    t = replace_once(t, "    Arrow(Vec3 center, Vec3 launchVelocity);",
                     f"    // {MARK}: shotByPlayer arrows ignore the player and are checked against mobs by main.\n"
                     "    Arrow(Vec3 center, Vec3 launchVelocity, bool shotByPlayer = false, float hitDamage = 0.0f);",
                     "Arrow ctor decl")
    return replace_once(
        t, "private:\n    float age{0.0f};",
        f"    // {MARK}\n"
        "    bool isPlayerShot() const { return playerShot; }\n"
        "    bool inFlight() const { return !hit && !stuck && !dead; }\n"
        "    float damage() const { return shotDamage; }\n"
        "    void impact();   // the arrow reached a mob: it disappears\n"
        "    Vec3 previousPosition{0.0f, 0.0f, 0.0f};   // where it was at the start of the last update\n\n"
        "private:\n    bool playerShot{false};\n    float shotDamage{0.0f};\n    float age{0.0f};",
        "Arrow members")


def t_arrow_cpp(t):
    t = replace_once(
        t, "Arrow::Arrow(Vec3 center, Vec3 launchVelocity)\n    : Entity(center, 0.25f, 0.25f, 1.0f) {\n    velocity = launchVelocity;\n}",
        f"Arrow::Arrow(Vec3 center, Vec3 launchVelocity, bool shotByPlayer, float hitDamage)\n"
        f"    : Entity(center, 0.25f, 0.25f, 1.0f) {{   // {MARK}\n"
        "    velocity = launchVelocity;\n    playerShot = shotByPlayer;\n    shotDamage = hitDamage;\n"
        "    previousPosition = center;\n}\n\n"
        f"void Arrow::impact() {{   // {MARK}\n"
        "    if (hit) return;\n    hit = true;\n    endAge = age;\n"
        "    pendingSounds.push_back(MobSound::BowHit);\n}", "Arrow ctor")
    t = replace_once(t, "void Arrow::update(World& world, Vec3 playerPosition, float deltaTime) {\n    age += deltaTime;",
                     "void Arrow::update(World& world, Vec3 playerPosition, float deltaTime) {\n"
                     f"    previousPosition = position;   // {MARK}\n    age += deltaTime;", "Arrow update")
    t = replace_once(t, "        if (dx * dx + dz * dz < PlayerRadius * PlayerRadius\n",
                     f"        if (!playerShot   // {MARK}\n            && dx * dx + dz * dz < PlayerRadius * PlayerRadius\n",
                     "player hit test")
    t = replace_once(t, "    if (!hit || hitTaken) return false;",
                     f"    if (playerShot || !hit || hitTaken) return false;   // {MARK}", "takeHit")
    return t


def t_skeleton_cpp(t):
    a = ("        if (arrows > 0) {\n"
         "            pendingDrops.push_back({Block::Air, arrows, ToolType::None, 0, CraftItem::Arrow});\n"
         "        }\n")
    add = (f"        if (std::uniform_int_distribution<int>(0, 11)(lootRandom) == 0) {{   // {MARK}\n"
           "            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Bow});\n"
           "        }\n")
    return after(t, a, add, "skeleton loot")


# ---------------------------------------------------------------- main.cpp
KIT = f'''    // {MARK} / STARTER_BOW: test kit - top up to 1 bow and 16 arrows (remove this block when done).
    {{
        if (inventory.count(CraftItem::Bow) < 1) inventory.add(CraftItem::Bow, 1);
        const int arrowsHave = inventory.count(CraftItem::Arrow);
        if (arrowsHave < 16) inventory.add(CraftItem::Arrow, 16 - arrowsHave);
    }}
'''

SHOOT = f'''        // {MARK}: hold the right mouse button with a bow in hand to draw it, release to shoot.
        {{
            static float bowDrawSeconds = 0.0f;
            const std::size_t bowSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& bowHeld = inventory.slot(bowSlot);
            const bool holdingBow = bowHeld.isCraftItem() && bowHeld.craftItem == CraftItem::Bow
                && bowHeld.count > 0;
            const bool bowUsable = holdingBow && !inventoryOpen && !craftingOpen
                && !worldMouseBlockedUntilRelease && inventory.count(CraftItem::Arrow) > 0;
            if (bowUsable && rightMouseDown) {{
                bowDrawSeconds = std::min(bowDrawSeconds + deltaTime, 1.0f);
            }} else {{
                if (bowUsable && bowDrawSeconds >= 0.15f) {{
                    const float drawn = bowDrawSeconds;   // vanilla: (f * f + f * 2) / 3
                    const float power = std::min(1.0f, (drawn * drawn + drawn * 2.0f) / 3.0f);
                    bool paid = false;
                    for (std::size_t arrowSlot = 0; arrowSlot < Inventory::SlotCount && !paid; ++arrowSlot) {{
                        const ItemStack& stack = inventory.slot(arrowSlot);
                        if (stack.isCraftItem() && stack.craftItem == CraftItem::Arrow && stack.count > 0) {{
                            paid = inventory.remove(arrowSlot, 1);
                        }}
                    }}
                    if (paid) {{
                        const Vec3 f = camera.forward();
                        const float speed = 40.0f * power;
                        const float shotDamage = power >= 1.0f ? 9.0f : std::ceil(6.0f * power);
                        entityManager.spawn(std::make_unique<Arrow>(
                            Vec3{{camera.position.x + f.x * 0.6f, camera.position.y - 0.1f + f.y * 0.6f,
                                 camera.position.z + f.z * 0.6f}},
                            Vec3{{f.x * speed, f.y * speed, f.z * speed}}, true, shotDamage));
                        soundManager.playGlobalSound(MobSound::BowShoot);
                    }}
                }}
                bowDrawSeconds = 0.0f;
            }}
        }}
'''

HITS = f'''        // {MARK}: arrows shot by the player hurt the first mob they pass through.
        for (const auto& shooter : entityManager.entities()) {{
            if (shooter->mobType() != MobType::Arrow) continue;
            Arrow* shot = static_cast<Arrow*>(shooter.get());
            if (!shot->isPlayerShot() || !shot->inFlight()) continue;
            Entity* struck = nullptr;
            for (const auto& other : entityManager.entities()) {{
                Entity* victim = other.get();
                if (victim == shot || victim->dying || victim->dead
                    || victim->mobType() == MobType::Arrow || victim->mobType() == MobType::LlamaSpit
                    || victim->mobType() == MobType::Frogspawn) {{
                    continue;
                }}
                const float half = victim->width * 0.5f + 0.15f;
                for (int sample = 0; sample <= 4 && struck == nullptr; ++sample) {{
                    const float u = static_cast<float>(sample) / 4.0f;
                    const float px = shot->previousPosition.x + (shot->position.x - shot->previousPosition.x) * u;
                    const float py = shot->previousPosition.y + (shot->position.y - shot->previousPosition.y) * u;
                    const float pz = shot->previousPosition.z + (shot->position.z - shot->previousPosition.z) * u;
                    if (px > victim->position.x - half && px < victim->position.x + half
                        && pz > victim->position.z - half && pz < victim->position.z + half
                        && py > victim->position.y - 0.15f && py < victim->position.y + victim->height + 0.15f) {{
                        struck = victim;
                    }}
                }}
                if (struck != nullptr) break;
            }}
            if (struck == nullptr) continue;
            const float horizontal = std::sqrt(shot->velocity.x * shot->velocity.x
                                               + shot->velocity.z * shot->velocity.z);
            const float pushX = horizontal > 0.01f ? shot->velocity.x / horizontal : 0.0f;
            const float pushZ = horizontal > 0.01f ? shot->velocity.z / horizontal : 0.0f;
            const float arrowDamage = shot->damage();
            if (arrowDamage > 2.0f) {{
                ambientParticles.spawnDamageHearts(
                    Vec3{{struck->position.x, struck->position.y + struck->height * 0.5f, struck->position.z}},
                    static_cast<int>(arrowDamage * 0.5f));
            }}
            struck->hurt(arrowDamage, {{pushX * 3.0f, 2.0f, pushZ * 3.0f}}, true);
            shot->impact();
            lastHitMob = struck;   // kill experience, like a melee hit
            lastHitWasZombie = struck->mobType() == MobType::Zombie
                || struck->mobType() == MobType::Skeleton || struck->mobType() == MobType::Creeper;
            lastHitTime = glfwGetTime();
        }}
'''


def t_main(t):
    t = before(t, "    SurvivalStats survival;\n", KIT, "starter kit")
    t = before(t, "        // WOLF_FEED (FISH_WORLD): cooked cod / cooked salmon heal a hurt wolf.\n", SHOOT, "shoot")
    a = ("            for (const ArrowLaunch& launch : arrowLaunches) {\n"
         "                entityManager.spawn(std::make_unique<Arrow>(launch.origin, launch.velocity));\n"
         "            }\n        }\n")
    t = after(t, a, HITS, "arrow hits")
    return t


FILES = [
    ("Arrow.hpp", ["src/entities/mobs/hostile/skeleton/Arrow.hpp"], t_arrow_hpp),
    ("Arrow.cpp", ["src/entities/mobs/hostile/skeleton/Arrow.cpp"], t_arrow_cpp),
    ("Skeleton.cpp", ["src/entities/mobs/hostile/skeleton/Skeleton.cpp"], t_skeleton_cpp),
    ("Inventory.hpp", ["src/Inventory.hpp"], t_inventory_hpp),
    ("Inventory.cpp", ["src/Inventory.cpp"], t_inventory_cpp),
    ("TextureAtlas.hpp", ["src/TextureAtlas.hpp"], t_atlas_hpp),
    ("TextureAtlasLayout.hpp", ["src/TextureAtlasLayout.hpp"], t_layout),
    ("TextureAtlas.cpp", ["src/TextureAtlas.cpp"], t_atlas_cpp),
    ("DroppedItems.cpp", ["src/DroppedItems.cpp"], t_dropped_cpp),
    ("HandRenderer.hpp", ["src/HandRenderer.hpp"], t_hand),
    ("InventoryUI.cpp", ["src/InventoryUI.cpp"], t_inventory_ui),
    ("main.cpp", ["src/main.cpp"], t_main),
]


def plan_generators(root, bow_index, total_cells, dry):
    """generate_atlas.py: add the bow icon (every usable copy)."""
    gens = [p for p in root.rglob("generate_atlas.py") if ".before" not in p.name and "/." not in str(p)]
    done = []
    for gen in sorted(gens, key=lambda p: len(p.parts)):
        text = gen.read_text(encoding="utf-8")
        if '"items/bow.png"' in text:
            print(f"  {gen.relative_to(root)}: already has the bow")
            continue
        start = text.find("PATCHED_UI_TILES = (")
        end = text.find("\n)\n", start) if start >= 0 else -1
        rows = re.search(r"^UI_ROWS = (\d+)([^\n]*)$", text, re.M)
        if start < 0 or end < 0 or rows is None or text.count("PATCHED_UI_TILES = (") != 1:
            print(f"  {gen.relative_to(root)}: skipped (no PATCHED_UI_TILES / UI_ROWS - an old copy?)")
            continue
        if re.search(rf"^\s*\({bow_index},", text[start:end], re.M):
            print(f"  {gen.relative_to(root)}: skipped, tile {bow_index} is already used")
            continue
        new = text[:end] + f'\n    ({bow_index}, "items/bow.png", "Bow"),   # {MARK}' + text[end:]
        need = math.ceil(total_cells / 6)
        if int(rows.group(1)) < need:
            new = new.replace(rows.group(0), f"UI_ROWS = {need}   # {MARK}{rows.group(2)}", 1)
        done.append((gen, text, new))
    return done


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    if not (root / "assets/textures/items/bow.png").exists():
        sys.exit(f"{MARK}: nothing changed. assets/textures/items/bow.png is missing.")
    plan = []
    for name, pref, fn in FILES:
        path = locate(root, name, pref)
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            print(f"  {path.relative_to(root)}: already patched")
            continue
        try:
            new = fn(old)
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {name}: {error}\nThe file was edited? Send it to me.")
        if "Bone" not in old and name == "Inventory.hpp":
            sys.exit(f"{MARK}: nothing changed. Inventory.hpp has no Bone: apply_skeleton.py first.")
        plan.append((path, old, new))
        if name == "TextureAtlas.hpp":
            _, names = enum_names(new)
            STATE["bow_index"] = names.index("Bow")
            STATE["cells"] = len(names)
    gens = []
    if "bow_index" in STATE:
        gens = plan_generators(root, STATE["bow_index"], STATE["cells"], dry)
    if not plan and not gens:
        print(f"{MARK}: already applied.")
        return
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} source file(s) and {len(gens)} generate_atlas.py would be patched.")
        return
    for path, old, new in plan + gens:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Now: python3 generate_atlas.py (where it lives), cbuild, and start the game.")
    if not gens:
        print(f"{MARK}: NOTE: no usable generate_atlas.py was updated - the bow icon in ui_atlas.png will be blank "
              "until the generator knows tile 'Bow' (the game itself still patches the icon at start).")


main()
