#include "entities/mobs/hostile/enderman/Enderman.hpp"

// REDSTONE_ENDERMAN_VANILLA
#include "Player.hpp"
#include "World.hpp"
#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float AngryWalkSpeed = 4.5f; // attribute 0.3 + 0.15 while it has a target
constexpr float CalmWalkSpeed = 3.0f;  // attribute 0.3
constexpr float FollowRange = 28.0f;   // path search; the stare range is 64
constexpr float StareRange = 64.0f;
constexpr float EyeHeight = 2.55f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f;
constexpr float Pi = 3.14159265f;
constexpr float MaxSwing = 0.4f * 180.0f / Pi; // the model clamps arm / leg swing to 0.4 rad

bool endermanHoldable(Block block) { // BlockTags.ENDERMAN_HOLDABLE (what this game has)
    switch (block) {
    case Block::Grass:
    case Block::Dirt:
    case Block::Sand:
    case Block::RedSand:
    case Block::Gravel:
    case Block::Podzol:
    case Block::CoarseDirt:
    case Block::Mycelium:
    case Block::RootedDirt:
    case Block::Cactus:
    case Block::Dandelion:
    case Block::Poppy:
    case Block::Pumpkin:
    case Block::CarvedPumpkin:
    case Block::Melon:
    case Block::Tnt:
        return true;
    default:
        return false;
    }
}

bool isFlower(Block block) {
    return block == Block::Dandelion || block == Block::Poppy;
}

bool supportsFlower(Block block) {
    return block == Block::Grass || block == Block::Dirt || block == Block::Podzol ||
           block == Block::CoarseDirt || block == Block::Mycelium || block == Block::RootedDirt;
}

// Vanilla EndermanFreezeWhenLookedAt: a hostile enderman within 16 blocks that is being stared at
// does not move or jump; it only looks at the player.
class EndermanFreezeGoal : public Goal {
  public:
    explicit EndermanFreezeGoal(Enderman& owner) : enderman(owner) {
        setFlags(Flag::Jump | Flag::Move);
    }
    bool canUse() override {
        if (!enderman.hasTarget())
            return false;
        if (AiMath::distanceSqr(enderman.position, enderman.targetFeet()) > 256.0f)
            return false;
        return enderman.isPlayerStaring();
    }
    void start() override {
        enderman.navigation.stop();
    }
    void tick() override {
        const Vec3 target = enderman.targetFeet();
        enderman.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f,
                                       30.0f);
    }

  private:
    Enderman& enderman;
};

// Vanilla EndermanLookForPlayerGoal: the stare makes it hostile after 5 ticks (looking away
// before that cancels it); while hostile it teleports away when you stare from close, and next
// to you when you are far away and not looking.
class EndermanLookForPlayerGoal : public TargetGoal {
  public:
    explicit EndermanLookForPlayerGoal(Enderman& owner)
        : TargetGoal(owner, false), enderman(owner) {
        setFlags(Flag::Target);
    }

    bool canUse() override {
        if (!Mob::PlayerTargetable)
            return false;
        const float within = StareRange * Mob::PlayerDetectionScale;
        if (AiMath::distanceSqr(mob.position, mob.targetFeet()) > within * within)
            return false;
        return enderman.isPlayerStaring();
    }

    void start() override {
        pending = true;
        aggroTicks = reducedTickDelay(5);
        teleportTime = 0;
    }

    bool canContinueToUse() override {
        if (!Mob::PlayerTargetable)
            return false;
        if (pending)
            return enderman.isPlayerStaring();
        if (!mob.hasTarget())
            return false;
        return AiMath::distanceSqr(mob.position, mob.targetFeet()) <= StareRange * StareRange;
    }

    void stop() override {
        pending = false;
        TargetGoal::stop();
    }

