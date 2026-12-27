#!/usr/bin/env python3
"""Faces that touch stairs / slabs / walls were black, because those cells hold no light.
While meshing, such a cell now takes the brightest light beside or below it.
Run once from the project root."""
import sys
from pathlib import Path

path = Path("src/Chunk.hpp")
text = path.read_text(encoding="utf-8")
if "SHAPED_LIGHT" in text:
    sys.exit("already applied")
mark = "        const auto blockLightCode = [](float emitted) {"
if text.count(mark) != 1:
    sys.exit("src/Chunk.hpp: expected text not found; nothing changed")
code = """        // SHAPED_LIGHT: a stairs / slab / wall cell stores no light, which made the faces next to it
        // black. It borrows the light beside or below it (not above, so roofs do not light rooms).
        if (job.skyLight.size() == gridCells && job.blockLight.size() == gridCells) {
            const std::ptrdiff_t column = static_cast<std::ptrdiff_t>(Height);
            const std::ptrdiff_t steps[5] = {-1, column, -column,
                                             static_cast<std::ptrdiff_t>(LightSpan) * column,
                                             -static_cast<std::ptrdiff_t>(LightSpan) * column};
            const std::ptrdiff_t cells = static_cast<std::ptrdiff_t>(gridCells);
            for (std::ptrdiff_t at = 0; at < cells; ++at) {
                if (!isShapedPartial(job.cache[static_cast<std::size_t>(at)]))
                    continue;
                for (const std::ptrdiff_t step : steps) {
                    const std::ptrdiff_t other = at + step;
                    if (other < 0 || other >= cells)
                        continue;
                    const std::size_t from = static_cast<std::size_t>(other);
                    const std::size_t to = static_cast<std::size_t>(at);
                    skyGrid[to] = std::max(skyGrid[to], job.skyLight[from] / 15.0f);
                    if (hasBlockLight)
                        blockGrid[to] = std::max(blockGrid[to], job.blockLight[from] / 15.0f);
                }
            }
        }

"""
path.write_text(text.replace(mark, code + mark), encoding="utf-8")
print("done: src/Chunk.hpp")
