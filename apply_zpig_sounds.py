#!/usr/bin/env python3
"""Uses the zpig*.ogg files for the Zombified Piglin. Run from the project root,
after apply_zombified_piglin.py:   python3 apply_zpig_sounds.py
"""
import re
import sys
from pathlib import Path

path = Path("nether/NetherSound.cpp")
if not path.exists():
    sys.exit("شغّل السكربت من مجلد المشروع.")
original = text = path.read_text(encoding="utf-8")
if '"zpig"' in text:
    sys.exit("مطبّق من قبل، لا شيء للتغيير.")

for sound, prefix in (("Idle", "zpig"), ("Angry", "zpigangry"),
                      ("Hurt", "zpighurt"), ("Death", "zpigdeath")):
    pattern = (r"(\{EntityType::ZombifiedPiglin,\s*MobSound::" + sound +
               r',\s*"zombified_piglin",\s*)"' + sound.lower() + '"')
    text, count = re.subn(pattern, lambda m: m.group(1) + f'"{prefix}"', text, count=1)
    if count != 1:
        sys.exit("طبّق apply_zombified_piglin.py أولاً - لم يتغير أي شيء.")

# "zpig" alone means the idle files zpig1.ogg ... and not zpigangry / zpighurt / zpigdeath.
text, count = re.subn(
    r'(&&\s*entry\.path\(\)\.extension\(\)\s*==\s*"\.ogg")',
    lambda m: m.group(1) + '\n            && (prefix != "zpig" || (name[4] >= \'0\' && name[4] <= \'9\'))',
    text, count=1)
if count != 1:
    sys.exit("لم أجد موضع تحميل الأصوات - لم يتغير أي شيء.")

Path(str(path) + ".bak_zsound").write_text(original, encoding="utf-8")
path.write_text(text, encoding="utf-8")
print("تم. ضع ملفات zpig*.ogg في:\n  nether/assets/audio/entity/zombified_piglin/\nثم نفّذ: cbuild")
