#include "PlayerAvatar.hpp"

#include "TextureAtlas.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <utility>
#include <vector>

namespace {

constexpr float Pi = 3.14159265358979f;
constexpr float RadToDeg = 180.0f / Pi;
constexpr float SwingSeconds = 0.3f; // 6 ticks, like Minecraft
constexpr float HurtSeconds = 0.5f;  // 10 ticks, like Minecraft

float wrap180(float degrees) {
    while (degrees > 180.0f)
        degrees -= 360.0f;
    while (degrees < -180.0f)
        degrees += 360.0f;
    return degrees;
}

Vec3 point(float x, float y, float z) {
    return Vec3{x, y, z};
}

ModelPart makePart(Vec3 boxMin, Vec3 boxMax, Vec3 pivot, int u, int v) {
    ModelPart part{};
    part.boxMin = boxMin;
    part.boxMax = boxMax;
    part.inflate = 0.0f;
    part.pivot = pivot;
    part.u = u;
    part.v = v;
    return part;
}

// Height of a PNG, read from its header (64 = modern skin, 32 = old skin).
int pngHeight(const std::string& path) {
    std::ifstream file(path, std::ios::binary);
    unsigned char header[24]{};
    file.read(reinterpret_cast<char*>(header), sizeof(header));
    if (!file)
        return 64;
    return (header[20] << 24) | (header[21] << 16) | (header[22] << 8) | header[23];
}

// ----- ARMOR ------------------------------------------------------------------
// Texture name of an armour piece (the folder says which layer), or "".
std::string armorMaterial(ArmorType armor) {
    if (armor == ArmorType::None)
        return {};
    const std::string name = armorDisplayName(armor);
    for (const char* material : {"Leather", "Chainmail", "Iron", "Gold", "Diamond", "Copper",
                                 "Netherite", "Turtle"}) {
        if (name.rfind(material, 0) == 0) {
            std::string file = material;
            file[0] = static_cast<char>(file[0] - 'A' + 'a');
            return file == "turtle" ? "turtle_scute" : file;
        }
    }
    return {};
}

// slot: 0 helmet, 1 chestplate, 2 leggings, 3 boots. The six parts match the body's, so the
// same pose moves them; a part the slot does not cover is an empty box.
std::vector<ModelPart> armorParts(int slot) {
    const auto box = [](bool used, Vec3 low, Vec3 high, Vec3 pivot, int u, int v, float inflate) {
        ModelPart part = used ? makePart(low, high, pivot, u, v)
                              : makePart(point(0, 0, 0), point(0, 0, 0), pivot, 0, 0);
        part.inflate = used ? inflate : 0.0f;
        return part;
    };
    const bool helmet = slot == 0, chest = slot == 1, legs = slot == 2, boots = slot == 3;
    const float body = legs ? 0.5f : 1.0f; // leggings sit under the chestplate and boots
    return {box(helmet, point(-4, 0, -4), point(4, 8, 4), point(0, 24, 0), 0, 0, 1.0f),
            box(chest || legs, point(-4, 0, -2), point(4, 12, 2), point(0, 12, 0), 16, 16, body),
            box(chest, point(-3, -10, -2), point(1, 2, 2), point(-5, 22, 0), 40, 16, 1.0f),
            box(chest, point(-1, -10, -2), point(3, 2, 2), point(5, 22, 0), 40, 16, 1.0f),
            box(legs || boots, point(-2, -12, -2), point(2, 0, 2), point(-2, 12, 0), 0, 16, body),
            box(legs || boots, point(-2, -12, -2), point(2, 0, 2), point(2, 12, 0), 0, 16, body)};
}

std::unique_ptr<SkinModel> makeArmorLayer(int slot, const std::string& material) {
    const std::string folder = std::string("assets/textures/entity/") +
                               (slot == 2 ? "humanoid_leggings/" : "humanoid/");
    LoadedImage image;
    if (!loadPngRgba(folder + material + ".png", image)) {
        std::cerr << "Missing armour texture " << folder << material << ".png\n";
        return nullptr;
    }
    if (material == "leather") { // the file is grey: dye it brown, then add the undyed overlay
        constexpr int brown[3] = {0xA0, 0x65, 0x40};
        for (std::size_t i = 0; i + 3 < image.rgba.size(); i += 4) {
            for (std::size_t c = 0; c < 3; ++c)
                image.rgba[i + c] =
                    static_cast<unsigned char>(image.rgba[i + c] * brown[c] / 255);
        }
        LoadedImage overlay;
        if (loadPngRgba(folder + "leather_overlay.png", overlay) &&
            overlay.rgba.size() == image.rgba.size()) {
            for (std::size_t i = 0; i + 3 < image.rgba.size(); i += 4) {
                if (overlay.rgba[i + 3] > 127)
                    std::copy_n(overlay.rgba.begin() + static_cast<std::ptrdiff_t>(i), 4,
                                image.rgba.begin() + static_cast<std::ptrdiff_t>(i));
            }
        }
    }
    auto layer = std::make_unique<SkinModel>(image, armorParts(slot), 1.0f / 16.0f);
    if (!layer->isValid())
        layer.reset();
    return layer;
}

} // namespace

