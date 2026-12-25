#!/usr/bin/env python3
"""python make_block_icons.py assets/textures/blocks -o icons [--size 64] [--only stone furnace]"""
import argparse, re
from pathlib import Path
from PIL import Image

# ليست مربعات كاملة
SKIP = re.compile(r"(slab|stairs|fence|wall|door|button|pressure_plate|sapling|flower|torch|rail|"
                  r"pane|bars|chain|lantern|_stage|crop|vine|mushroom$|coral(?!_block)|carpet|sign|"
                  r"candle|ladder|lever|bed$|campfire|cactus|path|farmland|water|lava|fire|destroy|"
                  r"seagrass|kelp|roots|bush|fern|_plant|dripstone|amethyst_(bud|cluster))")
SEE_THROUGH = re.compile(r"(glass|leaves|ice|slime|honey_block|grate|copper_bulb|mangrove_roots)")
# مكعبات كاملة أساميهم تشبه لليست SKIP
FULL = {"sea_lantern", "jack_o_lantern", "dried_kelp", "muddy_mangrove_roots",
        "fire_coral_block", "chain_command_block",
        "dead_fire_coral_block", "dripstone_block", "flowering_azalea_leaves", "mangrove_roots"}
FACE = re.compile(r"^(.*?)_(top|side|front|bottom|end|side[123]|north|south|east|west)$")
GRASS, LEAF = (145, 189, 89), (119, 171, 47)

def load(path):
    img = Image.open(path).convert("RGBA")
    w, h = img.size
    return img.crop((0, 0, w, w)) if h > w else img   # animation: أول frame

