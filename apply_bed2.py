#!/usr/bin/env python3
"""apply_bed2.py - bed part 2: sleeping.  Needs apply_bed1.py first.

  * Right click a bed:
      - in the day      -> "You can only sleep at night"
      - monsters within 8 blocks (zombie, spider, creeper)
                        -> "You may not rest now, there are monsters nearby"
      - otherwise       -> the screen fades to black (1.5 s), the time jumps to the
                           morning, and the screen fades back in (1.5 s).
  * You cannot walk while the screen fades.
Edits: DayNightCycle.hpp/.cpp, InventoryUI.hpp/.cpp, main.cpp.
Not included: a respawn point (your game has no death/respawn screen yet).

Run from the project root:
    python3 apply_bed2.py --dry-run
    python3 apply_bed2.py
Backups: <name>.before_bed2.  Nothing is written unless ALL anchors are found.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

TAG = "before_bed2"


class Edit:
    def __init__(self, label, find, replace, marker, regex=False, append=False):
        self.label, self.find, self.replace = label, find, replace
        self.marker, self.regex, self.append = marker, regex, append


def lit(label, find, replace, marker):
    return Edit(label, find, replace, marker)


def rx(label, pattern, replace, marker):
    return Edit(label, pattern, replace, marker, regex=True)


def app(label, text, marker):
    return Edit(label, None, text, marker, append=True)


OVERLAY = '''

// BED: full-screen black fade while sleeping, and a one-line message.
void InventoryUI::drawSleepOverlay(int width, int height, float fade, const char* message) {
    if (width <= 0 || height <= 0 || program == 0) return;
    vertices.clear();
    if (fade > 0.0f) {
        addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height),
                0.0f, 0.0f, 0.0f, std::clamp(fade, 0.0f, 1.0f), false);
    }
    if (message != nullptr && *message != '\\0') {
        const float scale = std::max(1.0f, std::floor(static_cast<float>(height) / 270.0f));
        const float messageWidth = textWidth(message, scale);
        addText((static_cast<float>(width) - messageWidth) * 0.5f,
                static_cast<float>(height) * 0.35f, message, scale);
    }
    drawVertices(width, height, 0);
}
'''

SLEEP_UPDATE = '''dayNight.update(deltaTime);
        // BED: the fade-out / time jump / fade-in sequence.
        if (sleepTimer >= 0.0f) {
            sleepTimer += deltaTime;
            if (!sleepSkipped && sleepTimer >= 1.5f) {
                dayNight.skipToMorning();
                sleepSkipped = true;
            }
            if (sleepTimer >= 3.0f) {
                sleepTimer = -1.0f;
                sleepSkipped = false;
            }
        }
        if (sleepMessageTimer > 0.0f) sleepMessageTimer -= deltaTime;'''

SLEEP_TRIGGER = '''if (isBedBlock(target.blockType)) {
                // BED: sleep through the night (only at night, no monsters nearby).
                if (sleepTimer < 0.0f) {
                    bool monsterNear = false;
                    for (const auto& entity : entityManager.entities()) {
                        const MobType kind = entity->mobType();
                        if (kind != MobType::Zombie && kind != MobType::Spider
                            && kind != MobType::Creeper) continue;
                        const float dx = entity->position.x - player.position().x;
                        const float dy = entity->position.y - player.position().y;
                        const float dz = entity->position.z - player.position().z;
                        if (dx * dx + dz * dz < 64.0f && std::abs(dy) < 5.0f) {
                            monsterNear = true;
                            break;
                        }
                    }
                    if (!dayNight.isNight()) {
                        sleepMessage = "You can only sleep at night";
                        sleepMessageTimer = 2.5f;
                    } else if (monsterNear) {
                        sleepMessage = "You may not rest now, there are monsters nearby";
                        sleepMessageTimer = 2.5f;
                    } else {
                        sleepTimer = 0.0f;
                        sleepSkipped = false;
                    }
                }
            } else if (target.blockType == Block::CraftingTable) {'''

SLEEP_DRAW = '''// BED: fade to black while sleeping, and the "cannot sleep" message.
            {
                const float fade = sleepTimer < 0.0f ? 0.0f
                    : sleepTimer < 1.5f ? sleepTimer / 1.5f
                    : std::max(0.0f, 1.0f - (sleepTimer - 1.5f) / 1.5f);
                const char* shownMessage = sleepMessageTimer > 0.0f ? sleepMessage : "";
                if (fade > 0.0f || *shownMessage != '\\0') {
                    inventoryUI.drawSleepOverlay(width, height, fade, shownMessage);
                }
            }
            glfwSwapBuffers(window);'''

EDITS = {
    "src/DayNightCycle.hpp": [
        lit("declare skipToMorning", "void update(float deltaTime);",
            "void update(float deltaTime);\n"
            "    // Jumps to the morning (used when the player sleeps).\n"
            "    void skipToMorning();", "void skipToMorning();"),
    ],
    "src/DayNightCycle.cpp": [
        lit("skipToMorning", "DayNightLighting DayNightCycle::lighting() const {",
            "void DayNightCycle::skipToMorning() {\n"
            "    constexpr float Morning = 0.30f;\n"
            "    if (currentPhase > Morning) ++completedCycles;   // slept before midnight\n"
            "    currentPhase = Morning;\n"
            "}\n\n"
            "DayNightLighting DayNightCycle::lighting() const {",
            "void DayNightCycle::skipToMorning()"),
    ],
    "src/InventoryUI.hpp": [
        lit("declare overlay", "bool initialize();",
            "bool initialize();\n"
            "    // Black fade (0..1) plus an optional centred message; drawn last.\n"
            "    void drawSleepOverlay(int width, int height, float fade, const char* message);",
            "void drawSleepOverlay("),
    ],
    "src/InventoryUI.cpp": [
        app("overlay definition", OVERLAY, "void InventoryUI::drawSleepOverlay("),
    ],
    "src/main.cpp": [
        lit("sleep state", "float cactusDamageCooldown = 0.0f;",
            "float cactusDamageCooldown = 0.0f;\n"
            "    float sleepTimer = -1.0f;        // BED: -1 = awake\n"
            "    bool sleepSkipped = false;\n"
            "    const char* sleepMessage = \"\";\n"
            "    float sleepMessageTimer = 0.0f;", "float sleepTimer = -1.0f;"),
        lit("sleep update", "dayNight.update(deltaTime);", SLEEP_UPDATE,
            "BED: the fade-out / time jump"),
        rx("freeze player",
           r"if \(!inventoryOpen && !craftingOpen\s*\n\s*&& world\.isChunkLoadedAt\(static_cast<int>\(std::floor\(player\.position\(\)\.x\)\),",
           "if (!inventoryOpen && !craftingOpen && sleepTimer < 0.0f\n"
           "            && world.isChunkLoadedAt(static_cast<int>(std::floor(player.position().x)),",
           "&& sleepTimer < 0.0f"),
        lit("sleep trigger", "if (target.blockType == Block::CraftingTable) {", SLEEP_TRIGGER,
            "BED: sleep through the night"),
        lit("overlay draw", "glfwSwapBuffers(window);", SLEEP_DRAW,
            "BED: fade to black"),
    ],
}


def apply_edit(text, edit):
    if edit.marker in text:
        return text, "skipped"
    if edit.append:
        return text.rstrip("\n") + "\n" + edit.replace, "applied"
    if edit.regex:
        if len(re.findall(edit.find, text)) != 1:
            return text, "missing"
        return re.sub(edit.find, lambda m: edit.replace.replace("@@", m.group(0)), text), "applied"
    if text.count(edit.find) != 1:
        return text, "missing"
    return text.replace(edit.find, edit.replace), "applied"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()

    new_contents, problems = {}, []
    print("Checking anchors...")
    for relative, edits in EDITS.items():
        path = root / relative
        if not path.exists():
            problems.append(f"{relative}: file not found")
            continue
        text = original = path.read_text(encoding="utf-8")
        for edit in edits:
            text, status = apply_edit(text, edit)
            print(f"  {status:8} {relative}: {edit.label}")
            if status == "missing":
                problems.append(f"{relative}: anchor '{edit.label}' not found exactly once")
        if text != original:
            new_contents[path] = text

    chunk = root / "src/Chunk.hpp"
    if chunk.exists() and "isBedBlock" not in chunk.read_text(encoding="utf-8"):
        problems.append("src/Chunk.hpp has no isBedBlock - run apply_bed1.py first")

    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        print("\nSend me the files named above (current version) and I will fix the anchors.")
        return 1
    if args.dry_run:
        print(f"\nDry run OK: {len(new_contents)} file(s) would be changed.")
        return 0
    for path, text in new_contents.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(root)}")
    print("\nDone. Rebuild:  cmake --build build")
    print("Test: place a bed, wait for night (or sleep at dusk), right click it: the screen")
    print("      fades, the time jumps to morning. In the day you get the message instead.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
