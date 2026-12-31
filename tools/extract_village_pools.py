#!/usr/bin/env python3
"""Reads *VillagePools.java (your local reference files) and writes the pools as JSON.

    python3 tools/extract_village_pools.py ~/Minecraft/village_java [out.json]

The output is derived from Mojang's files: keep it out of git.
"""
import json
import re
import sys
from pathlib import Path

STYLES = ["Plain", "Desert", "Savanna", "Snowy", "Taiga"]
PAIRS = {"(": ")", "<": ">"}


def arguments(text, start):
    """text[start] is '('. Returns the top-level arguments and the index after ')'."""
    depth, last, out, i = 0, start + 1, [], start
    while i < len(text):
        c = text[i]
        if c == '"':
            i = text.index('"', i + 1)
        elif c in "(<":
            depth += 1
        elif c in ")>":
            depth -= 1
            if depth == 0:
                out.append(text[last:i].strip())
                return out, i + 1
        elif c == "," and depth == 1:
            out.append(text[last:i].strip())
            last = i + 1
        i += 1
    raise ValueError("unbalanced parentheses")


def calls(text, name):
    for match in re.finditer(re.escape(name) + r"\s*\(", text):
        yield arguments(text, match.end() - 1)[0]


def parse(path):
    text = path.read_text(encoding="utf-8")
    keys = dict(re.findall(r'(\w+)\s*=\s*Pools\.createKey\("([^"]+)"\)', text))
    # local variables: pool holders, processor lists, placed features
    local = {v: k for v, k in re.findall(r"(\w+)\s*=\s*\w+\.getOrThrow\(([\w.]+)\)", text)}

    def name_of(token):
        token = token.strip()
        if token.startswith('"'):
            return token.strip('"')
        ref = local.get(token, token)
        if ref == "Pools.EMPTY":
            return "empty"
        return keys.get(ref, ref.split(".")[-1].lower())

    pools = {}
    for register in ("context.register", "Pools.register"):
        for args in calls(text, register):
            pool_name = name_of(args[-2])
            body = args[-1]
            fallback, elements, projection = arguments(body, body.index("("))[0]
            entries = []
            for element, weight in calls(elements, "Pair.of"):
                kind = re.match(r"StructurePoolElement\.(\w+)", element).group(1)
                inner = arguments(element, element.index("("))[0]
                entry = {"type": kind, "weight": int(weight.replace("(Object)", ""))}
                if kind in ("legacy", "single"):
                    entry["template"] = name_of(inner[0])
                    if len(inner) > 1:
                        entry["processors"] = name_of(inner[1])
                elif kind == "feature":
                    entry["feature"] = name_of(inner[0])
                elif kind != "empty":
                    raise ValueError(f"{path.name}: unsupported element {kind}")
                entries.append(entry)
            pools[pool_name] = {
                "fallback": name_of(fallback),
                "projection": projection.split(".")[-1].lower(),
                "elements": entries,
            }
    found = sum(len(p["elements"]) for p in pools.values())
    expected = len(re.findall(r"Pair\.of\(", text))
    if found != expected:
        raise ValueError(f"{path.name}: read {found} elements of {expected}")
    return pools


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    source = Path(sys.argv[1]).expanduser()
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "village_pools.json")
    pools = {}
    for style in STYLES:
        name = f"{style}VillagePools.java"
        found = sorted(source.rglob(name))
        if not found:
            raise SystemExit(f"ERROR: {name} not found under {source}")
        part = parse(found[0])
        print(f"{style:8} {len(part):3} pools, {sum(len(p['elements']) for p in part.values()):4} elements")
        pools.update(part)
    for name, pool in pools.items():
        if pool["fallback"] != "empty" and pool["fallback"] not in pools:
            raise SystemExit(f"ERROR: {name}: unknown fallback {pool['fallback']}")
    out.write_text(json.dumps(pools, indent=1), encoding="utf-8")
    print(f"wrote {out}: {len(pools)} pools")


if __name__ == "__main__":
    main()
