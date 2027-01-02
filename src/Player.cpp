#include "Player.hpp"

#include "BlockShapes.hpp" // WOOD_FENCES
#include "DoorShape.hpp"   // DOOR_COLLISION
#include "World.hpp"

#include <GLFW/glfw3.h>

#include <algorithm>
#include <cmath>

namespace {

constexpr float Gravity = 24.0f;
constexpr float JumpSpeed = 7.76f; // JAVA_PLAYER: 1.25 blocks high
constexpr float WalkSpeed = 4.317f;
constexpr float SprintMultiplier = 1.3f;
// SNEAK_SPRINT
constexpr float SprintDoubleTapSeconds = 0.35f; // second W press within this time = sprint
constexpr float SneakSpeedFactor = 0.3f;
constexpr float SneakEyeDrop = 0.35f; // eyes 1.62 -> 1.27 like Minecraft
constexpr float SneakStepDown = 0.6f; // ground must be within this far below when sneaking
constexpr float SneakHeight = 1.5f;   // SNEAK_HITBOX
constexpr float MaximumFallSpeed = 45.0f;
constexpr float MaximumSubstep = 0.2f;
constexpr float CollisionEpsilon = 0.0001f;
// SWIMMING
constexpr float WaterSpeedFactor = 0.6f; // horizontal speed in water
constexpr float SwimUpSpeed = 3.5f;
constexpr float SinkSpeed = 2.0f;
constexpr float WaterExitSpeed = 8.0f; // hop out onto the shore
// NOCLIP
constexpr float FlySpeed = 12.0f;
constexpr float FlyFastMultiplier = 4.0f;

// DRIPSTONE_COLLISION: pointed dripstone is solid for the player, with Minecraft's narrow boxes
// (sixteenths of a block): a tip is 6 wide (a stalagmite tip 11 tall, a stalactite tip from 5 up
// to the top, a merged tip the whole height), a frustum 8, a middle 10, a base 12. The box is
// nudged inside its cell with the same hash the sprite is drawn with (Chunk::addPlant), so you
// hit what you see.
struct SolidBox {
    float minX;
    float maxX;
    float minY;
    float maxY;
    float minZ;
    float maxZ;
};

bool pointedDripstoneBox(Block block, int x, int y, int z, SolidBox& box) {
    if (!isPointedDripstone(block))
        return false;
    std::uint32_t hash =
        static_cast<std::uint32_t>(x) * 3129871U ^ static_cast<std::uint32_t>(z) * 116129781U;
    hash ^= hash >> 15U;
    hash *= 0x2c1b3c6dU;
    hash ^= hash >> 12U;
    const float centerX =
        static_cast<float>(x) + 0.5f + (static_cast<float>(hash & 0xffU) / 255.0f - 0.5f) * 0.5f;
    const float centerZ = static_cast<float>(z) + 0.5f +
                          (static_cast<float>((hash >> 8U) & 0xffU) / 255.0f - 0.5f) * 0.5f;
    float halfWidth = 3.0f / 16.0f;
    float low = 0.0f;
    float high = 1.0f;
    switch (pointedThickness(block)) {
    case PointedThickness::Frustum:
        halfWidth = 4.0f / 16.0f;
        break;
    case PointedThickness::Middle:
        halfWidth = 5.0f / 16.0f;
        break;
    case PointedThickness::Base:
        halfWidth = 6.0f / 16.0f;
        break;
    case PointedThickness::Tip:
        if (isStalagmiteBlock(block))
            high = 11.0f / 16.0f;
        else
            low = 5.0f / 16.0f;
        break;
    default:
        break; // a merged tip: 6 wide, the whole height
    }
    box = {centerX - halfWidth,          centerX + halfWidth, static_cast<float>(y) + low,
           static_cast<float>(y) + high, centerZ - halfWidth, centerZ + halfWidth};
    return true;
}

// Does the box of the player (feet, width, height) overlap a box of pointed dripstone? Boxes can
// stick out of their cell by up to a quarter block, so the cells next to the player are looked at.
bool touchesPointedDripstone(const World& world, Vec3 feet, float halfWidth, float height) {
    const int minX = static_cast<int>(std::floor(feet.x - halfWidth)) - 1;
    const int maxX = static_cast<int>(std::floor(feet.x + halfWidth)) + 1;
    const int minY = static_cast<int>(std::floor(feet.y + CollisionEpsilon));
    const int maxY = static_cast<int>(std::floor(feet.y + height - CollisionEpsilon));
    const int minZ = static_cast<int>(std::floor(feet.z - halfWidth)) - 1;
    const int maxZ = static_cast<int>(std::floor(feet.z + halfWidth)) + 1;
    for (int x = minX; x <= maxX; ++x) {
        for (int z = minZ; z <= maxZ; ++z) {
            for (int y = minY; y <= maxY; ++y) {
                Block block = Block::Air;
                SolidBox box{};
                if (!world.tryGetBlockAtWorld(x, y, z, block) ||
                    !pointedDripstoneBox(block, x, y, z, box)) {
                    continue;
                }
                if (feet.x + halfWidth - CollisionEpsilon > box.minX &&
                    feet.x - halfWidth + CollisionEpsilon < box.maxX &&
                    feet.y + height - CollisionEpsilon > box.minY &&
                    feet.y + CollisionEpsilon < box.maxY &&
                    feet.z + halfWidth - CollisionEpsilon > box.minZ &&
                    feet.z - halfWidth + CollisionEpsilon < box.maxZ) {
                    return true;
                }
            }
        }
    }
    return false;
}

// REDSTONE_PISTON_COLLISION: the piston head (plate + rod) and the extended piston body (12/16 +
// rod) only fill part of their cell. t runs along the facing: 0 = back of the cell, 1 = front.
int pistonBoxesAt(Block block, int x, int y, int z, SolidBox* boxes) {
    const int facing = redstone::pistonFacing(block);
    const bool head = redstone::isPistonHead(block);
    const int axis = facing <= 1 ? 1 : (facing <= 3 ? 2 : 0); // 0 x, 1 y, 2 z
    const bool positive = facing == 1 || facing == 3 || facing == 5;
    const float origin[3] = {static_cast<float>(x), static_cast<float>(y), static_cast<float>(z)};
    auto make = [&](float t0, float t1, float low, float high) {
        float minV[3] = {origin[0] + low, origin[1] + low, origin[2] + low};
        float maxV[3] = {origin[0] + high, origin[1] + high, origin[2] + high};
        minV[axis] = origin[axis] + (positive ? t0 : 1.0f - t1);
        maxV[axis] = origin[axis] + (positive ? t1 : 1.0f - t0);
        return SolidBox{minV[0], maxV[0], minV[1], maxV[1], minV[2], maxV[2]};
    };
    constexpr float Rod0 = 6.0f / 16.0f;
    constexpr float Rod1 = 10.0f / 16.0f;
    constexpr float Plate = 12.0f / 16.0f;
    if (head) {
        boxes[0] = make(Plate, 1.0f, 0.0f, 1.0f);
        boxes[1] = make(0.0f, Plate, Rod0, Rod1);
    } else {
        boxes[0] = make(0.0f, Plate, 0.0f, 1.0f);
        boxes[1] = make(Plate, 1.0f, Rod0, Rod1);
    }
    return 2;
}

// DOOR_COLLISION / WOOD_FENCES: doors, trapdoors, fences and fence gates fill only their boxes
// (see BlockShapes.hpp), not the whole cell. A box can be taller than its cell (a fence is 1.5
// high), so the cell under the player's box is looked at too.
int boardBoxesAt(const World& world, int x, int y, int z, SolidBox* boxes) {
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, block))
        return 0;
    if (block == Block::BigDripleaf) { // LUSH_PLATE: a plate 5/16 thick at the top of the cell
        boxes[0] = {static_cast<float>(x),
                    static_cast<float>(x + 1),
                    static_cast<float>(y) + 11.0f / 16.0f,
                    static_cast<float>(y + 1),
                    static_cast<float>(z),
                    static_cast<float>(z + 1)};
        return 1;
    }
    if (block == Block::Azalea || block == Block::FloweringAzalea) { // LUSH_FIXES: leafy top + stem
        boxes[0] = {static_cast<float>(x),        static_cast<float>(x + 1),
                    static_cast<float>(y) + 0.5f, static_cast<float>(y + 1),
                    static_cast<float>(z),        static_cast<float>(z + 1)};
        boxes[1] = {static_cast<float>(x) + 0.375f, static_cast<float>(x) + 0.625f,
                    static_cast<float>(y),          static_cast<float>(y) + 0.5f,
                    static_cast<float>(z) + 0.375f, static_cast<float>(z) + 0.625f};
        return 2;
    }
    if (redstone::isPistonHead(block) ||
        (redstone::isPiston(block) &&
         redstone::pistonExtended(block))) { // REDSTONE_PISTON_COLLISION
        return pistonBoxesAt(block, x, y, z, boxes);
    }
    if (block == Block::Bamboo || block == Block::BambooSmallLeaves ||
        block == Block::BambooLargeLeaves) { // BAMBOO_JUNGLE: a thin pole, 3 pixels wide
        boxes[0] = {static_cast<float>(x) + 0.40625f,
                    static_cast<float>(x) + 0.59375f,
                    static_cast<float>(y),
                    static_cast<float>(y + 1),
                    static_cast<float>(z) + 0.40625f,
                    static_cast<float>(z) + 0.59375f};
        return 1;
    }
    if (!isShapedBlock(block))
        return 0;
    BlockBox local[MaxShapeBoxes];
    const int count = blockShapeBoxes(world, block, x, y, z, ShapeUse::Collide, local);
    for (int index = 0; index < count; ++index) {
        boxes[index] = {
            static_cast<float>(x) + local[index].minX, static_cast<float>(x) + local[index].maxX,
            static_cast<float>(y) + local[index].minY, static_cast<float>(y) + local[index].maxY,
            static_cast<float>(z) + local[index].minZ, static_cast<float>(z) + local[index].maxZ};
    }
    return count;
}