PlayerAvatar::PlayerAvatar() = default;
PlayerAvatar::~PlayerAvatar() = default;

bool PlayerAvatar::initialize(const std::string& skinPath) {
    clear();
    const bool modernSkin = pngHeight(skinPath) >= 64;
    // Boxes are in skin pixels (16 per block), relative to each part's pivot.
    // The model faces +Z; the player's right side is -X.
    std::vector<ModelPart> parts;
    parts.push_back(makePart(point(-4, 0, -4), point(4, 8, 4), point(0, 24, 0), 0, 0));
    parts.push_back(makePart(point(-4, 0, -2), point(4, 12, 2), point(0, 12, 0), 16, 16));
    parts.push_back(makePart(point(-3, -10, -2), point(1, 2, 2), point(-5, 22, 0), 40, 16));
    parts.push_back(makePart(point(-1, -10, -2), point(3, 2, 2), point(5, 22, 0),
                             modernSkin ? 32 : 40, modernSkin ? 48 : 16));
    parts.push_back(makePart(point(-2, -12, -2), point(2, 0, 2), point(-2, 12, 0), 0, 16));
    parts.push_back(makePart(point(-2, -12, -2), point(2, 0, 2), point(2, 12, 0),
                             modernSkin ? 16 : 0, modernSkin ? 48 : 16));
    model = std::make_unique<SkinModel>(skinPath, std::move(parts), 1.0f / 16.0f);
    if (!model->isValid())
        model.reset();
    return model != nullptr;
}

void PlayerAvatar::clear() {
    model.reset();
    wornArmor.fill(nullptr);
    armorModels.clear();
    yawKnown = false;
    walkSpeed = 0.0f;
    walkPos = 0.0f;
    swingTime = -1.0f;
    swingHeld = false;
    swingQueued = false;
    hurtTime = 0.0f;
    sneakBlend = 0.0f;
    eatBlend = 0.0f;
    drinkBlend = 0.0f;
    bowBlend = 0.0f;
    blockBlend = 0.0f;
    deathTime = 0.0f;
}

bool PlayerAvatar::isValid() const {
    return model != nullptr;
}

void PlayerAvatar::setArmor(const std::array<ItemStack, ArmorSlotCount>& equipped) {
    for (std::size_t slot = 0; slot < wornArmor.size(); ++slot) {
        wornArmor[slot] = nullptr;
        const ItemStack& stack = equipped[slot];
        if (stack.empty() || !stack.isArmor())
            continue;
        const int key = static_cast<int>(stack.armor) * 4 + static_cast<int>(slot);
        auto found = armorModels.find(key);
        if (found == armorModels.end()) { // a missing texture is remembered too
            const std::string material = armorMaterial(stack.armor);
            found = armorModels
                        .emplace(key, material.empty()
                                          ? nullptr
                                          : makeArmorLayer(static_cast<int>(slot), material))
                        .first;
        }
        wornArmor[slot] = found->second.get();
    }
}

