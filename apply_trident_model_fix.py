#!/usr/bin/env python3
"""REDSTONE_TRIDENT_MODEL_FIX: "OpenGL could not upload texture atlas '.../trident.png'".
The trident model is created in the middle of a frame (first throw). createTexture() ends with glGetError(),
which then reports an OLD error left by some earlier call of the frame, so a perfectly good texture is thrown away.
Fix: drain the GL error queue right before the SkinModel is created (the other models load at start-up, when the
queue is clean). Only Arrow.cpp changes.
Run from the project root:  python3 apply_trident_model_fix.py [--dry-run]
Backup: Arrow.cpp.before_tridentfix."""
import sys
from pathlib import Path

MARK = "REDSTONE_TRIDENT_MODEL_FIX"
DRY = "--dry-run" in sys.argv
hits = [p for p in (Path.cwd() / "src").rglob("Arrow.cpp") if ".before" not in p.name]
if len(hits) != 1:
    print(f"{MARK}: nothing changed. Arrow.cpp found {len(hits)} times under src/ (expected 1). Run from the project root.")
    sys.exit(1)
p = hits[0]
t = p.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied.")
    sys.exit(0)
anchor = '        auto model = std::make_unique<SkinModel>(path, parts, 1.0f / 16.0f);\n'
if "REDSTONE_TRIDENT_MODEL" not in t or t.count(anchor) != 1:
    print(f"{MARK}: nothing changed. anchor 'make_unique<SkinModel>' found {t.count(anchor)} times "
          "(expected 1); apply_trident_model.py must be applied first.")
    sys.exit(1)
new = t.replace(anchor,
                f"        while (glGetError() != GL_NO_ERROR) {{ // {MARK}: forget old errors of this frame\n"
                "        }\n" + anchor)
if DRY:
    print(f"{MARK}: dry-run OK.")
    sys.exit(0)
(p.parent / (p.name + ".before_tridentfix")).write_text(t, encoding="utf-8")
p.write_text(new, encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