// A whole-cell obstacle. Shaped blocks are left out: their boxes are tested one by one.
bool isFullSolid(const World& world, int x, int y, int z) {
    if (!world.isSolidAtBlock(x, y, z))
        return false;
    Block block = Block::Air;
    // LUSH_PLATE: the big dripleaf is a thin plate (see boardBoxesAt), not a whole block
    return !(world.tryGetBlockAtWorld(x, y, z, block) &&
             (isShapedBlock(block) || block == Block::BigDripleaf ||
              redstone::isPistonHead(block) // REDSTONE_PISTON_COLLISION
              || (redstone::isPiston(block) && redstone::pistonExtended(block))));
}

bool boxOverlapsPlayer(const SolidBox& box, Vec3 feet, float halfWidth, float height) {
    return feet.x + halfWidth - CollisionEpsilon > box.minX &&
           feet.x - halfWidth + CollisionEpsilon < box.maxX &&
           feet.y + height - CollisionEpsilon > box.minY && feet.y + CollisionEpsilon < box.maxY &&
           feet.z + halfWidth - CollisionEpsilon > box.minZ &&
           feet.z - halfWidth + CollisionEpsilon < box.maxZ;
}

bool touchesDoorBoard(const World& world, Vec3 feet, float halfWidth, float height) {
    const int minX = static_cast<int>(std::floor(feet.x - halfWidth + CollisionEpsilon));
    const int maxX = static_cast<int>(std::floor(feet.x + halfWidth - CollisionEpsilon));
    const int minY = static_cast<int>(std::floor(feet.y + CollisionEpsilon));
    const int maxY = static_cast<int>(std::floor(feet.y + height - CollisionEpsilon));
    const int minZ = static_cast<int>(std::floor(feet.z - halfWidth + CollisionEpsilon));
    const int maxZ = static_cast<int>(std::floor(feet.z + halfWidth - CollisionEpsilon));
    for (int x = minX; x <= maxX; ++x) {
        for (int z = minZ; z <= maxZ; ++z) {
            for (int y = minY - 1; y <= maxY; ++y) {
                SolidBox boxes[MaxShapeBoxes];
                const int count = boardBoxesAt(world, x, y, z, boxes);
                for (int index = 0; index < count; ++index) {
                    if (boxOverlapsPlayer(boxes[index], feet, halfWidth, height))
                        return true;
                }
            }
        }
    }
    return false;
}

