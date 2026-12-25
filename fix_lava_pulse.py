#!/usr/bin/env python3
"""LAVA_PULSE: removes the brightness "pulse" of animated lava.
The lava_still strip gets darker for ~half the loop and then snaps back to bright. This script rebuilds
lava_still_frames.bin / lava_flow_frames.bin so every frame has the same average brightness.
Run from the project root. Options: --dry-run. Needs Pillow. Safe to rerun (it just regenerates)."""
import sys, warnings
warnings.filterwarnings("ignore")
from pathlib import Path

MARK = "LAVA_PULSE"
TILE, PAD, SUBSTEPS, STEP_MS = 16, 2, 4, 25


def find_root():
    for c in (Path.cwd(), Path(__file__).resolve().parent):
        if (c / "src" / "main.cpp").exists():
            return c
    sys.exit(f"{MARK}: nothing changed. src/main.cpp not found - run from the project root.")


def find_png(root, name):
    cands = [root / "assets" / "textures" / "blocks" / name, root / "nether" / "assets" / "textures" / "blocks" / name]
    cands += [h for h in root.rglob(name) if not any(p.startswith("build") for p in h.parts)]
    return next((c for c in cands if c.exists()), None)


def make_cells(strip_path, frame_size, Image):
    strip = Image.open(strip_path).convert("RGBA")
    if strip.width != frame_size or strip.height % frame_size != 0:
        raise ValueError(f"{strip_path.name}: expected a {frame_size}-wide strip, got {strip.size}")
    count = strip.height // frame_size
    frames = [strip.crop((0, i * frame_size, frame_size, (i + 1) * frame_size)).resize((TILE, TILE), Image.NEAREST)
              for i in range(count)]

    def mean(img):
        px = list(img.getdata())
        return sum(0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2] for p in px) / len(px)

    target = sum(mean(f) for f in frames) / count
    fixed = []
    for f in frames:
        k = target / max(mean(f), 1e-3)
        data = [(min(255, round(p[0] * k)), min(255, round(p[1] * k)), min(255, round(p[2] * k)), p[3])
                for p in f.getdata()]
        g = Image.new("RGBA", f.size)
        g.putdata(data)
        fixed.append(g)
    # a second pass: scaling can clip, so re-measure and report
    spread = max(mean(f) for f in fixed) - min(mean(f) for f in fixed)
    cells = []
    for i in range(count):
        a, b = fixed[i], fixed[(i + 1) % count]
        for k in range(SUBSTEPS):
            blended = Image.blend(a, b, k / SUBSTEPS)
            cell = Image.new("RGBA", (TILE + 2 * PAD, TILE + 2 * PAD))
            px, bp = cell.load(), blended.load()
            for y in range(-PAD, TILE + PAD):
                for x in range(-PAD, TILE + PAD):
                    px[x + PAD, y + PAD] = bp[min(max(x, 0), TILE - 1), min(max(y, 0), TILE - 1)]
            cells.append(cell.tobytes())
    return fixed[0], b"".join(cells), spread


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    try:
        from PIL import Image
    except ImportError:
        sys.exit(f"{MARK}: nothing changed. Pillow is missing.")
    still, flow = find_png(root, "lava_still.png"), find_png(root, "lava_flow.png")
    if still is None or flow is None:
        sys.exit(f"{MARK}: nothing changed. lava_still.png / lava_flow.png not found.")
    dirs = {h.parent for h in root.rglob("water_flow_frames.bin")}
    if not dirs:
        sys.exit(f"{MARK}: nothing changed. water_flow_frames.bin not found (atlas folder).")
    try:
        f0s, s_cells, s_spread = make_cells(still, 16, Image)
        f0f, f_cells, f_spread = make_cells(flow, 32, Image)
    except ValueError as e:
        sys.exit(f"{MARK}: nothing changed. {e}")
    print(f"  brightness spread between frames after fix: still {s_spread:.1f}, flow {f_spread:.1f}")
    if dry:
        print(f"{MARK}: dry run OK - {len(dirs)} atlas folder(s)")
        return
    for d in sorted(dirs):
        for name, cells in (("lava_still_frames.bin", s_cells), ("lava_flow_frames.bin", f_cells)):
            p = d / name
            bak = p.with_name(p.name + ".before_lava_pulse")
            if p.exists() and not bak.exists():
                bak.write_bytes(p.read_bytes())
            p.write_bytes(STEP_MS.to_bytes(4, "little") + cells)
        print(f"  frames rewritten in {d.relative_to(root)}")
    print(f"{MARK}: done. Rebuild: cbuild")


main()