    void tick() override {
        if (pending) {
            if (--aggroTicks <= 0) {
                pending = false;
                mob.setTarget(true);
            }
            return;
        }
        if (!mob.hasTarget())
            return;
        const float distanceSqr = AiMath::distanceSqr(mob.position, mob.targetFeet());
        if (enderman.isPlayerStaring()) {
            if (distanceSqr < 16.0f)
                enderman.teleportRandom();
            teleportTime = 0;
        } else if (distanceSqr > 256.0f && teleportTime++ >= reducedTickDelay(30) &&
                   enderman.teleportTowardsPlayer()) {
            teleportTime = 0;
        }
    }

  private:
    Enderman& enderman;
    bool pending{false};
    int aggroTicks{0};
    int teleportTime{0};
};

} // namespace

Enderman::Enderman(Vec3 feetPosition) : Mob(feetPosition, 0.6f, 2.9f, 40.0f) {
    movementSpeed = CalmWalkSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    yaw = AiMath::randomRange(-180.0f, 180.0f);
    lastHurtStamp = hurtByPlayerStamp;
    registerGoals();
}

void Enderman::registerGoals() {
    goalSelector.add<FloatGoal>(0, *this);
    goalSelector.add<EndermanFreezeGoal>(1, *this);
    goalSelector.add<MeleeAttackGoal>(2, *this, 1.0f, false);
    goalSelector.add<RandomStrollGoal>(7, *this, 1.0f);
    goalSelector.add<LookAtPlayerGoal>(8, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(8, *this);

    targetSelector.add<EndermanLookForPlayerGoal>(1, *this);
    targetSelector.add<HurtByTargetGoal>(2, *this);
}

bool Enderman::isPlayerStaring() {
    if (!viewerSet || !Mob::PlayerTargetable)
        return false;
    const Vec3 head = eyePosition();
    const float dx = head.x - viewerEye.x;
    const float dy = head.y - viewerEye.y;
    const float dz = head.z - viewerEye.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    if (distance < 0.001f)
        return true;
    const float lookLength =
        std::sqrt(viewerForward.x * viewerForward.x + viewerForward.y * viewerForward.y +
                  viewerForward.z * viewerForward.z);
    if (lookLength < 0.001f)
        return false;
    const float cosine = (viewerForward.x * dx + viewerForward.y * dy + viewerForward.z * dz) /
                         (distance * lookLength);
    return cosine > 1.0f - 0.025f / distance && hasLineOfSightToPlayer();
}

// One try: a free spot at or below (x, y, z) with solid floor and 2 free cells, no water.
bool Enderman::teleportTo(float targetX, float targetY, float targetZ) {
    World& level = world();
    const int x = static_cast<int>(std::floor(targetX));
    const int z = static_cast<int>(std::floor(targetZ));
    int feet = std::min(static_cast<int>(std::floor(targetY)), Chunk::Height - 4);
    if (!level.isChunkLoadedAt(x, z))
        return false;
    int steps = 0;
    while (feet > 1 && !level.isSolidAtBlock(x, feet - 1, z) && steps < 64) {
        --feet;
        ++steps;
    }
    if (feet <= 1 || !level.isSolidAtBlock(x, feet - 1, z))
        return false;
    for (int dy = -1; dy < 3; ++dy) {
        Block block = Block::Air;
        if (!level.tryGetBlockAtWorld(x, feet + dy, z, block) || isWaterBlock(block))
            return false;
        if (dy >= 0 && level.isSolidAtBlock(x, feet + dy, z))
            return false;
    }
    lastTeleportFrom = position;
    teleported = true;
    pendingSounds.push_back(MobSound::EndermanTeleport);
    position = {static_cast<float>(x) + 0.5f, static_cast<float>(feet),
                static_cast<float>(z) + 0.5f};
    velocity = {0.0f, 0.0f, 0.0f};
    navigation.stop();
    return true;
}

bool Enderman::teleportRandom() {
    return teleportTo(position.x + (AiMath::randomFloat() - 0.5f) * 64.0f,
                      position.y + static_cast<float>(AiMath::randomInt(64) - 32),
                      position.z + (AiMath::randomFloat() - 0.5f) * 64.0f);
}

bool Enderman::teleportTowardsPlayer() {
    const Vec3 player = playerFeet();
    float dx = position.x - player.x;
    float dy = position.y + height * 0.5f - (player.y + Player::EyeHeight);
    float dz = position.z - player.z;
    const float length = std::sqrt(dx * dx + dy * dy + dz * dz);
    if (length > 0.001f) {
        dx /= length;
        dy /= length;
        dz /= length;
    }
    return teleportTo(position.x + (AiMath::randomFloat() - 0.5f) * 8.0f - dx * 16.0f,
                      position.y + static_cast<float>(AiMath::randomInt(16) - 8) - dy * 16.0f,
                      position.z + (AiMath::randomFloat() - 0.5f) * 8.0f - dz * 16.0f);
}

void Enderman::dodgeProjectile() {
    for (int attempt = 0; attempt < 64; ++attempt) {
        if (teleportRandom())
            return;
    }
}

void Enderman::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::EndermanDeath : MobSound::EndermanHurt);
    if (died) {
        static std::mt19937 lootRandom{std::random_device{}()};
        if (std::uniform_int_distribution<int>(0, 1)(lootRandom) > 0) { // 0-1 ender pearl
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::EnderPearl});
        }
        if (carried != Block::Air) { // it drops the block it carries
            pendingDrops.push_back({carried, 1});
            carried = Block::Air;
        }
        return;
    }
    // Hurt by something that is not the player (water, fire, a fall...): it teleports 9 times
    // in 10.
    const bool byPlayer = hurtByPlayerStamp != lastHurtStamp;
    lastHurtStamp = hurtByPlayerStamp;
    if (!byPlayer && AiMath::randomInt(10) != 0)
        wantTeleport = true;
}