// Where the player comes to rest after a vertical move into something solid: on top of what is
// under his feet (falling) or just under what is over his head (rising). Whole blocks give the
// top and bottom of their cell, pointed dripstone the top and bottom of its box. `candidate` is
// the position that collided.
float verticalRestingY(const World& world, Vec3 candidate, bool falling, bool withPointed,
                       float halfWidth, float height) {
    const float probe = falling ? candidate.y : candidate.y + height; // the point that went in
    float best =
        falling ? std::floor(candidate.y) + 1.0f : std::floor(candidate.y + height) - height;
    bool found = false;
    const int minX = static_cast<int>(std::floor(candidate.x - halfWidth + CollisionEpsilon));
    const int maxX = static_cast<int>(std::floor(candidate.x + halfWidth - CollisionEpsilon));
    const int minZ = static_cast<int>(std::floor(candidate.z - halfWidth + CollisionEpsilon));
    const int maxZ = static_cast<int>(std::floor(candidate.z + halfWidth - CollisionEpsilon));
    const int cellY = static_cast<int>(std::floor(probe));
    for (int x = minX; x <= maxX; ++x) {
        for (int z = minZ; z <= maxZ; ++z) {
            if (isFullSolid(world, x, cellY, z)) {
                const float edge =
                    falling ? static_cast<float>(cellY + 1) : static_cast<float>(cellY) - height;
                best = found ? (falling ? std::max(best, edge) : std::min(best, edge)) : edge;
                found = true;
            }
        }
    }
    if (withPointed) {
        for (int x = minX - 1; x <= maxX + 1; ++x) {
            for (int z = minZ - 1; z <= maxZ + 1; ++z) {
                Block block = Block::Air;
                SolidBox box{};
                if (!world.tryGetBlockAtWorld(x, cellY, z, block) ||
                    !pointedDripstoneBox(block, x, cellY, z, box)) {
                    continue;
                }
                if (!(candidate.x + halfWidth - CollisionEpsilon > box.minX &&
                      candidate.x - halfWidth + CollisionEpsilon < box.maxX &&
                      candidate.z + halfWidth - CollisionEpsilon > box.minZ &&
                      candidate.z - halfWidth + CollisionEpsilon < box.maxZ && probe >= box.minY &&
                      probe < box.maxY)) {
                    continue;
                }
                const float edge = falling ? box.maxY : box.minY - height;
                best = found ? (falling ? std::max(best, edge) : std::min(best, edge)) : edge;
                found = true;
            }
        }
    }
    // DOOR_COLLISION / WOOD_FENCES: rest on the top (falling) or under the bottom (rising) of a
    // box. Every box that the player's box covers counts, also the ones of the cell below.
    if (withPointed) {
        const int boardMinY = static_cast<int>(std::floor(candidate.y + CollisionEpsilon)) - 1;
        const int boardMaxY = static_cast<int>(std::floor(candidate.y + height - CollisionEpsilon));
        for (int x = minX; x <= maxX; ++x) {
            for (int z = minZ; z <= maxZ; ++z) {
                for (int y = boardMinY; y <= boardMaxY; ++y) {
                    SolidBox boxes[MaxShapeBoxes];
                    const int count = boardBoxesAt(world, x, y, z, boxes);
                    for (int index = 0; index < count; ++index) {
                        if (!boxOverlapsPlayer(boxes[index], candidate, halfWidth, height))
                            continue;
                        const float edge = falling ? boxes[index].maxY : boxes[index].minY - height;
                        best =
                            found ? (falling ? std::max(best, edge) : std::min(best, edge)) : edge;
                        found = true;
                    }
                }
            }
        }
    }
    return best;
}