void PlayerAvatar::flashHurt() {
    hurtTime = HurtSeconds;
}

void PlayerAvatar::setSwing(bool held, bool started) {
    swingHeld = held;
    if (started)
        swingQueued = true;
}

void PlayerAvatar::update(float deltaTime, float cameraYawDegrees, float cameraPitchDegrees,
                          float horizontalSpeed, bool swimming, bool sitting) {
    if (!model)
        return;
    const float dt = std::clamp(deltaTime, 0.0f, 0.1f);
    if (!yawKnown) {
        bodyYaw = cameraYawDegrees;
        yawKnown = true;
    }
    swimBlend += ((swimming ? 1.0f : 0.0f) - swimBlend) * std::min(1.0f, dt * 8.0f);

    // The body follows the view when moving; the head may turn 50 degrees first.
    float difference = wrap180(cameraYawDegrees - bodyYaw);
    if (horizontalSpeed > 0.3f || swimBlend > 0.5f) {
        bodyYaw += difference * std::min(1.0f, dt * 12.0f);
    } else if (std::abs(difference) > 50.0f) {
        bodyYaw = cameraYawDegrees - (difference > 0.0f ? 50.0f : -50.0f);
    }
    difference = wrap180(cameraYawDegrees - bodyYaw);

    // WalkAnimationState: speed = min(blocks per tick * 4, 1), smoothed by 0.4 per tick;
    // position grows by speed every tick.
    const float targetSpeed = std::min(1.0f, horizontalSpeed * 0.2f);
    walkSpeed += (targetSpeed - walkSpeed) * (1.0f - std::pow(0.6f, dt * 20.0f));
    walkPos += walkSpeed * dt * 20.0f;
    ageTicks += dt * 20.0f;
    swimPhase += dt * (3.0f + horizontalSpeed * 2.5f);

    // Attack / mining swing: 0.3 s, restarts while the button stays held.
    if (swingTime >= 0.0f) {
        swingTime += dt;
        if (swingTime >= SwingSeconds)
            swingTime = -1.0f;
    }
    if (swingTime < 0.0f && (swingQueued || swingHeld))
        swingTime = 0.0f;
    swingQueued = false;
    hurtTime = std::max(0.0f, hurtTime - dt);

    const float pitch = std::clamp(cameraPitchDegrees, -85.0f, 85.0f);
    // Lying body follows the view pitch: level view = horizontal body.
    bodyPitch = swimBlend * (90.0f - std::clamp(pitch, -60.0f, 60.0f));

    const float s = swimBlend;
    const float walkWeight = 1.0f - s;

    // ---- walk (HumanoidModel.setupAnim), Minecraft radians -> engine degrees ----
    // Engine and Minecraft share the pitch sign: negative = limb forward.
    const float phase = walkPos * 0.6662f;
    float rightArmX = -std::cos(phase) * walkSpeed * RadToDeg;
    float leftArmX = std::cos(phase) * walkSpeed * RadToDeg;
    float rightLegX = std::cos(phase) * 1.4f * walkSpeed * RadToDeg;
    float leftLegX = -std::cos(phase) * 1.4f * walkSpeed * RadToDeg;

    // ---- idle bob (AnimationUtils.bobModelPart): roll is outward for both arms ----
    const float bobRoll = (std::cos(ageTicks * 0.09f) * 0.05f + 0.05f) * RadToDeg;
    const float bobPitch = std::sin(ageTicks * 0.067f) * 0.05f * RadToDeg;
    rightArmX += bobPitch;
    leftArmX -= bobPitch;
    float rightArmRoll = -bobRoll; // engine roll = -(Minecraft zRot)
    float leftArmRoll = bobRoll;

    // ---- attack swing (HumanoidModel.setupAttackAnimation, WHACK, right hand) ----
    float bodyYawMc = 0.0f; // Minecraft body.yRot in radians
    float rightArmYawMc = 0.0f;
    float leftArmYawMc = 0.0f;
    Vec3 rightOffset{0.0f, 0.0f, 0.0f};
    Vec3 leftOffset{0.0f, 0.0f, 0.0f};
    if (swingTime >= 0.0f) {
        const float act = 1.0f - s; // no swing while crawling in water
        const float t = std::clamp(swingTime / SwingSeconds, 0.0f, 1.0f);
        bodyYawMc = std::sin(std::sqrt(t) * Pi * 2.0f) * 0.2f * act;
        const float twist = 5.0f * (1.0f - std::cos(bodyYawMc));
        const float shoulder = 5.0f * std::sin(bodyYawMc);
        rightOffset = Vec3{twist, 0.0f, -shoulder};
        leftOffset = Vec3{-twist, 0.0f, shoulder};
        rightArmYawMc = bodyYawMc;
        leftArmYawMc = bodyYawMc;
        leftArmX += bodyYawMc * RadToDeg;
        const float eased = 1.0f - std::pow(1.0f - t, 4.0f); // Ease.outQuart
        const float aa = std::sin(eased * Pi);
        const float headXRad = -pitch / RadToDeg; // Minecraft head.xRot: positive = down
        const float bb = std::sin(t * Pi) * -(headXRad - 0.7f) * 0.75f;
        rightArmX -= (aa * 1.2f + bb) * RadToDeg * act;
        rightArmYawMc += bodyYawMc * 2.0f;
        rightArmRoll += std::sin(t * Pi) * 0.4f * RadToDeg * act;
    }

    const float strokeRight = 90.0f + 90.0f * std::cos(swimPhase);
    const float strokeLeft = 90.0f + 90.0f * std::cos(swimPhase + Pi);
    const float flutter = 25.0f * std::sin(swimPhase * 2.0f);
    angles[0] = -pitch - bodyPitch;                           // head
    angles[1] = 0.0f;                                         // body
    angles[2] = rightArmX * walkWeight + strokeRight * s;     // right arm
    angles[3] = leftArmX * walkWeight + strokeLeft * s;       // left arm
    angles[4] = rightLegX * walkWeight + flutter * s;         // right leg
    angles[5] = leftLegX * walkWeight - flutter * s;          // left leg

    // Engine yaw = -(Minecraft yRot); the head still turns toward the camera.
    yawAngles.fill(0.0f);
    yawAngles[0] = std::clamp(-difference, -55.0f, 55.0f) * (1.0f - swimBlend);
    yawAngles[1] = -bodyYawMc * RadToDeg;
    yawAngles[2] = -rightArmYawMc * RadToDeg;
    yawAngles[3] = -leftArmYawMc * RadToDeg;

    rollAngles.fill(0.0f);
    rollAngles[2] = rightArmRoll * walkWeight;
    rollAngles[3] = leftArmRoll * walkWeight;

    partOffsets.fill(Vec3{0.0f, 0.0f, 0.0f});
    partOffsets[2] = rightOffset;
    partOffsets[3] = leftOffset;

    // ---- SNEAK: crouch (HumanoidModel isCrouching) ----
    // Minecraft: body.xRot = 0.5, arms +0.4 rad, legs z +4, head y +4.2, body/arms y +3.2
    // (pixels, y down). The engine has y up and the front at +Z, so y and z flip.
    sneakBlend += ((sneaking && !swimming && !sitting ? 1.0f : 0.0f) - sneakBlend) *
                  std::min(1.0f, dt * 15.0f);
    if (sneakBlend > 0.001f) {
        const float k = sneakBlend;
        const float lean = 0.5f * k; // radians
        angles[1] += lean * RadToDeg;
        angles[2] += 0.4f * k * RadToDeg;
        angles[3] += 0.4f * k * RadToDeg;
        // Our body turns around the hips, Minecraft's around the shoulders (12 px higher):
        // move the body so the shoulders stay where they are, then drop it by 3.2 px.
        partOffsets[1] = Vec3{0.0f, 12.0f * (1.0f - std::cos(lean)) - 3.2f * k,
                              -12.0f * std::sin(lean)};
        partOffsets[0].y -= 4.2f * k;
        partOffsets[2].y -= 3.2f * k;
        partOffsets[3].y -= 3.2f * k;
        partOffsets[4].z -= 4.0f * k;
        partOffsets[5].z -= 4.0f * k;
    }

    // SIT: legs straight out in front (-88 degrees), arms resting a little forward.
    sitBlend += ((sitting && !swimming ? 1.0f : 0.0f) - sitBlend) * std::min(1.0f, dt * 8.0f);
    const float sit = sitBlend;
    angles[2] += (-20.0f - angles[2]) * sit;
    angles[3] += (-20.0f - angles[3]) * sit;
    angles[4] += (-88.0f - angles[4]) * sit;
    angles[5] += (-88.0f - angles[5]) * sit;

    // ---- EAT_DRINK: raise the right arm to the mouth (custom, not vanilla) ----
    // Negative pitch = forward/up. Eating bobs the hand (chewing, about 5 times a second);
    // drinking holds it higher and tips the head back a little.
    const float useRate = std::min(1.0f, dt * 12.0f);
    eatBlend += ((eating && !swimming ? 1.0f : 0.0f) - eatBlend) * useRate;
    drinkBlend += ((drinking && !swimming ? 1.0f : 0.0f) - drinkBlend) * useRate;
    chewPhase += dt * 31.0f;
    const float useBlend = std::max(eatBlend, drinkBlend);
    if (useBlend > 0.001f) {
        const float eatArm = -92.0f + std::sin(chewPhase) * 4.0f;
        const float drinkArm = -108.0f;
        angles[2] += (eatArm - angles[2]) * eatBlend;
        angles[2] += (drinkArm - angles[2]) * drinkBlend;
        angles[0] -= 12.0f * drinkBlend;
        yawAngles[2] += 28.0f * useBlend; // engine +yaw turns the right arm toward the face
        rollAngles[2] *= 1.0f - useBlend;
    }

    // ---- BOW (HumanoidModel BOW_AND_ARROW, right-handed) ----
    // Minecraft: both arms xRot = -pi/2 + head.xRot; right arm yRot = -0.1 + head.yRot,
    // left arm yRot = 0.1 + head.yRot + 0.4. Engine yaw = -(Minecraft yRot), so the right arm
    // turns +5.7 degrees and the left arm -28.6 degrees, both on top of the head's own yaw.
    bowBlend += ((bowDrawn && !swimming ? 1.0f : 0.0f) - bowBlend) * std::min(1.0f, dt * 15.0f);
    if (bowBlend > 0.001f) {
        const float aim = -90.0f - pitch; // -90 + head pitch (looking down = positive)
        const float headYaw = yawAngles[0];
        angles[2] += (aim - angles[2]) * bowBlend;
        angles[3] += (aim - angles[3]) * bowBlend;
        yawAngles[2] += (5.73f + headYaw - yawAngles[2]) * bowBlend;
        yawAngles[3] += (-28.65f + headYaw - yawAngles[3]) * bowBlend;
        rollAngles[2] *= 1.0f - bowBlend;
        rollAngles[3] *= 1.0f - bowBlend;
    }

    // ---- SHIELD (HumanoidModel.poseBlockingArm, right arm) ----
    // Minecraft: xRot = xRot * 0.5 - 54 degrees + clamp(head pitch, -80, 25),
    // yRot = -30 degrees + clamp(head yaw, +-30). Engine yaw = -(Minecraft yRot).
    blockBlend += ((blocking && !swimming ? 1.0f : 0.0f) - blockBlend) * std::min(1.0f, dt * 14.0f);
    if (blockBlend > 0.001f) {
        const float blockPitch = angles[2] * 0.5f - 54.0f + std::clamp(-pitch, -80.0f, 25.0f);
        const float blockYaw = 30.0f + std::clamp(yawAngles[0], -30.0f, 30.0f);
        angles[2] += (blockPitch - angles[2]) * blockBlend;
        yawAngles[2] += (blockYaw - yawAngles[2]) * blockBlend;
        rollAngles[2] *= 1.0f - blockBlend;
        partOffsets[2] = partOffsets[2] * (1.0f - blockBlend);
    }

    // REDSTONE_TRIDENT_CHARGE: HumanoidModel THROW_TRIDENT, the right arm goes straight up (xRot = pitch / 2 - pi).
    tridentBlend += ((tridentRaised && !swimming ? 1.0f : 0.0f) - tridentBlend) * std::min(1.0f, dt * 15.0f);
    if (tridentBlend > 0.001f) {
        const float up = -180.0f - pitch * 0.5f;
        angles[2] += (up - angles[2]) * tridentBlend;
        yawAngles[2] += (yawAngles[0] - yawAngles[2]) * tridentBlend;
        rollAngles[2] *= 1.0f - tridentBlend;
    }

    // ---- DEATH: seconds since the player died (0 while alive) ----
    deathTime = dead ? deathTime + dt : 0.0f;
}

