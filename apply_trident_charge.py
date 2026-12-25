#!/usr/bin/env python3
"""REDSTONE_TRIDENT_CHARGE: pose while charging a trident (right mouse held).
 - 3rd person (F5 back/front): the right arm goes up over the head, the trident turned forward.
 - 1st person: the trident is lifted and pulled back a little.
Edits src/main.cpp, src/PlayerAvatar.hpp, src/PlayerAvatar.cpp, src/HandRenderer.hpp, src/DroppedItems.cpp.
Needs apply_trident_item.py, apply_trident_hand.py and apply_trident_thirdperson.py applied first.
Run from the project root.  --dry-run supported."""
import argparse, pathlib, re, sys

MARK = "REDSTONE_TRIDENT_CHARGE"
ap = argparse.ArgumentParser()
ap.add_argument("--dry-run", action="store_true")
DRY = ap.parse_args().dry_run

names = ["main.cpp", "PlayerAvatar.hpp", "PlayerAvatar.cpp", "HandRenderer.hpp", "DroppedItems.cpp"]
paths = {n: pathlib.Path("src") / n for n in names}
for n, p in paths.items():
    if not p.exists():
        print(f"{MARK}: nothing changed. {p} not found (run from the project root)."); sys.exit(1)
old = {n: p.read_text(encoding="utf-8") for n, p in paths.items()}
if all(MARK in old[n] for n in names):
    print(f"{MARK}: already applied, nothing to do."); sys.exit(0)
if any(MARK in old[n] for n in names):
    print(f"{MARK}: nothing changed. applied in only some files - restore the .before_tridentcharge backups first."); sys.exit(1)
new = dict(old)


def sub1(name, pattern, repl, what, flags=re.M):
    found = list(re.finditer(pattern, new[name], flags))
    if len(found) != 1:
        print(f"{MARK}: nothing changed. anchor '{what}' found {len(found)} times in {name} (expected 1).")
        sys.exit(1)
    m = found[0]
    new[name] = new[name][:m.start()] + repl(m) + new[name][m.end():]


# ---- main.cpp: the charge becomes a global, the avatar and the hand read it
sub1("main.cpp", r"^int main\(", lambda m: f"static float g_tridentChargeSeconds = 0.0f; // {MARK}\n\n" + m.group(0), "int main(")
sub1("main.cpp", r"^([ \t]*)static float tridentChargeSeconds = 0\.0f;",
     lambda m: f"{m.group(1)}float& tridentChargeSeconds = g_tridentChargeSeconds; // {MARK}", "static charge")
sub1("main.cpp", r"^([ \t]*)playerAvatar\.setBowDrawn\(bowHandFrame != 0\);[^\n]*\n",
     lambda m: m.group(0) + f"{m.group(1)}playerAvatar.setTridentRaised(g_tridentChargeSeconds > 0.12f); // {MARK}\n", "setBowDrawn")
sub1("main.cpp", r"^([ \t]*)bowHandFrame\); // BOW_PULLING",
     lambda m: f"{m.group(1)}(g_tridentChargeSeconds > 0.12f ? 9 : bowHandFrame)); // BOW_PULLING, {MARK}: 9 = trident raised", "BOW_PULLING")
# hand renderer: the value is copied once per frame right before the first-person draw calls
cnt = len(re.findall(r"^[ \t]*handRenderer\.draw\(inventory\.selectedStack\(\)", new["main.cpp"], re.M))
if cnt < 1:
    print(f"{MARK}: nothing changed. handRenderer.draw call not found in main.cpp."); sys.exit(1)
new["main.cpp"] = re.sub(r"^([ \t]*)(handRenderer\.draw\(inventory\.selectedStack\(\))",
                         lambda m: f"{m.group(1)}HandRenderer::TridentCharge = std::min(1.0f, g_tridentChargeSeconds / 0.5f); // {MARK}\n{m.group(1)}{m.group(2)}",
                         new["main.cpp"], flags=re.M)

# ---- PlayerAvatar
sub1("PlayerAvatar.hpp", r"^([ \t]*)// DEATH: the body falls over while dead[^\n]*\n",
     lambda m: f"{m.group(1)}// {MARK}: right arm raised while a trident is charged (call every frame).\n"
               f"{m.group(1)}void setTridentRaised(bool value) {{\n{m.group(1)}    tridentRaised = value;\n{m.group(1)}}}\n" + m.group(0), "DEATH setter")
sub1("PlayerAvatar.hpp", r"^([ \t]*)float bowBlend\{0\.0f\};\n",
     lambda m: m.group(0) + f"{m.group(1)}bool tridentRaised{{false}}; // {MARK}\n{m.group(1)}float tridentBlend{{0.0f}};\n", "bowBlend member")
sub1("PlayerAvatar.cpp", r"^([ \t]*)// ---- DEATH: seconds since the player died",
     lambda m: (f"{m.group(1)}// {MARK}: HumanoidModel THROW_TRIDENT, the right arm goes straight up (xRot = pitch / 2 - pi).\n"
                f"{m.group(1)}tridentBlend += ((tridentRaised && !swimming ? 1.0f : 0.0f) - tridentBlend) * std::min(1.0f, dt * 15.0f);\n"
                f"{m.group(1)}if (tridentBlend > 0.001f) {{\n"
                f"{m.group(1)}    const float up = -180.0f - pitch * 0.5f;\n"
                f"{m.group(1)}    angles[2] += (up - angles[2]) * tridentBlend;\n"
                f"{m.group(1)}    yawAngles[2] += (yawAngles[0] - yawAngles[2]) * tridentBlend;\n"
                f"{m.group(1)}    rollAngles[2] *= 1.0f - tridentBlend;\n"
                f"{m.group(1)}}}\n\n") + m.group(0), "DEATH block")

# ---- HandRenderer: lift and pull back
sub1("HandRenderer.hpp", r"^([ \t]*)static inline bool TridentTextureReady\{false\};\n",
     lambda m: m.group(0) + f"{m.group(1)}static inline float TridentCharge{{0.0f}}; // {MARK}: 0..1\n", "TridentTextureReady")
sub1("HandRenderer.hpp", r"appendHeldTrident\(call\.vertices, call\.model\);",
     lambda m: f"appendHeldTrident(call.vertices, translationMatrix({{0.0f, 0.2f * TridentCharge, 0.25f * TridentCharge}}) * call.model); // {MARK}",
     "appendHeldTrident call")

# ---- DroppedItems: raised arm -> the trident is turned 180 degrees so its prongs still look forward
sub1("DroppedItems.cpp", r"armModel \* tridentToArm \* rotationXMatrix\(TridentTilt\)",
     lambda m: f"armModel * tridentToArm * rotationXMatrix(TridentTilt + (bowFrame == 9 ? 180.0f : 0.0f)) /* {MARK} */", "trident pose")

if DRY:
    print(f"{MARK}: dry-run OK."); sys.exit(0)
for n in names:
    if new[n] != old[n]:
        b = paths[n].parent / (paths[n].name + ".before_tridentcharge")
        if not b.exists():
            b.write_text(old[n], encoding="utf-8")
        paths[n].write_text(new[n], encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
