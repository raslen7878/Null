#!/usr/bin/env python3
"""
Apply basic Villager entity (Phase 1)
Supports both root layout and src/ layout.
"""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent

# Detect source root
if (ROOT / "src").is_dir():
    SRC = ROOT / "src"
else:
    SRC = ROOT

VILLAGER_DIR = SRC / "entities" / "mobs" / "passive" / "villager"

# ---------------------------------------------------------------------------
# File contents
# ---------------------------------------------------------------------------

VILLAGER_MODEL_HPP = r'''#pragma once

#include "entities/render/SkinModel.hpp"

namespace VillagerModel {

enum Part {
    Head,
    Nose,
    Hat,
    Body,
    Jacket,
    Arms,
    RightArm,
    LeftArm,
    RightLeg,
    LeftLeg,
    PartCount
};

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get();
const SkinModel* getBaby();

}
'''

VILLAGER_MODEL_CPP = r'''#include "entities/mobs/passive/villager/VillagerModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> adultModel;
std::unique_ptr<SkinModel> babyModel;

constexpr float PixelScale = 0.9375f / 16.0f;  // same as ZombieModel

std::vector<ModelPart> villagerParts() {
    std::vector<ModelPart> parts(VillagerModel::PartCount);

    // Head  texOffs(0, 0)  8x10x8
    parts[VillagerModel::Head] = {
        {0.0f, 24.0f, 0.0f},
        {-4.0f, 0.0f, -4.0f},
        { 4.0f, 10.0f,  4.0f},
        0, 0
    };

    // Nose  texOffs(24, 0)  – attached to head
    parts[VillagerModel::Nose] = {
        {0.0f, 26.0f, 0.0f},
        {-1.0f, -1.0f, -6.0f},
        { 1.0f,  3.0f, -4.0f},
        24, 0,
        0.0f, false, 1.0f,
        VillagerModel::Head          // parent
    };

    // Hat  texOffs(32, 0)  with slight inflate
    parts[VillagerModel::Hat] = {
        {0.0f, 24.0f, 0.0f},
        {-4.0f, 0.0f, -4.0f},
        { 4.0f, 10.0f,  4.0f},
        32, 0,
        0.5f                         // inflate
    };

    // Body  texOffs(16, 20)
    parts[VillagerModel::Body] = {
        {0.0f, 12.0f, 0.0f},
        {-4.0f, 0.0f, -3.0f},
        { 4.0f, 12.0f,  3.0f},
        16, 20
    };

    // Jacket  texOffs(0, 38)
    parts[VillagerModel::Jacket] = {
        {0.0f, 12.0f, 0.0f},
        {-4.0f, 0.0f, -3.0f},
        { 4.0f, 18.0f,  3.0f},
        0, 38,
        0.5f
    };

    // Arms middle  texOffs(40, 38)
    parts[VillagerModel::Arms] = {
        {0.0f, 20.0f, -1.0f},
        {-4.0f,  0.0f, -2.0f},
        { 4.0f,  4.0f,  2.0f},
        40, 38
    };

    // Right arm  texOffs(44, 22)
    parts[VillagerModel::RightArm] = {
        {-6.0f, 22.0f, 0.0f},
        {-2.0f, -8.0f, -2.0f},
        { 2.0f,  0.0f,  2.0f},
        44, 22
    };

    // Left arm
    parts[VillagerModel::LeftArm] = {
        {6.0f, 22.0f, 0.0f},
        {-2.0f, -8.0f, -2.0f},
        { 2.0f,  0.0f,  2.0f},
        44, 22
    };

    // Right leg  texOffs(0, 22)
    parts[VillagerModel::RightLeg] = {
        {-2.0f, 12.0f, 0.0f},
        {-2.0f, -12.0f, -2.0f},
        { 2.0f,   0.0f,  2.0f},
        0, 22
    };

    // Left leg
    parts[VillagerModel::LeftLeg] = {
        {2.0f, 12.0f, 0.0f},
        {-2.0f, -12.0f, -2.0f},
        { 2.0f,   0.0f,  2.0f},
        0, 22
    };

    return parts;
}

} // namespace

namespace VillagerModel {

bool initialize() {
    const char* path = "assets/textures/entity/villager/villager.png";

    adultModel = std::make_unique<SkinModel>(path, villagerParts(), PixelScale);
    if (!adultModel || !adultModel->isValid()) {
        std::cerr << "Could not load villager skin '" << path << "'\n";
        shutdown();
        return false;
    }

    // Simple baby version (half scale)
    babyModel = std::make_unique<SkinModel>(path, villagerParts(), PixelScale * 0.5f);
    if (!babyModel || !babyModel->isValid()) {
        std::cerr << "Warning: could not create baby villager model\n";
    }

    return true;
}

void shutdown() {
    adultModel.reset();
    babyModel.reset();
}

const SkinModel* get() {
    return adultModel.get();
}

const SkinModel* getBaby() {
    return babyModel ? babyModel.get() : adultModel.get();
}

}
'''

VILLAGER_HPP = r'''#pragma once

#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/villager/VillagerModel.hpp"

class Villager : public Mob {
public:
    explicit Villager(Vec3 position, bool baby = false);

    MobType mobType() const override { return MobType::Villager; }
    const SkinModel* skinModel() const override;

    void registerGoals() override;

private:
    bool isBaby_ = false;
};
'''

