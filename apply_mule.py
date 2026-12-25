#!/usr/bin/env python3
"""apply_mule.py - adds the MULE as a variant of the Donkey.

Usage: python3 apply_mule.py [project_root]

  * Entity.hpp        : MobType::Mule (before Unknown, nothing shifts)
  * Donkey.hpp / .cpp : Donkey(Vec3, bool baby = false, bool mule = false)
                        mule: 1.3 x 1.6 hitbox, model scale 0.92 (donkey 0.87), mule skins
  * DonkeyModel.*     : get(bool mule) / getFoal(bool mule); loads mule.png / mule_baby.png
                        (missing mule skins fall back to the donkey skin, the game still starts)
  * Breeding.cpp      : horse + donkey (golden carrot to both) -> a MULE foal.
                        Mules cannot breed (they are not in isBreedable()).
  * EntityManager.cpp : mules herd with other mules
  * main.cpp          : the baby factory knows MobType::Mule + debug key F7
Skins go in assets/textures/entity/horse/ (mule.png, mule_baby.png, both 64x64).
Backups: <file>.bak_mule. Nothing is written unless EVERY patch matches.
"""
import os
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."


def find(name):
    hits = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "Decompiled", "decompiled", "build")]
        if name in files:
            hits.append(os.path.join(base, name))
    if len(hits) > 1:  # several copies (src/, end/ ...): prefer src/
        pref = [h for h in hits if os.sep + "src" + os.sep in os.path.abspath(h)
                and os.sep + "end" + os.sep not in os.path.abspath(h)]
        if len(pref) == 1:
            hits = pref
    if len(hits) != 1:
        sys.exit(f"ERROR: expected exactly one {name}, found {len(hits)}: {hits}")
    return hits[0]


PATCHES = {}  # path -> list of (old, new)


def add(name, pairs, path=None):
    PATCHES[path or find(name)] = pairs


add("Entity.hpp", [("    Unknown\n};", "    Mule, // MULE\n    Unknown\n};")])

add("Donkey.hpp", [
    ("    explicit Donkey(Vec3 feetPosition, bool baby = false);\n",
     "    // muleVariant: the sterile horse-donkey cross (same brain, own skins and size).\n"
     "    explicit Donkey(Vec3 feetPosition, bool baby = false, bool muleVariant = false);\n"),
    ("    MobType mobType() const override {\n        return MobType::Donkey;\n    }\n",
     "    MobType mobType() const override {\n"
     "        return mule ? MobType::Mule : MobType::Donkey;\n    }\n"
     "    bool isMule() const {\n        return mule;\n    }\n"),
    ("    float sayTimer{10.0f};\n};", "    float sayTimer{10.0f};\n    bool mule{false};\n};"),
])

add("Donkey.cpp", [
    ("constexpr float ModelSize = 0.87f; // a donkey is a bit smaller than a horse\n",
     "constexpr float ModelSize = 0.87f; // a donkey is a bit smaller than a horse\n"
     "constexpr float MuleModelSize = 0.92f; // a mule is a little bigger than a donkey\n"),
    ("Donkey::Donkey(Vec3 feetPosition, bool baby)\n"
     "    : HerdMob(feetPosition, Width, Height, randomRange(15.0f, 30.0f)) {\n",
     "Donkey::Donkey(Vec3 feetPosition, bool baby, bool muleVariant)\n"
     "    : HerdMob(feetPosition, muleVariant ? 1.3f : Width, muleVariant ? 1.6f : Height,\n"
     "              randomRange(15.0f, 30.0f)),\n"
     "      mule(muleVariant) {\n"),
    ("    eyeHeight = EyeHeight;\n", "    eyeHeight = mule ? EyeHeight * 1.06f : EyeHeight;\n"),
    ("if (const SkinModel* foal = DonkeyModel::getFoal()) {",
     "if (const SkinModel* foal = DonkeyModel::getFoal(mule)) {"),
    ("    const SkinModel* model = DonkeyModel::get();\n",
     "    const SkinModel* model = DonkeyModel::get(mule);\n"),
    ("    const float scale = modelScale() * ModelSize;\n",
     "    const float scale = modelScale() * (mule ? MuleModelSize : ModelSize);\n"),
])

add("DonkeyModel.hpp", [
    ("const SkinModel* get();\n",
     "// mule = true: the mule skins (same shape; falls back to the donkey skin if missing).\n"
     "const SkinModel* get(bool mule = false);\n"),
    ("const SkinModel* getFoal();\n", "const SkinModel* getFoal(bool mule = false);\n"),
])

