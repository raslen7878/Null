#!/usr/bin/env python3
"""apply_skeleton_ai.py - SKELETON_AI: the skeleton fights like Minecraft's (RangedBowAttackGoal).

While it sees you within 15 blocks it stops walking and STRAFES (left/right, like vanilla): every second it may
change direction (30 % each); it walks toward you while you are far (more than 75 % of the range) and backs away
when you are close (less than 25 %). It keeps facing you while it moves, and turns around if it hits a wall.
Shooting follows vanilla: it must have seen you for 1 s, then it draws the bow for 20 ticks (the bow shows its three
drawing frames), shoots, waits 20 ticks and draws again. It lowers the bow if it loses sight of you for 3 s.
Run after apply_skeleton_pull.py. Idempotent, backups *.before_ai, --dry-run only checks. Then: cbuild
"""
import sys
from pathlib import Path

MARK = "SKELETON_AI"
D = "src/entities/mobs/hostile/skeleton/"
root = next((c for c in (Path.cwd(), Path(__file__).resolve().parent) if (c / (D + "Skeleton.cpp")).exists()), None)
if root is None:
    sys.exit(f"{MARK}: Skeleton.cpp not found - run the skeleton scripts first, from the project root.")
cpp, hpp = root / (D + "Skeleton.cpp"), root / (D + "Skeleton.hpp")
ct, ht = cpp.read_text(encoding="utf-8"), hpp.read_text(encoding="utf-8")
if MARK in ct and MARK in ht:
    print(f"{MARK}: already applied.")
    sys.exit(0)

START = ("// Walk into range, then stand still and shoot while the player is in sight.\n"
         "class BowAttackGoal : public Goal {")
