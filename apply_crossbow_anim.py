#!/usr/bin/env python3
"""apply_crossbow_anim.py - أنيميشن سحب (شحن) الكروسبو للمغير.

أثناء الشحن (25 تِك) يتغير وضع الذراعين كما في ماين كرافت (animateCrossbowCharge):
  * الذراع اليمنى تنزل وتدخل نحو الصدر ويمسك بها الكروسبو.
  * الذراع اليسرى تبدأ قريبة ثم تمتد للأمام تدريجيًا وكأنها تسحب الوتر.
  * الكروسبو يميل ويدور مع الذراع اليمنى.
بعد الشحن يعود الوضع الطبيعي (حمل الكروسبو) بانتقال سلس في الدخول والخروج.

يحتاج apply_crossbow.py مطبّقًا قبله.
الاستخدام (من مجلد المشروع):
    python3 apply_crossbow_anim.py [مجلد المشروع]
يحفظ نسخة احتياطية .before_crossbow_anim.
"""
import shutil
import sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
folder = root / "src" / "entities" / "mobs" / "hostile" / "pillager"
hpp_path = folder / "Pillager.hpp"
cpp_path = folder / "Pillager.cpp"
for path in (hpp_path, cpp_path):
    if not path.exists():
        sys.exit(f"لم أجد {path} - طبّق apply_pillager.py وapply_crossbow.py أولًا.")

hpp = hpp_path.read_text(encoding="utf-8")
cpp = cpp_path.read_text(encoding="utf-8")
if "crossbowFrame" not in cpp:
    sys.exit("طبّق apply_crossbow.py أولًا.")
if "chargePose" in hpp:
    sys.exit("الأنيميشن مضاف من قبل. لا شيء لفعله.")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


# ---- Pillager.hpp: متغير يمزج بين وضع الحمل ووضع الشحن
hpp = replace_once(
    hpp,
    "    float animTime{0.0f};\n",
    "    float animTime{0.0f};\n"
    "    float chargePose{0.0f}; // CROSSBOW_ANIM: 0 = hold pose, 1 = loading pose (smoothed)\n",
    "animTime member",
)

# ---- Pillager.cpp: تحديث المزج كل إطار
cpp = replace_once(
    cpp,
    "    animTime += deltaTime;\n",
    "    animTime += deltaTime;\n"
    "    // CROSSBOW_ANIM: ease into the loading pose when the charge starts and out when it ends.\n"
    "    chargePose += ((crossbowChargeTicks > 0 ? 1.0f : 0.0f) - chargePose) *\n"
    "                  std::min(1.0f, 12.0f * deltaTime);\n",
    "animTime update",
)

# ---- Pillager.cpp: وضع الذراعين والكروسبو في draw
start_marker = "    // A pillager always carries its crossbow up:"
end_marker = "    angles[PillagerModel::CrossbowAim] = pitch + PillagerModel::CrossbowTiltDegrees;\n"
if cpp.count(start_marker) != 1 or cpp.count(end_marker) != 1:
    sys.exit("فشل: لم أجد كتلة وضع الذراعين في Pillager::draw بالشكل المتوقع. لم أعدّل شيئًا.")
begin = cpp.index(start_marker)
finish = cpp.index(end_marker) + len(end_marker)
if finish < begin:
    sys.exit("فشل: ترتيب الكود غير متوقع. لم أعدّل شيئًا.")

NEW_POSE = """    // A pillager always carries its crossbow up: Minecraft's crossbow hold pose (yaw signs
    // flipped for our engine). CROSSBOW_ANIM: while loading, the arms swing into Minecraft's
    // animateCrossbowCharge pose: the right arm lowers across the chest holding the crossbow and
    // the left arm reaches forward as the string is pulled (pull = 0..1 over the 25 ticks).
    const float pitch = dying ? 0.0f : modelHeadPitch();
    const float pose = dying ? 0.0f : chargePose;
    const float pull = std::clamp(static_cast<float>(crossbowChargeTicks) / 25.0f, 0.0f, 1.0f);
    const float holdRightX = -84.3f + pitch;
    const float holdLeftX = -86.0f + pitch;
    const float chargeRightX = -55.6f;
    const float chargeLeftX = -55.6f + (-90.0f + 55.6f) * pull;
    const float chargeLeftYaw = -22.9f + (-48.7f + 22.9f) * pull;
    angles[PillagerModel::RightArm] = holdRightX + (chargeRightX - holdRightX) * pose;
    angles[PillagerModel::LeftArm] = holdLeftX + (chargeLeftX - holdLeftX) * pose;
    yawAngles[PillagerModel::RightArm] = 17.2f + (45.8f - 17.2f) * pose;
    yawAngles[PillagerModel::LeftArm] = -34.4f + (chargeLeftYaw + 34.4f) * pose;
    // The crossbow follows the right arm: pitched around the shoulders (and swung in with the
    // arm while loading), laid flat and pointed forward by the CrossbowTurn node.
    angles[PillagerModel::CrossbowAim] = pitch + PillagerModel::CrossbowTiltDegrees +
                                         (angles[PillagerModel::RightArm] - holdRightX);
    yawAngles[PillagerModel::CrossbowAim] = yawAngles[PillagerModel::RightArm] - 17.2f;
"""
cpp = cpp[:begin] + NEW_POSE + cpp[finish:]

for path, new_text in ((hpp_path, hpp), (cpp_path, cpp)):
    backup = path.with_name(path.name + ".before_crossbow_anim")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(new_text, encoding="utf-8")

print("تم: أنيميشن شحن الكروسبو للمغير.")
print("  أنشئ مغيرًا ووقف أمامه على بعد نحو 8 بلوكات لترى الشحن (25 تِك) ثم الإطلاق.")
