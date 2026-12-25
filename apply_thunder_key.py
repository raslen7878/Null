#!/usr/bin/env python3
"""apply_thunder_key.py - مفتاح I لتشغيل العاصفة الرعدية فورًا (واضغطه ثانية لإيقافها).

يحتاج أن يكون apply_thunder.py مطبّقًا قبله.
الاستخدام:  python3 apply_thunder_key.py [src/main.cpp]
"""
import shutil
import sys
from pathlib import Path

target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("src/main.cpp")
if not target.exists():
    sys.exit(f"لم أجد الملف: {target}")
text = target.read_text(encoding="utf-8")

if "THUNDERSTORM" not in text:
    sys.exit("طبّق apply_thunder.py أولًا.")
if "THUNDERSTORM_KEY" in text:
    sys.exit("المفتاح مضاف من قبل. لا شيء لفعله.")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


# 1) متغير عام يحمل الطلب: 0 لا شيء، 1 عاصفة، 2 إيقاف
text = replace_once(
    text,
    "float worldLightningFlash = 0.0f;   // THUNDERSTORM: sky flash after a strike\n",
    "float worldLightningFlash = 0.0f;   // THUNDERSTORM: sky flash after a strike\n"
    "int debugWeatherRequest = 0;        // THUNDERSTORM_KEY: 1 = force a storm, 2 = clear weather\n",
    "global lightning flash",
)

# 2) قراءة المفتاح I
KEY_CODE = """        setNightKeyWasDown = setNightKeyDown;
        // THUNDERSTORM_KEY: I forces a thunderstorm (press again to clear the weather).
        {
            static bool stormKeyWasDown = false;
            const bool stormKeyDown = glfwGetKey(window, GLFW_KEY_I) == GLFW_PRESS;
            if (stormKeyDown && !stormKeyWasDown && !typingSearch && !inventoryOpen &&
                !craftingOpen) {
                debugWeatherRequest = worldThunderIntensity > 0.2f ? 2 : 1;
            }
            stormKeyWasDown = stormKeyDown;
        }
"""
text = replace_once(
    text, "        setNightKeyWasDown = setNightKeyDown;\n", KEY_CODE, "F8 night key"
)

# 3) تنفيذ الطلب داخل منطق العاصفة
APPLY_CODE = """                // THUNDERSTORM_KEY: apply the request made with the I key.
                if (debugWeatherRequest != 0) {
                    if (debugWeatherRequest == 1) {
                        snowing = true;
                        weatherTimer = 150.0f;
                        snowIntensity = std::max(snowIntensity, 0.8f);
                        stormFront = true;
                        lightningTimer = 2.0f;
                    } else {
                        snowing = false;
                        weatherTimer = 150.0f;
                        stormFront = false;
                    }
                    lastSnowing = snowing;
                    debugWeatherRequest = 0;
                }
                if (snowing != lastSnowing) {
"""
text = replace_once(
    text, "                if (snowing != lastSnowing) {\n", APPLY_CODE, "storm change detect"
)

backup = target.with_name(target.name + ".before_thunder_key")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(text, encoding="utf-8")
print(f"تم: المفتاح I يشغّل/يوقف العاصفة في {target}")
print("ملاحظة: العاصفة تظهر في البيومات غير الباردة فقط (في الثلج يتساقط ثلج بدل المطر).")
