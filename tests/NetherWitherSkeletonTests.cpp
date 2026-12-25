#include "entity/hostile/witherskeleton/NetherWitherSkeleton.hpp"
#include "entity/hostile/witherskeleton/NetherWitherSkeletonModel.hpp"
#include "entities/NetherEntityPhysics.hpp"
#include "entities/NetherPose.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>

using namespace nether;

static int failures = 0;
#define CHECK(cond, msg) do { if (!(cond)) { std::printf("FAIL: %s\n", msg); ++failures; } else { std::printf("ok:   %s\n", msg); } } while (0)

namespace {

struct Hits {
    int count{0};
    float lastAmount{0.0f};
    Vec3 lastDirection{};
};

EntityContext makeContext(Vec3 player, BlockQuery solid, Hits* hits) {
    EntityContext context;
    context.playerPosition = player;
    context.playerEye = {player.x, player.y + Player::EyeHeight, player.z};
    context.solidAt = std::move(solid);
    context.liquidAt = [](int, int, int) { return false; };
    if (hits != nullptr) {
        context.damagePlayer = [hits](float amount, Vec3 direction) {
            ++hits->count;
            hits->lastAmount = amount;
            hits->lastDirection = direction;
        };
    }
    return context;
}

void stepEntity(NetherEntity& entity, const EntityContext& context, float dt) {
    entity.think(dt, context);
    if (context.solidAt && entity.usesPhysics()) {
        NetherEntityPhysics::step(entity, dt, context.solidAt);
    }
}

// Flat ground: everything below y = 60 is solid.
const auto flatGround = [](int, int y, int) { return y < 60; };

// The skeleton without its sword: the first 6 boxes of 36 vertices.
std::vector<MobVertex> bodyOnly(std::vector<MobVertex> vertices) {
    vertices.resize(6 * 36);
    return vertices;
}

Vec3 average(const std::vector<MobVertex>& vertices, std::size_t from, std::size_t to) {
    Vec3 sum{};
    for (std::size_t i = from; i < to; ++i) {
        sum.x += vertices[i].x;
        sum.y += vertices[i].y;
        sum.z += vertices[i].z;
    }
    const float n = static_cast<float>(to - from);
    return Vec3{sum.x / n, sum.y / n, sum.z / n};
}

// The middle of the head's front face: the box is written face by face (east, west, down, up,
// north, south), 6 vertices each, and the front is "north".
Vec3 headFront(const std::vector<MobVertex>& vertices) {
    return average(vertices, 24, 30);
}

}