END = ("private:\n    Skeleton& mob;\n    int shotCooldown{20};\n    int pathCooldown{0};\n    int seenTicks{0};\n};\n")
NEW_GOAL = r'''// SKELETON_AI: port of Minecraft's RangedBowAttackGoal. Walks into range, then stands, strafes and shoots.
class BowAttackGoal : public Goal {
public:
    explicit BowAttackGoal(Skeleton& owner) : mob(owner) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override { return mob.hasTarget(); }
    bool canContinueToUse() override { return mob.hasTarget(); }

    void start() override {
        mob.setAggressive(true);
        cooldown = 20;
        pathCooldown = 0;
        seeTime = 0;
        strafingTime = -1;
        drawTicks = -1;
        mob.bowPullTicks = 0;
        mob.setStrafe(false, 0.0f, 0.0f);
    }

    void stop() override {
        mob.setAggressive(false);
        mob.navigation.stop();
        seeTime = 0;
        strafingTime = -1;
        drawTicks = -1;
        mob.bowPullTicks = 0;
        mob.setStrafe(false, 0.0f, 0.0f);
    }

    bool requiresUpdateEveryTick() const override { return true; }

    void tick() override {
        if (!mob.hasTarget()) return;
        const Vec3 target = mob.targetFeet();
        const float dx = target.x - mob.position.x;
        const float dz = target.z - mob.position.z;
        const float distanceSqr = AiMath::distanceSqr(mob.position, target);
        const bool sees = mob.hasLineOfSightToPlayer();
        if (sees != (seeTime > 0)) seeTime = 0;
        seeTime += sees ? 1 : -1;
        mob.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f, 30.0f);

        const bool inRange = distanceSqr <= AttackRadius * AttackRadius;
        if (inRange && seeTime >= SeenTicksBeforeStanding) {
            mob.navigation.stop();   // stands, and strafes below
            ++strafingTime;
        } else {
            strafingTime = -1;
            if (--pathCooldown <= 0) {
                pathCooldown = 6 + AiMath::randomInt(6);
                mob.navigation.moveTo(target, 2, 1.0f);
            }
        }

        if (strafingTime >= 20) {
            if (randomRange(0.0f, 1.0f) < 0.3f) clockwise = !clockwise;
            if (randomRange(0.0f, 1.0f) < 0.3f) backwards = !backwards;
            strafingTime = 0;
        }
        if (strafingTime > -1) {
            const float distance = std::sqrt(distanceSqr);
            if (distance > AttackRadius * 0.75f) {
                backwards = false;
            } else if (distance < AttackRadius * 0.25f) {
                backwards = true;
            }
            if (mob.takeStrafeBlocked()) clockwise = !clockwise;   // a wall: the other way
            const float length = std::max(std::sqrt(dx * dx + dz * dz), 0.001f);
            const float tx = dx / length;
            const float tz = dz / length;
            const float forward = backwards ? -0.5f : 0.5f;
            const float side = clockwise ? 0.5f : -0.5f;
            mob.setStrafe(true, (tx * forward + tz * side) * ChaseSpeed,
                          (tz * forward - tx * side) * ChaseSpeed);
        } else {
            mob.setStrafe(false, 0.0f, 0.0f);
        }

        if (drawTicks >= 0) {
            ++drawTicks;
            if (!sees && seeTime < -60) {
                drawTicks = -1;   // lost sight for 3 seconds: lowers the bow
            } else if (sees && drawTicks >= 20) {
                drawTicks = -1;
                mob.shootAt(target);
                cooldown = ShotIntervalTicks;
            }
        } else if (--cooldown <= 0 && seeTime >= -60) {
            drawTicks = 0;
        }
        mob.bowPullTicks = drawTicks > 0 ? drawTicks : 0;   // the bow's drawing frames
    }

private:
    Skeleton& mob;
    int cooldown{20};
    int pathCooldown{0};
    int seeTime{0};
    int strafingTime{-1};
    int drawTicks{-1};
    bool clockwise{false};
    bool backwards{false};
};
'''
BEFORE_PHYSICS = f'''// {MARK}: strafing - the body keeps facing the player while it slides sideways / back and forth.
void Skeleton::beforePhysics(float deltaTime) {{
    if (!strafing || !hasTarget()) return;
    if (collidedHorizontally) strafeBlocked = true;
    const Vec3 target = targetFeet();
    yaw = AiMath::approachAngle(yaw, AiMath::yawTowards(target.x - position.x, target.z - position.z),
                                turnSpeed * deltaTime);
    if (grounded) {{
        velocity.x = strafeVelX;
        velocity.z = strafeVelZ;
    }}
}}

'''
edits = [
 ("cpp", "constexpr int ShotIntervalTicks = 30;   // AI ticks (20 per second) between two arrows\n",
  "constexpr int ShotIntervalTicks = 20;   // AI ticks (20 per second) between the end of a shot and the next draw\n"),
 ("cpp", "constexpr int SeenTicksBeforeStanding = 6;\n",
  "constexpr int SeenTicksBeforeStanding = 20;   // must have seen the player for 1 s before it stands and strafes\n"),
 ("cpp", "void Skeleton::afterPhysics(float deltaTime) {\n", BEFORE_PHYSICS + "void Skeleton::afterPhysics(float deltaTime) {\n"),
 ("cpp", "    const bool moving = isMoving();\n    animTime += deltaTime;\n"
      "    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);\n"
      "    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 4.0f;\n",
  f"    // {MARK}: strafing also animates the legs\n"
  "    const float stride = isMoving() ? moveSpeed : (strafing ? std::hypot(strafeVelX, strafeVelZ) : 0.0f);\n"
  "    const bool moving = stride > 0.0001f;\n    animTime += deltaTime;\n"
  "    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);\n"
  "    walkPhase += stride * deltaTime * 4.0f;\n"),
 ("hpp", "    bool takeShot(Vec3& origin, Vec3& velocity);\n",
  "    bool takeShot(Vec3& origin, Vec3& velocity);\n"
  f"    // {MARK}: the AI asks for a sideways / back-and-forth slide (blocks per second) while it keeps facing the player.\n"
  "    void setStrafe(bool on, float velocityX, float velocityZ) {\n"
  "        strafing = on;\n        strafeVelX = on ? velocityX : 0.0f;\n        strafeVelZ = on ? velocityZ : 0.0f;\n"
  "        if (!on) strafeBlocked = false;\n    }\n"
  "    bool takeStrafeBlocked() {\n        const bool blocked = strafeBlocked;\n        strafeBlocked = false;\n        return blocked;\n    }\n"),
 ("hpp", "    void afterPhysics(float deltaTime) override;\n",
  "    void beforePhysics(float deltaTime) override;\n    void afterPhysics(float deltaTime) override;\n"),
 ("hpp", "    bool shotPending{false};\n",
  "    bool shotPending{false};\n    bool strafing{false};\n    bool strafeBlocked{false};\n"
  "    float strafeVelX{0.0f};\n    float strafeVelZ{0.0f};\n"),
]
problems = [old.splitlines()[0][:60] for target, old, _ in edits
            if (ct if target == "cpp" else ht).count(old) != 1]
if ct.count(START) != 1 or ct.count(END) != 1 or ct.index(START) > ct.index(END):
    problems.append("BowAttackGoal class")
if problems:
    sys.exit(f"{MARK}: nothing changed. Not found exactly once:\n  " + "\n  ".join(problems)
             + "\n(scripts applied in order, up to apply_skeleton_pull.py? file edited?)")
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK.")
    sys.exit(0)
for p in (cpp, hpp):
    b = p.with_name(p.name + ".before_ai")
    if not b.exists():
        b.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
a, e = ct.index(START), ct.index(END) + len(END)
ct = ct[:a] + NEW_GOAL + ct[e:]
for target, old, new in edits:
    if target == "cpp":
        ct = ct.replace(old, new, 1)
    else:
        ht = ht.replace(old, new, 1)
cpp.write_text(ct, encoding="utf-8")
hpp.write_text(ht, encoding="utf-8")
print(f"{MARK}: done. Now: cbuild")