VILLAGER_CPP = r'''#include "entities/mobs/passive/villager/Villager.hpp"

#include "entities/ai/goal/FloatGoal.hpp"
#include "entities/ai/goal/PanicGoal.hpp"
#include "entities/ai/goal/RandomStrollGoal.hpp"
#include "entities/ai/goal/LookAtPlayerGoal.hpp"
#include "entities/ai/goal/RandomLookAroundGoal.hpp"

Villager::Villager(Vec3 position, bool baby)
    : Mob(position)
    , isBaby_(baby)
{
    moveControl.setSpeedModifier(0.5f);
    setBaby(baby);
}

const SkinModel* Villager::skinModel() const {
    return isBaby_ ? VillagerModel::getBaby() : VillagerModel::get();
}

void Villager::registerGoals() {
    goalSelector.add(0, std::make_unique<FloatGoal>(*this));
    goalSelector.add(1, std::make_unique<PanicGoal>(*this, 0.7f));
    goalSelector.add(2, std::make_unique<RandomStrollGoal>(*this, 0.5f));
    goalSelector.add(3, std::make_unique<LookAtPlayerGoal>(*this, 6.0f));
    goalSelector.add(4, std::make_unique<RandomLookAroundGoal>(*this));
}
'''

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def write_file(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.lstrip('\n'), encoding="utf-8")
    print(f"  wrote {path.relative_to(ROOT)}")

def patch_entity_hpp():
    candidates = [
        SRC / "entities" / "core" / "Entity.hpp",
        SRC / "Entity.hpp",
        ROOT / "entities" / "core" / "Entity.hpp",
    ]
    path = next((p for p in candidates if p.exists()), None)
    if not path:
        print("  [!] Entity.hpp not found – add MobType::Villager manually")
        return

    text = path.read_text(encoding="utf-8")
    if re.search(r'\bVillager\b', text):
        print("  Entity.hpp already contains Villager")
        return

    for pat, repl in [
        (r"(Cow\s*,)", r"\1\n    Villager,"),
        (r"(Pig\s*,)", r"\1\n    Villager,"),
        (r"(Chicken\s*,)", r"\1\n    Villager,"),
        (r"(enum\s+class\s+MobType\s*\{)", r"\1\n    Villager,"),
    ]:
        new, n = re.subn(pat, repl, text, count=1)
        if n:
            path.write_text(new, encoding="utf-8")
            print(f"  patched {path.relative_to(ROOT)} (added MobType::Villager)")
            return

    print("  [!] Could not auto-add MobType::Villager – add it manually")

def patch_main_cpp():
    candidates = [
        SRC / "main.cpp",
        ROOT / "main.cpp",
    ]
    path = next((p for p in candidates if p.exists()), None)
    if not path:
        print("  [!] main.cpp not found")
        return

    text = path.read_text(encoding="utf-8")
    changed = False

    include = '#include "entities/mobs/passive/villager/VillagerModel.hpp"'
    if include not in text:
        # Try to insert after ZombieModel include
        if 'ZombieModel.hpp' in text:
            text = text.replace(
                '#include "entities/mobs/hostile/zombie/ZombieModel.hpp"',
                '#include "entities/mobs/hostile/zombie/ZombieModel.hpp"\n' + include
            )
            changed = True
            print("  added include")
        else:
            print("  [!] Could not find place to insert include")

    if "VillagerModel::initialize" not in text:
        if "ZombieModel::initialize" in text:
            text = text.replace(
                "ZombieModel::initialize();",
                "ZombieModel::initialize();\n    VillagerModel::initialize();"
            )
            changed = True
            print("  added initialize()")
        else:
            print("  [!] Could not find ZombieModel::initialize()")

    if "VillagerModel::shutdown" not in text:
        if "ZombieModel::shutdown" in text:
            text = text.replace(
                "ZombieModel::shutdown();",
                "ZombieModel::shutdown();\n    VillagerModel::shutdown();"
            )
            changed = True
            print("  added shutdown()")
        else:
            print("  [!] Could not find ZombieModel::shutdown()")

    if changed:
        path.write_text(text, encoding="utf-8")
        print(f"  patched {path.relative_to(ROOT)}")

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("Applying basic Villager (Phase 1)...")
    print(f"Source root detected: {SRC}")
    print(f"Writing to: {VILLAGER_DIR}")

    write_file(VILLAGER_DIR / "VillagerModel.hpp", VILLAGER_MODEL_HPP)
    write_file(VILLAGER_DIR / "VillagerModel.cpp", VILLAGER_MODEL_CPP)
    write_file(VILLAGER_DIR / "Villager.hpp", VILLAGER_HPP)
    write_file(VILLAGER_DIR / "Villager.cpp", VILLAGER_CPP)

    print()
    patch_entity_hpp()
    patch_main_cpp()

    print("\nDone.")
    print("Next:")
    print("  1. Make sure assets/textures/entity/villager/villager.png exists")
    print("  2. Add MobType::Villager manually if the script couldn't")
    print("  3. Rebuild")

if __name__ == "__main__":
    main()
