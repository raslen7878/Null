#!/usr/bin/env python3
"""apply_thunder_player.py - ضربة برق نادرة جدًا على اللاعب (1 من كل مليون ضربة).

إذا ضرب البرق اللاعب وهو مكشوف للسماء: يأخذ 5 ضرر، ويشتعل 8 ثوانٍ
(إلا مع مقاومة النار)، وتومض السماء بأقصى قوة. إن كان تحت سقف يضرب البرق السقف.

لتجربته بسرعة غيّر الرقم PlayerStrikeOdds في main.cpp إلى 1 مؤقتًا
(كل ضربة ستصيبك) ثم أعده إلى 1000000.

يحتاج أن يكون apply_thunder.py مطبّقًا قبله.
الاستخدام:  python3 apply_thunder_player.py [src/main.cpp]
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
if "LIGHTNING_PLAYER" in text:
    sys.exit("الباتش مطبّق من قبل. لا شيء لفعله.")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


# 1) اختيار هل هذه الضربة هي النادرة التي تصيب اللاعب
text = replace_once(
    text,
    "                        const float distance = 8.0f + unit() * 40.0f;\n",
    """                        // LIGHTNING_PLAYER: a very rare strike lands on the player.
                        static std::mt19937 playerStrikeRandom{std::random_device{}()};
                        constexpr int PlayerStrikeOdds = 1000000; // 1 in a million strikes
                        const bool strikesPlayer =
                            std::uniform_int_distribution<int>(0, PlayerStrikeOdds - 1)(
                                playerStrikeRandom) == 0;
                        const float distance = strikesPlayer ? 0.0f : 8.0f + unit() * 40.0f;
""",
    "strike distance",
)

# 2) الضرر والاشتعال عند الإصابة الفعلية (اللاعب مكشوف للسماء)
text = replace_once(
    text,
    "0.55f + 0.45f * nearness);\n",
    """0.55f + 0.45f * nearness);
                            // LIGHTNING_PLAYER: it only hits the player if nothing is above.
                            if (strikesPlayer &&
                                strikeY <= static_cast<int>(std::floor(eye.y)) + 1) {
                                worldLightningFlash = 1.0f;
                                if (!statusEffects.fireImmune()) {
                                    if (survival.damage(5.0f, inventory))
                                        soundManager.playGlobalSound(MobSound::PlayerHurt);
                                    fireBurnTimer = std::max(fireBurnTimer, 8.0f);
                                }
                            }
""",
    "strike flash",
)

backup = target.with_name(target.name + ".before_thunder_player")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(text, encoding="utf-8")
print(f"تم: ضربة البرق النادرة على اللاعب مضافة في {target}")
