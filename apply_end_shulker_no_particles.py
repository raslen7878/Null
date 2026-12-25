#!/usr/bin/env python3
"""apply_end_shulker_no_particles.py - no particle burst when you hit a shulker.

    python3 apply_end_shulker_no_particles.py

Hitting a shulker still hurts it (flash, sound, flinch) but no longer throws the burst of particles.
(The small burst when you knock a bullet out of the air is not touched.)
Patches end/EndGame.cpp (backup: EndGame.cpp.before_end_shulker_no_particles).
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
path = ROOT / "end" / "EndGame.cpp"

OLD = '''                if (breakButtonDown && aimedShell->damage(3.0f)) {
                    const ed::Vec3 spot{eye.x + viewDirection.x * shellDistance,
                                        eye.y + viewDirection.y * shellDistance,
                                        eye.z + viewDirection.z * shellDistance};
                    spawnBurst(bursts, spot, ++explosionCounter, 10U);
                }
'''
NEW = '''                if (breakButtonDown) aimedShell->damage(3.0f);
'''

text = path.read_text(encoding="utf-8")
if text.count(OLD) != 1:
    raise SystemExit("the shulker hit code was not found (already patched, or the shulker is not installed)")
backup = path.with_name(path.name + ".before_end_shulker_no_particles")
if not backup.exists():
    shutil.copy2(path, backup)
path.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
print(f"patched {path}")
