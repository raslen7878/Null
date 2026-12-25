#!/usr/bin/env python3
"""apply_vanilla_dust_particles.py - غبار الهبوط والجري وفتات الأكل أقرب إلى ماين كرافت.

ما يتغير (القيم من معرفتي بكود ماين كرافت الأصلي، وليست من الويكي؛ قابلة للضبط):
  * الهبوط: عدد القطع = 150 * min(0.2 + مسافة السقوط / 15, 2.5) بدل 4 + 2*المسافة،
    وتنطلق في اتجاهات عشوائية من القدمين.
  * الجري: قطعة واحدة كل 0.05 ثانية (20 في الثانية) تطير للخلف وللأعلى.
  * الأكل: 5 قطع لكل قضمة، تقفز للأعلى مع انتشار عشوائي.
  * كل القطع: نفس حجم وعمر وفيزياء جسيمات الكسر (تختفي فجأة، لا تكبر ولا تتلاشى).

الاستخدام (من مجلد المشروع):
    python3 apply_vanilla_dust_particles.py [src/BlockBreakParticles.cpp] [src/main.cpp]
(الملف الثاني اختياري: يغيّر فاصل جسيمات الجري من 0.08 إلى 0.05 ثانية).
يحفظ نسخة احتياطية .before_vanilla_dust ويمكن تشغيله مرتين بأمان.
"""
import shutil
import sys
from pathlib import Path

args = sys.argv[1:]
target = Path(args[0]) if len(args) > 0 else Path("src/BlockBreakParticles.cpp")
main_path = Path(args[1]) if len(args) > 1 else Path("src/main.cpp")
if not target.exists():
    sys.exit(f"لم أجد الملف: {target}")
text = target.read_text(encoding="utf-8")
if "VANILLA_PARTICLES" in text:
    sys.exit("الباتش مطبّق من قبل. لا شيء لفعله.")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


# 1) دوال مساعدة مشتركة في النطاق المجهول -------------------------------------------
HELPERS = """constexpr float Gravity = 12.0f;

// VANILLA_PARTICLES: shared Minecraft-like size, life and physics of block/item pieces.
void applyVanillaPiece(BlockBreakParticle& particle, float sizeRandom, float lifeRandom) {
    const float sampledSize = 0.055f + sizeRandom * 0.06f;
    particle.startSize = sampledSize;
    particle.targetSize = sampledSize;
    particle.size = sampledSize;
    const float ticks = std::min(40.0f, std::floor(4.0f / (lifeRandom * 0.9f + 0.1f)));
    particle.lifetime = ticks / 20.0f; // 4 / (0.1..1.0) ticks
    particle.gravityScale = 16.0f / Gravity;
    particle.airDrag = 0.404f; // x0.98 every tick
    particle.floorFriction = 0.7f;
    particle.restitution = 0.0f;
    particle.angularVelocityX = 0.0f;
    particle.angularVelocityY = 0.0f;
}

// Minecraft normalises a particle's start direction and gives it a speed of
// (r1 + r2 + 1) * 0.15 * 0.4 blocks per tick; returned here in blocks per second.
Vec3 vanillaPieceVelocity(float dx, float dy, float dz, float random1, float random2) {
    const float length = std::max(0.0001f, std::sqrt(dx * dx + dy * dy + dz * dz));
    const float speed = (random1 + random2 + 1.0f) * 0.15f * 0.4f * 20.0f;
    return {dx / length * speed, dy / length * speed, dz / length * speed};
}
"""
text = replace_once(text, "constexpr float Gravity = 12.0f;\n", HELPERS, "Gravity constant")

# 2) استبدال دوال الأكل والهبوط والجري -------------------------------------------------
START = "// EATING_PARTICLES: small pieces of the food icon thrown out of the mouth while eating.\n"
END = "void BlockBreakParticles::update(float deltaTime,"
if text.count(START) != 1 or text.count(END) != 1:
    sys.exit("فشل: لم أجد دوال الأكل/الهبوط/الجري بالشكل المتوقع. لم أعدّل شيئًا.")
begin = text.index(START)
finish = text.index(END)
if finish < begin:
    sys.exit("فشل: ترتيب الكود غير متوقع. لم أعدّل شيئًا.")

