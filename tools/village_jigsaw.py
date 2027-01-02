"""Village assembly following the Java Edition jigsaw rules (our own implementation).

Pools come from tools/village_pools.json (tools/extract_village_pools.py).
Coordinates are those of a flat world whose first free height is FREE_Y.
"""
from collections import deque

import convert_structures as cs
from village_features import FeaturePiece

MAX_DEPTH = 6
MAX_DISTANCE = 80
FREE_Y = 1


class Space:
    """Free room: inside `bounds` and not inside any box of `taken`."""

    def __init__(self, bounds, taken=()):
        self.bounds, self.taken = bounds, list(taken)

    def fits(self, b):
        lo, hi = self.bounds
        if any(b[0][i] < lo[i] or b[1][i] > hi[i] for i in range(3)):
            return False
        return not any(all(b[0][i] <= t[1][i] and t[0][i] <= b[1][i] for i in range(3))
                       for t in self.taken)


class Node(cs.Placed):
    """A placed piece: .offset is where its blocks are stamped, .bbox what it occupies."""

    def __init__(self, piece, turns, offset, rigid):
        super().__init__(piece, turns, offset)
        self.rigid = rigid
        self.bbox = self.box_at(offset)
        self.anchor = None

    def logical(self, pos):
        """A cell of the piece in box coordinates (streets are stamped at another height)."""
        x, y, z = self.world(pos)
        return x, y - self.offset[1] + self.bbox[0][1], z

    def box_at(self, offset):
        sx, sy, sz = self.piece.size
        if self.turns & 1:
            sx, sz = sz, sx
        return offset, (offset[0] + sx - 1, offset[1] + sy - 1, offset[2] + sz - 1)


def step(direction):
    if direction == "up":
        return 0, 1, 0
    if direction == "down":
        return 0, -1, 0
    dx, dz = cs.DIR_VECTOR[direction]
    return dx, 0, dz


def inside(p, b):
    return all(b[0][i] <= p[i] <= b[1][i] for i in range(3))


def ordered_jigsaws(piece, rng):
    jigsaws = list(piece.jigsaws)
    rng.shuffle(jigsaws)
    jigsaws.sort(key=lambda j: -j.get("selection", 0))  # stable: ties stay shuffled
    return jigsaws


def can_attach(source, jigsaw, target, key):
    front = source.direction(jigsaw["front"])
    if target.direction(key["front"]) != cs.opposite(front):
        return False
    joint = jigsaw.get("joint") or ("rollable" if cs.vertical(jigsaw["front"]) else "aligned")
    if joint != "rollable" and source.direction(jigsaw["top"]) != target.direction(key["top"]):
        return False
    return key["name"] is None or jigsaw["target"] == key["name"]


