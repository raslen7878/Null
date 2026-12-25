#!/usr/bin/env python3
"""REDSTONE_NOTE_DAYLIGHT (part 1): Note block + Daylight sensor (blocks, redstone logic, textures,
rendering, sound hook, clicking, drops). Inventory / recipes come in part 2.

 * Chunk.hpp: enum NoteBlockState0..+49 (note 0..24 x powered) and DaylightSensorState0..+31
   (inverted x power 0..15) appended at the END (BlockCount moved), 4 new tiles 591..594
   (note_block, daylight_detector_top/side/inverted_top), the sensor is a thin plant-like block
   (like the pressure plates: you can walk through it).
 * redstone/BlockStates.hpp + Redstone.hpp/.cpp: note block plays on a rising signal (event queue read by main),
   daylight sensor = sun level (0..15, 0 when a block covers the sky; inverted = 15 - that).
 * World.hpp/.cpp: setRedstoneSunLevel / takeRedstoneNotes, sensors of loaded chunks get registered.
 * main.cpp: sun level every frame, notes are played (needs apply_note_sound.py), right click:
   note block = next note (+ plays it), sensor = normal/inverted.
 * BlockInteraction.cpp: toggling + drops (canonical block).
 * Textures: needs assets/textures/blocks/{note_block,daylight_detector_top,daylight_detector_side,
   daylight_detector_inverted_top}.png, atlas gets as many rows as needed.
After it run:  python3 assets/textures/generate_atlas.py  then rebuild.
Needs apply_redstone_solid_power.py + apply_piston_core.py + apply_piston_render.py applied first.
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_NOTE_DAYLIGHT).
Backups: *.before_note_daylight"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_NOTE_DAYLIGHT"
DRY = "--dry-run" in sys.argv
TILES = (("note_block.png", "NoteBlockTexture", "Note block"),
         ("daylight_detector_top.png", "DaylightSensorTopTexture", "Daylight sensor top"),
         ("daylight_detector_side.png", "DaylightSensorSideTexture", "Daylight sensor side"),
         ("daylight_detector_inverted_top.png", "DaylightSensorInvertedTopTexture", "Daylight sensor inverted top"))

STATES = r'''// REDSTONE_NOTE_DAYLIGHT: note block (note 0..24 x powered) and daylight sensor (inverted x power).
inline bool isNoteBlock(Block block) {
    return block >= Block::NoteBlockState0 && block <= Block::NoteBlockStateLast;
}
inline Block noteBlockBlock(int note, bool powered) {
    const int clamped = note < 0 ? 0 : note > 24 ? 24 : note;
    return static_cast<Block>(static_cast<int>(Block::NoteBlockState0) + clamped * 2 + (powered ? 1 : 0));
}
inline int noteBlockNote(Block block) {
    return isNoteBlock(block) ? (static_cast<int>(block) - static_cast<int>(Block::NoteBlockState0)) / 2 : 0;
}
inline bool noteBlockPowered(Block block) {
    return isNoteBlock(block) && ((static_cast<int>(block) - static_cast<int>(Block::NoteBlockState0)) & 1) != 0;
}
inline bool isDaylightSensor(Block block) {
    return block >= Block::DaylightSensorState0 && block <= Block::DaylightSensorStateLast;
}
inline Block daylightSensorBlock(bool inverted, int power) {
    const int clamped = power < 0 ? 0 : power > 15 ? 15 : power;
    return static_cast<Block>(static_cast<int>(Block::DaylightSensorState0)
        + (inverted ? 16 : 0) + clamped);
}
inline int daylightSensorPower(Block block) {
    return isDaylightSensor(block)
        ? (static_cast<int>(block) - static_cast<int>(Block::DaylightSensorState0)) % 16 : 0;
}
inline bool daylightSensorInverted(Block block) {
    return isDaylightSensor(block)
        && (static_cast<int>(block) - static_cast<int>(Block::DaylightSensorState0)) >= 16;
}

'''
SOUND_HEADER = r'''#pragma once
// REDSTONE_NOTE_DAYLIGHT: which note block instrument a block underneath selects.
#include "Chunk.hpp"
#include "SoundManager.hpp"

inline int noteInstrumentFor(Block below) {
    if (below == Block::Clay) return 5;           // flute
    if (below == Block::PackedIce || below == Block::BlueIce) return 8;   // chime
    if (below == Block::IronBlock) return 10;     // iron xylophone
    if (below == Block::HayBlock) return 14;      // banjo
    if (below == Block::Pumpkin) return 12;       // didgeridoo
    SoundCategory category{};
    if (!soundCategoryForBlock(below, category)) return 0;
    switch (category) {
    case SoundCategory::Stone:
    case SoundCategory::Deepslate: return 1;      // bass drum
    case SoundCategory::Sand:
    case SoundCategory::Gravel: return 2;         // snare
    case SoundCategory::Glass: return 3;          // hat
    case SoundCategory::Wood: return 4;           // bass
    case SoundCategory::Wool: return 7;           // guitar
    case SoundCategory::Copper: return 10;        // iron xylophone
    default: return 0;                            // harp
    }
}
'''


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


# ---------------------------------------------------------------- Chunk.hpp
FIRST_TILE = [None]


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
    need(t, "PistonHeadState0", "apply_piston_core.py was not applied")
    need(t, "PistonSideTexture", "apply_piston_render.py was not applied")
    t = append_enumerators(t, "Block",
            f"    // {MARK}: note block (note 0..24 x powered) and daylight sensor (inverted x power 0..15)\n"
            "    NoteBlockState0,\n    NoteBlockStateLast = NoteBlockState0 + 49,\n"
            "    DaylightSensorState0,\n    DaylightSensorStateLast = DaylightSensorState0 + 31", "Block enum")
    m = re.search(r"static_cast<std::size_t>\(Block::(\w+)\) \+ 1;", t)
    if not m:
        raise ValueError("BlockCount: definition not found")
    t = t[:m.start()] + f"static_cast<std::size_t>(Block::DaylightSensorStateLast) + 1;   // {MARK}" + t[m.end():]
    first = count_enumerators(t, "TextureTile", "TextureTile")
    FIRST_TILE[0] = first
    names = ", ".join(n for _, n, _ in TILES)
    t = append_enumerators(t, "TextureTile", f"    // {MARK}: tiles {first}..{first + 3}\n    {names}", "TextureTile")
    t = rep(t, "        || redstone::isRedstoneButton(block) || redstone::isRedstonePressurePlate(block)\n        || isLushPlantBlock(block)",
            "        || redstone::isRedstoneButton(block) || redstone::isRedstonePressurePlate(block)\n"
            f"        || redstone::isDaylightSensor(block)   // {MARK}\n        || isLushPlantBlock(block)", "isPlantBlock")
    t = rep(t, "    static void addRedstonePressurePlate(std::vector<float>& vertices, int worldX, int y,\n"
               "                                         int worldZ, Block state);\n",
            "    static void addRedstonePressurePlate(std::vector<float>& vertices, int worldX, int y,\n"
            "                                         int worldZ, Block state);\n"
            f"    static void addDaylightSensor(std::vector<float>& vertices, int worldX, int y,\n"
            f"                                  int worldZ, Block state);   // {MARK}\n", "declaration")
    t = rep(t, "                        if (redstone::isRedstonePressurePlate(block)) {\n"
               "                            addRedstonePressurePlate(vertices, worldX, y, worldZ, block);\n"
               "                            continue;\n                        }\n",
            "                        if (redstone::isRedstonePressurePlate(block)) {\n"
            "                            addRedstonePressurePlate(vertices, worldX, y, worldZ, block);\n"
            "                            continue;\n                        }\n"
            f"                        if (redstone::isDaylightSensor(block)) {{   // {MARK}\n"
            "                            addDaylightSensor(vertices, worldX, y, worldZ, block);\n"
            "                            continue;\n                        }\n", "mesher")
    return t


# ---------------------------------------------------------------- Chunk.cpp
TEXTURE_FN = f'''    // {MARK}: note block and daylight sensor. Faces: 0 -x, 1 +x, 2 top, 3 bottom, 4 -z, 5 +z.
    if (redstone::isNoteBlock(block)) return TextureTile::NoteBlockTexture;
    if (redstone::isDaylightSensor(block)) {{
        if (face != 2) return TextureTile::DaylightSensorSideTexture;
        return redstone::daylightSensorInverted(block) ? TextureTile::DaylightSensorInvertedTopTexture
                                                       : TextureTile::DaylightSensorTopTexture;
    }}
'''

SENSOR_FN = f'''// {MARK}: daylight sensor = a 6/16 high slab with the sensor picture on top.
void Chunk::addDaylightSensor(std::vector<float>& vertices, int worldX, int y, int worldZ,
                              Block state) {{
    constexpr float height = 6.0f / 16.0f;
    constexpr float whiteTint[4][4] = {{
        {{1,1,1,0}}, {{1,1,1,0}}, {{1,1,1,0}}, {{1,1,1,0}}
    }};
    addTextureBox(vertices, worldX, y, worldZ, 0.0f, 0.0f, 0.0f, 1.0f, height, 1.0f,
                  textureForBlock(state, 0), 1.0f);
    addLodFace(vertices, static_cast<float>(worldX), static_cast<float>(y) + height,
               static_cast<float>(worldZ), static_cast<int>(BlockFace::Top),
               textureForBlock(state, 2), 1.0f, 0.015f, 1.0f, 1.0f, whiteTint);
}}

'''


def t_chunk_cpp(t):
    t = rep(t, "TextureTile Chunk::textureForBlock(Block block, int face) {\n",
            "TextureTile Chunk::textureForBlock(Block block, int face) {\n" + TEXTURE_FN, "textureForBlock")
    t = rep(t, "void Chunk::addStonecutter(std::vector<float>& vertices, int worldX, int y, int worldZ,",
            SENSOR_FN + "void Chunk::addStonecutter(std::vector<float>& vertices, int worldX, int y, int worldZ,", "addStonecutter")
    return t


# ---------------------------------------------------------------- atlas
def t_atlas_cpp(t):
    first = FIRST_TILE[0]
    entries = ",".join(f'{{{first + i},"{f}"}}' for i, (f, _, _) in enumerate(TILES))
    block = (f"    {{   // {MARK}: note block + daylight sensor textures, tiles {first}..{first + 3}\n"
             f"        static_assert(static_cast<int>(TextureTile::NoteBlockTexture) == {first}\n"
             f"                      && static_cast<int>(TextureTile::DaylightSensorInvertedTopTexture) == {first + 3},\n"
             f'                      "Tile indices must match generate_atlas.py");\n'
             f"        static_assert({first + 3} < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
             f'                      "Textures exceed the block atlas");\n'
             f"        constexpr std::array<std::pair<int, const char*>, {len(TILES)}> noteDaylightFiles{{{{\n"
             f"            {entries}\n"
             f"        }}}};\n"
             f"        for (const auto& entry : noteDaylightFiles) {{\n"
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


def need_rows():
    return -(-(FIRST_TILE[0] + 4) // 6)


def t_layout(t):
    m = re.search(r"constexpr int BlockRows = (\d+);", t)
    if not m:
        raise ValueError("TextureAtlasLayout.hpp: BlockRows not found")
    rows = max(int(m.group(1)), need_rows())
    return t[:m.start()] + f"constexpr int BlockRows = {rows};   // {MARK} (tiles through {FIRST_TILE[0] + 3})" + t[m.end():]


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
def t_states(t):
    t = rep(t, "inline bool isRedstonePlaceableItem(Block block) {",
            STATES + "inline bool isRedstonePlaceableItem(Block block) {", "BlockStates anchor")
    t = rep(t, "    return block == Block::RedstoneDust0 || block == Block::RedstoneLeverFloorXOff\n",
            "    return block == noteBlockBlock(0, false) || block == daylightSensorBlock(false, 0)   // " + MARK + "\n"
            "        || block == Block::RedstoneDust0 || block == Block::RedstoneLeverFloorXOff\n", "placeable")
    t = rep(t, "        || isRedstoneButton(block) || isRedstonePressurePlate(block);\n}",
            "        || isRedstoneButton(block) || isRedstonePressurePlate(block)\n"
            f"        || isDaylightSensor(block);   // {MARK}\n}}", "component")
    return t


# ---------------------------------------------------------------- Redstone.hpp / .cpp
def t_red_hpp(t):
    t = rep(t, "class Redstone {\npublic:\n",
            f"// {MARK}: a note block that just got a signal (read by the game, which plays the sound)\n"
            "struct NoteEvent {\n    BlockPosition position;\n    int note{0};\n};\n\nclass Redstone {\npublic:\n", "struct")
    t = rep(t, "    std::size_t queuedNeighborCount() const { return queue.size(); }\n",
            f"    // {MARK}\n"
            "    void setSunLevel(int level);   // 0..15, how bright the sky is (daylight sensors)\n"
            "    void registerDaylightSensor(const BlockPosition& position);\n"
            "    std::vector<NoteEvent> takeNoteEvents();\n"
            "    std::size_t queuedNeighborCount() const { return queue.size(); }\n", "api")
    t = rep(t, "    std::size_t deferredCount{0};\n",
            "    std::size_t deferredCount{0};\n"
            f"    // {MARK}\n"
            "    int sunLevel{0};\n"
            "    std::unordered_set<BlockPosition, PositionHash> daylightSensors;\n"
            "    std::vector<NoteEvent> noteEvents;\n", "members")
    return t


RED_API = f'''// {MARK}
void Redstone::setSunLevel(int level) {{
    level = std::max(0, std::min(15, level));
    if (level == sunLevel) return;
    sunLevel = level;
    for (const BlockPosition& sensor : daylightSensors) enqueue(sensor);
}}

void Redstone::registerDaylightSensor(const BlockPosition& position) {{
    if (daylightSensors.insert(position).second) enqueue(position);
}}

std::vector<NoteEvent> Redstone::takeNoteEvents() {{
    std::vector<NoteEvent> events;
    events.swap(noteEvents);
    return events;
}}

bool Redstone::supportsRedstone(Block block) {{'''


def logic(power_fn):
    return f'''    // {MARK}: daylight sensor
    if (!daylightSensors.empty() && !isDaylightSensor(current)) daylightSensors.erase(position);
    if (isDaylightSensor(current)) {{
        daylightSensors.insert(position);
        bool covered = false;
        for (int dy = 1; dy <= 48 && !covered; ++dy) {{
            Block above = Block::Air;
            if (!readBlock({{position.x, position.y + dy, position.z}}, above)) break;
            covered = Chunk::occludesAmbientLight(above);
        }}
        const int sky = covered ? 0 : sunLevel;
        const bool inverted = daylightSensorInverted(current);
        const Block updated = daylightSensorBlock(inverted, inverted ? 15 - sky : sky);
        if (updated != current) writeBlock(position, updated);
        return;
    }}

    // {MARK}: note block - plays once when it gets a signal
    if (isNoteBlock(current)) {{
        bool noteTriggered = false;
        for (const auto& o : NeighborOffsets) {{
            const BlockPosition np{{position.x + o[0], position.y + o[1], position.z + o[2]}};
            Block nb = Block::Air;
            if (!readBlock(np, nb)) return;
            if ({power_fn}(np, nb, position) > 0) noteTriggered = true;
        }}
        if (readFailed) return;
        if (noteTriggered != noteBlockPowered(current)) {{
            if (writeBlock(position, noteBlockBlock(noteBlockNote(current), noteTriggered))
                && noteTriggered && noteEvents.size() < 256) {{
                noteEvents.push_back({{position, noteBlockNote(current)}});
            }}
        }}
        return;
    }}

'''


def t_red_cpp(t):
    t = rep(t, "bool Redstone::supportsRedstone(Block block) {", RED_API, "api")
    t = rep(t, "    std::size_t scheduledWork = 0;\n",
            f"    // {MARK}: daylight sensors look at the sky again every 2 seconds (a roof may have changed)\n"
            "    if (!daylightSensors.empty() && ticks % 40 == 0) {\n"
            "        for (const BlockPosition& sensor : daylightSensors) enqueue(sensor);\n    }\n"
            "    std::size_t scheduledWork = 0;\n", "processTick")
    t = rep(t, "    if (isRedstonePressurePlate(block)) return pressurePlateStrength(block);\n",
            "    if (isRedstonePressurePlate(block)) return pressurePlateStrength(block);\n"
            f"    if (isDaylightSensor(block)) return daylightSensorPower(block);   // {MARK}\n", "signalStrength")
    need(t, "REDSTONE_SOLID_POWER", "apply_redstone_solid_power.py was not applied")
    fn = "powerFromAny" if "powerFromAny" in t else "powerFrom"
    t = rep(t, "    // REDSTONE_PISTON\n    if (isPistonHead(current)) {\n",
            logic(fn) + "    // REDSTONE_PISTON\n    if (isPistonHead(current)) {\n", "logic")
    return t


# ---------------------------------------------------------------- World
def t_world_hpp(t):
    return rep(t, "    bool cycleRedstoneRepeater(int worldX, int blockY, int worldZ);\n",
               "    bool cycleRedstoneRepeater(int worldX, int blockY, int worldZ);\n"
               f"    // {MARK}\n"
               "    void setRedstoneSunLevel(int level) { redstone.setSunLevel(level); }\n"
               "    std::vector<redstone::NoteEvent> takeRedstoneNotes() { return redstone.takeNoteEvents(); }\n",
               "World.hpp")


def t_world_cpp(t):
    return rep(t, "                    && redstone::isRedstoneComponent(block);\n            });\n",
               "                    && redstone::isRedstoneComponent(block);\n            });\n"
               f"        if (overrides != blockOverrides.end()) {{   // {MARK}: daylight sensors of this chunk\n"
               "            for (const auto& overrideEntry : overrides->second) {\n"
               "                if (!redstone::isDaylightSensor(overrideEntry.second)) continue;\n"
               "                const std::size_t index = overrideEntry.first;\n"
               "                redstone.registerDaylightSensor({\n"
               "                    pos.x * Chunk::Size + static_cast<int>(index % Chunk::Size),\n"
               "                    static_cast<int>(index / (Chunk::Size * Chunk::Size)),\n"
               "                    pos.z * Chunk::Size + static_cast<int>((index / Chunk::Size) % Chunk::Size)});\n"
               "            }\n        }\n", "World.cpp")


# ---------------------------------------------------------------- main.cpp
def t_main(t):
    t = rep(t, '#include "World.hpp"\n', '#include "World.hpp"\n#include "NoteBlockSound.hpp"   // ' + MARK + "\n", "include")
    t = rep(t, "        world.updateRedstone(redstoneDeltaTime, redstoneEntityCells,\n",
            f"        {{   // {MARK}: how bright the sky is, for the daylight sensors\n"
            "            const float sunHeight = std::sin((dayNight.phase() - 0.25f) * 6.28318530718f);\n"
            "            world.setRedstoneSunLevel(static_cast<int>(std::lround(\n"
            "                15.0f * std::min(1.0f, std::max(0.0f, sunHeight * 1.5f)))));\n"
            "        }\n"
            "        world.updateRedstone(redstoneDeltaTime, redstoneEntityCells,\n", "sun")
    t = rep(t, "camelSpawnTimer -= deltaTime;",
            f"{{   // {MARK}: note blocks that just got a signal\n"
            "        for (const redstone::NoteEvent& noteEvent : world.takeRedstoneNotes()) {\n"
            "            Block below = Block::Air;\n"
            "            world.tryGetBlockAtWorld(noteEvent.position.x, noteEvent.position.y - 1,\n"
            "                                     noteEvent.position.z, below);\n"
            "            const float dx = static_cast<float>(noteEvent.position.x) + 0.5f - player.position().x;\n"
            "            const float dy = static_cast<float>(noteEvent.position.y) + 0.5f - player.position().y;\n"
            "            const float dz = static_cast<float>(noteEvent.position.z) + 0.5f - player.position().z;\n"
            "            const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);\n"
            "            if (distance < 32.0f)\n"
            "                soundManager.playNote(noteInstrumentFor(below), noteEvent.note, 1.0f - distance / 32.0f);\n"
            "        }\n    }\n    camelSpawnTimer -= deltaTime;", "notes")
    t = rep(t, "            } else if (redstone::isRedstoneButton(target.blockType)\n"
               "                       || redstone::isRepeater(target.blockType)) {\n"
               "                toggleInteractiveBlock(world, target);\n",
            f"            }} else if (redstone::isNoteBlock(target.blockType)\n"
            f"                       || redstone::isDaylightSensor(target.blockType)) {{   // {MARK}\n"
            "                if (toggleInteractiveBlock(world, target) && redstone::isNoteBlock(target.blockType)) {\n"
            "                    Block tuned = Block::Air;\n"
            "                    Block below = Block::Air;\n"
            "                    world.tryGetBlockAtWorld(target.block.x, target.block.y - 1, target.block.z, below);\n"
            "                    if (world.tryGetBlockAtWorld(target.block.x, target.block.y, target.block.z, tuned)\n"
            "                        && redstone::isNoteBlock(tuned))\n"
            "                        soundManager.playNote(noteInstrumentFor(below), redstone::noteBlockNote(tuned), 1.0f);\n"
            "                }\n"
            "            } else if (redstone::isRedstoneButton(target.blockType)\n"
            "                       || redstone::isRepeater(target.blockType)) {\n"
            "                toggleInteractiveBlock(world, target);\n", "click")
    return t


# ---------------------------------------------------------------- BlockInteraction.cpp
def t_interaction(t):
    t = rep(t, "    if (redstone::isRepeater(block))\n        return world.cycleRedstoneRepeater(hit.block.x, hit.block.y, hit.block.z);\n",
            "    if (redstone::isRepeater(block))\n        return world.cycleRedstoneRepeater(hit.block.x, hit.block.y, hit.block.z);\n"
            f"    if (redstone::isNoteBlock(block))   // {MARK}: next note\n"
            "        return world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,\n"
            "            redstone::noteBlockBlock((redstone::noteBlockNote(block) + 1) % 25,\n"
            "                                     redstone::noteBlockPowered(block)));\n"
            "    if (redstone::isDaylightSensor(block))   // normal <-> inverted (the power is recomputed)\n"
            "        return world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,\n"
            "            redstone::daylightSensorBlock(!redstone::daylightSensorInverted(block),\n"
            "                                          redstone::daylightSensorPower(block)));\n", "toggle")
    t = rep(t, "            || redstone::isRedstonePressurePlate(actual)",
            "            || redstone::isRedstonePressurePlate(actual)\n"
            f"            || redstone::isDaylightSensor(actual) || redstone::isNoteBlock(actual)   /* {MARK} */", "drop list")
    t = rep(t, "            else drop = redstone::pressurePlateBlock(redstone::pressurePlateVariant(actual), 0);\n",
            "            else if (redstone::isDaylightSensor(actual)) drop = redstone::daylightSensorBlock(false, 0);\n"
            "            else if (redstone::isNoteBlock(actual)) drop = redstone::noteBlockBlock(0, false);\n"
            "            else drop = redstone::pressurePlateBlock(redstone::pressurePlateVariant(actual), 0);\n", "drop")
    return t


def main():
    plan = [(locate("Chunk.hpp", "src"), t_chunk_hpp), (locate("Chunk.cpp", "src"), t_chunk_cpp),
            (locate("BlockStates.hpp", "redstone"), t_states),
            (locate("Redstone.hpp", "redstone"), t_red_hpp), (locate("Redstone.cpp", "redstone"), t_red_cpp),
            (locate("World.hpp", "src"), t_world_hpp), (locate("World.cpp", "src"), t_world_cpp),
            (locate("main.cpp", "src"), t_main), (locate("BlockInteraction.cpp", "src"), t_interaction),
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
        die("Partly applied already - restore the *.before_note_daylight files first.")
    header = plan[0][0].parent / "NoteBlockSound.hpp"
    if header.exists():
        die(f"{header} already exists.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_note_daylight")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{'would create' if DRY else 'created'}: {header}")
    if not DRY:
        header.write_text(SOUND_HEADER, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}.\nNow run:  python3 assets/textures/generate_atlas.py  (more rows), then rebuild.\n"
          "Also needs apply_note_sound.py (playNote). Inventory/recipes: part 2.")


main()
