#include "entity/hostile/blaze/NetherBlaze.hpp"
#include "entity/hostile/blaze/NetherBlazeModel.hpp"
#include "entity/hostile/blaze/NetherSpawnerBlaze.hpp"
#include "entity/projectile/fireball/NetherBlazeFireball.hpp"
#include "entity/projectile_fwd.hpp"
#include "entities/NetherEntityPhysics.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <memory>
#include <vector>

using namespace nether;

static int failures = 0;
#define CHECK(cond, msg) do { if (!(cond)) { std::printf("FAIL: %s\n", msg); ++failures; } else { std::printf("ok:   %s\n", msg); } } while (0)

namespace nether {

// The test does not link the flame entity: a stand-in that only exists.
class TestFlame final : public NetherEntity {
public:
    explicit TestFlame(Vec3 feet) : NetherEntity(feet) {}
    EntityType type() const override { return EntityType::Flame; }
    void update(float, Vec3) override {}
};

std::unique_ptr<NetherEntity> makeFlame(Vec3 feet) {
    return std::make_unique<TestFlame>(feet);
}

} // namespace nether

namespace {

using Spawned = std::vector<std::unique_ptr<NetherEntity>>;

EntityContext makeContext(Vec3 player, Spawned& spawned, BlockQuery solid) {
    EntityContext context;
    context.playerPosition = player;
    context.playerEye = {player.x, player.y + Player::EyeHeight, player.z};
    context.solidAt = std::move(solid);
    context.liquidAt = [](int, int, int) { return false; };
    context.spawn = [&spawned](std::unique_ptr<NetherEntity> entity) {
        spawned.push_back(std::move(entity));
    };
    context.damageMobsNear = [](Vec3, float, float, int) { return 0; };
    return context;
}

// What the entity manager does for a frame: think, then physics.
void stepEntity(NetherEntity& entity, const EntityContext& context, float dt) {
    entity.think(dt, context);
    if (context.solidAt && entity.usesPhysics()) {
        NetherEntityPhysics::step(entity, dt, context.solidAt);
    }
}

int count(const Spawned& spawned, EntityType type) {
    int total = 0;
    for (const auto& entity : spawned) total += entity->type() == type;
    return total;
}

bool finite(Vec3 v) { return std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z); }

const auto openAir = [](int, int, int) { return false; };

// Sizes of the bursts of fireballs: frames of each fireball, grouped by gaps of more than 1 s.
std::vector<int> burstSizes(const std::vector<int>& frames) {
    std::vector<int> sizes;
    int last = -1000;
    for (const int frame : frames) {
        if (frame - last > 20) sizes.push_back(0);
        ++sizes.back();
        last = frame;
    }
    return sizes;
}

}

