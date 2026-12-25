#!/usr/bin/env python3
"""apply_items3.py - batch 3: the Shield blocks damage, Minecraft style.

  * Hold the RIGHT mouse button with a Shield selected in the hotbar.
  * After 0.25 s the shield is "up" and blocks attacks that come from the front
    half (180 degrees): zombie hits, spider bites and creeper explosion damage
    (the explosion knockback still happens, like vanilla).
  * Fall damage, cactus and starvation are NOT blocked (same as vanilla).
  * A thud sound plays on every blocked hit.
  * The held shield slides up to the centre of the screen while blocking, and the
    right-click "swing" animation is suppressed while raising it.
Not included (needs bigger changes): shield durability, off-hand slot, banner patterns.

Edits: src/main.cpp and src/HandRenderer.hpp. Run from the project root:
    python3 apply_items3.py --dry-run
    python3 apply_items3.py
Backups: <name>.before_items3. Nothing is written unless ALL anchors are found.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

TAG = "before_items3"


class Edit:
    def __init__(self, label, find, replace, marker, regex=False):
        self.label, self.find, self.replace = label, find, replace
        self.marker, self.regex = marker, regex  # regex: "@@" = matched text


SHIELD_LOGIC = """\
        // Shield: hold the right mouse button with a shield selected (0.25 s to raise).
        const ItemStack& shieldHeld = inventory.selectedStack();
        const bool shieldReady = shieldHeld.isCraftItem()
            && shieldHeld.craftItem == CraftItem::Shield
            && !inventoryOpen && !craftingOpen
            && glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS;
        shieldRaise = shieldReady ? shieldRaise + deltaTime : 0.0f;
        const bool shieldUp = shieldRaise >= 0.25f;
        // True when an attack coming from `source` hits the raised shield.
        const auto shieldBlocks = [&](Vec3 source) {
            if (!shieldUp) return false;
            const Vec3 look = camera.forward();
            const Vec3 feet = player.position();
            const float lookLength = std::sqrt(look.x * look.x + look.z * look.z);
            const float dx = source.x - feet.x;
            const float dz = source.z - feet.z;
            const float distance = std::sqrt(dx * dx + dz * dz);
            if (lookLength < 0.0001f || distance < 0.0001f) return true;
            return (look.x * dx + look.z * dz) / (lookLength * distance) > 0.0f;
        };
"""

BLOCK_HIT = ("shieldBlocks({src})) {{\n"
             "                    soundManager.playBreak(Block::Wood);\n"
             "                }} else if (survival.damage(")

EDITS = {
    "src/main.cpp": [
        Edit("shield state", "float cactusDamageCooldown = 0.0f;",
             "float cactusDamageCooldown = 0.0f;\n    float shieldRaise = 0.0f;",
             "float shieldRaise = 0.0f;"),
        Edit("shield logic",
             "        for (const auto& entity : entityManager.entities()) {\n"
             "            if (entity->mobType() != MobType::Creeper) continue;",
             SHIELD_LOGIC + "        for (const auto& entity : entityManager.entities()) {\n"
             "            if (entity->mobType() != MobType::Creeper) continue;",
             "const auto shieldBlocks"),
        Edit("block creeper blast",
             "if (survival.damage(blast.playerDamage, armorProtectionPoints(inventory))) {",
             "if (shieldBlocks(blastCenter)) {\n"
             "                    soundManager.playBreak(Block::Wood);\n"
             "                } else if (survival.damage(blast.playerDamage, "
             "armorProtectionPoints(inventory))) {",
             "shieldBlocks(blastCenter)"),
        Edit("block zombie hit",
             "if (survival.damage(3.0f, armorProtectionPoints(inventory))) {",
             "if (shieldBlocks(entity->position)) {\n"
             "                    soundManager.playBreak(Block::Wood);\n"
             "                } else if (survival.damage(3.0f, armorProtectionPoints(inventory))) {",
             "if (shieldBlocks(entity->position)) {\n"
             "                    soundManager.playBreak(Block::Wood);\n"
             "                } else if (survival.damage(3.0f"),
        Edit("block spider bite",
             "if (survival.damage(2.0f, armorProtectionPoints(inventory))) {",
             "if (shieldBlocks(entity->position)) {\n"
             "                    soundManager.playBreak(Block::Wood);\n"
             "                } else if (survival.damage(2.0f, armorProtectionPoints(inventory))) {",
             "} else if (survival.damage(2.0f"),
        Edit("hand: raised shield, no swing",
             "handFrame.swingNow = rightClicked && !handBusy;",
             "handFrame.swingNow = rightClicked && !handBusy && !shieldReady;\n"
             "                handFrame.blocking = shieldReady;",
             "handFrame.blocking = shieldReady;"),
    ],
    "src/HandRenderer.hpp": [
        Edit("Frame.blocking", r"bool swingNow\{false\};[^\n]*",
             "@@\n        bool blocking{false};         // shield raised (right mouse held)",
             "bool blocking{false};", regex=True),
        Edit("blend member", "float equipProgress{1.0f};",
             "float equipProgress{1.0f};\n    float blockBlend{0.0f};  // 0 = shield at rest, 1 = raised",
             "float blockBlend{0.0f};"),
        Edit("update blend", "advanceAnimation(held, frame);",
             "advanceAnimation(held, frame);\n"
             "        blockBlend += ((frame.blocking ? 1.0f : 0.0f) - blockBlend)\n"
             "            * std::min(1.0f, frame.deltaTime * 14.0f);",
             "blockBlend += ((frame.blocking"),
        Edit("pass blend", "skinW, skinH, slimArm, shieldTexture != 0);",
             "skinW, skinH, slimArm, shieldTexture != 0, blockBlend);",
             "shieldTexture != 0, blockBlend);"),
        Edit("buildCall parameter", "bool hasShieldTexture = false) {",
             "bool hasShieldTexture = false, float blockAmount = 0.0f) {",
             "float blockAmount = 0.0f) {"),
        Edit("raised pose",
             r"appendHeldShield\(call\.vertices\);\s*\n\s*call\.model = swingShift\s*\n"
             r"\s*\* translationMatrix\(\{Pose::SpriteX, Pose::SpriteY, Pose::SpriteZ\}\) \* swingTurn\s*\n"
             r"\s*\* handRotationY\(-12\.0f\) \* rotationZMatrix\(-28\.0f\)",
             "appendHeldShield(call.vertices);\n"
             "            call.model = swingShift\n"
             "                * translationMatrix({Pose::SpriteX - 0.52f * blockAmount,\n"
             "                                     Pose::SpriteY + 0.30f * blockAmount,\n"
             "                                     Pose::SpriteZ + 0.05f * blockAmount}) * swingTurn\n"
             "                * handRotationY(-12.0f + 30.0f * blockAmount)\n"
             "                * rotationZMatrix(-28.0f + 28.0f * blockAmount)",
             "0.52f * blockAmount", regex=True),
    ],
}


def apply_edit(text, edit):
    if edit.marker in text:
        return text, "skipped"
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

    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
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
    print("Test: craft a Shield, select it, spawn a zombie (Z), hold the right mouse button")
    print("      while facing it: its hits are blocked (thud sound, no damage).")
    print("      Turn your back to it: you take damage again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