int main() {
    // --- it hunts the player along flat ground and hits them -------------------------------------
    {
        NetherWitherSkeleton skeleton(Vec3{0.0f, 60.0f, 0.0f});
        Hits hits;
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f}, flatGround, &hits);
        int steps = 0;
        for (int i = 0; i < 400; ++i) {   // 20 seconds
            stepEntity(skeleton, context, 0.05f);
            for (const MobSound sound : skeleton.takeSounds()) steps += sound == MobSound::Step;
        }
        std::printf("hits in 20 s: %d, now at x = %.1f, steps heard: %d\n", hits.count, skeleton.position().x, steps);
        CHECK(skeleton.isAlive() && skeleton.hunting(), "it hunts a player it can see");
        CHECK(skeleton.position().x > 8.0f && skeleton.position().x < 10.0f, "it walks up to the player and stops next to them");
        CHECK(hits.count >= 8 && hits.count <= 17, "it hits about every 1.2 seconds");
        CHECK(hits.lastAmount == NetherWitherSkeleton::AttackDamage && hits.lastDirection.x > 0.7f,
              "each blow does 8 damage and pushes the player away from it");
        CHECK(steps >= 4, "its footsteps are heard while it walks");
    }

    // --- a wall between them: it cannot get to the player --------------------------------------
    {
        NetherWitherSkeleton skeleton(Vec3{0.0f, 60.0f, 0.0f});
        Hits hits;
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f},
                                                  [](int x, int y, int) { return y < 60 || x == 5; }, &hits);
        for (int i = 0; i < 400; ++i) stepEntity(skeleton, context, 0.05f);
        CHECK(hits.count == 0 && skeleton.position().x < 5.0f, "behind a wall it cannot reach or hit the player");
    }

    // --- it never walks off a ledge while wandering ------------------------------------------------
    {
        bool stayed = true;
        for (int run = 0; run < 4; ++run) {
            NetherWitherSkeleton skeleton(Vec3{3.5f, 60.0f, 0.5f + static_cast<float>(run)});
            const EntityContext context = makeContext(Vec3{500.0f, 60.0f, 500.0f},
                                                      [](int x, int y, int) { return y < 60 && x < 5; }, nullptr);
            for (int i = 0; i < 800; ++i) {   // 40 seconds
                stepEntity(skeleton, context, 0.05f);
                if (skeleton.position().y < 59.9f) stayed = false;
            }
        }
        CHECK(stayed, "wandering, it turns back at the edge of the platform instead of falling");
    }

    // --- it jumps up one block while hunting --------------------------------------------------------
    {
        NetherWitherSkeleton skeleton(Vec3{0.0f, 60.0f, 0.0f});
        Hits hits;
        const EntityContext context = makeContext(Vec3{10.0f, 61.0f, 0.0f},
                                                  [](int x, int y, int) { return y < 60 || (x >= 4 && y < 61); }, &hits);
        for (int i = 0; i < 300; ++i) stepEntity(skeleton, context, 0.05f);
        CHECK(skeleton.position().y > 60.5f && hits.count >= 1, "it climbs a one block step to get to the player");
    }

    // --- hurt, knockback and death ------------------------------------------------------------------
    {
        NetherWitherSkeleton skeleton(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{30.0f, 60.0f, 0.0f}, flatGround, nullptr);
        for (int i = 0; i < 10; ++i) stepEntity(skeleton, context, 0.05f);   // lands on the ground
        CHECK(skeleton.hurt(8.0f, Vec3{4.0f, 0.0f, 0.0f}), "a hit lands");
        CHECK(!skeleton.hurt(8.0f, Vec3{}), "but not twice in the same instant");
        CHECK(skeleton.velocity().x == 4.0f, "and pushes it away");
        for (int hit = 0; hit < 2; ++hit) {
            for (int i = 0; i < 12; ++i) stepEntity(skeleton, context, 0.05f);
            skeleton.hurt(8.0f, Vec3{});
        }
        CHECK(skeleton.dying() && skeleton.isAlive(), "three hits of 8 start its death (20 health)");
        bool hurtSound = false;
        bool deathSound = false;
        for (const MobSound sound : skeleton.takeSounds()) {
            hurtSound = hurtSound || sound == MobSound::Hurt;
            deathSound = deathSound || sound == MobSound::Death;
        }
        CHECK(hurtSound && deathSound, "it cries out when hurt and when it dies");
        for (int i = 0; i < 30; ++i) stepEntity(skeleton, context, 0.05f);
        CHECK(!skeleton.isAlive(), "and it is gone after a moment");
    }

    // --- the model ------------------------------------------------------------------------------------
    {
        WitherSkeletonPose pose;
        pose.position = Vec3{3.0f, 60.0f, 4.0f};
        pose.heading = 0.7f;
        const std::vector<MobVertex> vertices = bodyOnly(NetherWitherSkeletonModel::buildVertices(pose));
        CHECK(vertices.size() == 6u * 36u, "head, body, two arms and two legs: 6 boxes of 36 vertices");
        bool ok = true;
        float top = -1000.0f;
        float bottom = 1000.0f;
        float widest = 0.0f;
        for (const MobVertex& v : vertices) {
            ok = ok && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z)
                && v.u >= 0.0f && v.u <= 1.0f && v.v >= 0.0f && v.v <= 1.0f;
            top = std::max(top, v.y);
            bottom = std::min(bottom, v.y);
            widest = std::max(widest, std::max(std::fabs(v.x - 3.0f), std::fabs(v.z - 4.0f)));
        }
        CHECK(ok, "every vertex is finite and its texture coordinates lie inside the skin");
        std::printf("model: feet %.3f, top %.3f (height %.3f), widest %.3f\n", bottom - 60.0f, top - 60.0f, top - bottom, widest);
        CHECK(std::fabs(bottom - 60.0f) < 0.02f && std::fabs(top - 60.0f - NetherWitherSkeleton::Height) < 0.02f,
              "it stands on its feet and is 2.4 blocks tall");
        CHECK(widest < NetherWitherSkeleton::Width * 0.5f + 0.2f, "and fits inside its body box (arms at its sides)");

        // The head turns: its face looks along heading + headYaw.
        const Vec3 neutralFront = headFront(vertices);
        const Vec3 headCentre = average(vertices, 0, 36);
        const float neutralAngle = std::atan2(neutralFront.z - headCentre.z, neutralFront.x - headCentre.x);
        CHECK(std::fabs(wrapAngle(neutralAngle - pose.heading)) < 0.05f, "the face looks along the heading");
        WitherSkeletonPose turned = pose;
        turned.headYaw = 0.6f;
        const std::vector<MobVertex> turnedVertices = bodyOnly(NetherWitherSkeletonModel::buildVertices(turned));
        const Vec3 turnedFront = headFront(turnedVertices);
        const Vec3 turnedCentre = average(turnedVertices, 0, 36);
        const float turnedAngle = std::atan2(turnedFront.z - turnedCentre.z, turnedFront.x - turnedCentre.x);
        CHECK(std::fabs(wrapAngle(turnedAngle - (pose.heading + 0.6f))) < 0.05f,
              "headYaw turns the face towards the larger heading, as the AI expects");
        WitherSkeletonPose down = pose;
        down.headPitch = 0.5f;
        const std::vector<MobVertex> downVertices = bodyOnly(NetherWitherSkeletonModel::buildVertices(down));
        CHECK(headFront(downVertices).y < average(downVertices, 0, 36).y - 0.01f, "a positive headPitch looks down");

        // The arms swing against the legs and rise while it hunts.
        WitherSkeletonPose striding = pose;
        striding.walkAmount = 1.0f;
        striding.walkPhase = 0.0f;
        const std::vector<MobVertex> a = bodyOnly(NetherWitherSkeletonModel::buildVertices(striding));
        striding.walkPhase = 3.14159f;
        const std::vector<MobVertex> b = bodyOnly(NetherWitherSkeletonModel::buildVertices(striding));
        const float legShift = std::fabs(average(a, 144, 180).x - average(b, 144, 180).x)
            + std::fabs(average(a, 144, 180).z - average(b, 144, 180).z);
        CHECK(legShift > 0.2f, "its legs swing as it walks");
        WitherSkeletonPose raised = pose;
        raised.aggression = 1.0f;
        const std::vector<MobVertex> r = bodyOnly(NetherWitherSkeletonModel::buildVertices(raised));
        const float fx = std::cos(pose.heading);
        const float fz = std::sin(pose.heading);
        const Vec3 arm = average(r, 72, 108);
        const Vec3 armRest = average(vertices, 72, 108);
        const float forwardRaised = (arm.x - 3.0f) * fx + (arm.z - 4.0f) * fz;
        const float forwardRest = (armRest.x - 3.0f) * fx + (armRest.z - 4.0f) * fz;
        CHECK(forwardRaised > forwardRest + 0.25f, "a hunting skeleton holds its arms out in front of it");
        WitherSkeletonPose dead = pose;
        dead.fall = 1.0f;
        const std::vector<MobVertex> fallen = bodyOnly(NetherWitherSkeletonModel::buildVertices(dead));
        float fallenTop = -1000.0f;
        float fallenBottom = 1000.0f;
        for (const MobVertex& v : fallen) {
            fallenTop = std::max(fallenTop, v.y);
            fallenBottom = std::min(fallenBottom, v.y);
        }
        CHECK(fallenTop - 60.0f < 1.1f && fallenBottom > 59.97f && fallenBottom < 60.05f, "a dead one lies on the ground, not sunk into it");
        CHECK(fallen[0].r < vertices[0].r, "and is dimmer");
    }


    // --- the stone sword ---------------------------------------------------------------------------
    {
        WitherSkeletonPose pose;
        pose.position = Vec3{3.0f, 60.0f, 4.0f};
        pose.heading = 0.7f;
        const std::vector<MobVertex> all = NetherWitherSkeletonModel::buildVertices(pose);
        CHECK(all.size() == 7u * 36u, "the skeleton and its sword: 7 boxes' worth of vertices");
        bool uvOk = true;
        bool finiteOk = true;
        float highest = -1000.0f;
        float lowest = 1000.0f;
        float farthest = 0.0f;
        for (std::size_t i = 216; i < all.size(); ++i) {
            const MobVertex& v = all[i];
            uvOk = uvOk && v.u >= 0.0f && v.u <= 16.0f / 64.0f + 0.0001f
                && v.v >= 34.0f / 52.0f - 0.0001f && v.v <= 50.0f / 52.0f + 0.0001f;
            finiteOk = finiteOk && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z);
            highest = std::max(highest, v.y - 60.0f);
            lowest = std::min(lowest, v.y - 60.0f);
            farthest = std::max(farthest, std::hypot(v.x - 3.0f, v.z - 4.0f));
        }
        CHECK(finiteOk && uvOk, "the sword uses only the sprite area of the sheet (the rows below the skin)");
        for (std::size_t i = 0; i < 216; ++i) uvOk = uvOk && all[i].v <= 32.0f / 52.0f + 0.0001f;
        CHECK(uvOk, "and the body only the skin area, so they never share pixels");
        std::printf("sword at rest: height %.2f .. %.2f above the feet, up to %.2f blocks from its middle\n", lowest, highest, farthest);
        CHECK(lowest > 0.5f && highest < NetherWitherSkeleton::Height, "a skeleton at rest holds it at its side, clear of the ground");
        CHECK(farthest < 1.6f, "it is no longer than a sword");

        // It moves with the arm: raised arms and a chop move the whole sword.
        WitherSkeletonPose raised = pose;
        raised.aggression = 1.0f;
        const std::vector<MobVertex> up = NetherWitherSkeletonModel::buildVertices(raised);
        const Vec3 swordRest = average(all, 216, all.size());
        const Vec3 swordRaised = average(up, 216, up.size());
        const float fx = std::cos(pose.heading);
        const float fz = std::sin(pose.heading);
        CHECK((swordRaised.x - swordRest.x) * fx + (swordRaised.z - swordRest.z) * fz > 0.25f,
              "when it hunts, the sword is held out in front with the arm");
        WitherSkeletonPose chop = pose;
        chop.attackProgress = 0.9f;
        const std::vector<MobVertex> swing = NetherWitherSkeletonModel::buildVertices(chop);
        chop.attackProgress = 0.2f;
        const std::vector<MobVertex> swung = NetherWitherSkeletonModel::buildVertices(chop);
        CHECK(std::fabs(average(swing, 216, swing.size()).y - average(swung, 216, swung.size()).y) > 0.3f,
              "and it moves up and down through a chop");
        WitherSkeletonPose dead = pose;
        dead.fall = 1.0f;
        const std::vector<MobVertex> fallen = NetherWitherSkeletonModel::buildVertices(dead);
        float fallenLow = 1000.0f;
        for (std::size_t i = 216; i < fallen.size(); ++i) fallenLow = std::min(fallenLow, fallen[i].y - 60.0f);
        CHECK(fallenLow > -0.35f, "when it dies it falls with the sword, which does not sink far into the ground");
        // The blade tip is the point of the sprite's top right corner (u 16/64, v 34/52).
        const MobVertex* tip = nullptr;
        for (std::size_t i = 216; i < all.size() && tip == nullptr; ++i) {
            if (std::fabs(all[i].u - 16.0f / 64.0f) < 0.0001f && std::fabs(all[i].v - 34.0f / 52.0f) < 0.0001f) tip = &all[i];
        }
        const MobVertex* hilt = nullptr;
        for (std::size_t i = 216; i < all.size() && hilt == nullptr; ++i) {
            if (std::fabs(all[i].u) < 0.0001f && std::fabs(all[i].v - 50.0f / 52.0f) < 0.0001f) hilt = &all[i];
        }
        CHECK(tip != nullptr && hilt != nullptr && tip->y > hilt->y + 0.2f, "the blade points up from the hilt");
        CHECK(tip != nullptr && hilt != nullptr
              && ((tip->x - hilt->x) * fx + (tip->z - hilt->z) * fz) > 0.2f, "and forward");
    }

    std::printf("\n%s (%d failure%s)\n", failures ? "FAILED" : "ALL PASSED", failures, failures == 1 ? "" : "s");
    return failures ? 1 : 0;
}
