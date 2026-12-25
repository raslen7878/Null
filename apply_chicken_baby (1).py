#!/usr/bin/env python3
"""apply_chicken_baby.py - gives the baby chicken its own model and texture.

Run from the project root AFTER apply_chicken.py:  python3 apply_chicken_baby.py

The baby uses assets/textures/entity/chicken/chicken_temperate_baby.png (16x16).
Layout read from that file:
    body/head : 4x4x4 cube at (0,0)   (eyes on the front face)
    beak      : 2x1x1 box at (10,8)
    legs      : 1x2x1 boxes at (5,7)
If the texture cannot be loaded the baby falls back to the scaled adult skin.

Patched (backups *.before_chicken_baby): ChickenModel.hpp/.cpp, Chicken.cpp
"""
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {"savanna_pack", "tests", "tools", ".git", "__pycache__", "node_modules"}

HPP_ENUM = '''
// The baby has its own model (and 16x16 skin).
enum BabyPart {
    BabyBody, BabyBeak, BabyRightLeg, BabyLeftLeg,
    BabyPartCount
};
'''

BABY_PARTS_FN = r'''// Baby chicken (skin 16x16, 6 pixels tall: legs 2 + cube 4). The skin holds
// a 4x4x4 cube at (0,0), the beak (2x1x1) at (10,8) and the legs (1x2x1) at (5,7).
std::vector<ModelPart> babyChickenParts() {
    std::vector<ModelPart> parts(ChickenModel::BabyPartCount);
    parts[ChickenModel::BabyBody] = {{0.0f, 4.0f, 0.0f}, {-2.0f, -2.0f, -2.0f},
                                     {2.0f, 2.0f, 2.0f}, 0, 0};
    parts[ChickenModel::BabyBeak] = {{0.0f, 3.0f, 2.0f}, {-1.0f, 0.0f, 0.0f},
                                     {1.0f, 1.0f, 1.0f}, 10, 8};
    parts[ChickenModel::BabyRightLeg] = {{-1.0f, 2.0f, 0.0f}, {-0.5f, -2.0f, -0.5f},
                                         {0.5f, 0.0f, 0.5f}, 5, 7};
    parts[ChickenModel::BabyLeftLeg] = {{1.0f, 2.0f, 0.0f}, {-0.5f, -2.0f, -0.5f},
                                        {0.5f, 0.0f, 0.5f}, 5, 7};
    return parts;
}
'''

BABY_LOAD = r'''    constexpr const char* BabySkinPath =
        "assets/textures/entity/chicken/chicken_temperate_baby.png";
    babyModel = std::make_unique<SkinModel>(BabySkinPath, babyChickenParts(), PixelScale);
    if (!babyModel->isValid()) {
        std::cerr << "Could not load baby chicken skin '" << BabySkinPath
                  << "' (the baby will use the adult skin)\n";
        babyModel.reset();
    }
    return true;
}

void shutdown() {
    model.reset();
    babyModel.reset();
}
'''

GET_BABY = '''const SkinModel* getBaby() { return babyModel.get(); }

'''

DRAW_BABY = r'''    if (isBaby()) {
        const SkinModel* babyModel = ChickenModel::getBaby();
        if (babyModel != nullptr) {
            std::array<float, ChickenModel::BabyPartCount> babyAngles{};
            const float babyBlend = dying ? 0.0f : walkBlend;
            const float babySwing = std::sin(walkPhase) * 45.0f * babyBlend;
            babyAngles[ChickenModel::BabyRightLeg] = babySwing;
            babyAngles[ChickenModel::BabyLeftLeg] = -babySwing;
            const float babyProgress = deathProgress();
            const float babyFall = std::sqrt(std::min(1.0f, babyProgress * 1.6f));
            const float babyFlash = dying ? 0.3f + 0.7f * (1.0f - babyProgress)
                                          : hurtTimer / Entity::HurtDuration;
            // modelScale() runs 0.5 -> 1.0 while growing; the baby model is already
            // chick-sized, so it is drawn at 1x at birth and 2x just before adulthood.
            const float babyScale = modelScale() * 2.0f;
            babyModel->draw(shaderProgram, position, yaw, babyAngles.data(),
                            babyAngles.size(), babyFlash, -90.0f * babyFall,
                            nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                            Vec3{0.0f, 0.0f, 0.0f}, Vec3{babyScale, babyScale, babyScale});
            return;
        }
    }
'''

# (file key, anchor, builder). Every anchor must occur exactly once.
EDITS = [
    ('model_h', '// The baby uses the adult skin (scaled down by Entity::modelScale()).\n',
     lambda a: '// Adult model. The baby has its own model: getBaby().\n'),
    ('model_h', '    PartCount\n};\n', lambda a: a + HPP_ENUM),
    ('model_h', 'const SkinModel* get(bool baby = false);\n',
     lambda a: a + 'const SkinModel* getBaby();   // nullptr if the baby skin is missing\n'),
    ('model_cpp', 'std::unique_ptr<SkinModel> model;\n',
     lambda a: a + 'std::unique_ptr<SkinModel> babyModel;\n'),
    ('model_cpp', '    return parts;\n}\n\n}\n\nnamespace ChickenModel {\n',
     lambda a: '    return parts;\n}\n\n' + BABY_PARTS_FN + '\n}\n\nnamespace ChickenModel {\n'),
    ('model_cpp', '    return true;\n}\n\nvoid shutdown() { model.reset(); }\n\n',
     lambda a: BABY_LOAD + '\n'),
    ('model_cpp', 'const SkinModel* get(bool baby) {\n    (void)baby;\n    return model.get();\n}\n',
     lambda a: a + '\n' + GET_BABY.rstrip('\n') + '\n'),
    ('chicken_cpp',
     'void Chicken::draw(GLuint shaderProgram) const {\n'
     '    const SkinModel* model = ChickenModel::get(isBaby());\n',
     lambda a: 'void Chicken::draw(GLuint shaderProgram) const {\n' + DRAW_BABY
               + '    const SkinModel* model = ChickenModel::get(isBaby());\n'),
]


def main():
    chicken_cpps = [p for p in Path('.').rglob('entities/mobs/passive/chicken/Chicken.cpp')
                    if not (set(p.parts) & SKIP_DIRS)]
    if len(chicken_cpps) != 1:
        sys.exit('Chicken.cpp not found - run apply_chicken.py first (from the project root)')
    chicken_dir = chicken_cpps[0].parent
    paths = {
        'model_h': chicken_dir / 'ChickenModel.hpp',
        'model_cpp': chicken_dir / 'ChickenModel.cpp',
        'chicken_cpp': chicken_dir / 'Chicken.cpp',
    }
    texts = {key: path.read_text(encoding='utf-8') for key, path in paths.items()}
    if 'getBaby' in texts['model_h']:
        sys.exit('The baby chicken model already exists; nothing changed.')
    for key, anchor, build in EDITS:
        count = texts[key].count(anchor)
        if count != 1:
            sys.exit('%s: anchor found %d times (expected 1):\n%s'
                     % (paths[key], count, anchor))
        texts[key] = texts[key].replace(anchor, build(anchor))

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_chicken_baby')
    for key, path in paths.items():
        path.write_text(texts[key], encoding='utf-8')
    print('Patched:', *paths.values())
    print('Rebuild:  cmake --build build -j   (press J in game to spawn a baby chicken)')


if __name__ == '__main__':
    main()