int main() {
    // --- a Blaze that sees the player circles and shoots bursts of fireballs ----------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f}, spawned, openAir);
        float lowest = 1000.0f;
        float highest = -1000.0f;
        float closest = 1000.0f;
        float farthest = 0.0f;
        std::vector<int> shotFrames;
        for (int i = 0; i < 400; ++i) {   // 20 seconds
            stepEntity(blaze, context, 0.05f);
            lowest = std::min(lowest, blaze.position().y);
            highest = std::max(highest, blaze.position().y);
            if (i > 100) {   // after it has settled onto its circle
                const float dx = blaze.position().x - 10.0f;
                const float dz = blaze.position().z;
                const float flat = std::sqrt(dx * dx + dz * dz);
                closest = std::min(closest, flat);
                farthest = std::max(farthest, flat);
            }
            while (shotFrames.size() < static_cast<std::size_t>(count(spawned, EntityType::BlazeFireball))) {
                shotFrames.push_back(i);
            }
        }
        const int shots = count(spawned, EntityType::BlazeFireball);
        std::printf("fireballs in 20 s: %d, distance to the player %.1f .. %.1f\n", shots, closest, farthest);
        CHECK(blaze.isAlive() && finite(blaze.position()), "the blaze stays alive and its position stays finite");
        CHECK(shots >= 3, "it shoots at a player it can see");
        CHECK(shots <= 24, "it does not spam fireballs: bursts with pauses in between");
        CHECK(!blaze.takeSounds().empty(), "it makes noises (breathing, shooting)");
        CHECK(lowest >= 36.0f - 0.5f && highest <= 110.0f + 0.5f, "it stays inside its flying band");
        CHECK(closest > 3.0f && farthest < 14.0f, "it circles the player at a sensible distance");
        const std::vector<int> sizes = burstSizes(shotFrames);
        bool allThree = sizes.size() >= 2;
        for (std::size_t i = 0; i + 1 < sizes.size(); ++i) allThree = allThree && sizes[i] == 3;
        CHECK(allThree, "a healthy blaze shoots bursts of 3");
        bool speedsOk = true;
        for (const auto& entity : spawned) {
            if (entity->type() != EntityType::BlazeFireball) continue;
            const Vec3 v = entity->velocity();
            const float speed = std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
            if (speed < 10.0f || speed > 12.0f) speedsOk = false;
        }
        CHECK(speedsOk, "its fireballs fly at about 11 blocks per second");
    }

    // --- it heats up before the first shot ---------------------------------------------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f}, spawned, openAir);
        float hottest = 0.0f;
        bool shootingBeforeFirstShot = false;
        for (int i = 0; i < 400 && count(spawned, EntityType::BlazeFireball) == 0; ++i) {
            stepEntity(blaze, context, 0.05f);
            hottest = std::max(hottest, blaze.charge());
            shootingBeforeFirstShot = shootingBeforeFirstShot || blaze.shooting();
        }
        CHECK(count(spawned, EntityType::BlazeFireball) > 0, "it did shoot");
        CHECK(shootingBeforeFirstShot && hottest > 0.5f, "it glows hot during the wind-up before the first fireball");
        for (int i = 0; i < 200; ++i) {
            // out of its range: it cools down again
            const EntityContext far = makeContext(Vec3{500.0f, 60.0f, 500.0f}, spawned, openAir);
            stepEntity(blaze, far, 0.05f);
        }
        CHECK(blaze.charge() < 0.05f && !blaze.shooting(), "and cools down when it loses the player");
    }

    // --- a hit spoils the burst ----------------------------------------------------------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f}, spawned, openAir);
        for (int i = 0; i < 400 && !blaze.shooting(); ++i) stepEntity(blaze, context, 0.05f);
        CHECK(blaze.shooting(), "it starts to shoot");
        CHECK(blaze.hurt(1.0f, Vec3{0.0f, 0.0f, 0.0f}) && !blaze.shooting(), "a hit cancels the burst");
        const int before = count(spawned, EntityType::BlazeFireball);
        for (int i = 0; i < 20; ++i) stepEntity(blaze, context, 0.05f);   // 1 second
        CHECK(count(spawned, EntityType::BlazeFireball) == before, "and it does not shoot while it backs off");
    }

    // --- enraged below half health: bursts of 5 -------------------------------------------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f}, spawned, openAir);
        CHECK(!blaze.enraged(), "a healthy blaze is not enraged");
        for (int hit = 0; hit < 3; ++hit) {
            blaze.hurt(4.0f, Vec3{});
            for (int i = 0; i < 10; ++i) stepEntity(blaze, context, 0.05f);   // the hurt pause ends
        }
        CHECK(blaze.enraged() && !blaze.dying(), "at 8 of 20 health it is enraged");
        const std::size_t first = spawned.size();
        std::vector<int> shotFrames;
        for (int i = 0; i < 500; ++i) {   // 25 seconds
            stepEntity(blaze, context, 0.05f);
            while (shotFrames.size() + first < spawned.size()) shotFrames.push_back(i);
        }
        const std::vector<int> sizes = burstSizes(shotFrames);
        bool allFive = sizes.size() >= 2;
        for (std::size_t i = 0; i + 1 < sizes.size(); ++i) allFive = allFive && sizes[i] == 5;
        CHECK(allFive, "an enraged blaze shoots bursts of 5");
    }

    // --- it aims ahead of a moving player ---------------------------------------------------------
    {
        const Vec3 from{0.0f, 61.0f, 0.0f};
        const Vec3 eye{10.0f, 61.55f, 0.0f};
        const Vec3 still = NetherBlaze::aimPoint(from, eye, Vec3{0.0f, 0.0f, 0.0f}, 11.0f);
        CHECK(still.x == eye.x && still.y == eye.y && still.z == eye.z, "it aims straight at a player who stands still");
        const Vec3 running = NetherBlaze::aimPoint(from, eye, Vec3{0.0f, 0.0f, 5.0f}, 11.0f);
        std::printf("aim point for a player running at 5 blocks per second across its line of fire: z = %.2f\n", running.z);
        CHECK(running.z > 2.0f && running.z < 4.0f && running.x == eye.x, "it aims ahead of a player running across its line of fire");
        const Vec3 far = NetherBlaze::aimPoint(from, Vec3{100.0f, 61.55f, 0.0f}, Vec3{0.0f, 0.0f, 5.0f}, 11.0f);
        CHECK(far.z <= 5.0f * 0.64f + 0.001f, "the lead never grows beyond 0.64 s of the player's movement");
        const Vec3 jumping = NetherBlaze::aimPoint(from, eye, Vec3{0.0f, 8.0f, 0.0f}, 11.0f);
        CHECK(jumping.y - eye.y < 8.0f * 0.8f * 0.5f + 0.001f && jumping.y > eye.y, "it leads only half as much up and down");
    }

    // --- it keeps up with a player who runs away ----------------------------------------------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        float distance = 0.0f;
        for (int i = 0; i < 360; ++i) {   // the player runs along +z at 5 blocks per second
            const Vec3 player{10.0f, 60.0f, -22.0f + 0.25f * static_cast<float>(i)};
            const EntityContext context = makeContext(player, spawned, openAir);
            stepEntity(blaze, context, 0.05f);
            const float dx = blaze.position().x - player.x;
            const float dz = blaze.position().z - player.z;
            distance = std::sqrt(dx * dx + dz * dz);
        }
        std::printf("distance to a player who has run 90 blocks: %.1f\n", distance);
        CHECK(distance < 16.0f, "it keeps up with a player who runs away (it hurries when it falls behind)");
        CHECK(count(spawned, EntityType::BlazeFireball) >= 3, "and shoots at them while they run");
    }

    // --- a wall between them: no line of sight, no shooting -----------------------------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{12.0f, 60.0f, 0.0f}, spawned,
                                                  [](int x, int, int) { return x == 6; });
        for (int i = 0; i < 400; ++i) stepEntity(blaze, context, 0.05f);
        CHECK(count(spawned, EntityType::BlazeFireball) == 0, "behind a wall it does not shoot");
        CHECK(blaze.position().x < 6.0f, "and it cannot fly through the wall");
    }

    // --- hurt and death -------------------------------------------------------------------------
    {
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        CHECK(blaze.hurt(4.0f, Vec3{1.0f, 0.0f, 0.0f}), "a hit lands");
        CHECK(!blaze.hurt(4.0f, Vec3{}), "but not twice in the same instant");
        Spawned spawned;
        const EntityContext context = makeContext(Vec3{30.0f, 60.0f, 0.0f}, spawned, openAir);
        for (int hit = 0; hit < 4; ++hit) {
            for (int i = 0; i < 10; ++i) stepEntity(blaze, context, 0.05f);   // the hurt pause ends
            blaze.hurt(4.0f, Vec3{});
        }
        CHECK(blaze.dying() && blaze.isAlive(), "five hits of 4 start its death (20 health)");
        const std::vector<MobSound> sounds = blaze.takeSounds();
        bool hurtSound = false;
        bool deathSound = false;
        for (const MobSound sound : sounds) {
            hurtSound = hurtSound || sound == MobSound::Hurt;
            deathSound = deathSound || sound == MobSound::Death;
        }
        CHECK(hurtSound && deathSound, "it cries out when hurt and when it dies");
        for (int i = 0; i < 40; ++i) stepEntity(blaze, context, 0.05f);
        CHECK(!blaze.isAlive(), "and it is gone after a moment");
    }

    // --- the small fireball -----------------------------------------------------------------------
    {
        // Ground below y = 60, a wall from x = 5 on: the ball burns the ground in front of it.
        Spawned spawned;
        const EntityContext context = makeContext(Vec3{50.0f, 60.0f, 50.0f}, spawned,
                                                  [](int x, int y, int) { return x >= 5 || y < 60; });
        NetherBlazeFireball ball(Vec3{0.0f, 60.0f, 0.5f}, Vec3{11.0f, 0.0f, 0.0f});
        for (int i = 0; i < 40 && ball.isAlive(); ++i) ball.think(0.05f, context);
        CHECK(!ball.isAlive(), "a fireball that hits a wall is gone");
        CHECK(count(spawned, EntityType::Flame) == 1, "and it sets the ground on fire");
        if (!spawned.empty()) {
            const Vec3 at = spawned[0]->position();
            CHECK(at.x > 3.0f && at.x < 5.0f && at.y >= 59.5f && at.y <= 60.5f, "the flame burns right in front of the wall");
        }
    }
    {
        Spawned spawned;
        float damage = 0.0f;
        EntityContext context = makeContext(Vec3{5.0f, 60.0f, 0.0f}, spawned,
                                            [](int, int y, int) { return y < 60; });
        context.damagePlayer = [&damage](float amount, Vec3) { damage += amount; };
        NetherBlazeFireball ball(Vec3{0.0f, 60.6f, 0.0f}, Vec3{11.0f, 0.0f, 0.0f});
        for (int i = 0; i < 40 && ball.isAlive(); ++i) ball.think(0.05f, context);
        CHECK(!ball.isAlive() && damage == NetherBlazeFireball::Damage, "a fireball that hits the player hurts them once");
        CHECK(count(spawned, EntityType::Flame) == 0, "and does not start a fire");
    }
    {
        NetherBlazeFireball ball(Vec3{0.0f, 60.0f, 0.0f}, Vec3{11.0f, 0.0f, 0.0f});
        CHECK(ball.hurt(1.0f, Vec3{-1.0f, 0.0f, 0.0f}) && ball.reflected(), "a hit sends the fireball back");
        const Vec3 v = ball.velocity();
        CHECK(std::fabs(v.x + NetherBlazeFireball::ReflectedSpeed) < 0.01f, "faster than it came");
        CHECK(!ball.hurt(1.0f, Vec3{}), "a blow with no direction does nothing");
    }

    // --- the model ---------------------------------------------------------------------------------
    {
        BlazePose pose;
        pose.position = Vec3{3.0f, 60.0f, 4.0f};
        pose.heading = 1.0f;
        pose.time = 2.5f;
        pose.spin = 2.5f;
        const std::vector<MobVertex> vertices = NetherBlazeModel::buildVertices(pose);
        CHECK(vertices.size() == 13u * 36u, "a head and twelve rods: 13 boxes of 36 vertices");
        bool ok = true;
        for (const MobVertex& v : vertices) {
            ok = ok && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z)
                && v.u >= 0.0f && v.u <= 1.0f && v.v >= 0.0f && v.v <= 1.0f;
        }
        CHECK(ok, "every vertex is finite and its texture coordinates lie inside the skin");
        float top = -1000.0f;
        float bottom = 1000.0f;
        for (const MobVertex& v : vertices) {
            top = std::max(top, v.y);
            bottom = std::min(bottom, v.y);
        }
        CHECK(bottom > 60.0f && top < 60.0f + NetherBlaze::Height + 0.1f, "the whole model stands inside its 1.8 block body");
        bool sameColour = true;
        for (const MobVertex& v : vertices) {
            sameColour = sameColour && v.r == vertices[0].r && v.g == vertices[0].g && v.b == vertices[0].b;
        }
        CHECK(sameColour, "it glows: every face has the same brightness (no shading)");
        BlazePose dead = pose;
        dead.dying = 1.0f;
        CHECK(NetherBlazeModel::buildVertices(dead)[0].r < vertices[0].r, "a dying blaze is dimmer");
        BlazePose hot = pose;
        hot.charge = 1.0f;
        const MobVertex hotVertex = NetherBlazeModel::buildVertices(hot)[0];
        CHECK(hotVertex.g < vertices[0].g && hotVertex.b < hotVertex.g, "a hot blaze is red-orange");
        CHECK(vertices[0].r <= 1.0f && hotVertex.r <= 1.0f, "colours stay at or below 1 (the shader treats more as a plant marker)");
        BlazePose faster = pose;
        faster.spin = 3.0f;
        const std::vector<MobVertex> moved = NetherBlazeModel::buildVertices(faster);
        bool rodsMoved = false;
        for (std::size_t i = 36; i < vertices.size(); ++i) {
            rodsMoved = rodsMoved || std::fabs(moved[i].x - vertices[i].x) > 0.001f;
        }
        CHECK(rodsMoved && moved[0].x == vertices[0].x, "the spin moves the rods and not the head");
    }

    // --- the little blaze in a cage ----------------------------------------------------------------
    {
        const float cellX = 5.0f;
        const float cellY = 10.0f;
        const float cellZ = 7.0f;
        NetherSpawnerBlaze cage(Vec3{cellX + 0.5f, cellY + NetherSpawnerBlaze::FeetAboveCell, cellZ + 0.5f});
        CHECK(cage.type() == EntityType::SpawnerBlaze, "the cage blaze has its own entity type");
        CHECK(!cage.canBeHit() && !cage.usesPhysics() && !cage.affectedByGravity(),
              "it cannot be hit and does not move: a click goes to the spawner block");
        cage.update(1.7f, Vec3{});
        const std::vector<MobVertex> vertices = NetherBlazeModel::buildVertices(cage.pose());
        bool inside = true;
        for (const MobVertex& v : vertices) {
            inside = inside && v.x > cellX && v.x < cellX + 1.0f && v.z > cellZ && v.z < cellZ + 1.0f
                && v.y > cellY && v.y < cellY + 1.0f;
        }
        CHECK(inside, "the little blaze fits inside the cage, which is one block");
        const std::vector<MobVertex> later = [&] { cage.update(0.3f, Vec3{}); return NetherBlazeModel::buildVertices(cage.pose()); }();
        CHECK(later[40].x != vertices[40].x || later[40].z != vertices[40].z, "and it spins");
        Spawned spawned;
        const EntityContext near = makeContext(Vec3{cellX, cellY, cellZ}, spawned, openAir);
        cage.think(0.05f, near);
        CHECK(cage.isAlive(), "it stays while the player is near");
        const EntityContext far = makeContext(Vec3{cellX + 100.0f, cellY, cellZ}, spawned, openAir);
        cage.think(0.05f, far);
        CHECK(!cage.isAlive(), "and it goes away when the player is far (safety net)");
    }

    std::printf("\n%s (%d failure%s)\n", failures ? "FAILED" : "ALL PASSED", failures, failures == 1 ? "" : "s");
    return failures ? 1 : 0;
}
