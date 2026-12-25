#!/usr/bin/env python3
"""apply_vanilla_break_particles.py - جسيمات كسر البلوكات أقرب إلى ماين كرافت.

ما يتغير (القيم من معرفتي بكود ماين كرافت الأصلي، وليست من صفحة الويكي):
  * البلوك يُقسَّم إلى شبكة 4x4x4 وكل خلية تُطلق جسيمًا (64 جسيمًا) بدل 14.
  * كل جسيم يبدأ في خلية داخل حجم البلوك ويطير مبتعدًا عن مركزه بسرعة صغيرة.
  * العمر = 4 / (0.1..1.0) تِك، فأغلب القطع تختفي بسرعة وبعضها يبقى حتى ثانيتين.
  * القطع لا تتلاشى تدريجيًا ولا تكبر؛ تختفي فجأة كما في اللعبة الأصلية.
  * العشب والنباتات: لا تعبئة خضراء. البكسلات الشفافة تبقى شفافة فتعطي أشكالًا
    مختلفة، ومع 64 جسيمًا يظهر منها ما يكفي.

الاستخدام (من مجلد المشروع):
    python3 apply_vanilla_break_particles.py [src/BlockBreakParticles.cpp]
يحفظ نسخة احتياطية BlockBreakParticles.cpp.before_vanilla_break ويمكن تشغيله مرتين بأمان.
"""
import shutil
import sys
from pathlib import Path

target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("src/BlockBreakParticles.cpp")
if not target.exists():
    sys.exit(f"لم أجد الملف: {target}")
text = target.read_text(encoding="utf-8")
if "VANILLA_BREAK" in text:
    sys.exit("الباتش مطبّق من قبل. لا شيء لفعله.")

START = "bool BlockBreakParticles::spawnBurst(Block type, Vec3 blockPosition,"
END = "// EATING_PARTICLES: small pieces of the food icon"
if text.count(START) != 1 or text.count(END) != 1:
    sys.exit("فشل: لم أجد دالة spawnBurst بالشكل المتوقع. لم أعدّل شيئًا.")
begin = text.index(START)
finish = text.index(END)
if finish < begin:
    sys.exit("فشل: ترتيب الكود غير متوقع. لم أعدّل شيئًا.")

NEW_FUNCTION = """// VANILLA_BREAK: like Minecraft, the broken block is cut into a 4x4x4 grid and every cell
// releases one particle that flies away from the block centre with a little random spread.
// Its life is 4 / (0.1..1.0) ticks, so most pieces vanish quickly and a few live up to two
// seconds. Pieces neither fade nor grow; transparent pixels of the texture stay transparent.
bool BlockBreakParticles::spawnBurst(Block type, Vec3 blockPosition,
                                     const std::array<float, 4>& tint) {
    if (!Inventory::isValidBlock(type) && !isPlantBlock(type))
        return false;
    constexpr int Cells = 4;
    constexpr float TicksPerSecond = 20.0f;
    std::size_t available = availableParticleSlots();
    std::size_t accepted = 0;
    const auto unit = [this]() {
        return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
    };
    for (int cellX = 0; cellX < Cells; ++cellX) {
        for (int cellY = 0; cellY < Cells; ++cellY) {
            for (int cellZ = 0; cellZ < Cells; ++cellZ) {
                if (available == 0)
                    return accepted > 0;
                --available;
                const float fx = (static_cast<float>(cellX) + 0.5f) / Cells;
                const float fy = (static_cast<float>(cellY) + 0.5f) / Cells;
                const float fz = (static_cast<float>(cellZ) + 0.5f) / Cells;
                // Direction away from the block centre plus random spread.
                const float dx = (fx - 0.5f) + (unit() * 2.0f - 1.0f) * 0.4f;
                const float dy = (fy - 0.5f) + (unit() * 2.0f - 1.0f) * 0.4f;
                const float dz = (fz - 0.5f) + (unit() * 2.0f - 1.0f) * 0.4f;
                const float length = std::max(0.0001f, std::sqrt(dx * dx + dy * dy + dz * dz));
                const float speed = (unit() + unit() + 1.0f) * 0.15f * 0.4f; // blocks per tick
                BlockBreakParticle particle;
                particle.type = type;
                particle.tintRed = tint[0];
                particle.tintGreen = tint[1];
                particle.tintBlue = tint[2];
                particle.tintMode = tint[3];
                particle.position = {blockPosition.x + fx, blockPosition.y + fy,
                                     blockPosition.z + fz};
                particle.velocity = {dx / length * speed * TicksPerSecond,
                                     dy / length * speed * TicksPerSecond,
                                     dz / length * speed * TicksPerSecond};
                const float sampledSize = 0.055f + unit() * 0.06f;
                particle.startSize = sampledSize;
                particle.targetSize = sampledSize;
                particle.size = sampledSize;
                particle.rotationX = unit() * 6.28318530718f;
                particle.rotationY = unit() * 6.28318530718f;
                particle.angularVelocityX = 0.0f;
                particle.angularVelocityY = 0.0f;
                const float ticks =
                    std::min(40.0f, std::floor(4.0f / (unit() * 0.9f + 0.1f)));
                particle.lifetime = ticks / TicksPerSecond;
                particle.gravityScale = 16.0f / Gravity; // vanilla: 0.04 blocks/tick^2
                particle.airDrag = 0.404f;               // vanilla: x0.98 every tick
                particle.floorFriction = 0.7f;
                particle.restitution = 0.0f;
                particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
                particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
                accepted += queueParticle(std::move(particle)) ? 1U : 0U;
            }
        }
    }
    return accepted > 0;
}

"""
text = text[:begin] + NEW_FUNCTION + text[finish:]

# القطع لا تتلاشى في ماين كرافت
OLD_ALPHA = "        const float alpha = 1.0f - normalizedAge * normalizedAge;\n"
if text.count(OLD_ALPHA) == 1:
    text = text.replace(
        OLD_ALPHA,
        "        const float alpha = 1.0f; // VANILLA_BREAK: pieces do not fade out\n"
        "        (void)normalizedAge;\n",
        1,
    )
else:
    print("تنبيه: لم أجد سطر التلاشي (alpha)؛ تركته كما هو.")

backup = target.with_name(target.name + ".before_vanilla_break")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(text, encoding="utf-8")
print(f"تم: جسيمات الكسر أقرب إلى ماين كرافت في {target}")
