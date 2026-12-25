#!/usr/bin/env python3
"""apply_silverfish.py - adds the SILVERFISH and the ENDERMITE.

Usage: python3 apply_silverfish.py [project_root]

Creates (header-only, NO CMake change):
  src/entities/mobs/hostile/silverfish/Silverfish.hpp        (class Silverfish, class Endermite)
  src/entities/mobs/hostile/silverfish/SilverfishModel.hpp   (both models)
Patches (backups *.bak_silverfish): Entity.hpp, MobSound.hpp, SoundManager.cpp, main.cpp
  * Entity.hpp     : MobType::Silverfish / Endermite (before Unknown)
  * MobSound.hpp   : 8 sounds. If the enum is still std::uint8_t it becomes std::uint16_t
                     (it has no room for 8 more values otherwise)
  * SoundManager.cpp: gains + files assets/audio/entities/{silverfish,endermite}/ (optional files)
  * main.cpp       : include, model init/shutdown, the bite (silverfish 1 damage, endermite 2),
                     two debug spawn keys (the first two FREE keys of J ; [ ` HOME END ...),
                     and a 5 % endermite when an ender pearl lands
Skins: assets/textures/entity/silverfish/silverfish.png and .../endermite/endermite.png (64x32)
(the flat paths entity/silverfish.png and entity/endermite.png also work). If a skin is missing a
grey / purple PLACEHOLDER is generated (needs Pillow): replace it with the real texture.
Nothing is written unless EVERY patch matches.
"""
import os
import re
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."


def find(name):
    hits = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "Decompiled", "decompiled", "build")]
        if name in files:
            hits.append(os.path.join(base, name))
    if len(hits) > 1:
        pref = [h for h in hits if os.sep + "src" + os.sep in os.path.abspath(h)
                and os.sep + "end" + os.sep not in os.path.abspath(h)]
        if len(pref) == 1:
            hits = pref
    if len(hits) != 1:
        sys.exit(f"ERROR: expected exactly one {name}, found {len(hits)}: {hits}")
    return hits[0]