// HONEY_EFFECTS: is there a honey block under a box whose feet are at `feet`?
bool honeyBlockUnder(const World& world, Vec3 feet, float halfWidth) {
    const int y = static_cast<int>(std::floor(feet.y - 0.05f));
    const float offsets[3] = {-halfWidth * 0.9f, 0.0f, halfWidth * 0.9f};
    for (const float dx : offsets) {
        for (const float dz : offsets) {
            Block block = Block::Air;
            if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(feet.x + dx)), y,
                                         static_cast<int>(std::floor(feet.z + dz)), block) &&
                block == Block::HoneyBlock) {
                return true;
            }
        }
    }
    return false;
}

// HONEY_EFFECTS: is a honey block pressed against the body (feet, chest or head height)?
bool honeyBlockBeside(const World& world, Vec3 feet, float halfWidth) {
    const float reach = halfWidth + 0.06f;
    const float heights[3] = {0.2f, 0.9f, 1.6f};
    const float directions[4][2] = {{1.0f, 0.0f}, {-1.0f, 0.0f}, {0.0f, 1.0f}, {0.0f, -1.0f}};
    for (const float height : heights) {
        for (const auto& direction : directions) {
            Block block = Block::Air;
            if (world.tryGetBlockAtWorld(
                    static_cast<int>(std::floor(feet.x + direction[0] * reach)),
                    static_cast<int>(std::floor(feet.y + height)),
                    static_cast<int>(std::floor(feet.z + direction[1] * reach)), block) &&
                block == Block::HoneyBlock) {
                return true;
            }
        }
    }
    return false;
}

// SLIME_BLOCK: is there a slime block under a box whose feet are at `feet`?
bool slimeBlockUnder(const World& world, Vec3 feet, float halfWidth) {
    const int y = static_cast<int>(std::floor(feet.y - 0.05f));
    const float offsets[3] = {-halfWidth * 0.9f, 0.0f, halfWidth * 0.9f};
    for (const float dx : offsets) {
        for (const float dz : offsets) {
            Block block = Block::Air;
            if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(feet.x + dx)), y,
                                         static_cast<int>(std::floor(feet.z + dz)), block) &&
                block == Block::SlimeBlock) {
                return true;
            }
        }
    }
    return false;
}

} // namespace

Player::Player(Vec3 initialFeetPosition) : feetPosition(initialFeetPosition) {}

void Player::teleport(Vec3 position) {
    feetPosition = position;
    movementVelocity = {0.0f, 0.0f, 0.0f};
    impulseVelocity = {0.0f, 0.0f, 0.0f};
    grounded = false;
    jumpedThisFrameFlag = false;
    fallDistance = 0.0f;
    landingDistance = 0.0f;
    inWaterFlag = false;
    inLavaFlag = false; // LAVA
    headUnderwaterFlag = false;
}