bool Enderman::skyExposed() const {
    const World& level = world();
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    for (int y = static_cast<int>(std::floor(position.y + eyeHeight)) + 1; y < Chunk::Height; ++y) {
        if (level.isSolidAtBlock(x, y, z))
            return false;
    }
    return true;
}

// Vanilla EndermanTakeBlockGoal.tick: a random cell within 2 blocks that the enderman can "see".
void Enderman::tryPickUp() {
    World& level = world();
    const int x = static_cast<int>(std::floor(position.x - 2.0f + AiMath::randomFloat() * 4.0f));
    const int y = static_cast<int>(std::floor(position.y + AiMath::randomFloat() * 3.0f));
    const int z = static_cast<int>(std::floor(position.z - 2.0f + AiMath::randomFloat() * 4.0f));
    Block block = Block::Air;
    if (!level.isChunkLoadedAt(x, z) || !level.tryGetBlockAtWorld(x, y, z, block) ||
        !endermanHoldable(block)) {
        return;
    }
    // The first solid block on the way from its middle to the cell must be that cell.
    const float fromX = std::floor(position.x) + 0.5f;
    const float fromZ = std::floor(position.z) + 0.5f;
    const float fromY = static_cast<float>(y) + 0.5f;
    const float toX = static_cast<float>(x) + 0.5f;
    const float toZ = static_cast<float>(z) + 0.5f;
    const float length = std::sqrt((toX - fromX) * (toX - fromX) + (toZ - fromZ) * (toZ - fromZ));
    const int steps = std::max(1, static_cast<int>(length / 0.25f));
    for (int i = 0; i <= steps; ++i) {
        const float t = static_cast<float>(i) / static_cast<float>(steps);
        const int cellX = static_cast<int>(std::floor(fromX + (toX - fromX) * t));
        const int cellZ = static_cast<int>(std::floor(fromZ + (toZ - fromZ) * t));
        if (cellX == x && cellZ == z)
            break;
        if (level.isSolidAtBlock(cellX, static_cast<int>(std::floor(fromY)), cellZ))
            return;
    }
    if (level.setBlockAtWorld(x, y, z, Block::Air))
        carried = block;
}

