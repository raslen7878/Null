#!/usr/bin/env python3
"""REDSTONE_STRAY: the stray, a skeleton variant that lives in snowy biomes.

Run from the project root:   python3 apply_stray.py [--dry-run]
Works the way the zombie / husk / drowned do: it is the same Skeleton class with another skin that
follows the biome, so every existing rule (spawning, sun burning, shooting, xp, loot, sounds, save)
keeps working and no new MobType is needed.
  - a skeleton standing in a snowy biome (snowy plains / taiga, ice spikes, frozen ocean / river,
    snowy slopes, frozen peaks, grove, snowy beach) is drawn with assets/textures/entity/skeleton/stray.png
    and stray_overlay.png (the overlay is painted onto the skin: a flat hood and clothes)
  - everywhere else it is the normal skeleton
NOT done yet: the stray's slowness arrows (needs Arrow.cpp / main.cpp; ask for the next step).
Files: SkeletonModel.hpp/.cpp, Skeleton.hpp/.cpp. Backups: *.before_stray.
Writes nothing unless every anchor is found.
"""
import sys
from pathlib import Path

MARK = "REDSTONE_STRAY"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name):
    p = Path("src/entities/mobs/hostile/skeleton") / name
    if p.is_file():
        return p
    hits = [h for h in Path(".").rglob(name)
            if "skeleton" in h.parts and ".before" not in h.name and "build" not in h.parts]
    if len(hits) == 1:
        return hits[0]
    die(f"{name} not found. Run from the project root.")


files = {n: find(n) for n in ("SkeletonModel.hpp", "SkeletonModel.cpp", "Skeleton.hpp", "Skeleton.cpp")}
texts = {n: p.read_text(encoding="utf-8") for n, p in files.items()}
if any(MARK in t for t in texts.values()):
    print(f"{MARK}: already applied.")
    sys.exit(0)


def rep(name, old, new, label):
    t = texts[name]
    if t.count(old) != 1:
        die(f"anchor not found exactly once in {name}: {label}")
    texts[name] = t.replace(old, new, 1)


# ---- SkeletonModel.hpp ---------------------------------------------------------------
rep("SkeletonModel.hpp",
    "const SkinModel* get(int bowFrame = 0);   // 0 idle bow, 1..3 the drawing frames (SKELETON_PULL)",
    "const SkinModel* get(int bowFrame = 0, bool stray = false);   // 0 idle bow, 1..3 the drawing frames (SKELETON_PULL); REDSTONE_STRAY",
    "get() declaration")

# ---- SkeletonModel.cpp ---------------------------------------------------------------
rep("SkeletonModel.cpp",
    'constexpr const char* SkinPath = "assets/textures/entity/skeleton/skeleton.png";\n',
    'constexpr const char* SkinPath = "assets/textures/entity/skeleton/skeleton.png";\n'
    '// REDSTONE_STRAY\n'
    'constexpr const char* StraySkinPath = "assets/textures/entity/skeleton/stray.png";\n'
    'constexpr const char* StrayOverlayPath = "assets/textures/entity/skeleton/stray_overlay.png";\n',
    "SkinPath")
rep("SkeletonModel.cpp",
    "std::unique_ptr<SkinModel> skeletonModel;\nstd::unique_ptr<SkinModel> pullModels[3];\n",
    "std::unique_ptr<SkinModel> skeletonModel;\nstd::unique_ptr<SkinModel> pullModels[3];\n"
    "std::unique_ptr<SkinModel> strayModel;   // REDSTONE_STRAY\nstd::unique_ptr<SkinModel> strayPullModels[3];\n",
    "model variables")
rep("SkeletonModel.cpp",
    "bool buildSkinWithVoxels(const std::vector<Voxel>& voxels, LoadedImage& out) {\n"
    "    LoadedImage skin;\n"
    "    if (!loadPngRgba(SkinPath, skin) || skin.width != 64 || skin.height != 32) return false;\n",
    "bool buildSkinWithVoxels(const std::vector<Voxel>& voxels, LoadedImage& out,\n"
    "                         const char* skinPath = SkinPath, const char* overlayPath = nullptr) {\n"
    "    LoadedImage skin;\n"
    "    if (!loadPngRgba(skinPath, skin) || skin.width != 64 || skin.height != 32) return false;\n"
    "    if (overlayPath != nullptr) {   // REDSTONE_STRAY: paint the overlay (hood, clothes) onto the skin\n"
    "        LoadedImage overlay;\n"
    "        if (loadPngRgba(overlayPath, overlay) && overlay.width == 64 && overlay.height == 32) {\n"
    "            for (std::size_t i = 0; i < static_cast<std::size_t>(64) * 32; ++i) {\n"
    "                const float alpha = static_cast<float>(overlay.rgba[i * 4 + 3]) / 255.0f;\n"
    "                if (alpha <= 0.0f) continue;\n"
    "                for (int c = 0; c < 3; ++c) {\n"
    "                    skin.rgba[i * 4 + c] = static_cast<unsigned char>(\n"
    "                        static_cast<float>(overlay.rgba[i * 4 + c]) * alpha\n"
    "                        + static_cast<float>(skin.rgba[i * 4 + c]) * (1.0f - alpha) + 0.5f);\n"
    "                }\n"
    "                skin.rgba[i * 4 + 3] = 255;\n"
    "            }\n"
    "        }\n"
    "    }\n",
    "buildSkinWithVoxels")
