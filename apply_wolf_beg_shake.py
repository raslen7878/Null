#!/usr/bin/env python3
"""WOLF_BEG_SHAKE: (1) head tilt: a wolf within 8 blocks tilts its head when the player holds a treat
(tamed wolf: any meat / fish / rotten flesh; wild wolf: a bone), smoothly, like vanilla's begging;
(2) shaking dry: a wolf that left the water shakes its body for 2 seconds when it stands still on the ground.
No new sound is added (the game has no wolf-shake sound). Pups do not tilt (their head is a separate model).
Needs WOLF_TAME applied.  Run from the project root:   python3 apply_wolf_beg_shake.py [--dry-run]   then cbuild.
Idempotent (marker WOLF_BEG_SHAKE), backups <file>.before_wolf_beg_shake. Nothing is written unless every edit applies."""
import shutil, sys
from pathlib import Path

MARK = "WOLF_BEG_SHAKE"
dry = "--dry-run" in sys.argv
def die(m): sys.exit(f"{MARK}: {m} Nothing changed.")

def find(name, must):
    c = [h for h in Path(".").rglob(name) if h.parts[0] not in ("build", "build_asan") and ".before" not in h.name
         and must in h.read_text(encoding="utf-8", errors="ignore")]
    if len(c) != 1: die(f"{name}: expected one file, found {len(c)} - run from the project root.")
    return c[0]

files = {"Wolf.hpp": find("Wolf.hpp", "WOLF_TAME"), "Wolf.cpp": find("Wolf.cpp", "WOLF_TAME"),
         "main.cpp": find("main.cpp", "WOLF_TAME")}
text = {k: p.read_text(encoding="utf-8") for k, p in files.items()}
if any(MARK in t for t in text.values()): die("already applied.")

def edit(key, old, new):
    n = text[key].count(old)
    if n != 1: die(f"{key}: anchor found {n} times (expected 1): {old.strip()[:70]!r}")
    text[key] = text[key].replace(old, new)

T = f"// {MARK}"
edit("Wolf.hpp", "    bool breedingBlocked() const override { return !tamed; }\n",
     "    bool breedingBlocked() const override { return !tamed; }\n"
     f"    {T}: main sets these every frame from the item in the player's hand\n"
     "    static inline bool playerHoldsBone = false;\n"
     "    static inline bool playerHoldsTreat = false;\n")
edit("Wolf.hpp", "    bool sitting{false};\n",
     f"    bool sitting{{false}};\n    float beggingBlend{{0.0f}};   {T}: 0 = head straight, 1 = tilted\n"
     f"    bool wet{{false}};   {T}\n    float shakeTime{{-1.0f}};   {T}: seconds of shaking, -1 = not shaking\n")

edit("Wolf.cpp", "void Wolf::afterPhysics(float deltaTime) {\n    const bool moving = isMoving();\n",
     f"""void Wolf::afterPhysics(float deltaTime) {{
    const bool moving = isMoving();
    {{   {T}
        const bool interested = !isBaby() && !dying && !hasTarget()
            && AiMath::distanceSqr(playerFeet(), position) < 8.0f * 8.0f
            && (tamed ? playerHoldsTreat : playerHoldsBone);
        beggingBlend += ((interested ? 1.0f : 0.0f) - beggingBlend) * std::min(1.0f, 8.0f * deltaTime);
        if (isInWater()) {{
            wet = true;
            shakeTime = -1.0f;
        }} else if (wet && shakeTime < 0.0f && grounded && !moving && !dying) {{
            shakeTime = 0.0f;
        }}
        if (shakeTime >= 0.0f) {{
            shakeTime += deltaTime;
            if (shakeTime >= 2.0f) {{
                wet = false;
                shakeTime = -1.0f;
            }}
        }}
    }}
""")
edit("Wolf.cpp", "    const float progress = deathProgress();\n    const float flash = dying ?",
     f"""    {T}: per-part roll: the body shakes after the water, the head tilts when begging (vanilla formulas)
    std::array<float, WolfModel::PartCount> rolls{{}};
    if (shakeTime >= 0.0f) {{
        const auto shakeAngle = [this](float offset) {{
            const float f = std::clamp((shakeTime + offset) / 1.8f, 0.0f, 1.0f);
            return std::sin(f * Pi) * std::sin(f * Pi * 11.0f) * 27.0f;
        }};
        rolls[WolfModel::Mane] = shakeAngle(-0.08f);
        rolls[WolfModel::Body] = shakeAngle(-0.16f);
    }}
    if (!baby && beggingBlend > 0.001f) {{
        for (const WolfModel::Part part : {{WolfModel::Head, WolfModel::Nose,
                                            WolfModel::RightEar, WolfModel::LeftEar}}) {{
            rolls[part] = beggingBlend * 27.0f;
        }}
    }}
    const float progress = deathProgress();
    const float flash = dying ?""")
edit("Wolf.cpp", "    model->draw(shaderProgram, position, yaw, angles.data(), count, flash, roll, partYaw, nullptr,\n",
     "    model->draw(shaderProgram, position, yaw, angles.data(), count, flash, roll, partYaw, rolls.data(),\n")

edit("main.cpp", "        // WOLF_FEED (FISH_WORLD): cooked cod / cooked salmon heal a hurt wolf.\n",
     f"""        // {MARK}: wolves tilt their heads at a bone (wild) or at meat / fish (tamed) in the player's hand.
        {{
            const ItemStack& begHeld = inventory.slot(Inventory::MainSlotCount + inventory.selectedHotbar());
            const bool begItem = begHeld.isCraftItem() && begHeld.count > 0;
            Wolf::playerHoldsBone = begItem && begHeld.craftItem == CraftItem::Bone;
            Wolf::playerHoldsTreat = begItem && Wolf::isFood(begHeld.craftItem);
        }}
        // WOLF_FEED (FISH_WORLD): cooked cod / cooked salmon heal a hurt wolf.
""")

print(f"{MARK}: all {len(files)} files ok" + (" (dry run, nothing written)" if dry else ""))
if not dry:
    for k, p in files.items():
        shutil.copy2(p, str(p) + ".before_wolf_beg_shake"); p.write_text(text[k], encoding="utf-8"); print("  patched", p)
