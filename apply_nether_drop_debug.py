#!/usr/bin/env python3
"""NETHER_DROP_DEBUG: temporary diagnostic. While you are in the Nether it prints (once per second) how many nether
drops exist and where the first ones are, plus any OpenGL error after drawing them. Remove with --undo
(or restore src/main.cpp.before_nether_drop_debug). Options: --dry-run, --undo. Run from the project root."""
import sys
from pathlib import Path

MARK = "NETHER_DROP_DEBUG"
ANCHOR = ("                    droppedItems.draw(program, projection, view, textureAtlas, uiAtlas, true);\n")
ADD = f'''                    // {MARK}
                    {{
                        static double lastReport = 0.0;
                        const double now = glfwGetTime();
                        int count = 0;
                        for (const DroppedItem& d : droppedItems.items()) if (d.netherDimension) ++count;
                        const GLenum error = glGetError();
                        if (now - lastReport > 1.0 && (count > 0 || error != GL_NO_ERROR)) {{
                            lastReport = now;
                            std::cerr << "[{MARK}] nether drops=" << count << " glError=" << error;
                            int shown = 0;
                            for (const DroppedItem& d : droppedItems.items()) {{
                                if (!d.netherDimension || shown++ >= 3) continue;
                                std::cerr << "  [type=" << static_cast<int>(d.type) << " craft="
                                          << static_cast<int>(d.craftItem) << " pos=" << d.position.x << ","
                                          << d.position.y << "," << d.position.z << " grounded=" << d.grounded << "]";
                            }}
                            std::cerr << "\\n";
                        }}
                    }}
'''
root = Path.cwd()
p = root / "src" / "main.cpp"
if not p.exists():
    sys.exit(f"{MARK}: src/main.cpp not found - run from the project root. Nothing changed.")
t = p.read_text(encoding="utf-8")
undo = "--undo" in sys.argv
if undo:
    if MARK not in t:
        sys.exit(f"{MARK}: not applied.")
    s = t.index(f"                    // {MARK}\n")
    e = t.index("\n                    }\n", t.index("std::cerr << \"\\n\";", s)) + len("\n                    }\n")
    t = t[:s] + t[e:]
elif MARK in t:
    sys.exit(f"{MARK}: already applied.")
else:
    if t.count(ANCHOR) != 1:
        sys.exit(f"{MARK}: anchor found {t.count(ANCHOR)} times (expected 1). Nothing changed. Send me main.cpp.")
    t = t.replace(ANCHOR, ANCHOR + ADD)
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK")
    sys.exit(0)
b = p.with_name("main.cpp.before_nether_drop_debug")
if not b.exists():
    b.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
p.write_text(t, encoding="utf-8")
print(f"{MARK}: {'removed' if undo else 'applied'}. Rebuild: cbuild")
