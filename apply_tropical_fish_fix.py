#!/usr/bin/env python3
"""Tropical fish: real Minecraft kob/flopper models matching tropical_a/b.png UV layout,
plus fixes fish animation (tail/fins were rotating around Z instead of Y).
Run from the project root. Backups: *.before_tropical_fix"""
import shutil

base = "src/entities/mobs/passive/fish/"
hpp_path, cpp_path, fish_path = base + "FishModel.hpp", base + "FishModel.cpp", base + "Fish.cpp"

def load(p): return open(p, encoding="utf-8").read()
def save(p, t):
    shutil.copyfile(p, p + ".before_tropical_fix")
    open(p, "w", encoding="utf-8").write(t)
def sub(text, old, new, what):
    assert old in text, "anchor not found: " + what
    return text.replace(old, new, 1)

# ------------------------------------------------------------ FishModel.hpp
hpp = load(hpp_path)
hpp = sub(hpp, "enum Part { Body, Tail, DorsalFin, SideFinLeft, SideFinRight, PartCount };",
          "enum Part { Body, Tail, DorsalFin, SideFinLeft, SideFinRight, BottomFin, PartCount };",
          "Part enum")
save(hpp_path, hpp)

# ------------------------------------------------------------ FishModel.cpp
cpp = load(cpp_path)
tropical = r'''// Tropical fish, converted from Minecraft's models (y down, facing -Z) to this engine
// (y up, facing +Z): y' = 24 - y, z' = -z. Skins are 32x32:
//   type A (kob):     body 2x3x6 @ (0,0),  tail 0x3x6 @ (22,-6), dorsal 0x3x6 @ (10,-6)
//   type B (flopper): body 2x6x6 @ (0,20), tail 0x6x3 @ (21,16), dorsal 0x4x6 @ (20,11),
//                     bottom fin 0x4x6 @ (20,21)
//   both: left fin 2x2x0 @ (2,12), right fin 2x2x0 @ (2,16)
std::vector<ModelPart> makeTropicalParts(bool typeB) {
    std::vector<ModelPart> parts(FishModel::PartCount);
    if (!typeB) {
        parts[FishModel::Body] = {{0.0f, 5.0f, 0.0f}, {-1.0f, -1.5f, -3.0f},
                                  {1.0f, 1.5f, 3.0f}, 0, 0};
        parts[FishModel::Tail] = {{0.0f, 5.0f, -3.0f}, {0.0f, -1.5f, -6.0f},
                                  {0.0f, 1.5f, 0.0f}, 22, -6};
        parts[FishModel::DorsalFin] = {{0.0f, 6.0f, 3.0f}, {0.0f, 0.0f, -6.0f},
                                       {0.0f, 3.0f, 0.0f}, 10, -6};
    } else {
        parts[FishModel::Body] = {{0.0f, 5.0f, 0.0f}, {-1.0f, -3.0f, -3.0f},
                                  {1.0f, 3.0f, 3.0f}, 0, 20};
        parts[FishModel::Tail] = {{0.0f, 5.0f, -3.0f}, {0.0f, -3.0f, -3.0f},
                                  {0.0f, 3.0f, 0.0f}, 21, 16};
        parts[FishModel::DorsalFin] = {{0.0f, 8.0f, 3.0f}, {0.0f, 0.0f, -6.0f},
                                       {0.0f, 4.0f, 0.0f}, 20, 11};
        parts[FishModel::BottomFin] = {{0.0f, 2.0f, 3.0f}, {0.0f, -4.0f, -6.0f},
                                       {0.0f, 0.0f, 0.0f}, 20, 21};
    }
    const float finY = typeB ? 5.0f : 4.0f;
    parts[FishModel::SideFinLeft] = {{1.0f, finY, 0.0f}, {0.0f, -1.0f, 0.0f},
                                     {2.0f, 1.0f, 0.0f}, 2, 12};
    parts[FishModel::SideFinRight] = {{-1.0f, finY, 0.0f}, {-2.0f, -1.0f, 0.0f},
                                      {0.0f, 1.0f, 0.0f}, 2, 16};
    if (typeB) {  // the taller body would sink its bottom fin into the ground
        for (ModelPart& part : parts) part.pivot.y += 2.0f;
    }
    return parts;
}

'''
cpp = sub(cpp, "bool makeTropicalSkin(", tropical + "bool makeTropicalSkin(", "makeTropicalSkin")
cpp = sub(cpp, "skin, makeParts(false, false), PixelScale);",
          "skin, makeTropicalParts(typeB), PixelScale);", "tropical makeParts call")
save(cpp_path, cpp)

# ------------------------------------------------------------ Fish.cpp
fish = load(fish_path)
fish = sub(fish, "    std::array<float, FishModel::PartCount> angles{};\n    std::array<float, FishModel::PartCount> partYaw{};\n"
                 "    partYaw[FishModel::Tail] = std::sin(animationPhase) * 34.0f * swimBlend;\n"
                 "    partYaw[FishModel::SideFinLeft] = std::sin(animationPhase * 1.3f) * 24.0f * swimBlend;\n"
                 "    partYaw[FishModel::SideFinRight] = -partYaw[FishModel::SideFinLeft];\n",
"""    std::array<float, FishModel::PartCount> angles{};
    std::array<float, FishModel::PartCount> partYaw{};
    // Tail and fins swing sideways = rotation around Y (they used to be passed as roll).
    // Tropical fish keep their flat side fins splayed outward; if they point INTO the
    // body, change FinSplay to -40.0f.
    constexpr float FinSplay = 40.0f;
    const bool tropical = variant >= FishModel::Variant::TropicalA1;
    const float finSwing = std::sin(animationPhase * 1.3f) * 24.0f * swimBlend;
    partYaw[FishModel::Tail] = std::sin(animationPhase) * 34.0f * swimBlend;
    partYaw[FishModel::SideFinLeft] = (tropical ? -FinSplay : 0.0f) + finSwing;
    partYaw[FishModel::SideFinRight] = (tropical ? FinSplay : 0.0f) - finSwing;
""", "Fish::draw animation arrays")
fish = sub(fish, "                nullptr, partYaw.data(), pitch, Vec3{0.0f, 0.15f, 0.0f},",
           "                partYaw.data(), nullptr, pitch, Vec3{0.0f, 0.15f, 0.0f},", "draw call")
save(fish_path, fish)
print("OK: tropical fish fixed")
