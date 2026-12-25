# The Veil

The Veil is an isolated, seed-based horror dimension prototype, one million
blocks wide and one million blocks long. Its chunks are generated from the seed
as needed by the standalone preview; the whole world is never held in memory.
It is not registered in the main game's build or runtime, and the existing game
files remain untouched.

## World direction

- **Open Ocean:** tiny, rare pools and narrow channels interrupt broad land.
- **Withered Forest:** dark soil, dead wood, exposed roots around tree bases, and
  sparse, leafless trees.
- **Ashen Waste:** exposed ash stone, ravines, and broken, high ground.
- **Shattered Highlands:** tall, sharp ridgelines, steep slopes, and deep cuts.
- **Hollow Marsh:** flooded hollows and moss-covered, partially submerged islands.
- **Forgotten Ruins:** shattered ground and scattered walls of cracked brick.
- **Fractured Plains:** broad, mostly level stone fields split by deep fissures
  with vivid blue-vein floors.
- **Floating fragments:** broken stone islands hang above the lower landscape.

Most islands are rugged rather than flat: layered broad hills and sharp ridged
noise create high mountain spines, uneven plateaus, steep slopes, and deep
ravines. The Fractured Plains are a deliberate exception, with seed-varied
rounded mini-mountains, low ridges, and occasional rolling rises around
branching, seed-determined trenches. Their blue-vein
stone is rendered with a bright cyan-blue emissive tint; fractured, broken,
and scorched stone textures define the trench walls and plains surface, with
rare ancient-footprint markings. Highlands rise far above the coasts while the
ocean floor remains low.
Blue Vein Stone also lights nearby fissure surfaces, strengthening the glow
inside the valleys. Scattered footprint markings point toward the Blue Vein
mountain, a few blue-stone outcrops break up the plains, and a quiet synthesized
hum fades in near exposed veins. The preview-only Alien_Roots creature is
spawned, simulated, and rendered only inside Fractured Plains. Its procedural
gait now synchronizes alternating root steps, body bob, and turns with its
actual movement. See
[`textures/bioms/Fractured Plains/README.md`](./textures/bioms/Fractured%20Plains/README.md)
for the biome details.
Land dominates the map. Open ocean is restricted to rare pools and thin
channels, with no vast water regions; the spawn is deliberately chosen far
inside a broad dry landmass, away from its shoreline. Marsh land also sits
higher, further reducing flooded terrain.

Across natural land, the main exposed ground is Veilstone Base, broken up by
substantial patches of Cracked Veilstone and Hollow Moss Stone. The marsh has a
higher concentration of moss, while floating fragments and cliffs expose more
cracked stone.

The world uses a permanently dim, muted atmosphere. Deep caves, drowned shores,
ragged island edges, and skeletal trees stripped down to broken trunks and
branches make the landscape feel abandoned. Every so often, a larger,
partially collapsed stone complex has broken perimeter walls, uneven towers,
an inner platform, and rubble scattered around its foot. Features are buried
into the local ground and are deterministic for the world seed. These ruins are
environmental landmarks only for now: there are no puzzles, letters, secrets,
or scripted encounters in the generator. The Echo Stone letter textures are
registered as available blocks but are deliberately not generated.

The preview loads a 7-by-7 chunk area around the camera and regenerates the
nearby area as the camera travels. Chunk data is generated on a background
worker, while mesh uploads are spread across rendered frames on the main thread.
Out-of-range chunks and stale generation results are discarded, keeping memory
use independent of the total world size. The map is finite: horizontal
coordinates range from -500,000 through 499,999 on both axes.
The standalone preview starts directly in a dry, broad patch of Fractured
Plains for convenient testing; this does not change the dimension's regular
world spawn.

When the initial preview chunks are ready, Alien_Roots breaks through the
ground in a short emergence scene: surface blocks are removed into a cracked
opening, stone chips fly out, the creature rises from below ground, and a
generated scream and breaking-stone sound play once. The opening and cracks
remain in the preview terrain afterward. Regenerate the two sounds with
`python3 custom/dimension/TheVeil/tools/generate_emergence_sounds.py`.

## Build, test, and preview

The standalone preview needs GLFW, GLEW, libpng, and OpenGL development
libraries, plus a desktop session with OpenGL 3.3 support.

```sh
cmake -S custom/dimension/TheVeil -B /tmp/theveil-build
cmake --build /tmp/theveil-build -j2
ctest --test-dir /tmp/theveil-build --output-on-failure
/tmp/theveil-build/the_veil_viewer
```

Optionally pass a world seed:

```sh
/tmp/theveil-build/the_veil_viewer 2026
```

WASD moves horizontally, the mouse looks around, Space/Ctrl flies up and down,
Shift moves faster, and Escape exits. The window title shows the current biome.

Texture files are in `textures/blocks`; the texture filename for each block is
available through `veil_dim::textureFile`.