add("DonkeyModel.cpp", [
    ("std::unique_ptr<SkinModel> foalModel;\n",
     "std::unique_ptr<SkinModel> foalModel;\n"
     "std::unique_ptr<SkinModel> muleModel;\n"
     "std::unique_ptr<SkinModel> muleFoalModel;\n"),
    ("    return model != nullptr;\n",
     "    // The mule skins are optional: without them a mule is drawn with the donkey skin.\n"
     "    muleModel = std::make_unique<SkinModel>(\"assets/textures/entity/horse/mule.png\",\n"
     "                                            makeParts(), PixelScale);\n"
     "    if (!muleModel->isValid()) {\n"
     "        std::cerr << \"Could not load the mule skin\\n\";\n"
     "        muleModel.reset();\n"
     "    }\n"
     "    muleFoalModel = std::make_unique<SkinModel>(\n"
     "        \"assets/textures/entity/horse/mule_baby.png\", makeFoalParts(), PixelScale);\n"
     "    if (!muleFoalModel->isValid()) {\n"
     "        std::cerr << \"Could not load the mule foal skin\\n\";\n"
     "        muleFoalModel.reset();\n"
     "    }\n"
     "    return model != nullptr;\n"),
    ("void shutdown() {\n    model.reset();\n    foalModel.reset();\n}\n",
     "void shutdown() {\n    model.reset();\n    foalModel.reset();\n"
     "    muleModel.reset();\n    muleFoalModel.reset();\n}\n"),
    ("const SkinModel* get() {\n    return model.get();\n}\n\n"
     "const SkinModel* getFoal() {\n    return foalModel.get();\n}\n",
     "const SkinModel* get(bool mule) {\n"
     "    return mule && muleModel != nullptr ? muleModel.get() : model.get();\n}\n\n"
     "const SkinModel* getFoal(bool mule) {\n"
     "    return mule && muleFoalModel != nullptr ? muleFoalModel.get() : foalModel.get();\n}\n"),
])

add("Breeding.cpp", [
    ("constexpr float RadToDeg = 57.29577951f;\n",
     "constexpr float RadToDeg = 57.29577951f;\n\n"
     "// MULE: a horse and a donkey can mate; their foal is a mule.\n"
     "bool canMate(MobType a, MobType b) {\n"
     "    return a == b || (a == MobType::Horse && b == MobType::Donkey) ||\n"
     "           (a == MobType::Donkey && b == MobType::Horse);\n}\n\n"
     "MobType offspringType(MobType a, MobType b) {\n"
     "    return a == b ? a : MobType::Mule;\n}\n"),
    ("other->mobType() != entity->mobType() ||",
     "!canMate(entity->mobType(), other->mobType()) ||"),
    ("factory(entity->mobType(), middle, world)",
     "factory(offspringType(entity->mobType(), partner->mobType()), middle, world)"),
])

add("EntityManager.cpp", [
    ("if (type != MobType::Horse && type != MobType::Donkey && type != MobType::Llama) {",
     "if (type != MobType::Horse && type != MobType::Donkey && type != MobType::Llama &&\n"
     "            type != MobType::Mule) {"),
])

MAIN = os.path.join(ROOT, "src", "main.cpp")
if not os.path.exists(MAIN):
    sys.exit(f"ERROR: {MAIN} not found (run this from the project root)")
KEY_ANCHOR = "        spawnWolfKeyWasDown = spawnWolfKeyDown;\n"
add(None, [
    ("        case MobType::Donkey:\n            return std::make_unique<Donkey>(position, true);\n",
     "        case MobType::Donkey:\n            return std::make_unique<Donkey>(position, true);\n"
     "        case MobType::Mule: // MULE: the foal of a horse and a donkey\n"
     "            return std::make_unique<Donkey>(position, true, true);\n"),
    (KEY_ANCHOR, KEY_ANCHOR +
     "        // MULE: F7 spawns a mule where you aim (debug key).\n"
     "        static bool spawnMuleKeyWasDown = false;\n"
     "        const bool spawnMuleKeyDown = glfwGetKey(window, GLFW_KEY_F7) == GLFW_PRESS;\n"
     "        if (spawnMuleKeyDown && !spawnMuleKeyWasDown && hasTarget && !inventoryOpen &&\n"
     "            !craftingOpen && !signEditorOpen) {\n"
     "            entityManager.spawn(std::make_unique<Donkey>(spawnPoint(), false, true));\n"
     "        }\n"
     "        spawnMuleKeyWasDown = spawnMuleKeyDown;\n"),
], path=MAIN)

# ---- phase 1: validate everything, phase 2: write
results = {}
for path, pairs in PATCHES.items():
    if os.path.exists(path + ".bak_mule"):
        sys.exit(f"Already applied ({path}.bak_mule exists). Nothing changed.")
    text = open(path, encoding="utf-8").read()
    for old, new in pairs:
        if text.count(old) != 1:
            sys.exit(f"ERROR in {path}: expected 1 match, found {text.count(old)} for:\n{old}\n"
                     "Nothing was changed.")
        text = text.replace(old, new)
    results[path] = text
for path, text in results.items():
    shutil.copy2(path, path + ".bak_mule")
    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("patched", path)

tex = os.path.join(ROOT, "assets", "textures", "entity", "horse")
for name in ("mule.png", "mule_baby.png"):
    if not os.path.exists(os.path.join(tex, name)):
        print(f"NOTE: {os.path.join(tex, name)} is missing (the mule will use the donkey skin).")
print("\nDone. Feed a horse AND a donkey golden carrots to get a mule foal, or press F7 to spawn one.")
