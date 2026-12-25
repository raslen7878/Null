#!/usr/bin/env python3
"""Air bubbles above the hunger bar while the head is under water (vanilla rules: 15 s of air,
10 bubbles, a bubble bursts every 1.5 s, drowning damage of 2 hearts per second when the air
is gone, air refills in about 4 s at the surface) and new sounds: bubbles, fire crackle,
fire ignite, underwater ambience.
Run from the project root. Backups: <file>.before_air_bubbles
Files: src/SurvivalStats.hpp/.cpp, src/UiAssets.hpp/.cpp, src/InventoryUI.cpp,
       src/MobSound.hpp, src/SoundManager.cpp, src/main.cpp"""
import os, shutil

def load(path): return open(path, encoding="utf-8").read()
def save(path, text):
    if not os.path.exists(path + ".before_air_bubbles"):
        shutil.copyfile(path, path + ".before_air_bubbles")
    open(path, "w", encoding="utf-8").write(text)
def sub(text, old, new, what):
    assert text.count(old) == 1, "anchor missing or not unique: " + what
    return text.replace(old, new, 1)

# ----------------------------------------------------------- SurvivalStats
path = "src/SurvivalStats.hpp"
text = load(path)
if "AirTickResult" not in text:
    text = sub(text, "struct SurvivalTickResult {\n    bool healed{false};\n    bool starvationDamage{false};\n};\n",
        "struct SurvivalTickResult {\n    bool healed{false};\n    bool starvationDamage{false};\n};\n\n"
        "struct AirTickResult {\n    bool drowned{false};      // took drowning damage this frame\n"
        "    bool bubbleLost{false};   // a bubble of the air meter just burst\n};\n", "result struct")
    text = sub(text, "    SurvivalTickResult update(float deltaTime);\n",
        "    SurvivalTickResult update(float deltaTime);\n"
        "    // Air supply in ticks (20 per second): 300 = 15 s, like vanilla.\n"
        "    static constexpr float MaximumAir = 300.0f;\n"
        "    float airSupply() const { return currentAir; }\n"
        "    bool headSubmerged() const { return submerged; }\n"
        "    AirTickResult updateAir(float deltaTime, bool headUnderwater);\n", "update decl")
    text = sub(text, "    float hurtFlashRemaining{0.0f};\n",
        "    float hurtFlashRemaining{0.0f};\n    float currentAir{MaximumAir};\n"
        "    int visibleBubbles{10};\n    bool submerged{false};\n", "members")
    save(path, text); print("patched", path)

path = "src/SurvivalStats.cpp"
text = load(path)
if "SurvivalStats::updateAir" not in text:
    text = sub(text, "bool SurvivalStats::restore(float health,",
'''AirTickResult SurvivalStats::updateAir(float deltaTime, bool headUnderwater) {
    AirTickResult result;
    submerged = headUnderwater;
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return result;
    const float ticks = std::min(deltaTime, 0.25f) * 20.0f;
    if (headUnderwater) {
        currentAir -= ticks;
        while (currentAir <= -20.0f) {   // vanilla: out of air for one second = one hit
            currentAir += 20.0f;
            if (damage(2.0f, 0)) result.drowned = true;
        }
    } else {
        currentAir = std::min(MaximumAir, std::max(currentAir, 0.0f) + 4.0f * ticks);
    }
    const int bubbles = std::clamp(
        static_cast<int>(std::ceil((currentAir - 2.0f) * 10.0f / MaximumAir)), 0, 10);
    if (bubbles < visibleBubbles) result.bubbleLost = true;
    visibleBubbles = bubbles;
    return result;
}

bool SurvivalStats::restore(float health,''', "updateAir")
    save(path, text); print("patched", path)

# ----------------------------------------------------------- UiAssets
path = "src/UiAssets.hpp"
text = load(path)
if "airFull" not in text:
    text = sub(text, "    GLuint armorEmpty{0};\n",
               "    GLuint armorEmpty{0};\n    GLuint airFull{0};        // gui/air.png (9x9)\n"
               "    GLuint airBursting{0};    // gui/air_bursting.png\n"
               "    GLuint airEmpty{0};       // gui/air_empty.png\n", "UiAssets members")
    save(path, text); print("patched", path)
