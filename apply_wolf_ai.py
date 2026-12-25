#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_wolf_ai.py  -  goal-based Wolf (needs apply_mob_ai.py to be applied first)

What the wolf does after this
  * neutral: wanders and ignores you until the PLAYER hits it
  * when hit: it hunts you for 20-39 seconds, leaps at you (2-4 blocks) and bites (4 damage)
  * the wolves around it (same pack, within 16 blocks) become angry too
  * pups never fight; the head turns toward what it looks at (if WolfModel has a 'Head' part)

What the script changes
  1. Replaces entities/mobs/passive/wolf/Wolf.hpp and Wolf.cpp (same constructor,
     so the spawn code in main.cpp does not change). Running the script again just refreshes
     them to the latest version.
  2. WolfModel.hpp/.cpp: adds the angry-eyes skins (wolf_<type>_angry.png, the pale wolf uses
     wolf_angry.png): WolfModel::get(baby, variant, angry = false). Missing textures fall back
     to the normal skin.
  3. main.cpp: adds a small "wolf bite" block that applies the damage to the player
     (between // WOLF-BITE-BEGIN and // WOLF-BITE-END).
Backups: <file>.wolfai.bak          Undo:  python3 apply_wolf_ai.py --revert
Usage:   python3 apply_wolf_ai.py [--src folder] [--main main.cpp] [--dry-run] [--force]
"""
import argparse
import hashlib
import re
import shutil
import sys
from pathlib import Path

BACKUP_SUFFIX = ".wolfai.bak"

WOLF_SOURCES = {
    'entities/mobs/passive/wolf/Wolf.hpp': r'''#pragma once

#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/wolf/WolfModel.hpp"

// Goal-based wolf (MOBAI-FRAMEWORK). Neutral: it wanders and ignores you until it is hit by
// the player; then it (and the pack around it) hunts the player for 20-39 seconds, leaping
// and biting. Pups never fight.
class Wolf : public Mob {
public:
    explicit Wolf(Vec3 feetPosition, bool baby = false,
                  WolfModel::Variant variant = WolfModel::Variant::Woods);

    MobType mobType() const override { return MobType::Wolf; }
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // main calls this every frame: true when the wolf bit the player since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        return takeAttack();
    }
    // Angry = it has the player as target (a texture with angry eyes can be chosen with this).
    bool isAngry() const { return hasTarget(); }

protected:
    void frameStart(World& world, float deltaTime) override;
    void customAiStep() override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float soundTimer{5.0f};
    int lastStepIndex{0};
    int angerTicks{0};   // AI ticks left before the wolf calms down
    WolfModel::Variant variant{WolfModel::Variant::Woods};
};
''',
    'entities/mobs/passive/wolf/Wolf.cpp': r'''#include "entities/mobs/passive/wolf/Wolf.hpp"

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/passive/wolf/WolfModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {
constexpr float Pi = 3.14159265f;

// Speeds in blocks/second. The brain asks for a fraction of ChaseSpeed:
// hunting = 1.0, strolling = WanderSpeed / ChaseSpeed.
constexpr float ChaseSpeed = 4.4f;
constexpr float WanderSpeed = 1.45f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 16.0f;
constexpr float EyeHeight = 0.68f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 280.0f;   // degrees per second (as before)
constexpr float LeapUpSpeed = 6.0f;
constexpr int LeapCooldownTicks = 20;
// Anger lasts 20-39 seconds (AI ticks), like vanilla persistent anger.
constexpr int AngerMinTicks = 400;
constexpr int AngerMaxTicks = 780;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}
}

Wolf::Wolf(Vec3 feetPosition, bool baby, WolfModel::Variant wolfVariant)
    : Mob(feetPosition, 0.7f, 0.85f, 8.0f) {
    variant = wolfVariant;
    if (baby) startAsBaby();
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    yaw = randomRange(-180.0f, 180.0f);
    soundTimer = randomRange(5.0f, 13.0f);
    registerGoals();
}

// The wolf's brain (vanilla priorities, minus taming/begging/breeding which do not exist here).
// Pups only wander and look around: they never hunt.
void Wolf::registerGoals() {
    goalSelector.add<FloatGoal>(1, *this);
    if (!isBaby()) {
        goalSelector.add<LeapAtTargetGoal>(4, *this, LeapUpSpeed, 2.0f, 4.0f, LeapCooldownTicks);
        goalSelector.add<MeleeAttackGoal>(5, *this, 1.0f, true);
    }
    goalSelector.add<RandomStrollGoal>(8, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(10, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(10, *this);

    // Hit by the player -> hunt him and call the wolves nearby.
    if (!isBaby()) targetSelector.add<HurtByTargetGoal>(3, *this)->setAlertOthers();
}

void Wolf::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::WolfDeath : MobSound::WolfHurt);
}

void Wolf::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

// Per AI tick: the anger timer. It starts when the wolf gets the player as target (hit, or
// alerted by the pack) and calms the wolf down after 20-39 seconds.
void Wolf::customAiStep() {
    Mob::customAiStep();
    if (isBaby()) {   // pups never fight (a pack alert may still have set a target)
        clearTarget();
        angerTicks = 0;
        return;
    }
    if (!hasTarget()) {
        angerTicks = 0;
        return;
    }
    if (angerTicks <= 0) {
        angerTicks = AngerMinTicks + AiMath::randomInt(AngerMaxTicks - AngerMinTicks + 1);
    } else if (--angerTicks <= 0) {
        clearTarget();
    }
}

void Wolf::afterPhysics(float deltaTime) {
    const bool moving = isMoving();
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 4.0f;
    const int step = static_cast<int>(walkPhase / Pi);
    if (step != lastStepIndex) {
        lastStepIndex = step;
        if (grounded && moving) pendingSounds.push_back(MobSound::WolfStep);
    }
    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::WolfSay);
        soundTimer = randomRange(8.0f, 20.0f);
    }
}

void Wolf::draw(GLuint shaderProgram) const {
    // الجرو = جسم بنصف الحجم + رأس بحجم كامل (BABY_TRANSFORMER في ماين كرافت)
    const SkinModel* babyHead = isBaby() ? WolfModel::babyHead(variant) : nullptr;
    const bool baby = babyHead != nullptr;
    const SkinModel* model = WolfModel::get(baby, variant, @@ANGRY_ARG@@);   // angry eyes while hunting
    if (model == nullptr) return;
    std::array<float, WolfModel::PartCount> angles{};
    const float swing = std::sin(walkPhase) * 35.0f * (dying ? 0.0f : walkBlend);
    angles[WolfModel::RightFrontLeg] = swing;
    angles[WolfModel::LeftHindLeg] = swing;
    angles[WolfModel::LeftFrontLeg] = -swing;
    angles[WolfModel::RightHindLeg] = -swing;
    angles[WolfModel::Body] = 90.0f;   // الجسم والفراء مخزّنان واقفين
    angles[WolfModel::Mane] = 90.0f;
    angles[WolfModel::Tail] = 36.0f + std::sin(walkPhase * 0.5f) * 16.0f * walkBlend;

    const float* partYaw = nullptr;
    // @@HEAD_BEGIN
    // The head is four parts sharing one pivot (head, nose, ears): turn them together.
    std::array<float, WolfModel::PartCount> headYawAngles{};
    if (!baby) {
        const float headPitchAngle = dying ? 0.0f : modelHeadPitch();
        const float headYawAngle = dying ? 0.0f : relativeHeadYaw();
        for (const WolfModel::Part part : {WolfModel::Head, WolfModel::Nose,
                                            WolfModel::RightEar, WolfModel::LeftEar}) {
            angles[part] = headPitchAngle;
            headYawAngles[part] = headYawAngle;
        }
        partYaw = headYawAngles.data();
    }
    // @@HEAD_END

    const float progress = deathProgress();
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float scale = baby ? 1.0f : modelScale();   // الجرو لا يُصغَّر مرة ثانية
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const std::size_t count = baby ? static_cast<std::size_t>(WolfModel::BodyPartCount)
                                   : angles.size();
    model->draw(shaderProgram, position, yaw, angles.data(), count, flash, roll, partYaw, nullptr,
                0.0f, {}, {}, {scale, scale, scale});
    if (baby) {
        babyHead->draw(shaderProgram, position, yaw, nullptr, 0, flash, roll,
                       nullptr, nullptr, 0.0f, {}, {}, {scale, scale, scale});
    }
}
''',
}

KNOWN_ORIGINALS = {
    'entities/mobs/passive/wolf/Wolf.hpp': 'a68187f65976e7f104fe9291e7a10f542e0c9fff03911cc8a14293ec1f378ef1',
    'entities/mobs/passive/wolf/Wolf.cpp': '9d37e6b4f1e892edae94567935ee3855ed3703cc76578932617c6eaa636801ae',
}

WOLF_HPP = "entities/mobs/passive/wolf/Wolf.hpp"
WOLF_CPP = "entities/mobs/passive/wolf/Wolf.cpp"
WOLF_MODEL_HPP = "entities/mobs/passive/wolf/WolfModel.hpp"
MOB_HPP = "entities/core/Mob.hpp"
WOLF_MODEL_CPP = "entities/mobs/passive/wolf/WolfModel.cpp"

HEAD_RE = re.compile(r"[ \t]*// @@HEAD_BEGIN\n(.*?)[ \t]*// @@HEAD_END\n", re.S)
BITE_BLOCK_RE = re.compile(r"[ \t]*// WOLF-BITE-BEGIN[^\n]*\n.*?[ \t]*// WOLF-BITE-END[^\n]*\n", re.S)
SLIME_ANCHOR_RE = re.compile(r"^([ \t]*)// SLIME_FROG: a medium or large slime that touches the player hurts",
                             re.M)

BITE_SHORT = """\
{i}// WOLF-BITE-BEGIN (apply_wolf_ai.py): an angry wolf that reaches the player bites (4 damage).
{i}for (const auto& entity : entityManager.entities()) {{
{i}    if (entity->mobType() == MobType::Wolf
{i}        && static_cast<Wolf*>(entity.get())->attackPlayer(player.position())) {{
{i}        hurtPlayerFrom(entity->position, 4.0f);
{i}    }}
{i}}}
{i}// WOLF-BITE-END
"""

BITE_LONG = """\
{i}// WOLF-BITE-BEGIN (apply_wolf_ai.py): an angry wolf that reaches the player bites (4 damage).
{i}for (const auto& entity : entityManager.entities()) {{
{i}    if (entity->mobType() == MobType::Wolf
{i}        && static_cast<Wolf*>(entity.get())->attackPlayer(player.position())) {{
{i}        if (shieldBlocks(entity->position)) {{
{i}            soundManager.playGlobalSound(MobSound::ShieldBlock);
{i}        }} else if (survival.damage(4.0f, inventory)) {{
{i}            soundManager.playGlobalSound(MobSound::PlayerHurt);
{i}            survival.addExhaustion(0.1f);
{i}        }}
{i}    }}
{i}}}
{i}// WOLF-BITE-END
"""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_text(path: Path):
    text = path.read_text(encoding="utf-8")
    crlf = "\r\n" in text
    return (text.replace("\r\n", "\n") if crlf else text), crlf


def write_text(path: Path, text: str, crlf: bool = False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.replace("\n", "\r\n") if crlf else text, encoding="utf-8", newline="")


def backup(path: Path):
    bak = path.with_name(path.name + BACKUP_SUFFIX)
    if not bak.exists():
        shutil.copy2(path, bak)


def find_src_root(explicit):
    marker = Path(WOLF_CPP)
    cands = []
    if explicit:
        cands.append(Path(explicit))
    cwd = Path.cwd()
    cands += [cwd, *cwd.parents]
    for base in [cwd, *cwd.parents[:2]]:
        try:
            for child in base.iterdir():
                if child.is_dir() and not child.name.startswith("."):
                    cands.append(child)
                    try:
                        cands += [c for c in child.iterdir() if c.is_dir()]
                    except OSError:
                        pass
        except OSError:
            pass
    for c in cands:
        if (c / marker).exists():
            return c.resolve()
    return None


def find_main(root: Path, explicit):
    if explicit:
        p = Path(explicit)
        return p if p.exists() else None
    for base in [root, root.parent, *[c for c in root.iterdir() if c.is_dir()]]:
        p = base / "main.cpp"
        if p.exists() and "SLIME_FROG" in p.read_text(encoding="utf-8", errors="ignore"):
            return p
    return None


def patch_main(text: str):
    if "WOLF-BITE-BEGIN" in text or "static_cast<Wolf*>(entity.get())->attackPlayer" in text:
        return text, False
    match = SLIME_ANCHOR_RE.search(text)
    if not match:
        raise RuntimeError("main.cpp: could not find the '// SLIME_FROG: a medium or large slime ...' "
                           "comment to insert the wolf bite before it")
    template = BITE_SHORT if "hurtPlayerFrom(" in text else BITE_LONG
    block = template.format(i=match.group(1))
    return text[:match.start()] + block + text[match.start():], True


ANGRY_NAMES_BLOCK = """\
// Angry-eyes skins (wolf_<type>_angry.png); the pale wolf uses wolf_angry.png.
// Same order as WolfModel::Variant. A missing file just means: no angry look for that type.
constexpr std::array<std::array<const char*, 2>, VariantCount> AngrySkinNames{{
    {{"wolf_pale_angry.png", "wolf_angry.png"}},
    {{"wolf_spotted_angry.png", nullptr}},
    {{"wolf_snowy_angry.png", nullptr}},
    {{"wolf_black_angry.png", nullptr}},
    {{"wolf_ashen_angry.png", nullptr}},
    {{"wolf_rusty_angry.png", nullptr}},
    {{"wolf_woods_angry.png", nullptr}},
    {{"wolf_chestnut_angry.png", nullptr}},
    {{"wolf_striped_angry.png", nullptr}},
}};

"""

ANGRY_PATH_FUNC = """\
// First existing angry skin of a type, or an empty string.
std::string angrySkinPathFor(std::size_t variant) {
    for (const char* name : AngrySkinNames[variant]) {
        if (name == nullptr) continue;
        const std::string path = std::string(SkinFolder) + name;
        if (std::filesystem::exists(path)) return path;
    }
    return {};
}

"""

ANGRY_LOAD_BLOCK = """\
        const std::string angryPath = angrySkinPathFor(i);
        if (!angryPath.empty()) {
            auto angry = std::make_unique<SkinModel>(angryPath, makeParts(), PixelScale);
            if (angry->isValid()) angryModels[i] = std::move(angry);
        }
"""


def patch_wolf_model_hpp(text: str):
    if "bool angry" in text:
        return text, False
    old = "const SkinModel* get(bool baby = false, Variant variant = Variant::Woods);"
    if old not in text:
        raise RuntimeError("WolfModel.hpp: could not find the declaration of WolfModel::get(...)")
    new = ("// angry = the angry-eyes skin (adults only; falls back to the normal skin).\n"
           "const SkinModel* get(bool baby = false, Variant variant = Variant::Woods, bool angry = false);")
    return text.replace(old, new, 1), True


def patch_wolf_model_cpp(text: str):
    if "angryModels" in text:
        return text, False

    def need(pattern, label):
        m = re.search(pattern, text, re.S | re.M)
        if not m:
            raise RuntimeError(f"WolfModel.cpp: could not find {label}")
        return m

    # 1. names + storage, right before the adult model array
    m = need(r"^std::array<std::unique_ptr<SkinModel>, VariantCount> adultModels;[^\n]*\n", "the 'adultModels' array")
    text = text[:m.start()] + ANGRY_NAMES_BLOCK + text[m.start():]
    m = need(r"^std::array<std::unique_ptr<SkinModel>, VariantCount> babyHeadModels;[^\n]*\n", "the 'babyHeadModels' array")
    text = text[:m.end()] + "std::array<std::unique_ptr<SkinModel>, VariantCount> angryModels;\n" + text[m.end():]
    # 2. path lookup before resolve()
    m = need(r"^std::size_t resolve\(WolfModel::Variant variant\) \{", "'resolve(...)'")
    text = text[:m.start()] + ANGRY_PATH_FUNC + text[m.start():]
    # 3. load in initialize(): after the baby models were stored
    m = need(r"([ \t]*)babyHeadModels\[i\] = std::move\(head\);\n([ \t]*)\}\n", "the baby-head loading in initialize()")
    text = text[:m.end()] + ANGRY_LOAD_BLOCK + text[m.end():]
    # 4. shutdown
    m = need(r"^([ \t]*)for \(auto& model : babyHeadModels\) model\.reset\(\);\n", "the shutdown() loops")
    text = text[:m.end()] + f"{m.group(1)}for (auto& model : angryModels) model.reset();\n" + text[m.end():]
    # 5. get()
    m = need(r"const SkinModel\* get\(bool baby, Variant variant\) \{\n(\s*)const std::size_t index = resolve\(variant\);\n\s*if \(index >= VariantCount\) return nullptr;\n",
             "the definition of WolfModel::get(...)")
    head = ("const SkinModel* get(bool baby, Variant variant, bool angry) {\n"
            "    const std::size_t index = resolve(variant);\n"
            "    if (index >= VariantCount) return nullptr;\n"
            "    if (angry && !baby && angryModels[index] != nullptr) return angryModels[index].get();\n")
    text = text[:m.start()] + head + text[m.end():]
    return text, True


def do_revert(root: Path, main_path, dry: bool):
    for rel in (WOLF_HPP, WOLF_CPP, WOLF_MODEL_HPP, WOLF_MODEL_CPP):
        path = root / rel
        bak = path.with_name(path.name + BACKUP_SUFFIX)
        if bak.exists():
            print(f"  restore  {path}")
            if not dry:
                shutil.copy2(bak, path)
                bak.unlink()
    if main_path:
        text, crlf = read_text(main_path)
        new = BITE_BLOCK_RE.sub("", text)
        if new != text:
            print(f"  remove the wolf bite block from {main_path}")
            if not dry:
                write_text(main_path, new, crlf)
        bak = main_path.with_name(main_path.name + BACKUP_SUFFIX)
        if bak.exists() and not dry:
            bak.unlink()
    print("Reverted.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src")
    ap.add_argument("--main")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()

    root = find_src_root(args.src)
    if root is None:
        print("ERROR: could not find entities/mobs/passive/wolf/Wolf.cpp. "
              "Run from your project or pass --src <folder containing entities/>.")
        return 2
    main_path = find_main(root, args.main)
    print(f"source root : {root}")
    print(f"main.cpp    : {main_path if main_path else '(not found)'}")

    if args.revert:
        do_revert(root, main_path, args.dry_run)
        return 0

    if not (root / MOB_HPP).exists():
        print("ERROR: entities/core/Mob.hpp is missing. Run apply_mob_ai.py first.")
        return 2

    hpp_path = root / WOLF_HPP
    already = "class Wolf : public Mob" in hpp_path.read_text(encoding="utf-8", errors="ignore")
    if already:
        print("Wolf.hpp already uses the new AI: refreshing the wolf files to the latest version.")
    else:
        mismatched = []
        for rel in (WOLF_HPP, WOLF_CPP):
            current = sha256((root / rel).read_bytes().replace(b"\r\n", b"\n"))
            if KNOWN_ORIGINALS.get(rel) and current != KNOWN_ORIGINALS[rel]:
                mismatched.append(rel)
        if mismatched and not args.force:
            print("STOP: these files will be REPLACED but differ from the versions I analysed:\n  "
                  + "\n  ".join(mismatched)
                  + "\nRe-run with --force to replace them anyway (a .wolfai.bak backup is made), "
                    "or send me the new versions.")
            return 3

    model = root / WOLF_MODEL_HPP
    has_head = model.exists() and re.search(r"\bHead\b", model.read_text(encoding="utf-8", errors="ignore"))

    # ---- angry-eyes skin: patch WolfModel (anchors; skipped with a warning if they are missing)
    model_edits = []   # (relative path, new text, crlf)
    angry_ok = False
    try:
        mh, crlf_h = read_text(root / WOLF_MODEL_HPP)
        mc, crlf_c = read_text(root / WOLF_MODEL_CPP)
        new_mh, changed_h = patch_wolf_model_hpp(mh)
        new_mc, changed_c = patch_wolf_model_cpp(mc)
        angry_ok = True
        if changed_h:
            model_edits.append((WOLF_MODEL_HPP, new_mh, crlf_h))
        if changed_c:
            model_edits.append((WOLF_MODEL_CPP, new_mc, crlf_c))
    except (RuntimeError, OSError) as error:
        print(f"WARNING: angry-eyes skin skipped: {error}")

    cpp_source = HEAD_RE.sub(lambda m: m.group(1) if has_head else "", WOLF_SOURCES[WOLF_CPP])
    cpp_source = cpp_source.replace("@@ANGRY_ARG@@", "isAngry()" if angry_ok else "false")

    new_main, changed_main, crlf_main = None, False, False
    if main_path:
        text, crlf_main = read_text(main_path)
        try:
            new_main, changed_main = patch_main(text)
        except RuntimeError as error:
            print(f"WARNING: {error}")

    dry = args.dry_run
    prefix = "[dry-run] " if dry else ""
    for rel, content in ((WOLF_HPP, WOLF_SOURCES[WOLF_HPP]), (WOLF_CPP, cpp_source)):
        print(f"{prefix}{'refresh ' if already else 'replace '} {rel}   (backup: {Path(rel).name}{BACKUP_SUFFIX})")
        if not dry:
            backup(root / rel)
            write_text(root / rel, content)
    for rel, text, crlf in model_edits:
        print(f"{prefix}patch    {rel}   (angry-eyes skin)")
        if not dry:
            backup(root / rel)
            write_text(root / rel, text, crlf)
    if angry_ok and not model_edits:
        print("         WolfModel already has the angry-eyes skin")
    if main_path and new_main is not None:
        if changed_main:
            print(f"{prefix}patch    {main_path}   (wolf bite block)")
            if not dry:
                backup(main_path)
                write_text(main_path, new_main, crlf_main)
        else:
            print(f"         {main_path} already has the wolf bite block")
    else:
        print("\nNOTE: main.cpp was not patched: without it the wolf hunts you but never hurts you.\n"
              "      Add this next to the zombie/spider damage code (inside your damage loops):\n"
              "          for (const auto& entity : entityManager.entities()) {\n"
              "              if (entity->mobType() == MobType::Wolf\n"
              "                  && static_cast<Wolf*>(entity.get())->attackPlayer(player.position())) {\n"
              "                  /* same shield/damage code as the zombie, 4.0f damage */\n"
              "              }\n"
              "          }")
    if not has_head:
        print("\nNOTE: WolfModel.hpp has no part named 'Head': the wolf does not turn its head.")
    print("\nDone." + (" (dry run: nothing written)" if dry else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
