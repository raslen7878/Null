"""Stand-ins for the village placed features: small random pieces with one jigsaw facing down."""


class FeaturePiece:
    size = (1, 1, 1)
    feature = True

    def __init__(self, name, rng):
        self.name = name
        self.jigsaws = [{"pos": (0, 0, 0), "front": "down", "top": "south", "pool": "empty",
                         "name": None, "target": "", "final": "structure_void"}]
        self.cells = {}
        build(self.cells, name.removesuffix("_village"), rng)


def put(cells, x, y, z, name, **props):
    cells[(x, y, z)] = (name, props)


def build(cells, kind, rng):
    if kind.startswith("pile_"):
        block = {"pile_hay": "hay_block", "pile_melon": "melon", "pile_pumpkin": "pumpkin",
                 "pile_snow": "snow_block", "pile_ice": "packed_ice"}[kind]
        props = {"axis": "y"} if block == "hay_block" else {}
        for x in range(-2, 3):
            for z in range(-2, 3):
                far = abs(x) + abs(z)
                if far == 0 or (far <= 2 and rng.random() < 0.5 / far):
                    put(cells, x, 0, z, block, **props)
        if rng.random() < 0.5:
            put(cells, 0, 1, 0, block, **props)
    elif kind in ("oak", "acacia"):
        height = rng.randint(4, 6)
        for y in range(height - 2, height + 2):
            radius = 2 if y < height else 1
            for x in range(-radius, radius + 1):
                for z in range(-radius, radius + 1):
                    if not (abs(x) == radius and abs(z) == radius):
                        put(cells, x, y, z, kind + "_leaves")
        for y in range(height):
            put(cells, 0, y, 0, kind + "_log", axis="y")
    elif kind in ("spruce", "pine"):
        height = rng.randint(6, 8)
        for y in range(2, height + 1):
            radius = 0 if y == height else 1 + (y % 2 == 0 and y < height - 2)
            for x in range(-radius, radius + 1):
                for z in range(-radius, radius + 1):
                    if abs(x) + abs(z) <= radius:
                        put(cells, x, y, z, "spruce_leaves")
        for y in range(height):
            put(cells, 0, y, 0, "spruce_log", axis="y")
    elif kind == "patch_cactus":
        for _ in range(3):
            x, z = rng.randint(-4, 4), rng.randint(-4, 4)
            for y in range(rng.randint(1, 3)):
                put(cells, x, y, z, "cactus")
    else:
        choices = {"flower_plain": ["dandelion", "poppy", "oxeye_daisy", "cornflower"],
                   "patch_taiga_grass": ["short_grass", "fern"],
                   "patch_berry_bush": ["sweet_berry_bush"]}.get(kind, [])
        for _ in range(12 if choices else 0):
            x, z = rng.randint(-4, 4), rng.randint(-4, 4)
            name = rng.choice(choices)
            put(cells, x, 0, z, name, **({"age": "3"} if name == "sweet_berry_bush" else {}))
