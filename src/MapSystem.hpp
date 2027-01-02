#pragma once

#include <filesystem>

class World;

// MAPS: filled maps. A map is a 128 x 128 picture of the blocks seen from above (1 pixel = 1
// block). Its id is kept in ItemStack::durability of a CraftItem::FilledMap stack; the pixels
// live in <world>/maps/map_<id>.bin.
namespace MapSystem {

bool initialize(const std::filesystem::path& worldDirectory);
void shutdown(); // saves every changed map and frees the OpenGL objects

// BURIED_TREASURE: draws a red X at this block on the map (kept with the world).
void setTreasureMark(int mapId, int blockX, int blockZ);

// Creates a new map centred on the grid cell that contains (blockX, blockZ). Returns its id
// (> 0), or 0 when the file could not be written.
int createMap(int blockX, int blockZ);

// MAPS (cartography table). Scale 0..4: one pixel = 2^scale blocks.
bool mapInfo(int mapId, int& scale, bool& locked); // false when the map does not exist
int cloneMap(int mapId, bool lock);                // copy of the picture (new id), 0 on error
int zoomOutMap(int mapId);                         // blank map, scale + 1 (new id), 0 on error
// Draws the picture of a map at a place of the screen (no frame, no arrow).
void drawPreview(int framebufferWidth, int framebufferHeight, int mapId, float x, float y,
                 float size);

// Called once while the block atlas image is loaded: the map colours are the average colours
// of the top-face tiles.
void captureBlockAtlas(const unsigned char* rgba, int width, int height);

// Fills a few rows of the held map per call (only the loaded chunks near the player).
void update(World& world, int mapId, float playerX, float playerZ, float deltaTime);

// Draws the map in the bottom right corner of the screen with a marker for the player.
// forwardX / forwardZ: horizontal direction the player looks at.
void draw(int framebufferWidth, int framebufferHeight, int mapId, float playerX, float playerZ,
          float forwardX, float forwardZ);

} // namespace MapSystem
