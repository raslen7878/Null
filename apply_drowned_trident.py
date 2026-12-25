#!/usr/bin/env python3
"""REDSTONE_DROWNED_TRIDENT (stage 2): some Drowned throw tridents.
 * 15 % of the Drowned that are spawned with the Drowned skin carry a trident (decided once, at creation).
 * A trident Drowned stops to throw every 2 s while it sees you within 10 blocks, otherwise it walks/swims at you.
 * The thrown trident is an Arrow flagged as trident: it hits for 8 (a skeleton arrow is 3).
 * Pattern = Skeleton/Pillager: the Zombie queues the throw, main collects it with takeThrow().
 * Not included (no assets / item yet): trident model in the hand, trident projectile model (it looks like an
   arrow), trident item drop.
Files: Zombie.hpp, Zombie.cpp, Arrow.hpp, main.cpp.  Run order: after apply_drowned.py (not strictly required).
Run from the project root:  python3 apply_drowned_trident.py [--dry-run]
Backups: *.before_trident. Writes nothing unless every anchor is found."""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_DROWNED_TRIDENT"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name, sub=None):
    hits = [p for p in (Path.cwd() / "src").rglob(name) if ".before" not in p.name]
    if len(hits) != 1:
        die(f"{name} found {len(hits)} times under src/ (expected 1). Run from the project root.")
    return hits[0]


zh, zc, ah, mn = find("Zombie.hpp"), find("Zombie.cpp"), find("Arrow.hpp"), find("main.cpp")
texts = {p: p.read_text(encoding="utf-8") for p in (zh, zc, ah, mn)}
if any(MARK in t for t in texts.values()):
    print(f"{MARK}: already applied.")
    sys.exit(0)
new = dict(texts)


def sub1(p, pattern, repl, label):
    found = list(re.finditer(pattern, new[p], re.M))
    if len(found) != 1:
        die(f"anchor '{label}' found {len(found)} times in {p.name} (expected 1).")
    mt = found[0]
    new[p] = new[p][:mt.start()] + repl(mt) + new[p][mt.end():]


# ---------------- Zombie.hpp ----------------
sub1(zh, r"^    void updateSunExposure\(const World& world, bool daytime, float deltaTime\);\n",
     lambda m: m.group(0) +
     f"    // {MARK}\n"
     "    bool holdsTrident() const {\n        return hasTrident;\n    }\n"
     "    void throwTridentAt(Vec3 targetFeet);\n"
     "    bool takeThrow(Vec3& origin, Vec3& velocity);\n", "updateSunExposure")
sub1(zh, r"^    ZombieModel::Skin skin\{[^\n]*\n",
     lambda m: m.group(0) +
     f"    bool hasTrident{{false}}; // {MARK}\n"
     "    bool throwPending{false};\n"
     "    Vec3 throwOrigin{0.0f, 0.0f, 0.0f};\n"
     "    Vec3 throwVelocity{0.0f, 0.0f, 0.0f};\n", "skin member")

# ---------------- Zombie.cpp ----------------
sub1(zc, r'^#include "entities/mobs/hostile/zombie/ZombieModel\.hpp"\n',
     lambda m: m.group(0) + f'#include "entities/mobs/hostile/skeleton/Arrow.hpp" // {MARK}\n', "ZombieModel include")
GOAL = f'''// {MARK}: a drowned with a trident keeps its distance and throws it (port of DrownedTridentAttackGoal).
constexpr float ThrowRange = 10.0f;
constexpr int ThrowIntervalTicks = 40; // AI ticks (20 per second)

class TridentThrowGoal : public Goal {{
  public:
    explicit TridentThrowGoal(Zombie& owner) : mob(owner) {{
        setFlags(Goal::Move | Goal::Look);
    }}
    bool canUse() override {{
        return mob.hasTarget() && mob.holdsTrident();
    }}
    void start() override {{
        mob.setAggressive(true);
        cooldown = 20;
        pathCooldown = 0;
        seeTime = 0;
    }}
    void stop() override {{
        mob.setAggressive(false);
        mob.navigation.stop();
        seeTime = 0;
    }}
    bool requiresUpdateEveryTick() const override {{
        return true;
    }}
    void tick() override {{
        if (!mob.hasTarget())
            return;
        const Vec3 target = mob.targetFeet();
        const float distanceSqr = AiMath::distanceSqr(mob.position, target);
        const bool sees = mob.hasLineOfSightToPlayer();
        seeTime = sees ? std::min(seeTime + 1, 100) : 0;
        mob.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f, 30.0f);
        const bool inRange = distanceSqr <= ThrowRange * ThrowRange;
        if (inRange && seeTime >= 5) {{
            mob.navigation.stop();
        }} else if (--pathCooldown <= 0) {{
            pathCooldown = 6 + AiMath::randomInt(6);
            mob.navigation.moveTo(target, 2, 1.0f);
        }}
        if (--cooldown <= 0 && sees && inRange) {{
            mob.throwTridentAt(target);
            cooldown = ThrowIntervalTicks;
        }}
    }}

  private:
    Zombie& mob;
    int cooldown{{20}};
    int pathCooldown{{0}};
    int seeTime{{0}};
}};

'''
sub1(zc, r"^\} // namespace\n\nZombie::Zombie\(", lambda m: GOAL + m.group(0), "end of anonymous namespace")
sub1(zc, r"^    goalSelector\.add<MeleeAttackGoal>\(3, \*this, 1\.0f, false\);\n",
     lambda m: (f"    if (skin == ZombieModel::Skin::Drowned && randomRange(0.0f, 1.0f) < 0.15f) {{ // {MARK}\n"
                "        hasTrident = true;\n"
                "        goalSelector.add<TridentThrowGoal>(2, *this);\n"
                "    }\n" + m.group(0)), "melee goal")
