#!/usr/bin/env python3
# Run after apply_chest_shape.py: latch picture on all its sides, and a smaller selection frame.
import sys

new = {}

def load(p):
    if p not in new:
        s = open(p, 'rb').read().decode()
        new[p] = [s.replace('\r\n', '\n'), '\r\n' in s]
    return new[p][0]

def edit(p, old, repl):
    s = load(p)
    if s.count(old) != 1:
        sys.exit(f'STOP, nothing changed: {p}: expected once, found {s.count(old)}: {old!r}')
    new[p][0] = s.replace(old, repl)

C, M = 'src/Chunk.cpp', 'src/main.cpp'
if 'CHEST_LATCH' in load(C):
    sys.exit('Already applied.')

# CHEST_LATCH: every face of the latch takes the latch pixels of the FRONT picture
edit(C, '''                         float v0, float u1, float v1) {
        for (int face = 0; face < 6; ++face) {
            const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tiles[face]));''',
     '''                         float v0, float u1, float v1, int picture = -1) { // CHEST_LATCH
        for (int face = 0; face < 6; ++face) {
            const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(
                static_cast<int>(tiles[picture < 0 ? face : picture]));''')
edit(C, 'box(7, 7, 15, 9, 11, 16, 7.0f / 16.0f, 7.0f / 16.0f, 9.0f / 16.0f, 11.0f / 16.0f);',
     'box(7, 7, 15, 9, 11, 16, 7.0f / 16.0f, 8.0f / 16.0f, 9.0f / 16.0f, 12.0f / 16.0f,\n'
     '        static_cast<int>(BlockFace::Front));')

edit(M, '''                } else if (partialBlockBox(target.blockType, partialBox)) {
                    outline.drawBox(''', '''                } else if (target.blockType == Block::Chest ||
                           redstone::isTrappedChest(target.blockType)) { // CHEST_LATCH
                    outline.drawBox(target.block, projection, view,
                                    {1.0f / 16.0f, 0.0f, 1.0f / 16.0f},
                                    {15.0f / 16.0f, 14.0f / 16.0f, 15.0f / 16.0f});
                } else if (partialBlockBox(target.blockType, partialBox)) {
                    outline.drawBox(''')

for p, (s, crlf) in new.items():
    open(p, 'wb').write((s.replace('\n', '\r\n') if crlf else s).encode())
print('Done: chest latch and frame fixed.')