// Vanilla EndermanLeaveBlockGoal.tick: one random cell within 1 block; it needs a free cell on
// a full block, soil for a flower / sand for a cactus, and no mob in the way.
void Enderman::tryPlace() {
    World& level = world();
    const int x = static_cast<int>(std::floor(position.x - 1.0f + AiMath::randomFloat() * 2.0f));
    const int y = static_cast<int>(std::floor(position.y + AiMath::randomFloat() * 2.0f));
    const int z = static_cast<int>(std::floor(position.z - 1.0f + AiMath::randomFloat() * 2.0f));
    Block here = Block::Air;
    Block below = Block::Air;
    if (y < 1 || !level.isChunkLoadedAt(x, z) || !level.tryGetBlockAtWorld(x, y, z, here) ||
        here != Block::Air || !level.tryGetBlockAtWorld(x, y - 1, z, below) ||
        below == Block::Air || below == Block::Bedrock || !level.isSolidAtBlock(x, y - 1, z)) {
        return;
    }
    if (isFlower(carried) && !supportsFlower(below))
        return;
    if (carried == Block::Cactus && below != Block::Sand && below != Block::RedSand)
        return;
    const auto overlaps = [&](Vec3 feet, float entityWidth, float entityHeight) {
        const float half = entityWidth * 0.5f;
        return feet.x + half > static_cast<float>(x) && feet.x - half < static_cast<float>(x + 1) &&
               feet.z + half > static_cast<float>(z) && feet.z - half < static_cast<float>(z + 1) &&
               feet.y + entityHeight > static_cast<float>(y) && feet.y < static_cast<float>(y + 1);
    };
    if (overlaps(playerFeet(), 0.6f, 1.8f))
        return;
    for (Mob* other : Mob::registry()) {
        if (other != this && !other->dead && overlaps(other->position, other->width, other->height))
            return;
    }
    if (level.setBlockAtWorld(x, y, z, carried))
        carried = Block::Air;
}

Vec3 Enderman::carriedPosition() const {
    const float radians = yaw * (Pi / 180.0f);
    return {position.x + std::sin(radians) * 0.55f, position.y + 1.35f,
            position.z + std::cos(radians) * 0.55f};
}

void Enderman::frameStart(World& level, float deltaTime) {
    (void)level;
    ageSeconds += deltaTime;
    movementSpeed = hasTarget() ? AngryWalkSpeed : CalmWalkSpeed; // +0.15 attribute while hostile
}

// Runs every AI tick (20 Hz).
void Enderman::customAiStep() {
    Mob::customAiStep();
    const bool staring = isPlayerStaring();
    if (staring && !wasStaredAt)
        pendingSounds.push_back(MobSound::EndermanStare);
    wasStaredAt = staring;
    if (hasTarget() && !hadTarget) {
        targetSince = aiTime();
        pendingSounds.push_back(MobSound::EndermanScream);
    }
    hadTarget = hasTarget();

    // Daylight under open sky (30 s after it last got a target): it blinks away and calms down.
    if (daylight && aiTime() - targetSince >= 600 && skyExposed() &&
        AiMath::randomFloat() * 30.0f < 1.2f) {
        clearTarget();
        teleportRandom();
    }

    if (isInWater()) { // water hurts it: 1 hp every half second (and it blinks away, see onHurt)
        if (waterTicks++ % 10 == 0)
            hurt(1.0f, Vec3{0.0f, 0.0f, 0.0f});
    } else {
        waterTicks = 0;
    }

    if (wantTeleport) {
        wantTeleport = false;
        teleportRandom();
    }

    // Vanilla take / leave block goals (their chances per game tick: 1/20 and 1/2000).
    if (carried == Block::Air) {
        if (AiMath::randomInt(20) == 0)
            tryPickUp();
    } else if (AiMath::randomInt(2000) == 0) {
        tryPlace();
    }
}

