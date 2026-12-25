#!/usr/bin/env python3
"""BOW_ANIM: the bow in the player's hand shows the drawing pictures (items/bow_pulling_0/1/2.png) while the
right mouse button is held, like Minecraft (0 .. 0.65 s first picture, 0.65 .. 0.9 s second, then the third).
Needs apply_player_bow.py applied first.

 * TextureAtlas.hpp: three new UI tiles BowPulling0..2 (appended at the end of the enum) and one shared
   variable `bowHandFrame` (0 = rest, 1..3 = drawing) that main.cpp sets and the hand renderer reads.
 * TextureAtlasLayout.hpp / generate_atlas.py: the icon atlas gets the rows these tiles need; the generator
   puts the three pictures at the tile numbers the enum really has (computed by compiling the enum).
 * TextureAtlas.cpp: the game also copies the three pictures into the icon atlas at start (like the bow).
 * HandRenderer.hpp: the bow's hand tile depends on bowHandFrame (the hand model cache is per tile, so this is safe).
 * main.cpp: the PLAYER_BOW block sets bowHandFrame while drawing.
Run from the project root:   python3 apply_bow_anim.py [--dry-run]
then regenerate the atlas (python3 assets/textures/generate_atlas.py --source-dir assets/textures
--output-dir assets/textures; copy atlas files to build/assets/textures if the game reads them there) and cbuild.
Idempotent (marker BOW_ANIM), backups <file>.before_bow_anim. Nothing is written unless every edit applies."""
import math, re, shutil, subprocess, sys, tempfile
from pathlib import Path

MARK = "BOW_ANIM"
dry = "--dry-run" in sys.argv
FRAMES = [("BowPulling0", "bow_pulling_0.png", "Bow (pulling 0)"),
          ("BowPulling1", "bow_pulling_1.png", "Bow (pulling 1)"),
          ("BowPulling2", "bow_pulling_2.png", "Bow (pulling 2)")]


def die(message):
    sys.exit(f"{MARK}: {message} Nothing changed.")


def find(name, must=None):
    paths = [Path("src") / name] if (Path("src") / name).exists() else \
        [h for h in Path(".").rglob(name) if h.parts[0] not in ("build", "build_asan") and ".before" not in h.name
         and (must is None or must in h.read_text(encoding="utf-8", errors="ignore"))]
    if len(paths) != 1:
        die(f"{name}: expected one file, found {len(paths)} - run from the project root.")
    return paths[0]


def once(text, anchor, label):
    if text.count(anchor) != 1:
        die(f"{label}: anchor found {text.count(anchor)} times (expected 1): {anchor.strip()[:80]!r}")


for pic in ("bow_pulling_0.png", "bow_pulling_1.png", "bow_pulling_2.png"):
    if not Path("assets/textures/items", pic).exists():
        die(f"assets/textures/items/{pic} is missing.")

staged = []   # (path, old, new)

# ---- TextureAtlas.hpp
p = find("TextureAtlas.hpp", "enum class UiTextureTile")
t = p.read_text(encoding="utf-8")
if MARK in t:
    die("already applied.")
m = re.search(r"(enum class UiTextureTile[^{]*\{)(.*?)(\n\};)", t, re.S)
if m is None or not re.search(r"\bBow\b", m.group(2)):
    die("TextureAtlas.hpp: enum UiTextureTile without Bow (apply_player_bow.py first).")
group = m.group(2)
blanked = re.sub(r"//[^\n]*", lambda x: " " * len(x.group(0)), group)
last = list(re.finditer(r"[A-Za-z_]\w*", blanked))[-1]
if not re.match(r"\s*,", blanked[last.end():]):
    group = group[:last.end()] + "," + group[last.end():]
group += "".join(f"\n    {n},   // {MARK}" for n, _, _ in FRAMES)
enum_text = m.group(1) + group + m.group(3)
new_t = (t[:m.start()] + enum_text
         + f"\n\n// {MARK}: which picture the bow in the hand shows: 0 = at rest, 1..3 = being drawn.\n"
           "// main.cpp sets it every frame, HandRenderer reads it.\ninline int bowHandFrame = 0;"
         + t[m.end():])
staged.append((p, t, new_t))

# ---- the real tile numbers (compile the enum)
names = ["Bow"] + [n for n, _, _ in FRAMES]
program = "#include <cstdio>\n" + enum_text + ";\nint main() {\n" + "".join(
    f'    std::printf("{n} %d\\n", static_cast<int>(UiTextureTile::{n}));\n' for n in names) + "}\n"
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / "ui.cpp"
    src.write_text(program)
    build = subprocess.run(["g++", "-std=c++17", str(src), "-o", str(Path(tmp) / "ui")], capture_output=True, text=True)
    if build.returncode != 0:
        die("could not compile the UiTextureTile enum with g++:\n" + build.stderr[:500])
    index = {k: int(v) for k, v in (l.split() for l in subprocess.run(
        [str(Path(tmp) / "ui")], capture_output=True, text=True).stdout.splitlines())}
total = index[FRAMES[-1][0]] + 1
print(f"{MARK}: UI tiles: Bow={index['Bow']}, " + ", ".join(f"{n}={index[n]}" for n, _, _ in FRAMES))

