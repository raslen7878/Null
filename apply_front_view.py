#!/usr/bin/env python3
# THIRD_PERSON_FRONT: F5 now cycles first person -> third person (behind) -> third person
# (in front, looking back at you) -> first person, like Minecraft.
#   - the front camera sits up to 4 blocks in front of your eyes (pulled in by walls) and looks back
#   - aiming, block targeting and attacks still come from your eyes; mouse look is unchanged
# Run from the project root:  python3 apply_front_view.py
# Backup: main.cpp.bak_front_view
import os
import shutil
import sys

SKIP_DIRS = {".git", "build", "assets", "decompiled", "node_modules", "__pycache__"}

EDITS = [
    ("declaration",
     "    bool thirdPerson = false; // THIRD_PERSON (F5)\n",
     "    bool thirdPerson = false; // THIRD_PERSON (F5)\n"
     "    bool thirdPersonFront = false; // THIRD_PERSON_FRONT: the camera is in front of the player\n"),
    ("F5 cycle",
     "        if (cameraKeyDown && !cameraKeyWasDown && !inventoryOpen && !craftingOpen &&\n"
     "            !signEditorOpen) {\n"
     "            thirdPerson = !thirdPerson;\n"
     "        }\n",
     "        if (cameraKeyDown && !cameraKeyWasDown && !inventoryOpen && !craftingOpen &&\n"
     "            !signEditorOpen) {\n"
     "            // THIRD_PERSON_FRONT: first person -> behind -> in front -> first person\n"
     "            if (!thirdPerson) {\n"
     "                thirdPerson = true;\n"
     "                thirdPersonFront = false;\n"
     "            } else if (!thirdPersonFront) {\n"
     "                thirdPersonFront = true;\n"
     "            } else {\n"
     "                thirdPerson = false;\n"
     "                thirdPersonFront = false;\n"
     "            }\n"
     "        }\n"),
    ("camera position",
     "                const Vec3 back = camera.forward() * -1.0f;\n",
     "                // THIRD_PERSON_FRONT: in front of the player when the front view is on.\n"
     "                const Vec3 back = camera.forward() * (thirdPersonFront ? 1.0f : -1.0f);\n"),
    ("view matrix",
     "                              Mat4::lookAt(viewEye, viewEye + camera.forward(), {0.0f, 1.0f, 0.0f});\n",
     "                              Mat4::lookAt(viewEye,\n"
     "                                           thirdPersonFront ? viewEye - camera.forward()\n"
     "                                                            : viewEye + camera.forward(),\n"
     "                                           {0.0f, 1.0f, 0.0f});\n"),
    ("debug text",
     "                    \"Camera: %s   Night vision: %s\", thirdPerson ? \"third person\" : \"first person\",\n",
     "                    \"Camera: %s   Night vision: %s\",\n"
     "                    thirdPerson ? (thirdPersonFront ? \"third person (front)\" : \"third person\")\n"
     "                                : \"first person\",\n"),
]

hits = []
for folder, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    if "main.cpp" in files:
        path = os.path.join(folder, "main.cpp")
        if "THIRD_PERSON (F5)" in open(path, encoding="utf-8").read():
            hits.append(path)
if len(hits) != 1:
    print("ERROR: expected exactly one main.cpp with the THIRD_PERSON (F5) code, found", hits)
    sys.exit(1)
path = hits[0]
text = open(path, encoding="utf-8").read()
if "thirdPersonFront" in text:
    print("already patched:", path)
    sys.exit(0)
for label, old, new in EDITS:
    if text.count(old) != 1:
        print("ERROR: anchor '%s' not found exactly once. Nothing was changed." % label)
        sys.exit(1)
    text = text.replace(old, new)
shutil.copy2(path, path + ".bak_front_view")
open(path, "w", encoding="utf-8", newline="\n").write(text)
print("patched", path)
print("Rebuild, then press F5 once (behind), twice (in front), three times (first person).")
