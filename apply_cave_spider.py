#!/usr/bin/env python3
"""apply_cave_spider.py - adds the CAVE SPIDER as a variant of the existing Spider.

Usage:   python3 apply_cave_spider.py [project_root]      (default: current folder)

What it does
  * Entity.hpp        : adds MobType::CaveSpider (before Unknown, so old values do not shift)
  * Spider.hpp / .cpp : Spider(Vec3, bool caveVariant = false)
                        cave: 0.7 x 0.5 hitbox, 12 HP, drawn at 70 % scale, narrow body
  * SpiderModel.*     : second model with its own skin, SpiderModel::get(bool cave)
  * texture           : if assets/textures/entity/spider/cave_spider.png is missing, a teal-tinted
                        copy of spider.png is generated (needs Pillow). Replace it with the real
                        vanilla texture when you can.
Backups are saved next to each file as <name>.bak_cave_spider.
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
    if len(hits) > 1:  # several copies (e.g. src/ and end/): prefer the one under src/
        preferred = [h for h in hits if os.sep + "src" + os.sep in os.path.abspath(h)
                     and os.sep + "end" + os.sep not in os.path.abspath(h)]
        if len(preferred) == 1:
            hits = preferred
    if len(hits) != 1:
        sys.exit(f"ERROR: expected exactly one {name}, found {len(hits)}: {hits}")
    return hits[0]


def patch(path, pairs):
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    if os.path.exists(path + ".bak_cave_spider"):
        print(f"skip   {path} (already patched)")
        return
    for old, new in pairs:
        count = text.count(old)
        if count != 1:
            sys.exit(f"ERROR in {path}: expected 1 match, found {count} for:\n{old}")
        text = text.replace(old, new)
    shutil.copy2(path, path + ".bak_cave_spider")
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print(f"patched {path}")


# ---------------------------------------------------------------- Entity.hpp
patch(find("Entity.hpp"), [(
    "    Witch, // REDSTONE_WITCH\n    Unknown\n",
    "    Witch, // REDSTONE_WITCH\n    CaveSpider, // CAVE_SPIDER\n    Unknown\n",
)])

# ---------------------------------------------------------------- Spider.hpp
patch(find("Spider.hpp"), [
    ("    explicit Spider(Vec3 feetPosition);\n",
     "    // caveVariant: the small poisonous cave spider (same brain, smaller body).\n"
     "    explicit Spider(Vec3 feetPosition, bool caveVariant = false);\n"),
    ("    MobType mobType() const override {\n        return MobType::Spider;\n    }\n",
     "    MobType mobType() const override {\n"
     "        return caveSpider ? MobType::CaveSpider : MobType::Spider;\n    }\n"
     "    bool isCaveSpider() const {\n        return caveSpider;\n    }\n"
     "    // main: after attackPlayer() returns true, apply Poison to the player when this is true\n"
     "    // (vanilla: Easy none, Normal 7 s, Hard 15 s).\n"
     "    bool poisonsOnHit() const {\n        return caveSpider;\n    }\n"),
    ("    bool nighttimeActive{false};\n};",
     "    bool nighttimeActive{false};\n    bool caveSpider{false};\n};"),
])

# ---------------------------------------------------------------- Spider.cpp
patch(find("Spider.cpp"), [
    ("Spider::Spider(Vec3 feetPosition) : Mob(feetPosition, 1.4f, 0.9f, 16.0f) {\n",
     "Spider::Spider(Vec3 feetPosition, bool caveVariant)\n"
     "    : Mob(feetPosition, caveVariant ? 0.7f : 1.4f, caveVariant ? 0.5f : 0.9f,\n"
     "          caveVariant ? 12.0f : 16.0f),\n"
     "      caveSpider(caveVariant) {\n"),
    ("    eyeHeight = EyeHeight;\n",
     "    eyeHeight = caveSpider ? EyeHeight * 0.7f : EyeHeight;\n"),
    ("    wideBody = true;",
     "    wideBody = !caveSpider;"),
    ("    yaw = randomRange(-180.0f, 180.0f);\n",
     "    nighttimeActive = caveSpider; // cave spiders live in the dark: always hostile\n"
     "    yaw = randomRange(-180.0f, 180.0f);\n"),
    ("    const SkinModel* model = SpiderModel::get();\n",
     "    const SkinModel* model = SpiderModel::get(caveSpider);\n"),
    ("                Vec3{0.0f, 0.4f * pitchBlend, 0.15f * pitchBlend});\n",
     "                Vec3{0.0f, 0.4f * pitchBlend, 0.15f * pitchBlend},\n"
     "                caveSpider ? Vec3{0.7f, 0.7f, 0.7f} : Vec3{1.0f, 1.0f, 1.0f});\n"),
])

# ---------------------------------------------------------------- SpiderModel.hpp
patch(find("SpiderModel.hpp"), [(
    "const SkinModel* get();\n",
    "// cave = true: the cave spider skin (same shape; Spider::draw scales the body to 70 %).\n"
    "const SkinModel* get(bool cave = false);\n",
)])

# ---------------------------------------------------------------- SpiderModel.cpp
model_cpp = find("SpiderModel.cpp")
with open(model_cpp, encoding="utf-8") as handle:
    current = handle.read()
if "caveModel" in current or os.path.exists(model_cpp + ".bak_cave_spider"):
    print(f"skip   {model_cpp} (already patched)")
else:
    shutil.copy2(model_cpp, model_cpp + ".bak_cave_spider")
    with open(model_cpp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write('''#include "entities/mobs/hostile/spider/SpiderModel.hpp"

#include <iostream>
#include <memory>
#include <utility>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
std::unique_ptr<SkinModel> caveModel;
constexpr float PixelScale = 1.0f / 16.0f;

// Vanilla spider proportions (skin 64x32; +Z is forward, -X is the spider's right).
// The body floats 9 pixels above the ground. Every leg is a 16x2x2 stick that starts
// at the body; Spider::draw tilts it down so that the tip touches the floor.
constexpr float BodyHeight = 9.0f;

ModelPart rightLeg(float z) {
    return {{-4.0f, BodyHeight, z}, {-15.0f, -1.0f, -1.0f}, {1.0f, 1.0f, 1.0f}, 18, 0};
}

ModelPart leftLeg(float z) {
    return {{4.0f, BodyHeight, z}, {-1.0f, -1.0f, -1.0f}, {15.0f, 1.0f, 1.0f}, 18, 0};
}

std::vector<ModelPart> buildParts() {
    std::vector<ModelPart> parts(SpiderModel::PartCount);
    using namespace SpiderModel;

    // Head in FRONT of the neck (z 3..11), abdomen BEHIND it (z -15..-3).
    parts[Head] = {{0.0f, BodyHeight, 3.0f}, {-4.0f, -4.0f, 0.0f}, {4.0f, 4.0f, 8.0f}, 32, 4};
    parts[Thorax] = {{0.0f, BodyHeight, 0.0f}, {-3.0f, -3.0f, -3.0f}, {3.0f, 3.0f, 3.0f}, 0, 0};
    parts[Abdomen] = {{0.0f, BodyHeight, -9.0f}, {-5.0f, -4.0f, -6.0f}, {5.0f, 4.0f, 6.0f}, 0, 12};

    parts[FrontRightLeg] = rightLeg(1.0f);
    parts[FrontLeftLeg] = leftLeg(1.0f);
    parts[MidFrontRightLeg] = rightLeg(0.0f);
    parts[MidFrontLeftLeg] = leftLeg(0.0f);
    parts[MidBackRightLeg] = rightLeg(-1.0f);
    parts[MidBackLeftLeg] = leftLeg(-1.0f);
    parts[BackRightLeg] = rightLeg(-2.0f);
    parts[BackLeftLeg] = leftLeg(-2.0f);
    return parts;
}

} // namespace

namespace SpiderModel {

bool initialize() {
    model = std::make_unique<SkinModel>("assets/textures/entity/spider/spider.png", buildParts(),
                                        PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load the spider skin\\n";
        model.reset();
        return false;
    }

    // The cave spider is optional: if its skin is missing the game still starts.
    caveModel = std::make_unique<SkinModel>("assets/textures/entity/spider/cave_spider.png",
                                            buildParts(), PixelScale);
    if (!caveModel->isValid()) {
        std::cerr << "Could not load the cave spider skin (cave spiders will be invisible)\\n";
        caveModel.reset();
    }
    return true;
}

void shutdown() {
    model.reset();
    caveModel.reset();
}

const SkinModel* get(bool cave) {
    return cave ? caveModel.get() : model.get();
}

} // namespace SpiderModel
''')
    print(f"patched {model_cpp}")

# ---------------------------------------------------------------- texture
tex_dir = os.path.join(ROOT, "assets", "textures", "entity", "spider")
src_png = os.path.join(tex_dir, "spider.png")
dst_png = os.path.join(tex_dir, "cave_spider.png")
if os.path.exists(dst_png):
    print("texture already exists:", dst_png)
elif not os.path.exists(src_png):
    print("NOTE: spider.png not found under", tex_dir,
          "- copy the vanilla cave_spider.png there by hand.")
else:
    try:
        from PIL import Image
    except ImportError:
        print("NOTE: Pillow missing (pip install pillow) - copy cave_spider.png there by hand.")
    else:
        image = Image.open(src_png).convert("RGBA")
        pixels = image.load()
        for y in range(image.height):
            for x in range(image.width):
                r, g, b, a = pixels[x, y]
                if a == 0:
                    continue
                lum = (r * 30 + g * 59 + b * 11) // 100
                # spider eyes are red: keep them bright, tint the rest dark teal
                if r > 140 and g < 90 and b < 90:
                    pixels[x, y] = (r, g, b, a)
                else:
                    pixels[x, y] = (lum * 3 // 10, lum * 8 // 10, lum * 9 // 10, a)
        image.save(dst_png)
        print("generated placeholder texture:", dst_png)

print("\nDone. Remaining by hand: spawn it and apply Poison - see the notes.")