void Player::update(GLFWwindow* window, World& world, Camera& camera, float deltaTime) {
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    jumpedThisFrameFlag = false;
    // NOCLIP: G toggles flying through walls.
    const bool flyKeyDown = glfwGetKey(window, GLFW_KEY_G) == GLFW_PRESS;
    if (flyKeyDown && !flyKeyWasDown) {
        if (!flying) {
            flying = true;
        } else if (!collidesAt(world, feetPosition, false)) {
            // Only land in open space; inside rock the switch is refused.
            flying = false;
            grounded = false;
            movementVelocity = {0.0f, 0.0f, 0.0f};
            fallDistance = 0.0f;
        }
    }
    flyKeyWasDown = flyKeyDown;
    if (flying) {
        sneakingFlag = false; // SNEAK_SPRINT
        sprintingFlag = false;
        bodyHeight = Height;
        updateFlight(window, camera, dt);
        return;
    }
    const float yawRadians = camera.yaw * 0.01745329251994329577f;
    const Vec3 forward{std::cos(yawRadians), 0.0f, std::sin(yawRadians)};
    const Vec3 right{-std::sin(yawRadians), 0.0f, std::cos(yawRadians)};

    float inputForward = 0.0f;
    float inputRight = 0.0f;
    if (glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS)
        inputForward += 1.0f;
    if (glfwGetKey(window, GLFW_KEY_S) == GLFW_PRESS)
        inputForward -= 1.0f;
    if (glfwGetKey(window, GLFW_KEY_D) == GLFW_PRESS)
        inputRight += 1.0f;
    if (glfwGetKey(window, GLFW_KEY_A) == GLFW_PRESS)
        inputRight -= 1.0f;

    Vec3 horizontalWish = forward * inputForward + right * inputRight;
    const float wishLength =
        std::sqrt(horizontalWish.x * horizontalWish.x + horizontalWish.z * horizontalWish.z);
    if (wishLength > 1.0f)
        horizontalWish = horizontalWish * (1.0f / wishLength);
    // SWIMMING: feet/chest and eyes are tested separately.
    inWaterFlag = waterAt(world, feetPosition.y + 0.4f) || waterAt(world, feetPosition.y + 1.0f);
    inLavaFlag = lavaAt(world, feetPosition.y + 0.4f) // LAVA
                 || lavaAt(world, feetPosition.y + 1.0f);
    const bool inFluid = inWaterFlag || inLavaFlag;
    headUnderwaterFlag = waterAt(world, feetPosition.y + EyeHeight);
    bool inBerryBush = false;
    for (int x = static_cast<int>(std::floor(feetPosition.x - Width * 0.5f));
         x <= static_cast<int>(std::floor(feetPosition.x + Width * 0.5f)); ++x) {
        for (int z = static_cast<int>(std::floor(feetPosition.z - Width * 0.5f));
             z <= static_cast<int>(std::floor(feetPosition.z + Width * 0.5f)); ++z) {
            for (int y = static_cast<int>(std::floor(feetPosition.y));
                 y <= static_cast<int>(std::floor(feetPosition.y + 1.0f)); ++y) {
                Block block = Block::Air;
                if (world.tryGetBlockAtWorld(x, y, z, block) && block >= Block::SweetBerryBush1 &&
                    block <= Block::SweetBerryBush3) {
                    inBerryBush = true;
                }
            }
        }
    }
    const bool onHoney =
        grounded && honeyBlockUnder(world, feetPosition, Width * 0.5f); // HONEY_EFFECTS
    // SNEAK_SPRINT (Minecraft): Shift = sneak, double-tap W or Ctrl + W = sprint.
    const bool forwardDown = glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS;
    const bool shiftSneak =
        glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS && !inFluid && !isSeated();
    // SNEAK_HITBOX: standing up needs room. Under a low ceiling the player stays crouched.
    bool forcedCrouch = false;
    if (!shiftSneak && bodyHeight < Height - 0.001f) {
        const float crouchedHeight = bodyHeight;
        bodyHeight = Height;
        forcedCrouch = collidesAt(world, feetPosition, false);
        bodyHeight = crouchedHeight;
    }
    sneakingFlag = shiftSneak || forcedCrouch;
    bodyHeight = sneakingFlag ? SneakHeight : Height;
    sprintTapTimer = std::max(0.0f, sprintTapTimer - dt);
    bool sprintRequested = forwardDown && glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS;
    if (forwardDown && !wasForwardDown) {
        if (sprintTapTimer > 0.0f) {
            sprintRequested = true;
            sprintTapTimer = 0.0f;
        } else {
            sprintTapTimer = SprintDoubleTapSeconds;
        }
    }
    wasForwardDown = forwardDown;
    if (sneakingFlag || inFluid || inputForward <= 0.0f || hitWallLastFrame || isSeated() || !sprintAllowed)
        sprintingFlag = false;
    else if (sprintRequested)
        sprintingFlag = true;
    const float speed =
        WalkSpeed * (sprintingFlag ? SprintMultiplier : 1.0f) *
        (sneakingFlag ? SneakSpeedFactor : 1.0f) *
        (inLavaFlag ? 0.35f : (inWaterFlag ? WaterSpeedFactor : 1.0f)) *
        (inBerryBush ? 0.45f : 1.0f) * speedMultiplier *
        (grounded && slimeBlockUnder(world, feetPosition, Width * 0.5f) ? 0.8f
                                                                        : 1.0f) // SLIME_BLOCK
        * (onHoney ? 0.4f : 1.0f); // HONEY_EFFECTS: slow

    const float previousX = feetPosition.x;
    const float previousZ = feetPosition.z;
    float moveX = (horizontalWish.x * speed + impulseVelocity.x) * dt;
    float moveZ = (horizontalWish.z * speed + impulseVelocity.z) * dt;
    if (shiftSneak && grounded) {
        // SNEAK_EDGE (Minecraft): a sneaking player on the ground cannot walk off an edge.
        // A move is shortened until the body still has ground within SneakStepDown below.
        const auto hasGround = [&](float dx, float dz) {
            return collidesAt(
                world, {feetPosition.x + dx, feetPosition.y - SneakStepDown, feetPosition.z + dz},
                false);
        };
        if (hasGround(0.0f, 0.0f)) { // not when already hanging in the air (stuck guard)
            constexpr float backOff = 0.01f;
            const auto shorten = [&](float value) {
                return std::fabs(value) <= backOff ? 0.0f : value - std::copysign(backOff, value);
            };
            while (moveX != 0.0f && !hasGround(moveX, 0.0f))
                moveX = shorten(moveX);
            while (moveZ != 0.0f && !hasGround(0.0f, moveZ))
                moveZ = shorten(moveZ);
            while (moveX != 0.0f && moveZ != 0.0f && !hasGround(moveX, moveZ)) {
                moveX = shorten(moveX);
                moveZ = shorten(moveZ);
            }
        }
    }
    const float impulseDecay = std::exp(-5.0f * dt); // an explosion push fades quickly
    impulseVelocity.x *= impulseDecay;
    impulseVelocity.z *= impulseDecay;
    const bool blockedX = moveAxis(world, 0, moveX);
    const bool blockedZ = moveAxis(world, 2, moveZ);
    hitWallLastFrame = blockedX || blockedZ; // SNEAK_SPRINT: a wall stops the sprint
    movementVelocity.x = dt > 0.0f ? (feetPosition.x - previousX) / dt : 0.0f;
    movementVelocity.z = dt > 0.0f ? (feetPosition.z - previousZ) / dt : 0.0f;

    const bool spaceDown = glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS;
    if (spaceDown && grounded && !inFluid) {
        movementVelocity.y =
            JumpSpeed * jumpMultiplier * (onHoney ? 0.5f : 1.0f); // JUMP_BOOST, HONEY_EFFECTS
        grounded = false;
        fallDistance = 0.0f;
        jumpedThisFrameFlag = true;
    }

    if (inFluid) { // swimming physics also in lava
        // SWIMMING: no gravity; the speed eases towards swimming up or sinking.
        fallDistance = 0.0f;
        const float target = spaceDown ? SwimUpSpeed : -SinkSpeed;
        const float rate = spaceDown ? 6.0f : 3.0f;
        movementVelocity.y += (target - movementVelocity.y) * std::min(1.0f, rate * dt);
        if (spaceDown && !headUnderwaterFlag && (blockedX || blockedZ)) {
            movementVelocity.y = WaterExitSpeed; // climb out onto the shore
        }
    } else {
        // REDSTONE_SLOW_FALLING: slow falling = a quarter of the gravity, at most 1.5 blocks/s
        movementVelocity.y =
            std::max(movementVelocity.y - Gravity * (slowFalling ? 0.25f : 1.0f) * dt,
                     -(slowFalling ? 1.5f : MaximumFallSpeed));
    }
    // HONEY_EFFECTS: against a honey wall in the air you slide down slowly and take no fall damage
    if (!inFluid && !grounded && movementVelocity.y < 0.0f &&
        honeyBlockBeside(world, feetPosition, Width * 0.5f)) {
        movementVelocity.y = std::max(movementVelocity.y, -1.0f);
        fallDistance = 0.0f;
    }
    { // LADDER: pushing or jumping climbs, sneaking holds, otherwise a slow slide
        Block here = Block::Air;
        if (!inFluid &&
            world.tryGetBlockAtWorld(static_cast<int>(std::floor(feetPosition.x)),
                                     static_cast<int>(std::floor(feetPosition.y)),
                                     static_cast<int>(std::floor(feetPosition.z)), here) &&
            isLadderBlock(here)) {
            fallDistance = 0.0f;
            if (spaceDown || blockedX || blockedZ) {
                movementVelocity.y = 2.35f;
                grounded = false;
            } else if (sneakingFlag) {
                movementVelocity.y = 0.0f;
            } else {
                movementVelocity.y = std::max(movementVelocity.y, -3.0f);
            }
        }
    }
    const float verticalMove = movementVelocity.y * dt;
    if (!grounded && verticalMove < 0.0f) {
        fallDistance += -verticalMove;
    }
    const bool verticalCollision = moveAxis(world, 1, verticalMove);
    if (verticalCollision) {
        const float impactSpeed = -movementVelocity.y;
        if (verticalMove < 0.0f) {
            landingDistance = fallDistance;
            fallDistance = 0.0f;
        }
        if (verticalMove < 0.0f && honeyBlockUnder(world, feetPosition, Width * 0.5f)) {
            landingDistance *= 0.2f; // HONEY_EFFECTS: a soft landing
        }
        if (verticalMove < 0.0f && impactSpeed > 4.0f && !inWaterFlag &&
            slimeBlockUnder(world, feetPosition, Width * 0.5f)) { // SLIME_BLOCK
            movementVelocity.y = impactSpeed * 0.95f;             // the bounce, and no fall damage
            landingDistance = 0.0f;
            grounded = false;
        } else {
            movementVelocity.y = 0.0f;
            grounded = verticalMove < 0.0f;
        }
    } else {
        grounded = false;
    }

    if (!grounded && movementVelocity.y <= 0.0f &&
        collidesAt(world, {feetPosition.x, feetPosition.y - 0.03f, feetPosition.z}, false)) {
        landingDistance = fallDistance;
        if (honeyBlockUnder(world, feetPosition, Width * 0.5f))
            landingDistance *= 0.2f; // HONEY_EFFECTS
        fallDistance = 0.0f;
        grounded = true;
        movementVelocity.y = 0.0f;
    }

    syncCamera(camera);
}