NEW_FUNCTIONS = """// EATING_PARTICLES: small pieces of the food icon thrown out of the mouth while eating.
// VANILLA_PARTICLES: they hop up and out with a random spread, like Minecraft's item pieces.
bool BlockBreakParticles::spawnEatBurst(int uiTile, Vec3 mouth, Vec3 forward, std::size_t amount) {
    if (uiTile < 0)
        return false;
    amount = std::min(amount, availableParticleSlots(true));
    std::size_t accepted = 0;
    for (std::size_t i = 0; i < amount; ++i) {
        const auto unit = [this]() {
            return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
        };
        BlockBreakParticle particle;
        particle.type = Block::Air;
        particle.itemTile = uiTile;
        particle.position = {mouth.x + (unit() - 0.5f) * 0.3f, mouth.y + (unit() - 0.5f) * 0.1f,
                             mouth.z + (unit() - 0.5f) * 0.3f};
        particle.velocity = vanillaPieceVelocity(
            (unit() * 2.0f - 1.0f) * 0.4f + forward.x * 0.1f,
            (unit() * 2.0f - 1.0f) * 0.4f + 0.15f + forward.y * 0.1f,
            (unit() * 2.0f - 1.0f) * 0.4f + forward.z * 0.1f, unit(), unit());
        applyVanillaPiece(particle, unit(), unit());
        particle.rotationX = unit() * 6.28318530718f;
        particle.rotationY = unit() * 6.28318530718f;
        particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
        particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
        accepted += queueParticle(std::move(particle)) ? 1U : 0U;
    }
    return accepted > 0;
}

// LANDING_DUST: a cloud of pieces of the block the player lands on. Minecraft spawns
// 150 * min(0.2 + fall / 15, 2.5) pieces flying in random directions from the feet.
bool BlockBreakParticles::spawnLandingDust(Block type, Vec3 feet, float fallDistance) {
    if (type == Block::Air || (!Inventory::isValidBlock(type) && !isPlantBlock(type)))
        return false;
    const float fall = std::clamp(fallDistance, 0.0f, 40.0f);
    const std::size_t wanted =
        static_cast<std::size_t>(150.0f * std::min(0.2f + fall / 15.0f, 2.5f));
    const std::size_t amount = std::min(wanted, availableParticleSlots());
    std::size_t accepted = 0;
    for (std::size_t i = 0; i < amount; ++i) {
        const auto unit = [this]() {
            return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
        };
        BlockBreakParticle particle;
        particle.type = type;
        particle.position = {feet.x, feet.y + 0.02f, feet.z};
        particle.velocity = vanillaPieceVelocity(
            (unit() * 2.0f - 1.0f) * 0.4f, (unit() * 2.0f - 1.0f) * 0.4f,
            (unit() * 2.0f - 1.0f) * 0.4f, unit(), unit());
        applyVanillaPiece(particle, unit(), unit());
        particle.rotationX = unit() * 6.28318530718f;
        particle.rotationY = unit() * 6.28318530718f;
        particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
        particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
        accepted += queueParticle(std::move(particle)) ? 1U : 0U;
    }
    return accepted > 0;
}

// LANDING_DUST: one piece kicked up behind the feet per call while sprinting. Minecraft
// spawns one per tick, aimed backwards (-4 x movement per tick) and up (1.5).
bool BlockBreakParticles::spawnSprintDust(Block type, Vec3 feet, Vec3 velocity) {
    if (type == Block::Air || (!Inventory::isValidBlock(type) && !isPlantBlock(type)))
        return false;
    if (availableParticleSlots() == 0)
        return false;
    const auto unit = [this]() {
        return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
    };
    BlockBreakParticle particle;
    particle.type = type;
    particle.position = {feet.x + (unit() - 0.5f) * 0.6f, feet.y + 0.1f,
                         feet.z + (unit() - 0.5f) * 0.6f};
    const float perTickX = velocity.x / 20.0f;
    const float perTickZ = velocity.z / 20.0f;
    particle.velocity = vanillaPieceVelocity(
        perTickX * -4.0f + (unit() * 2.0f - 1.0f) * 0.4f, 1.5f + (unit() * 2.0f - 1.0f) * 0.4f,
        perTickZ * -4.0f + (unit() * 2.0f - 1.0f) * 0.4f, unit(), unit());
    applyVanillaPiece(particle, unit(), unit());
    particle.rotationX = unit() * 6.28318530718f;
    particle.rotationY = unit() * 6.28318530718f;
    particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
    particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
    return queueParticle(std::move(particle));
}

"""
text = text[:begin] + NEW_FUNCTIONS + text[finish:]

# 3) القطع لا تتلاشى (إن لم يكن باتش الكسر قد فعل ذلك)
OLD_ALPHA = "        const float alpha = 1.0f - normalizedAge * normalizedAge;\n"
if text.count(OLD_ALPHA) == 1:
    text = text.replace(
        OLD_ALPHA,
        "        const float alpha = 1.0f; // VANILLA_PARTICLES: pieces do not fade out\n"
        "        (void)normalizedAge;\n",
        1,
    )

backup = target.with_name(target.name + ".before_vanilla_dust")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(text, encoding="utf-8")
print(f"تم: غبار الهبوط والجري وفتات الأكل أقرب إلى ماين كرافت في {target}")

# 4) main.cpp: جسيمة واحدة كل 0.05 ثانية أثناء الجري ----------------------------------
if main_path.exists():
    main_text = main_path.read_text(encoding="utf-8")
    old_timer = "                sprintDustTimer = 0.08f;\n"
    if main_text.count(old_timer) == 1:
        main_backup = main_path.with_name(main_path.name + ".before_vanilla_dust")
        if not main_backup.exists():
            shutil.copy2(main_path, main_backup)
        main_path.write_text(
            main_text.replace(
                old_timer,
                "                sprintDustTimer = 0.05f; // VANILLA_PARTICLES: 20 per second\n",
                1,
            ),
            encoding="utf-8",
        )
        print(f"تم: فاصل جسيمات الجري 0.05 ثانية في {main_path}")
    elif "VANILLA_PARTICLES: 20 per second" in main_text:
        print("فاصل الجري معدّل من قبل في main.cpp.")
    else:
        print("تنبيه: لم أجد فاصل جسيمات الجري في main.cpp؛ تركته كما هو.")
else:
    print(f"تنبيه: لم أجد {main_path}؛ لم أغيّر فاصل جسيمات الجري.")
