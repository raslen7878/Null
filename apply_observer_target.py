#!/usr/bin/env python3
"""REDSTONE_OBSERVER_TARGET (part 1): Observer + Target block (blocks, redstone logic, textures,
placement, drops, arrows hitting the target). Names / recipes come in part 2.

 * Observer: a solid block whose "eye" side looks at the cell in front of it (it faces the clicked
   side, so the eye points at you when you place it on the ground / a wall). When the block in
   front of it changes (placed, broken, a lamp switching, a door opening, dust changing...) it gives
   a 4-tick pulse (0.2 s, powered 15) out of its BACK side only: into the cell behind it (a lamp, a piston,
   a note block, dust, a repeater, or a solid block, which then powers what is next to it).
 * Target block: powered 1..15 for a moment when an arrow hits it (the closer to the middle of the
   face, the stronger). It stays powered 20 ticks after an arrow (8 ticks otherwise) and powers every
   neighbour like a redstone block does.
 * Chunk.hpp: enum ObserverState0..+11 (facing 0..5 x powered) and TargetState0..+15 appended at the END
   (BlockCount moved), 7 new 7 new tiles after the note-block ones.
 * redstone/BlockStates.hpp + Redstone.hpp/.cpp: helpers, signalToward / strongPower / dust support,
   observer pulse logic + target decay.  The observer remembers (in memory) the last block it saw in front
   of it; the first look after a reload only records it, so reloading never gives false pulses.
 * World.hpp/.cpp: hitRedstoneTarget(); observers of loaded chunks are woken up (registerWatcher).
 * Arrow.cpp: an arrow that flies into a target block calls hitRedstoneTarget.
 * BlockInteraction.cpp: observer faces the clicked side; breaking drops the plain item.
 * Textures: needs assets/textures/blocks/{observer_front,observer_back,observer_back_on,observer_side,
   observer_top,target_side,target_top}.png ; atlas gets as many rows as needed.
After it run:  python3 assets/textures/generate_atlas.py  then rebuild.
Needs apply_note_daylight_core.py applied first.
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_OBSERVER_TARGET).
Backups: *.before_observer_target"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_OBSERVER_TARGET"
DRY = "--dry-run" in sys.argv
FIRST_TILE = [None]   # computed from the enum in Chunk.hpp
TILES = (("observer_front.png", "ObserverFrontTexture", "Observer front"),
         ("observer_back.png", "ObserverBackTexture", "Observer back"),
         ("observer_back_on.png", "ObserverBackOnTexture", "Observer back (powered)"),
         ("observer_side.png", "ObserverSideTexture", "Observer side"),
         ("observer_top.png", "ObserverTopTexture", "Observer top"),
         ("target_side.png", "TargetSideTexture", "Target side"),
         ("target_top.png", "TargetTopTexture", "Target top"))


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name, folder=None):
    root = Path.cwd()
    hits = [h for h in root.rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and "nether" not in h.parts
            and (folder is None or h.parent.name.lower() == folder)]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


def need(t, text, what):
    if text not in t:
        raise ValueError(what)


def M(text):
    return text.replace("@MARK@", MARK)


# ---------------------------------------------------------------- Chunk.hpp
def enum_span(t, header, label):
    """(start of body, end index of the closing '};') of `enum class <header>`."""
    m = re.search(r"enum class " + header + r"\b[^{]*\{", t)
    if not m:
        raise ValueError(f"{label}: enum {header} not found")
    end = t.index("\n};", m.end())
    return m.end(), end


def append_enumerators(t, header, text, label):
    start, end = enum_span(t, header, label)
    body = t[start:end].rstrip()
    if not body.endswith(","):
        body += ","
    return t[:start] + body + "\n" + text + t[end:]


def count_enumerators(t, header, label):
    """The value the NEXT enumerator would get (explicit `= 548` values are followed)."""
    start, end = enum_span(t, header, label)
    body = re.sub(r"//[^\n]*", "", t[start:end])
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    value = -1
    for item in body.split(","):
        item = item.strip()
        if not item:
            continue
        if "=" in item:
            literal = item.split("=", 1)[1].strip()
            if not re.fullmatch(r"\d+", literal):
                raise ValueError(f"{label}: enumerator '{item}' has a non numeric value")
            value = int(literal)
        else:
            value += 1
    return value + 1


def t_chunk_hpp(t):
    need(t, "DaylightSensorStateLast", "apply_note_daylight_core.py was not applied")
    t = rep(t, "    DaylightSensorStateLast = DaylightSensorState0 + 31\n};",
            M("    DaylightSensorStateLast = DaylightSensorState0 + 31,\n"
              "    // @MARK@: observer (facing 0..5 x powered) and target block (power 0..15)\n"
              "    ObserverState0,\n    ObserverStateLast = ObserverState0 + 11,\n"
              "    TargetState0,\n    TargetStateLast = TargetState0 + 15\n};"), "enum")
    t = rep(t, "static_cast<std::size_t>(Block::DaylightSensorStateLast) + 1;",
            f"static_cast<std::size_t>(Block::TargetStateLast) + 1;   // {MARK}", "BlockCount")
    names = ", ".join(n for _, n, _ in TILES)
    first = count_enumerators(t, "TextureTile", "TextureTile")
    FIRST_TILE[0] = first
    t = append_enumerators(t, "TextureTile", f"    // {MARK}: tiles {first}..{first + len(TILES) - 1}\n    {names}", "TextureTile")
    return t


# ---------------------------------------------------------------- Chunk.cpp
TEXTURE_FN = M('''    // @MARK@: observer (eye / back / sides) and target block. Faces: 0 -x, 1 +x, 2 top, 3 bottom, 4 -z, 5 +z.
    if (redstone::isObserver(block)) {
        const int facing = redstone::observerFacing(block);
        if (face == facing) return TextureTile::ObserverFrontTexture;
        if (face == (facing ^ 1))
            return redstone::observerPowered(block) ? TextureTile::ObserverBackOnTexture
                                                    : TextureTile::ObserverBackTexture;
        return (face == 2 || face == 3) ? TextureTile::ObserverTopTexture : TextureTile::ObserverSideTexture;
    }
    if (redstone::isTargetBlock(block))
        return (face == 2 || face == 3) ? TextureTile::TargetTopTexture : TextureTile::TargetSideTexture;
''')


def t_chunk_cpp(t):
    return rep(t, "    if (redstone::isNoteBlock(block)) return TextureTile::NoteBlockTexture;\n",
               TEXTURE_FN + "    if (redstone::isNoteBlock(block)) return TextureTile::NoteBlockTexture;\n", "textureForBlock")


# ---------------------------------------------------------------- atlas
def t_atlas_cpp(t):
    first = FIRST_TILE[0]
    last = first + len(TILES) - 1
    entries = ",".join(f'{{{first + i},"{f}"}}' for i, (f, _, _) in enumerate(TILES))
    block = (f"    {{   // {MARK}: observer + target textures, tiles {first}..{last}\n"
             f"        static_assert(static_cast<int>(TextureTile::ObserverFrontTexture) == {first}\n"
             f"                      && static_cast<int>(TextureTile::TargetTopTexture) == {last},\n"
             f'                      "Tile indices must match generate_atlas.py");\n'
             f"        static_assert({last} < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
             f'                      "Textures exceed the block atlas");\n'
             f"        constexpr std::array<std::pair<int, const char*>, {len(TILES)}> observerTargetFiles{{{{\n"
             f"            {entries}\n"
             f"        }}}};\n"
             f"        for (const auto& entry : observerTargetFiles) {{\n"
             f"            LoadedImage tile;\n"
             f"            const auto path = directory / entry.second;\n"
             f"            if (!loadPngRgba(path.string(), tile)\n"
             f"                || !copyAtlasTile(atlas, tile, entry.first, TextureAtlasLayout::BlockTileSize,\n"
             f"                                  TextureAtlasLayout::BlockPadding,\n"
             f"                                  TextureAtlasLayout::BlockColumns)) {{\n"
             f"                std::cerr << \"Could not add block texture '\" << path << \"'\\n\";\n"
             f"            }}\n"
             f"        }}\n"
             f"    }}\n")
    return rep(t, "    return true;\n}\n\nbool patchUiAtlas(", block + "    return true;\n}\n\nbool patchUiAtlas(",
               "TextureAtlas.cpp patchBlockAtlas end")


def t_layout(t):
    m = re.search(r"constexpr int BlockRows = (\d+);", t)
    if not m:
        raise ValueError("TextureAtlasLayout.hpp: BlockRows not found")
    rows = max(int(m.group(1)), need_rows())
    return t[:m.start()] + f"constexpr int BlockRows = {rows};   // {MARK} (tiles through {FIRST_TILE[0] + len(TILES) - 1})" + t[m.end():]


def need_rows():
    return -(-(FIRST_TILE[0] + len(TILES)) // 6)


def t_generator(t):
    rows = re.search(r"^BLOCK_ROWS = (\d+)", t, re.M)
    if not rows:
        raise ValueError("generate_atlas.py: BLOCK_ROWS not found")
    t = t[:rows.start()] + f"BLOCK_ROWS = {max(int(rows.group(1)), need_rows())}   # {MARK}" + t[rows.end():]
    last = None
    for m in re.finditer(r'^    \((\d+), "blocks/[^\n]*\),[^\n]*\n', t, re.M):
        last = m
    if last is None:
        raise ValueError("generate_atlas.py: block tile tuples not found")
    if int(last.group(1)) >= FIRST_TILE[0]:
        raise ValueError(f"generate_atlas.py: tile {last.group(1)} is already >= {FIRST_TILE[0]} (enum and generator disagree)")
    lines = f"    # {MARK}\n" + "".join(f'    ({FIRST_TILE[0] + i}, "blocks/{f}", "{label}"),\n' for i, (f, _, label) in enumerate(TILES))
    return t[:last.end()] + lines + t[last.end():]


# ---------------------------------------------------------------- BlockStates.hpp
STATES = M('''// @MARK@: observer (facing x powered) and target block (power 0..15).
// Observer facing = the side its eye looks at: 0 -x, 1 +x, 2 up, 3 down, 4 -z, 5 +z (same numbers as block faces).
// Its output comes out of the opposite side (the back).
inline bool isObserver(Block block) {
    return block >= Block::ObserverState0 && block <= Block::ObserverStateLast;
}
inline Block observerBlock(int facing, bool powered) {
    const int clamped = facing < 0 ? 0 : facing > 5 ? 5 : facing;
    return static_cast<Block>(static_cast<int>(Block::ObserverState0) + clamped * 2 + (powered ? 1 : 0));
}
inline int observerFacing(Block block) {
    return isObserver(block) ? (static_cast<int>(block) - static_cast<int>(Block::ObserverState0)) / 2 : 0;
}
inline bool observerPowered(Block block) {
    return isObserver(block) && ((static_cast<int>(block) - static_cast<int>(Block::ObserverState0)) & 1) != 0;
}
inline void observerDirection(int facing, int& dx, int& dy, int& dz) {
    static constexpr int table[6][3] = {{-1, 0, 0}, {1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, -1}, {0, 0, 1}};
    const int index = facing < 0 ? 0 : facing > 5 ? 5 : facing;
    dx = table[index][0];
    dy = table[index][1];
    dz = table[index][2];
}
inline bool isTargetBlock(Block block) {
    return block >= Block::TargetState0 && block <= Block::TargetStateLast;
}
inline Block targetBlock(int power) {
    const int clamped = power < 0 ? 0 : power > 15 ? 15 : power;
    return static_cast<Block>(static_cast<int>(Block::TargetState0) + clamped);
}
inline int targetPower(Block block) {
    return isTargetBlock(block) ? static_cast<int>(block) - static_cast<int>(Block::TargetState0) : 0;
}

''')


def t_states(t):
    need(t, "isDaylightSensor", "apply_note_daylight_core.py was not applied")
    t = rep(t, "inline bool isRedstonePlaceableItem(Block block) {",
            STATES + "inline bool isRedstonePlaceableItem(Block block) {", "BlockStates anchor")
    t = rep(t, "        || isDaylightSensor(block);   // REDSTONE_NOTE_DAYLIGHT\n}",
            "        || isDaylightSensor(block)   // REDSTONE_NOTE_DAYLIGHT\n"
            f"        || isObserver(block);   // {MARK}\n}}", "component")
    return t


# ---------------------------------------------------------------- Redstone.hpp / .cpp
def t_red_hpp(t):
    need(t, "takeNoteEvents", "apply_note_daylight_core.py was not applied")
    t = rep(t, "    std::vector<NoteEvent> takeNoteEvents();\n",
            "    std::vector<NoteEvent> takeNoteEvents();\n"
            f"    // {MARK}: called for every saved block of a freshly loaded chunk (wakes observers / sensors)\n"
            "    void registerWatcher(Block block, const BlockPosition& position);\n", "api")
    t = rep(t, "    std::vector<NoteEvent> noteEvents;\n",
            "    std::vector<NoteEvent> noteEvents;\n"
            f"    // {MARK}: the block each observer saw last time (memory only)\n"
            "    std::unordered_map<BlockPosition, Block, PositionHash> observerSeen;\n"
            "    bool hasScheduled(const BlockPosition& position) const;\n", "members")
    return t


RED_API = M('''// @MARK@
void Redstone::registerWatcher(Block block, const BlockPosition& position) {
    if (isDaylightSensor(block)) registerDaylightSensor(position);
    else if (isObserver(block)) enqueue(position);
}

bool Redstone::hasScheduled(const BlockPosition& position) const {
    return std::any_of(scheduled.begin(), scheduled.end(),
                       [&](const ScheduledBlock& task) { return task.position == position; });
}

bool Redstone::supportsRedstone(Block block) {''')

OBSERVER_LOGIC = M('''    // @MARK@: observer - a short pulse out of its back when the block in front of it changes
    if (!observerSeen.empty() && !isObserver(current)) observerSeen.erase(position);
    if (isObserver(current)) {
        const int observerFace = observerFacing(current);
        int odx = 0, ody = 0, odz = 0;
        observerDirection(observerFace, odx, ody, odz);
        Block watched = Block::Air;
        if (readBlock({position.x + odx, position.y + ody, position.z + odz}, watched)) {
            if (observerPowered(current)) {
                // the pulse ends by itself (after a reload the schedule is gone, so make a new one)
                if (!hasScheduled(position))
                    scheduleBlockUpdate(position, 4, current, observerBlock(observerFace, false));
            } else {
                const auto seen = observerSeen.find(position);
                if (seen == observerSeen.end()) {
                    observerSeen[position] = watched;   // first look: only remember
                } else if (seen->second != watched) {
                    seen->second = watched;
                    const Block pulse = observerBlock(observerFace, true);
                    if (writeBlock(position, pulse)) scheduleBlockUpdate(position, 4, pulse, current);
                }
            }
        }
    }

    // @MARK@: target block - a hit powers it for a while (World::hitRedstoneTarget schedules the end;
    // after a reload the schedule is gone, so a powered target is given 8 more ticks)
    if (isTargetBlock(current) && targetPower(current) > 0 && !hasScheduled(position))
        scheduleBlockUpdate(position, 8, current, targetBlock(0));

''')


def t_red_cpp(t):
    need(t, "REDSTONE_NOTE_DAYLIGHT", "apply_note_daylight_core.py was not applied")
    t = rep(t, "bool Redstone::supportsRedstone(Block block) {", RED_API, "api")
    t = rep(t, "    if (isDaylightSensor(block)) return daylightSensorPower(block);   // REDSTONE_NOTE_DAYLIGHT\n",
            "    if (isDaylightSensor(block)) return daylightSensorPower(block);   // REDSTONE_NOTE_DAYLIGHT\n"
            f"    if (isTargetBlock(block)) return targetPower(block);   // {MARK}\n", "signalStrength")
    t = rep(t, "    if (isRedstoneTorch(block)) {\n        int sx = 0, sy = 0, sz = 0;\n"
               "        const TorchMount mount = redstoneTorchMount(block);\n",
            M("    if (isObserver(block)) {   // @MARK@: only the cell behind the observer gets the signal\n"
              "        if (!observerPowered(block)) return 0;\n"
              "        int dx = 0, dy = 0, dz = 0;\n"
              "        observerDirection(observerFacing(block), dx, dy, dz);\n"
              "        return target == BlockPosition{source.x - dx, source.y - dy, source.z - dz}\n"
              "            ? RedstoneSignalMax : 0;\n"
              "    }\n")
            + "    if (isRedstoneTorch(block)) {\n        int sx = 0, sy = 0, sz = 0;\n"
              "        const TorchMount mount = redstoneTorchMount(block);\n", "signalToward")
    t = rep(t, "            } else if (isRepeater(sb) && repeaterPowered(sb)) {\n"
               "                if (signalToward(sb, src, solid) > 0) return RedstoneSignalMax;\n",
            "            } else if (isRepeater(sb) && repeaterPowered(sb)) {\n"
            "                if (signalToward(sb, src, solid) > 0) return RedstoneSignalMax;\n"
            f"            }} else if (isObserver(sb) && observerPowered(sb)) {{   // {MARK}\n"
            "                if (signalToward(sb, src, solid) > 0) return RedstoneSignalMax;\n", "strongPower")
    t = rep(t, "                if (supportsRedstone(under) && strongPower({cell.x, cell.y - 1, cell.z}) > 0)\n"
               "                    strength = RedstoneSignalMax;\n",
            "                if (supportsRedstone(under) && strongPower({cell.x, cell.y - 1, cell.z}) > 0)\n"
            "                    strength = RedstoneSignalMax;\n"
            f"                // {MARK}: an observer under the dust pointing at it, or a powered target\n"
            "                if ((isObserver(under) && signalToward(under, {cell.x, cell.y - 1, cell.z}, cell) > 0)\n"
            "                    || (isTargetBlock(under) && targetPower(under) > 0))\n"
            "                    strength = RedstoneSignalMax;\n", "dust under")
    t = rep(t, "    // REDSTONE_PISTON\n    if (isPistonHead(current)) {\n",
            OBSERVER_LOGIC + "    // REDSTONE_PISTON\n    if (isPistonHead(current)) {\n", "logic")
    return t


# ---------------------------------------------------------------- World
def t_world_hpp(t):
    return rep(t, "    std::vector<redstone::NoteEvent> takeRedstoneNotes() { return redstone.takeNoteEvents(); }\n",
               "    std::vector<redstone::NoteEvent> takeRedstoneNotes() { return redstone.takeNoteEvents(); }\n"
               f"    // {MARK}: an arrow (or anything else) hit a target block; power 1..15 for holdTicks ticks\n"
               "    bool hitRedstoneTarget(int worldX, int blockY, int worldZ, int power, int holdTicks);\n",
               "World.hpp")


WORLD_FN = M('''// @MARK@
bool World::hitRedstoneTarget(int worldX, int blockY, int worldZ, int power, int holdTicks) {
    Block block = Block::Air;
    if (!tryGetBlockAtWorld(worldX, blockY, worldZ, block) || !redstone::isTargetBlock(block)) return false;
    const Block hit = redstone::targetBlock(std::max(1, std::min(15, power)));
    setBlockAtWorld(worldX, blockY, worldZ, hit);   // (false when it already had that power)
    redstone.scheduleBlockUpdate({worldX, blockY, worldZ}, static_cast<std::uint64_t>(std::max(1, holdTicks)),
                                 hit, redstone::targetBlock(0));
    return true;
}

bool World::setTransientBlockAtWorld(int worldX, int blockY, int worldZ, Block block) {''')


def t_world_cpp(t):
    need(t, "registerDaylightSensor", "apply_note_daylight_core.py was not applied")
    t = rep(t, "                if (!redstone::isDaylightSensor(overrideEntry.second)) continue;\n",
            "                if (!redstone::isDaylightSensor(overrideEntry.second)\n"
            f"                    && !redstone::isObserver(overrideEntry.second)) continue;   // {MARK}\n", "register 1")
    t = rep(t, "                redstone.registerDaylightSensor({\n",
            "                redstone.registerWatcher(overrideEntry.second, {\n", "register 2")
    t = rep(t, "bool World::setTransientBlockAtWorld(int worldX, int blockY, int worldZ, Block block) {", WORLD_FN,
            "World.cpp function")
    return t


# ---------------------------------------------------------------- Arrow.cpp
ARROW_HIT = M('''        // @MARK@: an arrow that flies into a target block powers it (more power near the middle of the face)
        if (redstone::isTargetBlock(hitBlock)) {
            const float offsetX = std::fabs(next.x - (static_cast<float>(blockX) + 0.5f));
            const float offsetY = std::fabs(next.y - (static_cast<float>(blockY) + 0.5f));
            const float offsetZ = std::fabs(next.z - (static_cast<float>(blockZ) + 0.5f));
            float fromCenter = 0.0f;   // distance from the middle of the face it came through
            if (offsetX >= offsetY && offsetX >= offsetZ) fromCenter = std::max(offsetY, offsetZ);
            else if (offsetY >= offsetZ) fromCenter = std::max(offsetX, offsetZ);
            else fromCenter = std::max(offsetX, offsetY);
            const int targetPowerHit = std::max(1, std::min(15,
                static_cast<int>(std::ceil(15.0f * (1.0f - fromCenter / 0.5f)))));
            position = next;
            world.hitRedstoneTarget(blockX, blockY, blockZ, targetPowerHit, 20);
            stuck = true;
            endAge = age;
            pendingSounds.push_back(MobSound::BowHit);
            return;
        }
''')


def t_arrow(t):
    return rep(t, "        if (world.isSolidAtBlock(static_cast<int>(std::floor(next.x)),\n"
                  "                                 blockY, blockZ)) {\n",
               ARROW_HIT + "        if (world.isSolidAtBlock(static_cast<int>(std::floor(next.x)),\n"
                           "                                 blockY, blockZ)) {\n", "Arrow.cpp")


# ---------------------------------------------------------------- BlockInteraction.cpp
def t_interaction(t):
    need(t, "REDSTONE_NOTE_DAYLIGHT", "apply_note_daylight_core.py was not applied")
    t = rep(t, "            || redstone::isDaylightSensor(actual) || redstone::isNoteBlock(actual)   /* REDSTONE_NOTE_DAYLIGHT */\n",
            "            || redstone::isDaylightSensor(actual) || redstone::isNoteBlock(actual)   /* REDSTONE_NOTE_DAYLIGHT */\n"
            f"            || redstone::isObserver(actual) || redstone::isTargetBlock(actual)   /* {MARK} */\n", "drop list")
    t = rep(t, "            else if (redstone::isNoteBlock(actual)) drop = redstone::noteBlockBlock(0, false);\n",
            "            else if (redstone::isNoteBlock(actual)) drop = redstone::noteBlockBlock(0, false);\n"
            f"            else if (redstone::isObserver(actual)) drop = redstone::observerBlock(0, false);   // {MARK}\n"
            "            else if (redstone::isTargetBlock(actual)) drop = redstone::targetBlock(0);\n", "drop")
    t = rep(t, "    if (placementBlock == Block::Kelp\n",
            f"    // {MARK}: the observer's eye looks at the clicked side (face order: -x +x top bottom -z +z)\n"
            "    if (redstone::isObserver(placementBlock))\n"
            "        placementBlock = redstone::observerBlock(static_cast<int>(hit.face), false);\n"
            "    if (placementBlock == Block::Kelp\n", "placement")
    return t


def main():
    plan = [(locate("Chunk.hpp", "src"), t_chunk_hpp), (locate("Chunk.cpp", "src"), t_chunk_cpp),
            (locate("BlockStates.hpp", "redstone"), t_states),
            (locate("Redstone.hpp", "redstone"), t_red_hpp), (locate("Redstone.cpp", "redstone"), t_red_cpp),
            (locate("World.hpp", "src"), t_world_hpp), (locate("World.cpp", "src"), t_world_cpp),
            (locate("Arrow.cpp", "skeleton"), t_arrow),
            (locate("BlockInteraction.cpp", "src"), t_interaction),
            (locate("TextureAtlas.cpp", "src"), t_atlas_cpp), (locate("TextureAtlasLayout.hpp", "src"), t_layout),
            (locate("generate_atlas.py", "textures"), t_generator)]
    blocks = Path.cwd() / "assets" / "textures" / "blocks"
    missing = [f for f, _, _ in TILES if not (blocks / f).exists()]
    if missing:
        die(f"missing pictures in {blocks}: {', '.join(missing)}")
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        die("Partly applied already - restore the *.before_observer_target files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_observer_target")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}.\n"
          f"Now run:  python3 assets/textures/generate_atlas.py  (more rows), then rebuild.\n"
          "Names / recipes: apply_observer_target_items.py")


main()