void Enderman::afterPhysics(float deltaTime) {
    const bool moving = isMoving();
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 3.0f;
    if (dying || dead)
        return;
    ambientSoundTimer -= deltaTime;
    if (ambientSoundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::EndermanIdle);
        ambientSoundTimer = AiMath::randomRange(3.0f, 8.0f);
    }
}

void Enderman::draw(GLuint shaderProgram) const {
    const SkinModel* model = EndermanModel::get();
    if (model == nullptr)
        return;

    std::array<float, EndermanModel::PartCount> angles{};
    std::array<float, EndermanModel::PartCount> yawAngles{};
    std::array<float, EndermanModel::PartCount> rollAngles{};
    std::array<Vec3, EndermanModel::PartCount> offsets{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * MaxSwing * blend;
    angles[EndermanModel::RightLeg] = swing;
    angles[EndermanModel::LeftLeg] = -swing;
    angles[EndermanModel::RightArm] = -swing;
    angles[EndermanModel::LeftArm] = swing;
    // Idle arm sway of every humanoid.
    rollAngles[EndermanModel::RightArm] =
        (std::cos(ageSeconds * 1.8f) * 0.05f + 0.05f) * (180.0f / Pi);
    rollAngles[EndermanModel::LeftArm] = -rollAngles[EndermanModel::RightArm];
    if (carried != Block::Air) { // both arms forward around the block
        angles[EndermanModel::RightArm] = -0.5f * (180.0f / Pi);
        angles[EndermanModel::LeftArm] = -0.5f * (180.0f / Pi);
        rollAngles[EndermanModel::RightArm] = 0.05f * (180.0f / Pi);
        rollAngles[EndermanModel::LeftArm] = -0.05f * (180.0f / Pi);
    }
    const float headPitch = dying ? 0.0f : modelHeadPitch();
    const float headYaw = dying ? 0.0f : relativeHeadYaw();
    angles[EndermanModel::Head] = headPitch;
    angles[EndermanModel::Hat] = headPitch;
    yawAngles[EndermanModel::Head] = headYaw;
    yawAngles[EndermanModel::Hat] = headYaw;
    const bool creepy = isCreepy() && !dying;
    Vec3 eyeOffset{0.0f, 0.0f, 0.0f};
    if (creepy) { // the head rises 5 px, the jaw (hat) stays: the mouth opens
        offsets[EndermanModel::Head] = {0.0f, 5.0f, 0.0f};
        eyeOffset = {0.0f, 5.0f, 0.0f};
    }
    Vec3 drawPosition = position;
    if (creepy) { // the angry enderman shakes
        drawPosition.x += AiMath::randomRange(-0.03f, 0.03f);
        drawPosition.z += AiMath::randomRange(-0.03f, 0.03f);
    }

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const Vec3 noOffset{0.0f, 0.0f, 0.0f};
    const Vec3 unitScale{1.0f, 1.0f, 1.0f};
    const Vec3 hurtTint{1.0f, 0.1f, 0.1f};
    model->draw(shaderProgram, drawPosition, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), rollAngles.data(), 0.0f, noOffset, noOffset, unitScale, hurtTint,
                offsets.data());

    if (const SkinModel* eyes = EndermanModel::getEyes()) { // the glowing eyes, on top
        const float eyeAngle[1] = {headPitch};
        const float eyeYaw[1] = {headYaw};
        const float eyeRoll[1] = {0.0f};
        const Vec3 eyeOffsets[1] = {eyeOffset};
        const GLint emissiveLocation =
            glGetUniformLocation(shaderProgram, "emissive"); // REDSTONE_EMISSIVE
        glUniform1f(emissiveLocation, 1.0f);
        eyes->draw(shaderProgram, drawPosition, yaw, eyeAngle, 1, 0.0f, roll, eyeYaw, eyeRoll, 0.0f,
                   noOffset, noOffset, unitScale, hurtTint, eyeOffsets);
        glUniform1f(emissiveLocation, 0.0f);
    }
}