def tint(img, rgb):
    bands = img.split()
    return Image.merge("RGBA", [b.point(lambda v, c=c: v * c // 255)
                                for b, c in zip(bands, rgb)] + [bands[3]])

def project(tex, size, origin, u, v, shade):
    """يركّب texture على معيّن: origin + u (عرض) + v (طول)، بوحدات size."""
    w = tex.width
    ox, oy = origin[0] * size, origin[1] * size
    ux, uy = u[0] * size / w, u[1] * size / w
    vx, vy = v[0] * size / w, v[1] * size / w
    det = ux * vy - vx * uy
    a, b, d, e = vy / det, -vx / det, -uy / det, ux / det
    face = tex.transform((size, size), Image.AFFINE,
                         (a, b, -a * ox - b * oy, d, e, -d * ox - e * oy), Image.NEAREST)
    r, g, bl, al = face.split()
    dim = lambda ch: ch.point(lambda p: int(p * shade))
    return Image.merge("RGBA", (dim(r), dim(g), dim(bl), al))

def cube(top, left, right, size):
    big = size * 4   # نرسمو كبير ونصغرو باش الحواف تجي نظيفة
    out = Image.new("RGBA", (big, big))
    for args in ((top,   (0.5, 0.0),  (0.5, 0.25),  (-0.5, 0.25), 1.0),
                 (left,  (0.0, 0.25), (0.5, 0.25),  (0.0, 0.5),   0.8),
                 (right, (0.5, 0.5),  (0.5, -0.25), (0.0, 0.5),   0.6)):
        tex, *geo = args
        out.alpha_composite(project(tex, big, *geo))
    return out.resize((size, size), Image.LANCZOS)

P = 1 / 16
# (x0, y0, z0, x1, y1, z1) من الوراء للقدّام. الترتيب مهم: trapdoor قبل door
SHAPES = [
    (r"_slab$", [(0, 0, 0, 1, .5, 1)]),
    (r"_stairs$", [(0, 0, 0, 1, .5, 1), (0, .5, 0, 1, 1, .5)]),
    (r"_wall$", [(0, 0, 5*P, 4*P, 14*P, 11*P), (4*P, 0, 4*P, 12*P, 1, 12*P),
                 (12*P, 0, 5*P, 1, 14*P, 11*P)]),
    (r"pressure_plate$", [(P, 0, P, 15*P, P, 15*P)]),
    (r"_button$", [(5*P, 6*P, 6*P, 11*P, 10*P, 10*P)]),
    (r"trapdoor$", [(0, 0, 0, 1, 3*P, 1)]),
    (r"carpet$", [(0, 0, 0, 1, P, 1)]),
    (r"^cactus$", [(P, 0, P, 15*P, 1, 15*P)]),
    (r"^(dirt_path|farmland|farmland_moist)$", [(0, 0, 0, 1, 15*P, 1)]),
]
# ماهمش بلوكات تتحط في الـ inventory
IGNORE = re.compile(r"(destroy|_stage|^water|^lava|^fire2?$|redstone_dust)")

def shaped(top, left, right, boxes, size):
    big = size * 4
    out = Image.new("RGBA", (big, big))
    def face(tex, rect, origin, u, v, shade):
        w, h = tex.size
        box = (round(rect[0] * w), round(rect[1] * h), round(rect[2] * w), round(rect[3] * h))
        part = Image.new("RGBA", (w, h))
        part.paste(tex.crop(box), box[:2])
        out.alpha_composite(project(part, big, origin, u, v, shade))
    for x0, y0, z0, x1, y1, z1 in boxes:
        face(top, (x0, z0, x1, z1), (.5, (1 - y1) * .5), (.5, .25), (-.5, .25), 1.0)
        face(left, (x0, 1 - y1, x1, 1 - y0), ((1 - z1) * .5, .25 - (1 - z1) * .25),
             (.5, .25), (0, .5), 0.8)
        face(right, (1 - z1, 1 - y1, 1 - z0, 1 - y0),
             (.5 - (1 - x1) * .5, .5 - (1 - x1) * .25), (.5, -.25), (0, .5), 0.6)
    return out.resize((size, size), Image.LANCZOS)

def opaque(path):
    return load(path).getextrema()[3][0] == 255

def base_faces(name, blocks):
    """texture المادة: tuff_stairs -> tuff, tuff_brick_wall -> tuff_bricks, oak_slab -> oak_planks"""
    stem = re.sub(r"_(slab|stairs|wall|button|pressure_plate|carpet)$", "", name)
    if stem == name:
        return None
    alias = {"petrified_oak": "oak", "smooth_sandstone": "sandstone_top",
             "smooth_red_sandstone": "red_sandstone_top", "light_weighted": "gold",
             "heavy_weighted": "iron"}.get(stem, stem)
    for s in (alias, alias.removeprefix("waxed_")):
        for c in (s, s + "s", s + "_planks", s + "_block", s + "_wool"):
            f = blocks.get(c, {})
            side = f.get("side") or f.get("all")
            if side and opaque(side):
                return (f.get("top") or side), side
    return None

def flat(name, f, size):
    if name.endswith("_door") and "top" in f and "bottom" in f:
        a, b = load(f["top"]), load(f["bottom"])
        img = Image.new("RGBA", (a.height + b.height,) * 2)
        x = (img.width - a.width) // 2
        img.paste(a, (x, 0)); img.paste(b, (x, a.height))
    else:
        img = load(f.get("all") or f.get("side") or f.get("front") or next(iter(f.values())))
    img.thumbnail((size, size))
    k = max(1, size // max(img.size))
    img = img.resize((img.width * k, img.height * k), Image.NEAREST)
    out = Image.new("RGBA", (size, size))
    out.paste(img, ((size - img.width) // 2, (size - img.height) // 2))
    return out

# (فوق، قدّام، جنب) للبلوكات الي أسامي صورها ما تتبعش القاعدة
OVERRIDES = {
    "dropper": ("furnace_top", "dropper_front", "furnace_side"),
    "dispenser": ("furnace_top", "dispenser_front", "furnace_side"),
    "farmland": ("farmland", "dirt", "dirt"),
    "farmland_moist": ("farmland_moist", "dirt", "dirt"),
    "jack_o_lantern": ("pumpkin_top", "jack_o_lantern", "pumpkin_side"),
    "carved_pumpkin": ("pumpkin_top", "carved_pumpkin", "pumpkin_side"),
}

def turtle_egg(path, size):
    img = load(path)
    k = img.width // 16
    part = lambda *b: img.crop(tuple(v * k for v in b)).resize((16, 16), Image.NEAREST)
    side = part(1, 4, 5, 11)
    return shaped(part(0, 0, 4, 4), side, side, [(5*P, 3*P, 5*P, 11*P, 13*P, 11*P)], size)

# أجزاء متع model ولا حاجات ما عندهاش أيقونة وحدها
PARTS = re.compile(r"^potted_|_back(_on)?$|^lectern_(sides|base)$|^grindstone_(round|pivot)$|_(triggered|crafting|vertical)$|^composter_(compost|ready)$|^bamboo_(small_leaves|large_leaves|singleleaf|stalk)$")

def item_icon(assets, name):
    for n in (name, name.removesuffix("_lit"), name.removeprefix("iron_")):
        p = assets.parent / "items" / f"{n}.png"
        if p.exists():
            return p

def crop(path, *b):
    """قصّة من texture (بإحداثيات 16x16) مكبرة على tile كاملة"""
    img = load(path)
    k = img.width // 16
    return img.crop(tuple(v * k for v in b)).resize((16, 16), Image.NEAREST)

def model(parts, size):
    """parts: (top, left, right, box) من الوراء/التحت للقدّام/الفوق"""
    out = Image.new("RGBA", (size, size))
    for t, l, r, box in parts:
        out.alpha_composite(shaped(t, l, r, [tuple(v * P for v in box)], size))
    return out

def special(name, every, size):
    pick = lambda *stems: next((load(every[x]) for x in stems if x in every), None)
    if name in ("daylight_detector", "daylight_detector_inverted"):
        top, side = pick(f"{name}_top", name), pick("daylight_detector_side")
        if top and side:
            return model([(top, side, side, (0, 0, 0, 16, 6, 16))], size)
    if name == "bookshelf":
        top, side = pick("oak_planks", "planks_oak"), pick("bookshelf", "bookshelf_side")
        if top and side:
            return model([(top, side, side, (0, 0, 0, 16, 16, 16))], size)
    if name == "composter":
        top, side = pick("composter_top"), pick("composter_side")
        floor = pick("composter_bottom", "composter_side")
        if top and side:
            walls = [(0, 2, 0, 16, 16, 2), (0, 2, 2, 2, 16, 14),
                     (14, 2, 2, 16, 16, 14), (0, 2, 14, 16, 16, 16)]
            return model([(floor, side, side, (0, 0, 0, 16, 2, 16))]
                         + [(top, side, side, w) for w in walls], size)
    if name == "dirt_path":
        top, side = pick("dirt_path_top", "dirt_path"), pick("dirt_path_side", "dirt")
        if top and side:
            return model([(top, side, side, (0, 0, 0, 16, 15, 16))], size)
    if name.endswith(("candle", "candle_lit")) and name in every:
        side, top = crop(every[name], 0, 8, 2, 14), crop(every[name], 0, 6, 2, 8)
        parts = [(top, side, side, (6.5, 0, 6.5, 9.5, 9, 9.5))]
        if name.endswith("_lit"):
            flame = Image.new("RGBA", (16, 16), (255, 190, 60, 255))
            parts.append((flame, flame, flame, (7.3, 9.5, 7.3, 8.7, 12, 8.7)))
        img = model(parts, size * 4)
        img = img.crop(img.getbbox())
        k = size * 0.85 / img.height   # الشمعة تعمر 85% من طول الخانة
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
        out = Image.new("RGBA", (size, size))
        out.paste(img, ((size - img.width) // 2, (size - img.height) // 2))
        return out
    if name in ("repeater", "repeater_on", "comparator", "comparator_on"):
        stone = pick("smooth_stone", "stone")
        if name in every and stone:
            return model([(load(every[name]), stone, stone, (0, 0, 0, 16, 2, 16))], size)
    need = ("lectern_top", "lectern_sides", "lectern_base", "lectern_front")
    if name == "lectern" and all(x in every for x in need):
        top, sides, base, front = (load(every[x]) for x in need)
        return model([(base, base, base, (0, 0, 0, 16, 2, 16)),
                      (front, front, sides, (4, 2, 4, 12, 12, 12)),
                      (top, sides, sides, (0, 12, 0, 16, 16, 16))], size)
    need = ("grindstone_side", "grindstone_round", "grindstone_pivot", "dark_oak_log")
    if name == "grindstone" and all(x in every for x in need):
        side = crop(every[need[0]], 0, 0, 12, 12)
        tread = crop(every[need[1]], 0, 0, 8, 12)
        pivot = crop(every[need[2]], 0, 0, 6, 6)
        wood = load(every[need[3]])
        leg = lambda x: [(wood, wood, wood, (x, 0, 6, x + 2, 7, 10)),
                         (pivot, pivot, pivot, (x, 7, 5, x + 2, 13, 11))]
        return model(leg(2) + [(tread, tread, side, (4, 4, 2, 12, 16, 14))] + leg(12), size)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("assets", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=Path("icons"))
    ap.add_argument("--size", type=int, default=64)
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()

    blocks = {}
    for p in sorted(args.assets.rglob("*.png")):
        m = FACE.match(p.stem)
        name, face = (m[1], m[2]) if m else (p.stem, "all")
        blocks.setdefault(name, {}).setdefault(face, p)

    # الـ texture متع المادة تنجم تكون في folder آخر (end, nether, biomes...)
    materials = dict(blocks)
    for p in sorted(args.assets.parent.rglob("*.png")):
        rel = p.relative_to(args.assets.parent).as_posix().lower()
        if re.search(r"(^|/)(items|gui|block_icons[^/]*|icons|[^/]*backup[^/]*)/", rel):
            continue
        m = FACE.match(p.stem.lower())
        name, face = (m[1], m[2]) if m else (p.stem.lower(), "all")
        if name not in blocks:
            materials.setdefault(name, {}).setdefault(face, p)

    args.out.mkdir(parents=True, exist_ok=True)
    done, skipped = 0, []
    every = {p.stem: p for p in args.assets.rglob("*.png")}
    for name, f in blocks.items():
        if args.only and name not in args.only:
            continue
        side = (f.get("side") or f.get("east") or f.get("side3")
                or f.get("all") or f.get("front"))
        top = f.get("top") or f.get("end") or f.get("all") or side
        if name == "tripwire":   # في الـ inventory هي خيط (string) موش بلوكة
            skipped.append(f"{name}: موش بلوكة inventory"); continue
        if name.startswith("turtle_egg"):
            turtle_egg(f["all"], args.size).save(args.out / f"{name}.png")
            done += 1; continue
        if name in OVERRIDES and all(x in every for x in OVERRIDES[name]):
            t, l, r = (load(every[x]) for x in OVERRIDES[name])
            boxes = [(0, 0, 0, 1, 15*P, 1)] if name.startswith("farmland") else [(0, 0, 0, 1, 1, 1)]
            shaped(t, l, r, boxes, args.size).save(args.out / f"{name}.png")
            done += 1; continue
        if PARTS.search(name):
            skipped.append(f"{name}: جزء من model، موش بلوكة وحدها"); continue
        item = item_icon(args.assets, name)
        if name.endswith(("candle", "candle_lit")) and item and not name.endswith("_lit"):
            flat(name, {"all": item}, args.size).save(args.out / f"{name}.png")
            done += 1; continue
        icon = special(name, every, args.size)
        if icon:
            icon.save(args.out / f"{name}.png")
            done += 1; continue
        if IGNORE.search(name):
            skipped.append(f"{name}: موش بلوكة inventory"); continue
        boxes = next((bx for rx, bx in SHAPES if re.search(rx, name)), None)
        if boxes:
            if name.endswith("trapdoor") or name == "cactus":
                if side:   # الفراغات متاعهم مقصودة
                    shaped(load(top), load(side), load(side), boxes, args.size).save(args.out / f"{name}.png")
                    done += 1; continue
            base = base_faces(name, materials)
            if base is None and side and opaque(side) and opaque(top):
                base = (top, side)
            if base:
                t, r = load(base[0]), load(base[1])
                shaped(t, r, r, boxes, args.size).save(args.out / f"{name}.png")
                done += 1
            else:   # ما نخمّنوش: نكتبوها في القايمة
                skipped.append(f"{name}: ما لقيتش texture مناسبة للشكل")
            continue
        if side is None or (name not in FULL and SKIP.search(name)):
            flat(name, {"all": item} if item else f, args.size).save(args.out / f"{name}.png")
            done += 1; continue
        front = f.get("front") or f.get("north") or f.get("side1") or side
        t, l, r = load(top), load(front), load(side)
        if not SEE_THROUGH.search(name) and any(i.getextrema()[3][0] < 255 for i in (t, l, r)):
            flat(name, {"all": item} if item else f, args.size).save(args.out / f"{name}.png")
            done += 1; continue
        if name == "grass_block":
            t = tint(t, GRASS)
        elif name.endswith("leaves") and all(x == y == z for x, y, z, _ in t.getdata()):
            t = l = r = tint(t, LEAF)
        cube(t, l, r, args.size).save(args.out / f"{name}.png")
        done += 1
    (args.out / "_skipped.txt").write_text("\n".join(skipped), encoding="utf-8")
    print(f"{done} icons -> {args.out}, skipped {len(skipped)}")

if __name__ == "__main__":
    main()