// NOCLIP: flying through walls (toggled with G in Player::update).
void Player::updateFlight(GLFWwindow* window, Camera& camera, float dt) {
    const float yawRadians = camera.yaw * 0.01745329251994329577f;
    const Vec3 forward{std::cos(yawRadians), 0.0f, std::sin(yawRadians)};
    const Vec3 right{-std::sin(yawRadians), 0.0f, std::cos(yawRadians)};

    float inputForward = 0.0f;
    float inputRight = 0.0f;
    float inputUp = 0.0f;
    if (glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS)
        inputForward += 1.0f;
    if (glfwGetKey(window, GLFW_KEY_S) == GLFW_PRESS)
        inputForward -= 1.0f;
    if (glfwGetKey(window, GLFW_KEY_D) == GLFW_PRESS)
        inputRight += 1.0f;
    if (glfwGetKey(window, GLFW_KEY_A) == GLFW_PRESS)
        inputRight -= 1.0f;
    if (glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS)
        inputUp += 1.0f;
    if (glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS)
        inputUp -= 1.0f;

    Vec3 horizontalWish = forward * inputForward + right * inputRight;
    const float wishLength =
        std::sqrt(horizontalWish.x * horizontalWish.x + horizontalWish.z * horizontalWish.z);
    if (wishLength > 1.0f)
        horizontalWish = horizontalWish * (1.0f / wishLength);
    const bool fast = glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS;
    const float speed = FlySpeed * (fast ? FlyFastMultiplier : 1.0f);

    feetPosition.x += horizontalWish.x * speed * dt;
    feetPosition.z += horizontalWish.z * speed * dt;
    feetPosition.y = std::clamp(feetPosition.y + inputUp * speed * dt, 1.0f,
                                static_cast<float>(Chunk::Height) - 3.0f);

    // Nothing the rest of the game derives from movement should react to flying:
    // no fall damage, no hunger from distance, no swimming, footsteps or drowning.
    movementVelocity = {0.0f, 0.0f, 0.0f};
    impulseVelocity = {0.0f, 0.0f, 0.0f};
    fallDistance = 0.0f;
    landingDistance = 0.0f;
    grounded = true; // so mining runs at normal speed
    inWaterFlag = false;
    inLavaFlag = false; // LAVA
    headUnderwaterFlag = false;
    syncCamera(camera);
}

