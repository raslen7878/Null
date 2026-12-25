#include "EnderDragon.hpp"
#include "DragonBreath.hpp"
#include "DragonDeathRays.hpp"
#include "EnderDragonModel.hpp"
#include "EntityManager.hpp"

#include <algorithm>
#include <cmath>
#include <iostream>
#include <set>

namespace {

int failures = 0;

void check(bool condition, const char* message) {
    if (!condition) {
        std::cerr << "FAILED: " << message << '\n';
        ++failures;
    }
}

bool finite(end_dim::Vec3 v) {
    return std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z);
}

end_dim::EntityContext context(bool crystals) {
    end_dim::EntityContext c;
    c.playerPosition = {14.0f, 66.0f, 0.0f};
    c.perchPoint = {0.0f, 68.6f, 0.0f};
    c.islandCentre = {0.0f, 0.0f, 0.0f};
    if (crystals) {
        for (int i = 0; i < 10; ++i) {
            const float a = static_cast<float>(i) * 0.6283f;
            c.crystalPositions.push_back({42.0f * std::cos(a), 90.0f, 42.0f * std::sin(a)});
        }
    }
    return c;
}

}

int main() {
    using end_dim::DragonPhase;

    // 1. With crystals alive the dragon keeps circling and sometimes charges.
    {
        end_dim::EnderDragon dragon({50.0f, 95.0f, 0.0f}, 5);
        const auto ctx = context(true);
        std::set<DragonPhase> seen;
        bool sane = true;
        float lowest = 1000.0f;
        for (int i = 0; i < 4500; ++i) {   // 90 seconds
            dragon.update(0.02f, ctx);
            seen.insert(dragon.phase());
            sane = sane && finite(dragon.position());
            lowest = std::min(lowest, dragon.position().y);
        }
        check(sane, "dragon position stays finite");
        check(seen.count(DragonPhase::Circling) == 1, "dragon circles");
        check(seen.count(DragonPhase::Charging) + seen.count(DragonPhase::Strafing) >= 1,
              "dragon attacks the player");
        check(seen.count(DragonPhase::Landing) == 0, "dragon does not land while crystals live");
        check(lowest > 40.0f, "dragon never dives into the island");
    }

    // 2. With no crystals it lands on the podium, sits, and takes off again.
    {
        end_dim::EnderDragon dragon({50.0f, 95.0f, 0.0f}, 9);
        const auto ctx = context(false);
        std::set<DragonPhase> seen;
        float perchedClosest = 1000.0f;
        for (int i = 0; i < 9000; ++i) {   // 180 seconds
            dragon.update(0.02f, ctx);
            seen.insert(dragon.phase());
            if (dragon.phase() == DragonPhase::Perched) {
                const auto p = dragon.position();
                perchedClosest = std::min(perchedClosest, std::sqrt(p.x * p.x + p.z * p.z));
            }
        }
        check(seen.count(DragonPhase::Landing) == 1, "dragon lands without crystals");
        check(seen.count(DragonPhase::Perched) == 1, "dragon perches on the podium");
        check(perchedClosest < 4.0f, "perched dragon is over the podium");
        check(seen.count(DragonPhase::TakingOff) == 1, "dragon takes off again");
    }

    // 3. Damage: invulnerability frames, perched and head bonuses.
    {
        end_dim::EnderDragon dragon({50.0f, 95.0f, 0.0f}, 1);
        check(dragon.damage(3.0f, false), "first hit lands");
        check(dragon.health() == 197.0f, "hit takes health");
        check(!dragon.damage(3.0f, false), "invulnerable right after a hit");
        for (int i = 0; i < 13; ++i) dragon.update(0.05f, context(false));
        const float before = dragon.health();
        check(dragon.damage(10.0f, true), "can be hit again after the pause");
        check(dragon.health() == before - 15.0f, "a headshot does 1.5x damage");
    }

    // 4. Healing from a crystal, and the penalty when that crystal blows up.
    {
        end_dim::EnderDragon dragon({30.0f, 95.0f, 0.0f}, 2);
        dragon.damage(30.0f, false);
        const float hurt = dragon.health();
        for (int i = 0; i < 150; ++i) dragon.update(0.02f, context(true));   // 3 seconds
        check(dragon.health() >= hurt + 5.0f, "a crystal heals the dragon");
        check(dragon.healingCrystal() >= 0, "it knows which crystal heals it");
        const float before = dragon.health();
        dragon.crystalBlast();
        check(dragon.health() == before - 10.0f, "losing the healing crystal costs 10 health");
    }

    // 5. Death: dying phase, then removable after the animation.
    {
        end_dim::EntityManager manager;
        auto& dragon = manager.spawn<end_dim::EnderDragon>(end_dim::Vec3{50.0f, 95.0f, 0.0f}, 3);
        const auto ctx = context(false);
        for (int i = 0; i < 60 && !dragon.dying(); ++i) {
            dragon.damage(500.0f, false);
            manager.update(0.6f, ctx);
        }
        check(dragon.health() == 0.0f, "health reaches zero");
        manager.update(0.05f, ctx);
        check(dragon.dying(), "dragon is dying at zero health");
        check(!dragon.removable(), "death animation takes time");
        for (int i = 0; i < 2000 && !dragon.deathAnimating(); ++i) manager.update(0.02f, ctx);
        check(dragon.deathAnimating(), "it reaches the podium and the animation starts");
        check(!dragon.removable(), "the animation takes time");
        const end_dim::Vec3 diedAt = dragon.position();
        for (int i = 0; i < 400; ++i) manager.update(0.02f, ctx);   // 8 of the 10 seconds
        const end_dim::Vec3 now = dragon.position();
        check(now.x == diedAt.x && now.y == diedAt.y && now.z == diedAt.z,
              "the dying dragon does not move");
        check(!dragon.removable(), "still dying after 8 seconds of animation");
        for (int i = 0; i < 200; ++i) manager.update(0.02f, ctx);
        check(dragon.removable(), "dragon is removable after dying");
        manager.removeFinished();
        check(manager.size() == 0, "manager deletes the finished dragon");
    }

    // 6. Model and hit test.
    {
        end_dim::EnderDragon dragon({0.0f, 90.0f, 0.0f}, 4);
        dragon.update(0.02f, context(true));
        std::vector<end_dim::SkinVertex> vertices;
        end_dim::buildEnderDragonVertices(dragon, true, vertices);
        check(!vertices.empty() && vertices.size() % 3 == 0, "model produces triangles");
        bool inRange = true;
        for (const auto& v : vertices) {
            inRange = inRange && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z)
                && v.u >= -0.25f && v.u <= 1.01f && v.v >= -0.01f && v.v <= 1.01f;
        }
        check(inRange, "model vertices and texture coordinates are valid");

        const end_dim::Vec3 target = dragon.beamTarget();
        const end_dim::Vec3 origin{target.x, target.y + 12.0f, target.z};
        float distance = 0.0f;
        bool head = false;
        check(dragon.raycast(origin, {0.0f, -1.0f, 0.0f}, 30.0f, distance, head),
              "a ray down onto the body hits");
        check(distance > 8.0f && distance < 13.0f, "the hit distance is about right");
        check(!dragon.raycast({0.0f, 200.0f, 0.0f}, {0.0f, 1.0f, 0.0f}, 30.0f, distance, head),
              "a ray away from the dragon misses");
    }

    // 7. Scripted landing (used by the END_DEMO mode): lands even with crystals.
    {
        end_dim::EnderDragon dragon({50.0f, 95.0f, 0.0f}, 6);
        const auto ctx = context(true);
        for (int i = 0; i < 100; ++i) dragon.update(0.02f, ctx);
        dragon.debugSetHealth(100.0f);
        dragon.debugLandNow();
        bool perched = false;
        for (int i = 0; i < 3000 && !perched; ++i) {   // up to 60 seconds
            dragon.update(0.02f, ctx);
            perched = dragon.phase() == DragonPhase::Perched;
        }
        check(perched, "a requested landing ends with the dragon perched");
        dragon.debugSetHealth(0.0f);
        dragon.update(0.02f, ctx);
        check(dragon.dying(), "setting the health to zero starts the death");
    }

    // 8. Death rays: none at the start, 60 at the end, fading out in the last fifth.
    {
        check(end_dim::dragonDeathRayCount(0.0f) == 0, "no rays at the start");
        check(end_dim::dragonDeathRayCount(1.0f) == 60, "sixty rays at the end");
        check(end_dim::dragonDeathRayCount(0.5f) == 23, "rays grow with the animation");
        std::vector<end_dim::RayVertex> rays;
        end_dim::buildDragonDeathRays({0.0f, 80.0f, 0.0f}, 0.5f, rays);
        check(rays.size() == 23u * 9u, "nine vertices per ray");
        bool valid = true;
        for (const auto& v : rays) {
            valid = valid && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z)
                && v.alpha >= 0.0f && v.alpha <= 1.0f;
        }
        check(valid, "ray vertices are finite and alpha is in range");
        check(rays[0].alpha == 1.0f && rays[1].alpha == 0.0f,
              "opaque at the centre, transparent at the tip");
        rays.clear();
        end_dim::buildDragonDeathRays({0.0f, 80.0f, 0.0f}, 1.0f, rays);
        check(!rays.empty() && rays[0].alpha < 0.001f, "rays have faded out at the very end");
    }

    // 9. Fireball: flies to the ground, bursts into a cloud, the cloud lives and fades.
    {
        end_dim::EntityContext ctx = context(true);
        ctx.isSolid = [](int, int y, int) { return y < 64; };
        ctx.playerPosition = {500.0f, 100.0f, 500.0f};
        end_dim::DragonFireball ball({50.0f, 95.0f, 0.0f}, {14.0f, 64.0f, 0.0f});
        for (int i = 0; i < 250 && ball.flying(); ++i) ball.update(0.02f, ctx);
        check(!ball.flying(), "the fireball lands");
        end_dim::Vec3 where;
        check(ball.takeImpact(where), "the impact is reported");
        check(!ball.takeImpact(where), "the impact is reported only once");
        check(where.y >= 64.0f && where.y < 66.0f, "it stops just above the ground");
        auto born = ball.takeSpawned();
        check(born.size() == 1 && dynamic_cast<end_dim::DragonBreathCloud*>(born[0].get()) != nullptr,
              "a breath cloud appears where it landed");
        for (int i = 0; i < 200; ++i) ball.update(0.02f, ctx);
        check(ball.removable(), "the fireball is gone once its trail faded");

        auto* cloud = dynamic_cast<end_dim::DragonBreathCloud*>(born[0].get());
        if (cloud != nullptr) {
            check(!cloud->cloud().empty() && end_dim::breathFrame(cloud->cloud().front()) == 7,
                  "fresh puffs start at the biggest frame (7)");
            for (int i = 0; i < 50; ++i) cloud->update(0.02f, ctx);
            bool framesOk = true;
            for (const auto& puff : cloud->cloud()) {
                const int frame = end_dim::breathFrame(puff);
                framesOk = framesOk && frame >= 0 && frame <= 7;
            }
            check(framesOk && !cloud->cloud().empty(), "puffs stay in the 0..7 frame range");
            check(!cloud->removable(), "the cloud lingers");
            for (int i = 0; i < 1100; ++i) cloud->update(0.02f, ctx);   // 22 more seconds
            check(cloud->removable(), "the cloud disappears after twenty seconds");
        }

        // Flying off into the void: it fizzles out and leaves no cloud.
        end_dim::EntityContext open = context(true);
        open.isSolid = [](int, int, int) { return false; };
        open.playerPosition = {500.0f, 100.0f, 500.0f};
        end_dim::DragonFireball stray({0.0f, 95.0f, 0.0f}, {1.0f, 95.0f, 0.0f});
        for (int i = 0; i < 500; ++i) stray.update(0.02f, open);
        check(!stray.flying() && stray.takeSpawned().empty(), "a fireball lost in the void fizzles");
    }

    // 10. The dragon shoots fireballs at the player during its attack runs.
    {
        end_dim::EntityManager manager;
        auto& dragon = manager.spawn<end_dim::EnderDragon>(end_dim::Vec3{50.0f, 95.0f, 0.0f}, 5);
        end_dim::EntityContext ctx = context(true);
        ctx.isSolid = [](int, int y, int) { return y < 64; };
        int shots = 0;
        bool sawStrafe = false;
        std::size_t mostFireballs = 0;
        for (int i = 0; i < 15000; ++i) {   // five minutes
            manager.update(0.02f, ctx);
            manager.removeFinished();
            if (dragon.takeFireEvent()) {
                ++shots;
                check(dragon.recoil() > 0.0f, "the head kicks back right after it shoots");
            }
            sawStrafe = sawStrafe || dragon.phase() == DragonPhase::Strafing;
            std::size_t balls = 0;
            manager.forEach<end_dim::DragonFireball>([&](end_dim::DragonFireball&) { ++balls; });
            mostFireballs = std::max(mostFireballs, balls);
        }
        check(sawStrafe, "the dragon makes fireball runs");
        check(shots >= 2, "the dragon shot several fireballs");
        check(mostFireballs >= 1, "fireballs exist as creatures in the world");
        check(manager.size() < 200, "old fireballs and clouds are cleaned up");
    }

    // 11. Animations: a roar when it comes in to land, wings folded once perched.
    {
        end_dim::EnderDragon dragon({50.0f, 95.0f, 0.0f}, 12);
        const auto ctx = context(true);
        for (int i = 0; i < 50; ++i) dragon.update(0.02f, ctx);
        check(dragon.roar() == 0.0f && dragon.wingFold() == 0.0f, "calm in normal flight");
        dragon.debugLandNow();
        float peak = 0.0f;
        for (int i = 0; i < 60; ++i) {   // 1.2 seconds
            dragon.update(0.02f, ctx);
            peak = std::max(peak, dragon.roar());
        }
        check(peak > 0.9f, "it roars as it comes in to land");
        bool folded = false;
        for (int i = 0; i < 4000 && !folded; ++i) {
            dragon.update(0.02f, ctx);
            folded = dragon.phase() == DragonPhase::Perched && dragon.wingFold() > 0.99f;
        }
        check(folded, "the wings fold once it is perched");
        std::vector<end_dim::SkinVertex> vertices;
        end_dim::buildEnderDragonVertices(dragon, true, vertices);
        bool valid = !vertices.empty();
        for (const auto& v : vertices) valid = valid && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z);
        check(valid, "the folded pose is a valid model");
        // The neck and tail wave, so the head position moves even when it hovers still.
        end_dim::EnderDragon hover({0.0f, 90.0f, 0.0f}, 13);
        hover.update(0.02f, ctx);
        const auto a = hover.skeleton().tail[11].position;
        for (int i = 0; i < 25; ++i) hover.update(0.02f, ctx);
        const auto b = hover.skeleton().tail[11].position;
        check(std::fabs(a.x - b.x) + std::fabs(a.z - b.z) > 0.01f, "the tail is alive");
    }

    if (failures == 0) std::cout << "End dragon tests passed\n";
    return failures == 0 ? 0 : 1;
}
