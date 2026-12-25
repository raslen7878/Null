#!/usr/bin/env python3
"""
Furnace fix #2 (run from the project root, after apply_furnace.py):
  * SoundManager.cpp: furnace blocks get the stone break/step sounds (fixes the -Wswitch warning)
  * BlockInteraction.cpp: a lit furnace shows the normal furnace break particles
Backups: <file>.before_furnace_fix2. All-or-nothing.
"""
import shutil
import sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
EDITS = {
    "src/SoundManager.cpp": [(
"""    case Block::Bedrock:
    case Block::Deepslate:
        category = SoundCategory::Stone;""",
"""    case Block::Bedrock:
    case Block::Deepslate:
    case Block::Furnace:
    case Block::LitFurnace:
        category = SoundCategory::Stone;""")],
    "src/BlockInteraction.cpp": [(
"""    particles.spawnBurst(actual, {""",
"""    particles.spawnBurst(actual == Block::LitFurnace ? Block::Furnace : actual, {""")],
}

texts = {}
for name, edits in EDITS.items():
    path = root / name
    if not path.is_file():
        sys.exit(f"ERROR: {path} not found (run from the project root)")
    text = path.read_text(encoding="utf-8")
    for old, new in edits:
        if text.count(old) != 1:
            sys.exit(f"ERROR: in {name} an anchor matched {text.count(old)} times:\n{old[:120]}\n"
                     "Nothing was changed.")
        text = text.replace(old, new)
    texts[name] = text
for name, text in texts.items():
    path = root / name
    shutil.copy2(path, str(path) + ".before_furnace_fix2")
    path.write_text(text, encoding="utf-8")
    print("patched", path)