MODEL_HPP = r'''#pragma once

// SILVERFISH / ENDERMITE models (header-only). Vanilla layouts (64 x 32 skins) converted to the
// engine convention (y up with the feet on y = 0, front = +z; vanilla z' = centre - z).
// Both mobs are chains of small boxes; Silverfish::draw wiggles them with yaw + sideways offsets.

#include "entities/render/SkinModel.hpp"

#include <array>
#include <initializer_list>
#include <iostream>
#include <memory>
#include <vector>

namespace SilverfishModel {

constexpr std::size_t SilverfishSegments = 7;
constexpr std::size_t EndermiteSegments = 4;
// Silverfish: parts 0..6 are the body, 7..9 the three plates (they follow segments 2, 4 and 1).
constexpr std::size_t SilverfishPartCount = 10;
constexpr std::size_t EndermitePartCount = 4;

inline constexpr float PixelScale = 1.0f / 16.0f;
inline std::unique_ptr<SkinModel> silverfishModel;
inline std::unique_ptr<SkinModel> endermiteModel;

inline std::vector<ModelPart> makeSilverfishParts() {
    constexpr std::array<std::array<float, 3>, 7> Sizes{{{3, 2, 2}, {4, 3, 2}, {6, 4, 3}, {3, 3, 3},
                                                          {2, 2, 3}, {2, 1, 2}, {1, 1, 2}}};
    constexpr std::array<std::array<int, 2>, 7> Uv{
        {{0, 0}, {0, 4}, {0, 9}, {0, 16}, {0, 22}, {11, 0}, {13, 4}}};
    std::array<float, 7> z{}; // vanilla segment centres, then centred around 0 and mirrored
    float placement = -3.5f;
    float sum = 0.0f;
    for (std::size_t i = 0; i < 7; ++i) {
        z[i] = placement;
        sum += placement;
        if (i < 6)
            placement += (Sizes[i][2] + Sizes[i + 1][2]) * 0.5f;
    }
    const float centre = sum / 7.0f;
    std::vector<ModelPart> parts(SilverfishPartCount);
    for (std::size_t i = 0; i < 7; ++i) {
        const float x = Sizes[i][0] * 0.5f;
        const float h = Sizes[i][1];
        const float d = Sizes[i][2] * 0.5f;
        z[i] = centre - z[i];
        parts[i] = {{0.0f, h, z[i]}, {-x, -h, -d}, {x, 0.0f, d}, Uv[i][0], Uv[i][1]};
    }
    parts[7] = {{0.0f, 8.0f, z[2]}, {-5.0f, -8.0f, -1.5f}, {5.0f, 0.0f, 1.5f}, 20, 0};
    parts[8] = {{0.0f, 4.0f, z[4]}, {-3.0f, -4.0f, -1.5f}, {3.0f, 0.0f, 1.5f}, 20, 11};
    parts[9] = {{0.0f, 5.0f, z[1]}, {-3.0f, -5.0f, -1.0f}, {3.0f, 0.0f, 1.0f}, 20, 18};
    return parts;
}

inline std::vector<ModelPart> makeEndermiteParts() {
    constexpr std::array<std::array<float, 3>, 4> Sizes{{{4, 3, 2}, {6, 4, 5}, {3, 3, 1}, {1, 2, 1}}};
    constexpr std::array<std::array<int, 2>, 4> Uv{{{0, 0}, {0, 5}, {0, 14}, {0, 18}}};
    std::array<float, 4> z{};
    float placement = -3.5f;
    float sum = 0.0f;
    for (std::size_t i = 0; i < 4; ++i) {
        z[i] = placement;
        sum += placement;
        if (i < 3)
            placement += (Sizes[i][2] + Sizes[i + 1][2]) * 0.5f;
    }
    const float centre = sum / 4.0f;
    std::vector<ModelPart> parts(EndermitePartCount);
    for (std::size_t i = 0; i < 4; ++i) {
        const float x = Sizes[i][0] * 0.5f;
        const float h = Sizes[i][1];
        const float d = Sizes[i][2] * 0.5f;
        parts[i] = {{0.0f, h, centre - z[i]}, {-x, -h, -d}, {x, 0.0f, d}, Uv[i][0], Uv[i][1]};
    }
    return parts;
}

inline std::unique_ptr<SkinModel> tryLoad(std::initializer_list<const char*> paths,
                                          const std::vector<ModelPart>& parts) {
    for (const char* path : paths) {
        auto model = std::make_unique<SkinModel>(path, parts, PixelScale);
        if (model->isValid())
            return model;
    }
    return nullptr;
}

inline void shutdown() {
    silverfishModel.reset();
    endermiteModel.reset();
}

// Call while the OpenGL context is current. Each skin is optional (that mob is then invisible).
inline bool initialize() {
    shutdown();
    silverfishModel = tryLoad({"assets/textures/entity/silverfish/silverfish.png",
                               "assets/textures/entity/silverfish.png"},
                              makeSilverfishParts());
    if (silverfishModel == nullptr)
        std::cerr << "Could not load the silverfish skin\n";
    endermiteModel = tryLoad({"assets/textures/entity/endermite/endermite.png",
                              "assets/textures/entity/endermite.png"},
                             makeEndermiteParts());
    if (endermiteModel == nullptr)
        std::cerr << "Could not load the endermite skin\n";
    return silverfishModel != nullptr || endermiteModel != nullptr;
}

inline const SkinModel* get(bool endermite) {
    return endermite ? endermiteModel.get() : silverfishModel.get();
}

} // namespace SilverfishModel
'''

