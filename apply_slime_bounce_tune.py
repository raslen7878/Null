#!/usr/bin/env python3
"""Changes how high the player bounces on a slime block (after apply_slime_block_physics.py).

    python3 apply_slime_bounce_tune.py            # 0.95 (default)
    python3 apply_slime_bounce_tune.py 1.05       # any factor; the bounce speed = fall speed * factor
Height grows with the square of the factor: 0.8 = 64% of the fall height, 0.95 = 90%, 1.0 = the same height,
above 1.0 = higher than you fell from (it keeps growing). Safe to run again. Backup: Player.cpp.before_bounce_tune
"""
import re
import sys
from pathlib import Path

factor = float(sys.argv[1]) if len(sys.argv) > 1 else 0.95
if not 0.3 <= factor <= 1.3:
    sys.exit("The factor must be between 0.3 and 1.3")
path = Path("src/Player.cpp")
if not path.exists():
    sys.exit("src/Player.cpp not found - run from the project root")
text = path.read_text(encoding="utf-8")
pattern = r"movementVelocity\.y = impactSpeed \* [0-9.]+f;(   // the bounce)"
if len(re.findall(pattern, text)) != 1:
    sys.exit("Bounce line not found: run apply_slime_block_physics.py first")
backup = path.with_name(path.name + ".before_bounce_tune")
if not backup.exists():
    backup.write_text(text, encoding="utf-8")
path.write_text(re.sub(pattern, lambda m: f"movementVelocity.y = impactSpeed * {factor:g}f;{m.group(1)}", text), encoding="utf-8")
print(f"Bounce factor is now {factor:g}. Rebuild: cmake --build build")