class Assembler:
    def __init__(self, pools, load_piece):
        """pools: the JSON; load_piece(template) -> Piece, or None when the file is missing."""
        self.pools, self.load_piece = pools, load_piece
        self.heights = {}
        self.missing = set()
        self.features = 0

    def expanded(self, name):
        """The elements of a pool, each repeated as often as its weight."""
        pool = self.pools.get(name)
        return [e for e in pool["elements"] for _ in range(e["weight"])] if pool else []

    def piece(self, element):
        if element["type"] == "feature":
            return None
        found = self.load_piece(element["template"])
        if found is None:
            self.missing.add(element["template"])
        return found

    def max_height(self, name):
        if name not in self.heights:
            pieces = (self.piece(e) for e in self.pools.get(name, {}).get("elements", [])
                      if e["type"] not in ("empty", "feature"))
            self.heights[name] = max((p.size[1] for p in pieces if p), default=0)
        return self.heights[name]

    def expansion(self, node):
        """How high a low piece must stay free for the children it will hold inside its box."""
        if node.bbox[1][1] - node.bbox[0][1] + 1 > 16:
            return 0
        best = 0
        for j in node.piece.jigsaws:
            at = node.logical(j["pos"])
            if not inside(tuple(at[i] + step(node.direction(j["front"]))[i] for i in range(3)), node.bbox):
                continue
            pool = self.pools.get(j["pool"])
            if pool:
                best = max(best, self.max_height(j["pool"]), self.max_height(pool["fallback"]))
        return best

    def assemble(self, start_pool, rng, max_depth=MAX_DEPTH):
        elements = self.expanded(start_pool)
        if not elements:
            raise ValueError(f"unknown start pool {start_pool}")
        element = rng.choice(elements)
        piece = self.piece(element)
        if piece is None:
            raise FileNotFoundError(element["template"])
        turns = rng.randrange(4)
        root = Node(piece, turns, (0, 0, 0), True)
        cx = (root.bbox[0][0] + root.bbox[1][0]) // 2
        cz = (root.bbox[0][2] + root.bbox[1][2]) // 2
        root = Node(piece, turns, (-cx, 0, -cz), True)
        root.anchor = (0, 0)
        root.element = element
        area = Space(((-MAX_DISTANCE, -MAX_DISTANCE, -MAX_DISTANCE),
                      (MAX_DISTANCE, MAX_DISTANCE, MAX_DISTANCE)), [root.bbox])
        placed = [root]
        queues = {0: deque([(root, area, 0)])}
        while any(queues.values()):
            priority = max(p for p, q in queues.items() if q)
            source, context, depth = queues[priority].popleft()
            own = Space(source.bbox)  # room for the children inside the source
            for jigsaw in ordered_jigsaws(source.piece, rng):
                child = self.connect(source, jigsaw, context, own, depth, max_depth, rng)
                if child is None:
                    continue
                node, space = child
                placed.append(node)
                if depth + 1 <= max_depth:
                    queues.setdefault(jigsaw.get("placement", 0), deque()).append((node, space, depth + 1))
        return placed

    def connect(self, source, jigsaw, context, own, depth, max_depth, rng):
        pool = self.pools.get(jigsaw["pool"])
        if not pool or not pool["elements"]:
            return None
        at = source.logical(jigsaw["pos"])
        front = source.direction(jigsaw["front"])
        target = tuple(at[i] + step(front)[i] for i in range(3))
        space = own if inside(target, source.bbox) else context
        candidates = []
        for name in ([jigsaw["pool"]] if depth != max_depth else []) + [pool["fallback"]]:
            entries = self.expanded(name)
            rng.shuffle(entries)
            candidates += [(e, self.pools[name]["projection"] == "rigid") for e in entries]
        source_y = source.bbox[0][1]
        jigsaw_y = at[1] - source_y
        for element, rigid in candidates:
            if element["type"] == "empty":
                return None
            if element["type"] == "feature":
                piece, rigid = FeaturePiece(element["feature"], rng), True
            else:
                piece = self.piece(element)
            if piece is None:
                continue
            rotations = [0, 1, 2, 3]
            rng.shuffle(rotations)
            for turns in rotations:
                probe = cs.Placed(piece, turns, (0, 0, 0))
                for key in ordered_jigsaws(piece, rng):
                    if not can_attach(source, jigsaw, probe, key):
                        continue
                    local = probe.world(key["pos"])
                    if source.rigid and rigid:
                        y = source_y + jigsaw_y - local[1] + step(front)[1]
                    else:
                        y = FREE_Y - local[1]
                    node = Node(piece, turns, (target[0] - local[0], y, target[2] - local[2]), rigid)
                    grow = self.expansion(node)
                    if grow:
                        lo, hi = node.bbox
                        node.bbox = lo, (hi[0], lo[1] + max(grow + 1, hi[1] - lo[1]), hi[2])
                    if not space.fits(node.bbox):
                        continue
                    space.taken.append(node.bbox)
                    node.element = element
                    if element["type"] == "feature":
                        self.features += 1
                    if not rigid:
                        # gravity: each column is stamped at (surface + the y inside the piece)
                        node.offset = (node.offset[0], FREE_Y - 1, node.offset[2])
                        node.anchor = None
                    elif not source.rigid:
                        node.anchor = (at[0], at[2])
                    else:
                        node.anchor = source.anchor
                    return node, space
        return None