rep("SkeletonModel.cpp",
    "std::unique_ptr<SkinModel> makeVoxelModel(const char* bowPath) {\n"
    "    std::vector<Voxel> voxels;\n"
    "    LoadedImage image;\n"
    "    if (!loadBowVoxels(bowPath, voxels) || !buildSkinWithVoxels(voxels, image)) return nullptr;\n",
    "std::unique_ptr<SkinModel> makeVoxelModel(const char* bowPath, bool stray = false) {\n"
    "    std::vector<Voxel> voxels;\n"
    "    LoadedImage image;\n"
    "    if (!loadBowVoxels(bowPath, voxels)\n"
    "        || !buildSkinWithVoxels(voxels, image, stray ? StraySkinPath : SkinPath,\n"
    "                                stray ? StrayOverlayPath : nullptr)) return nullptr;   // REDSTONE_STRAY\n",
    "makeVoxelModel")
rep("SkeletonModel.cpp",
    '    const char* arrowPath = "assets/textures/entity/arrow/arrow.png";\n',
    "    // REDSTONE_STRAY: the stray; if its files are missing it simply stays a normal skeleton\n"
    "    strayModel = makeVoxelModel(BowPath, true);\n"
    "    if (strayModel != nullptr) {\n"
    "        for (int frame = 0; frame < 3; ++frame) strayPullModels[frame] = makeVoxelModel(PullPaths[frame], true);\n"
    "    }\n"
    '    const char* arrowPath = "assets/textures/entity/arrow/arrow.png";\n',
    "initialize arrow path")
rep("SkeletonModel.cpp",
    "    skeletonModel.reset();\n    for (auto& model : pullModels) model.reset();\n",
    "    skeletonModel.reset();\n    for (auto& model : pullModels) model.reset();\n"
    "    strayModel.reset();   // REDSTONE_STRAY\n    for (auto& model : strayPullModels) model.reset();\n",
    "shutdown")
rep("SkeletonModel.cpp",
    "const SkinModel* get(int bowFrame) {\n"
    "    if (bowFrame >= 1 && bowFrame <= 3 && pullModels[bowFrame - 1]) return pullModels[bowFrame - 1].get();\n"
    "    return skeletonModel.get();\n"
    "}\n",
    "const SkinModel* get(int bowFrame, bool stray) {\n"
    "    if (stray && strayModel != nullptr) {   // REDSTONE_STRAY\n"
    "        if (bowFrame >= 1 && bowFrame <= 3 && strayPullModels[bowFrame - 1]) {\n"
    "            return strayPullModels[bowFrame - 1].get();\n"
    "        }\n"
    "        return strayModel.get();\n"
    "    }\n"
    "    if (bowFrame >= 1 && bowFrame <= 3 && pullModels[bowFrame - 1]) return pullModels[bowFrame - 1].get();\n"
    "    return skeletonModel.get();\n"
    "}\n",
    "get() definition")

# ---- Skeleton.hpp ----------------------------------------------------------------------
rep("Skeleton.hpp",
    "protected:\n    void beforePhysics(float deltaTime) override;\n",
    "    bool isStray() const { return stray; }   // REDSTONE_STRAY: the skin of a snowy biome\n\n"
    "protected:\n    void frameStart(World& world, float deltaTime) override;   // REDSTONE_STRAY\n"
    "    void beforePhysics(float deltaTime) override;\n",
    "protected section")
rep("Skeleton.hpp",
    "    float strafeVelZ{0.0f};\n",
    "    float strafeVelZ{0.0f};\n    bool stray{false};   // REDSTONE_STRAY\n",
    "member")

# ---- Skeleton.cpp ----------------------------------------------------------------------
rep("Skeleton.cpp",
    '#include "Player.hpp"\n#include "World.hpp"\n',
    '#include "biomes/Biome.hpp"   // REDSTONE_STRAY\n#include "Player.hpp"\n#include "World.hpp"\n',
    "includes")
rep("Skeleton.cpp",
    "// SKELETON_AI: strafing - the body keeps facing the player while it slides sideways / back and forth.\n"
    "void Skeleton::beforePhysics(float deltaTime) {",
    "// REDSTONE_STRAY: in a snowy biome the skeleton is a stray (own skin), like husk / drowned for the zombie.\n"
    "void Skeleton::frameStart(World& world, float deltaTime) {\n"
    "    (void)deltaTime;\n"
    "    const int blockX = static_cast<int>(std::floor(position.x));\n"
    "    const int blockZ = static_cast<int>(std::floor(position.z));\n"
    "    switch (world.biomeAtWorld(blockX, blockZ)) {\n"
    "    case BiomeType::SnowyPlains: case BiomeType::SnowyTaiga: case BiomeType::IceSpikes:\n"
    "    case BiomeType::FrozenRiver: case BiomeType::FrozenOcean: case BiomeType::DeepFrozenOcean:\n"
    "    case BiomeType::SnowySlopes: case BiomeType::FrozenPeaks: case BiomeType::Grove:\n"
    "    case BiomeType::SnowyBeach:\n"
    "        stray = true;\n"
    "        break;\n"
    "    default:\n"
    "        stray = false;\n"
    "        break;\n"
    "    }\n"
    "}\n\n"
    "// SKELETON_AI: strafing - the body keeps facing the player while it slides sideways / back and forth.\n"
    "void Skeleton::beforePhysics(float deltaTime) {",
    "beforePhysics")
rep("Skeleton.cpp",
    "    const SkinModel* model = SkeletonModel::get(bowFrame);\n",
    "    const SkinModel* model = SkeletonModel::get(bowFrame, stray);   // REDSTONE_STRAY\n",
    "draw model")

if DRY:
    print(f"{MARK}: would patch " + ", ".join(str(p) for p in files.values()) + ".")
    sys.exit(0)
for n, p in files.items():
    bk = p.with_name(p.name + ".before_stray")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(texts[n], encoding="utf-8")
print(f"{MARK}: done. Now run cbuild. A skeleton in a snowy biome shows the stray skin "
      "(press ; to spawn one there).")