path = "src/UiAssets.cpp"
text = load(path)
if "air_bursting" not in text:
    text = sub(text, '    assets.armorEmpty = loadFirstTexture("armor_empty.png", {\n'
                     '        directory + "/gui/armor_empty.png", directory + "/gui/hud/armor_empty.png"});\n',
        '    assets.armorEmpty = loadFirstTexture("armor_empty.png", {\n'
        '        directory + "/gui/armor_empty.png", directory + "/gui/hud/armor_empty.png"});\n'
        '    assets.airFull = loadFirstTexture("air.png", {\n'
        '        directory + "/gui/air.png", directory + "/gui/hud/air.png"});\n'
        '    assets.airBursting = loadFirstTexture("air_bursting.png", {\n'
        '        directory + "/gui/air_bursting.png", directory + "/gui/hud/air_bursting.png"});\n'
        '    assets.airEmpty = loadFirstTexture("air_empty.png", {\n'
        '        directory + "/gui/air_empty.png", directory + "/gui/hud/air_empty.png"});\n', "load air")
    text = sub(text, "assets.armorFull, assets.armorHalf, assets.armorEmpty,\n",
               "assets.armorFull, assets.armorHalf, assets.armorEmpty,\n"
               "                               assets.airFull, assets.airBursting, assets.airEmpty,\n",
               "release air")
    save(path, text); print("patched", path)

# ----------------------------------------------------------- InventoryUI.cpp
path = "src/InventoryUI.cpp"
text = load(path)
if "AIR_BUBBLES" not in text:
    text = sub(text, "    if (armorPoints > 0) {\n        drawBar(healthX, armorY,",
'''    // AIR_BUBBLES: breath meter right above the hunger bar, drawn right to left (vanilla).
    if (assets != nullptr && assets->airFull != 0
        && (survival.headSubmerged() || survival.airSupply() < SurvivalStats::MaximumAir)) {
        const float maxAir = SurvivalStats::MaximumAir;
        const float air = survival.airSupply();
        const int full = std::clamp(
            static_cast<int>(std::ceil((air - 2.0f) * 10.0f / maxAir)), 0, 10);
        const int total = std::clamp(
            static_cast<int>(std::ceil(air * 10.0f / maxAir)), 0, 10);
        std::vector<float> fullBubbles;
        std::vector<float> burstingBubbles;
        std::vector<float> emptyBubbles;
        for (int i = 0; i < 10; ++i) {
            const float iconX = foodX + static_cast<float>(9 - i) * (iconSize + iconGap);
            std::vector<float>& target = i < full ? fullBubbles
                : (i < total ? burstingBubbles : emptyBubbles);
            appendQuad(target, iconX, armorY, iconSize, iconSize, 1.0f, 1.0f, 1.0f, 1.0f,
                       true, 0.0f, 0.0f, 1.0f, 1.0f);
        }
        if (assets->airEmpty != 0 && !emptyBubbles.empty()) {
            flush(emptyBubbles, assets->airEmpty, width, height);
        }
        if (assets->airBursting != 0 && !burstingBubbles.empty()) {
            flush(burstingBubbles, assets->airBursting, width, height);
        }
        if (!fullBubbles.empty()) flush(fullBubbles, assets->airFull, width, height);
    }
    if (armorPoints > 0) {
        drawBar(healthX, armorY,''', "air hud")
    save(path, text); print("patched", path)

# ----------------------------------------------------------- sounds
path = "src/MobSound.hpp"
text = load(path)
if "FireCrackle" not in text:
    text = sub(text, "    FishFlop,\n", "    FishFlop,\n    FireCrackle,\n    FireIgnite,\n    BubbleBurst,\n    WaterAmbient,\n", "enum")
    save(path, text); print("patched", path)