bool Player::waterAt(const World& world, float y) const {
    // SWIMMING
    Block block = Block::Air;
    return world.tryGetBlockAtWorld(static_cast<int>(std::floor(feetPosition.x)),
                                    static_cast<int>(std::floor(y)),
                                    static_cast<int>(std::floor(feetPosition.z)), block) &&
           isWaterBlock(block); // SEAGRASS
}

bool Player::lavaAt(const World& world, float y) const { // LAVA
    Block block = Block::Air;
    return world.tryGetBlockAtWorld(static_cast<int>(std::floor(feetPosition.x)),
                                    static_cast<int>(std::floor(y)),
                                    static_cast<int>(std::floor(feetPosition.z)), block) &&
           isAnyLava(block);
}

void Player::addImpulse(Vec3 impulse) {
    impulseVelocity.x += impulse.x;
    impulseVelocity.z += impulse.z;
    if (impulse.y > 0.0f) {
        movementVelocity.y = std::max(movementVelocity.y, impulse.y);
        grounded = false;
        fallDistance = 0.0f;
    }
}

float Player::takeLandingDistance() {
    const float distance = landingDistance;
    landingDistance = 0.0f;
    return distance;
}

void Player::syncCamera(Camera& camera) const {
    // SIT: seated (on the ground or riding) the eyes are 0.62 blocks lower.
    const float sitTarget = (sitting || riding) ? 0.62f : 0.0f;
    sitDropCurrent += (sitTarget - sitDropCurrent) * 0.25f;
    // SNEAK: the eyes are lower while sneaking (1.62 -> 1.27 like Minecraft).
    sneakDropCurrent += ((sneakingFlag ? SneakEyeDrop : 0.0f) - sneakDropCurrent) * 0.3f;
    camera.position = {feetPosition.x,
                       feetPosition.y + EyeHeight - sitDropCurrent - sneakDropCurrent,
                       feetPosition.z};
}

