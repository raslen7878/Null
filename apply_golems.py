#!/usr/bin/env python3
# Wires the iron golem and snowman builders into block placement. Run from the project root.
import pathlib, sys

path = pathlib.Path("src/main.cpp")
source = path.read_text()
if "IronGolemBuilder.hpp" in source:
    sys.exit("Already applied.")

changes = [
    ('#include "entities/mobs/passive/irongolem/IronGolem.hpp"      // IRON_GOLEM\n',
     '#include "entities/mobs/passive/irongolem/IronGolemBuilder.hpp"\n'),
    ('#include "entities/mobs/passive/snowman/Snowman.hpp"      // SNOWMAN\n',
     '#include "entities/mobs/passive/snowman/SnowmanBuilder.hpp"\n'),
    ('''                        if (placeSelectedBlock(world, inventory, target, intersects)) {
                            soundManager.playPlace(placedBlock);
''',
     '''                            // GOLEMS: the new block may finish an iron golem or a snowman.
                            // It lands in `placement`, or in `block` when it replaces a plant.
                            for (const BlockPosition& cell : {target.placement, target.block}) {
                                if (trySpawnIronGolemFromBlocks(world, entityManager, cell.x,
                                                                cell.y, cell.z) ||
                                    trySpawnSnowmanFromBlocks(world, entityManager, cell.x, cell.y,
                                                              cell.z))
                                    break;
                            }
'''),
]
for anchor, addition in changes:
    if source.count(anchor) != 1:
        sys.exit(f"Line not found in src/main.cpp:\n{anchor}Nothing was changed.")
    source = source.replace(anchor, anchor + addition)

path.with_name("main.cpp.before_golems").write_text(path.read_text())
path.write_text(source)
print("patched src/main.cpp")