MOB_HPP = r'''#pragma once

// SILVERFISH and ENDERMITE (MOBAI-FRAMEWORK, header-only): tiny hostile bugs that chew on the
// player. Same brain for both: melee attack, stroll, look around; being hit alerts the others of
// the same kind (HurtByTargetGoal::setAlertOthers). Differences:
//   silverfish : 1 damage, notices the player from 12 blocks
//   endermite  : 2 damage, notices the player from 16 blocks, disappears after 2 minutes
// Not done yet: hiding inside stone (infested blocks) and endermen attacking endermites.

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/silverfish/SilverfishModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>

class Silverfish : public Mob {
  public:
    explicit Silverfish(Vec3 feetPosition, bool endermiteVariant = false)
        : Mob(feetPosition, 0.4f, 0.3f, 8.0f), endermite(endermiteVariant) {
        movementSpeed = 3.7f;
        followRange = endermite ? 16.0f : 12.0f;
        eyeHeight = 0.13f;
        jumpSpeed = 6.5f;
        turnSpeed = 540.0f;
        yaw = AiMath::randomRange(-180.0f, 180.0f);
        sayTimer = AiMath::randomRange(3.0f, 9.0f);
        registerGoals();
    }

    MobType mobType() const override {
        return endermite ? MobType::Endermite : MobType::Silverfish;
    }
    bool isEndermite() const {
        return endermite;
    }
    // main calls this every frame: true when the bug bit the player since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        return takeAttack();
    }

    void onHurt(bool died) override {
        if (endermite) {
            pendingSounds.push_back(died ? MobSound::EndermiteDeath : MobSound::EndermiteHurt);
        } else {
            pendingSounds.push_back(died ? MobSound::SilverfishDeath : MobSound::SilverfishHurt);
        }
    }

    void draw(GLuint shaderProgram) const override {
        const SkinModel* model = SilverfishModel::get(endermite);
        if (model == nullptr)
            return;
        constexpr float Pi = 3.14159265f;
        constexpr float RadToDeg = 57.29577951f;
        constexpr std::size_t MaxParts = SilverfishModel::SilverfishPartCount;
        std::array<float, MaxParts> pitch{};
        std::array<float, MaxParts> yawAngles{};
        std::array<Vec3, MaxParts> offsets{};
        const float t = animTime * 20.0f * 0.9f; // vanilla uses ticks: 0.9 rad per tick
        const std::size_t segments =
            endermite ? SilverfishModel::EndermiteSegments : SilverfishModel::SilverfishSegments;
        for (std::size_t i = 0; i < segments; ++i) {
            const float phase = t + static_cast<float>(i) * 0.15f * Pi;
            const float away = std::abs(static_cast<float>(i) - 2.0f);
            const float yawAmount = endermite ? 0.01f : 0.05f;
            const float sideAmount = endermite ? 0.1f : 0.2f;
            yawAngles[i] = std::cos(phase) * Pi * yawAmount * (1.0f + away) * RadToDeg;
            offsets[i] = Vec3{std::sin(phase) * Pi * sideAmount * away, 0.0f, 0.0f};
        }
        if (!endermite) { // the three plates follow segments 2, 4 and 1
            constexpr std::array<std::size_t, 3> Follow{2, 4, 1};
            for (std::size_t layer = 0; layer < 3; ++layer) {
                yawAngles[7 + layer] = yawAngles[Follow[layer]];
                offsets[7 + layer] = offsets[Follow[layer]];
            }
        }
        const std::size_t count =
            endermite ? SilverfishModel::EndermitePartCount : SilverfishModel::SilverfishPartCount;

        const float progress = deathProgress();
        const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
        const float roll = -90.0f * fall;
        const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
        model->draw(shaderProgram, position, yaw, pitch.data(), count, flash, roll,
                    yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                    Vec3{0.0f, 0.0f, 0.0f}, Vec3{1.0f, 1.0f, 1.0f}, Vec3{1.0f, 0.1f, 0.1f},
                    offsets.data());
    }

  protected:
    void frameStart(World& world, float deltaTime) override {
        (void)world;
        if (endermite) { // an endermite lives for 2 minutes
            lifeSeconds -= deltaTime;
            if (lifeSeconds <= 0.0f)
                dead = true;
        }
    }

    void afterPhysics(float deltaTime) override {
        const bool moving = isMoving();
        animTime += deltaTime;
        walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 6.0f;
        const int stepIndex = static_cast<int>(walkPhase / 3.14159265f);
        if (stepIndex != lastStepIndex) {
            lastStepIndex = stepIndex;
            if (grounded && moving)
                pendingSounds.push_back(endermite ? MobSound::EndermiteStep
                                                  : MobSound::SilverfishStep);
        }
        sayTimer -= deltaTime;
        if (sayTimer <= 0.0f) {
            pendingSounds.push_back(endermite ? MobSound::EndermiteSay : MobSound::SilverfishSay);
            sayTimer = hasTarget() ? AiMath::randomRange(3.0f, 6.0f) : AiMath::randomRange(8.0f, 20.0f);
        }
    }

  private:
    void registerGoals() override {
        constexpr float StrollModifier = 1.2f / 3.7f;
        goalSelector.add<FloatGoal>(1, *this);
        goalSelector.add<MeleeAttackGoal>(4, *this, 1.0f, false);
        goalSelector.add<RandomStrollGoal>(5, *this, StrollModifier);
        goalSelector.add<LookAtPlayerGoal>(6, *this, 6.0f);
        goalSelector.add<RandomLookAroundGoal>(6, *this);

        targetSelector.add<HurtByTargetGoal>(1, *this)->setAlertOthers();
        targetSelector.add<NearestAttackablePlayerGoal>(2, *this, true);
    }

    bool endermite{false};
    float lifeSeconds{120.0f};
    float animTime{0.0f};
    float walkPhase{0.0f};
    float sayTimer{5.0f};
    int lastStepIndex{0};
};

// Convenience name: new Endermite(position).
class Endermite : public Silverfish {
  public:
    explicit Endermite(Vec3 feetPosition) : Silverfish(feetPosition, true) {}
};
'''