# ---- TextureAtlasLayout.hpp
p = find("TextureAtlasLayout.hpp", "UiRows")
t = p.read_text(encoding="utf-8")
cols = re.search(r"constexpr int UiColumns = (\d+);", t)
rows = re.search(r"constexpr int UiRows = (\d+);", t)
if cols is None or rows is None:
    die("TextureAtlasLayout.hpp: UiColumns / UiRows not found.")
need = math.ceil(total / int(cols.group(1)))
if int(rows.group(1)) < need:
    staged.append((p, t, t.replace(rows.group(0), f"constexpr int UiRows = {need};   // {MARK} (was {rows.group(1)})", 1)))

# ---- TextureAtlas.cpp
p = find("TextureAtlas.cpp", "patchUiAtlas")
t = p.read_text(encoding="utf-8")
a = '        {static_cast<int>(UiTextureTile::Bow), "bow.png"},\n'
once(t, a, "TextureAtlas.cpp (bow icon entry of apply_player_bow.py)")
add = "".join(f'        {{static_cast<int>(UiTextureTile::{n}), "{f}"}},   // {MARK}\n' for n, f, _ in FRAMES)
staged.append((p, t, t.replace(a, a + add, 1)))

# ---- HandRenderer.hpp
p = find("HandRenderer.hpp", "uiTileForItem")
t = p.read_text(encoding="utf-8")
a = "            case CraftItem::Bow: return static_cast<int>(UiTextureTile::Bow);   // PLAYER_BOW\n"
once(t, a, "HandRenderer.hpp (bow case of apply_player_bow.py)")
new = (f"            case CraftItem::Bow:   // PLAYER_BOW / {MARK}: the drawing pictures\n"
       "                switch (bowHandFrame) {\n"
       "                case 1: return static_cast<int>(UiTextureTile::BowPulling0);\n"
       "                case 2: return static_cast<int>(UiTextureTile::BowPulling1);\n"
       "                case 3: return static_cast<int>(UiTextureTile::BowPulling2);\n"
       "                default: return static_cast<int>(UiTextureTile::Bow);\n"
       "                }\n")
staged.append((p, t, t.replace(a, new, 1)))

# ---- main.cpp
p = find("main.cpp", "PLAYER_BOW")
t = p.read_text(encoding="utf-8")
a1 = "            static float bowDrawSeconds = 0.0f;\n"
a2 = "                bowDrawSeconds = std::min(bowDrawSeconds + deltaTime, 1.0f);\n"
once(t, a1, "main.cpp (PLAYER_BOW block)")
once(t, a2, "main.cpp (draw time)")
nt = t.replace(a1, a1 + f"            bowHandFrame = 0;   // {MARK}\n", 1)
nt = nt.replace(a2, a2 + "                bowHandFrame = bowDrawSeconds >= 0.9f ? 3 : (bowDrawSeconds >= 0.65f ? 2 : 1);\n", 1)
staged.append((p, t, nt))

# ---- generate_atlas.py (every usable copy outside build folders)
gens = [g for g in Path(".").rglob("generate_atlas.py") if ".before" not in g.name and "/." not in str(g)
        and not any(part.startswith(("build", "cmake-build")) for part in g.parts)]
done = 0
for g in sorted(gens, key=lambda x: len(x.parts)):
    t = g.read_text(encoding="utf-8")
    s = t.find("PATCHED_UI_TILES = (")
    e = t.find("\n)\n", s) if s >= 0 else -1
    rows = re.search(r"^UI_ROWS = (\d+)([^\n]*)$", t, re.M)
    if s < 0 or e < 0 or rows is None or t.count("PATCHED_UI_TILES = (") != 1:
        print(f"  {g}: skipped (not the current generator)")
        continue
    if '"items/bow_pulling_0.png"' in t:
        print(f"  {g}: already has the pulling pictures")
        continue
    used = {int(x) for x in re.findall(r"^\s*\((\d+),", t[s:e], re.M)}
    if any(index[n] in used for n, _, _ in FRAMES):
        die(f"{g}: one of the UI tile numbers {[index[n] for n, _, _ in FRAMES]} is already used.")
    new = t[:e] + "".join(f'\n    ({index[n]}, "items/{f}", "{label}"),   # {MARK}' for n, f, label in FRAMES) + t[e:]
    gc = re.search(r"^UI_COLUMNS = (\d+)", new, re.M)
    need_py = math.ceil(total / int(gc.group(1))) if gc else need
    if int(rows.group(1)) < need_py:
        new = new.replace(rows.group(0), f"UI_ROWS = {need_py}   # {MARK}{rows.group(2)}", 1)
    staged.append((g, t, new))
    done += 1
if done == 0:
    print(f"{MARK}: WARNING: no generate_atlas.py was updated; the pictures are still copied at game start, but the "
          "icon atlas needs the new rows - send me the generator if the hand shows an empty bow.")

if dry:
    print(f"{MARK}: dry run OK - {len(staged)} file(s) would be patched.")
    sys.exit(0)
for path, old, new in staged:
    backup = path.with_name(path.name + ".before_bow_anim")
    if not backup.exists():
        backup.write_text(old, encoding="utf-8")
    path.write_text(new, encoding="utf-8")
    print(f"  {path}: patched")
print(f"{MARK}: done. Now: python3 assets/textures/generate_atlas.py --source-dir assets/textures "
      "--output-dir assets/textures ; copy the atlas files to build/assets/textures if needed ; cbuild")