void PlayerAvatar::draw(GLuint program, Vec3 feetPosition) const {
    if (!model)
        return;
    // The model faces +Z; the camera looks along (cos yaw, sin yaw).
    // DEATH (LivingEntityRenderer): the body flips sqrt((ticks - 1) / 20 * 1.6) of 90 degrees,
    // at most all of it, and stays red. The body is raised a little so it lies on the ground.
    const float deathTicks = deathTime * 20.0f;
    const float flip =
        deathTime > 0.0f
            ? std::min(1.0f, std::sqrt(std::max(0.0f, (deathTicks - 1.0f) / 20.0f * 1.6f)))
            : 0.0f;
    const Vec3 drawFeet{feetPosition.x, feetPosition.y + 0.1f * flip, feetPosition.z};
    model->draw(program, drawFeet, 90.0f - bodyYaw, angles.data(), angles.size(),
                (hurtTime > 0.0f || deathTime > 0.0f) ? 1.0f : 0.0f,
                90.0f * flip, yawAngles.data(), rollAngles.data(), bodyPitch, Vec3{0.0f, 0.75f, 0.0f},
                Vec3{0.0f, 0.30f * swimBlend - 0.62f * sitBlend, 0.0f}, Vec3{1.0f, 1.0f, 1.0f},
                Vec3{1.0f, 0.1f, 0.1f}, partOffsets.data(), &partModels);
    for (const SkinModel* layer : wornArmor) { // ARMOR: same pose as the body
        if (layer == nullptr)
            continue;
        layer->draw(program, drawFeet, 90.0f - bodyYaw, angles.data(), angles.size(),
                    (hurtTime > 0.0f || deathTime > 0.0f) ? 1.0f : 0.0f, 90.0f * flip,
                    yawAngles.data(), rollAngles.data(), bodyPitch, Vec3{0.0f, 0.75f, 0.0f},
                    Vec3{0.0f, 0.30f * swimBlend - 0.62f * sitBlend, 0.0f},
                    Vec3{1.0f, 1.0f, 1.0f}, Vec3{1.0f, 0.1f, 0.1f}, partOffsets.data());
    }
}