DIR = os.path.join(ROOT, "src", "entities", "mobs", "hostile", "silverfish")
NEW_FILES = {os.path.join(DIR, "Silverfish.hpp"): MOB_HPP,
             os.path.join(DIR, "SilverfishModel.hpp"): MODEL_HPP}
for path in NEW_FILES:
    if os.path.exists(path):
        sys.exit(f"Already applied ({path} exists). Nothing changed.")

ENTITY = find("Entity.hpp")
MOB_SOUND = find("MobSound.hpp")
SOUND_MANAGER = find("SoundManager.cpp")
def pick_key_anchor(text):
    """Where the debug spawn keys are: after the first of these key blocks that exists once."""
    for name in ("Wolf", "Endermite", "Silverfish", "Cat", "IronGolem", "Mule", "CaveSpider"):
        anchor = f"        spawn{name}KeyWasDown = spawn{name}KeyDown;\n"
        if text.count(anchor) == 1:
            return anchor
    return "        spawnWolfKeyWasDown = spawnWolfKeyDown;\n"


MAIN = os.path.join(ROOT, "src", "main.cpp")
if not os.path.exists(MAIN):
    sys.exit(f"ERROR: {MAIN} not found (run this from the project root)")

main_text = open(MAIN, encoding="utf-8").read()

# ---- pick two free debug keys
CANDIDATES = ["J", "SEMICOLON", "LEFT_BRACKET", "GRAVE_ACCENT", "HOME", "END", "INSERT", "DELETE",
              "PAGE_UP", "PAGE_DOWN"]
free = [k for k in CANDIDATES if not re.search(r"GLFW_KEY_" + k + r"\b", main_text)]
if len(free) < 2:
    sys.exit("ERROR: no free debug keys found in main.cpp. Nothing changed.")
KEY_SILVERFISH, KEY_ENDERMITE = free[0], free[1]

# ---- MobSound.hpp: widen the enum only if it is still 8 bit
mob_sound_text = open(MOB_SOUND, encoding="utf-8").read()
mob_sound_pairs = [("    Count\n};",
                    "    // SILVERFISH_SOUNDS\n"
                    "    SilverfishSay,\n    SilverfishHurt,\n    SilverfishDeath,\n    SilverfishStep,\n"
                    "    EndermiteSay,\n    EndermiteHurt,\n    EndermiteDeath,\n    EndermiteStep,\n"
                    "    Count\n};")]