bool Player::intersectsBlock(int blockX, int blockY, int blockZ) const {
    const float halfWidth = Width * 0.5f;
    return feetPosition.x + halfWidth > static_cast<float>(blockX) + CollisionEpsilon &&
           feetPosition.x - halfWidth < static_cast<float>(blockX + 1) - CollisionEpsilon &&
           feetPosition.y + bodyHeight > static_cast<float>(blockY) + CollisionEpsilon &&
           feetPosition.y < static_cast<float>(blockY + 1) - CollisionEpsilon &&
           feetPosition.z + halfWidth > static_cast<float>(blockZ) + CollisionEpsilon &&
           feetPosition.z - halfWidth < static_cast<float>(blockZ + 1) - CollisionEpsilon;
}

bool Player::collidesAt(const World& world, Vec3 feet, bool blockOnUnloadedHorizontal,
                        bool withPointed) const {
    const float halfWidth = Width * 0.5f;
    const int minX = static_cast<int>(std::floor(feet.x - halfWidth + CollisionEpsilon));
    const int maxX = static_cast<int>(std::floor(feet.x + halfWidth - CollisionEpsilon));
    const int minY = static_cast<int>(std::floor(feet.y + CollisionEpsilon));
    const int maxY = static_cast<int>(std::floor(feet.y + bodyHeight - CollisionEpsilon));
    const int minZ = static_cast<int>(std::floor(feet.z - halfWidth + CollisionEpsilon));
    const int maxZ = static_cast<int>(std::floor(feet.z + halfWidth - CollisionEpsilon));

    for (int x = minX; x <= maxX; ++x) {
        for (int z = minZ; z <= maxZ; ++z) {
            if (blockOnUnloadedHorizontal && !world.isChunkLoadedAt(x, z))
                return true;
            for (int y = minY; y <= maxY; ++y) {
                if (isFullSolid(world, x, y, z))
                    return true; // DOOR_COLLISION
            }
        }
    }
    // DRIPSTONE_COLLISION: the narrow boxes of pointed dripstone
    if (withPointed && (touchesPointedDripstone(world, feet, halfWidth, bodyHeight) ||
                        touchesDoorBoard(world, feet, halfWidth, bodyHeight))) {
        return true;
    }
    return false;
}

bool Player::moveAxis(World& world, int axis, float distance) {
    if (std::abs(distance) < CollisionEpsilon)
        return false;

    const int steps = std::max(1, static_cast<int>(std::ceil(std::abs(distance) / MaximumSubstep)));
    const float step = distance / static_cast<float>(steps);
    // DRIPSTONE_COLLISION: a player who is already inside pointed dripstone can move out of it.
    const float halfWidth = Width * 0.5f;
    const bool insideBox = touchesPointedDripstone(world, feetPosition, halfWidth, bodyHeight) ||
                           touchesDoorBoard(world, feetPosition, halfWidth, bodyHeight);
    const bool withPointed = !(insideBox && !collidesAt(world, feetPosition, false, false));
    for (int index = 0; index < steps; ++index) {
        Vec3 candidate = feetPosition;
        if (axis == 0)
            candidate.x += step;
        else if (axis == 1)
            candidate.y += step;
        else
            candidate.z += step;

        const bool horizontalAxis = axis != 1;
        if (!collidesAt(world, candidate, horizontalAxis, withPointed)) {
            feetPosition = candidate;
            continue;
        }
        // SHAPED_BLOCKS: a step of up to 9/16 of a block (a slab, a stair) is walked up without
        // jumping, like Minecraft.
        if (axis != 1 && grounded && !flying) {
            bool steppedUp = false;
            for (int lift = 1; lift <= 9 && !steppedUp; ++lift) {
                Vec3 raised = candidate;
                raised.y += static_cast<float>(lift) * 0.0625f;
                if (!collidesAt(world, raised, true, withPointed)) {
                    feetPosition = raised;
                    steppedUp = true;
                }
            }
            if (steppedUp)
                continue;
        }

        if (axis == 1) {
            // DRIPSTONE_COLLISION: pointed dripstone has boxes of its own height.
            feetPosition.y =
                verticalRestingY(world, candidate, step < 0.0f, withPointed, halfWidth, bodyHeight);
        }
        return true;
    }
    return false;
}