FUNCS = f'''// {MARK}
void Zombie::throwTridentAt(Vec3 targetFeet) {{
    const float yawRadians = yaw / 57.29577951f;
    const Vec3 eye = eyePosition();
    throwOrigin = {{eye.x + std::sin(yawRadians) * 0.5f, eye.y - 0.15f, eye.z + std::cos(yawRadians) * 0.5f}};
    const float dx = targetFeet.x - throwOrigin.x;
    const float dy = targetFeet.y + 1.2f - throwOrigin.y;
    const float dz = targetFeet.z - throwOrigin.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    const float flightTime = std::max(0.12f, distance / ArrowPhysics::Speed);
    const float spread = 0.05f * ArrowPhysics::Speed;
    throwVelocity = {{dx / flightTime + randomRange(-spread, spread),
                     dy / flightTime + 0.5f * ArrowPhysics::Gravity * flightTime +
                         randomRange(-spread, spread),
                     dz / flightTime + randomRange(-spread, spread)}};
    throwPending = true;
    pendingSounds.push_back(MobSound::BowShoot);
}}

bool Zombie::takeThrow(Vec3& origin, Vec3& velocityOut) {{
    if (!throwPending)
        return false;
    throwPending = false;
    origin = throwOrigin;
    velocityOut = throwVelocity;
    return true;
}}

'''
sub1(zc, r"^void Zombie::onHurt\(bool died\) \{\n", lambda m: FUNCS + m.group(0), "Zombie::onHurt")

# ---------------- Arrow.hpp ----------------
sub1(ah, r"^    Vec3 previousPosition\{0\.0f, 0\.0f, 0\.0f\};[^\n]*\n",
     lambda m: (f"    // {MARK}: a trident thrown by a drowned hits harder\n"
                "    void setTrident(bool on) {\n        trident = on;\n    }\n"
                "    bool isTrident() const {\n        return trident;\n    }\n" + m.group(0)), "previousPosition")
sub1(ah, r"^    bool slowing\{false\};[^\n]*\n",
     lambda m: m.group(0) + f"    bool trident{{false}}; // {MARK}\n", "slowing member")

# ---------------- main.cpp ----------------
sub1(mn, r"^([ \t]*)bool slowing\{false\}; // REDSTONE_STRAY_ARROWS\n",
     lambda m: m.group(0) + f"{m.group(1)}bool trident{{false}}; // {MARK}\n", "ArrowLaunch struct")
sub1(mn, r"^([ \t]*)\} else if \(entity->mobType\(\) == MobType::Arrow &&\s*static_cast<Arrow\*>\(entity\.get\(\)\)->takeHit\(\)\) \{\n[ \t]*hurtPlayerFrom\(entity->position, 3\.0f, 1\.5f\);\n",
     lambda m: (
         f"{m.group(1)}}} else if (entity->mobType() == MobType::Zombie) {{ // {MARK}\n"
         f"{m.group(1)}    Vec3 throwOrigin{{0.0f, 0.0f, 0.0f}};\n"
         f"{m.group(1)}    Vec3 throwVelocity{{0.0f, 0.0f, 0.0f}};\n"
         f"{m.group(1)}    if (static_cast<Zombie*>(entity.get())->takeThrow(throwOrigin, throwVelocity))\n"
         f"{m.group(1)}        arrowLaunches.push_back({{throwOrigin, throwVelocity, false, true}});\n"
         + m.group(0).replace("hurtPlayerFrom(entity->position, 3.0f, 1.5f);",
                              f"hurtPlayerFrom(entity->position,\n{m.group(1)}                   static_cast<Arrow*>(entity.get())->isTrident() ? 8.0f : 3.0f,\n{m.group(1)}                   1.5f); // {MARK}")),
     "arrow hit")
sub1(mn, r"^([ \t]*)strayArrow->setSlowing\(launch\.slowing\);\n",
     lambda m: m.group(0) + f"{m.group(1)}strayArrow->setTrident(launch.trident); // {MARK}\n", "setSlowing")

if DRY:
    print(f"{MARK}: dry-run OK.")
    sys.exit(0)
for p in (zh, zc, ah, mn):
    (p.parent / (p.name + ".before_trident")).write_text(texts[p], encoding="utf-8")
    p.write_text(new[p], encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
