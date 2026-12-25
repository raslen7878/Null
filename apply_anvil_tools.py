#!/usr/bin/env python3
"""Anvil: hardness and pickaxe rule. Run after apply_anvil.py, from the project root."""
import sys
from pathlib import Path

path = next((p for p in (Path("src/Tools.cpp"), Path("Tools.cpp")) if p.is_file()), None)
if not path:
    sys.exit("Tools.cpp not found")
text = path.read_bytes().decode("utf-8")
if "isAnvilBlock" in text:
    sys.exit("Already applied.")
nl = "\r\n" if "\r\n" in text else "\n"
original = text
for anchor, line in (
    ("BlockCategory blockCategory(Block block) {",
     "    if (isAnvilBlock(block))" + nl + "        return BlockCategory::Stone; // ANVIL"),
    ("float blockHardness(Block block) {",
     "    if (isAnvilBlock(block))" + nl + "        return 5.0f; // ANVIL"),
    ("block = shapedBaseBlock(block); // SHAPED_BLOCKS" + nl + "    const ToolDefinition*",
     None),
):
    if text.count(anchor) != 1:
        sys.exit(f"Nothing was changed: anchor not found once: {anchor}")
    if line:
        text = text.replace(anchor, anchor + nl + line)
    else:
        first, rest = anchor.split(nl, 1)
        text = text.replace(anchor, first + nl
                            + "    if (isAnvilBlock(block))" + nl
                            + "        block = Block::Stone; // ANVIL: any pickaxe harvests it" + nl
                            + rest)
path.with_name(path.name + ".bak_anvil").write_bytes(original.encode("utf-8"))
path.write_bytes(text.encode("utf-8"))
print("patched", path)
