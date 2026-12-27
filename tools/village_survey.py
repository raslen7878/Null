#!/usr/bin/env python3
"""village_survey.py - what the village pieces look like, before a village generator is written.

    python3 tools/village_survey.py                       (from the project root; needs tools/convert_structures.py)
    python3 tools/village_survey.py > village_survey.txt  (then send the file)

For every village biome it prints
  * the folders (houses, streets, town_centers, terminators, villagers, decor, trees ...): how many
    pieces, the smallest and the biggest size, the jigsaw blocks per piece
  * every jigsaw pool the pieces point to, with the jigsaw names / targets / joints, and whether a
    folder with the same name exists (the pools of Minecraft are not in the project, the folders are)
  * the starting pieces (town_centers) with their jigsaws
Reads files only.
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import convert_structures as c  # noqa: E402

ROOT = c.ROOT
VILLAGE = ROOT / "structers" / "overworld" / "village"
if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
    VILLAGE = Path(sys.argv[1])


def orientation_class(front):
    return "vertical" if front in ("up", "down") else "horizontal"


def main():
    if not VILLAGE.is_dir():
        sys.exit(f"ERROR: {VILLAGE} not found")
    pieces = {}   # path -> Piece
    for path in sorted(VILLAGE.rglob("*.nbt")):
        try:
            pieces[path] = c.Piece(path)
        except Exception as exc:
            print(f"could not read {path}: {exc}")
    print(f"{len(pieces)} village pieces under {VILLAGE}\n")

    folders = defaultdict(list)
    for path, piece in pieces.items():
        folders[path.parent.relative_to(VILLAGE).as_posix()].append(piece)
    existing = set(folders)

    print("== folders ==")
    for folder in sorted(folders):
        items = folders[folder]
        sizes = [p.size for p in items]
        jig = [len(p.jigsaws) for p in items]
        low = tuple(min(s[i] for s in sizes) for i in range(3))
        high = tuple(max(s[i] for s in sizes) for i in range(3))
        print(f"  {folder:34} {len(items):3} pieces  size {low[0]}x{low[1]}x{low[2]} .. {high[0]}x{high[1]}x{high[2]}"
              f"  jigsaws/piece {min(jig)}..{max(jig)}")

    print("\n== jigsaw pools (pool -> how the jigsaws that point to it look) ==")
    pools = defaultdict(Counter)
    for path, piece in pieces.items():
        for j in piece.jigsaws:
            key = (j["name"] or "-", j["target"] or "-", orientation_class(j["front"]), j["pool"] != "")
            pools[j["pool"] or "(no pool)"][key] += 1
    for pool in sorted(pools):
        folder = pool.replace("village/", "", 1) if pool.startswith("village/") else pool
        exists = "folder exists" if folder in existing else ("empty pool" if pool.endswith("empty") else "NO FOLDER")
        total = sum(pools[pool].values())
        print(f"  {pool:44} {total:4} jigsaws  [{exists}]")
        for (name, target, kind, _), count in pools[pool].most_common(4):
            print(f"        name={name:28} target={target:28} {kind:10} x{count}")

    print("\n== the jigsaws of every piece in the start folders and in 'streets' (first 3 pieces each) ==")
    for folder in sorted(folders):
        if not (folder.endswith("town_centers") or folder.endswith("streets") or folder.endswith("terminators")):
            continue
        for piece in folders[folder][:3]:
            print(f"  {folder}/{piece.name}: size {piece.size}")
            for j in piece.jigsaws:
                print(f"      at {j['pos']} {j['front']}_{j['top']}  pool={j['pool']}  name={j['name']}  "
                      f"target={j['target']}  final={j['final']}")

    print("\n== the blocks the pieces use most ==")
    names = Counter()
    for piece in pieces.values():
        for name, props in piece.cells.values():
            names[name] += 1
    print("  most used:", ", ".join(f"{n} {k}" for n, k in names.most_common(14)))


if __name__ == "__main__":
    main()