path = "src/SoundManager.cpp"
text = load(path)
if "FireCrackle" not in text:
    text = sub(text, "    case MobSound::Count: break;\n",
        "    case MobSound::FireCrackle: return 0.7f;\n    case MobSound::FireIgnite: return 0.8f;\n"
        "    case MobSound::BubbleBurst: return 0.6f;\n    case MobSound::WaterAmbient: return 0.5f;\n"
        "    case MobSound::Count: break;\n", "gain table")
    text = sub(text, '        {MobSound::FishFlop, "mobs/fish", numberedNames("flop", 4)},\n',
        '        {MobSound::FishFlop, "mobs/fish", numberedNames("flop", 4)},\n'
        '        {MobSound::FireCrackle, "fire", numberedNames("crackle", 4)},\n'
        '        {MobSound::FireIgnite, "fire", {"ignite.ogg"}},\n'
        '        {MobSound::BubbleBurst, "liquid", numberedNames("bubbles", 6)},\n'
        '        {MobSound::WaterAmbient, "liquid", {"water.ogg"}},\n', "sources")
    save(path, text); print("patched", path)

# ----------------------------------------------------------- main.cpp
path = "src/main.cpp"
text = load(path)
if "AIR_UPDATE" not in text:
    text = sub(text,
        "        if (survivalEvents.starvationDamage) {\n"
        "            soundManager.playGlobalSound(MobSound::PlayerHurt, 0.55f);\n        }\n",
        "        if (survivalEvents.starvationDamage) {\n"
        "            soundManager.playGlobalSound(MobSound::PlayerHurt, 0.55f);\n        }\n"
        "        // AIR_UPDATE: breath meter and drowning.\n"
        "        const AirTickResult airEvents = survival.updateAir(deltaTime, player.headUnderwater());\n"
        "        if (airEvents.drowned) soundManager.playGlobalSound(MobSound::PlayerHurt, 0.55f);\n"
        "        if (airEvents.bubbleLost) soundManager.playGlobalSound(MobSound::BubbleBurst, 0.5f);\n",
        "air update")
    text = sub(text, "                            soundManager.playBreak(Block::Stone);\n"
                     "                            inventory.damageFlintAndSteel(selectedSlot);\n",
        "                            soundManager.playGlobalSound(MobSound::FireIgnite, 1.0f);\n"
        "                            inventory.damageFlintAndSteel(selectedSlot);\n", "ignite sound")
    if "AMBIENT_PARTICLES" in text:
        text = sub(text, "                    bubbleTimer = 0.25f + unit() * 0.5f;\n",
            "                    bubbleTimer = 0.25f + unit() * 0.5f;\n"
            "                    if (unit() < 0.25f) soundManager.playGlobalSound(MobSound::BubbleBurst, 0.35f);\n",
            "bubble sound")
        text = sub(text, "            if (player.headUnderwater()) {\n                bubbleTimer -= deltaTime;\n",
            "            static float waterAmbientTimer = 4.0f;\n"
            "            if (player.headUnderwater()) {\n"
            "                waterAmbientTimer -= deltaTime;\n"
            "                if (waterAmbientTimer <= 0.0f) {\n"
            "                    waterAmbientTimer = 6.0f + unit() * 8.0f;\n"
            "                    soundManager.playGlobalSound(MobSound::WaterAmbient, 0.4f);\n"
            "                }\n"
            "                bubbleTimer -= deltaTime;\n", "water ambient")
        text = sub(text, "            fireTimer -= deltaTime;\n            if (fireTimer <= 0.0f) {\n                fireTimer = 0.12f;\n",
            "            static float crackleTimer = 0.0f;\n"
            "            crackleTimer -= deltaTime;\n"
            "            if (crackleTimer <= 0.0f) {\n"
            "                crackleTimer = 0.8f + unit() * 2.2f;\n"
            "                if (!nearbyFires.empty()) {\n"
            "                    const Vec3& crackling = nearbyFires[static_cast<std::size_t>(\n"
            "                        unit() * static_cast<float>(nearbyFires.size())) % nearbyFires.size()];\n"
            "                    soundManager.playMobSound(MobSound::FireCrackle,\n"
            "                        Vec3{crackling.x + 0.5f, crackling.y + 0.5f, crackling.z + 0.5f},\n"
            "                        camera.position, camera.yaw, 0.8f);\n"
            "                }\n"
            "            }\n"
            "            fireTimer -= deltaTime;\n            if (fireTimer <= 0.0f) {\n                fireTimer = 0.12f;\n",
            "fire crackle")
    else:
        print("note: apply_ambient_particles.py was not applied; skipped bubble/fire ambience sounds")
    save(path, text); print("patched", path)
print("OK")