if "enum class MobSound : std::uint8_t {" in mob_sound_text:
    mob_sound_pairs.insert(0, ("enum class MobSound : std::uint8_t {",
                               "enum class MobSound : std::uint16_t {"))

KEY_ANCHOR = pick_key_anchor(open(MAIN, encoding="utf-8").read())
BEE_ANCHOR = ("            if (entity->mobType() == MobType::Bee &&\n"
              "                static_cast<Bee*>(entity.get())->attackPlayer(player.position())) {\n")
BITE = r'''            if ((entity->mobType() == MobType::Silverfish || // SILVERFISH / ENDERMITE bite
                 entity->mobType() == MobType::Endermite) &&
                static_cast<Silverfish*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position,
                               entity->mobType() == MobType::Endermite ? 2.0f : 1.0f);
            }
''' + BEE_ANCHOR
KEYS = f'''        // SILVERFISH: {KEY_SILVERFISH} spawns a silverfish, {KEY_ENDERMITE} an endermite (debug keys).
        static bool spawnSilverfishKeyWasDown = false;
        const bool spawnSilverfishKeyDown = glfwGetKey(window, GLFW_KEY_{KEY_SILVERFISH}) == GLFW_PRESS;
        if (spawnSilverfishKeyDown && !spawnSilverfishKeyWasDown && hasTarget && !inventoryOpen &&
            !craftingOpen && !signEditorOpen) {{
            entityManager.spawn(std::make_unique<Silverfish>(spawnPoint()));
        }}
        spawnSilverfishKeyWasDown = spawnSilverfishKeyDown;
        static bool spawnEndermiteKeyWasDown = false;
        const bool spawnEndermiteKeyDown = glfwGetKey(window, GLFW_KEY_{KEY_ENDERMITE}) == GLFW_PRESS;
        if (spawnEndermiteKeyDown && !spawnEndermiteKeyWasDown && hasTarget && !inventoryOpen &&
            !craftingOpen && !signEditorOpen) {{
            entityManager.spawn(std::make_unique<Endermite>(spawnPoint()));
        }}
        spawnEndermiteKeyWasDown = spawnEndermiteKeyDown;
'''
PEARL_ANCHOR = "                    player.teleport(landing);\n"
PEARL_NEW = PEARL_ANCHOR + r'''                    // ENDERMITE: 5 % of ender pearl landings spawn an endermite.
                    if (std::uniform_real_distribution<float>(0.0f, 1.0f)(naturalMobSpawnRandom) < 0.05f)
                        entityManager.spawn(std::make_unique<Endermite>(landing));
'''

