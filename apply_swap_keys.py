#!/usr/bin/env python3
"""apply_swap_keys.py - frees the keys I and N and moves two mobs onto them.

Usage: python3 apply_swap_keys.py [project_root]

  * REMOVES the thunderstorm debug key (I)
  * REMOVES the wolf debug spawn key (N)
  * silverfish spawn key  J -> N   (the endermite stays on ;)
  * cat spawn key         X -> I   (when the cat is already installed; otherwise run
                                    apply_cat.py AFTER this script: it picks I by itself)
Backup: main.cpp.bak_swap_keys.  Nothing is written unless every step matches.
"""
import os
import re
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
PATH = os.path.join(ROOT, "src", "main.cpp")
if not os.path.exists(PATH):
    sys.exit(f"ERROR: {PATH} not found (run this from the project root)")
if os.path.exists(PATH + ".bak_swap_keys"):
    sys.exit("Already applied (main.cpp.bak_swap_keys exists). Nothing changed.")

BLOCKS = {
    'storm': '        // THUNDERSTORM_KEY: I forces a thunderstorm (press again to clear the weather).\n        {\n            static bool stormKeyWasDown = false;\n            const bool stormKeyDown = glfwGetKey(window, GLFW_KEY_I) == GLFW_PRESS;\n            if (stormKeyDown && !stormKeyWasDown && !typingSearch && !inventoryOpen &&\n                !craftingOpen) {\n                debugWeatherRequest = worldThunderIntensity > 0.2f ? 2 : 1;\n            }\n            stormKeyWasDown = stormKeyDown;\n        }\n',
    'wolf': '        const bool spawnWolfKeyDown = glfwGetKey(window, GLFW_KEY_N) == GLFW_PRESS;\n        if (spawnWolfKeyDown && !spawnWolfKeyWasDown && hasTarget && !inventoryOpen &&\n            !craftingOpen && !signEditorOpen) {\n            entityManager.spawn(std::make_unique<Wolf>(spawnPoint()));\n        }\n        spawnWolfKeyWasDown = spawnWolfKeyDown;\n',
    'wolf_decl': '        static bool spawnWolfKeyWasDown = false;\n',
}

text = open(PATH, encoding="utf-8").read()

# ---- 1. remove the old users of I and N
for name in ("storm", "wolf", "wolf_decl"):
    old = BLOCKS[name]
    if text.count(old) != 1:
        sys.exit(f"ERROR: block '{name}' found {text.count(old)} times (expected 1) - main.cpp "
                 "differs from the version I read. Nothing was changed.")
    text = text.replace(old, "")
    print("removed", name)
for key in ("I", "N"):
    if re.search(r"GLFW_KEY_" + key + r"\b", text):
        sys.exit(f"ERROR: GLFW_KEY_{key} is still used somewhere else in main.cpp. Nothing changed.")

# ---- 2. silverfish J -> N
pairs = [
    ("// SILVERFISH: J spawns a silverfish", "// SILVERFISH: N spawns a silverfish"),
    ("const bool spawnSilverfishKeyDown = glfwGetKey(window, GLFW_KEY_J) == GLFW_PRESS;",
     "const bool spawnSilverfishKeyDown = glfwGetKey(window, GLFW_KEY_N) == GLFW_PRESS;"),
]
silverfish_ok = all(text.count(old) == 1 for old, _ in pairs)
if silverfish_ok:
    for old, new in pairs:
        text = text.replace(old, new)
    print("moved  silverfish -> N")
else:
    print("skip   silverfish: its key is not J (already moved, or not installed)")

# ---- 3. cat -> I (only when the cat is installed)
cat_line = re.compile(r"(const bool spawnCatKeyDown = glfwGetKey\(window, GLFW_KEY_)([A-Z0-9_]+)(\) == GLFW_PRESS;)")
if len(cat_line.findall(text)) == 1:
    text = cat_line.sub(lambda m: m.group(1) + "I" + m.group(3), text)
    text = re.sub(r"// CAT: [A-Z0-9_]+ spawns a cat", "// CAT: I spawns a cat", text)
    print("moved  cat -> I")
else:
    print("skip   cat: not installed yet - run apply_cat.py now, it will use I")

shutil.copy2(PATH, PATH + ".bak_swap_keys")
open(PATH, "w", encoding="utf-8", newline="\n").write(text)
print("patched", PATH)
print("\nKeys now: N = silverfish, ; = endermite, V = iron golem, I = cat. "
      "Free again: J (and the old wolf / storm functions are gone).")