PATCHES = {
    ENTITY: [("    Unknown\n};", "    Silverfish, // SILVERFISH\n    Endermite,  // ENDERMITE\n    Unknown\n};")],
    MOB_SOUND: mob_sound_pairs,
    SOUND_MANAGER: [
        ("    case MobSound::Count:\n        break;\n",
         "    // SILVERFISH_SOUNDS\n"
         "    case MobSound::SilverfishSay: return 0.8f;\n"
         "    case MobSound::SilverfishHurt: return 1.0f;\n"
         "    case MobSound::SilverfishDeath: return 1.0f;\n"
         "    case MobSound::SilverfishStep: return 0.4f;\n"
         "    case MobSound::EndermiteSay: return 0.8f;\n"
         "    case MobSound::EndermiteHurt: return 1.0f;\n"
         "    case MobSound::EndermiteDeath: return 1.0f;\n"
         "    case MobSound::EndermiteStep: return 0.4f;\n"
         "    case MobSound::Count:\n        break;\n"),
        ("    };\n    for (const Source& source : sources) {\n",
         "        // SILVERFISH_SOUNDS (every file is optional)\n"
         '        {MobSound::SilverfishSay, "entities/silverfish", numberedNames("say", 3)},\n'
         '        {MobSound::SilverfishHurt, "entities/silverfish", numberedNames("hit", 3)},\n'
         '        {MobSound::SilverfishDeath, "entities/silverfish", {"kill.ogg", "death.ogg"}},\n'
         '        {MobSound::SilverfishStep, "entities/silverfish", numberedNames("step", 4)},\n'
         '        {MobSound::EndermiteSay, "entities/endermite", numberedNames("say", 4)},\n'
         '        {MobSound::EndermiteHurt, "entities/endermite", numberedNames("hit", 4)},\n'
         '        {MobSound::EndermiteDeath, "entities/endermite", {"kill.ogg", "death.ogg"}},\n'
         '        {MobSound::EndermiteStep, "entities/endermite", numberedNames("step", 5)},\n'
         "    };\n    for (const Source& source : sources) {\n"),
    ],
    MAIN: [
        ('#include "entities/mobs/passive/donkey/DonkeyModel.hpp"\n',
         '#include "entities/mobs/passive/donkey/DonkeyModel.hpp"\n'
         '#include "entities/mobs/hostile/silverfish/Silverfish.hpp"      // SILVERFISH\n'
         '#include "entities/mobs/hostile/silverfish/SilverfishModel.hpp" // SILVERFISH\n'),
        ('    if (!DonkeyModel::initialize())\n        std::cerr << "Donkey model unavailable\\n";\n',
         '    if (!DonkeyModel::initialize())\n        std::cerr << "Donkey model unavailable\\n";\n'
         '    if (!SilverfishModel::initialize()) // SILVERFISH\n'
         '        std::cerr << "Silverfish / endermite models unavailable\\n";\n'),
        ("    DonkeyModel::shutdown();\n", "    DonkeyModel::shutdown();\n    SilverfishModel::shutdown(); // SILVERFISH\n"),
        (BEE_ANCHOR, BITE),
        (KEY_ANCHOR, KEY_ANCHOR + KEYS),
        (PEARL_ANCHOR, PEARL_NEW),
    ],
}

results = {}
for path, pairs in PATCHES.items():
    if os.path.exists(path + ".bak_silverfish"):
        sys.exit(f"Already applied ({path}.bak_silverfish exists). Nothing changed.")
    text = open(path, encoding="utf-8").read()
    for old, new in pairs:
        if text.count(old) != 1:
            sys.exit(f"ERROR in {path}: expected 1 match, found {text.count(old)} for:\n{old}\n"
                     "Nothing was changed.")
        text = text.replace(old, new)
    results[path] = text

os.makedirs(DIR, exist_ok=True)
for path, text in results.items():
    shutil.copy2(path, path + ".bak_silverfish")
    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("patched", path)
for path, content in NEW_FILES.items():
    open(path, "w", encoding="utf-8", newline="\n").write(content)
    print("created", path)

# ---- placeholder skins when the real ones are missing
def have(*paths):
    return any(os.path.exists(os.path.join(ROOT, p)) for p in paths)

SKINS = (("silverfish", (118, 118, 124), "assets/textures/entity/silverfish/silverfish.png",
          "assets/textures/entity/silverfish.png"),
         ("endermite", (74, 36, 96), "assets/textures/entity/endermite/endermite.png",
          "assets/textures/entity/endermite.png"))
for name, colour, nested, flat in SKINS:
    if have(nested, flat):
        continue
    try:
        from PIL import Image
    except ImportError:
        print(f"NOTE: no {name} skin and Pillow is missing: put {nested} in place by hand.")
        continue
    import random
    random.seed(name)
    image = Image.new("RGBA", (64, 32))
    for y in range(32):
        for x in range(64):
            shade = random.randint(-14, 14)
            image.putpixel((x, y), tuple(max(0, min(255, c + shade)) for c in colour) + (255,))
    out = os.path.join(ROOT, nested)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    image.save(out)
    print(f"PLACEHOLDER skin generated: {out}  (replace it with the real {name}.png)")

print(f"\nDone. Debug keys: {KEY_SILVERFISH} = silverfish, {KEY_ENDERMITE} = endermite. "
      "Rebuild the whole project (MobSound.hpp changed).")
