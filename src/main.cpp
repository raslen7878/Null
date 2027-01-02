#include <GL/glew.h>
#include <GLFW/glfw3.h>
#include <cstdint>
#include <fstream>

#include "NetheriteUpgrade.hpp"
#include "BannerPatterns.hpp" // BANNER_PATTERNS
#include "BellAnimation.hpp"  // BELL
#include "BlockInteraction.hpp"
#include "BlockOutline.hpp"
#include "BlockRaycast.hpp"
#include "BlockShapes.hpp" // WOOD_FENCES
#include "CelestialRenderer.hpp"
#include "Chest.hpp"
#include "ChestAnimation.hpp" // CHEST_ANIMATION
#include "Chunk.hpp"
#include "Crafting.hpp"
#include "DayNightCycle.hpp"
#include "DebugOverlay.hpp" // DEBUG_F3
#include "DoorShape.hpp"    // DOOR_OUTLINE
#include "DroppedItems.hpp"
#include "EnchantingTable.hpp"
#include "FoodEffects.hpp"
#include "Furnace.hpp"
#include "ParticleEngine.hpp"
#include "Sign.hpp" // WOOD_SIGN_TEXT
#include "SignRenderer.hpp"
#include "StatusEffects.hpp"

// MILK_BUCKET: asks an animal whether it is a baby, if its class can tell
// (calves cannot be milked). Animals without isBaby() count as adults.
template <class Animal>
auto animalIsBaby(const Animal& animal, int) -> decltype(static_cast<bool>(animal.isBaby())) {
    return animal.isBaby();
}
template <class Animal> bool animalIsBaby(const Animal&, long) {
    return false;
}
#include "AnvilMenu.hpp" // ANVIL
#include "BoatTypes.hpp"
#include "Cartography.hpp" // CARTOGRAPHY
#include "CompassIcon.hpp" // COMPASS
#include "ExperienceSave.hpp"
#include "Explosion.hpp"
#include "FireAnimation.hpp" // FIRE_ANIM
#include "HandRenderer.hpp"
#include "IllagerMagic.hpp" // RAID
#include "Inventory.hpp"
#include "InventorySave.hpp"
#include "InventoryUI.hpp"
#include "LavaAnimation.hpp" // LAVA_ANIM
#include "LavaFlow.hpp"      // LAVA
#include "LoomMenu.hpp"      // LOOM
#include "LootTables.hpp"
#include "MapSystem.hpp" // MAPS
#include "Math.hpp"
#include "NetherChunk.hpp"
#include "NetherDrops.hpp" // REDSTONE_NETHER_DROPS_TABLE
#include "NetherGame.hpp"
#include "NoteBlockSound.hpp" // REDSTONE_NOTE_DAYLIGHT
#include "Player.hpp"
#include "PlayerAvatar.hpp" // THIRD_PERSON
#include "Raid.hpp"         // RAID
#include "RaidHud.hpp"      // RAID
#include "SceneBuffer.hpp"  // RENDER_SCALE
#include "ShadowMap.hpp"
#include "SkyRenderer.hpp"
#include "SoundManager.hpp"
#include "SurvivalSave.hpp"
#include "SurvivalStats.hpp"
#include "TextureAtlas.hpp"
#include "TextureAtlasLayout.hpp"
#include "TimeSave.hpp" // TIME-SAVE
#include "UiAssets.hpp"
#include "WaterAnimation.hpp"     // WATER_ANIM
#include "WaterFlow.hpp"          // WATER_FLOW
#include "WaterFlowAnimation.hpp" // WATER_FLOW_LOOK
#include "WeatherRenderer.hpp"    // WEATHER_COLUMNS
#include "World.hpp"
#include "entities/EntityType.hpp"    // REDSTONE_NETHER_MOBS
#include "entities/core/Breeding.hpp" // BREEDING
#include "entities/core/EntityManager.hpp"
#include "entities/core/Mob.hpp"             // REDSTONE_MOB_POTIONS
#include "entities/core/ProjectileRules.hpp" // PROJECTILE_RULES
#include "entities/mobs/PassiveMobSpawnRules.hpp"
#include "entities/mobs/hostile/creaking/Creaking.hpp" // CREAKING
#include "entities/mobs/hostile/creaking/CreakingModel.hpp"
#include "entities/mobs/hostile/creaking/CreakingSpawner.hpp"
#include "entities/mobs/hostile/creeper/Creeper.hpp"
#include "entities/mobs/hostile/creeper/CreeperModel.hpp"
#include "entities/mobs/hostile/enderman/Enderman.hpp" // REDSTONE_ENDERMAN
#include "entities/mobs/hostile/phantom/Phantom.hpp"   // REDSTONE_PHANTOM
#include "entities/mobs/hostile/pillager/Pillager.hpp" // PILLAGER
#include "entities/mobs/hostile/pillager/PillagerModel.hpp"
#include "entities/mobs/hostile/ravager/Ravager.hpp"            // RAID
#include "entities/mobs/hostile/silverfish/Silverfish.hpp"      // SILVERFISH
#include "entities/mobs/hostile/silverfish/SilverfishModel.hpp" // SILVERFISH
#include "entities/mobs/hostile/skeleton/Arrow.hpp"             // SKELETON
#include "entities/mobs/hostile/skeleton/Skeleton.hpp"
#include "entities/mobs/hostile/slime/Slime.hpp" // SLIME_FROG
#include "entities/mobs/hostile/spider/Spider.hpp"
#include "entities/mobs/hostile/spider/SpiderModel.hpp"
#include "entities/mobs/hostile/vex/Vex.hpp"     // RAID
#include "entities/mobs/hostile/witch/Witch.hpp" // REDSTONE_WITCH
#include "entities/mobs/hostile/zombie/Zombie.hpp"
#include "entities/mobs/hostile/zombie/ZombieModel.hpp"
#include "entities/mobs/passive/armadillo/Armadillo.hpp"
#include "entities/mobs/passive/armadillo/ArmadilloModel.hpp"
#include "entities/mobs/passive/axolotl/Axolotl.hpp" // AXOLOTL
#include "entities/mobs/passive/axolotl/AxolotlModel.hpp"
#include "entities/mobs/passive/bee/Bee.hpp"
#include "entities/mobs/passive/bee/BeeModel.hpp"
#include "entities/mobs/passive/camel/Camel.hpp"
#include "entities/mobs/passive/camel/CamelModel.hpp"
#include "entities/mobs/passive/cat/Cat.hpp"      // CAT
#include "entities/mobs/passive/cat/CatModel.hpp" // CAT
#include "entities/mobs/passive/chicken/Chicken.hpp"
#include "entities/mobs/passive/chicken/ChickenModel.hpp"
#include "entities/mobs/passive/cow/Cow.hpp"
#include "entities/mobs/passive/cow/CowModel.hpp"
#include "entities/mobs/passive/dolphin/Dolphin.hpp" // DOLPHIN
#include "entities/mobs/passive/dolphin/DolphinModel.hpp"
#include "entities/mobs/passive/donkey/Donkey.hpp"
#include "entities/mobs/passive/donkey/DonkeyModel.hpp"
#include "entities/mobs/passive/fish/Fish.hpp"
#include "entities/mobs/passive/fish/FishModel.hpp"
#include "entities/mobs/passive/fox/Fox.hpp"
#include "entities/mobs/passive/fox/FoxModel.hpp"
#include "entities/mobs/passive/frog/Frog.hpp"
#include "entities/mobs/passive/frog/Frogspawn.hpp" // TADPOLE
#include "entities/mobs/passive/frog/Tadpole.hpp"
#include "entities/mobs/passive/frog/TadpoleModel.hpp"
#include "entities/mobs/passive/goat/Goat.hpp"
#include "entities/mobs/passive/goat/GoatModel.hpp"
#include "entities/mobs/passive/horse/Horse.hpp"
#include "entities/mobs/passive/horse/HorseModel.hpp"
#include "entities/mobs/passive/irongolem/IronGolem.hpp"      // IRON_GOLEM
#include "entities/mobs/passive/irongolem/IronGolemBuilder.hpp"
#include "entities/mobs/passive/irongolem/IronGolemModel.hpp" // IRON_GOLEM
#include "entities/mobs/passive/llama/Llama.hpp"
#include "entities/mobs/passive/llama/LlamaModel.hpp"
#include "entities/mobs/passive/llama/LlamaSpit.hpp"
#include "entities/mobs/passive/nautilus/Nautilus.hpp"
#include "entities/mobs/passive/nautilus/NautilusModel.hpp"
#include "entities/mobs/passive/ocelot/Ocelot.hpp" // OCELOT_V1
#include "entities/mobs/passive/panda/Panda.hpp"   // PANDA_V1
#include "entities/mobs/passive/parrot/Parrot.hpp" // PARROT_V1
#include "entities/mobs/passive/pig/Pig.hpp"
#include "entities/mobs/passive/pig/PigModel.hpp"
#include "entities/mobs/passive/polarbear/PolarBear.hpp" // POLAR_BEAR
#include "entities/mobs/passive/rabbit/Rabbit.hpp"
#include "entities/mobs/passive/rabbit/RabbitModel.hpp"
#include "entities/mobs/passive/sheep/Sheep.hpp"
#include "entities/mobs/passive/sheep/SheepModel.hpp"
#include "entities/mobs/passive/snowman/Snowman.hpp"      // SNOWMAN
#include "entities/mobs/passive/snowman/SnowmanBuilder.hpp"
#include "entities/mobs/passive/snowman/SnowmanModel.hpp" // SNOWMAN
#include "entities/mobs/passive/armorstand/ArmorStand.hpp"
#include "Advancements.hpp"
#include "Leads.hpp"
#include "entities/mobs/passive/bat/Bat.hpp"
#include "entities/mobs/passive/itemframe/ItemFrame.hpp"
#include "entities/mobs/passive/trader/WanderingTrader.hpp"
#include "entities/mobs/passive/squid/Squid.hpp"
#include "entities/mobs/passive/squid/SquidModel.hpp"
#include "entities/mobs/passive/turtle/Turtle.hpp"     // TURTLE
#include "entities/mobs/passive/turtle/TurtleEggs.hpp" // TURTLE_EGGS
#include "entities/mobs/passive/turtle/TurtleModel.hpp"
#include "entities/mobs/passive/villager/Villager.hpp"
#include "entities/mobs/passive/villager/VillagerModel.hpp"
#include "entities/mobs/passive/villager/VillagerSave.hpp"      // VILLAGER-SAVE
#include "entities/mobs/passive/villager/VillagerTradeMenu.hpp" // VILLAGER_TRADES
#include "entities/mobs/passive/wolf/Wolf.hpp"
#include "entities/mobs/passive/wolf/WolfModel.hpp"
#include "entities/vehicles/Boat.hpp"     // BOAT
#include "entities/vehicles/Minecart.hpp" // RAILS
#include "entities/vehicles/VehicleSave.hpp"
#include <array>
#include <unordered_map> // MOB_POOF
#include <unordered_set> // SPIDER_LOOT

#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <random>
#include <string>
#include <utility>
#include <vector>

#ifndef OVERWORLD_BLOCK_ATLAS_PATH
#define OVERWORLD_BLOCK_ATLAS_PATH "assets/textures/atlas.png"
#endif

int craftItemUiTile(CraftItem item); // EATING_PARTICLES (defined in DroppedItems.cpp)

namespace {

int enchantingBookshelfCount(const World& world, int x, int y, int z) {
    int count = 0;
    for (int dy = 0; dy <= 1; ++dy) {
        for (int dz = -2; dz <= 2; ++dz) {
            for (int dx = -2; dx <= 2; ++dx) {
                if (std::max(std::abs(dx), std::abs(dz)) != 2 ||
                    (std::abs(dx) == 2 && std::abs(dz) == 2))
                    continue;
                Block shelf = Block::Air;
                Block gap = Block::Air;
                const int gapX = x + (dx == 0 ? 0 : dx / 2);
                const int gapZ = z + (dz == 0 ? 0 : dz / 2);
                if (world.tryGetBlockAtWorld(x + dx, y + dy, z + dz, shelf) &&
                    shelf == Block::Bookshelf && world.tryGetBlockAtWorld(gapX, y + 1, gapZ, gap) &&
                    gap == Block::Air) {
                    ++count;
                }
            }
        }
    }
    return std::min(count, 15);
}

bool playerTouchesNetherPortal(const World& world, Vec3 feet) {
    constexpr float epsilon = 0.0001f;
    const int minX = static_cast<int>(std::floor(feet.x - Player::Width * 0.5f + epsilon));
    const int maxX = static_cast<int>(std::floor(feet.x + Player::Width * 0.5f - epsilon));
    const int minY = static_cast<int>(std::floor(feet.y + epsilon));
    const int maxY = static_cast<int>(std::floor(feet.y + Player::Height - epsilon));
    const int minZ = static_cast<int>(std::floor(feet.z - Player::Width * 0.5f + epsilon));
    const int maxZ = static_cast<int>(std::floor(feet.z + Player::Width * 0.5f - epsilon));
    for (int x = minX; x <= maxX; ++x) {
        for (int y = minY; y <= maxY; ++y) {
            for (int z = minZ; z <= maxZ; ++z) {
                Block block = Block::Air;
                if (world.tryGetBlockAtWorld(x, y, z, block) &&
                    (block == Block::NetherPortalX || block == Block::NetherPortalZ)) {
                    return true;
                }
            }
        }
    }
    return false;
}

Camera camera;
float worldWeatherIntensity = 0.0f;
float worldThunderIntensity = 0.0f; // THUNDERSTORM: 0 = no storm, 1 = full thunderstorm
float worldLightningFlash = 0.0f;   // THUNDERSTORM: sky flash after a strike
int debugWeatherRequest = 0;        // THUNDERSTORM_KEY: 1 = force a storm, 2 = clear weather
bool firstMouse = true;
double lastMouseX = 0.0;
double lastMouseY = 0.0;
bool inventoryOpen = false;
bool craftingOpen = false;
bool furnaceOpen = false;
bool chestOpen = false;
bool signEditorOpen = false; // WOOD_SIGN_TEXT: the sign editor is on the screen
SignEditState signEdit;
bool brewingStandOpen = false;
bool stonecutterOpen = false;
bool anvilScreen = false;       // ANVIL
bool smithingScreen = false;    // SMITHING
bool grindstoneScreen = false;  // REDSTONE_GRINDSTONE
bool loomScreen = false;        // LOOM
int loomPattern = -1;           // none until one is clicked
int loomScroll = 0;             // first row shown in the loom's pattern grid
bool cartographyScreen = false; // CARTOGRAPHY: the stonecutter screen slot is the table's
bool merchantOpen = false;      // VILLAGER_TRADES: the trading screen
villager_trades::TradeMenu tradeMenu;
Entity* merchantVillager = nullptr; // the villager or WANDERING_TRADER being traded with

void setMerchantTrading(Entity* merchant, bool trading) {
    if (auto* villager = dynamic_cast<Villager*>(merchant))
        villager->setTrading(trading);
    else if (auto* trader = dynamic_cast<WanderingTrader*>(merchant))
        trader->setTrading(trading);
}
int merchantWheelRows = 0;            // wheel notches waiting to scroll the offer list
bool enchantingScreen = false;        // ENCHANTING: the same station container backs the table UI
std::uint32_t enchantingSeed = std::random_device{}();
int stonecutterWheelRows = 0; // STONECUTTER_SCROLL: wheel notches waiting to scroll the recipes
int stonecutterX = 0;
int stonecutterY = 0;
int stonecutterZ = 0;
int selectedStonecutterRecipe = -1;
RecipeBookState recipeBook;
Inventory* activeInventory = nullptr;

MobSound armorEquipSound(ArmorType armor) {
    switch (armor) {
    case ArmorType::NetheriteHelmet:
    case ArmorType::NetheriteChestplate:
    case ArmorType::NetheriteLeggings:
    case ArmorType::NetheriteBoots:
        return MobSound::PlayerEquipNetherite;
    case ArmorType::DiamondHelmet:
    case ArmorType::DiamondChestplate:
    case ArmorType::DiamondLeggings:
    case ArmorType::DiamondBoots:
        return MobSound::PlayerEquipDiamond;
    case ArmorType::IronHelmet:
    case ArmorType::IronChestplate:
    case ArmorType::IronLeggings:
    case ArmorType::IronBoots:
        return MobSound::PlayerEquipIron;
    default:
        return MobSound::PlayerEquipGeneric;
    }
}

void mouseCallback(GLFWwindow*, double x, double y) {
    if (inventoryOpen || craftingOpen || signEditorOpen)
        return; // WOOD_SIGN_TEXT
    if (firstMouse) {
        lastMouseX = x;
        lastMouseY = y;
        firstMouse = false;
    }
    camera.yaw += static_cast<float>(x - lastMouseX) * 0.12f;
    camera.pitch -= static_cast<float>(y - lastMouseY) * 0.12f;
    camera.pitch = std::clamp(camera.pitch, -85.0f, 85.0f);
    lastMouseX = x;
    lastMouseY = y;
}

void characterCallback(GLFWwindow*, unsigned int codepoint) {
    if (signEditorOpen) { // WOOD_SIGN_TEXT
        signEditAppend(signEdit, codepoint);
        return;
    }
    if ((inventoryOpen || craftingOpen) && recipeBook.open && recipeBook.searchFocused) {
        appendSearchCharacter(recipeBook, codepoint);
    }
}

void scrollCallback(GLFWwindow*, double, double yOffset) {
    if (yOffset == 0.0)
        return;
    if (merchantOpen) { // VILLAGER_TRADES
        merchantWheelRows += yOffset > 0.0 ? -1 : 1;
        return;
    }
    if (stonecutterOpen) { // STONECUTTER_SCROLL
        stonecutterWheelRows += yOffset > 0.0 ? -1 : 1;
        return;
    }
    if ((inventoryOpen || craftingOpen) && recipeBook.open) {
        recipeBook.page += yOffset > 0.0 ? -1 : 1; // clamped every frame in the main loop
        return;
    }
    if (inventoryOpen || craftingOpen || signEditorOpen || activeInventory == nullptr)
        return; // WOOD_SIGN_TEXT
    const std::size_t current = activeInventory->selectedHotbar();
    const std::size_t next =
        yOffset > 0.0 ? (current + Inventory::HotbarSlotCount - 1) % Inventory::HotbarSlotCount
                      : (current + 1) % Inventory::HotbarSlotCount;
    activeInventory->selectHotbar(next);
}

GLuint compileShader(GLenum kind, const char* source) {
    const GLuint shader = glCreateShader(kind);
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint success = GL_FALSE;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
    if (success == GL_FALSE) {
        char message[1024]{};
        glGetShaderInfoLog(shader, sizeof(message), nullptr, message);
        std::cerr << "Shader compilation failed: " << message << '\n';
        glDeleteShader(shader);
        return 0;
    }
    return shader;
}

GLuint createProgram() {
    constexpr const char* vertexSource = R"(#version 330 core
layout (location = 0) in vec3 position;
layout (location = 1) in vec2 textureCoordinates;
layout (location = 4) in float surfaceLight;
layout (location = 5) in vec4 vertexTint;
uniform mat4 projection;
uniform mat4 view;
uniform mat4 model;
uniform mat4 lightSpaceMatrix;
uniform float windTime;   // WIND_SWAY
out vec2 fragmentTextureCoordinates;
out float fragmentSurfaceLight;
out float fragmentBlockLight;   // SEA_FLOOR
out vec4 fragmentTint;
out vec4 fragmentLightSpacePosition;
out float fragmentViewDistance;
void main() {
    // WIND_SWAY: chunk meshes encode wind flags in the light value (+2 plant base,
    // +4 plant top, +6 leaves); decode them and bend the top of plants.
    float lightValue = surfaceLight;
    float blockLevel = floor(lightValue / 8.0);   // SEA_FLOOR: block light, +8 per level
    lightValue -= blockLevel * 8.0;
    fragmentBlockLight = blockLevel / 15.0;
    float windAmount = 0.0;
    if (lightValue > 5.5) { lightValue -= 6.0; windAmount = 0.35; }
    else if (lightValue > 3.5) { lightValue -= 4.0; windAmount = 1.0; }
    else if (lightValue > 1.5) { lightValue -= 2.0; }
    vec3 bentPosition = position;
    if (windAmount > 0.0) {
        vec3 wp = (model * vec4(position, 1.0)).xyz;
        float phase = windTime * 1.7 + wp.x * 0.55 + wp.z * 0.45;
        float gust = sin(phase) + 0.5 * sin(phase * 2.3 + wp.z * 0.8);
        bentPosition.x += gust * 0.05 * windAmount;
        bentPosition.z += cos(phase * 0.9 + wp.x * 0.3) * 0.035 * windAmount;
    }
    vec4 tint = vertexTint;
    if (tint.a < -0.5) {   // BANNER_WAVE: banner cloth
        float sway = -tint.a - 1.0;
        vec3 wp = (model * vec4(position, 1.0)).xyz;
        float phase = windTime * 2.2 + wp.x * 0.7 + wp.z * 0.6 - sway * 2.5;
        float swing = 0.5 + 0.5 * sin(phase);
        bentPosition.xz += tint.rg * swing * sway * 0.14;
        tint = vec4(1.0, 1.0, 1.0, 0.0);
    }
    vec4 worldPosition = model * vec4(bentPosition, 1.0);
    fragmentTextureCoordinates = textureCoordinates;
    fragmentSurfaceLight = lightValue;
    fragmentTint = tint;
    fragmentLightSpacePosition = lightSpaceMatrix * worldPosition;
    fragmentViewDistance = length((view * worldPosition).xyz);
    gl_Position = projection * view * worldPosition;
})";
    constexpr const char* fragmentSource = R"(#version 330 core
in vec2 fragmentTextureCoordinates;
in float fragmentSurfaceLight;
in float fragmentBlockLight;   // SEA_FLOOR
in vec4 fragmentTint;
in vec4 fragmentLightSpacePosition;
in float fragmentViewDistance;
uniform sampler2D textureAtlas;
uniform sampler2D glintTexture;   // ENCHANT_ITEM_GLINT
uniform int glintPass;
uniform float glintTime;
uniform sampler2D stonecutterSawTexture;
uniform vec4 stonecutterSawUvBounds;
uniform float stonecutterSawFrame;
uniform float stonecutterSawAvailable;
uniform sampler2D shadowMap;
uniform vec4 foliageUvBounds;
uniform vec4 jungleFoliageUvBounds;
uniform vec4 acaciaFoliageUvBounds;
uniform vec4 spruceFoliageUvBounds;
uniform vec4 birchFoliageUvBounds;
uniform vec4 cherryFoliageUvBounds;
uniform vec3 foliageTint;
uniform vec4 grassTopUvBounds;
uniform vec4 grassSideUvBounds;
uniform vec4 hurtTint;
uniform float daylight;
uniform float nightVision;   // NIGHT_VISION: 0 = off, 1 = on
uniform float emissive;   // REDSTONE_EMISSIVE: 1 = ignores the time of day (glowing eyes)
uniform float shadowsEnabled;
uniform float terrainPass;
uniform vec3 fogColor;
uniform float fogStart;
uniform float fogEnd;
out vec4 fragmentColor;
float shadowVisibility() {
    if (shadowsEnabled < 0.5) return 1.0;
    vec3 projected = fragmentLightSpacePosition.xyz / fragmentLightSpacePosition.w;
    projected = projected * 0.5 + 0.5;
    if (projected.z > 1.0 || projected.x < 0.0 || projected.x > 1.0
        || projected.y < 0.0 || projected.y > 1.0) return 1.0;
    vec2 texelSize = 1.0 / vec2(textureSize(shadowMap, 0));
    float visibility = 0.0;
    float bias = 0.0012;
    for (int x = -1; x <= 1; ++x) {
        for (int y = -1; y <= 1; ++y) {
            float closestDepth = texture(shadowMap,
                projected.xy + vec2(x, y) * texelSize).r;
            visibility += projected.z - bias <= closestDepth ? 1.0 : 0.0;
        }
    }
    return visibility / 9.0;
}
// Tints only the green fringe of a grass side (the dirt stays brown).
vec3 tintGrassFringe(vec3 rgb, vec3 tint) {
    float luminance = dot(rgb, vec3(0.299, 0.587, 0.114));
    float greenness = clamp((rgb.g - max(rgb.r, rgb.b)) * 6.0, 0.0, 1.0);
    return mix(rgb, vec3(luminance * 1.4) * tint, greenness);
}
bool insideBounds(vec4 bounds) {
    return fragmentTextureCoordinates.x >= bounds.x
        && fragmentTextureCoordinates.x <= bounds.z
        && fragmentTextureCoordinates.y >= bounds.y
        && fragmentTextureCoordinates.y <= bounds.w;
}
void main() {
    vec4 texel = texture(textureAtlas, fragmentTextureCoordinates);
    if (texel.a < 0.5) discard;
    if (glintPass != 0) {
        // ENCHANT_ITEM_GLINT: the whole glint texture is added over the item (one glint
        // texel per item pixel, turned by 10 degrees, scrolling), same as the inventory.
        vec2 itemPixel = fragmentTextureCoordinates * vec2(textureSize(textureAtlas, 0));
        vec2 glintUv = itemPixel / 128.0;
        glintUv = vec2(0.98480775 * glintUv.x - 0.17364818 * glintUv.y,
                       0.17364818 * glintUv.x + 0.98480775 * glintUv.y);
        float glintTicks = glintTime * 4000.0;
        glintUv += vec2(-mod(glintTicks, 110000.0) / 110000.0, mod(glintTicks, 30000.0) / 30000.0);
        fragmentColor = vec4(texture(glintTexture, fract(glintUv)).rgb, 0.8);
        return;
    }
    bool animatedStonecutterSaw = fragmentTint.a > 2.5;
    if (animatedStonecutterSaw && stonecutterSawAvailable > 0.5) {
        vec2 localUv = (fragmentTextureCoordinates - stonecutterSawUvBounds.xy)
            / (stonecutterSawUvBounds.zw - stonecutterSawUvBounds.xy);
        float frame = floor(stonecutterSawFrame);
        texel = texture(stonecutterSawTexture,
            vec2(clamp(localUv.x, 0.01, 0.99), (frame + clamp(localUv.y, 0.01, 0.99)) / 3.0));
        if (texel.a < 0.5) discard;
    }
    if (animatedStonecutterSaw) {
        // The saw has its own animated texture and needs no vertex tint.
    } else if (terrainPass > 0.5) {
        // Chunk meshes already carry biome and foliage tints in their vertices. Skip all
        // atlas-coordinate tint lookups here; those checks are only needed for item models.
        if (fragmentTint.a > 1.5) texel.rgb = tintGrassFringe(texel.rgb, fragmentTint.rgb);
        else if (fragmentTint.a > 0.5) texel.rgb *= fragmentTint.rgb;
    } else {
        if (fragmentTint.a > 1.5) {
            texel.rgb = tintGrassFringe(texel.rgb, fragmentTint.rgb);
        } else if (fragmentTint.a > 0.5) {
            texel.rgb *= fragmentTint.rgb;
        } else {
            // Item models need atlas-coordinate tint fallbacks; chunk terrain has per-vertex tints.
            bool oakLeaves = insideBounds(foliageUvBounds);
            bool jungleLeaves = insideBounds(jungleFoliageUvBounds);
            bool acaciaLeaves = insideBounds(acaciaFoliageUvBounds);
            if (oakLeaves) texel.rgb *= foliageTint;
            if (jungleLeaves) texel.rgb *= vec3(0.90, 1.0, 0.88);
            if (acaciaLeaves) texel.rgb *= vec3(0.68, 0.64, 0.17);   // VANILLA_COLOR: savanna foliage #AEA42A
            if (insideBounds(grassTopUvBounds)) texel.rgb *= vec3(0.57, 0.74, 0.35);
            else if (insideBounds(grassSideUvBounds)) {
                texel.rgb = tintGrassFringe(texel.rgb, vec3(0.57, 0.74, 0.35));
            }
        }
    }
    float shadow = mix(0.85, 1.0, shadowVisibility());
    // Adapt Minecraft's lightmap: curve sky and block light separately, then add
    // their coloured contributions. The mesh value already includes face shading
    // and ambient occlusion, so blend the curve gently to preserve those details.
    float skyLevel = clamp(daylight * fragmentSurfaceLight * shadow, 0.0, 1.0);
    float skyCurve = skyLevel / max(0.25, 4.0 - 3.0 * skyLevel);
    float skyBrightness = mix(skyLevel, skyCurve, 0.22);
    float blockLevel = clamp(fragmentBlockLight, 0.0, 1.0);
    float blockCurve = blockLevel / max(0.25, 4.0 - 3.0 * blockLevel);
    // LIGHTMAP_VANILLA: Minecraft's full curve for block light (no face shading is mixed in)
    const float BlockLightFactor = 1.0;
    float blockBrightness = blockCurve * BlockLightFactor;
    float blockParabola = (2.0 * blockLevel - 1.0) * (2.0 * blockLevel - 1.0);
    vec3 skyTint = mix(vec3(0.66, 0.78, 1.0), vec3(1.0),
                       smoothstep(0.25, 0.90, daylight));
    vec3 blockTint = mix(vec3(1.0, 0.847, 0.549), vec3(1.0), // #FFD88C
                         0.90 * blockParabola);
    vec3 lightColor = vec3(0.039)
        + skyTint * skyBrightness + blockTint * blockBrightness;
    lightColor = clamp(lightColor, vec3(0.025), vec3(1.0));
    // LIGHTMAP_VANILLA: Minecraft's brightness option (0 = off, 0.5 = Moody)
    const float LightmapBrightness = 0.0;
    {
        float biggest = max(max(lightColor.r, lightColor.g), lightColor.b);
        float inverted = 1.0 - biggest;
        float scaled = 1.0 - inverted * inverted * inverted * inverted;
        vec3 notGamma = lightColor * (scaled / max(biggest, 0.0001));
        lightColor = mix(lightColor, notGamma, LightmapBrightness);
    }
    // NIGHT_VISION: keep the world readable without removing its face shading.
    float nightVisionBrightness = max(max(lightColor.r, lightColor.g),
        max(lightColor.b, 0.55 + 0.40 * fragmentSurfaceLight * shadow));
    lightColor = mix(lightColor, vec3(nightVisionBrightness), nightVision);
    lightColor = mix(lightColor, vec3(1.0), emissive);   // REDSTONE_EMISSIVE
    // HURT_OVERLAY: tint first, then light, like Minecraft (red gets dark at night).
    texel.rgb = mix(texel.rgb, hurtTint.rgb, clamp(hurtTint.a, 0.0, 1.0));
    texel.rgb *= lightColor;
    vec3 surfaceColor = texel.rgb;
    float fogAmount = smoothstep(fogStart, fogEnd, fragmentViewDistance);
    fragmentColor = vec4(mix(surfaceColor, fogColor, fogAmount), texel.a);
})";

    const GLuint vertex = compileShader(GL_VERTEX_SHADER, vertexSource);
    if (vertex == 0)
        return 0;
    const GLuint fragment = compileShader(GL_FRAGMENT_SHADER, fragmentSource);
    if (fragment == 0) {
        glDeleteShader(vertex);
        return 0;
    }

    const GLuint program = glCreateProgram();
    glAttachShader(program, vertex);
    glAttachShader(program, fragment);
    glLinkProgram(program);
    glDeleteShader(vertex);
    glDeleteShader(fragment);

    GLint success = GL_FALSE;
    glGetProgramiv(program, GL_LINK_STATUS, &success);
    if (success == GL_FALSE) {
        char message[1024]{};
        glGetProgramInfoLog(program, sizeof(message), nullptr, message);
        std::cerr << "Shader program linking failed: " << message << '\n';
        glDeleteProgram(program);
        return 0;
    }
    return program;
}

} // namespace

// BEE_ANGER: every bee within `radius` blocks of `center` turns on the player
// for `seconds`.
static void angerBeesAround(EntityManager& manager, Vec3 center, float radius, float seconds) {
    for (const auto& entity : manager.entities()) {
        if (entity->mobType() != MobType::Bee)
            continue;
        const float dx = entity->position.x - center.x;
        const float dy = entity->position.y - center.y;
        const float dz = entity->position.z - center.z;
        if (dx * dx + dy * dy + dz * dz > radius * radius)
            continue;
        static_cast<Bee*>(entity.get())->anger(seconds);
    }
}

// REDSTONE_MOB_POTIONS: poison / slowness splashed onto mobs.
struct MobPotionState {
    float poison{0.0f};
    float poisonTick{0.0f};
    float slow{0.0f};
    float baseSpeed{-1.0f};
    bool seen{false};
};
static std::unordered_map<const Entity*, MobPotionState> g_mobPotion;

static float g_tridentChargeSeconds = 0.0f;            // REDSTONE_TRIDENT_CHARGE
static float g_riptideSpinSeconds = 0.0f;              // REDSTONE_TRIDENT_RIPTIDE
static std::unordered_set<const Entity*> g_riptideHit; // REDSTONE_TRIDENT_RIPTIDE

// REDSTONE_TRIDENT_ENCHANTS: gives a trident back, with its enchantments (the plain one stacks like
// any item).
static bool returnTridentToPlayer(Inventory& inventory, int loyalty, int impaling) {
    if (loyalty <= 0 && impaling <= 0)
        return inventory.add(CraftItem::Trident, 1) == 0;
    for (std::size_t slotIndex = 0; slotIndex < Inventory::SlotCount; ++slotIndex) {
        if (!inventory.slot(slotIndex).empty())
            continue;
        ItemStack stack{Block::Air, 1, ToolType::None, 0, CraftItem::Trident};
        stack.extraEnchantments[enchantmentIndex(EnchantmentId::Loyalty)] =
            static_cast<std::uint8_t>(loyalty);
        stack.extraEnchantments[enchantmentIndex(EnchantmentId::Impaling)] =
            static_cast<std::uint8_t>(impaling);
        return inventory.setSlot(slotIndex, stack);
    }
    return false;
}

// REDSTONE_TEST_KIT2
static bool stackHasEnchantmentsForKit(const ItemStack& s) {
    if (s.unbreakingLevel != 0 || s.efficiencyLevel != 0 || s.mending)
        return true;
    for (std::uint8_t level : s.extraEnchantments)
        if (level != 0)
            return true;
    return false;
}

int main() {
    if (glfwInit() != GLFW_TRUE) {
        std::cerr << "Could not initialize GLFW\n";
        return EXIT_FAILURE;
    }

    glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 3);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 3);
    glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);
    GLFWwindow* window = glfwCreateWindow(960, 540, "Mini Voxel", nullptr, nullptr);
    if (window == nullptr) {
        std::cerr << "Could not create the OpenGL window\n";
        glfwTerminate();
        return EXIT_FAILURE;
    }

    glfwMakeContextCurrent(window);
    glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_DISABLED);
    glfwSetCursorPosCallback(window, mouseCallback);
    glfwSetScrollCallback(window, scrollCallback);
    glfwSetCharCallback(window, characterCallback);
    glfwSwapInterval(1);
    if (glewInit() != GLEW_OK) {
        std::cerr << "Could not initialize GLEW\n";
        glfwDestroyWindow(window);
        glfwTerminate();
        return EXIT_FAILURE;
    }

    const GLuint program = createProgram();
    if (program == 0) {
        glfwDestroyWindow(window);
        glfwTerminate();
        return EXIT_FAILURE;
    }

    const char* configuredBlockAtlas = std::getenv("MINI_VOXEL_BLOCK_ATLAS");
    const std::string blockAtlasPath =
        configuredBlockAtlas != nullptr ? configuredBlockAtlas : OVERWORLD_BLOCK_ATLAS_PATH;
    const GLuint textureAtlas = loadTextureAtlas(blockAtlasPath);
    if (textureAtlas == 0) {
        glDeleteProgram(program);
        glfwDestroyWindow(window);
        glfwTerminate();
        return EXIT_FAILURE;
    }
    const char* configuredUiAtlas = std::getenv("MINI_VOXEL_UI_ATLAS");
    const std::string uiAtlasPath =
        configuredUiAtlas != nullptr ? configuredUiAtlas : "assets/textures/ui_atlas.png";
    const GLuint uiAtlas = loadTextureAtlas(uiAtlasPath);
    if (uiAtlas == 0) {
        glDeleteTextures(1, &textureAtlas);
        glDeleteProgram(program);
        glfwDestroyWindow(window);
        glfwTerminate();
        return EXIT_FAILURE;
    }

    UiAssets uiAssets = loadUiAssets("assets/textures");
    if (uiAssets.recipeSlotCraftable == 0 || uiAssets.recipeSlotUncraftable == 0) {
        std::cerr << "Warning: recipe slot textures were not loaded; "
                     "the UI will use fallback slot backgrounds.\\n";
    }
    float masterVolume = 0.35f;
    if (const char* configuredVolume = std::getenv("MINI_VOXEL_MASTER_VOLUME")) {
        char* end = nullptr;
        errno = 0;
        const float parsed = std::strtof(configuredVolume, &end);
        if (configuredVolume[0] == '\0' || end == configuredVolume || *end != '\0' ||
            errno == ERANGE || !std::isfinite(parsed)) {
            std::cerr << "Ignoring invalid MINI_VOXEL_MASTER_VOLUME value\n";
        } else {
            masterVolume = std::clamp(parsed, 0.0f, 1.0f);
        }
    }
    SoundManager soundManager;
    soundManager.initialize("assets/audio", masterVolume);
    ShadowMap shadowMap;
    WeatherRenderer weatherRenderer; // WEATHER_COLUMNS
    weatherRenderer.initialize();
    SkyRenderer skyRenderer;
    if (!skyRenderer.initialize()) {
        std::cerr << "Warning: sky shader unavailable; using a flat sky colour\n";
    }
    HandRenderer handRenderer;
    PlayerAvatar playerAvatar; // THIRD_PERSON
    {
        const char* configuredSkin = std::getenv("MINI_VOXEL_PLAYER_SKIN");
        handRenderer.initialize(
            configuredSkin != nullptr ? configuredSkin : "assets/textures/entity/player/steve.png");
    }
    {
        const char* avatarSkin = std::getenv("MINI_VOXEL_PLAYER_SKIN");
        if (!playerAvatar.initialize(
                avatarSkin != nullptr ? avatarSkin : "assets/textures/entity/player/steve.png")) {
            std::cerr << "Warning: player body unavailable; F5 view disabled\n";
        }
    }
    if (!shadowMap.initialize()) {
        std::cerr << "Warning: dynamic shadows are disabled\n";
    }
    // WATER_ANIM: frames are written next to the atlas by generate_atlas.py.
    WaterAnimation waterAnimation;
    if (!waterAnimation.initialize(
            textureAtlas,
            (std::filesystem::path(blockAtlasPath).parent_path() / "water_frames.bin").string())) {
        std::cerr << "Warning: water animation unavailable (run "
                     "assets/textures/generate_atlas.py); water stays still\n";
    }
    // FIRE_ANIM: frames are written next to the atlas by generate_atlas.py.
    FireAnimation fireAnimation;
    if (!fireAnimation.initialize(textureAtlas,
                                  std::filesystem::path(blockAtlasPath).parent_path().string())) {
        std::cerr << "Warning: fire animation unavailable (run "
                     "assets/textures/generate_atlas.py); fire stays still\n";
    }
    // WATER_FLOW_LOOK: animated flowing-water tile (frames written by
    // generate_atlas.py).
    WaterFlowAnimation waterFlowAnimation;
    if (!waterFlowAnimation.initialize(
            textureAtlas, std::filesystem::path(blockAtlasPath).parent_path().string())) {
        std::cerr << "Warning: flowing water animation unavailable (run "
                     "assets/textures/generate_atlas.py); flowing water stays still\n";
    }
    // LAVA_ANIM: animated lava tiles (frames written next to the atlas by
    // apply_lava_anim.py).
    LavaAnimation lavaStillAnimation;
    LavaAnimation lavaFlowAnimation;
    // PRISMARINE_ANIM: animate the vanilla prismarine and sea-lantern block
    // textures.
    LavaAnimation prismarineAnimation;
    LavaAnimation seaLanternAnimation;
    LavaAnimation oxidizedCopperLanternAnimation;
    {
        const std::string atlasDirectory =
            std::filesystem::path(blockAtlasPath).parent_path().string();
        if (!lavaStillAnimation.initialize(textureAtlas, atlasDirectory + "/lava_still_frames.bin",
                                           static_cast<int>(TextureTile::LavaStill)) ||
            !lavaFlowAnimation.initialize(textureAtlas, atlasDirectory + "/lava_flow_frames.bin",
                                          static_cast<int>(TextureTile::LavaFlowTile))) {
            std::cerr << "Warning: lava animation unavailable (run "
                         "apply_lava_anim.py); lava stays still\n";
        }
        if (!prismarineAnimation.initialize(textureAtlas, atlasDirectory + "/prismarine_frames.bin",
                                            static_cast<int>(TextureTile::PrismarineTexture))) {
            std::cerr << "Warning: prismarine animation unavailable; texture stays still\n";
        }
        if (!seaLanternAnimation.initialize(textureAtlas,
                                            atlasDirectory + "/sea_lantern_frames.bin",
                                            static_cast<int>(TextureTile::SeaLanternTexture))) {
            std::cerr << "Warning: sea-lantern animation unavailable; texture stays "
                         "still\n";
        }
        if (!oxidizedCopperLanternAnimation.initialize(
                textureAtlas, atlasDirectory + "/oxidized_copper_lantern_frames.bin",
                static_cast<int>(TextureTile::OxidizedCopperLanternTexture))) {
            std::cerr << "Warning: oxidized copper lantern animation unavailable; texture stays "
                         "still\n";
        }
    }
    CelestialRenderer celestialRenderer;
    if (!celestialRenderer.initialize("assets/textures/gui")) {
        std::cerr << "Warning: sun/moon textures unavailable; sky cycle will "
                     "continue without celestial bodies\n";
    }

    glEnable(GL_DEPTH_TEST);
    glUseProgram(program);
    glUniform1i(glGetUniformLocation(program, "textureAtlas"), 0);
    const AtlasUvRect foliageUv =
        TextureAtlasLayout::blockTileUv(static_cast<int>(TextureTile::Leaves));
    glUniform4f(glGetUniformLocation(program, "foliageUvBounds"), foliageUv.u0, foliageUv.vTop,
                foliageUv.u1, foliageUv.vBottom);
    glUniform3f(glGetUniformLocation(program, "foliageTint"), 0.47f, 0.67f,
                0.18f); // VANILLA_COLOR: plains foliage #77AB2F
    const auto setFoliageUvBounds = [program](const char* uniformName, TextureTile tile) {
        const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
        glUniform4f(glGetUniformLocation(program, uniformName), uv.u0, uv.vTop, uv.u1, uv.vBottom);
    };
    setFoliageUvBounds("jungleFoliageUvBounds", TextureTile::JungleLeaves);
    setFoliageUvBounds("acaciaFoliageUvBounds", TextureTile::AcaciaLeaves);
    setFoliageUvBounds("spruceFoliageUvBounds", TextureTile::SpruceLeaves);
    setFoliageUvBounds("birchFoliageUvBounds", TextureTile::BirchLeaves);
    setFoliageUvBounds("cherryFoliageUvBounds", TextureTile::CherryLeaves);
    setFoliageUvBounds("grassTopUvBounds", TextureTile::GrassTop);
    setFoliageUvBounds("grassSideUvBounds", TextureTile::GrassSide);
    constexpr std::uint64_t DefaultSeed = 1337;
    std::uint64_t requestedSeed = DefaultSeed;
    if (const char* configuredSeed = std::getenv("MINI_VOXEL_SEED")) {
        char* end = nullptr;
        errno = 0;
        const unsigned long long parsed = std::strtoull(configuredSeed, &end, 10);
        if (errno != ERANGE && end != configuredSeed && *end == '\0') {
            requestedSeed = static_cast<std::uint64_t>(parsed);
        } else {
            std::cerr << "Ignoring invalid MINI_VOXEL_SEED value\n";
        }
    }
    const char* configuredWorld = std::getenv("MINI_VOXEL_WORLD");
    const std::filesystem::path worldDirectory =
        configuredWorld != nullptr ? configuredWorld : "worlds/default";
    struct TntFuse {
        int x;
        int y;
        int z;
        float remaining;
        float flashTimer;
        float soundTimer;
        bool flashing;
    };
    std::vector<TntFuse> tntFuses;
    WaterFlow waterFlow; // WATER_FLOW
    LavaFlow lavaFlow;   // LAVA
    World world(worldDirectory, requestedSeed);
    const auto armTnt = [&](int x, int y, int z) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block) || !isTntBlock(block))
            return false;
        for (const TntFuse& fuse : tntFuses)
            if (fuse.x == x && fuse.y == y && fuse.z == z)
                return false;
        tntFuses.push_back({x, y, z, 4.0f, 0.2f, 0.0f, true});
        world.setBlockAtWorld(x, y, z, Block::TntFlashing);
        return true;
    };
    const auto chainTnt = [&](const std::vector<Vec3>& positions) {
        for (const Vec3 position : positions) {
            const int x = static_cast<int>(std::floor(position.x));
            const int y = static_cast<int>(std::floor(position.y));
            const int z = static_cast<int>(std::floor(position.z));
            bool alreadyFusing = false;
            for (const TntFuse& fuse : tntFuses)
                if (fuse.x == x && fuse.y == y && fuse.z == z)
                    alreadyFusing = true;
            if (!alreadyFusing) {
                tntFuses.push_back({x, y, z, 0.8f, 0.12f, 0.0f, true});
                world.setBlockAtWorld(x, y, z, Block::TntFlashing);
            }
        }
    };
    MapSystem::initialize(worldDirectory);                           // MAPS
    BannerPatterns::instance().load(worldDirectory);                 // BANNER_PATTERNS
    for (int pattern = 0; pattern < BannerPatternCount; ++pattern) { // BANNER_TEXTURES
        const std::string path =
            std::string("assets/textures/entity/banner/") + BannerPatternFiles[pattern] + ".png";
        LoadedImage image;
        if (std::filesystem::exists(path) && loadPngRgba(path, image) && image.width == 64 &&
            image.height == 64)
            bannerSetShape(pattern, image.rgba, image.width);
    }
    world.onBlockChanged = [&waterFlow, &lavaFlow, &world, &armTnt](int x, int y, int z) {
        waterFlow.notify(x, y, z);
        lavaFlow.notify(x, y, z); // LAVA
        Block source = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, source))
            return;
        constexpr int offsets[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, -1, 0},
                                       {0, 1, 0},  {0, 0, -1}, {0, 0, 1}};
        const auto hasSignal = [](Block block) {
            return block == Block::RedstoneBlock ||
                   (redstone::isRedstoneLever(block) && redstone::leverPowered(block)) ||
                   (redstone::isRedstoneButton(block) && redstone::buttonPressed(block)) ||
                   (redstone::isRedstoneTorch(block) && redstone::redstoneTorchLit(block)) ||
                   (redstone::isRepeater(block) && redstone::repeaterPowered(block)) ||
                   (redstone::isRedstoneDust(block) && redstone::dustStrength(block) > 0);
        };
        if (isTntBlock(source)) {
            for (const auto& offset : offsets) {
                Block neighbor = Block::Air;
                if (world.tryGetBlockAtWorld(x + offset[0], y + offset[1], z + offset[2],
                                             neighbor) &&
                    hasSignal(neighbor)) {
                    armTnt(x, y, z);
                    return;
                }
            }
        }
        // DESERT_TEMPLE: stepping on a plate
        if (redstone::isRedstonePressurePlate(source) &&
            redstone::pressurePlateStrength(source) > 0) {
            for (const auto& offset : offsets)
                armTnt(x + offset[0], y + offset[1], z + offset[2]);
            armTnt(x, y - 2, z);
            return;
        }
        if (!hasSignal(source))
            return;
        for (const auto& offset : offsets)
            armTnt(x + offset[0], y + offset[1], z + offset[2]);
    };
    DroppedItems droppedItems;
    DroppedItems carriedBlockRenderer; // REDSTONE_ENDERMAN_BLOCKS: blocks in
                                       // enderman hands
    EntityManager entityManager;
    // BREEDING: how a baby of each species is made (variant from the biome it is
    // born in).
    entityManager.setBabyFactory([](MobType type, Vec3 position,
                                    World& babyWorld) -> std::unique_ptr<Entity> {
        const BiomeType biome = babyWorld.biomeAtWorld(static_cast<int>(std::floor(position.x)),
                                                       static_cast<int>(std::floor(position.z)));
        switch (type) {
        case MobType::Cow:
            return std::make_unique<Cow>(position, CowModel::variantForBiome(biome), true);
        case MobType::Sheep:
            return std::make_unique<Sheep>(position, true);
        case MobType::Pig:
            return std::make_unique<Pig>(position, PigModel::variantForBiome(biome), true);
        case MobType::Chicken:
            return std::make_unique<Chicken>(position, true, ChickenModel::variantForBiome(biome));
        case MobType::Goat:
            return std::make_unique<Goat>(position, true);
        case MobType::Fox:
            return std::make_unique<Fox>(position, true, FoxModel::variantForBiome(biome));
        case MobType::Rabbit:
            return std::make_unique<Rabbit>(position, true,
                                            RabbitModel::variantForBiome(biome, 0.5f));
        case MobType::Horse: { // BREED_EQUINES: a foal with a random coat
            static std::mt19937 foalRandom{std::random_device{}()};
            std::uniform_int_distribution<int> coat(
                0, static_cast<int>(HorseModel::Variant::Count) - 1);
            return std::make_unique<Horse>(position, true,
                                           static_cast<HorseModel::Variant>(coat(foalRandom)));
        }
        case MobType::Donkey:
            return std::make_unique<Donkey>(position, true);
        case MobType::Mule: // MULE: the foal of a horse and a donkey
            return std::make_unique<Donkey>(position, true, true);
        case MobType::Camel:
            return std::make_unique<Camel>(position, true); // HAY_BALE
        case MobType::Llama: {
            static std::mt19937 llamaFoalRandom{std::random_device{}()};
            std::uniform_int_distribution<int> coat(
                0, static_cast<int>(LlamaModel::Variant::Count) - 1);
            return std::make_unique<Llama>(position, true,
                                           static_cast<LlamaModel::Variant>(coat(llamaFoalRandom)));
        }
        case MobType::PolarBear:
            return std::make_unique<PolarBear>(position, true); // BREED_POLAR
        case MobType::Ocelot:
            return std::make_unique<Ocelot>(position, true); // OCELOT_V1
        case MobType::Cat: { // CAT: the kitten of two tamed cats is tamed and stands
            auto kitten = std::make_unique<Cat>(position, true, Cat::randomVariant());
            kitten->tame(false);
            return kitten;
        }
        case MobType::Panda:
            return std::make_unique<Panda>(position, true,
                                           Panda::randomVariant()); // PANDA_V2 // PANDA_V1
        case MobType::Nautilus:
            return std::make_unique<Nautilus>(position, true); // BREED_NAUTILUS
        case MobType::Wolf: { // WOLF_TAME: the pup of two tamed wolves is tamed and
                              // stands
            auto pup = std::make_unique<Wolf>(position, true, WolfModel::variantForBiome(biome));
            pup->tame(false);
            return pup;
        }
        default:
            return nullptr;
        }
    });
    if (!ZombieModel::initialize())
        std::cerr << "Zombie model unavailable\n";
    if (!CreakingModel::initialize())
        std::cerr << "Creaking model unavailable\n"; // CREAKING
    if (!SkeletonModel::initialize())
        std::cerr << "Skeleton model unavailable\n"; // SKELETON
    if (!PillagerModel::initialize())
        std::cerr << "Pillager model unavailable\n"; // PILLAGER
    if (!VexModel::initialize())
        std::cerr << "Vex model unavailable\n"; // RAID
    if (!RavagerModel::initialize())
        std::cerr << "Ravager model unavailable\n"; // RAID
    if (!WitchModel::initialize())
        std::cerr << "Witch model unavailable\n"; // REDSTONE_WITCH
    if (!SpiderModel::initialize())
        std::cerr << "Spider model unavailable\n";
    if (!CreeperModel::initialize())
        std::cerr << "Creeper model unavailable\n";
    if (!PhantomModel::initialize())
        std::cerr << "Phantom model unavailable\n"; // REDSTONE_PHANTOM
    if (!EndermanModel::initialize())
        std::cerr << "Enderman model unavailable\n"; // REDSTONE_ENDERMAN
    if (!SheepModel::initialize())
        std::cerr << "Sheep model unavailable\n";
    if (!CowModel::initialize())
        std::cerr << "Cow model unavailable\n";
    if (!PigModel::initialize())
        std::cerr << "Pig model unavailable\n";
    if (!CamelModel::initialize())
        std::cerr << "Camel model unavailable\n";
    if (!RabbitModel::initialize())
        std::cerr << "Rabbit model unavailable\n";
    if (!NautilusModel::initialize())
        std::cerr << "Nautilus model unavailable\n";
    if (!GoatModel::initialize())
        std::cerr << "Goat model unavailable\n";
    if (!FoxModel::initialize())
        std::cerr << "Fox model unavailable\n";
    if (!WolfModel::initialize())
        std::cerr << "Wolf model unavailable\n";
    if (!BeeModel::initialize())
        std::cerr << "Bee model unavailable\n";
    if (!ChickenModel::initialize())
        std::cerr << "Chicken model unavailable\n";
    if (!LlamaModel::initialize())
        std::cerr << "Llama model unavailable\n";
    if (!PandaModel::initialize())
        std::cerr << "Panda model unavailable\n"; // PANDA_V1
    if (!OcelotModel::initialize())
        std::cerr << "Ocelot model unavailable\n"; // OCELOT_V1
    if (!ParrotModel::initialize())
        std::cerr << "Parrot model unavailable\n"; // PARROT_V1
    if (!PolarBearModel::initialize())
        std::cerr << "Polar bear model unavailable\n"; // POLAR_BEAR
    if (!SlimeModel::initialize())
        std::cerr << "Slime model unavailable\n"; // SLIME_FROG
    if (!FrogModel::initialize())
        std::cerr << "Frog model unavailable\n";
    if (!TadpoleModel::initialize())
        std::cerr << "Tadpole model unavailable\n"; // TADPOLE
    if (!MinecartModel::initialize())
        std::cerr << "Minecart model unavailable\n"; // RAILS
    if (!BoatModel::initialize())
        std::cerr << "Boat model unavailable\n"; // BOAT
    if (!DonkeyModel::initialize())
        std::cerr << "Donkey model unavailable\n";
    if (!SnowmanModel::initialize()) // SNOWMAN
        std::cerr << "Snowman model unavailable\n";
    if (!CatModel::initialize()) // CAT
        std::cerr << "Cat skins unavailable\n";
    if (!SilverfishModel::initialize()) // SILVERFISH
        std::cerr << "Silverfish / endermite models unavailable\n";
    if (!IronGolemModel::initialize()) // IRON_GOLEM
        std::cerr << "Iron golem model unavailable\n";
    if (!HorseModel::initialize())
        std::cerr << "Horse model unavailable\n";
    if (!ArmadilloModel::initialize())
        std::cerr << "Armadillo model unavailable\n";
    if (!FishModel::initialize())
        std::cerr << "Fish model unavailable\n";
    if (!AxolotlModel::initialize())
        std::cerr << "Axolotl model unavailable\n"; // AXOLOTL
    if (!Bat::initialize())
        std::cerr << "Bat model unavailable\n";
    if (!SquidModel::initialize())
        std::cerr << "Squid model unavailable\n";
    if (!TurtleModel::initialize())
        std::cerr << "Turtle model unavailable\n"; // TURTLE
    if (!DolphinModel::initialize())
        std::cerr << "Dolphin model unavailable\n"; // DOLPHIN
    if (!VillagerModel::initialize())
        std::cerr << "Villager model unavailable\n";
    if (!carriedBlockRenderer.initializeRenderer()) { // REDSTONE_ENDERMAN_BLOCKS
        std::cerr << "Carried-block renderer unavailable\n";
    }
    if (!droppedItems.initializeRenderer()) {
        std::cerr << "Could not initialize dropped-item renderer\n";
        droppedItems.clearRenderer();
        world.clear();
        glDeleteTextures(1, &uiAtlas);
        glDeleteTextures(1, &textureAtlas);
        glDeleteProgram(program);
        glfwDestroyWindow(window);
        glfwTerminate();
        return EXIT_FAILURE;
    }
    ParticleEngine particleEngine;
    AmbientParticles& ambientParticles = particleEngine.ambient(); // AMBIENT_PARTICLES
    const auto spawnDescribedParticle =
        [&particleEngine](const std::string& description, Vec3 position, Vec3 velocity, float red,
                          float green, float blue, float size, float lifetime, float gravity = 0.0f,
                          float drag = 0.0f, float terminalSpeed = 0.0f,
                          bool collideWithWorld = false, float restitution = 0.0f,
                          float floorFriction = 0.7f, bool reverseFrameOrder = false,
                          bool animateFrames = true, float startAge = 0.0f) {
            ParticleSpawnOptions options;
            options.red = red;
            options.green = green;
            options.blue = blue;
            options.size = size;
            options.lifetime = lifetime;
            options.gravityAcceleration = gravity;
            options.drag = drag;
            options.terminalSpeed = terminalSpeed;
            options.collideWithWorld = collideWithWorld;
            options.restitution = restitution;
            options.floorFriction = floorFriction;
            options.reverseFrameOrder = reverseFrameOrder;
            options.useAnimationFrames = animateFrames;
            options.startAge = startAge;
            return particleEngine.createDescribedParticle(description, position, velocity, options);
        };
    const auto spawnDescribedPotionBurst = [&spawnDescribedParticle, &ambientParticles](
                                               Vec3 feet, float red, float green, float blue) {
        for (int index = 0; index < 14; ++index) {
            const float angle = ambientParticles.random01() * 6.28318530718f;
            const float outward = 0.6f + ambientParticles.random01() * 0.6f;
            const float height = 0.2f + ambientParticles.random01() * 1.4f;
            const float lifetime = 0.5f + ambientParticles.random01() * 0.4f;
            spawnDescribedParticle(
                "instant_effect",
                Vec3{feet.x + std::cos(angle) * 0.6f, feet.y + height,
                     feet.z + std::sin(angle) * 0.6f},
                Vec3{std::cos(angle) * outward, 0.2f + height * 0.35f, std::sin(angle) * outward},
                red, green, blue, 0.20f + ambientParticles.random01() * 0.1f, lifetime, -0.12f,
                0.65f, 0.7f, true, 0.0f, 0.7f, true);
        }
    };
    const auto spawnDamageIndicators = [&spawnDescribedParticle, &ambientParticles](Vec3 center,
                                                                                    int count) {
        count = std::clamp(count, 0, 10);
        for (int index = 0; index < count; ++index) { // JAVA_PLAYER
            const auto spread = [&ambientParticles]() { // roughly a gaussian
                return (ambientParticles.random01() + ambientParticles.random01() +
                        ambientParticles.random01() - 1.5f) * 2.0f;
            };
            const float grey = 0.6f + ambientParticles.random01() * 0.3f;
            spawnDescribedParticle("damage_indicator",
                                   center + Vec3{spread() * 0.1f, 0.0f, spread() * 0.1f},
                                   Vec3{spread() * 1.6f, 8.0f + spread() * 1.6f, spread() * 1.6f},
                                   grey, grey, grey, 0.15f + ambientParticles.random01() * 0.15f,
                                   1.0f, 8.0f, 7.13f, 0.0f, false, 0.0f, 0.7f, false, false);
        }
    };
    const auto spawnDescribedPortal = [&spawnDescribedParticle, &ambientParticles](Vec3 feet,
                                                                                   int count) {
        for (int index = 0; index < count; ++index) {
            const float brightness = 0.65f + ambientParticles.random01() * 0.35f;
            spawnDescribedParticle("portal",
                                   Vec3{feet.x + (ambientParticles.random01() - 0.5f) * 0.9f,
                                        feet.y + ambientParticles.random01() * 2.9f,
                                        feet.z + (ambientParticles.random01() - 0.5f) * 0.9f},
                                   Vec3{(ambientParticles.random01() - 0.5f) * 0.35f,
                                        0.08f + ambientParticles.random01() * 0.35f,
                                        (ambientParticles.random01() - 0.5f) * 0.35f},
                                   brightness * 0.58f, brightness * 0.16f, brightness * 0.78f,
                                   0.11f + ambientParticles.random01() * 0.07f,
                                   0.65f + ambientParticles.random01() * 0.65f);
        }
    };
    const auto spawnDescribedExplosion = [&spawnDescribedParticle, &ambientParticles](Vec3 center,
                                                                                      float power) {
        const float spread = std::max(0.5f, power * 0.45f);
        const float scale = std::max(0.4f, power / 3.0f);
        const auto around = [&ambientParticles](float radius) {
            return Vec3{(ambientParticles.random01() - 0.5f) * 2.0f * radius,
                        (ambientParticles.random01() - 0.5f) * 2.0f * radius,
                        (ambientParticles.random01() - 0.5f) * 2.0f * radius};
        };
        for (int tick = 0; tick < 8; ++tick) { // MC_PARTICLES
            const float size = 4.0f * scale * (1.0f - static_cast<float>(tick) / 16.0f);
            for (int index = 0; index < 6; ++index) {
                const float grey = 0.4f + ambientParticles.random01() * 0.6f;
                spawnDescribedParticle("explosion", center + around(2.0f) + around(2.0f), Vec3{}, grey,
                                       grey, grey, size,
                                       0.3f + ambientParticles.random01() * 0.15f, 0.0f, 0.0f,
                                       0.0f, false, 0.0f, 0.7f, false, true,
                                       -static_cast<float>(tick) * 0.05f);
            }
        }
        const int puffs = 8 + static_cast<int>(power * 2.0f);
        for (int index = 0; index < puffs; ++index) {
            const Vec3 velocity{(ambientParticles.random01() - 0.5f) * 0.8f,
                                0.4f + ambientParticles.random01() * 0.8f,
                                (ambientParticles.random01() - 0.5f) * 0.8f};
            const float size = (0.9f + ambientParticles.random01() * 0.9f) * scale;
            const float lifetime = 1.0f + ambientParticles.random01() * 0.8f;
            const float startAge = -ambientParticles.random01() * 0.2f;
            spawnDescribedParticle("large_smoke", center + around(spread), velocity, 0.55f, 0.55f,
                                   0.55f, size, lifetime, -0.12f, 0.05f, 0.0f, false, 0.0f, 0.7f,
                                   true, true, startAge);
        }
        const int sparks = 6 + static_cast<int>(power * 1.5f);
        for (int index = 0; index < sparks; ++index) {
            const float angle = ambientParticles.random01() * 6.28318530718f;
            const float speed = 2.0f + ambientParticles.random01() * 3.0f;
            const Vec3 velocity{std::cos(angle) * speed, 1.5f + ambientParticles.random01() * 3.0f,
                                std::sin(angle) * speed};
            const float size = 0.08f + ambientParticles.random01() * 0.05f;
            const float lifetime = 0.5f + ambientParticles.random01() * 0.5f;
            spawnDescribedParticle("firework", center + around(spread * 0.4f), velocity, 1.0f, 0.6f,
                                   0.2f, size, lifetime, 1.8f, 0.02f, 0.0f, false, 0.0f, 0.7f,
                                   false, true);
        }
    };
    const auto spawnVillagerTradeMood =
        [&spawnDescribedParticle, &ambientParticles](Villager* villager, const char* description) {
            if (villager == nullptr)
                return;
            const Vec3 head{villager->position.x,
                            villager->position.y + std::max(1.35f, villager->height * 0.82f),
                            villager->position.z};
            for (int index = 0; index < 5; ++index) {
                const float angle = ambientParticles.random01() * 6.28318530718f;
                const float radius = ambientParticles.random01() * 0.28f;
                spawnDescribedParticle(
                    description,
                    head + Vec3{std::cos(angle) * radius, ambientParticles.random01() * 0.22f,
                                std::sin(angle) * radius},
                    Vec3{std::cos(angle) * 0.08f, 0.28f + ambientParticles.random01() * 0.18f,
                         std::sin(angle) * 0.08f},
                    1.0f, 1.0f, 1.0f, 0.22f, 0.75f, -0.08f, 0.04f);
            }
        };
    float potionSwirlTimer = 0.0f; // POTION_FX
    // MOB_POOF: last known state of every mob, to puff a cloud when a dying one
    // is removed.
    struct DeathTrack {
        Vec3 position{};
        float width{0.6f};
        float height{1.0f};
        bool seen{false};
        bool puffed{false}; // MOB_POOF_V2: the cloud was already spawned for this mob
        bool creeper{false};
    };
    std::unordered_map<const Entity*, DeathTrack> deathTracks;
    Vec3 poofBlastCenter{};
    float poofBlastTimer = 0.0f;
    BlockBreakParticles& breakParticles = particleEngine.blockFragments();
    if (!particleEngine.initializeRenderers("assets/textures/particle")) {
        std::cerr << "Could not initialize particle engine renderers\n";
        droppedItems.clearRenderer();
        world.clear();
        glDeleteTextures(1, &uiAtlas);
        glDeleteTextures(1, &textureAtlas);
        glDeleteProgram(program);
        glfwDestroyWindow(window);
        glfwTerminate();
        return EXIT_FAILURE;
    }
    std::vector<DroppedItem> savedDroppedItems;
    std::string droppedItemsError;
    const bool droppedItemsLoaded =
        loadDroppedItems(worldDirectory, savedDroppedItems, droppedItemsError);
    if (!droppedItemsLoaded) {
        std::cerr << "Could not load dropped items: " << droppedItemsError << '\n';
    } else {
        for (const DroppedItem& item : savedDroppedItems) {
            const bool hasExtraEnchantments =
                std::any_of(item.extraEnchantments.begin(), item.extraEnchantments.end(),
                            [](std::uint8_t level) { return level != 0; });
            const bool enrichedStack =
                item.tool != ToolType::None || item.armor != ArmorType::None ||
                item.unbreakingLevel != 0 || item.mending || item.efficiencyLevel != 0 ||
                hasExtraEnchantments || item.craftItem == CraftItem::EnchantedBook;
            const bool restored =
                enrichedStack ? droppedItems.spawnStack(
                                    {item.type, item.count, item.tool, item.durability,
                                     item.craftItem, item.armor, item.unbreakingLevel, item.mending,
                                     item.efficiencyLevel, item.extraEnchantments},
                                    item.position, item.velocity, item.grounded, item.age)
                : item.craftItem == CraftItem::None
                    ? droppedItems.spawnStack(item.type, item.count, item.position, item.velocity,
                                              item.grounded, item.age)
                    : droppedItems.spawnCraftStack(item.craftItem, item.count, item.position,
                                                   item.velocity, item.grounded, item.age);
            if (!restored) {
                std::cerr << "Could not restore a saved dropped item\n";
                break;
            }
            droppedItems.markLastAsNether(item.netherDimension);
        }
    }
    Inventory inventory;
    activeInventory = &inventory;
    ItemStack carried{};
    std::string inventoryError;
    std::error_code inventoryPathError;
    const bool inventorySaveExists =
        std::filesystem::exists(worldDirectory / "player_inventory.dat", inventoryPathError);
    if (inventoryPathError) {
        std::cerr << "Could not inspect player inventory save: " << inventoryPathError.message()
                  << '\n';
    }
    const bool inventoryLoaded = loadInventory(worldDirectory, inventory, carried, inventoryError);
    if (!inventoryLoaded) {
        std::cerr << "Could not load player inventory; using empty inventory: " << inventoryError
                  << '\n';
    }
    const bool newPlayerInventory = inventoryLoaded && !inventoryPathError && !inventorySaveExists;
    if (newPlayerInventory) {
        bool starterItemsReady = true;
        if (!inventory.setSlot(Inventory::MainSlotCount, {Block::Stonecutter, 1})) {
            starterItemsReady = false;
        }
        if (!inventory.setSlot(Inventory::MainSlotCount + 1, {Block::ComposterReady, 1}) ||
            !inventory.selectHotbar(1)) {
            starterItemsReady = false;
        }
        if (!inventory.setSlot(Inventory::MainSlotCount + 2, {Block::OakSign0, 1})) {
            starterItemsReady = false;
        }
        if (inventory.add(CraftItem::Emerald, 64) != 0)
            starterItemsReady = false;
        if (inventory.add(Block::Stone, 3) != 0)
            starterItemsReady = false;
        if (inventory.add(CraftItem::IronIngot, 1) != 0)
            starterItemsReady = false;
        if (inventory.add(CraftItem::EmptyGlassBottle, 3) != 0)
            starterItemsReady = false;
        if (inventory.add(CraftItem::GoldIngot, 5) != 0)
            starterItemsReady = false;
        if (inventory.add(CraftItem::GoldNugget, 3) != 0)
            starterItemsReady = false;
        if (inventory.add(CraftItem::Furnace, 1) != 0)
            starterItemsReady = false;
        for (const CraftItem dye :
             {CraftItem::OrangeDye, CraftItem::YellowDye, CraftItem::WhiteDye, CraftItem::RedDye,
              CraftItem::BrownDye, CraftItem::LightGrayDye}) {
            if (inventory.add(dye, 1) != 0)
                starterItemsReady = false;
        }
        for (const ToolType tool : {ToolType::IronPickaxe, ToolType::IronAxe, ToolType::IronShovel,
                                    ToolType::IronHoe, ToolType::IronSword}) {
            if (!inventory.addTool(tool))
                starterItemsReady = false;
        }
        if (!starterItemsReady) {
            std::cerr << "Could not initialize the starter items\n";
        }
    }
    // COPPER_GRATE_TEST_KIT: give an existing save materials once when it has no
    // copper building blocks yet, without replacing or topping up a player's
    // stock.
    int copperBuildingBlocks = 0;
    for (const Block block :
         {Block::CopperBlock, Block::ExposedCopperBlock, Block::WeatheredCopperBlock,
          Block::OxidizedCopperBlock, Block::CutCopperBlock, Block::ExposedCutCopperBlock,
          Block::WeatheredCutCopperBlock, Block::OxidizedCutCopperBlock, Block::ChiseledCopperBlock,
          Block::ExposedChiseledCopperBlock, Block::WeatheredChiseledCopperBlock,
          Block::OxidizedChiseledCopperBlock, Block::CopperGrate, Block::ExposedCopperGrate,
          Block::WeatheredCopperGrate, Block::OxidizedCopperGrate}) {
        copperBuildingBlocks += inventory.count(block);
    }
    if (!newPlayerInventory && copperBuildingBlocks == 0) {
        inventory.add(Block::CopperBlock, 8);
        inventory.add(Block::CutCopperBlock, 4);
    }
    // TRIM_KITS: puffer/saddle kit removed
    // TRIM_KITS: blackstone/netherrack kit removed
    // TRIM_KITS: the first piston kit was removed (REDSTONE_KIT gives the same)
    // REDSTONE_KIT: redstone test kit (top-up on every launch; remove this block
    // when done).
    {
        if (inventory.count(CraftItem::RedstoneDust) < 64)
            inventory.add(CraftItem::RedstoneDust, 64 - inventory.count(CraftItem::RedstoneDust));
        if (inventory.count(redstone::pistonBlock(1, false, false)) < 8)
            inventory.add(redstone::pistonBlock(1, false, false),
                          8 - inventory.count(redstone::pistonBlock(1, false, false)));
        if (inventory.count(redstone::pistonBlock(1, true, false)) < 8)
            inventory.add(redstone::pistonBlock(1, true, false),
                          8 - inventory.count(redstone::pistonBlock(1, true, false)));
        if (inventory.count(Block::RedstoneBlock) < 16)
            inventory.add(Block::RedstoneBlock, 16 - inventory.count(Block::RedstoneBlock));
        if (inventory.count(Block::RedstoneLeverFloorXOff) < 6)
            inventory.add(Block::RedstoneLeverFloorXOff,
                          6 - inventory.count(Block::RedstoneLeverFloorXOff));
        if (inventory.count(Block::RedstoneLamp) < 4)
            inventory.add(Block::RedstoneLamp, 4 - inventory.count(Block::RedstoneLamp));
        if (inventory.count(redstone::repeaterBlock(redstone::RepeaterFacing::North, 1, false)) < 4)
            inventory.add(redstone::repeaterBlock(redstone::RepeaterFacing::North, 1, false),
                          4 - inventory.count(redstone::repeaterBlock(
                                  redstone::RepeaterFacing::North, 1, false)));
        if (inventory.count(redstone::redstoneTorchBlock(redstone::TorchMount::Floor, true)) < 4)
            inventory.add(redstone::redstoneTorchBlock(redstone::TorchMount::Floor, true),
                          4 - inventory.count(
                                  redstone::redstoneTorchBlock(redstone::TorchMount::Floor, true)));
    }
    // SMITHING_KIT: what a smithing table is made of (2 iron ingots over 4 planks)
    for (const auto& [item, wanted] : {std::pair{CraftItem::IronIngot, 2},
                                       std::pair{CraftItem::WoodenPlanks, 4}}) {
        const int missing = wanted - inventory.count(item);
        if (missing > 0)
            inventory.add(item, missing);
    }
    if (inventory.count(CraftItem::Minecart) < 1)
        inventory.add(CraftItem::Minecart, 10);
    // REDSTONE_DISPENSER: test kit (top-up on every launch; remove this block
    // when done).
    {
        if (inventory.count(redstone::dispenserBlock(false, 0, false)) < 1)
            inventory.add(redstone::dispenserBlock(false, 0, false),
                          1 - inventory.count(redstone::dispenserBlock(false, 0, false)));
        if (inventory.count(redstone::dispenserBlock(true, 0, false)) < 1)
            inventory.add(redstone::dispenserBlock(true, 0, false),
                          1 - inventory.count(redstone::dispenserBlock(true, 0, false)));
    }
    // PLATE_KIT: one pressure plate of every type (top-up on every launch; remove
    // this block when done).
    {
        for (int plateVariant = 0;
             plateVariant <= static_cast<int>(redstone::PressurePlateVariant::HeavyWeighted);
             ++plateVariant) {
            const Block plateItem = redstone::pressurePlateBlock(
                static_cast<redstone::PressurePlateVariant>(plateVariant), 0);
            if (inventory.count(plateItem) < 1)
                inventory.add(plateItem, 1);
        }
    }
    // PLAYER_BOW / STARTER_BOW: test kit - top up to 1 bow and 16 arrows (remove
    // this block when done).
    {
        if (inventory.count(CraftItem::Bow) < 1)
            inventory.add(CraftItem::Bow, 1);
        if (inventory.count(CraftItem::Trident) < 1) // REDSTONE_TRIDENT_ITEM
            inventory.add(CraftItem::Trident, 1);
        const int arrowsHave = inventory.count(CraftItem::Arrow);
        if (arrowsHave < 16)
            inventory.add(CraftItem::Arrow, 16 - arrowsHave);
    }
    // HOPPER_KIT: hopper test kit - top up to 4 hoppers and 2 chests (remove when
    // done).
    {
        if (inventory.count(CraftItem::Hopper) < 4)
            inventory.add(CraftItem::Hopper, 4 - inventory.count(CraftItem::Hopper));
        if (inventory.count(CraftItem::Chest) < 2)
            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));
        if (inventory.count(redstone::crafterBlock(0, false)) < 2) // CRAFTER
            inventory.add(redstone::crafterBlock(0, false),
                          2 - inventory.count(redstone::crafterBlock(0, false)));
        if (inventory.count(CraftItem::HoneyBottle) < 4) // HONEY_BOTTLE
            inventory.add(CraftItem::HoneyBottle, 4 - inventory.count(CraftItem::HoneyBottle));
        if (inventory.count(Block::HoneyBlock) < 4) // HONEY_BLOCK
            inventory.add(Block::HoneyBlock, 4 - inventory.count(Block::HoneyBlock));
        if (inventory.count(redstone::copperBulbBlock(0, false, false)) < 4) // COPPER_BULB
            inventory.add(redstone::copperBulbBlock(0, false, false),
                          4 - inventory.count(redstone::copperBulbBlock(0, false, false)));
        if (inventory.count(redstone::tripwireHookBlock(0, false, false)) < 2) // TRIPWIRE
            inventory.add(redstone::tripwireHookBlock(0, false, false),
                          2 - inventory.count(redstone::tripwireHookBlock(0, false, false)));
        if (inventory.count(CraftItem::String) < 8)
            inventory.add(CraftItem::String, 8 - inventory.count(CraftItem::String));
        if (inventory.count(Block::TrappedChest) < 2) // TRAPPED_CHEST
            inventory.add(Block::TrappedChest, 2 - inventory.count(Block::TrappedChest));
    }
    // TRIM_KITS
    SurvivalStats survival;
    std::error_code survivalPathError;
    const bool survivalSaveExists =
        std::filesystem::exists(worldDirectory / "player_survival.dat", survivalPathError);
    bool survivalSaveAllowed = !survivalPathError;
    if (survivalPathError) {
        std::cerr << "Could not inspect player survival save: " << survivalPathError.message()
                  << '\n';
    } else if (survivalSaveExists) {
        std::string survivalError;
        if (!loadSurvivalStats(worldDirectory, survival, survivalError)) {
            survivalSaveAllowed = false;
            std::cerr << "Could not load player survival stats; using defaults: " << survivalError
                      << '\n';
        }
    }
    loadExperience(worldDirectory, survival); // missing file = level 0
    // ENCHANTING_GLINT_TEST_KIT: keep one practical enchanting setup available
    // in both new and existing worlds so the table and glint can be tried at
    // once.
    for (const auto& entry : {std::pair<Block, int>{Block::EnchantingTable, 1},
                              {Block::Bookshelf, 15},
                              {Block::Obsidian, 8}}) {
        const int missing = entry.second - inventory.count(entry.first);
        if (missing > 0)
            inventory.add(entry.first, missing);
    }
    for (const auto& entry : {std::pair<CraftItem, int>{CraftItem::LapisLazuli, 64},
                              {CraftItem::Book, 8},
                              {CraftItem::Diamond, 8}}) {
        const int missing = entry.second - inventory.count(entry.first);
        if (missing > 0)
            inventory.add(entry.first, missing);
    }
    const auto hasTool = [&](ToolType type, bool enchanted) {
        for (const ItemStack& stack : inventory.slotsView()) {
            if (!stack.isTool() || stack.tool != type)
                continue;
            const bool hasEnchantment =
                stack.efficiencyLevel != 0 || stack.unbreakingLevel != 0 ||
                std::any_of(stack.extraEnchantments.begin(), stack.extraEnchantments.end(),
                            [](std::uint8_t level) { return level != 0; });
            if (hasEnchantment == enchanted)
                return true;
        }
        return false;
    };
    if (!hasTool(ToolType::DiamondPickaxe, false))
        inventory.addTool(ToolType::DiamondPickaxe);
    if (!hasTool(ToolType::DiamondPickaxe, true)) {
        const ToolDefinition* definition = toolDefinition(ToolType::DiamondPickaxe);
        if (definition != nullptr) {
            ItemStack enchantedPickaxe;
            enchantedPickaxe.count = 1;
            enchantedPickaxe.tool = ToolType::DiamondPickaxe;
            enchantedPickaxe.durability = definition->maximumDurability;
            enchantedPickaxe.efficiencyLevel = 5;
            enchantedPickaxe.unbreakingLevel = 3;
            enchantedPickaxe.extraEnchantments[enchantmentIndex(EnchantmentId::Fortune)] = 3;
            for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
                if (inventory.slot(slot).empty() && inventory.setSlot(slot, enchantedPickaxe))
                    break;
            }
        }
    }
    if (!inventory.count(CraftItem::EnchantedBook)) {
        ItemStack enchantedBook;
        enchantedBook.count = 1;
        enchantedBook.craftItem = CraftItem::EnchantedBook;
        enchantedBook.efficiencyLevel = 5;
        for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
            if (inventory.slot(slot).empty() && inventory.setSlot(slot, enchantedBook))
                break;
        }
    }
    bool hasUnenchantedDiamondChestplate = false;
    bool hasEnchantedDiamondChestplate = false;
    for (const ItemStack& stack : inventory.slotsView()) {
        if (!stack.isArmor() || stack.armor != ArmorType::DiamondChestplate)
            continue;
        if (stack.unbreakingLevel > 0)
            hasEnchantedDiamondChestplate = true;
        else
            hasUnenchantedDiamondChestplate = true;
    }
    if (!hasUnenchantedDiamondChestplate)
        inventory.addArmor(ArmorType::DiamondChestplate);
    if (!hasEnchantedDiamondChestplate) {
        ItemStack enchantedChestplate;
        enchantedChestplate.count = 1;
        enchantedChestplate.armor = ArmorType::DiamondChestplate;
        enchantedChestplate.durability = armorMaximumDurability(ArmorType::DiamondChestplate);
        enchantedChestplate.unbreakingLevel = 3;
        for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
            if (inventory.slot(slot).empty() && inventory.setSlot(slot, enchantedChestplate))
                break;
        }
    }
    constexpr int EnchantingTestLevel = 100;
    if (survival.experienceLevel() < EnchantingTestLevel) {
        int pointsNeeded = -survival.experiencePoints();
        for (int level = survival.experienceLevel(); level < EnchantingTestLevel; ++level) {
            pointsNeeded += SurvivalStats::pointsForNextLevel(level);
        }
        survival.addExperience(pointsNeeded);
    }
    // MINI_VOXEL_KIT=1 ./build/mini_voxel tops up a test kit; only tops up,
    // so repeated runs do not pile up.
    if (const char* kit = std::getenv("MINI_VOXEL_KIT");
        kit != nullptr && kit[0] != '\0' && kit[0] != '0') {
        const Block kitBlocks[] = {Block::Cobblestone,
                                   Block::CoalOre,
                                   Block::IronOre,
                                   Block::DeepslateCoalOre,
                                   Block::DeepslateIronOre,
                                   Block::DiamondOre,
                                   Block::DeepslateDiamondOre,
                                   Block::CopperOre,
                                   Block::DeepslateCopperOre,
                                   Block::GoldOre,
                                   Block::DeepslateGoldOre,
                                   Block::Sand,
                                   Block::Gravel,
                                   Block::Stone,
                                   Block::Deepslate,
                                   Block::Bedrock};
        for (const Block block : kitBlocks) {
            const int missing = Inventory::MaximumStackSize - inventory.count(block);
            if (missing > 0)
                inventory.add(block, missing);
        }
        for (int color = 0; color < 16; ++color) {
            const Block powder =
                static_cast<Block>(static_cast<int>(Block::WhiteConcretePowder) + color);
            const int missing = Inventory::MaximumStackSize - inventory.count(powder);
            if (missing > 0)
                inventory.add(powder, missing);
        }
        for (const CraftItem item :
             {CraftItem::WoodenPlanks, CraftItem::Stick, CraftItem::Coal, CraftItem::RawIron,
              CraftItem::RawCopper, CraftItem::RawGold, CraftItem::Carrot, CraftItem::GoldNugget,
              CraftItem::RabbitFoot, CraftItem::Pufferfish, CraftItem::GlowstoneDust,
              CraftItem::GoldenApple}) { // STARTER_CARROTS
            const int missing = Inventory::MaximumStackSize - inventory.count(item);
            if (missing > 0)
                inventory.add(item, missing);
        }
        // FIX_ROWS: always carry one saddle (nautilus / horse tests).
        if (inventory.count(CraftItem::Saddle) < 1)
            inventory.add(CraftItem::Saddle, 1);
        for (const ToolType tool :
             {ToolType::StonePickaxe, ToolType::StoneAxe, ToolType::IronPickaxe, ToolType::IronAxe,
              ToolType::IronShovel, ToolType::IronHoe, ToolType::IronSword}) {
            bool owned = false;
            for (const ItemStack& stack : inventory.slotsView()) {
                if (stack.isTool() && stack.tool == tool)
                    owned = true;
            }
            if (!owned)
                inventory.addTool(tool);
        }
    }
    InventoryUI inventoryUI;
    inventoryUI.setAssets(&uiAssets);
    if (!inventoryUI.initialize()) {
        std::cerr << "Could not initialize inventory UI\n";
        breakParticles.clearRenderer();
        ambientParticles.clearRenderer();
        droppedItems.clearRenderer();
        world.clear();
        glDeleteTextures(1, &uiAtlas);
        glDeleteTextures(1, &textureAtlas);
        glDeleteProgram(program);
        glfwDestroyWindow(window);
        glfwTerminate();
        return EXIT_FAILURE;
    }
    Player player({8.0f, static_cast<float>(world.terrainHeightAt(8, 20) + 1), 20.0f});
    SignRenderer signRenderer; // WOOD_SIGN_TEXT
    if (!signRenderer.initialize()) {
        std::cerr << "Warning: the text of the signs cannot be drawn\n";
    }
    BlockOutline outline;
    if (!outline.isValid()) {
        world.clear();
        outline.clear();
        inventoryUI.clear();
        breakParticles.clearRenderer();
        ambientParticles.clearRenderer();
        droppedItems.clearRenderer();
        glDeleteTextures(1, &uiAtlas);
        glDeleteTextures(1, &textureAtlas);
        glDeleteProgram(program);
        glfwDestroyWindow(window);
        glfwTerminate();
        return EXIT_FAILURE;
    }
    // MAPS_STARTER: once per world a ready map and the cartography table kit
    {
        const std::filesystem::path starterMarker = worldDirectory / "maps" / "starter_given";
        std::error_code starterError;
        if (!std::filesystem::exists(starterMarker, starterError)) {
            const int starterMapId =
                MapSystem::createMap(static_cast<int>(std::floor(player.position().x)),
                                     static_cast<int>(std::floor(player.position().z)));
            if (starterMapId > 0) {
                Inventory starterInventory = inventory;
                bool mapPlaced = false;
                for (std::size_t index = 0; index < Inventory::SlotCount && !mapPlaced; ++index) {
                    if (starterInventory.slot(index).empty()) {
                        mapPlaced = starterInventory.setSlot(
                            index, ItemStack{Block::Air, 1, ToolType::None, starterMapId,
                                             CraftItem::FilledMap});
                    }
                }
                (void)starterInventory.add(Block::CartographyTable, 1);
                (void)starterInventory.add(CraftItem::Paper, 16);
                (void)starterInventory.add(CraftItem::Compass, 1);
                (void)starterInventory.add(CraftItem::EmptyMap, 2);
                if (mapPlaced) {
                    inventory = starterInventory;
                    std::ofstream marker(starterMarker, std::ios::trunc);
                    if (marker)
                        marker << "1\n";
                }
            }
        }
    }
    // NETHERITE_KIT: once per world. It replaces the hotbar and the first two main slots.
    {
        const std::filesystem::path kitMarker = worldDirectory / "netherite_kit_given";
        std::error_code kitError;
        if (inventoryLoaded && !std::filesystem::exists(kitMarker, kitError)) {
            const auto put = [&](std::size_t slot, ItemStack stack) {
                (void)inventory.setSlot(slot, stack);
            };
            const auto item = [](CraftItem craft, int count) {
                return ItemStack{Block::Air, count, ToolType::None, 0, craft};
            };
            const std::size_t bar = Inventory::MainSlotCount;
            put(bar + 0, {Block::Air, 1, ToolType::DiamondPickaxe, 1000}); // used: damage is kept
            (void)inventory.setEnchantments(bar + 0, 3, true);
            put(bar + 1, {Block::Air, 1, ToolType::DiamondSword, 1561});
            put(bar + 2, {Block::Air, 1, ToolType::None, 0, CraftItem::None,
                          ArmorType::DiamondChestplate});
            put(bar + 3, {Block::SmithingTable, 1});
            put(bar + 4, item(CraftItem::NetheriteIngot, 8));
            put(bar + 5, item(CraftItem::CraftingTable, 1));
            put(bar + 6, item(CraftItem::Furnace, 1));
            put(bar + 7, item(CraftItem::AncientDebris, 8));
            put(bar + 8, item(CraftItem::Coal, 16));
            put(0, item(CraftItem::NetheriteScrap, 4));
            put(1, item(CraftItem::GoldIngot, 8));
            (void)inventory.selectHotbar(0);
            std::ofstream marker(kitMarker, std::ios::trunc);
            marker << "1\n";
        }
    }
    // ENCHANT_ONLY_KIT: MINI_VOXEL_ENCHANT_ONLY=1 ./mini_voxel starts with an
    // empty inventory and only what is needed to try the enchanting table (the
    // saved inventory of this world is replaced when the game saves, so use a
    // test world). Without the variable: no change.
    if (const char* enchantOnly = std::getenv("MINI_VOXEL_ENCHANT_ONLY");
        enchantOnly != nullptr && enchantOnly[0] != '\0' && enchantOnly[0] != '0') {
        for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
            (void)inventory.setSlot(slot, ItemStack{});
        }
        (void)inventory.add(Block::EnchantingTable, 1);
        (void)inventory.add(Block::Bookshelf, 15);
        (void)inventory.add(CraftItem::LapisLazuli, 64);
        (void)inventory.add(CraftItem::Book, 1);
        inventory.addTool(ToolType::DiamondPickaxe);
        inventory.addTool(ToolType::DiamondSword);
        inventory.addArmor(ArmorType::DiamondChestplate);
    }
    // CRAFTER_ONLY_KIT: starts with an otherwise empty inventory for focused
    // Crafter testing.
    if (const char* crafterOnly = std::getenv("MINI_VOXEL_CRAFTER_ONLY");
        crafterOnly != nullptr && crafterOnly[0] != '\0' && crafterOnly[0] != '0') {
        for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
            (void)inventory.setSlot(slot, ItemStack{});
        }
        carried = {};
        (void)inventory.add(redstone::crafterBlock(0, false), 1);
        for (const ToolType tool : {ToolType::IronPickaxe, ToolType::IronAxe, ToolType::IronShovel,
                                    ToolType::IronHoe, ToolType::IronSword}) {
            (void)inventory.addTool(tool);
        }
    }
    player.syncCamera(camera);
    std::cout << "Biome preview: O Frozen Ocean, P Deep Frozen Ocean, "
                 "M Swamp (teleport)\n";
    bool leftMouseWasDown = false;
    bool rightMouseWasDown = false;
    bool escapeKeyWasDown = false;
    bool inventoryKeyWasDown = false;
    bool craftingKeyWasDown = false;
    std::array<bool, 10> biomePreviewKeyWasDown{};
    bool mangroveKeyWasDown = false;                  // MANGROVE_TELEPORT
    std::vector<std::pair<int, int>> mangroveVisited; // swamps already visited by the key
    // LUSH_TELEPORT
    bool lushCaveKeyWasDown = false;
    std::vector<std::pair<int, int>> lushCaveVisited; // lush caves already visited by the key
    struct LushTeleportTarget {
        bool active{false};
        int x{0};
        int y{0}; // floor height of the chamber at (x, z)
        int z{0};
        float waited{0.0f};
    };
    LushTeleportTarget lushTeleport;
    // STRUCTURE_TELEPORT: Shift+F11 = nearest desert well, Shift+F12 = nearest pillager outpost
    bool structureWellKeyWasDown = false;
    bool structureOutpostKeyWasDown = false;
    bool structureVillageKeyWasDown = false;
    std::vector<std::pair<int, int>> structureVillageVisited;
    bool templeKeyWasDown = false; // DESERT_TEMPLE
    std::vector<std::pair<int, int>> templeVisited;
    bool treasureKeyWasDown = false; // BURIED_TREASURE
    std::vector<std::pair<int, int>> treasureVisited;
    bool swampHutKeyWasDown = false; // SWAMP_HUT
    std::vector<std::pair<int, int>> swampHutVisited;
    std::array<bool, 3> structureMoreKeyWasDown{};
    std::array<std::vector<std::pair<int, int>>, 3> structureMoreVisited;
    std::vector<std::pair<int, int>> structureWellVisited;
    std::vector<std::pair<int, int>> structureOutpostVisited;
    struct StructureTeleportTarget {
        bool active{false};
        int x{0};
        int y{0};
        int z{0};
        int distance{8}; // how far from the middle you want to stand
        const char* name{""};
        float waited{0.0f};
    };
    StructureTeleportTarget structureTeleport;
    bool thirdPerson = false;      // THIRD_PERSON (F5)
    bool thirdPersonFront = false; // THIRD_PERSON_FRONT: the camera is in front of the player
    bool cameraKeyWasDown = false;
    bool bowKitKeyWasDown = false; // BOW_KEY
    bool nightVision = false;      // NIGHT_VISION (L)
    bool nightVisionKeyWasDown = false;
    bool setNightKeyWasDown = false;
    SceneBuffer sceneBuffer; // RENDER_SCALE (F4)
    bool scaleKeyWasDown = false;
    bool debugScreen = false; // DEBUG_F3 (F3)   GPU_PASSES
    bool debugKeyWasDown = false;
    DebugOverlay debugOverlay;
    bool worldMouseBlockedUntilRelease = false;
    int craftingGridSize = 2;
    std::array<ItemStack, 9> craftingGrid{};
    ArmorStand::loadAll(worldDirectory, entityManager); // ARMOR_STAND
    Advancements advancements; // ADVANCEMENTS
    advancements.load(worldDirectory);
    ItemFrame::loadAll(worldDirectory, entityManager); // ITEM_FRAME
    SignManager signs; // WOOD_SIGN_TEXT
    {
        std::string signLoadError;
        if (!loadSigns(worldDirectory, signs, signLoadError)) {
            std::cerr << "Could not load signs: " << signLoadError << '\n';
        }
    }
    // The sign editor: `fresh` starts with an empty text, otherwise the text of
    // the sign is edited.
    const auto openSignEditor = [&](int signX, int signY, int signZ, bool fresh) {
        signEdit = SignEditState{};
        signEdit.x = signX;
        signEdit.y = signY;
        signEdit.z = signZ;
        if (!fresh) {
            if (const SignText* existing = signs.find(signX, signY, signZ)) {
                signEdit.text = *existing;
            }
        }
        signEdit.measure = [&uiAssets](const std::string& line) {
            float table[256];
            SignRenderer::fontTable(uiAssets, table);
            return signLineWidth(table, line);
        };
        signEditorOpen = true;
    };
    const auto closeSignEditor = [&]() {
        signs.set(signEdit.x, signEdit.y, signEdit.z, signEdit.text);
        std::string signSaveError;
        if (!saveSigns(worldDirectory, signs, signSaveError)) {
            std::cerr << "Could not save signs: " << signSaveError << '\n';
        }
        signEditorOpen = false;
        signEdit = SignEditState{};
        firstMouse = true;
    };
    ChestManager chests;
    ChestAnimation chestAnimation; // CHEST_ANIMATION
    BellAnimation bellAnimation;   // BELL
    int chestX = 0;
    int chestY = 0;
    int chestZ = 0;
    bool barrelBlockOpened = false;
    bool trappedChestScreen = false; // TRAPPED_CHEST: the chest screen shows a trapped chest
    bool hopperScreenOpen = false;   // HOPPER_UI: the chest screen shows a hopper (5 slots)
    {
        std::string chestLoadError;
        if (!loadChests(worldDirectory, chests, chestLoadError)) {
            std::cerr << "Could not load chests: " << chestLoadError << '\n';
        }
    }
    FurnaceManager furnaces;
    int furnaceX = 0;
    int furnaceY = 0;
    int furnaceZ = 0;
    Block furnaceScreenBlock = Block::Furnace;
    int brewingStandX = 0;
    int brewingStandY = 0;
    int brewingStandZ = 0;
    float brewingProgress = 0.0f;
    StatusEffects statusEffects;
    {
        std::string furnaceLoadError;
        if (!loadFurnaces(worldDirectory, furnaces, furnaceLoadError)) {
            std::cerr << "Could not load furnaces: " << furnaceLoadError << '\n';
        }
    }
    MiningProgress miningProgress;
    float meleeCooldown = 0.0f;
    Entity* lastHitMob = nullptr; // for kill experience
    bool lastHitWasZombie = false;
    double lastHitTime = -10.0;
    float cactusDamageCooldown = 0.0f;
    FireManager fires; // FIRE
    // DRIPSTONE_INTERACTION: drops, falling stalactites and slow growth (see
    // BlockInteraction.cpp).
    DripstoneManager dripstone;
    LushPlantManager lushPlants; // LUSH_PHASE3
    dripstoneEvents().onDrip = [&](int x, int y, int z, bool lava) {
        // The drop starts at the bottom of the tip (5/16 of the cell up) and falls.
        const Vec3 tip{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.3125f,
                       static_cast<float>(z) + 0.5f};
        spawnDescribedParticle(lava ? "dripping_lava" : "dripping_water", tip,
                               Vec3{0.0f, 0.0f, 0.0f}, lava ? 1.0f : 0.72f, lava ? 0.32f : 0.86f,
                               lava ? 0.04f : 1.0f, 0.20f, 3.0f, 9.0f, 0.12f, 9.0f, true, 0.0f);
        soundManager.playDripstoneDrip(tip, camera.position, camera.yaw);
    };
    dripstoneEvents().onStalactiteFall = [&](int x, int z, int topY, int tipY, int landingY,
                                             int length) {
        (void)topY;
        const Vec3 landing{static_cast<float>(x) + 0.5f, static_cast<float>(landingY) + 1.0f,
                           static_cast<float>(z) + 0.5f};
        soundManager.playStalactiteLand(landing, camera.position, camera.yaw);
        breakParticles.spawnBurst(Block::DripstoneBlock,
                                  Vec3{static_cast<float>(x), static_cast<float>(landingY) + 1.0f,
                                       static_cast<float>(z)});
        // DRIPSTONE_FALLING: it has landed. The pieces break into items, one per
        // cell.
        (void)tipY;
        for (int i = 0; i < length; ++i) {
            droppedItems.spawn(
                Block::PointedDripstoneUpTip,
                Vec3{static_cast<float>(x) + 0.5f,
                     static_cast<float>(landingY) + 1.3f + 0.15f * static_cast<float>(i),
                     static_cast<float>(z) + 0.5f});
        }
    };
    // While a stalactite falls it hurts whatever it touches, once each: the
    // player and the mobs.
    dripstoneEvents().onStalactiteTouch = [&](int x, int topY, int tipY, int z, float fallDistance,
                                              int length, StalactiteImpact& impact) {
        const int damage = stalactiteDamage(length, fallDistance);
        if (damage <= 0)
            return;
        if (!impact.playerHit) {
            for (int y = tipY; y <= topY && !impact.playerHit; ++y) {
                impact.playerHit = player.intersectsBlock(x, y, z);
            }
            if (impact.playerHit && survival.damage(static_cast<float>(damage), inventory)) {
                soundManager.playGlobalSound(MobSound::PlayerHurt);
            }
        }
        for (const auto& entity : entityManager.entities()) {
            if (entity->dying || entity->dead)
                continue;
            if (std::find(impact.hitEntities.begin(), impact.hitEntities.end(), entity.get()) !=
                impact.hitEntities.end()) {
                continue;
            }
            const float half = entity->width * 0.5f;
            const bool inColumn = entity->position.x + half > static_cast<float>(x) + 0.3f &&
                                  entity->position.x - half < static_cast<float>(x) + 0.7f &&
                                  entity->position.z + half > static_cast<float>(z) + 0.3f &&
                                  entity->position.z - half < static_cast<float>(z) + 0.7f &&
                                  entity->position.y < static_cast<float>(topY) + 1.0f &&
                                  entity->position.y + entity->height > static_cast<float>(tipY);
            if (!inColumn)
                continue;
            impact.hitEntities.push_back(entity.get());
            entity->hurt(static_cast<float>(damage), {0.0f, 2.0f, 0.0f});
        }
    };
    float fireBurnTimer = 0.0f;
    // HOLD_TO_EAT: hold the right mouse button with food in hand, like Minecraft.
    constexpr float EatFirstBiteSeconds = 0.35f;
    constexpr float EatBiteInterval = 0.2f; // a bite every 4 ticks
    float eatTimer = -1.0f;                 // seconds eaten so far, -1 = not eating
    float eatBiteTimer = 0.0f;
    std::size_t eatSlot = 0;
    // HOLD_TO_DRINK: potions are drunk like food: hold the right mouse button.
    constexpr float DrinkSeconds = 1.6f; // 32 ticks, same as vanilla
    float drinkTimer = -1.0f;            // seconds drunk so far, -1 = not drinking
    float drinkSoundTimer = 0.0f;
    std::size_t drinkSlot = 0;
    float fireDamageCooldown = 0.0f;
    float sleepTimer = -1.0f; // BED: -1 = awake
    bool sleepSkipped = false;
    const char* sleepMessage = "";
    float sleepMessageTimer = 0.0f;
    float shieldRaise = 0.0f;
    float rabbitSpawnTimer = 2.0f;
    float beeSpawnTimer = 5.0f;
    float fishSpawnTimer = 8.0f;
    float axolotlSpawnTimer = 20.0f;   // AXOLOTL
    float glowSquidSpawnTimer = 25.0f; // GLOW_SQUID
    float batSpawnTimer = 10.0f;       // BAT
    float squidSpawnTimer = 14.0f;
    float turtleSpawnTimer = 12.0f;     // TURTLE
    TurtleEggs::State turtleEggState;   // TURTLE_EGGS
    float dolphinSpawnTimer = 18.0f;    // DOLPHIN
    Nautilus* riddenNautilus = nullptr; // NAUTILUS_RIDE
    bool nautilusDashKeyWasDown = false;
    Minecart* riddenMinecart = nullptr; // MINECART_RIDE
    Boat* riddenBoat = nullptr;         // BOAT
    Boat* openBoat = nullptr;           // chest boat whose chest is on screen
    Minecart* openCart = nullptr;       // CHEST_MINECART: whose chest is on screen
    constexpr int CartChestY = -1000;   // a chest slot no real block can use
    Nautilus* nautilusScreen = nullptr; // NAUTILUS_SCREEN: the nautilus whose screen is open
    float nautilusSpawnTimer = 20.0f;
    float lushFishSpawnTimer = 25.0f; // LUSH_EXTRAS
    float camelSpawnTimer = 12.0f;
    float llamaSpawnTimer = 25.0f;
    float polarBearSpawnTimer = 30.0f; // POLAR_BEAR
    float parrotSpawnTimer = 12.0f;    // PARROT_V1
    float ocelotSpawnTimer = 15.0f;    // OCELOT_V1
    float pandaSpawnTimer = 10.0f;     // PANDA_V1
    float slimeSpawnTimer = 25.0f;     // SLIME_FROG
    float frogspawnSpawnTimer = 20.0f; // TADPOLE
    float frogSpawnTimer = 15.0f;
    float donkeySpawnTimer = 20.0f;
    float horseSpawnTimer = 14.0f;
    float armadilloSpawnTimer = 10.0f;
    float spiderSpawnTimer = 5.0f;
    float creeperSpawnTimer = 7.0f;
    float passiveAnimalSpawnTimer = 4.0f;
    float goatSpawnTimer = 25.0f;
    float foxSpawnTimer = 20.0f;
    float zombieSpawnTimer = 4.0f;
    std::mt19937 naturalMobSpawnRandom{std::random_device{}()};
    float footstepDistance = 0.0f;
    float walkDistance = 0.0f; // metres walked, drives the view bobbing
    float bobAmount = 0.0f;
    float swimHandBlend = 0.0f; // THIRD_PERSON
    float swimHandPhase = 0.0f;
    float sprintBlend = 0.0f;               // 0 = walking, 1 = sprinting (smoothed)
    float handExposure = 1.0f;              // how much sky the player sees (dims the hand)
    constexpr float ViewBobStrength = 1.0f; // 0 turns view bobbing off
    constexpr float InteractionDistance = 4.5f;
    world.update(static_cast<int>(std::floor(player.position().x)),
                 static_cast<int>(std::floor(player.position().z)));
    bool dropKeyWasDown = false;
    bool backspaceWasDown = false;
    bool enterWasDown = false;
    std::array<bool, 9> numberKeyWasDown{};
    double lastSlotClickTime = -10.0;
    int lastSlotClickIndex = -1;
    enum class DragButton { None, Left, Right };
    enum class DragSlotKind { None, Inventory, Crafting, Chest, Furnace, BrewingStand };
    struct DragSlot {
        DragSlotKind kind{DragSlotKind::None};
        int index{-1};
        bool operator==(const DragSlot& other) const {
            return kind == other.kind && index == other.index;
        }
    };
    struct DragTarget {
        DragSlot slot;
        ItemStack initialStack;
    };
    DragButton dragButton = DragButton::None;
    DragSlot dragSource;
    std::vector<DragTarget> dragTargets;
    ItemStack dragStackTemplate{};
    int dragStackCount = 0;
    const auto dropStack = [&](const ItemStack& stack) {
        if (stack.empty())
            return false;
        const Vec3 f = camera.forward();
        const Vec3 origin{camera.position.x + f.x * 0.6f, camera.position.y - 0.25f + f.y * 0.6f,
                          camera.position.z + f.z * 0.6f};
        const Vec3 velocity{f.x * 4.0f, f.y * 4.0f + 1.5f, f.z * 4.0f};
        if (stack.isCraftItem() && stack.craftItem != CraftItem::FilledMap &&
            stack.craftItem != CraftItem::EnchantedBook) { // MAPS / ENCHANTING
            return droppedItems.spawnCraftStack(stack.craftItem, stack.count, origin, velocity,
                                                false, 0.0f, 1.2f);
        }
        return droppedItems.spawnStack(stack, origin, velocity, false, 0.0f, 1.2f);
    };
    const auto isBrewingFuel = [](const ItemStack& item) {
        if (item.empty() || item.isTool() || item.isArmor())
            return false;
        if (item.isCraftItem())
            return item.craftItem == CraftItem::BlazePowder || // REDSTONE_BLAZE_POWDER
                   isPlanksItem(item.craftItem);
        return (item.type == Block::BirchPlanks || item.type == Block::OakPlanks) ||
               item.type == Block::DarkOakPlanks || isExtraPlanksBlock(item.type);
    };
    const auto brewingSlotAccepts = [&](int slot, const ItemStack& item) {
        if (slot >= 0 && slot < 3) {
            return item.isCraftItem() && isBrewingBottle(item.craftItem);
        }
        if (slot == 3)
            return isBrewingFuel(item);
        return slot == 4 && item.isCraftItem() &&
               (item.craftItem == CraftItem::NetherWart || item.craftItem == CraftItem::Sugar ||
                item.craftItem == CraftItem::GlisteringMelonSlice ||
                item.craftItem == CraftItem::MagmaCream ||
                item.craftItem == CraftItem::GoldenCarrot // night vision
                ||
                item.craftItem == CraftItem::GhastTear // regeneration (REDSTONE_BLAZE_GHAST_ITEMS)
                || item.craftItem == CraftItem::BlazePowder // REDSTONE_STRENGTH_POTION: strength
                || item.craftItem == CraftItem::Pufferfish // water breathing
                || item.craftItem == CraftItem::RabbitFoot // jump boost (leaping)
                ||
                item.craftItem == CraftItem::PhantomMembrane // slow falling (REDSTONE_SLOW_FALLING)
                || item.craftItem == CraftItem::FermentedSpiderEye ||
                item.craftItem == CraftItem::SpiderEye || // REDSTONE_POISON_POTION: poison
                item.craftItem == CraftItem::Gunpowder);  // REDSTONE_SPLASH_POTIONS: splash
    };
    // Brewing stands use five position-keyed container slots: three bottles,
    // plank fuel, and a Nether Wart ingredient. The existing save path keeps them
    // persistent.
    const auto brewingClick = [&](ChestState& state, int slotIndex, bool leftClick) {
        if (slotIndex < 0 || slotIndex >= 5)
            return false;
        ItemStack& target = state.slots[static_cast<std::size_t>(slotIndex)];
        if (carried.empty()) {
            if (target.empty())
                return false;
            if (leftClick) {
                carried = target;
                target = {};
            } else {
                carried = target;
                carried.count = (target.count + 1) / 2;
                target.count -= carried.count;
                if (target.count <= 0)
                    target = {};
            }
            return true;
        }
        if (!brewingSlotAccepts(slotIndex, carried))
            return false;
        const int capacity = slotIndex < 3 || slotIndex == 4 ? 1 : Inventory::MaximumStackSize;
        if (target.empty()) {
            const int amount = leftClick ? std::min(capacity, carried.count) : 1;
            target = carried;
            target.count = amount;
            carried.count -= amount;
            if (carried.count <= 0)
                carried = {};
            return true;
        }
        if (slotIndex < 3 || !stacksMerge(target, carried) || target.count >= capacity)
            return false;
        const int amount = leftClick ? std::min(capacity - target.count, carried.count) : 1;
        target.count += amount;
        carried.count -= amount;
        if (carried.count <= 0)
            carried = {};
        return amount > 0;
    };
    const auto brewingQuickMoveIn = [&](ChestState& state, std::size_t inventorySlot) {
        if (inventorySlot >= Inventory::SlotCount)
            return false;
        ItemStack moving = inventory.slot(inventorySlot);
        if (moving.empty())
            return false;
        const int initial = moving.count;
        if (brewingSlotAccepts(3, moving)) {
            ItemStack& fuel = state.slots[3];
            if (fuel.empty()) {
                fuel = moving;
                moving = {};
            } else if (stacksMerge(fuel, moving)) {
                const int amount = std::min(moving.count, Inventory::MaximumStackSize - fuel.count);
                fuel.count += amount;
                moving.count -= amount;
                if (moving.count <= 0)
                    moving = {};
            }
        } else if (brewingSlotAccepts(4, moving)) {
            ItemStack& ingredient = state.slots[4];
            if (ingredient.empty()) {
                ingredient = moving;
                ingredient.count = 1;
                --moving.count;
                if (moving.count <= 0)
                    moving = {};
            }
        } else if (brewingSlotAccepts(0, moving)) {
            for (int i = 0; i < 3 && !moving.empty(); ++i) {
                ItemStack& bottle = state.slots[static_cast<std::size_t>(i)];
                if (!bottle.empty())
                    continue;
                bottle = moving;
                bottle.count = 1;
                --moving.count;
                if (moving.count <= 0)
                    moving = {};
            }
        }
        if (moving.count == initial)
            return false;
        return inventory.setSlot(inventorySlot, moving);
    };
    const auto tryBrewPotion = [](ChestState& state, float deltaTime, float& progress) {
        ItemStack& ingredient = state.slots[4];
        ItemStack& fuel = state.slots[3];
        if (ingredient.empty() || !ingredient.isCraftItem() || fuel.empty()) {
            progress = 0.0f;
            return false;
        }
        const CraftItem reagent = ingredient.craftItem;
        // reagent -> the bottle it needs and the bottle it makes
        CraftItem inputPotion = CraftItem::None;
        CraftItem outputPotion = CraftItem::None;
        switch (reagent) {
        case CraftItem::NetherWart:
            inputPotion = CraftItem::WaterBottle;
            outputPotion = CraftItem::AwkwardPotion;
            break;
        case CraftItem::Sugar:
            inputPotion = CraftItem::AwkwardPotion;
            outputPotion = CraftItem::SpeedPotion;
            break;
        case CraftItem::GlisteringMelonSlice:
            inputPotion = CraftItem::AwkwardPotion;
            outputPotion = CraftItem::HealingPotion;
            break;
        case CraftItem::MagmaCream:
            inputPotion = CraftItem::AwkwardPotion;
            outputPotion = CraftItem::FireResistancePotion;
            break;
        case CraftItem::GoldenCarrot:
            inputPotion = CraftItem::AwkwardPotion;
            outputPotion = CraftItem::NightVisionPotion;
            break;
        case CraftItem::GhastTear: // REDSTONE_BLAZE_GHAST_ITEMS: Regeneration
            inputPotion = CraftItem::AwkwardPotion;
            outputPotion = CraftItem::RegenerationPotion;
            break;
        case CraftItem::BlazePowder: // REDSTONE_STRENGTH_POTION: Strength
            inputPotion = CraftItem::AwkwardPotion;
            outputPotion = CraftItem::StrengthPotion;
            break;
        case CraftItem::Pufferfish:
            inputPotion = CraftItem::AwkwardPotion;
            outputPotion = CraftItem::WaterBreathingPotion;
            break;
        case CraftItem::RabbitFoot:
            inputPotion = CraftItem::AwkwardPotion;
            outputPotion = CraftItem::JumpBoostPotion;
            break;
        case CraftItem::SpiderEye: // REDSTONE_POISON_POTION
            inputPotion = CraftItem::AwkwardPotion;
            outputPotion = CraftItem::PoisonPotion;
            break;
        case CraftItem::PhantomMembrane: // REDSTONE_SLOW_FALLING
            inputPotion = CraftItem::AwkwardPotion;
            outputPotion = CraftItem::SlowFallingPotion;
            break;
        default:
            break;
        }
        // FERMENTED_SPIDER_EYE: it turns a finished potion into its opposite
        // instead of improving an Awkward Potion, so each bottle is converted by
        // its own kind.
        const bool corrupts = reagent == CraftItem::FermentedSpiderEye;
        const bool splashing = reagent == CraftItem::Gunpowder; // REDSTONE_SPLASH_POTIONS
        const auto brewed = [&](CraftItem bottleItem) -> CraftItem {
            if (splashing) // REDSTONE_SPLASH_POTIONS
                return splashFromPotion(bottleItem);
            if (corrupts) {
                switch (bottleItem) {
                case CraftItem::WaterBottle:
                    return CraftItem::WeaknessPotion;
                case CraftItem::StrengthPotion: // REDSTONE_STRENGTH_POTION: strength + fermented spider eye = weakness
                    return CraftItem::WeaknessPotion;
                case CraftItem::SpeedPotion:
                case CraftItem::JumpBoostPotion:
                case CraftItem::SlowFallingPotion: // REDSTONE_SLOW_FALLING: fermented spider eye
                case CraftItem::FireResistancePotion:
                    return CraftItem::SlownessPotion;
                case CraftItem::HealingPotion:
                case CraftItem::PoisonPotion: // REDSTONE_POISON_POTION: fermented spider eye
                case CraftItem::WaterBreathingPotion:
                    return CraftItem::HarmingPotion;
                case CraftItem::NightVisionPotion:
                    return CraftItem::InvisibilityPotion; // INVISIBILITY
                default:
                    return CraftItem::None;
                }
            }
            return bottleItem == inputPotion ? outputPotion : CraftItem::None;
        };
        if (!corrupts && !splashing &&
            (inputPotion == CraftItem::None || outputPotion == CraftItem::None)) {
            progress = 0.0f;
            return false;
        }
        bool hasInputPotion = false;
        for (std::size_t index = 0; index < 3; ++index) {
            const ItemStack& bottle = state.slots[index];
            hasInputPotion |= bottle.isCraftItem() && brewed(bottle.craftItem) != CraftItem::None;
        }
        if (!hasInputPotion) {
            progress = 0.0f;
            return false;
        }
        progress = std::min(1.0f, progress + deltaTime / 5.0f);
        if (progress < 1.0f)
            return false;
        for (std::size_t index = 0; index < 3; ++index) {
            ItemStack& bottle = state.slots[index];
            if (bottle.isCraftItem()) {
                const CraftItem result = brewed(bottle.craftItem);
                if (result != CraftItem::None)
                    bottle.craftItem = result;
            }
        }
        ingredient = {};
        if (fuel.isCraftItem() && fuel.craftItem == CraftItem::BlazePowder) {
            // REDSTONE_STRENGTH_POTION: one Blaze Powder lasts 20 brews; the brews left of the burning one are kept
            // in the stack's durability (0 = a fresh powder).
            if (fuel.durability <= 0)
                fuel.durability = 20;
            if (--fuel.durability <= 0) {
                fuel.durability = 0;
                if (--fuel.count <= 0)
                    fuel = {};
            }
        } else if (--fuel.count <= 0) {
            fuel = {};
        }
        progress = 0.0f;
        return true;
    };
    const auto closeScreens = [&]() {
        if (!returnCraftingGrid(inventory, craftingGrid)) {
            std::cerr << "Could not return crafting ingredients to inventory\n";
            return false;
        }
        if (chestOpen && !hopperScreenOpen) { // HOPPER_UI: no chest sound for a hopper
            if (barrelBlockOpened)
                soundManager.playBarrel(false);
            else
                soundManager.playGlobalSound(MobSound::ChestClose);
        }
        if (barrelBlockOpened) {
            if (!world.setTransientBlockAtWorld(chestX, chestY, chestZ, Block::Barrel)) {
                std::cerr << "Could not close the barrel block\n";
            }
            barrelBlockOpened = false;
        }
        if (trappedChestScreen) { // TRAPPED_CHEST: it stops powering
            Block openBlock = Block::Air;
            if (world.tryGetBlockAtWorld(chestX, chestY, chestZ, openBlock) &&
                openBlock == Block::TrappedChestOpen) {
                world.setBlockAtWorld(chestX, chestY, chestZ, Block::TrappedChest);
            }
            trappedChestScreen = false;
        }
        if (!carried.empty() && !insertStack(inventory, carried) && dropStack(carried)) {
            carried = {};
        }
        if ((enchantingScreen || anvilScreen || loomScreen || grindstoneScreen || smithingScreen) &&
            stonecutterOpen) { // ENCHANT_CLOSE: the table gives its items back
            ChestState& tableState = chests.open(stonecutterX, stonecutterY, stonecutterZ);
            for (std::size_t slot = 0; slot < (loomScreen ? 3u : 2u); ++slot) {
                ItemStack moving = tableState.slots[slot];
                tableState.slots[slot] = {};
                if (moving.empty())
                    continue;
                if (!insertStack(inventory, moving))
                    dropStack(moving); // the rest is thrown
            }
        }
        if (merchantOpen) { // VILLAGER_TRADES: the payment items go back to the player
            tradeMenu.close(inventory, [&](const ItemStack& stack) { dropStack(stack); });
            for (const auto& entity : entityManager.entities()) {
                if (entity.get() == merchantVillager) {
                    setMerchantTrading(merchantVillager, false); // let it walk again
                    break;
                }
            }
            merchantOpen = false;
            merchantVillager = nullptr;
            merchantWheelRows = 0;
        }
        inventoryOpen = false;
        craftingOpen = false;
        if (nautilusScreen != nullptr) {
            // NAUTILUS_SCREEN: last sync of the saddle slot, then remove the dummy
            // furnace that held the slots (the saddle stays on the nautilus).
            bool screenNautilusAlive = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity.get() == nautilusScreen && !entity->dying && !entity->dead) {
                    screenNautilusAlive = true;
                    break;
                }
            }
            FurnaceState* screenSlots = furnaces.find(furnaceX, furnaceY, furnaceZ);
            if (screenNautilusAlive && screenSlots != nullptr) {
                nautilusScreen->setSaddled(!screenSlots->input.empty() &&
                                           screenSlots->input.craftItem == CraftItem::Saddle);
            }
            if (screenSlots != nullptr)
                *screenSlots = FurnaceState{};
            furnaces.release(furnaceX, furnaceY, furnaceZ, inventory);
            nautilusScreen = nullptr;
            furnaceNautilusMode = false;
            inventoryUI.setNautilusMode(false);
        }
        furnaceOpen = false;
        furnaceScreenBlock = Block::Furnace;
        if (openBoat != nullptr) { // BOAT: copy the screen back into the boat
            ChestState& shown = chests.open(0, CartChestY, 0);
            for (const auto& entity : entityManager.entities())
                if (entity.get() == openBoat && !entity->dying && !entity->dead)
                    openBoat->cargo = shown;
            shown = {}; // a destroyed boat has already dropped its cargo
            chests.release(0, CartChestY, 0, inventory);
            openBoat = nullptr;
        }
        if (openCart != nullptr) { // CHEST_MINECART
            ChestState& shown = chests.open(0, CartChestY, 0);
            for (const auto& entity : entityManager.entities())
                if (entity.get() == openCart && !entity->dying && !entity->dead)
                    openCart->cargo = shown;
            shown = {};
            chests.release(0, CartChestY, 0, inventory);
            openCart = nullptr;
        }
        chestOpen = false;
        hopperScreenOpen = false; // HOPPER_UI
        inventoryUI.setHopperMode(false);
        inventoryUI.setDispenserMode(false); // REDSTONE_DISPENSER_UI
        brewingStandOpen = false;
        stonecutterOpen = false;
        cartographyScreen = false; // CARTOGRAPHY
        enchantingScreen = false;  // ENCHANTING
        smithingScreen = false;    // SMITHING
        anvilScreen = false;       // ANVIL
        grindstoneScreen = false;  // REDSTONE_GRINDSTONE
        loomScreen = false;        // LOOM
        recipeBook.close();
        craftingGridSize = 2;
        glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_DISABLED);
        firstMouse = true;
        return true;
    };
    const auto teleportToBiome = [&](BiomeType targetBiome, int searchRadius = 2048) {
        constexpr int SearchStep = 32;
        const int SearchRadius = searchRadius; // PEAKS_TELEPORT
        const Vec3 current = player.position();
        const int originX = static_cast<int>(std::floor(current.x));
        const int originZ = static_cast<int>(std::floor(current.z));
        for (int radius = 0; radius <= SearchRadius; radius += SearchStep) {
            for (int offset = -radius; offset <= radius; offset += SearchStep) {
                const int candidateXs[2] = {originX + offset, originX + offset};
                const int candidateZs[2] = {originZ - radius, originZ + radius};
                for (int side = 0; side < 2; ++side) {
                    const int x = candidateXs[side];
                    const int z = candidateZs[side];
                    if (world.biomeAtWorld(x, z) != targetBiome)
                        continue;
                    const int surface = world.terrainHeightAt(x, z);
                    player.teleport({static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                     static_cast<float>(z) + 0.5f});
                    player.syncCamera(camera);
                    return true;
                }
                if (radius == 0)
                    break;
            }
            if (radius == 0)
                continue;
            for (int offset = -radius + SearchStep; offset < radius; offset += SearchStep) {
                const int candidateXs[2] = {originX - radius, originX + radius};
                const int candidateZs[2] = {originZ + offset, originZ + offset};
                for (int side = 0; side < 2; ++side) {
                    const int x = candidateXs[side];
                    const int z = candidateZs[side];
                    if (world.biomeAtWorld(x, z) != targetBiome)
                        continue;
                    const int surface = world.terrainHeightAt(x, z);
                    player.teleport({static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                     static_cast<float>(z) + 0.5f});
                    player.syncCamera(camera);
                    return true;
                }
            }
        }
        return false;
    };
    const auto teleportToLargeBiome = [&](BiomeType targetBiome, int searchRadius) {
        constexpr int SearchStep = 192;
        constexpr int SampleOffsets[] = {-SearchStep, 0, SearchStep};
        int bestScore = 0;
        int bestX = 0;
        int bestZ = 0;
        const Vec3 current = player.position();
        const int originX = static_cast<int>(std::floor(current.x));
        const int originZ = static_cast<int>(std::floor(current.z));
        for (int dz = -searchRadius; dz <= searchRadius; dz += SearchStep) {
            for (int dx = -searchRadius; dx <= searchRadius; dx += SearchStep) {
                const int x = originX + dx;
                const int z = originZ + dz;
                if (world.biomeAtWorld(x, z) != targetBiome)
                    continue;
                int score = 0;
                for (const int sampleZ : SampleOffsets) {
                    for (const int sampleX : SampleOffsets) {
                        if (world.biomeAtWorld(x + sampleX, z + sampleZ) == targetBiome) {
                            ++score;
                        }
                    }
                }
                if (score > bestScore) {
                    bestScore = score;
                    bestX = x;
                    bestZ = z;
                }
            }
        }
        if (bestScore < 7)
            return false;
        const int surface = world.terrainHeightAt(bestX, bestZ);
        player.teleport({static_cast<float>(bestX) + 0.5f, static_cast<float>(surface + 1),
                         static_cast<float>(bestZ) + 0.5f});
        player.syncCamera(camera);
        return true;
    };
    // MANGROVE_TELEPORT: the nearest spot of a biome that is at least
    // `minDistance` blocks away, searched ring by ring so the closest one wins. A
    // spot only counts when most of the points around it are the same biome (not
    // a single lone column).
    const auto teleportToNearestBiome = [&](BiomeType targetBiome, int minDistance,
                                            int searchRadius,
                                            std::vector<std::pair<int, int>>& visited) {
        constexpr int SearchStep = 48;
        const Vec3 current = player.position();
        const int originX = static_cast<int>(std::floor(current.x));
        const int originZ = static_cast<int>(std::floor(current.z));
        const auto surroundedBySame = [&](int x, int z) {
            int same = 0;
            for (int dz = -16; dz <= 16; dz += 16) {
                for (int dx = -16; dx <= 16; dx += 16) {
                    if (world.biomeAtWorld(x + dx, z + dz) == targetBiome)
                        ++same;
                }
            }
            return same >= 6;
        };
        const auto tryPoint = [&](int x, int z) {
            const int dx = x - originX;
            const int dz = z - originZ;
            if (dx * dx + dz * dz < minDistance * minDistance)
                return false;
            for (const std::pair<int, int>& old : visited) {
                const int ox = x - old.first;
                const int oz = z - old.second;
                if (ox * ox + oz * oz < minDistance * minDistance)
                    return false;
            }
            if (world.biomeAtWorld(x, z) != targetBiome || !surroundedBySame(x, z))
                return false;
            visited.emplace_back(x, z);
            const int surface = world.terrainHeightAt(x, z);
            player.teleport({static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                             static_cast<float>(z) + 0.5f});
            player.syncCamera(camera);
            return true;
        };
        for (int radius = 0; radius <= searchRadius; radius += SearchStep) {
            for (int offset = -radius; offset <= radius; offset += SearchStep) {
                if (tryPoint(originX + offset, originZ - radius))
                    return true;
                if (radius != 0 && tryPoint(originX + offset, originZ + radius))
                    return true;
            }
            for (int offset = -radius + SearchStep; offset < radius; offset += SearchStep) {
                if (tryPoint(originX - radius, originZ + offset))
                    return true;
                if (tryPoint(originX + radius, originZ + offset))
                    return true;
            }
        }
        return false;
    };
    struct PreviewBlock {
        int x;
        int y;
        int z;
        Block original;
    };
    struct PreviewColumn {
        int x;
        int z;
        int surface;
    };
    std::vector<PreviewBlock> biomePreviewBlocks;
    BiomeType activePreviewBiome = BiomeType::Plains;
    bool biomePreviewActive = false;
    const auto clearBiomePreview = [&]() {
        for (auto block = biomePreviewBlocks.rbegin(); block != biomePreviewBlocks.rend();
             ++block) {
            world.setTransientBlockAtWorld(block->x, block->y, block->z, block->original);
        }
        biomePreviewBlocks.clear();
        biomePreviewActive = false;
    };
    const auto showBiomePreview = [&](BiomeType biome) {
        clearBiomePreview();
        constexpr int Radius = 7;
        constexpr int PreviewHeight = 16;
        const Vec3 position = player.position();
        const float yaw = camera.yaw * 0.01745329251994329577f;
        const int centerX = static_cast<int>(std::lround(position.x + std::cos(yaw) * 20.0f));
        const int centerZ = static_cast<int>(std::lround(position.z + std::sin(yaw) * 20.0f));
        std::vector<PreviewColumn> columns;
        columns.reserve((Radius * 2 + 1) * (Radius * 2 + 1));
        for (int z = -Radius; z <= Radius; ++z) {
            for (int x = -Radius; x <= Radius; ++x) {
                const int worldX = centerX + x;
                const int worldZ = centerZ + z;
                const int surface = world.terrainHeightAt(worldX, worldZ);
                if (surface + PreviewHeight >= Chunk::Height)
                    return false;
                Block ground = Block::Air;
                if (!world.tryGetBlockAtWorld(worldX, surface, worldZ, ground))
                    return false;
                columns.push_back({worldX, worldZ, surface});
                for (int y = surface + 1; y <= surface + PreviewHeight; ++y) {
                    Block original = Block::Air;
                    if (!world.tryGetBlockAtWorld(worldX, y, worldZ, original))
                        return false;
                    biomePreviewBlocks.push_back({worldX, y, worldZ, original});
                }
            }
        }
        const auto place = [&](int x, int y, int z, Block block) {
            world.setTransientBlockAtWorld(x, y, z, block);
        };
        for (const PreviewColumn& column : columns) {
            place(column.x, column.surface + 1, column.z,
                  (biome == BiomeType::FrozenOcean || biome == BiomeType::DeepFrozenOcean)
                      ? Block::Ice
                  : biome == BiomeType::SnowySlopes && ((column.x * 17 + column.z * 31) & 7) == 0
                      ? Block::Stone
                      : Block::Snow);
        }

        if (biome == BiomeType::IceSpikes) {
            constexpr int spikeOffsets[][3] = {{0, 0, 13}, {-4, -3, 7}, {4, 3, 6}};
            for (const PreviewColumn& column : columns) {
                for (const auto& spike : spikeOffsets) {
                    if (column.x != centerX + spike[0] || column.z != centerZ + spike[1]) {
                        continue;
                    }
                    for (int dy = 0; dy < spike[2]; ++dy) {
                        const int radius = dy < 2 ? 1 : (dy + 2 < spike[2] ? 1 : 0);
                        for (int dz = -radius; dz <= radius; ++dz) {
                            for (int dx = -radius; dx <= radius; ++dx) {
                                if (dx * dx + dz * dz > radius * radius + 1)
                                    continue;
                                place(column.x + dx, column.surface + 2 + dy, column.z + dz,
                                      Block::Ice);
                            }
                        }
                    }
                }
            }
        } else if (biome == BiomeType::Grove) {
            constexpr int treeOffsets[][2] = {{-4, -4}, {3, -4}, {-3, 3}, {4, 4}};
            for (const PreviewColumn& column : columns) {
                for (const auto& tree : treeOffsets) {
                    if (column.x != centerX + tree[0] || column.z != centerZ + tree[1]) {
                        continue;
                    }
                    const int trunkHeight = 5 + ((column.x + column.z) & 1);
                    for (int dy = 0; dy < trunkHeight; ++dy) {
                        place(column.x, column.surface + 2 + dy, column.z, Block::SpruceLog);
                    }
                    for (int dy = 3; dy <= trunkHeight + 2; ++dy) {
                        const int radius = dy <= 4 ? 2 : (dy <= trunkHeight ? 1 : 0);
                        for (int dz = -radius; dz <= radius; ++dz) {
                            for (int dx = -radius; dx <= radius; ++dx) {
                                if (std::abs(dx) == radius && std::abs(dz) == radius && radius > 0)
                                    continue;
                                place(column.x + dx, column.surface + 2 + dy, column.z + dz,
                                      Block::SpruceLeaves);
                            }
                        }
                    }
                }
            }
        } else if (biome == BiomeType::FrozenPeaks) {
            constexpr int peakOffsets[][3] = {{0, 0, 8}, {-4, -2, 5}, {4, 3, 6}};
            for (const PreviewColumn& column : columns) {
                for (const auto& peak : peakOffsets) {
                    if (column.x != centerX + peak[0] || column.z != centerZ + peak[1]) {
                        continue;
                    }
                    for (int dy = 0; dy < peak[2]; ++dy) {
                        const int radius = dy < peak[2] / 3 ? 2 : (dy + 2 < peak[2] ? 1 : 0);
                        for (int dz = -radius; dz <= radius; ++dz) {
                            for (int dx = -radius; dx <= radius; ++dx) {
                                if (dx * dx + dz * dz > radius * radius + 1)
                                    continue;
                                const bool icy =
                                    dy >= peak[2] - 2 || ((column.x + dx + column.z + dz) & 3) == 0;
                                place(column.x + dx, column.surface + 2 + dy, column.z + dz,
                                      icy ? Block::Ice : Block::Stone);
                            }
                        }
                    }
                }
            }
        } else if (biome == BiomeType::JaggedPeaks) {
            constexpr int peakOffsets[][3] = {{0, 0, 9}, {-4, -2, 6}, {4, 3, 7}};
            for (const PreviewColumn& column : columns) {
                for (const auto& peak : peakOffsets) {
                    if (column.x != centerX + peak[0] || column.z != centerZ + peak[1]) {
                        continue;
                    }
                    for (int dy = 0; dy < peak[2]; ++dy) {
                        const int radius = dy < peak[2] / 3 ? 2 : (dy + 2 < peak[2] ? 1 : 0);
                        for (int dz = -radius; dz <= radius; ++dz) {
                            for (int dx = -radius; dx <= radius; ++dx) {
                                if (dx * dx + dz * dz > radius * radius + 1)
                                    continue;
                                const bool snowCap =
                                    dy + 2 >= peak[2] || ((column.x + dx + column.z + dz) & 5) == 0;
                                place(column.x + dx, column.surface + 2 + dy, column.z + dz,
                                      snowCap ? Block::Snow : Block::Stone);
                            }
                        }
                    }
                }
            }
        } else if (biome == BiomeType::FrozenOcean || biome == BiomeType::DeepFrozenOcean) {
            const int icebergOffsets[][3] = {{0, 0, biome == BiomeType::DeepFrozenOcean ? 12 : 8},
                                             {-5, -2, biome == BiomeType::DeepFrozenOcean ? 8 : 5},
                                             {4, 3, biome == BiomeType::DeepFrozenOcean ? 10 : 6}};
            for (const PreviewColumn& column : columns) {
                for (const auto& iceberg : icebergOffsets) {
                    if (column.x != centerX + iceberg[0] || column.z != centerZ + iceberg[1])
                        continue;
                    for (int dy = 0; dy < iceberg[2]; ++dy) {
                        const int radius = dy < 2 ? 2 : std::max(0, 2 - (dy * 3 / iceberg[2]));
                        for (int dz = -radius; dz <= radius; ++dz) {
                            for (int dx = -radius; dx <= radius; ++dx) {
                                if (dx * dx + dz * dz > radius * radius + 1)
                                    continue;
                                place(column.x + dx, column.surface + 2 + dy, column.z + dz,
                                      dy + 1 >= iceberg[2] ? Block::Snow : Block::Ice);
                            }
                        }
                    }
                }
            }
        } else {
            for (const PreviewColumn& column : columns) {
                const int ridge = std::max(0, 3 - std::abs(column.x - centerX) / 2);
                if (ridge == 0 || (column.z < centerZ - 3 || column.z > centerZ + 3)) {
                    continue;
                }
                const bool rocky = ((column.x + column.z) & 1) == 0;
                for (int dy = 1; dy <= ridge; ++dy) {
                    place(column.x, column.surface + 1 + dy, column.z,
                          rocky ? Block::Stone : Block::Snow);
                }
            }
        }
        activePreviewBiome = biome;
        biomePreviewActive = true;
        return true;
    };
    double lastTime = glfwGetTime();
    DayNightCycle dayNight;
    bool netherPortalEntryBlocked = false;
    VillagerStore villagerStore; // VILLAGER-SAVE
    {
        std::string villagerError;
        if (!villagerStore.load(worldDirectory, villagerError)) {
            std::cerr << "Could not load villagers: " << villagerError << '\n';
        }
    }
    float villagerAutosaveSeconds = 0.0f;
    StructureLoot structureLoot;
    structureLoot.load(worldDirectory);
    Raid raid; // RAID
    raid.load(worldDirectory); // RAID_SAVE
    RaidHud raidHud;
    if (!raidHud.initialize()) {
        std::cerr << "Raid bar unavailable\n";
    }
    bool raidTestKeyWasDown = false;
    IllagerMagic illagerMagic;
    if (!illagerMagic.initialize()) {
        std::cerr << "Evoker fang model unavailable\n";
    }
    loadTime(worldDirectory, dayNight); // TIME-SAVE
    bool vehiclesLoaded = false;        // a damaged file is kept, never overwritten
    {
        std::string vehicleError;
        vehiclesLoaded = loadVehicles(worldDirectory, entityManager, vehicleError);
        if (!vehiclesLoaded)
            std::cerr << "Could not load vehicles: " << vehicleError << '\n';
    }
    const auto storeVehicles = [&]() {
        std::string vehicleError;
        if (vehiclesLoaded && !saveVehicles(worldDirectory, entityManager, vehicleError))
            std::cerr << "Could not save vehicles: " << vehicleError << '\n';
    };

    while (!glfwWindowShouldClose(window)) {
        const double now = glfwGetTime();
        const double redstoneDeltaTime = std::max(0.0, now - lastTime);
        const float deltaTime = std::min(static_cast<float>(now - lastTime), 0.05f);
        statusEffects.update(deltaTime);
        if (!statusEffects.active(EffectType::Absorption)) { // ABSORPTION
            survival.setAbsorption(0.0f);                    // the extra hearts go with the effect
        }
        (void)survival.heal(statusEffects.regenerationHealing(deltaTime));
        // FOOD_EFFECTS: Hunger drains the food bar, Poison hurts but never kills.
        survival.addExhaustion(statusEffects.hungerExhaustion(deltaTime));
        {
            const float poison = statusEffects.poisonDamage(deltaTime);
            if (poison > 0.0f && survival.health() > 1.0f &&
                survival.damage(std::min(poison, survival.health() - 1.0f), 0)) {
                soundManager.playGlobalSound(MobSound::PlayerHurt);
            }
        }
        // POTION_FX: swirls around the player while a potion effect is active (the
        // colour is the average of the active effects, like vanilla).
        {
            static_assert(StatusEffects::TypeCount == 16,
                          "POTION_FX: add a colour for the new effect to EffectColors");
            static constexpr float EffectColors[16][3] = {
                {0.20f, 0.92f, 1.00f}, // Speed
                {0.89f, 0.60f, 0.23f}, // Fire Resistance
                {0.12f, 0.12f, 0.63f}, // Night Vision
                {0.80f, 0.36f, 0.67f}, // Regeneration
                {0.60f, 0.85f, 0.75f}, // Water Breathing
                {0.99f, 1.00f, 0.52f}, // Jump Boost
                {0.35f, 0.46f, 0.33f}, // Hunger
                {0.31f, 0.58f, 0.19f}, // Poison
                {0.33f, 0.11f, 0.29f}, // Nausea
                {0.35f, 0.42f, 0.51f}, // Slowness
                {0.28f, 0.30f, 0.28f}, // Weakness
                {0.50f, 0.51f, 0.57f}, // Invisibility
                {0.53f, 0.64f, 0.75f}, // Dolphin's Grace
                {0.15f, 0.32f, 0.65f}, // Absorption
                {0.95f, 0.81f, 0.73f}, // Slow Falling (REDSTONE_SLOW_FALLING)
                {0.58f, 0.14f, 0.14f}, // Strength (REDSTONE_STRENGTH_POTION)
            };
            float swirlRed = 0.0f;
            float swirlGreen = 0.0f;
            float swirlBlue = 0.0f;
            int activeEffects = 0;
            for (std::size_t i = 0; i < StatusEffects::TypeCount; ++i) {
                if (!statusEffects.active(static_cast<EffectType>(i)))
                    continue;
                swirlRed += EffectColors[i][0];
                swirlGreen += EffectColors[i][1];
                swirlBlue += EffectColors[i][2];
                ++activeEffects;
            }
            if (activeEffects > 0) {
                potionSwirlTimer -= deltaTime;
                if (potionSwirlTimer <= 0.0f) {
                    potionSwirlTimer = 0.12f;
                    const float mix = 1.0f / static_cast<float>(activeEffects);
                    const Vec3 feet = player.position();
                    const Vec3 at{feet.x + (ambientParticles.random01() - 0.5f) * 0.9f,
                                  feet.y + 0.1f + ambientParticles.random01() * 1.7f,
                                  feet.z + (ambientParticles.random01() - 0.5f) * 0.9f};
                    const Vec3 away = at - camera.position;
                    const float avoidRadius = thirdPerson ? 0.0f : 0.7f;
                    if (dot(away, away) >= avoidRadius * avoidRadius)
                        spawnDescribedParticle("effect", at,
                                               Vec3{(ambientParticles.random01() - 0.5f) * 0.1f,
                                                    0.05f + ambientParticles.random01() * 0.15f,
                                                    (ambientParticles.random01() - 0.5f) * 0.1f},
                                               swirlRed * mix, swirlGreen * mix, swirlBlue * mix,
                                               0.22f + ambientParticles.random01() * 0.1f,
                                               0.6f + ambientParticles.random01() * 1.2f, -0.05f,
                                               0.45f, 0.3f, false, 0.0f, 0.7f, true, true);
                }
            } else {
                potionSwirlTimer = 0.0f;
            }
        }
        lastTime = now;
        dayNight.update(deltaTime);
        // BED: the fade-out / time jump / fade-in sequence.
        if (sleepTimer >= 0.0f) {
            sleepTimer += deltaTime;
            if (!sleepSkipped && sleepTimer >= 1.5f) {
                dayNight.skipToMorning();
                sleepSkipped = true;
            }
            if (sleepTimer >= 3.0f) {
                sleepTimer = -1.0f;
                sleepSkipped = false;
            }
        }
        if (sleepMessageTimer > 0.0f)
            sleepMessageTimer -= deltaTime;
        advancements.update(inventory, deltaTime); // ADVANCEMENTS
        waterAnimation.update(deltaTime);     // WATER_ANIM
        waterFlowAnimation.update(deltaTime); // WATER_FLOW_LOOK
        lavaStillAnimation.update(deltaTime); // LAVA_ANIM
        lavaFlowAnimation.update(deltaTime);
        prismarineAnimation.update(deltaTime); // PRISMARINE_ANIM
        seaLanternAnimation.update(deltaTime);
        oxidizedCopperLanternAnimation.update(deltaTime);
        waterFlow.update(world, deltaTime); // WATER_FLOW
        lavaFlow.update(world, deltaTime);  // LAVA
        fireAnimation.update(deltaTime);    // FIRE_ANIM
        // WOOD_SIGN_TEXT: Backspace, Enter and the arrows of the sign editor (the
        // letters come from characterCallback).
        if (signEditorOpen) {
            static bool signBackspaceWasDown = false;
            static bool signEnterWasDown = false;
            static bool signUpWasDown = false;
            static bool signDownWasDown = false;
            const bool signBackspaceDown = glfwGetKey(window, GLFW_KEY_BACKSPACE) == GLFW_PRESS;
            const bool signEnterDown = glfwGetKey(window, GLFW_KEY_ENTER) == GLFW_PRESS ||
                                       glfwGetKey(window, GLFW_KEY_KP_ENTER) == GLFW_PRESS;
            const bool signUpDown = glfwGetKey(window, GLFW_KEY_UP) == GLFW_PRESS;
            const bool signDownDown = glfwGetKey(window, GLFW_KEY_DOWN) == GLFW_PRESS;
            if (signBackspaceDown && !signBackspaceWasDown)
                signEditBackspace(signEdit);
            if (signUpDown && !signUpWasDown)
                signEditMove(signEdit, -1);
            if (signDownDown && !signDownWasDown)
                signEditMove(signEdit, 1);
            const bool finishEditing =
                signEnterDown && !signEnterWasDown && signEditEnter(signEdit);
            signBackspaceWasDown = signBackspaceDown;
            signEnterWasDown = signEnterDown;
            signUpWasDown = signUpDown;
            signDownWasDown = signDownDown;
            if (finishEditing)
                closeSignEditor();
        }
        const bool escapeKeyDown = glfwGetKey(window, GLFW_KEY_ESCAPE) == GLFW_PRESS;
        const bool typingSearch = recipeBook.searchFocused || signEditorOpen; // WOOD_SIGN_TEXT
        if (escapeKeyDown && !escapeKeyWasDown) {
            if (signEditorOpen)
                closeSignEditor(); // WOOD_SIGN_TEXT
            else if (typingSearch)
                recipeBook.searchFocused = false;
            else if (inventoryOpen || craftingOpen)
                closeScreens();
            else
                glfwSetWindowShouldClose(window, true);
        }
        escapeKeyWasDown = escapeKeyDown;
        // THIRD_PERSON: F5 switches between first and third person.
        const bool cameraKeyDown = glfwGetKey(window, GLFW_KEY_F5) == GLFW_PRESS;
        if (cameraKeyDown && !cameraKeyWasDown && !inventoryOpen && !craftingOpen &&
            !signEditorOpen) {
            // THIRD_PERSON_FRONT: first person -> behind -> in front -> first person
            if (!thirdPerson) {
                thirdPerson = true;
                thirdPersonFront = false;
            } else if (!thirdPersonFront) {
                thirdPersonFront = true;
            } else {
                thirdPerson = false;
                thirdPersonFront = false;
            }
        }
        cameraKeyWasDown = cameraKeyDown;
        // BOW_KEY: backslash key = empty inventory + one bow (selected) + 64 arrows (test kit).
        const bool bowKitKeyDown = glfwGetKey(window, GLFW_KEY_BACKSLASH) == GLFW_PRESS;
        if (bowKitKeyDown && !bowKitKeyWasDown && !inventoryOpen && !craftingOpen && !chestOpen &&
            !furnaceOpen && !brewingStandOpen && !signEditorOpen && !typingSearch) {
            for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
                (void)inventory.setSlot(slot, ItemStack{});
            }
            carried = {};
            { // REDSTONE_TEST_KIT2: portal + grindstone test items (first, so the kit never pushes
              // them out)
                (void)inventory.add(Block::Obsidian, 20);
                (void)inventory.add(CraftItem::BlazeRod, 4);    // REDSTONE_BLAZE_POWDER
                (void)inventory.add(CraftItem::BlazePowder, 8); // REDSTONE_BLAZE_POWDER
                (void)inventory.addFlintAndSteel();
                (void)inventory.add(Block::Grindstone, 2);
                if (inventory.addTool(ToolType::DiamondPickaxe)) {
                    for (std::size_t slot = Inventory::SlotCount; slot-- > 0;) {
                        const ItemStack& s = inventory.slot(slot);
                        if (s.tool == ToolType::DiamondPickaxe && !stackHasEnchantmentsForKit(s)) {
                            (void)inventory.setEnchantments(slot, 3, true);
                            (void)inventory.setEfficiencyLevel(slot, 4);
                            break;
                        }
                    }
                }
            }
            (void)inventory.add(CraftItem::Bow, 1);
            (void)inventory.add(CraftItem::Arrow, 64);
            (void)inventory.add(CraftItem::Trident, 1); // REDSTONE_TRIDENT_KEY
            (void)inventory.selectHotbar(0);
            (void)inventory.add(Block::BellState0, 16); // BELL: to test it
            (void)inventory.add(Block::Loom, 1);        // LOOM
            (void)inventory.add(Block::Cauldron, 1);    // BANNER_WASH: to test it
            (void)inventory.add(CraftItem::WaterBucket, 1);
            for (int color : {0, 14, 15}) // BANNER: white, red and black, to test them
                (void)inventory.add(bannerBlock(color), 16);
            for (int item = 0; item < BannerPatternItemCount; ++item)
                (void)inventory.add(bannerPatternItem(item), 1);
            for (int color : {0, 4, 11, 14, 15}) // white, yellow, blue, red, black dye
                (void)inventory.add(dyeItemOf(static_cast<DyeColor>(color)), 16);
            { // ANVIL: everything needed to test the anvil
                (void)inventory.add(Block::AnvilState0, 4);
                (void)inventory.add(CraftItem::OakBoat, 1); // BOAT
                (void)inventory.add(CraftItem::OakChestBoat, 1);
                (void)inventory.add(CraftItem::SpruceBoat, 1);
                (void)inventory.add(CraftItem::CherryChestBoat, 1);
                (void)inventory.add(CraftItem::IronIngot, 64);
                (void)inventory.addTool(ToolType::IronPickaxe, 20); // damaged: repair / merge
                (void)inventory.addTool(ToolType::IronPickaxe, 60);
                (void)inventory.addTool(ToolType::DiamondSword);
                const auto giveBook = [&](int efficiency, EnchantmentId id, int level) {
                    ItemStack book;
                    book.count = 1;
                    book.craftItem = CraftItem::EnchantedBook;
                    book.efficiencyLevel = static_cast<std::uint8_t>(efficiency);
                    if (level > 0)
                        book.extraEnchantments[enchantmentIndex(id)] =
                            static_cast<std::uint8_t>(level);
                    for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
                        if (inventory.slot(slot).empty() && inventory.setSlot(slot, book))
                            break;
                    }
                };
                giveBook(4, EnchantmentId::Sharpness, 0);  // Efficiency IV
                giveBook(0, EnchantmentId::Sharpness, 3);  // Sharpness III
                giveBook(0, EnchantmentId::Power, 4);      // Power IV (for the bow)
                int points = -survival.experiencePoints(); // top up to level 100
                for (int level = survival.experienceLevel(); level < 100; ++level)
                    points += SurvivalStats::pointsForNextLevel(level);
                if (survival.experienceLevel() < 100)
                    survival.addExperience(points);
            }
            std::cout << "Bow kit: inventory emptied, 1 bow, 64 arrows, 16 bells and 16 banners of "
                         "each colour and 5 dyes given\n";
        }
        bowKitKeyWasDown = bowKitKeyDown;
        { // REDSTONE_TRIDENT_KEY: apostrophe key = one trident
            static bool tridentKeyWasDown = false;
            const bool tridentKeyDown = glfwGetKey(window, GLFW_KEY_APOSTROPHE) == GLFW_PRESS;
            if (tridentKeyDown && !tridentKeyWasDown && !inventoryOpen && !craftingOpen &&
                !chestOpen && !furnaceOpen && !brewingStandOpen && !signEditorOpen &&
                !typingSearch) {
                if (inventory.add(CraftItem::Trident, 1) == 0)
                    std::cout << "Trident added to the inventory\n";
                else
                    std::cout << "Inventory full: free a slot, or press backslash for the kit\n";
            }
            tridentKeyWasDown = tridentKeyDown;
        }
        // NIGHT_VISION: L toggles seeing in the dark.
        const bool nightVisionKeyDown = glfwGetKey(window, GLFW_KEY_L) == GLFW_PRESS;
        if (nightVisionKeyDown && !nightVisionKeyWasDown && !typingSearch) {
            nightVision = !nightVision;
        }
        nightVisionKeyWasDown = nightVisionKeyDown;
        const bool setNightKeyDown = glfwGetKey(window, GLFW_KEY_F8) == GLFW_PRESS &&
                                     glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) != GLFW_PRESS &&
                                     glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) != GLFW_PRESS;
        if (setNightKeyDown && !setNightKeyWasDown && !typingSearch) {
            dayNight.setNight();
        }
        setNightKeyWasDown = setNightKeyDown;
        // CROSSBOW_TURN_KEY: J cycles the crossbow's direction (+45, -45, +135, -135).
        {
            static bool crossbowTurnKeyWasDown = false;
            static int crossbowTurnIndex = 1;
            const bool crossbowTurnKeyDown = glfwGetKey(window, GLFW_KEY_J) == GLFW_PRESS;
            if (crossbowTurnKeyDown && !crossbowTurnKeyWasDown && !typingSearch) {
                constexpr float Turns[4] = {45.0f, -45.0f, 135.0f, -135.0f};
                crossbowTurnIndex = (crossbowTurnIndex + 1) % 4;
                PillagerModel::CrossbowTurnDegrees = Turns[crossbowTurnIndex];
                std::cout << "Crossbow turn: " << PillagerModel::CrossbowTurnDegrees
                          << " degrees\n";
            }
            crossbowTurnKeyWasDown = crossbowTurnKeyDown;
        }
        // RENDER_SCALE: F4 cycles the render scale (100% / 75% / 50%).
        const bool scaleKeyDown = glfwGetKey(window, GLFW_KEY_F4) == GLFW_PRESS;
        if (scaleKeyDown && !scaleKeyWasDown && !typingSearch)
            sceneBuffer.cycle();
        scaleKeyWasDown = scaleKeyDown;
        // DEBUG_F3: F3 shows / hides the debug screen.
        const bool debugKeyDown = glfwGetKey(window, GLFW_KEY_F3) == GLFW_PRESS;
        if (debugKeyDown && !debugKeyWasDown && !typingSearch)
            debugScreen = !debugScreen;
        debugKeyWasDown = debugKeyDown;
        const bool inventoryKeyDown = glfwGetKey(window, GLFW_KEY_E) == GLFW_PRESS;
        if (inventoryKeyDown && !inventoryKeyWasDown && !typingSearch) {
            if (inventoryOpen || craftingOpen) {
                closeScreens();
            } else {
                inventoryOpen = true;
                craftingGridSize = 2;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            }
        }
        inventoryKeyWasDown = inventoryKeyDown;
        const bool craftingKeyDown = glfwGetKey(window, GLFW_KEY_C) == GLFW_PRESS;
        if (craftingKeyDown && !craftingKeyWasDown && !typingSearch) {
            if (inventoryOpen || craftingOpen) {
                closeScreens();
            } else {
                craftingOpen = true;
                craftingGridSize = 2;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            }
        }
        craftingKeyWasDown = craftingKeyDown;

        if ((inventoryOpen || craftingOpen) && recipeBook.searchFocused) {
            const bool backspaceDown = glfwGetKey(window, GLFW_KEY_BACKSPACE) == GLFW_PRESS;
            if (backspaceDown && !backspaceWasDown)
                eraseSearchCharacter(recipeBook);
            backspaceWasDown = backspaceDown;
            const bool enterDown = glfwGetKey(window, GLFW_KEY_ENTER) == GLFW_PRESS;
            if (enterDown && !enterWasDown)
                recipeBook.searchFocused = false;
            enterWasDown = enterDown;
        }
        std::vector<CraftRecipeId> visibleRecipes;
        if (inventoryOpen || craftingOpen) {
            visibleRecipes = filteredRecipes(recipeBook, inventory, craftingGridSize);
            clampRecipePage(recipeBook, visibleRecipes.size());
        }

        if (!inventoryOpen && !craftingOpen && !signEditorOpen) {
            for (int key = GLFW_KEY_1; key <= GLFW_KEY_9; ++key) {
                if (glfwGetKey(window, key) == GLFW_PRESS) {
                    inventory.selectHotbar(static_cast<std::size_t>(key - GLFW_KEY_1));
                }
            }
        }
        // MANGROVE_TELEPORT: Y = the nearest Mangrove Swamp, press again for the
        // next one.
        constexpr int MangroveTeleportKey = GLFW_KEY_Y;
        const bool mangroveKeyDown = glfwGetKey(window, MangroveTeleportKey) == GLFW_PRESS;
        if (mangroveKeyDown && !mangroveKeyWasDown && !inventoryOpen && !craftingOpen &&
            !signEditorOpen && sleepTimer < 0.0f) {
            clearBiomePreview();
            bool found =
                teleportToNearestBiome(BiomeType::MangroveSwamp, 300, 6144, mangroveVisited);
            if (!found && !mangroveVisited.empty()) { // all of them visited: start the cycle again
                mangroveVisited.clear();
                found =
                    teleportToNearestBiome(BiomeType::MangroveSwamp, 300, 6144, mangroveVisited);
            }
            if (found) {
                std::cout << "Teleported to a Mangrove Swamp\n";
            } else {
                std::cerr << "Could not find another Mangrove Swamp within 6144 blocks\n";
            }
        }
        mangroveKeyWasDown = mangroveKeyDown;
        // LUSH_TELEPORT: F2 = the nearest lush cave, press again for the next one.
        constexpr int LushCaveTeleportKey = GLFW_KEY_F2;
        const bool lushCaveKeyDown = glfwGetKey(window, LushCaveTeleportKey) == GLFW_PRESS;
        if (lushCaveKeyDown && !lushCaveKeyWasDown && !inventoryOpen && !craftingOpen &&
            !signEditorOpen && sleepTimer < 0.0f) {
            clearBiomePreview();
            const Vec3 here = player.position();
            const int hereX = static_cast<int>(std::floor(here.x));
            const int hereZ = static_cast<int>(std::floor(here.z));
            int targetX = 0;
            int targetY = 0;
            int targetZ = 0;
            bool found = world.findNearestLushCave(hereX, hereZ, 96, 6144, lushCaveVisited, targetX,
                                                   targetY, targetZ);
            if (!found && !lushCaveVisited.empty()) { // all of them visited: start again
                lushCaveVisited.clear();
                found = world.findNearestLushCave(hereX, hereZ, 96, 6144, lushCaveVisited, targetX,
                                                  targetY, targetZ);
            }
            if (found) {
                lushCaveVisited.emplace_back(targetX, targetZ);
                lushTeleport = LushTeleportTarget{true, targetX, targetY, targetZ, 0.0f};
                // Go to the middle of the chamber now so its chunks load; the player
                // stays still until they have (see the chunk check below), then lands
                // on a moss floor.
                player.teleport({static_cast<float>(targetX) + 0.5f,
                                 static_cast<float>(targetY + 6),
                                 static_cast<float>(targetZ) + 0.5f});
                player.syncCamera(camera);
                std::cout << "Teleporting to a lush cave...\n";
            } else {
                std::cerr << "No lush cave found within 6144 blocks "
                             "(lush caves only exist in worlds made after the lush "
                             "cave patch)\n";
            }
        }
        lushCaveKeyWasDown = lushCaveKeyDown;
        // STRUCTURE_TELEPORT: Shift+F11 = the nearest desert well, Shift+F12 = the nearest pillager
        // outpost. Press again for the next one. (Every plain F key is taken, so these need Shift.)
        {
            const bool structureShiftDown = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS ||
                                            glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) == GLFW_PRESS;
            struct StructureKey {
                int key;
                bool* wasDown;
                std::vector<std::pair<int, int>>* visited;
                const char* kind;
                const char* label;
                int distance;
            };
            const StructureKey structureKeys[] = {
                {GLFW_KEY_F11, &structureWellKeyWasDown, &structureWellVisited, "desert_well",
                 "desert well", 8},
                {GLFW_KEY_F12, &structureOutpostKeyWasDown, &structureOutpostVisited,
                 "pillager_outpost", "pillager outpost", 24},
                {GLFW_KEY_F10, &structureVillageKeyWasDown, &structureVillageVisited, "village",
                 "village", 52}, // VILLAGE_V1: Shift+F10
                {GLFW_KEY_F6, &structureMoreKeyWasDown[0], &structureMoreVisited[0], "igloo",
                 "igloo", 10},
                {GLFW_KEY_F1, &templeKeyWasDown, &templeVisited, "desert_temple",
                 "desert temple", 16}, // DESERT_TEMPLE: Shift+F1
                {GLFW_KEY_X, &treasureKeyWasDown, &treasureVisited, "buried_treasure",
                 "buried treasure", 2}, // BURIED_TREASURE: Shift+X
                {GLFW_KEY_F8, &swampHutKeyWasDown, &swampHutVisited, "swamp_hut",
                 "swamp hut", 10}, // SWAMP_HUT: Shift+F8
                {GLFW_KEY_F9, &structureMoreKeyWasDown[1], &structureMoreVisited[1], "shipwreck",
                 "shipwreck", 20},
                {GLFW_KEY_F7, &structureMoreKeyWasDown[2], &structureMoreVisited[2],
                 "ruined_portal", "ruined portal", 14},
            };
            for (const StructureKey& entry : structureKeys) {
                const bool keyDown =
                    structureShiftDown && glfwGetKey(window, entry.key) == GLFW_PRESS;
                if (keyDown && !*entry.wasDown && !inventoryOpen && !craftingOpen &&
                    !signEditorOpen && sleepTimer < 0.0f) {
                    clearBiomePreview();
                    const Vec3 here = player.position();
                    const int hereX = static_cast<int>(std::floor(here.x));
                    const int hereZ = static_cast<int>(std::floor(here.z));
                    int targetX = 0;
                    int targetY = 0;
                    int targetZ = 0;
                    bool found =
                        world.findNearestStructure(entry.kind, hereX, hereZ, 24, 8192,
                                                   *entry.visited, targetX, targetY, targetZ);
                    if (!found && !entry.visited->empty()) { // all of them visited: start again
                        entry.visited->clear();
                        found =
                            world.findNearestStructure(entry.kind, hereX, hereZ, 24, 8192,
                                                       *entry.visited, targetX, targetY, targetZ);
                    }
                    if (found) {
                        entry.visited->emplace_back(targetX, targetZ);
                        structureTeleport = StructureTeleportTarget{
                            true, targetX, targetY, targetZ, entry.distance, entry.label, 0.0f};
                        // Go there now so the chunks load; the player stays still until they have,
                        // then lands next to the structure (see the chunk check below).
                        player.teleport({static_cast<float>(targetX) + 0.5f,
                                         static_cast<float>(targetY + 30),
                                         static_cast<float>(targetZ) + 0.5f});
                        player.syncCamera(camera);
                        std::cout << "Teleporting to a " << entry.label << "...\n";
                    } else {
                        std::cerr
                            << "No " << entry.label
                            << " found within 8192 blocks (structures only exist in worlds made "
                               "after the structures patch)\n";
                    }
                }
                *entry.wasDown = keyDown;
            }
        }
        // KEY_F11: the snow biome keys on F1 / F2 / F9 / F10 / F11 / F12 are gone.
        constexpr int BiomePreviewKeys[] = {GLFW_KEY_O, GLFW_KEY_P, GLFW_KEY_M};
        constexpr bool BiomePreviewNeedsShift[] = {false, false, false};
        constexpr BiomeType BiomePreviewTypes[] = {BiomeType::FrozenOcean,
                                                   BiomeType::DeepFrozenOcean, BiomeType::Swamp};
        constexpr const char* BiomePreviewNames[] = {"Frozen Ocean", "Deep Frozen Ocean", "Swamp"};
        for (std::size_t index = 0; index < std::size(BiomePreviewKeys); ++index) {
            const bool shiftDown = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS ||
                                   glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) == GLFW_PRESS;
            const bool keyDown = glfwGetKey(window, BiomePreviewKeys[index]) == GLFW_PRESS &&
                                 shiftDown == BiomePreviewNeedsShift[index];
            if (keyDown && !biomePreviewKeyWasDown[index] && !inventoryOpen && !craftingOpen &&
                !signEditorOpen && sleepTimer < 0.0f) {
                // PEAKS_TELEPORT: Snowy Plains (F9), Frozen Peaks (F2) and Jagged Peaks
                // (F1) take you to the real biome; the others build the small showcase.
                const bool takesYouThere = index == 2; // KEY_F11: only the swamp (M)
                const int teleportRadius = 4096;
                bool teleported = false;
                if (takesYouThere) {
                    clearBiomePreview();
                    teleported = teleportToBiome(BiomePreviewTypes[index], teleportRadius);
                    if (teleported) {
                        std::cout << "Teleported to " << BiomePreviewNames[index] << '\n';
                    } else {
                        std::cerr << "Could not find " << BiomePreviewNames[index] << " within "
                                  << teleportRadius << " blocks"
                                  << (index == 0 ? "" : " (showing the small showcase)") << '\n';
                    }
                }
                if (teleported || takesYouThere) {
                    // done
                } else if (biomePreviewActive && activePreviewBiome == BiomePreviewTypes[index]) {
                    clearBiomePreview();
                    std::cout << "Cleared " << BiomePreviewNames[index] << " showcase\n";
                } else if (showBiomePreview(BiomePreviewTypes[index])) {
                    std::cout << "Showing temporary " << BiomePreviewNames[index]
                              << " showcase in front of you\n";
                } else {
                    clearBiomePreview();
                    std::cerr << "Could not place " << BiomePreviewNames[index]
                              << " showcase; nearby chunks are not ready\n";
                }
            }
            biomePreviewKeyWasDown[index] = keyDown;
        }
        const std::size_t selectedToolSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
        const ItemStack selectedTool = inventory.slot(selectedToolSlot);
        const ToolType miningTool = selectedTool.isTool() ? selectedTool.tool : ToolType::None;
        // LUSH_TELEPORT: when the chunks of the chamber are loaded, stand on its
        // moss floor.
        if (lushTeleport.active) {
            lushTeleport.waited += deltaTime;
            if (lushTeleport.waited > 30.0f) {
                lushTeleport.active = false; // the chunks never loaded: give up
            } else if (world.isChunkLoadedAt(lushTeleport.x, lushTeleport.z)) {
                int bestX = lushTeleport.x;
                int bestY = -1;
                int bestZ = lushTeleport.z;
                int bestScore = 1 << 30;
                bool bestMoss = false;
                for (int dz = -14; dz <= 14; ++dz) {
                    for (int dx = -14; dx <= 14; ++dx) {
                        const int wx = lushTeleport.x + dx;
                        const int wz = lushTeleport.z + dz;
                        if (!world.isChunkLoadedAt(wx, wz))
                            continue;
                        for (int y = lushTeleport.y + 20; y >= lushTeleport.y - 4; --y) {
                            Block floor = Block::Air;
                            Block above = Block::Air;
                            Block head = Block::Air;
                            if (!world.tryGetBlockAtWorld(wx, y, wz, floor) ||
                                !world.tryGetBlockAtWorld(wx, y + 1, wz, above) ||
                                !world.tryGetBlockAtWorld(wx, y + 2, wz, head)) {
                                continue;
                            }
                            if (!world.isSolidAtBlock(wx, y, wz) || isAnyWater(floor) ||
                                world.isSolidAtBlock(wx, y + 1, wz) ||
                                world.isSolidAtBlock(wx, y + 2, wz) || isAnyWater(above) ||
                                isAnyWater(head)) {
                                continue;
                            }
                            const bool moss = floor == Block::MossBlock;
                            const int score = dx * dx + dz * dz;
                            if ((moss && !bestMoss) || (moss == bestMoss && score < bestScore)) {
                                bestMoss = moss;
                                bestScore = score;
                                bestX = wx;
                                bestY = y;
                                bestZ = wz;
                            }
                            break; // the highest floor of this column is enough
                        }
                    }
                }
                if (bestY >= 0) {
                    player.teleport({static_cast<float>(bestX) + 0.5f,
                                     static_cast<float>(bestY + 1),
                                     static_cast<float>(bestZ) + 0.5f});
                    player.syncCamera(camera);
                    std::cout << "Arrived in a lush cave\n";
                } else {
                    std::cerr << "Lush cave reached, but no safe floor was found near "
                                 "its middle\n";
                }
                lushTeleport.active = false;
            }
        }
        // STRUCTURE_TELEPORT: when the chunks around the structure are loaded, stand next to it.
        if (structureTeleport.active) {
            structureTeleport.waited += deltaTime;
            if (structureTeleport.waited > 30.0f) {
                structureTeleport.active = false; // the chunks never loaded: give up
            } else if (world.isChunkLoadedAt(structureTeleport.x, structureTeleport.z)) {
                const int wanted = structureTeleport.distance;
                int bestX = structureTeleport.x;
                int bestY = -1;
                int bestZ = structureTeleport.z;
                int bestScore = 1 << 30;
                for (int dz = -wanted - 6; dz <= wanted + 6; ++dz) {
                    for (int dx = -wanted - 6; dx <= wanted + 6; ++dx) {
                        const int wx = structureTeleport.x + dx;
                        const int wz = structureTeleport.z + dz;
                        if (!world.isChunkLoadedAt(wx, wz))
                            continue;
                        for (int y = structureTeleport.y + 14; y >= structureTeleport.y - 6; --y) {
                            Block floor = Block::Air;
                            Block above = Block::Air;
                            Block head = Block::Air;
                            if (!world.tryGetBlockAtWorld(wx, y, wz, floor) ||
                                !world.tryGetBlockAtWorld(wx, y + 1, wz, above) ||
                                !world.tryGetBlockAtWorld(wx, y + 2, wz, head)) {
                                continue;
                            }
                            if (!world.isSolidAtBlock(wx, y, wz) || isAnyWater(floor) ||
                                world.isSolidAtBlock(wx, y + 1, wz) ||
                                world.isSolidAtBlock(wx, y + 2, wz) || isAnyWater(above) ||
                                isAnyWater(head)) {
                                continue;
                            }
                            const int score = std::abs(dx * dx + dz * dz - wanted * wanted);
                            if (score < bestScore) {
                                bestScore = score;
                                bestX = wx;
                                bestY = y;
                                bestZ = wz;
                            }
                            break; // the highest floor of this column is enough
                        }
                    }
                }
                if (bestY >= 0) {
                    player.teleport({static_cast<float>(bestX) + 0.5f,
                                     static_cast<float>(bestY + 1),
                                     static_cast<float>(bestZ) + 0.5f});
                    player.syncCamera(camera);
                    std::cout << "Arrived at a " << structureTeleport.name << "\n";
                } else {
                    std::cerr << "The " << structureTeleport.name
                              << " was reached, but no safe place to stand was found near it\n";
                }
                structureTeleport.active = false;
            }
        }
        player.releaseSneak(); // SNEAK_SPRINT: Player::update sets it again when it runs
        bool playerUpdated = false;
        if (!inventoryOpen && !craftingOpen && !signEditorOpen && sleepTimer < 0.0f &&
            world.isChunkLoadedAt(static_cast<int>(std::floor(player.position().x)),
                                  static_cast<int>(std::floor(player.position().z)))) {
            player.setSpeedMultiplier(
                statusEffects.speedMultiplier() *
                (player.inWater() ? statusEffects.swimSpeedMultiplier() : 1.0f)); // DOLPHINS_GRACE
            player.setJumpMultiplier(1.0f + statusEffects.jumpBoostExtra());      // JUMP_BOOST
            player.setSlowFalling(
                statusEffects.active(EffectType::SlowFalling)); // REDSTONE_SLOW_FALLING
            // NAUTILUS_RIDE: the nautilus carries the rider, so the player does not
            // walk.
            if (riddenNautilus == nullptr && riddenMinecart == nullptr && riddenBoat == nullptr) {
                player.update(window, world, camera, deltaTime);
            }
            playerUpdated = true;
        }
        if (playerUpdated) {
            const bool touchingPortal = playerTouchesNetherPortal(world, player.position());
            if (!touchingPortal) {
                netherPortalEntryBlocked = false;
            } else if (!netherPortalEntryBlocked) {
                netherPortalEntryBlocked = true;
                const auto drawSharedInventoryHud = [&](bool showInventory, double cursorX,
                                                        double cursorY) {
                    int framebufferWidth = 0;
                    int framebufferHeight = 0;
                    int windowWidth = 0;
                    int windowHeight = 0;
                    glfwGetFramebufferSize(window, &framebufferWidth, &framebufferHeight);
                    glfwGetWindowSize(window, &windowWidth, &windowHeight);
                    if (framebufferWidth <= 0 || framebufferHeight <= 0)
                        return;
                    if (windowWidth > 0 && windowHeight > 0) {
                        cursorX *= static_cast<double>(framebufferWidth) / windowWidth;
                        cursorY *= static_cast<double>(framebufferHeight) / windowHeight;
                    }
                    const std::vector<CraftRecipeId> noVisibleRecipes;
                    inventoryUI.draw(framebufferWidth, framebufferHeight, inventory, carried,
                                     cursorX, cursorY, showInventory, false, craftingGridSize,
                                     craftingGrid, recipeBook, noVisibleRecipes, textureAtlas,
                                     uiAtlas, program, droppedItems, survival,
                                     armorProtectionPoints(inventory), statusEffects);
                };
                const auto clickSharedInventory = [&](double cursorX, double cursorY,
                                                      bool leftClick) {
                    int framebufferWidth = 0;
                    int framebufferHeight = 0;
                    int windowWidth = 0;
                    int windowHeight = 0;
                    glfwGetFramebufferSize(window, &framebufferWidth, &framebufferHeight);
                    glfwGetWindowSize(window, &windowWidth, &windowHeight);
                    if (framebufferWidth <= 0 || framebufferHeight <= 0 || windowWidth <= 0 ||
                        windowHeight <= 0)
                        return;
                    cursorX *= static_cast<double>(framebufferWidth) / windowWidth;
                    cursorY *= static_cast<double>(framebufferHeight) / windowHeight;
                    const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight,
                                                        cursorX, cursorY, true, recipeBook.open);
                    if (slot < 0)
                        return;
                    const std::size_t index = static_cast<std::size_t>(slot);
                    if (leftClick)
                        inventory.moveCarried(index, carried);
                    else
                        inventory.moveCarriedSplit(index, carried);
                };
                const auto setSharedInventoryOpen = [&](bool open) {
                    inventoryOpen = open;
                    if (open) {
                        craftingGridSize = 2;
                        recipeBook.close();
                    }
                };
                const auto selectSharedHotbar = [&](std::size_t slot) {
                    inventory.selectHotbar(slot);
                };
                const auto spawnSharedDrop = [&](int netherBlock, Vec3 position) {
                    if (netherdrops::handles(netherBlock)) // REDSTONE_NETHER_DROPS_TABLE
                        return netherdrops::spawnDrop(droppedItems, netherBlock, position);
                    switch (static_cast<nether::Block>(netherBlock)) {
                    case nether::Block::AncientDebris: // NETHERITE
                        return droppedItems.spawnNetherCraftStack(CraftItem::AncientDebris, 1,
                                                                  position);
                    case nether::Block::Netherrack:
                        return droppedItems.spawnNether(Block::Netherrack, position);
                    case nether::Block::Blackstone:
                        return droppedItems.spawnNether(Block::Blackstone, position);
                    case nether::Block::Gravel:
                        return droppedItems.spawnNether(Block::Gravel, position);
                    case nether::Block::NetherGoldOre:
                        return droppedItems.spawnNetherCraftStack(CraftItem::GoldNugget, 3,
                                                                  position);
                    case nether::Block::NetherQuartzOre: // REDSTONE_COMPARATOR
                        return droppedItems.spawnNetherCraftStack(CraftItem::Quartz, 1, position);
                    case nether::Block::Glowstone:
                        return droppedItems.spawnNetherCraftStack(CraftItem::GlowstoneDust, 4,
                                                                  position);
                    case nether::Block::WarpedStem:
                        return droppedItems.spawnNetherCraftStack(CraftItem::WarpedPlanks, 1,
                                                                  position);
                    case nether::Block::CrimsonStem:
                        return droppedItems.spawnNetherCraftStack(CraftItem::CrimsonPlanks, 1,
                                                                  position);
                    default:
                        return false;
                    }
                };
                const auto updateSharedDrops = [&](Vec3 position, float delta,
                                                   const std::function<bool(Vec3)>& collides) {
                    droppedItems.update(inventory, position, delta, collides, true);
                };
                const auto drawSharedDrops = [&](const Mat4& projection, const Mat4& view) {
                    // REDSTONE_NETHER_DROP_STATE: the Nether renderer ran its own shader and GL
                    // state; reset the overworld item shader completely so the drops are drawn like
                    // in the overworld.
                    {
                        glUseProgram(program);
                        glBindVertexArray(0);
                        glActiveTexture(GL_TEXTURE0);
                        glEnable(GL_DEPTH_TEST);
                        glDepthFunc(GL_LESS);
                        glDepthMask(GL_TRUE);
                        glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);
                        glDisable(GL_SCISSOR_TEST);
                        glDisable(GL_BLEND);
                        glDisable(GL_CULL_FACE);
                        const Mat4 identityModel = Mat4::identity();
                        glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                                           identityModel.value.data());
                        glUniformMatrix4fv(glGetUniformLocation(program, "lightSpaceMatrix"), 1,
                                           GL_FALSE, identityModel.value.data());
                        glUniform1f(glGetUniformLocation(program, "terrainPass"), 0.0f);
                        glUniform1f(glGetUniformLocation(program, "emissive"), 0.0f);
                        glUniform1f(glGetUniformLocation(program, "windTime"), 0.0f);
                        glUniform1i(glGetUniformLocation(program, "glintPass"), 0);
                        glUniform4f(glGetUniformLocation(program, "hurtTint"), 0.0f, 0.0f, 0.0f,
                                    0.0f);
                        glUniform3f(glGetUniformLocation(program, "fogColor"), 0.0f, 0.0f, 0.0f);
                        glUniform3f(glGetUniformLocation(program, "foliageTint"), 1.0f, 1.0f, 1.0f);
                    }
                    droppedItems.draw(program, projection, view, textureAtlas, uiAtlas, true,
                                      uiAssets.enchantedGlintItem); // ENCHANT_ITEM_GLINT
                    // NETHER_DROP_DEBUG
                    {
                        static double lastReport = 0.0;
                        const double now = glfwGetTime();
                        int count = 0;
                        for (const DroppedItem& d : droppedItems.items())
                            if (d.netherDimension)
                                ++count;
                        const GLenum error = glGetError();
                        if (now - lastReport > 1.0 && (count > 0 || error != GL_NO_ERROR)) {
                            lastReport = now;
                            std::cerr << "[NETHER_DROP_DEBUG] nether drops=" << count
                                      << " glError=" << error;
                            int shown = 0;
                            for (const DroppedItem& d : droppedItems.items()) {
                                if (!d.netherDimension || shown++ >= 3)
                                    continue;
                                std::cerr << "  [type=" << static_cast<int>(d.type)
                                          << " craft=" << static_cast<int>(d.craftItem)
                                          << " pos=" << d.position.x << "," << d.position.y << ","
                                          << d.position.z << " grounded=" << d.grounded << "]";
                            }
                            std::cerr << "\n";
                        }
                    }
                };
                const auto getSharedWeaponStats = [&]() {
                    const ItemStack& held = inventory.selectedStack();
                    const ToolType tool = held.isTool() ? held.tool : ToolType::None;
                    const bool sword =
                        tool == ToolType::WoodenSword || tool == ToolType::StoneSword ||
                        tool == ToolType::IronSword || tool == ToolType::GoldSword ||
                        tool == ToolType::DiamondSword || tool == ToolType::CopperSword ||
                        tool == ToolType::NetheriteSword;
                    // REDSTONE_NETHER_MOBS: Sharpness / Knockback of the held weapon and Weakness
                    // count here too
                    const int sharpness =
                        held.isTool()
                            ? held.extraEnchantments[enchantmentIndex(EnchantmentId::Sharpness)]
                            : 0;
                    const int knockbackLevel =
                        held.isTool()
                            ? held.extraEnchantments[enchantmentIndex(EnchantmentId::Knockback)]
                            : 0;
                    const float damage =
                        std::max(0.0f, toolAttackDamage(tool) - statusEffects.weaknessPenalty() +
                                  statusEffects.strengthBonus() /* REDSTONE_STRENGTH_POTION */) +
                        (sharpness > 0 ? 0.5f * static_cast<float>(sharpness) + 0.5f : 0.0f);
                    return nether::SharedWeaponStats{
                        damage, toolAttackCooldown(tool),
                        toolKnockback(tool) + 5.0f * static_cast<float>(knockbackLevel), sword};
                };
                const auto damageSharedWeapon = [&]() {
                    const ItemStack& held = inventory.selectedStack();
                    if (!held.isTool())
                        return;
                    const ToolType tool = held.tool;
                    const int durabilityLoss = toolDurabilityLossOnHit(tool);
                    if (durabilityLoss > 0) {
                        inventory.damageTool(Inventory::MainSlotCount + inventory.selectedHotbar(),
                                             tool, durabilityLoss);
                    }
                };
                const auto sharedPlayerWearsGold = [&]() {
                    for (std::size_t slot = 0; slot < ArmorSlotCount; ++slot) {
                        const ItemStack& armor =
                            inventory.equippedArmor(static_cast<ArmorSlot>(slot));
                        if (!armor.isArmor() || armor.durability <= 0)
                            continue;
                        if (armor.armor == ArmorType::GoldHelmet ||
                            armor.armor == ArmorType::GoldChestplate ||
                            armor.armor == ArmorType::GoldLeggings ||
                            armor.armor == ArmorType::GoldBoots)
                            return true;
                    }
                    return false;
                };
                const auto damageSharedPlayer = [&](float amount, Vec3 impulse) {
                    (void)impulse;
                    if (survival.damage(amount, inventory)) {
                        soundManager.playGlobalSound(MobSound::PlayerHurt);
                    }
                };
                const auto drawSharedHand = [&](float handDelta, float handAspect, bool swingHeld,
                                                bool swingNow) { // NETHER_HAND
                    HandRenderer::Frame handFrame;
                    handFrame.deltaTime = handDelta;
                    handFrame.aspect = handAspect;
                    handFrame.fieldOfView = 70.0f * 3.14159265f / 180.0f;
                    handFrame.light = 0.9f;
                    handFrame.swingHeld = swingHeld;
                    handFrame.swingNow = swingNow;
                    HandRenderer::TridentCharge =
                        std::min(1.0f, g_tridentChargeSeconds / 0.5f); // REDSTONE_TRIDENT_CHARGE
                    handRenderer.draw(inventory.selectedStack(), textureAtlas, uiAtlas, handFrame,
                                      uiAssets.enchantedGlintItem);
                };
                const auto dropSharedStack = [&](double cursorX, double cursorY, int action,
                                                 Vec3 origin,
                                                 Vec3 direction) { // NETHER_DROPS
                    int framebufferWidth = 0;
                    int framebufferHeight = 0;
                    int windowWidth = 0;
                    int windowHeight = 0;
                    glfwGetFramebufferSize(window, &framebufferWidth, &framebufferHeight);
                    glfwGetWindowSize(window, &windowWidth, &windowHeight);
                    if (framebufferWidth <= 0 || framebufferHeight <= 0 || windowWidth <= 0 ||
                        windowHeight <= 0)
                        return;
                    cursorX *= static_cast<double>(framebufferWidth) / windowWidth;
                    cursorY *= static_cast<double>(framebufferHeight) / windowHeight;
                    const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight,
                                                        cursorX, cursorY, true, recipeBook.open);
                    ItemStack thrown{};
                    if (action <= 1) { // click outside the panel with a carried stack
                        if (slot >= 0 || carried.empty())
                            return;
                        if (inventoryUI.panelContains(framebufferWidth, framebufferHeight, cursorX,
                                                      cursorY, false))
                            return;
                        thrown = carried;
                        if (action == 1 && thrown.count > 1)
                            thrown.count = 1;
                    } else { // Q (one item) or Ctrl+Q (the stack) over a slot
                        if (slot < 0 || inventory.slot(static_cast<std::size_t>(slot)).empty())
                            return;
                        if (!inventory.takeFromSlot(static_cast<std::size_t>(slot), action == 3,
                                                    thrown))
                            return;
                    }
                    if (thrown.empty())
                        return;
                    const Vec3 velocity{direction.x * 4.0f, direction.y * 4.0f + 1.5f,
                                        direction.z * 4.0f};
                    const bool spawned =
                        thrown.isCraftItem()
                            ? droppedItems.spawnCraftStack(thrown.craftItem, thrown.count, origin,
                                                           velocity, false, 0.0f, 1.2f)
                            : droppedItems.spawnStack(thrown, origin, velocity, false, 0.0f, 1.2f);
                    if (spawned) {
                        droppedItems.markLastAsNether(true);
                        if (action <= 1) {
                            carried.count -= thrown.count;
                            if (carried.count <= 0)
                                carried = {};
                        }
                    } else if (action >= 2) {
                        insertStack(inventory, thrown);
                    }
                };
                const auto sharedPlaceBlock = [&](bool consume) -> int { // NETHER_PLACE
                    const ItemStack& held = inventory.selectedStack();
                    if (held.empty() || held.isCraftItem() || held.isTool() || held.isArmor())
                        return -1;
                    int result = netherdrops::placedBlock(held); // REDSTONE_NETHER_DROPS_TABLE
                    if (held.type == Block::Netherrack)
                        result = static_cast<int>(nether::Block::Netherrack);
                    else if (held.type == Block::Gravel)
                        result = static_cast<int>(nether::Block::Gravel);
                    else if (held.type == Block::Blackstone)
                        result = static_cast<int>(nether::Block::Blackstone);
                    if (result < 0)
                        return -1;
                    if (consume && !inventory.remove(
                                       Inventory::MainSlotCount + inventory.selectedHotbar(), 1)) {
                        return -1;
                    }
                    return result;
                };
                // NETHER_LAVA: lava in the Nether hurts like lava in the overworld.
                const auto sharedLavaTick =
                    [&](bool inLava, float delta,
                        const std::function<bool(float, float, float)>& lavaAt) {
                        static float netherLavaCooldown = 0.0f;
                        static float netherBurnCooldown = 0.0f;
                        netherLavaCooldown = std::max(0.0f, netherLavaCooldown - delta);
                        netherBurnCooldown = std::max(0.0f, netherBurnCooldown - delta);
                        if (statusEffects.fireImmune()) {
                            fireBurnTimer = 0.0f;
                        } else {
                            if (inLava) {
                                fireBurnTimer = std::max(fireBurnTimer, 12.0f);
                                if (netherLavaCooldown <= 0.0f) {
                                    netherLavaCooldown = 0.5f;
                                    if (survival.damage(4.0f, inventory)) {
                                        soundManager.playGlobalSound(MobSound::PlayerHurt, 0.55f);
                                    }
                                }
                            }
                            if (fireBurnTimer > 0.0f) {
                                fireBurnTimer -= delta;
                                if (netherBurnCooldown <= 0.0f) {
                                    netherBurnCooldown = 1.0f;
                                    if (survival.damage(1.0f, inventory)) {
                                        soundManager.playGlobalSound(MobSound::PlayerHurt);
                                    }
                                }
                            }
                        }
                        droppedItems.burnInLavaNether(
                            [&](Vec3 p) { return lavaAt(p.x, p.y, p.z); });
                    };
                // REDSTONE_NETHER_MOBS: loot and XP of Nether mobs the player killed. (No blaze rod
                // / ghast tear item exists yet: add them to the switch when you create the items.)
                const auto onNetherMobKilled = [&](int type, Vec3 position, bool byPlayer) {
                    if (!byPlayer)
                        return;
                    static std::mt19937 lootRandom{std::random_device{}()};
                    const auto between = [&](int low, int high) {
                        return std::uniform_int_distribution<int>(low, high)(lootRandom);
                    };
                    const auto give = [&](CraftItem item, int count) {
                        if (count > 0)
                            (void)droppedItems.spawnNetherCraftStack(item, count, position);
                    };
                    int experience = 0;
                    switch (static_cast<nether::EntityType>(type)) {
                    case nether::EntityType::Piglin:
                        experience = 5;
                        break;
                    case nether::EntityType::ZombifiedPiglin:
                        experience = 5;
                        give(CraftItem::RottenFlesh, between(0, 1));
                        give(CraftItem::GoldNugget, between(0, 1));
                        give(CraftItem::GoldIngot, between(0, 39) == 0 ? 1 : 0);
                        break;
                    case nether::EntityType::MagmaCube:
                        experience = 2;
                        give(CraftItem::MagmaCream, between(0, 1));
                        break;
                    case nether::EntityType::Hoglin:
                        experience = 5;
                        give(CraftItem::RawPorkchop, between(2, 4));
                        give(CraftItem::Leather, between(0, 1));
                        break;
                    case nether::EntityType::Ghast:
                        experience = 5;
                        give(CraftItem::Gunpowder, between(0, 2));
                        give(CraftItem::GhastTear, between(0, 1)); // REDSTONE_BLAZE_GHAST_ITEMS
                        break;
                    case nether::EntityType::Blaze:
                    case nether::EntityType::SpawnerBlaze:
                        experience = 10;
                        give(CraftItem::BlazeRod, between(0, 1)); // REDSTONE_BLAZE_GHAST_ITEMS
                        break;
                    case nether::EntityType::WitherSkeleton:
                        experience = 5;
                        give(CraftItem::Coal, between(0, 1));
                        give(CraftItem::Bone, between(0, 2));
                        break;
                    default:
                        break;
                    }
                    if (experience > 0)
                        survival.addExperience(experience, inventory);
                };
                // REDSTONE_NETHER_MOBS: the effects used to freeze in the Nether; this runs every
                // Nether frame.
                const auto sharedStatusTick = [&](float delta) {
                    statusEffects.update(delta);
                    if (!statusEffects.active(EffectType::Absorption))
                        survival.setAbsorption(0.0f);
                    (void)survival.heal(statusEffects.regenerationHealing(delta));
                    survival.addExhaustion(statusEffects.hungerExhaustion(delta));
                    const float poison = statusEffects.poisonDamage(delta);
                    if (poison > 0.0f && survival.health() > 1.0f &&
                        survival.damage(std::min(poison, survival.health() - 1.0f), 0)) {
                        soundManager.playGlobalSound(MobSound::PlayerHurt);
                    }
                    (void)survival.update(delta);
                };
                nether::NetherLink netherLink; // REDSTONE_NETHER_LINK2
                netherLink.hasEntry = true;
                netherLink.saveDirectory = worldDirectory.string(); // NETHER_SAVE
                netherLink.takeHeldGold = [&]() { // PIGLIN_BARTER
                    const ItemStack& held = inventory.selectedStack();
                    if (!held.isCraftItem() || held.craftItem != CraftItem::GoldIngot)
                        return false;
                    return inventory.remove(
                        Inventory::MainSlotCount + inventory.selectedHotbar(), 1);
                };
                netherLink.takeThrownGold = [&](Vec3 at) {
                    return droppedItems.takeOneWith(
                        {at.x - 2.5f, at.y - 1.0f, at.z - 2.5f},
                        {at.x + 2.5f, at.y + 2.0f, at.z + 2.5f}, [](const ItemStack& item) {
                            return item.craftItem == CraftItem::GoldIngot;
                        });
                };
                netherLink.giveBarter = [&](Vec3 from, Vec3 towards) {
                    static std::mt19937 barterRandom{std::random_device{}()};
                    struct Barter {
                        CraftItem item; // None = the block
                        Block block;
                        int low, high, weight;
                    };
                    static const Barter table[] = {
                        {CraftItem::Quartz, Block::Air, 5, 12, 20},
                        {CraftItem::Leather, Block::Air, 2, 4, 40},
                        {CraftItem::String, Block::Air, 3, 9, 20},
                        {CraftItem::IronNugget, Block::Air, 10, 36, 10},
                        {CraftItem::Arrow, Block::Air, 6, 12, 40},
                        {CraftItem::EnderPearl, Block::Air, 2, 4, 10},
                        {CraftItem::FireResistancePotion, Block::Air, 1, 1, 8},
                        {CraftItem::SplashFireResistancePotion, Block::Air, 1, 1, 8},
                        {CraftItem::None, Block::Gravel, 8, 16, 40},
                        {CraftItem::None, Block::Blackstone, 8, 16, 40},
                        {CraftItem::None, Block::SouldSand, 2, 8, 40},
                        {CraftItem::None, Block::Obsidian, 1, 1, 40},
                        {CraftItem::None, Block::CryingObsidian, 1, 3, 40}};
                    int total = 0;
                    for (const Barter& barter : table)
                        total += barter.weight;
                    int roll = std::uniform_int_distribution<int>(0, total - 1)(barterRandom);
                    const Barter* chosen = &table[0];
                    for (const Barter& barter : table) {
                        if (roll < barter.weight) {
                            chosen = &barter;
                            break;
                        }
                        roll -= barter.weight;
                    }
                    const int count = std::uniform_int_distribution<int>(chosen->low,
                                                                         chosen->high)(barterRandom);
                    const Vec3 velocity{towards.x * 3.0f, 2.0f, towards.z * 3.0f};
                    const bool spawned =
                        chosen->item != CraftItem::None
                            ? droppedItems.spawnCraftStack(chosen->item, count, from, velocity,
                                                           false, 0.0f, 0.6f)
                            : droppedItems.spawnStack(chosen->block, count, from, velocity, false,
                                                      0.0f, 0.6f);
                    if (spawned)
                        droppedItems.markLastAsNether(true);
                };
                netherLink.standOnMagma = [&]() { // MAGMA_DAMAGE
                    static double nextMagmaHit = 0.0;
                    if (glfwGetTime() < nextMagmaHit || statusEffects.fireImmune())
                        return;
                    nextMagmaHit = glfwGetTime() + 0.5;
                    if (survival.damage(1.0f, inventory))
                        soundManager.playGlobalSound(MobSound::PlayerHurt);
                };
                netherLink.entryX = player.position().x;
                netherLink.entryY = player.position().y;
                netherLink.entryZ = player.position().z;
                const int netherResult = nether::runGame(
                    window, selectSharedHotbar, drawSharedInventoryHud, clickSharedInventory,
                    setSharedInventoryOpen, spawnSharedDrop, updateSharedDrops, drawSharedDrops,
                    getSharedWeaponStats, damageSharedWeapon, sharedPlayerWearsGold,
                    damageSharedPlayer, drawSharedHand, dropSharedStack, sharedPlaceBlock,
                    sharedLavaTick, onNetherMobKilled, sharedStatusTick, &netherLink);
                if (netherResult != 0) {
                    std::cerr << "Could not enter the Nether dimension (error " << netherResult
                              << ")\n";
                }
                if (netherLink.exitedByPortal) // REDSTONE_NETHER_LINK2: back at the overworld
                                               // portal it belongs to
                    player.teleport({netherLink.exitX, netherLink.exitY, netherLink.exitZ});
                player.syncCamera(camera);
                firstMouse = true;
                lastTime = glfwGetTime();
            }
        }
        // LANDING_DUST: pieces of the block under the feet are kicked up while
        // sprinting.
        if (playerUpdated && player.isGrounded() && !player.inWater()) {
            static float sprintDustTimer = 0.0f;
            sprintDustTimer -= deltaTime;
            const Vec3 sprintMove = player.velocity();
            const float sprintSpeed =
                std::sqrt(sprintMove.x * sprintMove.x + sprintMove.z * sprintMove.z);
            if (sprintSpeed > 5.5f && sprintDustTimer <= 0.0f) {
                sprintDustTimer = 0.05f; // VANILLA_PARTICLES: 20 per second
                const Vec3 sprintFeet = player.position();
                Block sprintBlock = Block::Air;
                if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(sprintFeet.x)),
                                             static_cast<int>(std::floor(sprintFeet.y - 0.05f)),
                                             static_cast<int>(std::floor(sprintFeet.z)),
                                             sprintBlock) &&
                    !isWaterBlock(sprintBlock)) {
                    breakParticles.spawnSprintDust(sprintBlock, sprintFeet, sprintMove);
                }
            }
        }
        if (playerUpdated && player.isGrounded() && !player.inWater()) { // SWIMMING
            const Vec3 movement = player.velocity();
            const float horizontalSpeed =
                std::sqrt(movement.x * movement.x + movement.z * movement.z);
            if (horizontalSpeed > 0.15f) {
                footstepDistance += horizontalSpeed * deltaTime;
                const float stepDistance = horizontalSpeed > 5.5f ? 2.15f : 1.65f;
                if (footstepDistance >= stepDistance) {
                    footstepDistance = std::fmod(footstepDistance, stepDistance);
                    const Vec3 feet = player.position();
                    const int blockX = static_cast<int>(std::floor(feet.x));
                    const int blockY = static_cast<int>(std::floor(feet.y - 0.04f));
                    const int blockZ = static_cast<int>(std::floor(feet.z));
                    Block beneathFeet = Block::Air;
                    if (world.tryGetBlockAtWorld(blockX, blockY, blockZ, beneathFeet) &&
                        beneathFeet != Block::Air) {
                        soundManager.playFootstep(beneathFeet);
                    }
                }
            } else {
                footstepDistance = 0.0f;
            }
        } else {
            footstepDistance = 0.0f;
        }
        if (playerUpdated) {
            const Vec3 velocity = player.velocity();
            const float horizontalSpeed =
                std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z);
            if (horizontalSpeed > 0.15f) {
                const float distance = horizontalSpeed * deltaTime;
                survival.addExhaustion(distance * (player.isSprinting() ? 0.1f : 0.0f));
            }
            if (player.jumpedThisFrame())
                survival.addExhaustion(player.isSprinting() ? 0.2f : 0.05f);
            player.allowSprint(survival.hunger() > 6.0f); // JAVA_PLAYER
            float landingDistance = player.takeLandingDistance();
            if (statusEffects.active(EffectType::SlowFalling))
                landingDistance = 0.0f; // REDSTONE_SLOW_FALLING: no fall damage
            if (landingDistance > 0.1f && !player.inWater()) { // LANDING_DUST
                const Vec3 landFeet = player.position();
                Block landBlock = Block::Air;
                if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(landFeet.x)),
                                             static_cast<int>(std::floor(landFeet.y - 0.05f)),
                                             static_cast<int>(std::floor(landFeet.z)), landBlock) &&
                    !isWaterBlock(landBlock)) {
                    breakParticles.spawnLandingDust(landBlock, landFeet, landingDistance);
                }
            }
            if (landingDistance > 0.5f && !player.inWater()) { // FARM_FIXES
                trampleFarmland(world, droppedItems, player.position(), landingDistance);
            }
            // JUMP_BOOST: every level absorbs one block of the fall, like vanilla.
            if (landingDistance > 0.0f && statusEffects.active(EffectType::JumpBoost)) {
                landingDistance = std::max(
                    0.0f,
                    landingDistance -
                        static_cast<float>(statusEffects.amplifier(EffectType::JumpBoost) + 1));
            }
            float landingDamageScale = 1.0f;
            if (landingDistance > 0.0f) { // DRIPSTONE_INTERACTION: the tip of a stalagmite
                const int feetX = static_cast<int>(std::floor(player.position().x));
                const int feetY = static_cast<int>(std::floor(player.position().y + 0.01f));
                const int feetZ = static_cast<int>(std::floor(player.position().z));
                for (int dy = 0; dy <= 1; ++dy) {
                    Block cell = Block::Air;
                    if (world.tryGetBlockAtWorld(feetX, feetY + dy, feetZ, cell) &&
                        isStalagmiteTip(cell)) {
                        landingDistance += StalagmiteFallDistanceBonus;
                        landingDamageScale = StalagmiteDamageMultiplier;
                        break;
                    }
                }
            }
            if (landingDistance > 3.0f) { // HAY_FALL: a hay bale absorbs 80% of the fall
                Block landedOn = Block::Air;
                if (world.tryGetBlockAtWorld(
                        static_cast<int>(std::floor(player.position().x)),
                        static_cast<int>(std::floor(player.position().y - 0.05f)),
                        static_cast<int>(std::floor(player.position().z)), landedOn) &&
                    landedOn == Block::HayBlock) {
                    landingDamageScale *= 0.2f;
                }
            }
            if (landingDistance > 3.0f) {
                const float fallDamage = (landingDistance - 3.0f) * landingDamageScale;
                if (survival.damage(fallDamage)) {
                    soundManager.playGlobalSound(landingDistance >= 7.0f
                                                     ? MobSound::PlayerLandBig
                                                     : MobSound::PlayerLandSmall);
                }
            }
        }
        world.update(static_cast<int>(std::floor(player.position().x)),
                     static_cast<int>(std::floor(player.position().z)));
        std::vector<redstone::BlockPosition> redstoneEntityCells;
        const auto addRedstoneProbe = [&](Vec3 position, float width, float height) {
            const int minX = static_cast<int>(std::floor(position.x - width * 0.5f));
            const int maxX = static_cast<int>(std::floor(position.x + width * 0.5f));
            const int minZ = static_cast<int>(std::floor(position.z - width * 0.5f));
            const int maxZ = static_cast<int>(std::floor(position.z + width * 0.5f));
            const int minY = static_cast<int>(std::floor(position.y)) - 1;
            const int maxY = static_cast<int>(std::floor(position.y + height));
            for (int y = minY; y <= maxY; ++y)
                for (int z = minZ; z <= maxZ; ++z)
                    for (int x = minX; x <= maxX; ++x)
                        redstoneEntityCells.push_back({x, y, z});
        };
        addRedstoneProbe(player.position(), 0.6f, 1.8f);
        for (const auto& entity : entityManager.entities()) {
            if (!entity->dead)
                addRedstoneProbe(entity->position, entity->width, entity->height);
        }
        for (const DroppedItem& item : droppedItems.items())
            addRedstoneProbe(item.position, 0.25f, 0.25f);
        { // REDSTONE_NOTE_DAYLIGHT: how bright the sky is, for the daylight sensors
            const float sunHeight = std::sin((dayNight.phase() - 0.25f) * 6.28318530718f);
            world.setRedstoneSunLevel(static_cast<int>(
                std::lround(15.0f * std::min(1.0f, std::max(0.0f, sunHeight * 1.5f)))));
        }
        world.updateRedstone(
            redstoneDeltaTime, redstoneEntityCells,
            [&](const redstone::BlockPosition& plate, Block plateBlock) {
                const auto overlapsPlate = [&](Vec3 feet, float width, float height) {
                    const float half = width * 0.5f;
                    return feet.x + half > plate.x && feet.x - half < plate.x + 1.0f &&
                           feet.z + half > plate.z && feet.z - half < plate.z + 1.0f &&
                           feet.y < plate.y + 0.25f && feet.y + height > plate.y;
                };
                if (isRailBlock(plateBlock) && railKind(plateBlock) == RailKind::Detector) {
                    for (const auto& entity : entityManager.entities()) {
                        if (!entity->dead && entity->mobType() == MobType::Minecart &&
                            overlapsPlate(entity->position, entity->width, entity->height))
                            return 1;
                    }
                    return 0;
                }
                const bool tripwire =
                    redstone::isTripwire(plateBlock); // TRIPWIRE: anything that touches it
                const auto variant = tripwire ? redstone::PressurePlateVariant::Oak
                                              : redstone::pressurePlateVariant(plateBlock);
                const bool detectItems = tripwire || redstone::pressurePlateDetectsItems(variant);
                int count = overlapsPlate(player.position(), 0.6f, 1.8f) ? 1 : 0;
                for (const auto& entity : entityManager.entities()) {
                    if (entity->dead || (!detectItems && entity->mobType() == MobType::Arrow))
                        continue;
                    if (overlapsPlate(entity->position, entity->width, entity->height))
                        ++count;
                }
                if (detectItems) {
                    for (const DroppedItem& item : droppedItems.items())
                        if (overlapsPlate(item.position, 0.25f, 0.25f))
                            ++count;
                }
                return count;
            },
            [&](const redstone::BlockPosition& position, Block container) {
                if (redstone::isCopperBulb(container)) { // COPPER_BULB: 15 while it is lit
                    return redstone::copperBulbLit(container) ? 15 : 0;
                }
                if (redstone::isBeeNest(container)) { // BEE_NEST_HONEY: the honey level, 0..5
                    return redstone::beeNestHoneyLevel(container);
                }
                if (isComposterBlock(container)) {
                    const int level = composterLevel(container);
                    return level == 7 ? 8 : level;
                }
                std::size_t capacity = 0;
                if (redstone::isChestLike(container) || isBarrelBlock(container))
                    capacity = ChestSlotCount; // TRAPPED_CHEST
                else if (redstone::isHopper(container))
                    capacity = HopperSlotCount;
                else if (redstone::isDispenser(container))
                    capacity = DispenserSlotCount;
                else if (container == Block::BrewingStand)
                    capacity = 5; // COMPARATOR_BREWING
                const ChestState* chest =
                    capacity > 0 ? chests.find(position.x, position.y, position.z) : nullptr;
                const auto fullnessSignal = [](const ItemStack* slots, std::size_t slotCount) {
                    if (slotCount == 0)
                        return 0;
                    double fullness = 0.0;
                    bool hasItems = false;
                    for (std::size_t index = 0; index < slotCount; ++index) {
                        const ItemStack& stack = slots[index];
                        if (stack.empty())
                            continue;
                        hasItems = true;
                        int maximum = 64;
                        if (stack.isCraftItem())
                            maximum = craftItemStackLimit(stack.craftItem);
                        else if (stack.isTool() || stack.isArmor())
                            maximum = 1;
                        fullness += static_cast<double>(stack.count) / maximum;
                    }
                    if (!hasItems)
                        return 0;
                    const double ratio = fullness / static_cast<double>(slotCount);
                    return std::clamp(1 + static_cast<int>(std::floor(ratio * 14.0)), 1, 15);
                };
                if (chest != nullptr) {
                    if (container == Block::Chest) {
                        constexpr int offsets[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
                        for (const auto& offset : offsets) {
                            const int nx = position.x + offset[0];
                            const int nz = position.z + offset[1];
                            Block neighbor = Block::Air;
                            if (!world.tryGetBlockAtWorld(nx, position.y, nz, neighbor) ||
                                neighbor != Block::Chest)
                                continue;
                            const ChestState* other = chests.find(nx, position.y, nz);
                            if (other == nullptr)
                                continue;
                            std::array<ItemStack, ChestSlotCount * 2> combined{};
                            std::copy(chest->slots.begin(), chest->slots.end(), combined.begin());
                            std::copy(other->slots.begin(), other->slots.end(),
                                      combined.begin() + ChestSlotCount);
                            return fullnessSignal(combined.data(), combined.size());
                        }
                    }
                    return fullnessSignal(chest->slots.data(), capacity);
                }
                if (isFurnaceLikeBlock(container)) {
                    const FurnaceState* furnace = furnaces.find(position.x, position.y, position.z);
                    if (furnace == nullptr)
                        return 0;
                    const ItemStack slots[3] = {furnace->input, furnace->fuel, furnace->output};
                    return fullnessSignal(slots, 3);
                }
                return 0;
            });
        world.updateCopperOxidation(deltaTime);
        { // BEE_NEST_HONEY: nests near you fill up over time (about one level per
            // 100 s)
            static float honeyClock = 0.0f;
            honeyClock += deltaTime;
            if (honeyClock >= 5.0f) {
                honeyClock = 0.0f;
                const Vec3 honeyCenter = player.position();
                const int honeyX = static_cast<int>(std::floor(honeyCenter.x));
                const int honeyZ = static_cast<int>(std::floor(honeyCenter.z));
                std::uniform_real_distribution<float> honeyChance(0.0f, 1.0f);
                for (int hx = honeyX - 24; hx <= honeyX + 24; ++hx) {
                    for (int hz = honeyZ - 24; hz <= honeyZ + 24; ++hz) {
                        if (!world.isChunkLoadedAt(hx, hz))
                            continue;
                        const int surface = world.terrainHeightAt(hx, hz);
                        for (int hy = surface; hy <= surface + 20; ++hy) {
                            Block nest = Block::Air;
                            if (!world.tryGetBlockAtWorld(hx, hy, hz, nest) ||
                                !redstone::isBeeNest(nest))
                                continue;
                            const int level = redstone::beeNestHoneyLevel(nest);
                            if (level < 5 && honeyChance(naturalMobSpawnRandom) < 0.05f) {
                                world.setBlockAtWorld(hx, hy, hz,
                                                      redstone::beeNestBlock(level + 1));
                            }
                        }
                    }
                }
            }
        }
        updateFarming(world, static_cast<int>(std::floor(player.position().x)),
                      static_cast<int>(std::floor(player.position().y)),
                      static_cast<int>(std::floor(player.position().z)), deltaTime);
        dripstone.update(world, // DRIPSTONE_INTERACTION
                         static_cast<int>(std::floor(player.position().x)),
                         static_cast<int>(std::floor(player.position().y)),
                         static_cast<int>(std::floor(player.position().z)), deltaTime);
        { // ANVIL: falling, damage, landing
            const auto hurt = [&](FallingAnvil& anvil) {
                const float damage = static_cast<float>(std::min(40, 2 * (anvil.fallen - 1)));
                if (damage <= 0.0f)
                    return;
                if (!anvil.playerHit && player.intersectsBlock(anvil.x, anvil.y, anvil.z)) {
                    anvil.playerHit = true;
                    if (survival.damage(damage, inventory))
                        soundManager.playGlobalSound(MobSound::PlayerHurt);
                }
                for (const auto& entity : entityManager.entities()) {
                    if (entity->dying || entity->dead ||
                        std::find(anvil.hitEntities.begin(), anvil.hitEntities.end(),
                                  entity.get()) != anvil.hitEntities.end())
                        continue;
                    const float half = entity->width * 0.5f;
                    if (entity->position.x + half > static_cast<float>(anvil.x) &&
                        entity->position.x - half < static_cast<float>(anvil.x) + 1.0f &&
                        entity->position.z + half > static_cast<float>(anvil.z) &&
                        entity->position.z - half < static_cast<float>(anvil.z) + 1.0f &&
                        entity->position.y < static_cast<float>(anvil.y) + 1.0f &&
                        entity->position.y + entity->height > static_cast<float>(anvil.y)) {
                        anvil.hitEntities.push_back(entity.get());
                        entity->hurt(damage, {0.0f, 2.0f, 0.0f});
                    }
                }
            };
            const auto land = [&](const FallingAnvil& anvil) {
                soundManager.playAnvilLand();
                // 5% per block fallen to become more damaged
                Block block = Block::Air;
                if (anvil.fallen >= 2 &&
                    world.tryGetBlockAtWorld(anvil.x, anvil.y, anvil.z, block) &&
                    isAnvilBlock(block) &&
                    static_cast<int>(std::random_device{}() % 100) < 5 * anvil.fallen) {
                    const bool broke = anvilDamage(block) >= 2;
                    world.setBlockAtWorld(anvil.x, anvil.y, anvil.z,
                                          broke ? Block::Air
                                                : static_cast<Block>(static_cast<int>(block) + 2));
                    if (broke)
                        soundManager.playAnvil(true);
                }
            };
            updateFallingAnvils(world, static_cast<int>(std::floor(camera.position.x)),
                                static_cast<int>(std::floor(camera.position.y)),
                                static_cast<int>(std::floor(camera.position.z)), deltaTime, hurt,
                                land);
        }
        lushPlants.update(world, player.position(), deltaTime); // LUSH_PHASE3
        // LUSH_EXTRAS: spore blossoms let tiny green spores drift down (the
        // blossoms near the player are looked for twice a second, the spores are
        // made every frame).
        {
            static float sporeScanTimer = 0.0f;
            static std::vector<Vec3> sporeBlossoms;
            static std::mt19937 sporeRandom{std::random_device{}()};
            sporeScanTimer -= deltaTime;
            if (sporeScanTimer <= 0.0f) {
                sporeScanTimer = 0.5f;
                sporeBlossoms.clear();
                const Vec3 sporePlayer = player.position();
                const int px = static_cast<int>(std::floor(sporePlayer.x));
                const int py = static_cast<int>(std::floor(sporePlayer.y));
                const int pz = static_cast<int>(std::floor(sporePlayer.z));
                for (int y = py - 8; y <= py + 14 && sporeBlossoms.size() < 24; ++y) {
                    for (int z = pz - 14; z <= pz + 14; ++z) {
                        for (int x = px - 14; x <= px + 14; ++x) {
                            Block cell = Block::Air;
                            if (world.tryGetBlockAtWorld(x, y, z, cell) &&
                                cell == Block::SporeBlossom) {
                                sporeBlossoms.push_back(Vec3{static_cast<float>(x),
                                                             static_cast<float>(y),
                                                             static_cast<float>(z)});
                            }
                        }
                    }
                }
            }
            std::uniform_real_distribution<float> sporeUnit(0.0f, 1.0f);
            for (const Vec3& blossom : sporeBlossoms) {
                if (ambientParticles.particleCount() > 420)
                    break;
                if (sporeUnit(sporeRandom) >= deltaTime * 6.0f)
                    continue; // about 6 spores a second
                spawnDescribedParticle(
                    "spore_blossom_air",
                    Vec3{blossom.x + 0.05f + sporeUnit(sporeRandom) * 0.9f, blossom.y + 0.05f,
                         blossom.z + 0.05f + sporeUnit(sporeRandom) * 0.9f},
                    Vec3{0.0f, -0.4f, 0.0f}, 0.60f, 0.88f, 0.42f,
                    0.04f + sporeUnit(sporeRandom) * 0.03f, 3.0f + sporeUnit(sporeRandom) * 2.0f,
                    0.22f, 0.45f, 1.2f, true, 0.0f, 0.72f, true);
            }
        }
        // EYEBLOSSOM_NIGHT: eyeblossoms open at night and close by day. One
        // vertical slice (49 x 17 cells) around the player is looked at every 0.2
        // s, so the whole 49 x 49 area is swept in about 10 s.
        {
            static float eyeblossomTimer = 0.0f;
            static int eyeblossomSlice = 0;
            eyeblossomTimer -= deltaTime;
            if (eyeblossomTimer <= 0.0f) {
                eyeblossomTimer = 0.2f;
                const bool night = dayNight.isNight();
                const int centerX = static_cast<int>(std::floor(player.position().x));
                const int centerY = static_cast<int>(std::floor(player.position().y));
                const int centerZ = static_cast<int>(std::floor(player.position().z));
                const int sliceX = centerX - 24 + eyeblossomSlice;
                eyeblossomSlice = (eyeblossomSlice + 1) % 49;
                for (int sliceZ = centerZ - 24; sliceZ <= centerZ + 24; ++sliceZ) {
                    for (int sliceY = centerY - 8; sliceY <= centerY + 8; ++sliceY) {
                        Block flower = Block::Air;
                        if (!world.tryGetBlockAtWorld(sliceX, sliceY, sliceZ, flower))
                            continue;
                        if (night && flower == Block::ClosedEyeblossom) {
                            world.setTransientBlockAtWorld(sliceX, sliceY, sliceZ,
                                                           Block::OpenEyeblossom);
                        } else if (!night && flower == Block::OpenEyeblossom) {
                            world.setTransientBlockAtWorld(sliceX, sliceY, sliceZ,
                                                           Block::ClosedEyeblossom);
                        }
                    }
                }
            }
        }
        // PALE_SOUNDS: the quiet creaking of pale hanging moss around the player.
        // Every 0.4 s a few random cells near the player are looked at; a hanging
        // moss cell plays its sound now and then.
        {
            static float paleMossTimer = 0.0f;
            static std::mt19937 paleMossRandom{std::random_device{}()};
            paleMossTimer -= deltaTime;
            if (paleMossTimer <= 0.0f) {
                paleMossTimer = 0.4f;
                const int centerX = static_cast<int>(std::floor(player.position().x));
                const int centerY = static_cast<int>(std::floor(player.position().y));
                const int centerZ = static_cast<int>(std::floor(player.position().z));
                std::uniform_int_distribution<int> sideways(-12, 12);
                std::uniform_int_distribution<int> upDown(-6, 8);
                for (int attempt = 0; attempt < 48; ++attempt) {
                    const int blockX = centerX + sideways(paleMossRandom);
                    const int blockY = centerY + upDown(paleMossRandom);
                    const int blockZ = centerZ + sideways(paleMossRandom);
                    Block mossBlock = Block::Air;
                    if (!world.tryGetBlockAtWorld(blockX, blockY, blockZ, mossBlock) ||
                        (mossBlock != Block::PaleHangingMoss &&
                         mossBlock != Block::PaleHangingMossTip)) {
                        continue;
                    }
                    if (paleMossRandom() % 5U != 0U)
                        continue;
                    soundManager.playPaleHangingMoss({static_cast<float>(blockX) + 0.5f,
                                                      static_cast<float>(blockY) + 0.5f,
                                                      static_cast<float>(blockZ) + 0.5f},
                                                     camera.position, camera.yaw);
                    break;
                }
            }
        }
        // WATER_CURRENT: flowing water pushes the player towards the lower side of
        // the flow.
        if (playerUpdated) {
            constexpr float WaterCurrentAcceleration = 7.0f; // about 1.4 blocks per second
            const Vec3 feet = player.position();
            float pushX = 0.0f;
            float pushZ = 0.0f;
            for (const float lift : {0.4f, 1.1f}) {
                const Vec3 current =
                    WaterFlow::currentAt(world, static_cast<int>(std::floor(feet.x)),
                                         static_cast<int>(std::floor(feet.y + lift)),
                                         static_cast<int>(std::floor(feet.z)));
                pushX += current.x;
                pushZ += current.z;
            }
            const float pushLength = std::sqrt(pushX * pushX + pushZ * pushZ);
            if (pushLength > 0.001f) {
                const float scale = WaterCurrentAcceleration * deltaTime / pushLength;
                player.addImpulse({pushX * scale, 0.0f, pushZ * scale});
            }
        }
        // SNOWBALL_THROW: thrown snowballs fly; one that reaches a mob hurts it (no
        // damage).
        droppedItems.updateProjectiles(world, deltaTime, [&](Vec3 at, Vec3 flight) {
            for (const auto& entity : entityManager.entities()) {
                if (entity->dead || entity->dying)
                    continue;
                if (entity->mobType() == MobType::LlamaSpit || entity->mobType() == MobType::Arrow)
                    continue; // SKELETON
                const float half = entity->width * 0.5f + 0.12f;
                if (std::abs(at.x - entity->position.x) > half ||
                    std::abs(at.z - entity->position.z) > half ||
                    at.y < entity->position.y - 0.12f ||
                    at.y > entity->position.y + entity->height + 0.12f) {
                    continue;
                }
                const float length = std::sqrt(flight.x * flight.x + flight.z * flight.z);
                const float dx = length > 0.001f ? flight.x / length : 0.0f;
                const float dz = length > 0.001f ? flight.z / length : 0.0f;
                if (entity->mobType() == MobType::Enderman) { // REDSTONE_ENDERMAN_VANILLA
                    static_cast<Enderman*>(entity.get())->dodgeProjectile();
                } else {
                    entity->hurt(0.0f, Vec3{dx * 3.0f, 2.5f, dz * 3.0f});
                }
                soundManager.playBreak(Block::Snow);
                return true;
            }
            return false;
        });
        // PROJECTILE_IMPACT: a snowball that ended next to water splashes, anywhere
        // else it bursts into snow.
        for (const DroppedItems::ProjectileImpact& impact : droppedItems.takeProjectileImpacts()) {
            if (isSplashPotion(impact.item)) { // REDSTONE_SPLASH_POTIONS
                const CraftItem splashBase = potionFromSplash(impact.item);
                const Vec3 splashCenter = impact.position;
                EffectType splashEffect = EffectType::Speed;
                float splashSeconds = 0.0f; // duration of the full (drunk) effect
                bool splashTimed = true;
                float splashRed = 0.5f, splashGreen = 0.5f, splashBlue = 1.0f;
                switch (splashBase) {
                case CraftItem::SpeedPotion:
                    splashEffect = EffectType::Speed;
                    splashSeconds = 180.0f;
                    splashRed = 0.20f;
                    splashGreen = 0.92f;
                    splashBlue = 1.00f;
                    break;
                case CraftItem::FireResistancePotion:
                    splashEffect = EffectType::FireResistance;
                    splashSeconds = 180.0f;
                    splashRed = 0.89f;
                    splashGreen = 0.60f;
                    splashBlue = 0.23f;
                    break;
                case CraftItem::NightVisionPotion:
                    splashEffect = EffectType::NightVision;
                    splashSeconds = 180.0f;
                    splashRed = 0.12f;
                    splashGreen = 0.12f;
                    splashBlue = 0.63f;
                    break;
                case CraftItem::RegenerationPotion:
                    splashEffect = EffectType::Regeneration;
                    splashSeconds = 45.0f;
                    splashRed = 0.80f;
                    splashGreen = 0.36f;
                    splashBlue = 0.67f;
                    break;
                case CraftItem::WaterBreathingPotion:
                    splashEffect = EffectType::WaterBreathing;
                    splashSeconds = 180.0f;
                    splashRed = 0.60f;
                    splashGreen = 0.85f;
                    splashBlue = 0.75f;
                    break;
                case CraftItem::JumpBoostPotion:
                    splashEffect = EffectType::JumpBoost;
                    splashSeconds = 180.0f;
                    splashRed = 0.99f;
                    splashGreen = 1.00f;
                    splashBlue = 0.52f;
                    break;
                case CraftItem::SlownessPotion:
                    splashEffect = EffectType::Slowness;
                    splashSeconds = 90.0f;
                    splashRed = 0.35f;
                    splashGreen = 0.42f;
                    splashBlue = 0.51f;
                    break;
                case CraftItem::InvisibilityPotion:
                    splashEffect = EffectType::Invisibility;
                    splashSeconds = 180.0f;
                    splashRed = 0.50f;
                    splashGreen = 0.51f;
                    splashBlue = 0.57f;
                    break;
                case CraftItem::WeaknessPotion:
                    splashEffect = EffectType::Weakness;
                    splashSeconds = 90.0f;
                    splashRed = 0.28f;
                    splashGreen = 0.30f;
                    splashBlue = 0.28f;
                    break;
                case CraftItem::PoisonPotion: // REDSTONE_POISON_POTION
                    splashEffect = EffectType::Poison;
                    splashSeconds = 45.0f;
                    splashRed = 0.31f;
                    splashGreen = 0.58f;
                    splashBlue = 0.19f;
                    break;
                case CraftItem::StrengthPotion: // REDSTONE_STRENGTH_POTION
                    splashEffect = EffectType::Strength;
                    splashSeconds = 180.0f;
                    splashRed = 0.58f;
                    splashGreen = 0.14f;
                    splashBlue = 0.14f;
                    break;
                case CraftItem::HarmingPotion:
                    splashTimed = false;
                    splashRed = 0.66f;
                    splashGreen = 0.40f;
                    splashBlue = 0.42f;
                    break;
                default: // Healing
                    splashTimed = false;
                    splashRed = 0.97f;
                    splashGreen = 0.14f;
                    splashBlue = 0.14f;
                    break;
                }
                // Vanilla: strength = 1 - distance / 4 (distance to the body box), only
                // within 4 blocks sideways and 2 blocks up/down.
                const auto splashStrength = [&](Vec3 feet, float boxWidth, float boxHeight) {
                    const float half = boxWidth * 0.5f;
                    const float dx = std::max(std::abs(splashCenter.x - feet.x) - half, 0.0f);
                    const float dz = std::max(std::abs(splashCenter.z - feet.z) - half, 0.0f);
                    float dy = 0.0f;
                    if (splashCenter.y < feet.y)
                        dy = feet.y - splashCenter.y;
                    else if (splashCenter.y > feet.y + boxHeight)
                        dy = splashCenter.y - (feet.y + boxHeight);
                    if (dy > 2.0f)
                        return 0.0f;
                    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                    return distance >= 4.0f ? 0.0f : 1.0f - distance / 4.0f;
                };
                {
                    const float strength = splashStrength(player.position(), 0.6f, 1.8f);
                    if (strength > 0.0f) {
                        if (splashTimed) {
                            const float seconds = splashSeconds * 0.75f * strength;
                            if (seconds >= 1.0f)
                                statusEffects.add(splashEffect, seconds);
                        } else if (splashBase == CraftItem::HarmingPotion) {
                            if (survival.damage(6.0f * strength, 0))
                                soundManager.playGlobalSound(MobSound::PlayerHurt);
                        } else {
                            (void)survival.heal(8.0f * strength);
                        }
                    }
                }
                if (!splashTimed) {
                    for (const auto& entity : entityManager.entities()) {
                        if (entity->dead || entity->dying)
                            continue;
                        const MobType kind = entity->mobType();
                        if (kind == MobType::Arrow || kind == MobType::LlamaSpit ||
                            kind == MobType::Minecart || kind == MobType::Boat ||
                            kind == MobType::Frogspawn) {
                            continue;
                        }
                        if (kind == MobType::Witch) // REDSTONE_WITCH: immune to potions
                            continue;
                        const bool undead = kind == MobType::Zombie || kind == MobType::Skeleton ||
                                            kind == MobType::Phantom;
                        // Instant damage hurts the living, instant health hurts the undead.
                        if (undead == (splashBase == CraftItem::HarmingPotion))
                            continue;
                        const float strength =
                            splashStrength(entity->position, entity->width, entity->height);
                        if (strength <= 0.0f)
                            continue;
                        const float awayX = entity->position.x - splashCenter.x;
                        const float awayZ = entity->position.z - splashCenter.z;
                        const float awayLength = std::sqrt(awayX * awayX + awayZ * awayZ);
                        const float pushX = awayLength > 0.001f ? awayX / awayLength : 0.0f;
                        const float pushZ = awayLength > 0.001f ? awayZ / awayLength : 0.0f;
                        entity->hurt(6.0f * strength, Vec3{pushX * 2.0f, 2.0f, pushZ * 2.0f}, true);
                    }
                }

                if (splashTimed && (splashEffect == EffectType::Poison ||
                                    splashEffect == EffectType::Slowness)) { // REDSTONE_MOB_POTIONS
                    for (const auto& entity : entityManager.entities()) {
                        if (entity->dead || entity->dying)
                            continue;
                        const MobType kind = entity->mobType();
                        if (kind == MobType::Arrow || kind == MobType::LlamaSpit ||
                            kind == MobType::Minecart || kind == MobType::Boat ||
                            kind == MobType::Frogspawn || kind == MobType::Witch) {
                            continue;
                        }
                        const bool undead = kind == MobType::Zombie || kind == MobType::Skeleton ||
                                            kind == MobType::Phantom;
                        if (undead && splashEffect == EffectType::Poison)
                            continue;
                        const float strength =
                            splashStrength(entity->position, entity->width, entity->height);
                        const float seconds = splashSeconds * 0.75f * strength;
                        if (strength <= 0.0f || seconds < 1.0f)
                            continue;
                        MobPotionState& state = g_mobPotion[entity.get()];
                        if (splashEffect == EffectType::Poison)
                            state.poison = std::max(state.poison, seconds);
                        else
                            state.slow = std::max(state.slow, seconds);
                    }
                }
                for (int i = 0; i < 40; ++i) {
                    const float angle = ambientParticles.random01() * 6.28318530718f;
                    const float outward = 0.8f + ambientParticles.random01() * 1.6f;
                    particleEngine.createParticle(
                        AmbientParticleKind::Spell, splashCenter + Vec3{0.0f, 0.1f, 0.0f},
                        Vec3{std::cos(angle) * outward, 1.0f + ambientParticles.random01() * 2.0f,
                             std::sin(angle) * outward},
                        splashRed, splashGreen, splashBlue,
                        0.20f + ambientParticles.random01() * 0.10f,
                        0.6f + ambientParticles.random01() * 0.5f);
                }
                soundManager.playBreak(Block::Glass);
                continue;
            }
            if (impact.item == CraftItem::EnderPearl) { // REDSTONE_ENDER_PEARL
                // Search a free spot (2 cells high) backwards along the flight, from
                // the impact.
                const Vec3 flight = impact.velocity;
                const float speed =
                    std::sqrt(flight.x * flight.x + flight.y * flight.y + flight.z * flight.z);
                const Vec3 back =
                    speed > 0.001f ? Vec3{-flight.x / speed, -flight.y / speed, -flight.z / speed}
                                   : Vec3{0.0f, 0.0f, 0.0f};
                bool found = false;
                Vec3 landing{};
                for (int step = 0; step <= 12 && !found; ++step) {
                    const Vec3 p{impact.position.x + back.x * 0.25f * static_cast<float>(step),
                                 impact.position.y + back.y * 0.25f * static_cast<float>(step),
                                 impact.position.z + back.z * 0.25f * static_cast<float>(step)};
                    const int cellX = static_cast<int>(std::floor(p.x));
                    const int cellZ = static_cast<int>(std::floor(p.z));
                    if (!world.isChunkLoadedAt(cellX, cellZ))
                        continue;
                    for (int drop = 0; drop <= 1 && !found; ++drop) {
                        const int feetY = static_cast<int>(std::floor(p.y)) - drop;
                        if (feetY < 1)
                            continue;
                        if (!world.isSolidAtBlock(cellX, feetY, cellZ) &&
                            !world.isSolidAtBlock(cellX, feetY + 1, cellZ)) {
                            landing = Vec3{p.x, static_cast<float>(feetY), p.z};
                            found = true;
                        }
                    }
                }
                if (found) {
                    spawnDescribedPortal(player.position(), 24);
                    player.teleport(landing);
                    // ENDERMITE: 5 % of ender pearl landings spawn an endermite.
                    if (std::uniform_real_distribution<float>(0.0f, 1.0f)(naturalMobSpawnRandom) <
                        0.05f)
                        entityManager.spawn(std::make_unique<Endermite>(landing));
                    player.syncCamera(camera);
                    spawnDescribedPortal(landing, 24);
                    if (survival.damage(5.0f, inventory)) {
                        soundManager.playGlobalSound(MobSound::PlayerHurt);
                    }
                }
                continue;
            }
            const auto waterAt = [&](float x, float y, float z) {
                Block cell = Block::Air;
                return world.tryGetBlockAtWorld(static_cast<int>(std::floor(x)),
                                                static_cast<int>(std::floor(y)),
                                                static_cast<int>(std::floor(z)), cell) &&
                       isWaterBlock(cell);
            };
            const float offsets[3] = {-0.16f, 0.0f, 0.16f};
            bool hitWater = false;
            for (float ox : offsets) {
                for (float oy : offsets) {
                    for (float oz : offsets) {
                        hitWater =
                            hitWater || waterAt(impact.position.x + ox, impact.position.y + oy,
                                                impact.position.z + oz);
                    }
                }
            }
            const Vec3 flight = impact.velocity;
            const float flightSpeed =
                std::sqrt(flight.x * flight.x + flight.y * flight.y + flight.z * flight.z);
            if (hitWater) {
                const auto unit = [&]() { return ambientParticles.random01(); };
                const float scale = std::clamp(flightSpeed / 10.0f, 0.3f, 1.0f);
                int cellY = static_cast<int>(std::floor(impact.position.y));
                if (!waterAt(impact.position.x, impact.position.y, impact.position.z)) {
                    if (waterAt(impact.position.x, impact.position.y - 1.0f, impact.position.z))
                        --cellY;
                    else if (waterAt(impact.position.x, impact.position.y + 1.0f,
                                     impact.position.z))
                        ++cellY;
                }
                for (int guard = 0;
                     guard < 4 && waterAt(impact.position.x, static_cast<float>(cellY) + 1.5f,
                                          impact.position.z);
                     ++guard) {
                    ++cellY;
                }
                const float surfaceY =
                    waterAt(impact.position.x, static_cast<float>(cellY) + 0.5f, impact.position.z)
                        ? static_cast<float>(cellY) + 14.0f / 16.0f
                        : impact.position.y;
                const int drops = 4 + static_cast<int>(8.0f * scale);
                for (int i = 0; i < drops; ++i) {
                    const float angle = unit() * 6.28318530718f;
                    const float spread = 0.3f + unit() * (0.4f + scale * 0.3f);
                    particleEngine.createParticle(
                        AmbientParticleKind::Droplet,
                        Vec3{impact.position.x + (unit() - 0.5f) * 0.3f, surfaceY + 0.05f,
                             impact.position.z + (unit() - 0.5f) * 0.3f},
                        Vec3{std::cos(angle) * spread, 1.4f + unit() * (0.8f + scale * 0.5f),
                             std::sin(angle) * spread},
                        0.72f, 0.86f, 1.0f, 0.05f + unit() * 0.04f, 0.5f + unit() * 0.35f);
                }
                for (int i = 0; i < 2; ++i) {
                    particleEngine.createParticle(AmbientParticleKind::Bubble,
                                                  Vec3{impact.position.x + (unit() - 0.5f) * 0.3f,
                                                       surfaceY - 0.15f - unit() * 0.4f,
                                                       impact.position.z + (unit() - 0.5f) * 0.3f},
                                                  Vec3{0.0f, 0.6f, 0.0f}, 1.0f, 1.0f, 1.0f,
                                                  0.07f + unit() * 0.06f, 1.5f + unit() * 1.5f);
                }
            } else {
                const int snowTile = craftItemUiTile(CraftItem::Snowball);
                if (snowTile >= 0) {
                    const float inverse = flightSpeed > 0.001f ? 1.0f / flightSpeed : 0.0f;
                    const Vec3 back{-flight.x * inverse, -flight.y * inverse, -flight.z * inverse};
                    breakParticles.spawnEatBurst(snowTile, impact.position, back, 6);
                }
            }
        }
        if (droppedItems.update(world, inventory, player.position(), deltaTime)) {
            soundManager.playGlobalSound(MobSound::ItemPickup);
        }
        droppedItems.burnInLava(world); // LAVA_MOBS
        // FIRE: burning, spreading, and burning the player.
        fires.update(world, deltaTime);
        if (fireDamageCooldown > 0.0f)
            fireDamageCooldown -= deltaTime;
        for (const FireCell& fireCell : fires.cells()) {
            if (player.intersectsBlock(fireCell.x, fireCell.y, fireCell.z)) {
                fireBurnTimer = 3.0f;
                break;
            }
        }
        // LAVA: in lava you burn for a long time and take 4 damage every half
        // second.
        {
            static float lavaDamageCooldown = 0.0f;
            lavaDamageCooldown = std::max(0.0f, lavaDamageCooldown - deltaTime);
            if (player.inLava() && !statusEffects.fireImmune()) {
                fireBurnTimer = std::max(fireBurnTimer, 12.0f);
                if (lavaDamageCooldown <= 0.0f) {
                    lavaDamageCooldown = 0.5f;
                    if (survival.damage(4.0f, inventory)) {
                        soundManager.playGlobalSound(MobSound::PlayerHurt, 0.55f);
                    }
                }
            }
        }
        { // MAGMA_DAMAGE: sneaking or fire resistance protects
            static float magmaCooldown = 0.0f;
            magmaCooldown = std::max(0.0f, magmaCooldown - deltaTime);
            const Vec3 at = player.position();
            Block below = Block::Air;
            if (magmaCooldown <= 0.0f && player.isGrounded() && !player.isSneaking() &&
                !statusEffects.fireImmune() &&
                world.tryGetBlockAtWorld(static_cast<int>(std::floor(at.x)),
                                         static_cast<int>(std::floor(at.y - 0.1f)),
                                         static_cast<int>(std::floor(at.z)), below) &&
                below == Block::MagmaBlock) {
                magmaCooldown = 0.5f;
                if (survival.damage(1.0f, inventory))
                    soundManager.playGlobalSound(MobSound::PlayerHurt);
            }
        }
        if (player.inWater())
            fireBurnTimer = 0.0f; // WATER_FLOW
        if (fireBurnTimer > 0.0f) {
            fireBurnTimer -= deltaTime;
            if (!statusEffects.fireImmune() && fireDamageCooldown <= 0.0f &&
                survival.damage(1.0f, inventory)) {
                soundManager.playGlobalSound(MobSound::PlayerHurt);
                survival.addExhaustion(0.1f);
                fireDamageCooldown = 1.0f;
            }
        }
        furnaces.update(world, deltaTime);
        // HOPPER_TRANSFER: every 0.4 s (8 redstone ticks) each unpowered hopper
        // pushes one item into the container it faces, then pulls one item from the
        // container above it (or from an item lying on top of it). Hoppers keep
        // their items in `chests` (the first 5 slots).
        {
            static float hopperClock = 0.0f;
            static float hopperScanClock = 1.0f;
            hopperClock += deltaTime;
            hopperScanClock += deltaTime;
            if (hopperScanClock >= 1.0f) {
                // A hopper that was never opened has no storage yet: register the ones
                // near the player.
                hopperScanClock = 0.0f;
                const Vec3 scanCenter = player.position();
                const int scanX = static_cast<int>(std::floor(scanCenter.x));
                const int scanY = static_cast<int>(std::floor(scanCenter.y));
                const int scanZ = static_cast<int>(std::floor(scanCenter.z));
                for (int hx = scanX - 16; hx <= scanX + 16; ++hx) {
                    for (int hz = scanZ - 16; hz <= scanZ + 16; ++hz) {
                        if (!world.isChunkLoadedAt(hx, hz))
                            continue;
                        for (int hy = scanY - 12; hy <= scanY + 12; ++hy) {
                            Block scanned = Block::Air;
                            if (world.tryGetBlockAtWorld(hx, hy, hz, scanned) &&
                                redstone::isHopper(scanned)) {
                                chests.open(hx, hy, hz);
                            }
                        }
                    }
                }
            }
            if (hopperClock >= 0.4f) {
                hopperClock = 0.0f;
                std::vector<ChestKey> hopperKeys;
                for (const auto& entry : chests.all()) {
                    Block here = Block::Air;
                    if (world.isChunkLoadedAt(entry.first.x, entry.first.z) &&
                        world.tryGetBlockAtWorld(entry.first.x, entry.first.y, entry.first.z,
                                                 here) &&
                        redstone::isHopper(here)) {
                        hopperKeys.push_back(entry.first);
                    }
                }
                // Locked by redstone: a power source next to the hopper, directly or
                // through a solid block (same rules the doors use).
                const auto hopperPowered = [&](const ChestKey& key) -> bool {
                    constexpr int around[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, -1, 0},
                                                  {0, 1, 0},  {0, 0, -1}, {0, 0, 1}};
                    const redstone::BlockPosition self{key.x, key.y, key.z};
                    for (const auto& o : around) {
                        const redstone::BlockPosition np{key.x + o[0], key.y + o[1], key.z + o[2]};
                        Block nb = Block::Air;
                        if (!world.tryGetBlockAtWorld(np.x, np.y, np.z, nb))
                            continue;
                        if (redstone::Redstone::signalToward(nb, np, self) > 0)
                            return true;
                        if (!redstone::Redstone::supportsRedstone(nb))
                            continue;
                        for (const auto& p : around) {
                            const redstone::BlockPosition sp{np.x + p[0], np.y + p[1], np.z + p[2]};
                            Block sb = Block::Air;
                            if (!world.tryGetBlockAtWorld(sp.x, sp.y, sp.z, sb))
                                continue;
                            int sx = 0, sy = 0, sz = 0;
                            if (redstone::isRedstoneLever(sb) && redstone::leverPowered(sb)) {
                                redstone::leverSupportOffset(sb, sx, sy, sz);
                                if (sp.x + sx == np.x && sp.y + sy == np.y && sp.z + sz == np.z)
                                    return true;
                            } else if (redstone::isRedstoneButton(sb) &&
                                       redstone::buttonPressed(sb)) {
                                redstone::leverSupportOffset(
                                    redstone::leverBlock(redstone::buttonMount(sb), false), sx, sy,
                                    sz);
                                if (sp.x + sx == np.x && sp.y + sy == np.y && sp.z + sz == np.z)
                                    return true;
                            } else if (redstone::isRepeater(sb) && redstone::repeaterPowered(sb)) {
                                if (redstone::Redstone::signalToward(sb, sp, np) > 0)
                                    return true;
                            } else if (redstone::isRedstoneTorch(sb) &&
                                       redstone::redstoneTorchLit(sb) && p[1] == -1) {
                                return true; // a lit torch under the solid block
                            } else if (redstone::isRedstonePressurePlate(sb) &&
                                       redstone::pressurePlateStrength(sb) > 0 && p[1] == 1) {
                                return true; // a pressed plate on top of the solid block
                            }
                        }
                    }
                    return false;
                };
                // One item into a furnace: from above -> input (what it can smelt),
                // sideways -> fuel.
                const auto pushIntoFurnace = [&](int fx, int fy, int fz, Block furnaceBlock,
                                                 bool fromTop, const ItemStack& one) -> bool {
                    const bool accepted =
                        fromTop ? furnaceCanSmelt(one, unlitFurnaceBlock(furnaceBlock))
                                : furnaceFuelSeconds(one) > 0.0f;
                    if (!accepted)
                        return false;
                    FurnaceState& furnace = furnaces.open(fx, fy, fz);
                    ItemStack& slot = fromTop ? furnace.input : furnace.fuel;
                    if (slot.empty()) {
                        slot = one;
                        if (fromTop)
                            furnace.cookProgress = 0.0f;
                        return true;
                    }
                    if (stacksMerge(slot, one) && slot.count < itemStackLimit(slot)) {
                        slot.count += 1;
                        return true;
                    }
                    return false;
                };
                for (const ChestKey& key : hopperKeys) {
                    Block here = Block::Air;
                    if (!world.tryGetBlockAtWorld(key.x, key.y, key.z, here) ||
                        !redstone::isHopper(here) || hopperPowered(key))
                        continue;
                    ChestState& hopper = chests.open(key.x, key.y, key.z);
                    const int facing = redstone::hopperFacing(here);

                    // 1. push one item into the container the spout points at
                    int tx = key.x, ty = key.y, tz = key.z;
                    switch (facing) {
                    case 0:
                        --ty;
                        break; // down
                    case 1:
                        --tz;
                        break; // north
                    case 2:
                        ++tx;
                        break; // east
                    case 3:
                        ++tz;
                        break; // south
                    default:
                        --tx;
                        break; // west
                    }
                    Block targetBlock = Block::Air;
                    if (world.isChunkLoadedAt(tx, tz) &&
                        world.tryGetBlockAtWorld(tx, ty, tz, targetBlock)) {
                        if (redstone::isHopper(targetBlock)) {
                            chestMoveOne(hopper, HopperSlotCount, chests.open(tx, ty, tz),
                                         HopperSlotCount);
                        } else if (redstone::isDispenser(targetBlock)) { // HOPPER_DISPENSER
                            chestMoveOne(hopper, HopperSlotCount, chests.open(tx, ty, tz),
                                         DispenserSlotCount);
                        } else if (redstone::isChestLike(targetBlock) ||
                                   isBarrelBlock(targetBlock)) { // TRAPPED_CHEST
                            chestMoveOne(hopper, HopperSlotCount, chests.open(tx, ty, tz),
                                         ChestSlotCount);
                        } else if (isFurnaceLikeBlock(targetBlock)) {
                            for (std::size_t index = 0; index < HopperSlotCount; ++index) {
                                ItemStack& slot = hopper.slots[index];
                                if (slot.empty())
                                    continue;
                                ItemStack one = slot;
                                one.count = 1;
                                if (!pushIntoFurnace(tx, ty, tz, targetBlock, facing == 0, one))
                                    continue;
                                if (--slot.count <= 0)
                                    slot = {};
                                break;
                            }
                        }
                    }

                    // 2. pull one item from the container above, else suck up an item
                    // lying on top
                    Block above = Block::Air;
                    if (!world.tryGetBlockAtWorld(key.x, key.y + 1, key.z, above))
                        continue;
                    if (redstone::isHopper(above) ||
                        redstone::isDispenser(above) // HOPPER_DISPENSER
                        || redstone::isChestLike(above) || isBarrelBlock(above)) { // TRAPPED_CHEST
                        chestMoveOne(chests.open(key.x, key.y + 1, key.z),
                                     redstone::isHopper(above)      ? HopperSlotCount
                                     : redstone::isDispenser(above) ? DispenserSlotCount
                                                                    : ChestSlotCount,
                                     hopper, HopperSlotCount);
                    } else if (isFurnaceLikeBlock(above)) { // HOPPER_FURNACE_OUT: the finished item
                        if (FurnaceState* furnace = furnaces.find(key.x, key.y + 1, key.z)) {
                            if (!furnace->output.empty()) {
                                ItemStack one = furnace->output;
                                one.count = 1;
                                if (chestInsertOne(hopper, HopperSlotCount, one) &&
                                    --furnace->output.count <= 0) {
                                    furnace->output = {};
                                }
                            }
                        }
                    } else {
                        droppedItems.takeOneWith(Vec3{static_cast<float>(key.x), key.y + 0.9f,
                                                      static_cast<float>(key.z)},
                                                 Vec3{key.x + 1.0f, key.y + 1.9f, key.z + 1.0f},
                                                 [&](const ItemStack& one) {
                                                     return chestInsertOne(hopper, HopperSlotCount,
                                                                           one);
                                                 });
                    }
                }
            }
        }
        {
            static float specialFurnaceSoundTimer = 0.0f;
            specialFurnaceSoundTimer = std::max(0.0f, specialFurnaceSoundTimer - deltaTime);
            if (specialFurnaceSoundTimer <= 0.0f) {
                for (const auto& entry : furnaces.all()) {
                    if (!entry.second.lit())
                        continue;
                    Block activeBlock = Block::Air;
                    if (!world.tryGetBlockAtWorld(entry.first.x, entry.first.y, entry.first.z,
                                                  activeBlock))
                        continue;
                    if (activeBlock == Block::LitBlastFurnace) {
                        soundManager.playBlastFurnaceActive();
                        specialFurnaceSoundTimer = 3.0f;
                        break;
                    }
                    if (activeBlock == Block::LitSmoker) {
                        soundManager.playSmokerActive();
                        specialFurnaceSoundTimer = 3.0f;
                        break;
                    }
                }
            }
        }
        // MOB_POOF_V2: a white cloud the moment a mob starts dying (not for a blown
        // creeper).
        {
            poofBlastTimer = std::max(0.0f, poofBlastTimer - deltaTime);
            for (auto& tracked : deathTracks)
                tracked.second.seen = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::LlamaSpit || entity->mobType() == MobType::Arrow)
                    continue; // SKELETON
                DeathTrack& track = deathTracks[entity.get()];
                track.position = entity->position;
                track.width = entity->width;
                track.height = entity->height;
                track.creeper = entity->mobType() == MobType::Creeper;
                track.seen = true;
                if (track.puffed || !(entity->dying || entity->dead))
                    continue;
                track.puffed = true;
                const float blastX = track.position.x - poofBlastCenter.x;
                const float blastY = track.position.y - poofBlastCenter.y;
                const float blastZ = track.position.z - poofBlastCenter.z;
                const bool blownCreeper = track.creeper && poofBlastTimer > 0.0f &&
                                          blastX * blastX + blastZ * blastZ < 4.0f &&
                                          std::abs(blastY) < 2.5f;
                if (!blownCreeper) {
                    for (int index = 0; index < 20; ++index) { // JAVA_PARTICLES
                        const auto roll = [&ambientParticles]() {
                            return ambientParticles.random01();
                        };
                        const Vec3 at{track.position.x + (roll() - 0.5f) * track.width * 2.0f,
                                      track.position.y + roll() * track.height,
                                      track.position.z + (roll() - 0.5f) * track.width * 2.0f};
                        const auto speed = [&roll]() { // blocks per second
                            return (roll() - roll()) * 0.4f + (roll() * 2.0f - 1.0f);
                        };
                        const float grey = 0.7f + roll() * 0.3f;
                        const float shape = roll() * roll();
                        const float ticks = std::floor(16.0f / (roll() * 0.8f + 0.2f)) + 2.0f;
                        spawnDescribedParticle("poof", at, Vec3{speed(), speed(), speed()}, grey,
                                               grey, grey, 0.2f * (shape * 6.0f + 1.0f),
                                               ticks / 20.0f, -1.6f, 2.11f, 0.0f, false, 0.0f,
                                               0.7f, true);
                    }
                }
            }
            for (auto it = deathTracks.begin(); it != deathTracks.end();) {
                if (it->second.seen)
                    ++it;
                else
                    it = deathTracks.erase(it);
            }
        }
        // Play queued mob sounds before EntityManager may erase dead entities.
        for (const auto& entity : entityManager.entities()) {
            for (const MobSound sound : entity->pendingSounds) {
                soundManager.playMobSound(sound, entity->position, camera.position, camera.yaw);
            }
            entity->pendingSounds.clear();
        }
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Spider) {
                static_cast<Spider*>(entity.get())->setNighttimeActive(dayNight.isNight());
            }
        }
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Fox) {
                static_cast<Fox*>(entity.get())->setNighttime(dayNight.isNight());
            }
        }
        // NAUTILUS_SCREEN: while its screen is open the saddle slot and the
        // nautilus follow each other; the screen closes if the nautilus is gone.
        if (nautilusScreen != nullptr) {
            bool screenNautilusAlive = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity.get() == nautilusScreen && !entity->dying && !entity->dead) {
                    screenNautilusAlive = true;
                    break;
                }
            }
            FurnaceState* screenSlots = furnaces.find(furnaceX, furnaceY, furnaceZ);
            if (!screenNautilusAlive || screenSlots == nullptr || !furnaceOpen) {
                closeScreens();
            } else {
                if (screenSlots->input.count > 1) {
                    // The slot holds a single saddle: the rest goes back to the
                    // inventory.
                    ItemStack extraSaddles = screenSlots->input;
                    extraSaddles.count -= 1;
                    screenSlots->input.count = 1;
                    insertStack(inventory, extraSaddles);
                }
                nautilusScreen->setSaddled(!screenSlots->input.empty() &&
                                           screenSlots->input.craftItem == CraftItem::Saddle);
            }
        }
        // TURTLE_EGGS: eggs crack and hatch near the player; walkers may break
        // them.
        {
            TurtleEggs::Hooks eggHooks;
            eggHooks.playSound = [&](MobSound sound, Vec3 where) {
                soundManager.playMobSound(sound, where, camera.position, camera.yaw);
            };
            eggHooks.spawnBaby = [&](Vec3 where) {
                entityManager.spawn(std::make_unique<Turtle>(where, true));
            };
            TurtleEggs::update(turtleEggState, world, entityManager.entities(), player.position(),
                               deltaTime, eggHooks);
        }
        // TURTLE: turtles follow a player who holds seagrass.
        {
            const ItemStack& turtleHeld = inventory.selectedStack();
            const bool holdsSeagrass = !inventoryOpen && !craftingOpen && !signEditorOpen &&
                                       !turtleHeld.isCraftItem() && turtleHeld.count > 0 &&
                                       turtleHeld.type == Block::Seagrass;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Turtle) {
                    static_cast<Turtle*>(entity.get())->setPlayerHoldsSeagrass(holdsSeagrass);
                }
            }
        }
        // NAUTILUS: a calm nautilus follows a player holding a fish; the rider
        // steers.
        {
            const CraftItem heldCraft = inventory.selectedStack().craftItem;
            const bool holdsFish =
                !inventoryOpen && !craftingOpen && !signEditorOpen &&
                (heldCraft == CraftItem::RawCod || heldCraft == CraftItem::RawSalmon ||
                 heldCraft == CraftItem::TropicalFish || heldCraft == CraftItem::CookedCod ||
                 heldCraft == CraftItem::CookedSalmon || heldCraft == CraftItem::Pufferfish);
            bool riderStillThere = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::Nautilus)
                    continue;
                Nautilus* nautilus = static_cast<Nautilus*>(entity.get());
                nautilus->setPlayerHoldsFish(holdsFish);
                if (nautilus == riddenNautilus && !entity->dying && !entity->dead) {
                    riderStillThere = true;
                }
            }
            if (riddenNautilus != nullptr) {
                const bool dismountKey = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
                if (!riderStillThere || dismountKey) {
                    if (riderStillThere) {
                        const Vec3 p = riddenNautilus->position;
                        player.teleport({p.x, p.y + riddenNautilus->height + 0.2f, p.z});
                    }
                    player.setRiding(false);
                    riddenNautilus = nullptr;
                } else {
                    const Vec3 f = camera.forward();
                    const float yawRadians = camera.yaw * 0.01745329251994329577f;
                    const Vec3 rideRight{-std::sin(yawRadians), 0.0f, std::cos(yawRadians)};
                    float forwardInput = 0.0f;
                    float rightInput = 0.0f;
                    if (glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS)
                        forwardInput += 1.0f;
                    if (glfwGetKey(window, GLFW_KEY_S) == GLFW_PRESS)
                        forwardInput -= 1.0f;
                    if (glfwGetKey(window, GLFW_KEY_D) == GLFW_PRESS)
                        rightInput += 1.0f;
                    if (glfwGetKey(window, GLFW_KEY_A) == GLFW_PRESS)
                        rightInput -= 1.0f;
                    const Vec3 wish{f.x * forwardInput + rideRight.x * rightInput,
                                    f.y * forwardInput,
                                    f.z * forwardInput + rideRight.z * rightInput};
                    const bool dashKeyDown = glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS;
                    riddenNautilus->setRiderInput(wish, dashKeyDown && !nautilusDashKeyWasDown);
                    nautilusDashKeyWasDown = dashKeyDown;
                }
            }
        }
        // MINECART_RIDE: W pushes, S brakes, left shift gets out.
        if (openCart != nullptr) { // CHEST_MINECART: keep the cart up to date
            bool alive = false;
            for (const auto& entity : entityManager.entities())
                if (entity.get() == openCart && !entity->dying && !entity->dead)
                    alive = true;
            if (alive)
                openCart->cargo = chests.open(0, CartChestY, 0);
            else
                closeScreens();
        }
        if (openBoat != nullptr) { // BOAT: keep the boat up to date
            bool alive = false;
            for (const auto& entity : entityManager.entities())
                if (entity.get() == openBoat && !entity->dying && !entity->dead)
                    alive = true;
            if (alive)
                openBoat->cargo = chests.open(0, CartChestY, 0);
            else
                closeScreens();
        }
        if (riddenBoat != nullptr) { // BOAT: W/S paddle, A/D turn, left shift gets out
            bool boatStillThere = false;
            for (const auto& entity : entityManager.entities())
                if (entity.get() == riddenBoat && !entity->dying && !entity->dead)
                    boatStillThere = true;
            if (!boatStillThere || glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS) {
                if (boatStillThere) {
                    const Vec3 p = riddenBoat->position;
                    player.teleport({p.x, p.y + 0.8f, p.z});
                }
                player.setRiding(false);
                riddenBoat = nullptr;
            } else {
                const auto held = [&](int key) {
                    return !inventoryOpen && !craftingOpen && !signEditorOpen &&
                           glfwGetKey(window, key) == GLFW_PRESS;
                };
                riddenBoat->setRiderInput(
                    (held(GLFW_KEY_W) ? 1.0f : 0.0f) - (held(GLFW_KEY_S) ? 1.0f : 0.0f),
                    (held(GLFW_KEY_D) ? 1.0f : 0.0f) - (held(GLFW_KEY_A) ? 1.0f : 0.0f));
            }
        }
        if (riddenMinecart != nullptr) {
            bool cartStillThere = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity.get() == riddenMinecart && !entity->dying && !entity->dead) {
                    cartStillThere = true;
                }
            }
            if (!cartStillThere || glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS) {
                if (cartStillThere) {
                    const Vec3 p = riddenMinecart->position;
                    player.teleport({p.x, p.y + 1.0f, p.z});
                }
                player.setRiding(false);
                riddenMinecart = nullptr;
            } else {
                float throttle = 0.0f;
                if (!inventoryOpen && !craftingOpen && !signEditorOpen) {
                    if (glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS)
                        throttle += 1.0f;
                    if (glfwGetKey(window, GLFW_KEY_S) == GLFW_PRESS)
                        throttle -= 1.0f;
                }
                riddenMinecart->setRiderInput(throttle, camera.forward());
            }
        }
        {
            // INVISIBILITY: mobs notice you from less far away (armor makes you
            // visible again).
            int armorPieces = 0;
            for (const ItemStack& worn : inventory.equippedArmorView()) {
                if (worn.isArmor())
                    ++armorPieces;
            }
            Mob::PlayerDetectionScale = statusEffects.mobDetectionScale(armorPieces);
        }
        {
            // DOLPHINS_GRACE: while you swim, a dolphin within 10 blocks gives you
            // Dolphin's Grace for 5 s, refreshed for as long as it stays within 16
            // blocks (vanilla).
            static bool dolphinEscort = false;
            const Vec3 feet = player.position();
            const Vec3 swimVelocity = player.velocity();
            const bool swimmingFast = player.inWater() && !player.isGrounded() &&
                                      std::hypot(swimVelocity.x, swimVelocity.z) > 1.0f;
            bool dolphinNear = false;
            if (swimmingFast) {
                const float range = dolphinEscort ? 16.0f : 10.0f;
                for (const auto& entity : entityManager.entities()) {
                    if (entity->mobType() != MobType::Dolphin || entity->dying || entity->dead) {
                        continue;
                    }
                    const float dx = entity->position.x - feet.x;
                    const float dy = entity->position.y - feet.y;
                    const float dz = entity->position.z - feet.z;
                    if (dx * dx + dy * dy + dz * dz <= range * range) {
                        dolphinNear = true;
                        break;
                    }
                }
            }
            dolphinEscort = dolphinNear;
            if (dolphinNear)
                statusEffects.add(EffectType::DolphinsGrace, 5.0f);
        }
        // CREAKING: the Creaking freezes while the player looks at it; hearts wake
        // it at night.
        Creaking::setViewer(camera.position, camera.forward());
        Phantom::setDaylight(!dayNight.isNight());              // REDSTONE_PHANTOM
        Enderman::setViewer(camera.position, camera.forward()); // REDSTONE_ENDERMAN
        Enderman::setDaylight(!dayNight.isNight());             // REDSTONE_ENDERMAN_VANILLA
        for (const auto& entity : entityManager.entities()) {   // REDSTONE_ENDERMAN_PARTICLES
            if (entity->mobType() != MobType::Enderman)
                continue;
            Enderman* enderman = static_cast<Enderman*>(entity.get());
            if (ambientParticles.particleCount() < 380) {
                const float chance = deltaTime * 40.0f; // about 40 per second per enderman
                int count = static_cast<int>(chance);
                if (ambientParticles.random01() < chance - static_cast<float>(count))
                    ++count;
                spawnDescribedPortal(enderman->position, count);
            }
            Vec3 from{};
            Vec3 to{};
            if (enderman->takeTeleport(from, to)) {
                spawnDescribedPortal(from, 32);
                spawnDescribedPortal(to, 32);
            }
        }
        {
            static CreakingSpawner creakingSpawner;
            creakingSpawner.update(world, entityManager, player.position(), dayNight.isNight(),
                                   deltaTime);
        }
        villagerStore.spawnReady(world, entityManager); // VILLAGER-SAVE
        {                                               // RAID
            const bool testKey = glfwGetKey(window, GLFW_KEY_V) == GLFW_PRESS; // RAID_KEYS
            if (testKey && !raidTestKeyWasDown) {
                if (glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS ||
                    glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) == GLFW_PRESS) {
                    // RAID_WAVES: Shift+V picks the difficulty of the next raid
                    std::cout << "Raid difficulty: " << raid.cycleDifficulty() << std::endl;
                } else {
                    raid.giveBadOmen(); // V: to test it
                }
            }
            raidTestKeyWasDown = testKey;
            // RAID_KEYS: B takes the player next to the nearest raider of the current wave
            static bool waveKeyWasDown = false;
            const bool waveKey = glfwGetKey(window, GLFW_KEY_B) == GLFW_PRESS;
            if (waveKey && !waveKeyWasDown && !inventoryOpen && !craftingOpen && !chestOpen &&
                !signEditorOpen) {
                const Entity* target = nullptr;
                float best = 0.0f;
                for (const auto& entity : entityManager.entities()) {
                    if (!entity->raider || entity->dying || entity->dead)
                        continue;
                    const float dx = entity->position.x - player.position().x;
                    const float dz = entity->position.z - player.position().z;
                    if (target == nullptr || dx * dx + dz * dz < best) {
                        target = entity.get();
                        best = dx * dx + dz * dz;
                    }
                }
                if (target == nullptr) {
                    std::cout << "No raid wave right now" << std::endl;
                } else {
                    // a free spot about 6 blocks from it, otherwise right where it stands
                    Vec3 spot = target->position;
                    bool found = false;
                    for (int side = 0; side < 8 && !found; ++side) {
                        const float angle = static_cast<float>(side) * 0.7853982f;
                        const int x = static_cast<int>(
                            std::floor(target->position.x + std::cos(angle) * 6.0f));
                        const int z = static_cast<int>(
                            std::floor(target->position.z + std::sin(angle) * 6.0f));
                        const int top = static_cast<int>(std::floor(target->position.y)) + 4;
                        for (int y = top; y >= top - 10 && !found; --y) {
                            if (world.isSolidAtBlock(x, y - 1, z) && !world.isSolidAtBlock(x, y, z) &&
                                !world.isSolidAtBlock(x, y + 1, z)) {
                                spot = {static_cast<float>(x) + 0.5f, static_cast<float>(y),
                                        static_cast<float>(z) + 0.5f};
                                found = true;
                            }
                        }
                    }
                    player.teleport(spot);
                }
            }
            waveKeyWasDown = waveKey;
            const Raid::Events raidEvents =
                raid.update(deltaTime, world, entityManager, player.position());
            if (raidEvents.bell) {
                soundManager.playBellRing();
            }
            if (raidEvents.horn) {
                soundManager.playRaidHorn();
            }
            if (raidEvents.bottle) { // OMINOUS_BOTTLE: the captain drops it
                droppedItems.spawnCraftStack(
                    CraftItem::OminousBottle, 1,
                    {raidEvents.bottleAt.x, raidEvents.bottleAt.y + 1.0f, raidEvents.bottleAt.z},
                    {0.0f, 2.0f, 0.0f}, false, 0.0f, 0.5f);
            }
            if (raidEvents.victory) { // RAID_END
                soundManager.playGlobalSound(MobSound::VillagerYes, 1.0f);
                soundManager.playBellRing();
            }
            if (raidEvents.defeat) {
                soundManager.playGlobalSound(MobSound::VillagerNo, 1.0f);
            }
            // RAID_GIFTS: a Hero of the Village gets presents from villagers within 5 blocks.
            static std::unordered_map<const Entity*, float> giftWait;
            if (!raid.isHero())
                giftWait.clear();
            for (const auto& entity : entityManager.entities()) {
                if (!raid.isHero() || entity->mobType() != MobType::Villager || entity->dying)
                    continue;
                const auto* villager = static_cast<const Villager*>(entity.get());
                const float dx = player.position().x - entity->position.x;
                const float dy = player.position().y - entity->position.y;
                const float dz = player.position().z - entity->position.z;
                float& wait = giftWait.try_emplace(entity.get(), 2.0f).first->second;
                wait = std::max(0.0f, wait - deltaTime);
                if (villager->isBabyVillager() || wait > 0.0f ||
                    dx * dx + dy * dy + dz * dz > 25.0f)
                    continue;
                const auto pick = [](std::initializer_list<CraftItem> items) {
                    return items.begin()[std::rand() % items.size()];
                };
                using Job = VillagerModel::Profession;
                using C = CraftItem;
                CraftItem gift = C::WheatSeeds; // no job or nitwit
                switch (villager->getProfession()) {
                case Job::Armorer:
                case Job::Toolsmith:
                case Job::Weaponsmith:
                    gift = pick({C::IronIngot, C::IronNugget, C::Coal});
                    break;
                case Job::Butcher:
                    gift = pick({C::CookedBeef, C::CookedPorkchop, C::CookedChicken,
                                 C::CookedMutton, C::CookedRabbit});
                    break;
                case Job::Cartographer:
                    gift = pick({C::Paper, C::EmptyMap});
                    break;
                case Job::Cleric:
                    gift = pick({C::RedstoneDust, C::LapisLazuli});
                    break;
                case Job::Farmer:
                    gift = pick({C::Bread, C::PumpkinPie, C::Cookie});
                    break;
                case Job::Fisherman:
                    gift = pick({C::CookedCod, C::CookedSalmon});
                    break;
                case Job::Fletcher:
                    gift = C::Arrow;
                    break;
                case Job::Leatherworker:
                    gift = C::Leather;
                    break;
                case Job::Librarian:
                    gift = C::Book;
                    break;
                case Job::Mason:
                    gift = C::ClayBall;
                    break;
                case Job::Shepherd:
                    gift = pick({C::WhiteWool, C::YellowWool, C::RedWool, C::BlueWool});
                    break;
                default:
                    break;
                }
                // tossed from the villager towards the player
                const Vec3 from{entity->position.x, entity->position.y + 1.2f, entity->position.z};
                droppedItems.spawnCraftStack(gift, 1, from, {dx * 0.9f, 2.5f, dz * 0.9f}, false,
                                             0.0f, 0.6f);
                soundManager.playGlobalSound(MobSound::VillagerYes, 0.6f);
                wait = 30.0f + static_cast<float>(std::rand() % 300);
            }
        }
        entityManager.update(world, player.position(), deltaTime);
        if ((villagerAutosaveSeconds += deltaTime) >= 300.0f) {
            villagerAutosaveSeconds = 0.0f;
            if (!saveTime(worldDirectory, dayNight)) {
                std::cerr << "Could not save the time of day\n";
            }
            if (!raid.save(worldDirectory)) { // RAID_SAVE
                std::cerr << "Could not save the raid\n";
            }
            std::string villagerError;
            storeVehicles();
            if (!villagerStore.save(worldDirectory, entityManager, villagerError)) {
                std::cerr << "Could not save villagers: " << villagerError << '\n';
            }
        }

        { // REDSTONE_MOB_POTIONS: tick poison / slowness on mobs
            if (!g_mobPotion.empty()) {
                for (auto& entry : g_mobPotion)
                    entry.second.seen = false;
                for (const auto& entity : entityManager.entities()) {
                    const auto it = g_mobPotion.find(entity.get());
                    if (it == g_mobPotion.end())
                        continue;
                    MobPotionState& state = it->second;
                    if (entity->dead || entity->dying)
                        continue;
                    if (state.poison > 0.0f) {
                        state.poison -= deltaTime;
                        state.poisonTick -= deltaTime;
                        if (state.poisonTick <= 0.0f) {
                            state.poisonTick += 1.25f;
                            if (entity->health > 1.0f) { // poison never kills
                                entity->health -= 1.0f;
                                entity->hurtTimer = Entity::HurtDuration;
                                entity->onHurt(false);
                            }
                        }
                    }
                    if (state.slow > 0.0f) {
                        if (Mob* mob = dynamic_cast<Mob*>(entity.get())) {
                            if (state.baseSpeed < 0.0f)
                                state.baseSpeed = mob->movementSpeed;
                            mob->movementSpeed = state.baseSpeed * 0.85f;
                            state.slow -= deltaTime;
                            if (state.slow <= 0.0f) {
                                mob->movementSpeed = state.baseSpeed;
                                state.baseSpeed = -1.0f;
                            }
                        } else {
                            state.slow = 0.0f;
                        }
                    }
                    state.seen = state.poison > 0.0f || state.slow > 0.0f;
                }
                for (auto it = g_mobPotion.begin(); it != g_mobPotion.end();)
                    it = it->second.seen ? std::next(it) : g_mobPotion.erase(it);
            }
        }
        // LAVA_MOBS: mobs in lava burn (4 damage / 0.5 s), float and are slowed
        // down.
        {
            static float mobLavaCooldown = 0.0f;
            mobLavaCooldown -= deltaTime;
            const bool mobLavaTick = mobLavaCooldown <= 0.0f;
            if (mobLavaTick)
                mobLavaCooldown = 0.5f;
            const auto lavaAt = [&](float x, float y, float z) {
                Block cell = Block::Air;
                return world.tryGetBlockAtWorld(static_cast<int>(std::floor(x)),
                                                static_cast<int>(std::floor(y)),
                                                static_cast<int>(std::floor(z)), cell) &&
                       isAnyLava(cell);
            };
            for (const auto& mob : entityManager.entities()) {
                if (mob->dying || mob->dead)
                    continue;
                const MobType lavaMobType = mob->mobType();
                if (lavaMobType == MobType::Fish || lavaMobType == MobType::Squid ||
                    lavaMobType == MobType::Tadpole || lavaMobType == MobType::Frogspawn ||
                    lavaMobType == MobType::Nautilus || lavaMobType == MobType::LlamaSpit) {
                    continue;
                }
                const Vec3 p = mob->position;
                const bool inMobLava =
                    lavaAt(p.x, p.y + 0.05f, p.z) || lavaAt(p.x, p.y + mob->height * 0.5f, p.z);
                if (!inMobLava)
                    continue;
                mob->velocity.y = std::max(mob->velocity.y, 1.6f);
                mob->velocity.x *= 0.5f;
                mob->velocity.z *= 0.5f;
                if (mobLavaTick)
                    mob->hurt(4.0f, Vec3{0.0f, 0.0f, 0.0f});
            }
        }
        // MOB-DESPAWN-BEGIN (apply_mob_despawn.py): mobs far from the player
        // disappear, so the natural-spawn caps do not fill up with mobs that were
        // left behind.
        {
            constexpr float InstantDespawnDistance = 80.0f;  // removed at once beyond this
            constexpr float RandomDespawnDistance = 40.0f;   // may be removed beyond this ...
            constexpr float IdleSeconds = 30.0f;             // ... after being that far this long
            constexpr float DespawnChancePerSecond = 0.025f; // ... with this chance every second
            struct FarMob {
                const Entity* entity;
                float seconds;
                bool seen;
            };
            static std::vector<FarMob> farMobs;
            for (FarMob& far : farMobs)
                far.seen = false;
            const Vec3 despawnCenter = player.position();
            for (const auto& entity : entityManager.entities()) {
                if (entity->dead || entity->dying || entity->mobType() == MobType::LlamaSpit ||
                    entity->mobType() == MobType::Arrow || entity->mobType() == MobType::Minecart ||
                    entity->mobType() == MobType::Boat) // MINECART_NO_DESPAWN
                    continue;                           // SKELETON
                const float dx = entity->position.x - despawnCenter.x;
                const float dy = entity->position.y - despawnCenter.y;
                const float dz = entity->position.z - despawnCenter.z;
                const float distanceSqr = dx * dx + dy * dy + dz * dz;
                if (distanceSqr > InstantDespawnDistance * InstantDespawnDistance) {
                    entity->dead = true;
                    continue;
                }
                if (distanceSqr <= RandomDespawnDistance * RandomDespawnDistance)
                    continue;
                FarMob* entry = nullptr;
                for (FarMob& far : farMobs) {
                    if (far.entity == entity.get()) {
                        entry = &far;
                        break;
                    }
                }
                if (entry == nullptr) {
                    farMobs.push_back({entity.get(), 0.0f, true});
                    entry = &farMobs.back();
                }
                entry->seen = true;
                entry->seconds += deltaTime;
                if (entry->seconds >= IdleSeconds &&
                    std::uniform_real_distribution<float>(0.0f, 1.0f)(naturalMobSpawnRandom) <
                        DespawnChancePerSecond * deltaTime) {
                    entity->dead = true;
                }
            }
            // forget the mobs that came back near, or no longer exist
            std::size_t kept = 0;
            for (std::size_t index = 0; index < farMobs.size(); ++index) {
                if (farMobs[index].seen)
                    farMobs[kept++] = farMobs[index];
            }
            farMobs.resize(kept);
        }
        // MOB-DESPAWN-END
        // VILLAGE_V1: villagers move into a village the first time you come near it.
        {
            static std::vector<std::pair<int, int>> populatedVillages;
            static float villageCheckTimer = 0.0f;
            villageCheckTimer += deltaTime;
            if (villageCheckTimer >= 1.0f) {
                villageCheckTimer = 0.0f;
                const Vec3 playerPoint = player.position();
                std::vector<std::array<int, 5>> villages;
                world.findStructuresNear("village", static_cast<int>(std::floor(playerPoint.x)),
                                         static_cast<int>(std::floor(playerPoint.z)), 48, villages);
                for (const std::array<int, 5>& site : villages) {
                    const std::pair<int, int> centre{site[0], site[1]};
                    if (std::find(populatedVillages.begin(), populatedVillages.end(), centre) !=
                        populatedVillages.end())
                        continue;
                    // wait until the whole village is loaded
                    if (!world.isChunkLoadedAt(site[0] - 23, site[1] - 23) ||
                        !world.isChunkLoadedAt(site[0] + 23, site[1] + 23) ||
                        !world.isChunkLoadedAt(site[0] - 23, site[1] + 23) ||
                        !world.isChunkLoadedAt(site[0] + 23, site[1] - 23))
                        continue;
                    populatedVillages.push_back(centre);
                    bool lived = false; // saved villagers: do not add more
                    for (const auto& entity : entityManager.entities()) {
                        if (entity->mobType() == MobType::Villager &&
                            std::abs(entity->position.x - static_cast<float>(site[0])) < 32.0f &&
                            std::abs(entity->position.z - static_cast<float>(site[1])) < 32.0f)
                            lived = true;
                    }
                    if (lived)
                        continue;
                    // on the square, around the well
                    constexpr int Spots[6][2] = {{-4, -1}, {-4, 2},  {4, -2},
                                                 {4, 1},   {-1, -4}, {1, 4}};
                    for (int i = 0; i < 6; ++i) {
                        const int sx = site[0] + Spots[i][0];
                        const int sz = site[1] + Spots[i][1];
                        int sy = site[2];
                        for (int up = 0; up < 8 && (world.isSolidAtBlock(sx, sy, sz) ||
                                                    world.isSolidAtBlock(sx, sy + 1, sz));
                             ++up)
                            ++sy;
                        entityManager.spawn(std::make_unique<Villager>(
                            Vec3{static_cast<float>(sx) + 0.5f, static_cast<float>(sy),
                                 static_cast<float>(sz) + 0.5f},
                            false,
                            i < 2 ? VillagerModel::Profession::Farmer
                                  : VillagerModel::Profession::None));
                    }
                }
            }
        }
        // SWAMP_HUT: a witch and a black cat live in every hut.
        {
            static float hutTimer = 0.0f;
            static std::vector<std::array<int, 3>> hutWait; // x, z, seconds until they may return
            hutTimer += deltaTime;
            if (hutTimer >= 1.0f) {
                hutTimer = 0.0f;
                for (auto& hut : hutWait)
                    hut[2] = std::max(0, hut[2] - 1);
                std::vector<std::array<int, 5>> huts;
                world.findStructuresNear("swamp_hut",
                                         static_cast<int>(std::floor(player.position().x)),
                                         static_cast<int>(std::floor(player.position().z)), 48, huts);
                for (const auto& hut : huts) {
                    bool waiting = false;
                    for (const auto& entry : hutWait)
                        waiting = waiting || (entry[0] == hut[0] && entry[1] == hut[1] && entry[2] > 0);
                    if (waiting)
                        continue;
                    bool witch = false;
                    bool cat = false;
                    for (const auto& entity : entityManager.entities()) {
                        const float dx = entity->position.x - static_cast<float>(hut[0]);
                        const float dz = entity->position.z - static_cast<float>(hut[1]);
                        if (entity->dead || dx * dx + dz * dz > 256.0f)
                            continue;
                        witch = witch || entity->mobType() == MobType::Witch;
                        cat = cat || entity->mobType() == MobType::Cat;
                    }
                    // anchor y is the floor layer: they stand one block above it
                    const Vec3 room{static_cast<float>(hut[0]) + 0.5f,
                                    static_cast<float>(hut[2]) + 1.0f,
                                    static_cast<float>(hut[1]) + 0.5f};
                    if (!world.isSolidAtBlock(hut[0], hut[2], hut[1]))
                        continue; // the chunk is not there yet
                    if (!witch)
                        entityManager.spawn(std::make_unique<Witch>(room));
                    if (!cat)
                        entityManager.spawn(
                            std::make_unique<Cat>(room, false, CatModel::Variant::AllBlack));
                    hutWait.erase(std::remove_if(hutWait.begin(), hutWait.end(),
                                                 [&](const std::array<int, 3>& entry) {
                                                     return entry[0] == hut[0] && entry[1] == hut[1];
                                                 }),
                                  hutWait.end());
                    hutWait.push_back({hut[0], hut[1], 120});
                }
            }
        }
        // OUTPOST_PILLAGERS: pillagers live at pillager outposts (numbers of the Minecraft wiki).
        // 8 appear when you come near; new ones keep coming while fewer than GuardCount are inside
        // the spawn box (72 x 54 x 72 blocks centred on the top floor of the watchtower).
        {
            constexpr float CheckSeconds = 1.0f;
            constexpr float ActiveRadius = 52.0f; // outposts this close (to the tower) are awake
            constexpr float BoxHalfWidth = 36.0f; // the wiki box: 72 wide ...
            constexpr float BoxHalfHeight =
                27.0f;                    // ... and 54 high, centred on the tower's top floor
            constexpr int GuardCount = 8; // pillagers an outpost keeps
            constexpr int FirstGroup = 8; // pillagers that appear together
            constexpr float RespawnSeconds = 20.0f; // between two single new pillagers
            constexpr float GroupSeconds = 120.0f;  // before a whole new group (nobody left)
            constexpr float MinPlayerDistance =
                24.0f;                           // Minecraft never spawns closer to the player
            constexpr float SpawnRadius = 26.0f; // they appear this far from the tower at most
            struct OutpostGarrison {
                int x;
                int z;
                float cooldown;
            };
            static std::vector<OutpostGarrison> outpostGarrisons;
            static float outpostCheckTimer = 0.0f;
            outpostCheckTimer += deltaTime;
            for (OutpostGarrison& garrison : outpostGarrisons)
                garrison.cooldown -= deltaTime;
            if (outpostCheckTimer >= CheckSeconds) {
                outpostCheckTimer = 0.0f;
                const Vec3 playerPoint = player.position();
                // {tower x, tower z, top floor y, ground y, half width}
                std::vector<std::array<int, 5>> outposts;
                world.findStructuresNear("pillager_outpost",
                                         static_cast<int>(std::floor(playerPoint.x)),
                                         static_cast<int>(std::floor(playerPoint.z)),
                                         static_cast<int>(ActiveRadius), outposts);
                for (const std::array<int, 5>& outpost : outposts) {
                    OutpostGarrison* garrison = nullptr;
                    for (OutpostGarrison& entry : outpostGarrisons) {
                        if (entry.x == outpost[0] && entry.z == outpost[1])
                            garrison = &entry;
                    }
                    if (garrison == nullptr) {
                        outpostGarrisons.push_back({outpost[0], outpost[1], 0.0f});
                        garrison = &outpostGarrisons.back();
                    }
                    int guards = 0;
                    for (const auto& entity : entityManager.entities()) {
                        if (entity->dead || entity->dying || entity->mobType() != MobType::Pillager)
                            continue;
                        const float guardX = entity->position.x - static_cast<float>(outpost[0]);
                        const float guardZ = entity->position.z - static_cast<float>(outpost[1]);
                        const float guardY = entity->position.y - static_cast<float>(outpost[2]);
                        if (std::abs(guardX) <= BoxHalfWidth && std::abs(guardZ) <= BoxHalfWidth &&
                            std::abs(guardY) <= BoxHalfHeight) {
                            ++guards;
                        }
                    }
                    int toSpawn = 0;
                    if (garrison->cooldown <= 0.0f) {
                        if (guards == 0)
                            toSpawn = FirstGroup;
                        else if (guards < GuardCount)
                            toSpawn = 1;
                    }
                    int spawned = 0;
                    for (int index = 0; index < toSpawn; ++index) {
                        // a place to stand around the tower: its top floor, the platforms, the
                        // ground
                        for (int attempt = 0; attempt < 24; ++attempt) {
                            const float angle = std::uniform_real_distribution<float>(
                                0.0f, 6.2831853f)(naturalMobSpawnRandom);
                            const float distance = std::uniform_real_distribution<float>(
                                0.0f, SpawnRadius)(naturalMobSpawnRandom);
                            const int wx =
                                outpost[0] +
                                static_cast<int>(std::lround(std::cos(angle) * distance));
                            const int wz =
                                outpost[1] +
                                static_cast<int>(std::lround(std::sin(angle) * distance));
                            if (!world.isChunkLoadedAt(wx, wz))
                                continue;
                            const float awayX = static_cast<float>(wx) + 0.5f - playerPoint.x;
                            const float awayZ = static_cast<float>(wz) + 0.5f - playerPoint.z;
                            if (awayX * awayX + awayZ * awayZ <
                                MinPlayerDistance * MinPlayerDistance)
                                continue;
                            // from just above the top floor down: inside the tower this finds its
                            // top floor, outside it finds the platform or the ground
                            int standY = -1;
                            for (int y = outpost[2] + 3; y >= outpost[3] - 3; --y) {
                                Block floor = Block::Air;
                                Block above = Block::Air;
                                Block head = Block::Air;
                                if (!world.tryGetBlockAtWorld(wx, y, wz, floor) ||
                                    !world.tryGetBlockAtWorld(wx, y + 1, wz, above) ||
                                    !world.tryGetBlockAtWorld(wx, y + 2, wz, head)) {
                                    continue;
                                }
                                if (!world.isSolidAtBlock(wx, y, wz) || isAnyWater(floor) ||
                                    world.isSolidAtBlock(wx, y + 1, wz) ||
                                    world.isSolidAtBlock(wx, y + 2, wz) || isAnyWater(above) ||
                                    isAnyWater(head)) {
                                    continue;
                                }
                                standY = y;
                                break;
                            }
                            if (standY < 0)
                                continue;
                            auto guard = std::make_unique<Pillager>(
                                Vec3{static_cast<float>(wx) + 0.5f, static_cast<float>(standY + 1),
                                     static_cast<float>(wz) + 0.5f});
                            guard->captain = toSpawn > 1 && spawned == 0; // RAID
                            entityManager.spawn(std::move(guard));
                            ++spawned;
                            break;
                        }
                    }
                    if (spawned > 0)
                        garrison->cooldown = toSpawn > 1 ? GroupSeconds : RespawnSeconds;
                }
            }
        }
        if (riddenMinecart != nullptr) {
            const Vec3 cartPosition = riddenMinecart->position;
            player.teleport({cartPosition.x, cartPosition.y + 0.1f, cartPosition.z});
            player.syncCamera(camera);
        }
        if (riddenBoat != nullptr) { // BOAT
            const Vec3 boatPosition = riddenBoat->position;
            player.teleport({boatPosition.x, boatPosition.y + 0.1f, boatPosition.z});
            player.syncCamera(camera);
        }
        if (riddenNautilus != nullptr) {
            // The rider sits on top of the nautilus.
            const Vec3 ridePosition = riddenNautilus->position;
            player.teleport({ridePosition.x, ridePosition.y + 0.95f, ridePosition.z});
            player.syncCamera(camera);
        }
        const bool daytime = !dayNight.isNight();
        int zombieCount = 0;
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Zombie) {
                ++zombieCount;
                static_cast<Zombie*>(entity.get())->updateSunExposure(world, daytime, deltaTime);
            } else if (entity->mobType() == MobType::Skeleton) { // SKELETON
                static_cast<Skeleton*>(entity.get())->updateSunExposure(world, daytime, deltaTime);
            }
        }
        const auto spawnHostilePackAt = [&](int centerX, int centerZ, int groupSize,
                                            auto createMob) {
            std::uniform_int_distribution<int> groupOffsetDistribution(-4, 4);
            int spawned = 0;
            for (int member = 0; member < groupSize; ++member) {
                for (int attempt = 0; attempt < 4; ++attempt) {
                    const int x = member == 0
                                      ? centerX
                                      : centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                    const int z = member == 0
                                      ? centerZ
                                      : centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                    if (!world.isChunkLoadedAt(x, z))
                        continue;
                    // MUSHROOM_NO_HOSTILES: nothing hostile spawns on a Mushroom Fields
                    // island (the F6 / F7 / J debug keys still work).
                    if (world.biomeAtWorld(x, z) == BiomeType::MushroomFields)
                        continue;

                    const int surface = world.terrainHeightAt(x, z);
                    Block ground = Block::Air;
                    Block lowerSpace = Block::Air;
                    Block upperSpace = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground) || ground == Block::Air ||
                        ground == Block::Glass || ground == Block::Cactus ||
                        !world.tryGetBlockAtWorld(x, surface + 1, z, lowerSpace) ||
                        (lowerSpace != Block::Air && lowerSpace != Block::SnowLayer) ||
                        !world.tryGetBlockAtWorld(x, surface + 2, z, upperSpace) ||
                        upperSpace != Block::Air) {
                        continue;
                    }

                    entityManager.spawn(createMob(Vec3{static_cast<float>(x) + 0.5f,
                                                       static_cast<float>(surface + 1),
                                                       static_cast<float>(z) + 0.5f}));
                    ++spawned;
                    break;
                }
            }
            return spawned;
        };
        zombieSpawnTimer -= deltaTime;
        if (dayNight.isNight() && zombieSpawnTimer <= 0.0f) {
            zombieSpawnTimer = 8.0f;
            constexpr int MaximumNaturalZombies = 4;
            if (zombieCount < MaximumNaturalZombies) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 30.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 20; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int z =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;

                    const int surface = world.terrainHeightAt(x, z);
                    Block ground = Block::Air;
                    Block lowerSpace = Block::Air;
                    Block upperSpace = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground) || ground == Block::Air ||
                        ground == Block::Glass || ground == Block::Cactus ||
                        !world.tryGetBlockAtWorld(x, surface + 1, z, lowerSpace) ||
                        (lowerSpace != Block::Air && lowerSpace != Block::SnowLayer) ||
                        !world.tryGetBlockAtWorld(x, surface + 2, z, upperSpace) ||
                        upperSpace != Block::Air) {
                        continue;
                    }

                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                        const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                        if (dx * dx + dz * dz < 64.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded)
                        continue;

                    // In Java Edition deserts replace 80% of natural zombie
                    // packs with husk packs. The selected skin stays with the
                    // pack, so normal desert zombies remain possible.
                    const BiomeType spawnBiome = world.biomeAtWorld(x, z);
                    const ZombieModel::Skin zombieSkin =
                        spawnBiome == BiomeType::Desert &&
                                std::bernoulli_distribution(0.80)(naturalMobSpawnRandom)
                            ? ZombieModel::Skin::Husk
                            : ZombieModel::Skin::Zombie;
                    const int groupSize =
                        std::min(std::uniform_int_distribution<int>(1, 4)(naturalMobSpawnRandom),
                                 MaximumNaturalZombies - zombieCount);
                    const int spawned =
                        spawnHostilePackAt(x, z, groupSize, [zombieSkin](Vec3 position) {
                            return std::make_unique<Zombie>(position, zombieSkin);
                        });
                    zombieCount += spawned;
                    if (spawned > 0)
                        break;
                }
            }
        }
        // REDSTONE_DROWNED: drowned spawn in water at least 3 blocks deep, up to 3 at a time.
        static float drownedSpawnTimer = 12.0f;
        drownedSpawnTimer -= deltaTime;
        if (drownedSpawnTimer <= 0.0f) {
            drownedSpawnTimer = 12.0f;
            int drownedCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Zombie &&
                    static_cast<Zombie*>(entity.get())->isDrowned()) {
                    ++drownedCount;
                }
            }
            if (drownedCount < 3) {
                std::uniform_real_distribution<float> drownedAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> drownedDistance(16.0f, 32.0f);
                const Vec3 drownedPlayer = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = drownedAngle(naturalMobSpawnRandom);
                    const float distance = drownedDistance(naturalMobSpawnRandom);
                    const int x =
                        static_cast<int>(std::floor(drownedPlayer.x + std::cos(angle) * distance));
                    const int z =
                        static_cast<int>(std::floor(drownedPlayer.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;
                    const int surface = world.terrainHeightAt(x, z);
                    bool deepWater = true;
                    for (int blockY = surface + 1; blockY <= surface + 3; ++blockY) {
                        Block block = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, blockY, z, block) ||
                            !isWaterBlock(block)) {
                            deepWater = false;
                            break;
                        }
                    }
                    if (!deepWater)
                        continue;
                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        if (entity->mobType() != MobType::Zombie)
                            continue;
                        const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                        const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                        if (dx * dx + dz * dz < 64.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded)
                        continue;
                    entityManager.spawn(std::make_unique<Zombie>(
                        Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(surface) + 1.1f,
                             static_cast<float>(z) + 0.5f},
                        ZombieModel::Skin::Drowned));
                    break;
                }
            }
        }
        // SKELETON: natural spawn at night (like the zombie), up to 5, in packs of
        // 1-3.
        static float skeletonSpawnTimer = 15.0f;
        skeletonSpawnTimer -= deltaTime;
        if (dayNight.isNight() && skeletonSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextSkeletonSpawnDelay(10.0f, 18.0f);
            skeletonSpawnTimer = nextSkeletonSpawnDelay(naturalMobSpawnRandom);
            constexpr int MaximumNaturalSkeletons = 5;
            int skeletonCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Skeleton)
                    ++skeletonCount;
            }
            if (skeletonCount < MaximumNaturalSkeletons) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(16.0f, 32.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 20; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int z =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;
                    const int surface = world.terrainHeightAt(x, z);
                    Block ground = Block::Air;
                    Block lowerSpace = Block::Air;
                    Block upperSpace = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground) || ground == Block::Air ||
                        ground == Block::Glass || ground == Block::Cactus || isWaterBlock(ground) ||
                        !world.tryGetBlockAtWorld(x, surface + 1, z, lowerSpace) ||
                        (lowerSpace != Block::Air && lowerSpace != Block::SnowLayer) ||
                        !world.tryGetBlockAtWorld(x, surface + 2, z, upperSpace) ||
                        upperSpace != Block::Air) {
                        continue;
                    }
                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                        const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                        if (dx * dx + dz * dz < 64.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded)
                        continue;
                    const int groupSize =
                        std::min(std::uniform_int_distribution<int>(1, 3)(naturalMobSpawnRandom),
                                 MaximumNaturalSkeletons - skeletonCount);
                    const int spawned = spawnHostilePackAt(x, z, groupSize, [](Vec3 position) {
                        return std::make_unique<Skeleton>(position);
                    });
                    skeletonCount += spawned;
                    if (spawned > 0)
                        break;
                }
            }
        }
        // REDSTONE_WITCH: natural spawn in swamps at night, one at a time, up to 2.
        static float witchSpawnTimer = 20.0f;
        witchSpawnTimer -= deltaTime;
        if (dayNight.isNight() && witchSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextWitchSpawnDelay(20.0f, 40.0f);
            witchSpawnTimer = nextWitchSpawnDelay(naturalMobSpawnRandom);
            int witchCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Witch)
                    ++witchCount;
            }
            if (witchCount < 2) {
                std::uniform_real_distribution<float> witchAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> witchDistance(16.0f, 32.0f);
                const Vec3 witchPlayer = player.position();
                for (int attempt = 0; attempt < 40; ++attempt) {
                    const float angle = witchAngle(naturalMobSpawnRandom);
                    const float distance = witchDistance(naturalMobSpawnRandom);
                    const int x =
                        static_cast<int>(std::floor(witchPlayer.x + std::cos(angle) * distance));
                    const int z =
                        static_cast<int>(std::floor(witchPlayer.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;
                    const BiomeType witchBiome = world.biomeAtWorld(x, z);
                    if (witchBiome != BiomeType::Swamp && witchBiome != BiomeType::MangroveSwamp)
                        continue;
                    const int surface = world.terrainHeightAt(x, z);
                    Block ground = Block::Air;
                    Block lowerSpace = Block::Air;
                    Block upperSpace = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground) || ground == Block::Air ||
                        isWaterBlock(ground) ||
                        !world.tryGetBlockAtWorld(x, surface + 1, z, lowerSpace) ||
                        lowerSpace != Block::Air ||
                        !world.tryGetBlockAtWorld(x, surface + 2, z, upperSpace) ||
                        upperSpace != Block::Air) {
                        continue;
                    }
                    if (spawnHostilePackAt(x, z, 1, [](Vec3 position) {
                            return std::make_unique<Witch>(position);
                        }) > 0) {
                        break;
                    }
                }
            }
        }
        // REDSTONE_ENDERMAN: natural spawn at night, rare, one at a time, up to 2.
        static float endermanSpawnTimer = 30.0f;
        endermanSpawnTimer -= deltaTime;
        if (dayNight.isNight() && endermanSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextEndermanSpawnDelay(25.0f, 45.0f);
            endermanSpawnTimer = nextEndermanSpawnDelay(naturalMobSpawnRandom);
            constexpr int MaximumNaturalEndermen = 2;
            int endermanCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Enderman)
                    ++endermanCount;
            }
            if (endermanCount < MaximumNaturalEndermen) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(20.0f, 40.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 20; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int z =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;
                    const int surface = world.terrainHeightAt(x, z);
                    Block ground = Block::Air;
                    Block lowerSpace = Block::Air;
                    Block middleSpace = Block::Air;
                    Block upperSpace = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground) || ground == Block::Air ||
                        ground == Block::Glass || ground == Block::Cactus || isWaterBlock(ground) ||
                        !world.tryGetBlockAtWorld(x, surface + 1, z, lowerSpace) ||
                        lowerSpace != Block::Air ||
                        !world.tryGetBlockAtWorld(x, surface + 2, z, middleSpace) ||
                        middleSpace != Block::Air ||
                        !world.tryGetBlockAtWorld(x, surface + 3, z, upperSpace) ||
                        upperSpace != Block::Air) {
                        continue;
                    }
                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                        const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                        if (dx * dx + dz * dz < 64.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded)
                        continue;
                    const int spawned = spawnHostilePackAt(x, z, 1, [](Vec3 position) {
                        return std::make_unique<Enderman>(position);
                    });
                    if (spawned > 0)
                        break;
                }
            }
        }
        // REDSTONE_PHANTOM: insomnia. After 3 day cycles without sleeping, at night
        // under open sky, 1-3 phantoms appear 20-35 blocks above the player
        // (checked every 60-120 s).
        {
            static float phantomSpawnTimer = 90.0f;
            Phantom::timeSinceRest += deltaTime;
            phantomSpawnTimer -= deltaTime;
            if (phantomSpawnTimer <= 0.0f) {
                std::uniform_real_distribution<float> nextPhantomDelay(60.0f, 120.0f);
                phantomSpawnTimer = nextPhantomDelay(naturalMobSpawnRandom);
                const Vec3 phantomPlayer = player.position();
                const int playerX = static_cast<int>(std::floor(phantomPlayer.x));
                const int playerZ = static_cast<int>(std::floor(phantomPlayer.z));
                bool openSky = true;
                for (int y = static_cast<int>(std::floor(phantomPlayer.y)) + 2; y < Chunk::Height;
                     ++y) {
                    if (world.isSolidAtBlock(playerX, y, playerZ)) {
                        openSky = false;
                        break;
                    }
                }
                int phantomCount = 0;
                for (const auto& entity : entityManager.entities()) {
                    if (entity->mobType() == MobType::Phantom)
                        ++phantomCount;
                }
                const int restSeconds = std::max(1, static_cast<int>(Phantom::timeSinceRest));
                if (Phantom::Insomnia && Mob::PlayerTargetable && dayNight.isNight() && openSky &&
                    phantomCount < 8 &&
                    std::uniform_int_distribution<int>(0, restSeconds - 1)(naturalMobSpawnRandom) >=
                        static_cast<int>(Phantom::RestSeconds)) {
                    const int spawnX = playerX + std::uniform_int_distribution<int>(-10, 10)(
                                                     naturalMobSpawnRandom);
                    const int spawnZ = playerZ + std::uniform_int_distribution<int>(-10, 10)(
                                                     naturalMobSpawnRandom);
                    const int spawnY =
                        static_cast<int>(std::floor(phantomPlayer.y)) +
                        std::uniform_int_distribution<int>(20, 34)(naturalMobSpawnRandom);
                    Block spawnBlock = Block::Air;
                    if (spawnY < Chunk::Height - 2 && world.isChunkLoadedAt(spawnX, spawnZ) &&
                        world.tryGetBlockAtWorld(spawnX, spawnY, spawnZ, spawnBlock) &&
                        spawnBlock == Block::Air) {
                        const int groupSize =
                            std::uniform_int_distribution<int>(1, 3)(naturalMobSpawnRandom);
                        for (int index = 0; index < groupSize; ++index) {
                            entityManager.spawn(std::make_unique<Phantom>(Vec3{
                                static_cast<float>(spawnX) + 0.5f +
                                    static_cast<float>(index) * 1.5f,
                                static_cast<float>(spawnY), static_cast<float>(spawnZ) + 0.5f}));
                        }
                    }
                }
            }
        }
        spiderSpawnTimer -= deltaTime;
        if (dayNight.isNight() && spiderSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextSpiderSpawnDelay(8.0f, 14.0f);
            spiderSpawnTimer = nextSpiderSpawnDelay(naturalMobSpawnRandom);
            constexpr int MaximumNaturalSpiders = 4;
            int spiderCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Spider)
                    ++spiderCount;
            }
            if (spiderCount < MaximumNaturalSpiders) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 30.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 20; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int z =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;

                    const int surface = world.terrainHeightAt(x, z);
                    Block ground = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground) || ground == Block::Air ||
                        ground == Block::Glass || ground == Block::Cactus) {
                        continue;
                    }
                    bool clearAbove = true;
                    for (int y = surface + 1; y <= surface + 2; ++y) {
                        Block block = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, y, z, block) || block != Block::Air) {
                            clearAbove = false;
                            break;
                        }
                    }
                    if (!clearAbove)
                        continue;

                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                        const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                        if (dx * dx + dz * dz < 64.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded)
                        continue;

                    const int groupSize =
                        std::min(std::uniform_int_distribution<int>(1, 4)(naturalMobSpawnRandom),
                                 MaximumNaturalSpiders - spiderCount);
                    const int spawned = spawnHostilePackAt(x, z, groupSize, [](Vec3 position) {
                        auto spider = std::make_unique<Spider>(position);
                        spider->setNighttimeActive(true);
                        return spider;
                    });
                    spiderCount += spawned;
                    if (spawned > 0)
                        break;
                }
            }
        }
        // CAVE_SPIDER: there are no mineshaft spawners yet, so cave spiders appear on their own
        // in caves far below the surface while the player is underground.
        {
            static float caveSpiderSpawnTimer = 10.0f;
            caveSpiderSpawnTimer -= deltaTime;
            const Vec3 caveCenter = player.position();
            const int caveColumnX = static_cast<int>(std::floor(caveCenter.x));
            const int caveColumnZ = static_cast<int>(std::floor(caveCenter.z));
            const bool playerUnderground =
                world.isChunkLoadedAt(caveColumnX, caveColumnZ) &&
                caveCenter.y <
                    static_cast<float>(world.terrainHeightAt(caveColumnX, caveColumnZ)) - 8.0f;
            if (playerUnderground && caveSpiderSpawnTimer <= 0.0f) {
                std::uniform_real_distribution<float> nextCaveSpiderDelay(12.0f, 25.0f);
                caveSpiderSpawnTimer = nextCaveSpiderDelay(naturalMobSpawnRandom);
                constexpr int MaximumCaveSpiders = 3;
                int caveSpiderCount = 0;
                for (const auto& entity : entityManager.entities()) {
                    if (entity->mobType() == MobType::CaveSpider)
                        ++caveSpiderCount;
                }
                if (caveSpiderCount < MaximumCaveSpiders) {
                    std::uniform_real_distribution<float> caveAngle(0.0f, 6.28318530718f);
                    std::uniform_real_distribution<float> caveDistance(12.0f, 24.0f);
                    std::uniform_int_distribution<int> caveHeight(-6, 6);
                    for (int attempt = 0; attempt < 30; ++attempt) {
                        const float angle = caveAngle(naturalMobSpawnRandom);
                        const float distance = caveDistance(naturalMobSpawnRandom);
                        const int x =
                            static_cast<int>(std::floor(caveCenter.x + std::cos(angle) * distance));
                        const int z =
                            static_cast<int>(std::floor(caveCenter.z + std::sin(angle) * distance));
                        const int y = static_cast<int>(std::floor(caveCenter.y)) +
                                      caveHeight(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        if (static_cast<float>(y) >
                            static_cast<float>(world.terrainHeightAt(x, z)) - 8.0f)
                            continue; // too close to the surface: not a cave
                        if (world.isSolidAtBlock(x, y, z) || world.isSolidAtBlock(x, y + 1, z) ||
                            !world.isSolidAtBlock(x, y - 1, z))
                            continue; // needs two free blocks above solid ground
                        Block here = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, y, z, here) || isWaterBlock(here))
                            continue;
                        entityManager.spawn(std::make_unique<Spider>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y),
                                 static_cast<float>(z) + 0.5f},
                            true));
                        break;
                    }
                }
            }
        }
        // IRON_GOLEM: a group of 3 or more villagers (within 24 blocks of each other) with no golem
        // within 40 blocks gets a guard. At most 4 golems exist at a time.
        {
            static float golemSpawnTimer = 20.0f;
            golemSpawnTimer -= deltaTime;
            if (golemSpawnTimer <= 0.0f) {
                golemSpawnTimer = 30.0f;
                int golemCount = 0;
                for (const auto& entity : entityManager.entities()) {
                    if (entity->mobType() == MobType::IronGolem && !entity->dying && !entity->dead)
                        ++golemCount;
                }
                bool spawnedGolem = false;
                for (const auto& villager : entityManager.entities()) {
                    if (spawnedGolem || golemCount >= 4)
                        break;
                    if (villager->mobType() != MobType::Villager || villager->dying ||
                        villager->dead)
                        continue;
                    int neighbours = 0;
                    bool guarded = false;
                    for (const auto& other : entityManager.entities()) {
                        if (other->dying || other->dead)
                            continue;
                        const float dx = other->position.x - villager->position.x;
                        const float dz = other->position.z - villager->position.z;
                        const float distanceSquared = dx * dx + dz * dz;
                        if (other->mobType() == MobType::Villager &&
                            distanceSquared <= 24.0f * 24.0f)
                            ++neighbours;
                        if (other->mobType() == MobType::IronGolem &&
                            distanceSquared <= 40.0f * 40.0f)
                            guarded = true;
                    }
                    if (guarded || neighbours < 3)
                        continue;
                    std::uniform_int_distribution<int> golemOffset(-8, 8);
                    for (int attempt = 0; attempt < 16 && !spawnedGolem; ++attempt) {
                        const int x = static_cast<int>(std::floor(villager->position.x)) +
                                      golemOffset(naturalMobSpawnRandom);
                        const int z = static_cast<int>(std::floor(villager->position.z)) +
                                      golemOffset(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        const int baseY = static_cast<int>(std::floor(villager->position.y));
                        for (int y = baseY + 2; y >= baseY - 3; --y) {
                            if (world.isSolidAtBlock(x, y, z) ||
                                world.isSolidAtBlock(x, y + 1, z) ||
                                world.isSolidAtBlock(x, y + 2, z) ||
                                !world.isSolidAtBlock(x, y - 1, z))
                                continue; // a golem needs 3 free blocks above solid ground
                            Block here = Block::Air;
                            if (!world.tryGetBlockAtWorld(x, y, z, here) || isWaterBlock(here))
                                break;
                            entityManager.spawn(std::make_unique<IronGolem>(
                                Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y),
                                     static_cast<float>(z) + 0.5f}));
                            spawnedGolem = true;
                            ++golemCount;
                            break;
                        }
                    }
                }
            }
        }
        // CAT: a group of 2 or more villagers (within 24 blocks of each other) with fewer than 2
        // cats within 40 blocks gets a stray cat. At most 6 cats near the player at a time.
        {
            static float catSpawnTimer = 25.0f;
            catSpawnTimer -= deltaTime;
            if (catSpawnTimer <= 0.0f) {
                catSpawnTimer = 40.0f;
                int catCount = 0;
                for (const auto& entity : entityManager.entities()) {
                    if (entity->mobType() == MobType::Cat && !entity->dying && !entity->dead)
                        ++catCount;
                }
                bool spawnedCat = false;
                for (const auto& villager : entityManager.entities()) {
                    if (spawnedCat || catCount >= 6)
                        break;
                    if (villager->mobType() != MobType::Villager || villager->dying ||
                        villager->dead)
                        continue;
                    int neighbours = 0;
                    int catsNearby = 0;
                    for (const auto& other : entityManager.entities()) {
                        if (other->dying || other->dead)
                            continue;
                        const float dx = other->position.x - villager->position.x;
                        const float dz = other->position.z - villager->position.z;
                        const float distanceSquared = dx * dx + dz * dz;
                        if (other->mobType() == MobType::Villager &&
                            distanceSquared <= 24.0f * 24.0f)
                            ++neighbours;
                        if (other->mobType() == MobType::Cat && distanceSquared <= 40.0f * 40.0f)
                            ++catsNearby;
                    }
                    if (neighbours < 2 || catsNearby >= 2)
                        continue;
                    std::uniform_int_distribution<int> catOffset(-6, 6);
                    for (int attempt = 0; attempt < 16 && !spawnedCat; ++attempt) {
                        const int x = static_cast<int>(std::floor(villager->position.x)) +
                                      catOffset(naturalMobSpawnRandom);
                        const int z = static_cast<int>(std::floor(villager->position.z)) +
                                      catOffset(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        const int baseY = static_cast<int>(std::floor(villager->position.y));
                        for (int y = baseY + 2; y >= baseY - 3; --y) {
                            if (world.isSolidAtBlock(x, y, z) ||
                                world.isSolidAtBlock(x, y + 1, z) ||
                                !world.isSolidAtBlock(x, y - 1, z))
                                continue;
                            Block here = Block::Air;
                            if (!world.tryGetBlockAtWorld(x, y, z, here) || isWaterBlock(here))
                                break;
                            entityManager.spawn(std::make_unique<Cat>(
                                Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y),
                                     static_cast<float>(z) + 0.5f},
                                false, Cat::randomVariant()));
                            spawnedCat = true;
                            ++catCount;
                            break;
                        }
                    }
                }
            }
        }
        // ---- creepers: natural spawn at night, and the explosion when a fuse ends
        // ----
        creeperSpawnTimer -= deltaTime;
        if (dayNight.isNight() && creeperSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextCreeperSpawnDelay(10.0f, 18.0f);
            creeperSpawnTimer = nextCreeperSpawnDelay(naturalMobSpawnRandom);
            constexpr int MaximumNaturalCreepers = 4;
            int creeperCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Creeper)
                    ++creeperCount;
            }
            if (creeperCount < MaximumNaturalCreepers) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 30.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 20; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int z =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;

                    const int surface = world.terrainHeightAt(x, z);
                    Block ground = Block::Air;
                    Block lowerSpace = Block::Air;
                    Block upperSpace = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground) || ground == Block::Air ||
                        ground == Block::Glass || ground == Block::Cactus ||
                        !world.tryGetBlockAtWorld(x, surface + 1, z, lowerSpace) ||
                        (lowerSpace != Block::Air && lowerSpace != Block::SnowLayer) ||
                        !world.tryGetBlockAtWorld(x, surface + 2, z, upperSpace) ||
                        upperSpace != Block::Air) {
                        continue;
                    }

                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                        const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                        if (dx * dx + dz * dz < 64.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded)
                        continue;

                    const int groupSize =
                        std::min(std::uniform_int_distribution<int>(1, 4)(naturalMobSpawnRandom),
                                 MaximumNaturalCreepers - creeperCount);
                    const int spawned = spawnHostilePackAt(x, z, groupSize, [](Vec3 position) {
                        return std::make_unique<Creeper>(position);
                    });
                    creeperCount += spawned;
                    if (spawned > 0)
                        break;
                }
            }
        }
        // Shield: hold the right mouse button with a shield selected (0.25 s to
        // raise).
        const ItemStack& shieldHeld = inventory.selectedStack();
        const bool shieldReady = shieldHeld.isCraftItem() &&
                                 shieldHeld.craftItem == CraftItem::Shield && !inventoryOpen &&
                                 !craftingOpen && !signEditorOpen &&
                                 glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS;
        shieldRaise = shieldReady ? shieldRaise + deltaTime : 0.0f;
        const bool shieldUp = shieldRaise >= 0.25f;
        // True when an attack coming from `source` hits the raised shield.
        const auto shieldBlocks = [&](Vec3 source) {
            if (!shieldUp)
                return false;
            const Vec3 look = camera.forward();
            const Vec3 feet = player.position();
            const float lookLength = std::sqrt(look.x * look.x + look.z * look.z);
            const float dx = source.x - feet.x;
            const float dz = source.z - feet.z;
            const float distance = std::sqrt(dx * dx + dz * dz);
            if (lookLength < 0.0001f || distance < 0.0001f)
                return true;
            return (look.x * dx + look.z * dz) / (lookLength * distance) > 0.0f;
        };
        // A mob hit on the player (refactor_main_damage.py): a raised shield blocks
        // it; otherwise damage + hurt sound + exhaustion + a push away from the
        // attacker. knockback = 0 -> no push (explosions / mobs that already push
        // the player). Default knockback = 4.0 (horizontal speed); MobHitLift is
        // the small hop, like vanilla.
        constexpr float MobHitLift = 3.0f;
        const auto hurtPlayerFrom = [&](Vec3 source, float amount, float knockback = 4.0f) {
            if (shieldBlocks(source)) {
                soundManager.playGlobalSound(MobSound::ShieldBlock);
            } else if (survival.damage(amount, inventory)) {
                soundManager.playGlobalSound(MobSound::PlayerHurt);
                survival.addExhaustion(0.1f);
                // THORNS: 15 % per level to hurt the attacker standing at `source` (1 to 4).
                const int thorns = inventory.equippedArmor(ArmorSlot::Chestplate)
                                       .extraEnchantments[enchantmentIndex(EnchantmentId::Thorns)];
                if (thorns > 0 && std::rand() % 100 < 15 * thorns) {
                    for (const auto& entity : entityManager.entities()) {
                        const float dx = entity->position.x - source.x;
                        const float dz = entity->position.z - source.z;
                        if (entity->dying || entity->dead || dx * dx + dz * dz > 2.25f ||
                            std::fabs(entity->position.y - source.y) > 3.0f)
                            continue;
                        entity->hurt(static_cast<float>(1 + std::rand() % 4), {0.0f, 2.0f, 0.0f});
                        break;
                    }
                }
                if (knockback > 0.0f) {
                    const Vec3 feet = player.position();
                    const Vec3 away = normalize(Vec3{feet.x - source.x, 0.0f, feet.z - source.z});
                    player.addImpulse(Vec3{away.x * knockback, MobHitLift, away.z * knockback});
                }
            }
        };
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() != MobType::Creeper)
                continue;
            Creeper* creeper = static_cast<Creeper*>(entity.get());
            if (!creeper->takeExplosion())
                continue;
            const Vec3 blastCenter = creeper->explosionCenter();
            const ExplosionResult blast =
                createExplosion(world, droppedItems, breakParticles, entityManager, creeper,
                                blastCenter, player.position(), naturalMobSpawnRandom);
            chainTnt(blast.chainTnt);
            spawnDescribedExplosion(blastCenter, 3.0f); // EXPLOSION_FX
            poofBlastCenter = blastCenter;              // MOB_POOF: no poof for a blown creeper
            poofBlastTimer = 0.8f;
            soundManager.playMobSound(MobSound::CreeperExplode, blastCenter, camera.position,
                                      camera.yaw, 1.6f);
            if (blast.playerDamage > 0.0f) {
                player.addImpulse(blast.playerImpulse);
                hurtPlayerFrom(blastCenter, blast.playerDamage, 0.0f);
            }
        }
        for (std::size_t fuseIndex = 0; fuseIndex < tntFuses.size();) {
            TntFuse& fuse = tntFuses[fuseIndex];
            fuse.remaining -= deltaTime;
            fuse.flashTimer -= deltaTime;
            if (fuse.flashTimer <= 0.0f && fuse.remaining > 0.0f) {
                fuse.flashing = !fuse.flashing;
                world.setBlockAtWorld(fuse.x, fuse.y, fuse.z,
                                      fuse.flashing ? Block::TntFlashing : Block::Tnt);
                fuse.flashTimer += 0.25f;
            }
            fuse.soundTimer -= deltaTime;
            if (fuse.soundTimer <= 0.0f && fuse.remaining > 0.0f) {
                const Vec3 fuseCenter{static_cast<float>(fuse.x) + 0.5f,
                                      static_cast<float>(fuse.y) + 0.5f,
                                      static_cast<float>(fuse.z) + 0.5f};
                soundManager.playMobSound(MobSound::TntPrimed, fuseCenter, camera.position,
                                          camera.yaw);
                fuse.soundTimer += 0.5f;
            }
            if (fuse.remaining > 0.0f) {
                ++fuseIndex;
                continue;
            }
            const Vec3 blastCenter{static_cast<float>(fuse.x) + 0.5f,
                                   static_cast<float>(fuse.y) + 0.5f,
                                   static_cast<float>(fuse.z) + 0.5f};
            tntFuses.erase(tntFuses.begin() + static_cast<std::ptrdiff_t>(fuseIndex));
            const ExplosionResult blast =
                createExplosion(world, droppedItems, breakParticles, entityManager, nullptr,
                                blastCenter, player.position(), naturalMobSpawnRandom, 4.0f);
            chainTnt(blast.chainTnt);
            spawnDescribedExplosion(blastCenter, 4.0f);
            soundManager.playMobSound(MobSound::TntExplode, blastCenter, camera.position,
                                      camera.yaw, 1.6f);
            if (blast.playerDamage > 0.0f) {
                player.addImpulse(blast.playerImpulse);
                hurtPlayerFrom(blastCenter, blast.playerDamage, 0.0f);
            }
        }
        { // RAID: totem, evoker spells and vexes
            const std::size_t held = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& stack = inventory.selectedStack();
            const bool holdsTotem =
                stack.isCraftItem() && stack.craftItem == CraftItem::TotemOfUndying;
            if (survival.totemUsed) {
                survival.totemUsed = false;
                if (holdsTotem)
                    inventory.remove(held, 1);
                survival.setAbsorption(8.0f);
                statusEffects.add(EffectType::Regeneration, 40.0f);
                soundManager.playGlobalSound(MobSound::TotemUse);
            }
            survival.totemReady = holdsTotem;
            bool fangSound = false;
            // EVOKER_ANIM: coloured swirls at both raised hands.
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::Pillager)
                    continue;
                const auto* evoker = static_cast<const Pillager*>(entity.get());
                if (!evoker->isEvoker() || !evoker->isCasting() ||
                    ambientParticles.random01() > deltaTime * 30.0f)
                    continue;
                const float turn = evoker->yaw * 0.01745329252f;
                const bool vex = evoker->isCastingVex();
                for (const float side : {-0.8f, 0.8f}) {
                    const Vec3 hand{evoker->position.x + std::cos(turn) * side,
                                    evoker->position.y + 1.55f,
                                    evoker->position.z - std::sin(turn) * side};
                    for (int n = 0; n < 2; ++n) { // like the potion swirls
                        const auto jitter = [&]() {
                            return (ambientParticles.random01() - 0.5f) * 0.3f;
                        };
                        spawnDescribedParticle(
                            "effect", Vec3{hand.x + jitter(), hand.y + jitter(), hand.z + jitter()},
                            Vec3{jitter() * 0.5f, 0.15f + ambientParticles.random01() * 0.3f,
                                 jitter() * 0.5f},
                            vex ? 0.7f : 0.55f, vex ? 0.7f : 0.3f, vex ? 0.85f : 0.6f,
                            0.22f + ambientParticles.random01() * 0.1f,
                            0.6f + ambientParticles.random01() * 0.6f, -0.05f);
                    }
                }
            }
            for (const IllagerMagic::Hit& hit : illagerMagic.update(deltaTime, world, entityManager,
                                                                    player.position(), fangSound)) {
                hurtPlayerFrom(hit.source, hit.damage);
            }
            if (fangSound) {
                soundManager.playGlobalSound(MobSound::EvokerFangs, 0.6f);
            }
        }
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Pillager && // RAID: the vindicator's axe
                static_cast<Pillager*>(entity.get())->isVindicator() &&
                static_cast<Pillager*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 13.0f);
            }
            if (entity->mobType() == MobType::Ravager && // RAID
                static_cast<Ravager*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 12.0f);
            }
            if (entity->mobType() == MobType::Zombie &&
                static_cast<Zombie*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 3.0f);
                if (static_cast<Zombie*>(entity.get())->isHusk()) // REDSTONE_HUSK_HUNGER
                    statusEffects.add(EffectType::Hunger, 14.0f);
            }
            if (entity->mobType() == MobType::Enderman // REDSTONE_ENDERMAN: hits for 7
                && static_cast<Enderman*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 7.0f);
            }
            if (entity->mobType() == MobType::Phantom // REDSTONE_PHANTOM: bites for 6
                && static_cast<Phantom*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 6.0f);
            }
            if (entity->mobType() == MobType::Creaking // CREAKING: hits for 3
                && static_cast<Creaking*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 3.0f);
            }
            if (entity->mobType() == MobType::Spider &&
                static_cast<Spider*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 2.0f);
            }
            if (entity->mobType() == MobType::CaveSpider && // CAVE_SPIDER: the bite poisons
                static_cast<Spider*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 2.0f);
                statusEffects.add(EffectType::Poison, 7.0f);
            }
            if (entity->mobType() == MobType::IronGolem && // IRON_GOLEM: punch + launch
                static_cast<IronGolem*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position,
                               static_cast<IronGolem*>(entity.get())->rollAttackDamage(), 3.0f);
                player.addImpulse(Vec3{0.0f, 5.0f, 0.0f});
            }
            if ((entity->mobType() == MobType::Silverfish || // SILVERFISH / ENDERMITE bite
                 entity->mobType() == MobType::Endermite) &&
                static_cast<Silverfish*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position,
                               entity->mobType() == MobType::Endermite ? 2.0f : 1.0f);
            }
            if (entity->mobType() == MobType::Bee &&
                static_cast<Bee*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 2.0f);
                statusEffects.add(EffectType::Poison,
                                  10.0f); // BEE_ANGER: the sting poisons
            }
        }
        // WOLF-BITE-BEGIN (apply_wolf_ai.py): an angry wolf that reaches the player
        // bites (4 damage).
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Wolf &&
                static_cast<Wolf*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 4.0f);
            }
        }
        // WOLF-BITE-END
        // SLIME_FROG: a medium or large slime that touches the player hurts (damage
        // = its size).
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Slime &&
                static_cast<Slime*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position,
                               static_cast<Slime*>(entity.get())->contactDamage());
            }
        }
        // PANDA_V2: an angry aggressive panda that reaches the player bites (6 damage).
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Panda &&
                static_cast<Panda*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 6.0f);
            }
        }
        // POLAR_BEAR: an angry adult bear that reaches the player bites (6 damage).
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::PolarBear &&
                static_cast<PolarBear*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 6.0f);
            }
        }
        // GOAT: a goat that rams into the player hurts (2 damage) and pushes them
        // back.
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Goat &&
                static_cast<Goat*>(entity.get())->attackPlayer(player.position())) {
                const Vec3 ram = static_cast<Goat*>(entity.get())->ramDirection();
                player.addImpulse(Vec3{ram.x * 5.0f, 0.0f, ram.z * 5.0f});
                hurtPlayerFrom(entity->position, 2.0f, 0.0f);
            }
        }
        // NAUTILUS: a dashing nautilus that touches the player hurts (3) and pushes
        // them.
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Nautilus &&
                static_cast<Nautilus*>(entity.get())->attackPlayer(player.position())) {
                const Vec3 dash = static_cast<Nautilus*>(entity.get())->attackDirection();
                player.addImpulse(Vec3{dash.x * 4.0f, 0.0f, dash.z * 4.0f});
                hurtPlayerFrom(entity->position, 3.0f, 0.0f);
            }
        }
        // DOLPHIN: a dolphin that was hit rams the player (3 damage) and pushes
        // them back.
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Dolphin &&
                static_cast<Dolphin*>(entity.get())->attackPlayer(player.position())) {
                const Vec3 ram = static_cast<Dolphin*>(entity.get())->attackDirection();
                player.addImpulse(Vec3{ram.x * 4.0f, 0.0f, ram.z * 4.0f});
                hurtPlayerFrom(entity->position, 3.0f, 0.0f);
            }
        }
        // AXOLOTL: axolotls hunt cod, salmon and squid within 10 blocks (2 damage
        // per bite).
        for (const auto& hunter : entityManager.entities()) {
            if (hunter->mobType() != MobType::Axolotl || hunter->dying || hunter->dead)
                continue;
            Axolotl* axolotl = static_cast<Axolotl*>(hunter.get());
            Entity* prey = nullptr;
            float nearest = 10.0f * 10.0f;
            for (const auto& other : entityManager.entities()) {
                if ((other->mobType() != MobType::Fish && other->mobType() != MobType::Squid) ||
                    other->dying || other->dead) {
                    continue;
                }
                const float dx = other->position.x - hunter->position.x;
                const float dy = other->position.y - hunter->position.y;
                const float dz = other->position.z - hunter->position.z;
                const float distanceSquared = dx * dx + dy * dy + dz * dz;
                if (distanceSquared < nearest) {
                    nearest = distanceSquared;
                    prey = other.get();
                }
            }
            if (prey == nullptr)
                continue;
            const Vec3 preyCentre{prey->position.x, prey->position.y + prey->height * 0.5f,
                                  prey->position.z};
            axolotl->setPrey(preyCentre);
            if (axolotl->tryBite(preyCentre)) {
                const float dx = preyCentre.x - hunter->position.x;
                const float dz = preyCentre.z - hunter->position.z;
                const float length = std::max(std::sqrt(dx * dx + dz * dz), 0.001f);
                prey->hurt(2.0f, Vec3{dx / length * 2.0f, 0.0f, dz / length * 2.0f});
            }
        }
        // LLAMA_SPIT: hurt llamas spit at the player; a spit that reaches the
        // player hurts.
        {
            struct SpitLaunch {
                Vec3 origin;
                Vec3 velocity;
            };
            std::vector<SpitLaunch> spitLaunches; // spawned after the loop: it must not
                                                  // change the list while we walk it
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Llama) {
                    Vec3 origin{0.0f, 0.0f, 0.0f};
                    Vec3 velocity{0.0f, 0.0f, 0.0f};
                    if (static_cast<Llama*>(entity.get())->takeSpit(origin, velocity)) {
                        spitLaunches.push_back({origin, velocity});
                    }
                } else if (entity->mobType() == MobType::LlamaSpit &&
                           static_cast<LlamaSpit*>(entity.get())->takeHit()) {
                    if (shieldBlocks(entity->position)) {
                        soundManager.playBreak(Block::Wood);
                    } else if (survival.damage(1.0f, inventory)) {
                        soundManager.playGlobalSound(MobSound::PlayerHurt);
                        survival.addExhaustion(0.1f);
                    }
                }
            }
            for (const SpitLaunch& launch : spitLaunches) {
                entityManager.spawn(std::make_unique<LlamaSpit>(launch.origin, launch.velocity));
            }
        }
        // REDSTONE_WITCH: witches throw splash potions at the player
        {
            Witch::PlayerSlowed = statusEffects.active(EffectType::Slowness);
            Witch::PlayerWeakened = statusEffects.active(EffectType::Weakness);
            Witch::PlayerPoisoned =
                statusEffects.active(EffectType::Poison); // REDSTONE_POISON_POTION
            Witch::PlayerHealth = survival.health();
            struct WitchThrow {
                Vec3 origin;
                Vec3 velocity;
                CraftItem potion;
            };
            std::vector<WitchThrow> witchThrows;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::Witch)
                    continue;
                WitchThrow launch{};
                if (static_cast<Witch*>(entity.get())
                        ->takeThrow(launch.origin, launch.velocity, launch.potion)) {
                    witchThrows.push_back(launch);
                }
            }
            for (const WitchThrow& launch : witchThrows)
                droppedItems.spawnProjectile(launch.potion, launch.origin, launch.velocity);
        }
        // SKELETON: skeletons shoot arrows; an arrow that reaches the player hurts
        // (3).
        {
            struct ArrowLaunch {
                Vec3 origin;
                Vec3 velocity;
                bool slowing{false};               // REDSTONE_STRAY_ARROWS
                bool trident{false};               // REDSTONE_DROWNED_TRIDENT
                MobType shooter{MobType::Unknown}; // PROJECTILE_RULES
                bool snowball{false};              // SNOWMAN
            };
            std::vector<ArrowLaunch> arrowLaunches; // spawned after the loop: it must not
                                                    // change the list while we walk it
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Skeleton) {
                    Vec3 origin{0.0f, 0.0f, 0.0f};
                    Vec3 velocity{0.0f, 0.0f, 0.0f};
                    if (static_cast<Skeleton*>(entity.get())->takeShot(origin, velocity)) {
                        arrowLaunches.push_back({origin, velocity,
                                                 static_cast<Skeleton*>(entity.get())->isStray(),
                                                 false, MobType::Skeleton});
                    }
                } else if (entity->mobType() == MobType::Pillager) { // PILLAGER
                    Vec3 pillagerOrigin{0.0f, 0.0f, 0.0f};
                    Vec3 pillagerVelocity{0.0f, 0.0f, 0.0f};
                    if (static_cast<Pillager*>(entity.get())
                            ->takeShot(pillagerOrigin, pillagerVelocity)) {
                        arrowLaunches.push_back(
                            {pillagerOrigin, pillagerVelocity, false, false, MobType::Pillager});
                    }
                } else if (entity->mobType() == MobType::Snowman) { // SNOWMAN: throws snowballs
                    Vec3 ballOrigin{0.0f, 0.0f, 0.0f};
                    Vec3 ballVelocity{0.0f, 0.0f, 0.0f};
                    if (static_cast<Snowman*>(entity.get())->takeThrow(ballOrigin, ballVelocity)) {
                        arrowLaunches.push_back(
                            {ballOrigin, ballVelocity, false, false, MobType::Snowman, true});
                    }
                } else if (entity->mobType() == MobType::Zombie) { // REDSTONE_DROWNED_TRIDENT
                    Vec3 throwOrigin{0.0f, 0.0f, 0.0f};
                    Vec3 throwVelocity{0.0f, 0.0f, 0.0f};
                    if (static_cast<Zombie*>(entity.get())->takeThrow(throwOrigin, throwVelocity))
                        arrowLaunches.push_back(
                            {throwOrigin, throwVelocity, false, true, MobType::Zombie});
                } else if (entity->mobType() == MobType::Arrow &&
                           static_cast<Arrow*>(entity.get())->takeHit()) {
                    hurtPlayerFrom(entity->position,
                                   static_cast<Arrow*>(entity.get())->isTrident() ? 8.0f : 3.0f,
                                   1.5f);                             // REDSTONE_DROWNED_TRIDENT
                    if (static_cast<Arrow*>(entity.get())->slows()) { // REDSTONE_STRAY_ARROWS
                        statusEffects.add(EffectType::Slowness, 30.0f);
                    }
                }
            }
            for (const ArrowLaunch& launch : arrowLaunches) {
                auto strayArrow = std::make_unique<Arrow>(launch.origin, launch.velocity);
                strayArrow->setSlowing(launch.slowing);
                strayArrow->setTrident(launch.trident); // REDSTONE_DROWNED_TRIDENT
                strayArrow->setShooter(                 // PROJECTILE_RULES
                    launch.shooter, ProjectileRules::arrowDamage(launch.shooter, launch.trident));
                strayArrow->setSnowball(launch.snowball); // SNOWMAN
                entityManager.spawn(std::move(strayArrow));
            }
        }
        // BOW_PICKUP_DURABILITY: walk close to an arrow stuck in a block to pick it
        // up again.
        if (!inventoryOpen && !craftingOpen && !signEditorOpen) {
            for (const auto& stuckEntity : entityManager.entities()) {
                if (stuckEntity->mobType() != MobType::Arrow)
                    continue;
                Arrow* stuckArrow = static_cast<Arrow*>(stuckEntity.get());
                if (!stuckArrow->pickable())
                    continue;
                const float adx = stuckArrow->position.x - camera.position.x;
                const float adz = stuckArrow->position.z - camera.position.z;
                const float ady = stuckArrow->position.y - (camera.position.y - 0.8f);
                bool loyaltyRecall =
                    false; // REDSTONE_TRIDENT_ENCHANTS: a Loyalty trident flies back by itself
                if (stuckArrow->isTrident()) { // REDSTONE_TRIDENT_SOUNDS
                    if (stuckArrow->stuckSeconds == 0.0f)
                        soundManager.playGlobalSound(MobSound::TridentHitGround);
                    stuckArrow->stuckSeconds += deltaTime;
                    if (stuckArrow->loyaltyLevel() > 0)
                        loyaltyRecall =
                            stuckArrow->stuckSeconds >=
                            2.2f - 0.5f * static_cast<float>(stuckArrow->loyaltyLevel());
                }
                if (!loyaltyRecall && adx * adx + adz * adz + ady * ady > 2.0f * 2.0f)
                    continue;
                if ((stuckArrow->isTrident()
                         ? returnTridentToPlayer(inventory, stuckArrow->loyaltyLevel(),
                                                 stuckArrow->impalingLevel())
                         : inventory.add(CraftItem::Arrow, 1) == 0)) {
                    /* REDSTONE_TRIDENT_ENCHANTS */ // REDSTONE_TRIDENT_ITEM
                    stuckArrow->collect();
                    soundManager.playGlobalSound(
                        loyaltyRecall ? MobSound::TridentReturn
                                      : MobSound::ItemPickup); /* REDSTONE_TRIDENT_SOUNDS */
                }
            }
        }
        // PLAYER_BOW: arrows shot by the player hurt the first mob they pass
        // through.
        for (const auto& shooter : entityManager.entities()) {
            if (shooter->mobType() != MobType::Arrow)
                continue;
            Arrow* shot = static_cast<Arrow*>(shooter.get());
            if ((!shot->isPlayerShot() && !shot->isMobShot()) || !shot->inFlight())
                continue; // PROJECTILE_RULES: arrows shot by mobs are checked too
            Entity* struck = nullptr;
            for (const auto& other : entityManager.entities()) {
                Entity* victim = other.get();
                if (victim == shot || victim->dying || victim->dead ||
                    victim->mobType() == MobType::Arrow ||
                    victim->mobType() == MobType::LlamaSpit ||
                    victim->mobType() == MobType::Frogspawn ||
                    (shot->isMobShot() &&
                     !ProjectileRules::canHurt(shot->shooterType(), victim->mobType()))) {
                    continue;
                }
                const float half = victim->width * 0.5f + 0.15f;
                for (int sample = 0; sample <= 4 && struck == nullptr; ++sample) {
                    const float u = static_cast<float>(sample) / 4.0f;
                    const float px = shot->previousPosition.x +
                                     (shot->position.x - shot->previousPosition.x) * u;
                    const float py = shot->previousPosition.y +
                                     (shot->position.y - shot->previousPosition.y) * u;
                    const float pz = shot->previousPosition.z +
                                     (shot->position.z - shot->previousPosition.z) * u;
                    if (px > victim->position.x - half && px < victim->position.x + half &&
                        pz > victim->position.z - half && pz < victim->position.z + half &&
                        py > victim->position.y - 0.15f &&
                        py < victim->position.y + victim->height + 0.15f) {
                        struck = victim;
                    }
                }
                if (struck != nullptr)
                    break;
            }
            if (struck == nullptr)
                continue;
            const float horizontal = std::sqrt(shot->velocity.x * shot->velocity.x +
                                               shot->velocity.z * shot->velocity.z);
            const float pushX = horizontal > 0.01f ? shot->velocity.x / horizontal : 0.0f;
            const float pushZ = horizontal > 0.01f ? shot->velocity.z / horizontal : 0.0f;
            float arrowDamage = shot->damage();
            if (shot->isTrident() &&
                shot->impalingLevel() >
                    0) { // REDSTONE_TRIDENT_ENCHANTS: +2.5 per level on aquatic targets
                const Zombie* struckZombie = dynamic_cast<const Zombie*>(struck);
                const Mob* struckMob = dynamic_cast<const Mob*>(struck);
                if ((struckZombie != nullptr && struckZombie->isDrowned()) ||
                    (struckMob != nullptr && struckMob->isInWater()))
                    arrowDamage += 2.5f * static_cast<float>(shot->impalingLevel());
            }
            if (arrowDamage > 2.0f) {
                spawnDamageIndicators(Vec3{struck->position.x,
                                           struck->position.y + struck->height * 0.5f,
                                           struck->position.z},
                                      static_cast<int>(arrowDamage * 0.5f));
            }
            if (struck->mobType() == MobType::Enderman) { // REDSTONE_ENDERMAN_VANILLA: it dodges
                static_cast<Enderman*>(struck)->dodgeProjectile();
            } else {
                struck->hurt(arrowDamage, {pushX * 3.0f, 2.0f, pushZ * 3.0f}, shot->isPlayerShot());
            }
            if (shot->isTrident() &&
                shot->isPlayerShot()) // REDSTONE_TRIDENT_ITEM: it comes back to the thrower
            {
                soundManager.playGlobalSound(MobSound::TridentHit); /* REDSTONE_TRIDENT_SOUNDS */
                (void)returnTridentToPlayer(inventory, shot->loyaltyLevel(),
                                            shot->impalingLevel()); /* REDSTONE_TRIDENT_ENCHANTS */
            }
            shot->impact();
            if (shot->isPlayerShot()) { // PROJECTILE_RULES: only the player's shots give experience
                lastHitMob = struck;    // kill experience, like a melee hit
                lastHitWasZombie = struck->mobType() == MobType::Pillager || // PILLAGER
                                   struck->mobType() == MobType::Zombie ||
                                   struck->mobType() == MobType::Skeleton ||
                                   struck->mobType() == MobType::Creeper ||
                                   struck->mobType() == MobType::Enderman // REDSTONE_ENDERMAN
                                   || struck->mobType() == MobType::Phantom ||
                                   struck->mobType() == MobType::Witch; // REDSTONE_WITCH
                lastHitTime = glfwGetTime();
            }
        }
        beeSpawnTimer -= deltaTime;
        if (beeSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextBeeSpawnDelay(10.0f, 18.0f);
            beeSpawnTimer = nextBeeSpawnDelay(naturalMobSpawnRandom);
            int beeCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Bee)
                    ++beeCount;
            }
            if (beeCount < 5) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(8.0f, 26.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 12; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int z =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;
                    const BiomeType biome = world.biomeAtWorld(x, z);
                    if (biome != BiomeType::Forest && biome != BiomeType::FlowerForest &&
                        biome != BiomeType::BirchForest)
                        continue;
                    const int surface = world.terrainHeightAt(x, z);
                    bool nearNest = false;
                    for (int dz = -8; dz <= 8 && !nearNest; ++dz) {
                        for (int dx = -8; dx <= 8 && !nearNest; ++dx) {
                            for (int y = surface + 1; y <= surface + 12; ++y) {
                                Block block = Block::Air;
                                if (world.tryGetBlockAtWorld(x + dx, y, z + dz, block) &&
                                    redstone::isBeeNest(block)) { // BEE_NEST_HONEY
                                    nearNest = true;
                                    break;
                                }
                            }
                        }
                    }
                    if (!nearNest)
                        continue;
                    entityManager.spawn(std::make_unique<Bee>(Vec3{static_cast<float>(x) + 0.5f,
                                                                   static_cast<float>(surface + 4),
                                                                   static_cast<float>(z) + 0.5f}));
                    break;
                }
            }
        }
        rabbitSpawnTimer -= deltaTime;
        if (rabbitSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextRabbitSpawnDelay(16.0f, 24.0f);
            rabbitSpawnTimer = nextRabbitSpawnDelay(naturalMobSpawnRandom);
            int rabbitCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Rabbit)
                    ++rabbitCount;
            }
            constexpr int MaximumNaturalRabbits = 6;
            if (rabbitCount < MaximumNaturalRabbits) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(10.0f, 34.0f);
                std::uniform_int_distribution<int> groupOffsetDistribution(-3, 3);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 16; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    const BiomeType biome = world.biomeAtWorld(centerX, centerZ);
                    const auto species = PassiveMobSpawnRules::Species::Rabbit;
                    if (PassiveMobSpawnRules::weight(species, biome) == 0 ||
                        !std::bernoulli_distribution(PassiveMobSpawnRules::probability(
                            species, biome))(naturalMobSpawnRandom)) {
                        continue;
                    }

                    const int surface = world.terrainHeightAt(centerX, centerZ);
                    Block ground = Block::Air;
                    Block lowerSpace = Block::Air;
                    Block upperSpace = Block::Air;
                    if (!world.tryGetBlockAtWorld(centerX, surface, centerZ, ground) ||
                        (ground != Block::Sand && ground != Block::RedSand &&
                         ground != Block::Grass && ground != Block::SnowyGrass &&
                         ground != Block::Podzol && ground != Block::CoarseDirt &&
                         ground != Block::SnowLayer) ||
                        !world.tryGetBlockAtWorld(centerX, surface + 1, centerZ, lowerSpace) ||
                        (lowerSpace != Block::Air && lowerSpace != Block::SnowLayer) ||
                        !world.tryGetBlockAtWorld(centerX, surface + 2, centerZ, upperSpace) ||
                        upperSpace != Block::Air) {
                        continue;
                    }
                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        const float dx = entity->position.x - (static_cast<float>(centerX) + 0.5f);
                        const float dz = entity->position.z - (static_cast<float>(centerZ) + 0.5f);
                        if (dx * dx + dz * dz < 64.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded)
                        continue;

                    const auto groupRange = PassiveMobSpawnRules::groupSize(species, biome);
                    const int groupSize =
                        std::min(std::uniform_int_distribution<int>(
                                     groupRange.minimum, groupRange.maximum)(naturalMobSpawnRandom),
                                 MaximumNaturalRabbits - rabbitCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        for (int memberAttempt = 0; memberAttempt < 4; ++memberAttempt) {
                            const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                            const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                            if (!world.isChunkLoadedAt(x, z))
                                continue;
                            const BiomeType memberBiome = world.biomeAtWorld(x, z);
                            if (PassiveMobSpawnRules::weight(species, memberBiome) == 0) {
                                continue;
                            }
                            const int memberSurface = world.terrainHeightAt(x, z);
                            Block memberGround = Block::Air;
                            Block memberLower = Block::Air;
                            Block memberUpper = Block::Air;
                            if (!world.tryGetBlockAtWorld(x, memberSurface, z, memberGround) ||
                                (memberGround != Block::Sand && memberGround != Block::RedSand &&
                                 memberGround != Block::Grass &&
                                 memberGround != Block::SnowyGrass &&
                                 memberGround != Block::Podzol &&
                                 memberGround != Block::CoarseDirt &&
                                 memberGround != Block::SnowLayer) ||
                                !world.tryGetBlockAtWorld(x, memberSurface + 1, z, memberLower) ||
                                (memberLower != Block::Air && memberLower != Block::SnowLayer) ||
                                !world.tryGetBlockAtWorld(x, memberSurface + 2, z, memberUpper) ||
                                memberUpper != Block::Air) {
                                continue;
                            }
                            const bool baby =
                                std::bernoulli_distribution(0.10)(naturalMobSpawnRandom);
                            const float variantRoll = std::uniform_real_distribution<float>(
                                0.0f, 1.0f)(naturalMobSpawnRandom);
                            entityManager.spawn(std::make_unique<Rabbit>(
                                Vec3{static_cast<float>(x) + 0.5f,
                                     static_cast<float>(memberSurface + 1),
                                     static_cast<float>(z) + 0.5f},
                                baby, RabbitModel::variantForBiome(memberBiome, variantRoll)));
                            ++rabbitCount;
                            ++spawnedGroup;
                            break;
                        }
                    }
                    if (spawnedGroup > 0)
                        break;
                }
            }
        }
        fishSpawnTimer -= deltaTime;
        if (fishSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextFishSpawnDelay(10.0f, 16.0f);
            fishSpawnTimer = nextFishSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalFish = 12;
            int fishCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Fish)
                    ++fishCount;
            }
            if (fishCount < MaximumNaturalFish) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(12.0f, 30.0f);
                std::uniform_int_distribution<int> groupOffsetDistribution(-3, 3);
                std::uniform_int_distribution<int> depthDistribution(2, 9);
                std::uniform_int_distribution<int> riverDepthDistribution(1, 3);
                const Vec3 playerPosition = player.position();

                for (int attempt = 0; attempt < 28 && fishCount < MaximumNaturalFish; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    const BiomeType biome = world.biomeAtWorld(centerX, centerZ);
                    // FISH_WORLD: fish live in every river and ocean biome.
                    const bool fishWater =
                        biome == BiomeType::FrozenRiver || biome == BiomeType::FrozenOcean ||
                        biome == BiomeType::DeepFrozenOcean || biome == BiomeType::River ||
                        biome == BiomeType::Ocean || biome == BiomeType::ColdOcean ||
                        biome == BiomeType::LukewarmOcean || biome == BiomeType::WarmOcean ||
                        biome == BiomeType::DeepOcean || biome == BiomeType::DeepColdOcean ||
                        biome == BiomeType::DeepLukewarmOcean;
                    if (!world.riverAtWorld(centerX, centerZ) && !fishWater)
                        continue;

                    const bool riverCenter = world.riverAtWorld(centerX, centerZ);
                    const FishModel::Variant groupVariant =
                        FishModel::variantForBiome(biome, naturalMobSpawnRandom, riverCenter);
                    int targetGroupSize = 1;
                    if (groupVariant == FishModel::Variant::Cod) {
                        targetGroupSize =
                            std::uniform_int_distribution<int>(3, 6)(naturalMobSpawnRandom);
                    } else if (groupVariant == FishModel::Variant::Salmon) {
                        targetGroupSize =
                            std::uniform_int_distribution<int>(1, 5)(naturalMobSpawnRandom);
                    } else if (groupVariant >= FishModel::Variant::TropicalA1 &&
                               groupVariant <= FishModel::Variant::TropicalB6) {
                        targetGroupSize = 8;
                    }
                    const int groupSize = std::min(targetGroupSize, MaximumNaturalFish - fishCount);
                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        if (entity->mobType() != MobType::Fish)
                            continue;
                        const float dx = entity->position.x - (static_cast<float>(centerX) + 0.5f);
                        const float dz = entity->position.z - (static_cast<float>(centerZ) + 0.5f);
                        if (dx * dx + dz * dz < 16.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded)
                        continue;

                    bool spawnedGroup = false;
                    for (int member = 0; member < groupSize && fishCount < MaximumNaturalFish;
                         ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        const bool river = world.riverAtWorld(x, z);
                        const BiomeType memberBiome = world.biomeAtWorld(x, z);
                        if (!river && memberBiome != BiomeType::FrozenRiver &&
                            memberBiome != BiomeType::FrozenOcean &&
                            memberBiome != BiomeType::DeepFrozenOcean)
                            continue;
                        const int surface = world.terrainHeightAt(x, z);
                        const int y =
                            surface + (river ? riverDepthDistribution(naturalMobSpawnRandom)
                                             : depthDistribution(naturalMobSpawnRandom));
                        if (y + 1 >= Chunk::Height)
                            continue;

                        Block lowerWater = Block::Air;
                        Block upperWater = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, y, z, lowerWater) ||
                            !world.tryGetBlockAtWorld(x, y + 1, z, upperWater) ||
                            !isWaterBlock(lowerWater) || !isWaterBlock(upperWater)) {
                            continue;
                        }

                        entityManager.spawn(std::make_unique<Fish>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.1f,
                                 static_cast<float>(z) + 0.5f},
                            groupVariant));
                        ++fishCount;
                        spawnedGroup = true;
                    }
                    if (spawnedGroup)
                        break;
                }
            }
        }
        // LUSH_EXTRAS: tropical fish in the pools of the lush caves (clay floor, 2
        // or more blocks of water, underground), in a group of up to 8 like
        // Minecraft.
        lushFishSpawnTimer -= deltaTime;
        if (lushFishSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextLushFishDelay(18.0f, 28.0f);
            lushFishSpawnTimer = nextLushFishDelay(naturalMobSpawnRandom);
            const Vec3 lushPlayer = player.position();
            int nearbyFish = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::Fish)
                    continue;
                const float dx = entity->position.x - lushPlayer.x;
                const float dy = entity->position.y - lushPlayer.y;
                const float dz = entity->position.z - lushPlayer.z;
                if (dx * dx + dz * dz < 48.0f * 48.0f && std::abs(dy) < 40.0f)
                    ++nearbyFish;
            }
            // The top water cell of a lush pool in this column: underground, with 2
            // or more blocks of water over a clay floor.
            const auto lushPoolTop = [&](int x, int z, int& topY) {
                if (!world.isChunkLoadedAt(x, z))
                    return false;
                const int surface = world.terrainHeightAt(x, z);
                const int playerY = static_cast<int>(std::floor(lushPlayer.y));
                const int highest = std::min(surface - 4, playerY + 14);
                const int lowest = std::max(2, playerY - 22);
                for (int y = highest; y >= lowest; --y) {
                    Block cell = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, y, z, cell) || !isWaterBlock(cell))
                        continue;
                    int floorY = y; // walk down through the water to the floor
                    Block floorBlock = Block::Air;
                    while (floorY >= lowest - 1 &&
                           world.tryGetBlockAtWorld(x, floorY, z, floorBlock) &&
                           isWaterBlock(floorBlock)) {
                        --floorY;
                    }
                    if (world.tryGetBlockAtWorld(x, floorY, z, floorBlock) &&
                        floorBlock == Block::Clay && y - floorY >= 2) {
                        topY = y;
                        return true;
                    }
                    return false; // water that is not a lush pool
                }
                return false;
            };
            if (nearbyFish < 14) {
                const int groupLimit = std::min(8, 14 - nearbyFish); // LUSH_FIXES: a hard cap
                std::uniform_real_distribution<float> lushAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> lushDistance(6.0f, 28.0f);
                std::uniform_int_distribution<int> lushOffset(-2, 2);
                std::uniform_int_distribution<int> lushVariant(
                    static_cast<int>(FishModel::Variant::TropicalA1),
                    static_cast<int>(FishModel::Variant::TropicalB6));
                for (int attempt = 0; attempt < 40; ++attempt) {
                    const float angle = lushAngle(naturalMobSpawnRandom);
                    const float distance = lushDistance(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(lushPlayer.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(lushPlayer.z + std::sin(angle) * distance));
                    int centerTop = 0;
                    if (!lushPoolTop(centerX, centerZ, centerTop))
                        continue;
                    const auto groupVariant =
                        static_cast<FishModel::Variant>(lushVariant(naturalMobSpawnRandom));
                    int spawned = 0;
                    for (int member = 0; member < 24 && spawned < groupLimit; ++member) {
                        const int x = centerX + lushOffset(naturalMobSpawnRandom);
                        const int z = centerZ + lushOffset(naturalMobSpawnRandom);
                        int top = 0;
                        if (!lushPoolTop(x, z, top))
                            continue;
                        entityManager.spawn(std::make_unique<Fish>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(top - 1) + 0.1f,
                                 static_cast<float>(z) + 0.5f},
                            groupVariant));
                        ++spawned;
                    }
                    if (spawned > 0)
                        break;
                }
            }
        }
        nautilusSpawnTimer -= deltaTime;
        if (nautilusSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextNautilusSpawnDelay(20.0f, 30.0f);
            nautilusSpawnTimer = nextNautilusSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalNautiluses = 6;
            int nautilusCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Nautilus)
                    ++nautilusCount;
            }
            const auto isOceanBiome = [](BiomeType biome) {
                return biome == BiomeType::Ocean || biome == BiomeType::ColdOcean ||
                       biome == BiomeType::LukewarmOcean || biome == BiomeType::WarmOcean ||
                       biome == BiomeType::DeepOcean || biome == BiomeType::DeepColdOcean ||
                       biome == BiomeType::DeepLukewarmOcean || biome == BiomeType::FrozenOcean ||
                       biome == BiomeType::DeepFrozenOcean;
            };
            if (nautilusCount < MaximumNaturalNautiluses) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 36.0f);
                std::uniform_int_distribution<int> groupOffsetDistribution(-3, 3);
                std::uniform_int_distribution<int> groupSizeDistribution(2, 3);
                std::uniform_int_distribution<int> depthDistribution(3, 12);
                const Vec3 playerPosition = player.position();

                for (int attempt = 0; attempt < 28 && nautilusCount < MaximumNaturalNautiluses;
                     ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    if (!isOceanBiome(world.biomeAtWorld(centerX, centerZ)))
                        continue;

                    const int groupSize = std::min(groupSizeDistribution(naturalMobSpawnRandom),
                                                   MaximumNaturalNautiluses - nautilusCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        for (int memberAttempt = 0; memberAttempt < 4; ++memberAttempt) {
                            const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                            const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                            if (!world.isChunkLoadedAt(x, z))
                                continue;
                            if (!isOceanBiome(world.biomeAtWorld(x, z)))
                                continue;
                            const int surface = world.terrainHeightAt(x, z);
                            const int y = surface + depthDistribution(naturalMobSpawnRandom);

                            bool filledWithWater = true;
                            for (int blockY = y; blockY < y + 2; ++blockY) {
                                Block block = Block::Air;
                                if (!world.tryGetBlockAtWorld(x, blockY, z, block) ||
                                    !isWaterBlock(block)) {
                                    filledWithWater = false;
                                    break;
                                }
                            }
                            if (!filledWithWater)
                                continue;

                            const bool baby =
                                std::bernoulli_distribution(0.10)(naturalMobSpawnRandom);
                            entityManager.spawn(std::make_unique<Nautilus>(
                                Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.1f,
                                     static_cast<float>(z) + 0.5f},
                                baby));
                            ++nautilusCount;
                            ++spawnedGroup;
                            break;
                        }
                    }
                    if (spawnedGroup > 0)
                        break;
                }
            }
        }
        squidSpawnTimer -= deltaTime;
        if (squidSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextSquidSpawnDelay(16.0f, 24.0f);
            squidSpawnTimer = nextSquidSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalSquids = 4;
            int squidCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Squid)
                    ++squidCount;
            }
            if (squidCount < MaximumNaturalSquids) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 32.0f);
                std::uniform_int_distribution<int> groupOffsetDistribution(-2, 2);
                std::uniform_int_distribution<int> groupSizeDistribution(2, 4);
                std::uniform_int_distribution<int> depthDistribution(3, 10);
                const Vec3 playerPosition = player.position();

                for (int attempt = 0; attempt < 28 && squidCount < MaximumNaturalSquids;
                     ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    const BiomeType centerBiome = world.biomeAtWorld(centerX, centerZ);
                    if (!world.riverAtWorld(centerX, centerZ) &&
                        centerBiome != BiomeType::FrozenRiver &&
                        centerBiome != BiomeType::FrozenOcean &&
                        centerBiome != BiomeType::DeepFrozenOcean)
                        continue;

                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        if (entity->mobType() != MobType::Squid)
                            continue;
                        const float dx = entity->position.x - (static_cast<float>(centerX) + 0.5f);
                        const float dz = entity->position.z - (static_cast<float>(centerZ) + 0.5f);
                        if (dx * dx + dz * dz < 25.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded)
                        continue;

                    const int groupSize = std::min(groupSizeDistribution(naturalMobSpawnRandom),
                                                   MaximumNaturalSquids - squidCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        for (int memberAttempt = 0; memberAttempt < 4; ++memberAttempt) {
                            const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                            const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                            if (!world.isChunkLoadedAt(x, z))
                                continue;
                            const bool river = world.riverAtWorld(x, z);
                            const BiomeType memberBiome = world.biomeAtWorld(x, z);
                            if (!river && memberBiome != BiomeType::FrozenRiver &&
                                memberBiome != BiomeType::FrozenOcean &&
                                memberBiome != BiomeType::DeepFrozenOcean)
                                continue;
                            const int surface = world.terrainHeightAt(x, z);
                            const int y =
                                surface + (river ? 1 : depthDistribution(naturalMobSpawnRandom));

                            bool filledWithWater = true;
                            for (int blockY = y; blockY < y + 2; ++blockY) {
                                Block block = Block::Air;
                                if (!world.tryGetBlockAtWorld(x, blockY, z, block) ||
                                    !isWaterBlock(block)) {
                                    filledWithWater = false;
                                    break;
                                }
                            }
                            if (!filledWithWater)
                                continue;

                            const bool baby =
                                std::bernoulli_distribution(0.10)(naturalMobSpawnRandom);
                            entityManager.spawn(std::make_unique<Squid>(
                                Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.1f,
                                     static_cast<float>(z) + 0.5f},
                                baby));
                            ++squidCount;
                            ++spawnedGroup;
                            break;
                        }
                    }
                    if (spawnedGroup > 0)
                        break;
                }
            }
        }
        // DOLPHIN: pods of 1-2 dolphins swim in the open (not frozen) oceans.
        dolphinSpawnTimer -= deltaTime;
        if (dolphinSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextDolphinSpawnDelay(20.0f, 32.0f);
            dolphinSpawnTimer = nextDolphinSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalDolphins = 4;
            int dolphinCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Dolphin)
                    ++dolphinCount;
            }
            const auto isDolphinBiome = [](BiomeType biome) {
                return biome == BiomeType::Ocean || biome == BiomeType::DeepOcean ||
                       biome == BiomeType::ColdOcean || biome == BiomeType::DeepColdOcean ||
                       biome == BiomeType::LukewarmOcean || biome == BiomeType::DeepLukewarmOcean ||
                       biome == BiomeType::WarmOcean;
            };
            if (dolphinCount < MaximumNaturalDolphins) {
                std::uniform_real_distribution<float> dolphinAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> dolphinDistance(16.0f, 36.0f);
                std::uniform_int_distribution<int> dolphinOffset(-3, 3);
                std::uniform_int_distribution<int> dolphinGroupSize(1, 2);
                std::uniform_int_distribution<int> dolphinDepth(3, 9);
                const Vec3 dolphinPlayer = player.position();
                for (int attempt = 0; attempt < 28 && dolphinCount < MaximumNaturalDolphins;
                     ++attempt) {
                    const float angle = dolphinAngle(naturalMobSpawnRandom);
                    const float distance = dolphinDistance(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(dolphinPlayer.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(dolphinPlayer.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    if (!isDolphinBiome(world.biomeAtWorld(centerX, centerZ)))
                        continue;

                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        if (entity->mobType() != MobType::Dolphin)
                            continue;
                        const float cx = entity->position.x - (static_cast<float>(centerX) + 0.5f);
                        const float cz = entity->position.z - (static_cast<float>(centerZ) + 0.5f);
                        if (cx * cx + cz * cz < 36.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded)
                        continue;

                    const int groupSize = std::min(dolphinGroupSize(naturalMobSpawnRandom),
                                                   MaximumNaturalDolphins - dolphinCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        for (int memberAttempt = 0; memberAttempt < 4; ++memberAttempt) {
                            const int x = centerX + dolphinOffset(naturalMobSpawnRandom);
                            const int z = centerZ + dolphinOffset(naturalMobSpawnRandom);
                            if (!world.isChunkLoadedAt(x, z))
                                continue;
                            if (!isDolphinBiome(world.biomeAtWorld(x, z)))
                                continue;
                            const int surface = world.terrainHeightAt(x, z);
                            const int y = surface + dolphinDepth(naturalMobSpawnRandom);
                            bool filledWithWater = true;
                            for (int blockY = y; blockY < y + 2; ++blockY) {
                                Block block = Block::Air;
                                if (!world.tryGetBlockAtWorld(x, blockY, z, block) ||
                                    !isWaterBlock(block)) {
                                    filledWithWater = false;
                                    break;
                                }
                            }
                            if (!filledWithWater)
                                continue;
                            const bool baby =
                                std::bernoulli_distribution(0.10)(naturalMobSpawnRandom);
                            entityManager.spawn(std::make_unique<Dolphin>(
                                Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.1f,
                                     static_cast<float>(z) + 0.5f},
                                baby));
                            ++dolphinCount;
                            ++spawnedGroup;
                            break;
                        }
                    }
                    if (spawnedGroup > 0)
                        break;
                }
            }
        }
        // TURTLE: groups of 2-5 turtles on sand beaches (sand with the sea close
        // by).
        turtleSpawnTimer -= deltaTime;
        if (turtleSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextTurtleSpawnDelay(18.0f, 30.0f);
            turtleSpawnTimer = nextTurtleSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalTurtles = 10;
            int turtleCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Turtle)
                    ++turtleCount;
            }
            // Dry sand with two free blocks above it.
            const auto isBeachSand = [&world](int x, int z, int& surface) {
                surface = world.terrainHeightAt(x, z);
                Block ground = Block::Air;
                Block lower = Block::Air;
                Block upper = Block::Air;
                return world.tryGetBlockAtWorld(x, surface, z, ground) &&
                       (ground == Block::Sand || ground == Block::RedSand) &&
                       world.tryGetBlockAtWorld(x, surface + 1, z, lower) && lower == Block::Air &&
                       world.tryGetBlockAtWorld(x, surface + 2, z, upper) && upper == Block::Air;
            };
            const auto seaNearby = [&world](int x, int z, int surface) {
                for (int dz = -8; dz <= 8; dz += 2) {
                    for (int dx = -8; dx <= 8; dx += 2) {
                        for (int y = surface - 2; y <= surface; ++y) {
                            Block block = Block::Air;
                            if (world.tryGetBlockAtWorld(x + dx, y, z + dz, block) &&
                                isWaterBlock(block)) {
                                return true;
                            }
                        }
                    }
                }
                return false;
            };
            if (turtleCount < MaximumNaturalTurtles) {
                std::uniform_real_distribution<float> turtleAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> turtleDistance(14.0f, 36.0f);
                std::uniform_int_distribution<int> turtleOffset(-3, 3);
                std::uniform_int_distribution<int> turtleGroupSize(2, 5);
                const Vec3 turtlePlayer = player.position();
                for (int attempt = 0; attempt < 30 && turtleCount < MaximumNaturalTurtles;
                     ++attempt) {
                    const float angle = turtleAngle(naturalMobSpawnRandom);
                    const float distance = turtleDistance(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(turtlePlayer.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(turtlePlayer.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    int centerSurface = 0;
                    if (!isBeachSand(centerX, centerZ, centerSurface) ||
                        !seaNearby(centerX, centerZ, centerSurface)) {
                        continue;
                    }
                    const int groupSize = std::min(turtleGroupSize(naturalMobSpawnRandom),
                                                   MaximumNaturalTurtles - turtleCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + turtleOffset(naturalMobSpawnRandom);
                        const int z = centerZ + turtleOffset(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        int surface = 0;
                        if (!isBeachSand(x, z, surface))
                            continue;
                        bool crowded = false;
                        for (const auto& entity : entityManager.entities()) {
                            const float cx = entity->position.x - (static_cast<float>(x) + 0.5f);
                            const float cz = entity->position.z - (static_cast<float>(z) + 0.5f);
                            if (cx * cx + cz * cz < 2.25f) {
                                crowded = true;
                                break;
                            }
                        }
                        if (crowded)
                            continue;
                        const bool baby = std::bernoulli_distribution(0.05)(naturalMobSpawnRandom);
                        entityManager.spawn(std::make_unique<Turtle>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f},
                            baby));
                        ++turtleCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0)
                        break;
                }
            }
        }
        // GLOW_SQUID: 1-3 glow squids in water pockets deep underground.
        glowSquidSpawnTimer -= deltaTime;
        if (glowSquidSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextGlowSquidSpawnDelay(20.0f, 32.0f);
            glowSquidSpawnTimer = nextGlowSquidSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalGlowSquids = 8;
            int glowSquidCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Squid &&
                    static_cast<Squid*>(entity.get())->isGlowing()) {
                    ++glowSquidCount;
                }
            }
            if (glowSquidCount < MaximumNaturalGlowSquids) {
                std::uniform_real_distribution<float> glowAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> glowDistance(12.0f, 40.0f);
                std::uniform_int_distribution<int> glowOffset(-3, 3);
                std::uniform_int_distribution<int> glowGroupSize(1, 3);
                const Vec3 glowPlayer = player.position();
                // Water 3 blocks deep, at least 6 blocks under the terrain surface (no
                // sky).
                const auto findDeepWater = [&](int x, int z, int& waterY) {
                    if (!world.isChunkLoadedAt(x, z))
                        return false;
                    const int surface = world.terrainHeightAt(x, z);
                    for (int y = surface - 6; y >= surface - 50; --y) {
                        Block w0 = Block::Air;
                        Block w1 = Block::Air;
                        Block w2 = Block::Air;
                        if (world.tryGetBlockAtWorld(x, y, z, w0) &&
                            world.tryGetBlockAtWorld(x, y + 1, z, w1) &&
                            world.tryGetBlockAtWorld(x, y + 2, z, w2) && isWaterBlock(w0) &&
                            isWaterBlock(w1) && isWaterBlock(w2)) {
                            waterY = y;
                            return true;
                        }
                    }
                    return false;
                };
                for (int attempt = 0; attempt < 60 && glowSquidCount < MaximumNaturalGlowSquids;
                     ++attempt) {
                    const float angle = glowAngle(naturalMobSpawnRandom);
                    const float distance = glowDistance(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(glowPlayer.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(glowPlayer.z + std::sin(angle) * distance));
                    int centerY = 0;
                    if (!findDeepWater(centerX, centerZ, centerY))
                        continue;

                    const int groupSize = std::min(glowGroupSize(naturalMobSpawnRandom),
                                                   MaximumNaturalGlowSquids - glowSquidCount);
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + glowOffset(naturalMobSpawnRandom);
                        const int z = centerZ + glowOffset(naturalMobSpawnRandom);
                        int y = 0;
                        if (!findDeepWater(x, z, y))
                            continue;
                        entityManager.spawn(std::make_unique<Squid>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.2f,
                                 static_cast<float>(z) + 0.5f},
                            false, true));
                        ++glowSquidCount;
                    }
                    break;
                }
            }
        }
        // BAT_KEY: G puts a bat in front of the player (for testing).
        {
            static bool batKeyWasDown = false;
            const bool batKeyDown = glfwGetKey(window, GLFW_KEY_G) == GLFW_PRESS;
            if (batKeyDown && !batKeyWasDown && !inventoryOpen && !craftingOpen &&
                !signEditorOpen && sleepTimer < 0.0f) {
                const Vec3 look = camera.forward();
                const Vec3 feet = player.position();
                entityManager.spawn(std::make_unique<Bat>(
                    Vec3{feet.x + look.x * 2.5f, feet.y + 1.2f, feet.z + look.z * 2.5f}));
            }
            batKeyWasDown = batKeyDown;
        }
        // ARMOR_STAND_KEY: V gives an armor stand (for testing).
        {
            static bool standKeyWasDown = false;
            const bool standKeyDown = glfwGetKey(window, GLFW_KEY_V) == GLFW_PRESS;
            if (standKeyDown && !standKeyWasDown && !inventoryOpen && !craftingOpen &&
                !signEditorOpen)
            {
                (void)inventory.add(CraftItem::ArmorStand, 1);
                (void)inventory.add(CraftItem::ItemFrame, 1); // ITEM_FRAME
            }
            standKeyWasDown = standKeyDown;
        }
        // WANDERING_TRADER: at most one, Java Edition odds every 20 minutes; R calls one (for testing).
        {
            static float traderTimer = 1200.0f;
            static int traderChance = 25; // percent: 25, 50, 75 while he does not come
            static bool traderKeyWasDown = false;
            const bool traderKeyDown = glfwGetKey(window, GLFW_KEY_R) == GLFW_PRESS;
            const bool requested = traderKeyDown && !traderKeyWasDown && !inventoryOpen &&
                                   !craftingOpen && !signEditorOpen;
            traderKeyWasDown = traderKeyDown;
            traderTimer -= deltaTime;
            bool due = false;
            if (traderTimer <= 0.0f) {
                traderTimer = 1200.0f;
                const int chance = traderChance;
                traderChance = std::min(75, traderChance + 25);
                if (static_cast<int>(naturalMobSpawnRandom() % 100U) < chance &&
                    naturalMobSpawnRandom() % 10U == 0U) {
                    due = true;
                    traderChance = 25;
                }
            }
            if (requested || due) {
                bool present = false;
                for (const auto& entity : entityManager.entities())
                    present = present || entity->mobType() == MobType::WanderingTrader;
                const Vec3 around = player.position();
                for (int attempt = 0; attempt < 30 && (requested || !present); ++attempt) {
                    const float angle = static_cast<float>(naturalMobSpawnRandom() % 628U) / 100.0f;
                    const float distance =
                        requested ? 3.0f
                                  : 10.0f + static_cast<float>(naturalMobSpawnRandom() % 15U);
                    const int x = static_cast<int>(std::floor(around.x + std::cos(angle) * distance));
                    const int z = static_cast<int>(std::floor(around.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;
                    const int y = world.terrainHeightAt(x, z) + 1;
                    Block low = Block::Stone;
                    Block high = Block::Stone;
                    if (!world.tryGetBlockAtWorld(x, y, z, low) ||
                        !world.tryGetBlockAtWorld(x, y + 1, z, high) || low != Block::Air ||
                        high != Block::Air)
                        continue;
                    const Vec3 spot{static_cast<float>(x) + 0.5f, static_cast<float>(y),
                                    static_cast<float>(z) + 0.5f};
                    auto newTrader = std::make_unique<WanderingTrader>(spot);
                    const Entity* holder = newTrader.get();
                    entityManager.spawn(std::move(newTrader));
                    for (int llama = 0; llama < 2; ++llama) { // LEADS: his two llamas
                        auto follower = std::make_unique<Llama>(
                            spot, false, LlamaModel::Variant::Creamy);
                        follower->leashed = true;
                        follower->leashHolder = holder;
                        follower->leashEnd = spot;
                        entityManager.spawn(std::move(follower));
                    }
                    soundManager.playGlobalSound(MobSound::TraderAppeared);
                    break;
                }
            }
        }
        // BAT: small groups in caves, at least 8 blocks under the terrain surface.
        batSpawnTimer -= deltaTime;
        if (batSpawnTimer <= 0.0f) {
            batSpawnTimer = 12.0f;
            constexpr int MaximumNaturalBats = 8;
            int batCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Bat)
                    ++batCount;
            }
            std::uniform_real_distribution<float> batAngle(0.0f, 6.28318530718f);
            std::uniform_real_distribution<float> batDistance(10.0f, 40.0f);
            const Vec3 batPlayer = player.position();
            for (int attempt = 0; attempt < 40 && batCount < MaximumNaturalBats; ++attempt) {
                const float angle = batAngle(naturalMobSpawnRandom);
                const float distance = batDistance(naturalMobSpawnRandom);
                const int x = static_cast<int>(std::floor(batPlayer.x + std::cos(angle) * distance));
                const int z = static_cast<int>(std::floor(batPlayer.z + std::sin(angle) * distance));
                if (!world.isChunkLoadedAt(x, z))
                    continue;
                const int surface = world.terrainHeightAt(x, z);
                const int y = surface - 8 - static_cast<int>(naturalMobSpawnRandom() % 48U);
                Block low = Block::Air;
                Block high = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, low) ||
                    !world.tryGetBlockAtWorld(x, y + 1, z, high) || low != Block::Air ||
                    high != Block::Air)
                    continue;
                const int group = 1 + static_cast<int>(naturalMobSpawnRandom() % 3U);
                for (int member = 0; member < group && batCount < MaximumNaturalBats; ++member) {
                    entityManager.spawn(std::make_unique<Bat>(
                        Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y),
                             static_cast<float>(z) + 0.5f}));
                    ++batCount;
                }
                break;
            }
        }
        // AXOLOTL: 1-3 axolotls in water over clay (like the pools of the lush
        // caves).
        axolotlSpawnTimer -= deltaTime;
        if (axolotlSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextAxolotlSpawnDelay(22.0f, 34.0f);
            axolotlSpawnTimer = nextAxolotlSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalAxolotls = 12; // LUSH_FINISH: room for groups of 4-6
            int axolotlCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Axolotl)
                    ++axolotlCount;
            }
            if (axolotlCount < MaximumNaturalAxolotls) {
                std::uniform_real_distribution<float> axolotlAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> axolotlDistance(14.0f, 36.0f);
                std::uniform_int_distribution<int> axolotlOffset(-3, 3);
                std::uniform_int_distribution<int> axolotlGroupSize(
                    4, 6); // LUSH_FINISH: like Minecraft
                std::uniform_real_distribution<float> axolotlVariantRoll(0.0f, 1.0f);
                const Vec3 axolotlPlayer = player.position();
                // The first clay block with at least 2 blocks of water above it in this
                // column.
                const auto findClayPool = [&](int x, int z, int& poolY) {
                    if (!world.isChunkLoadedAt(x, z))
                        return false;
                    const int surface = world.terrainHeightAt(x, z);
                    // LUSH_AXOLOTLS: look around the surface AND around the player's
                    // height, so the pools of the lush caves (deep underground, 1 block
                    // of water) are found too.
                    const int playerY = static_cast<int>(std::floor(axolotlPlayer.y));
                    const int top = std::max(surface + 3, playerY + 16);
                    const int bottom = std::max(1, std::min(surface - 3, playerY - 24));
                    for (int y = top; y >= bottom; --y) {
                        Block ground = Block::Air;
                        Block water1 = Block::Air;
                        Block water2 = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, y, z, ground) || ground != Block::Clay ||
                            !world.tryGetBlockAtWorld(x, y + 1, z, water1) ||
                            !isWaterBlock(water1)) {
                            continue;
                        }
                        // Near the surface a pool needs 2 blocks of water (as before);
                        // underground (a lush cave pool) 1 is enough.
                        const bool nearSurface = y >= surface - 3;
                        if (nearSurface && !(world.tryGetBlockAtWorld(x, y + 2, z, water2) &&
                                             isWaterBlock(water2))) {
                            continue;
                        }
                        poolY = y + 1;
                        return true;
                    }
                    return false;
                };
                for (int attempt = 0; attempt < 40 && axolotlCount < MaximumNaturalAxolotls;
                     ++attempt) {
                    const float angle = axolotlAngle(naturalMobSpawnRandom);
                    const float distance = axolotlDistance(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(axolotlPlayer.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(axolotlPlayer.z + std::sin(angle) * distance));
                    int centerY = 0;
                    if (!findClayPool(centerX, centerZ, centerY))
                        continue;

                    const int groupSize = std::min(axolotlGroupSize(naturalMobSpawnRandom),
                                                   MaximumNaturalAxolotls - axolotlCount);
                    int spawnedInGroup =
                        0; // LUSH_FINISH: retry, so a small pool still gets its group
                    for (int member = 0; member < groupSize * 4; ++member) {
                        const int x = centerX + axolotlOffset(naturalMobSpawnRandom);
                        const int z = centerZ + axolotlOffset(naturalMobSpawnRandom);
                        int y = 0;
                        if (!findClayPool(x, z, y))
                            continue;
                        // Vanilla: lucy, wild, gold and cyan are equally common, blue is 1
                        // in 1200.
                        const float pick = axolotlVariantRoll(naturalMobSpawnRandom);
                        const AxolotlModel::Variant variant =
                            pick < 0.0008f ? AxolotlModel::Variant::Blue
                            : pick < 0.25f ? AxolotlModel::Variant::Lucy
                            : pick < 0.50f ? AxolotlModel::Variant::Wild
                            : pick < 0.75f ? AxolotlModel::Variant::Gold
                                           : AxolotlModel::Variant::Cyan;
                        entityManager.spawn(std::make_unique<Axolotl>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.05f,
                                 static_cast<float>(z) + 0.5f},
                            variant, std::bernoulli_distribution(0.05)(naturalMobSpawnRandom)));
                        ++axolotlCount;
                        if (++spawnedInGroup >= groupSize)
                            break;
                    }
                    break;
                }
            }
        }
        { // COMPASS: the needle points to the world spawn
            const Vec3 compassLook = camera.forward();
            compassUpdate(player.position().x, player.position().z, compassLook.x, compassLook.z,
                          8.0f, 20.0f);
        }
        { // MAPS: the held map is redrawn from the chunks around the player
            const ItemStack& updatedMap = inventory.selectedStack();
            if (updatedMap.isCraftItem() && updatedMap.craftItem == CraftItem::FilledMap &&
                updatedMap.durability > 0) {
                MapSystem::update(world, updatedMap.durability, player.position().x,
                                  player.position().z, deltaTime);
            }
        }
        { // REDSTONE_PISTON_SOUND
            for (const redstone::PistonEvent& pistonEvent : world.takeRedstonePistons()) {
                const float dx =
                    static_cast<float>(pistonEvent.position.x) + 0.5f - player.position().x;
                const float dy =
                    static_cast<float>(pistonEvent.position.y) + 0.5f - player.position().y;
                const float dz =
                    static_cast<float>(pistonEvent.position.z) + 0.5f - player.position().z;
                const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                if (distance < 32.0f)
                    soundManager.playPiston(pistonEvent.extend, 1.0f - distance / 32.0f);
                if (pistonEvent.extend && pistonEvent.pushed > 0) { // REDSTONE_PISTON_PUSH
                    static constexpr int pushX[6] = {0, 0, 0, 0, -1, 1};
                    static constexpr int pushY[6] = {-1, 1, 0, 0, 0, 0};
                    static constexpr int pushZ[6] = {0, 0, -1, 1, 0, 0};
                    const int f = pistonEvent.facing % 6;
                    const int last = pistonEvent.pushed;
                    const float cellX0 = static_cast<float>(pistonEvent.position.x + pushX[f]);
                    const float cellY0 = static_cast<float>(pistonEvent.position.y + pushY[f]);
                    const float cellZ0 = static_cast<float>(pistonEvent.position.z + pushZ[f]);
                    const float cellX1 =
                        static_cast<float>(pistonEvent.position.x + pushX[f] * last);
                    const float cellY1 =
                        static_cast<float>(pistonEvent.position.y + pushY[f] * last);
                    const float cellZ1 =
                        static_cast<float>(pistonEvent.position.z + pushZ[f] * last);
                    const float boxMinX = std::min(cellX0, cellX1);
                    const float boxMinY = std::min(cellY0, cellY1);
                    const float boxMinZ = std::min(cellZ0, cellZ1);
                    const float boxMaxX = std::max(cellX0, cellX1) + 1.0f;
                    const float boxMaxY =
                        std::max(cellY0, cellY1) + 1.0f + (pushY[f] > 0 ? 0.15f : 0.0f);
                    const float boxMaxZ = std::max(cellZ0, cellZ1) + 1.0f;
                    const auto inside = [&](Vec3 feet, float height) {
                        return feet.x > boxMinX - 0.3f && feet.x < boxMaxX + 0.3f &&
                               feet.z > boxMinZ - 0.3f && feet.z < boxMaxZ + 0.3f &&
                               feet.y < boxMaxY && feet.y + height > boxMinY;
                    };
                    const Vec3 push{static_cast<float>(pushX[f]) * 7.0f, pushY[f] > 0 ? 8.0f : 0.0f,
                                    static_cast<float>(pushZ[f]) * 7.0f};
                    if (inside(player.position(), 1.8f))
                        player.addImpulse(push);
                    for (const auto& mob : entityManager.entities()) {
                        if (mob->dying || mob->dead || !inside(mob->position, mob->height))
                            continue;
                        mob->velocity.x += push.x;
                        mob->velocity.z += push.z;
                        if (push.y > 0.0f)
                            mob->velocity.y = std::max(mob->velocity.y, push.y);
                    }
                    droppedItems.pushInBox(
                        {boxMinX - 0.3f, boxMinY, boxMinZ - 0.3f},
                        {boxMaxX + 0.3f, boxMaxY, boxMaxZ + 0.3f},
                        {push.x * 0.8f, push.y > 0.0f ? 6.0f : 1.5f, push.z * 0.8f});
                }
                if (pistonEvent.extend &&
                    pistonEvent.destroyed != Block::Air) { // REDSTONE_PISTON_DROPS
                    Block plantItem = Block::Air;
                    switch (pistonEvent.destroyed) {
                    case Block::Dandelion:
                    case Block::Poppy:
                    case Block::AzureBluet:
                    case Block::OxeyeDaisy:
                    case Block::Cornflower:
                    case Block::RedTulip:
                    case Block::OrangeTulip:
                    case Block::WhiteTulip:
                    case Block::PinkTulip:
                    case Block::Allium:
                    case Block::LilyOfTheValley:
                    case Block::Bush:
                    case Block::BlueOrchid:
                    case Block::CactusFlower:
                    case Block::FireflyBush:
                    case Block::SugarCane:
                    case Block::Wildflowers:
                    case Block::RedMushroom:
                    case Block::BrownMushroom:
                        plantItem = pistonEvent.destroyed;
                        break;
                    case Block::Lilac:
                    case Block::LilacTop:
                        plantItem = Block::Lilac;
                        break;
                    case Block::Peony:
                    case Block::PeonyTop:
                        plantItem = Block::Peony;
                        break;
                    case Block::RoseBush:
                    case Block::RoseBushTop:
                        plantItem = Block::RoseBush;
                        break;
                    case Block::Sunflower:
                    case Block::SunflowerTop:
                        plantItem = Block::Sunflower;
                        break;
                    case Block::SweetBerryBush0:
                    case Block::SweetBerryBush1:
                    case Block::SweetBerryBush2:
                    case Block::SweetBerryBush3:
                        plantItem = Block::SweetBerryBush0;
                        break;
                    default:
                        break;
                    }
                    if (plantItem != Block::Air) {
                        droppedItems.spawn(
                            plantItem, Vec3{static_cast<float>(pistonEvent.destroyedAt.x) + 0.5f,
                                            static_cast<float>(pistonEvent.destroyedAt.y) + 0.4f,
                                            static_cast<float>(pistonEvent.destroyedAt.z) + 0.5f});
                    }
                }
            }
        }
        { // REDSTONE_DISPENSER_FIRE: dispensers / droppers that just got a signal
            // throw one item out
            for (const redstone::DispenseEvent& shot : world.takeRedstoneDispenses()) {
                ChestState* box = chests.find(shot.position.x, shot.position.y, shot.position.z);
                if (box == nullptr)
                    continue;
                if (shot.crafter) { // CRAFTER: craft what the nine slots show and put
                                    // it in front
                    std::array<ItemStack, 9> craftGrid{};
                    for (std::size_t s = 0; s < 9; ++s) {
                        if ((box->crafterDisabledSlots & (std::uint16_t{1} << s)) == 0)
                            craftGrid[s] = box->slots[s];
                    }
                    ItemStack crafted = craftingGridResult(craftGrid, 3);
                    if (crafted.empty())
                        continue;
                    for (std::size_t s = 0; s < 9; ++s) { // one of each filled slot is used up
                        if ((box->crafterDisabledSlots & (std::uint16_t{1} << s)) != 0 ||
                            box->slots[s].empty())
                            continue;
                        if (--box->slots[s].count <= 0)
                            box->slots[s] = ItemStack{};
                    }
                    int mouthX = 0, mouthY = 0, mouthZ = 0;
                    redstone::observerDirection(shot.facing, mouthX, mouthY, mouthZ);
                    const int frontX = shot.position.x + mouthX;
                    const int frontY = shot.position.y + mouthY;
                    const int frontZ = shot.position.z + mouthZ;
                    Block frontBlock = Block::Air;
                    std::size_t frontSlots = 0;
                    if (world.tryGetBlockAtWorld(frontX, frontY, frontZ, frontBlock)) {
                        if (redstone::isHopper(frontBlock))
                            frontSlots = HopperSlotCount;
                        else if (redstone::isDispenser(frontBlock))
                            frontSlots = DispenserSlotCount;
                        else if (redstone::isChestLike(frontBlock) || isBarrelBlock(frontBlock))
                            frontSlots = ChestSlotCount;
                    }
                    int remaining = crafted.count;
                    if (frontSlots > 0) {
                        ChestState& frontBox = chests.open(frontX, frontY, frontZ);
                        ItemStack one = crafted;
                        one.count = 1;
                        while (remaining > 0 && chestInsertOne(frontBox, frontSlots, one))
                            --remaining;
                    }
                    if (remaining > 0) { // no container (or it is full): the rest falls
                                         // out of the mouth
                        crafted.count = remaining;
                        const Vec3 mouth{static_cast<float>(shot.position.x) + 0.5f +
                                             static_cast<float>(mouthX) * 0.7f,
                                         static_cast<float>(shot.position.y) + 0.5f +
                                             static_cast<float>(mouthY) * 0.7f -
                                             (mouthY == 0 ? 0.15f : 0.0f),
                                         static_cast<float>(shot.position.z) + 0.5f +
                                             static_cast<float>(mouthZ) * 0.7f};
                        const Vec3 push{static_cast<float>(mouthX) * 1.6f,
                                        static_cast<float>(mouthY) * 1.6f +
                                            (mouthY == 0 ? 1.0f : 0.0f),
                                        static_cast<float>(mouthZ) * 1.6f};
                        droppedItems.spawnStack(crafted, mouth, push, false, 0.0f, 0.4f);
                    }
                    continue;
                }
                int filled[DispenserSlotCount];
                int filledCount = 0;
                for (std::size_t s = 0; s < DispenserSlotCount; ++s) {
                    if (!box->slots[s].empty() && box->slots[s].count > 0)
                        filled[filledCount++] = static_cast<int>(s);
                }
                if (filledCount == 0)
                    continue;
                static unsigned dispenseSeed = 2463534242u;
                const auto nextRandom = [&]() {
                    dispenseSeed = dispenseSeed * 1664525u + 1013904223u;
                    return static_cast<float>((dispenseSeed >> 8) & 0xFFFF) / 65535.0f;
                };
                ItemStack& source = box->slots[static_cast<std::size_t>(
                    filled[static_cast<int>(nextRandom() * static_cast<float>(filledCount)) %
                           filledCount])];
                int dirX = 0, dirY = 0, dirZ = 0;
                redstone::observerDirection(shot.facing, dirX, dirY, dirZ);
                const Vec3 origin{
                    static_cast<float>(shot.position.x) + 0.5f + static_cast<float>(dirX) * 0.7f,
                    static_cast<float>(shot.position.y) + 0.5f + static_cast<float>(dirY) * 0.7f -
                        (dirY == 0 ? 0.15f : 0.0f),
                    static_cast<float>(shot.position.z) + 0.5f + static_cast<float>(dirZ) * 0.7f};
                const float speed = shot.dropper ? 1.6f : 4.0f;
                const float spread = shot.dropper ? 0.15f : 0.5f;
                const Vec3 velocity{static_cast<float>(dirX) * speed +
                                        (nextRandom() - 0.5f) * spread * (dirX == 0 ? 1.0f : 0.3f),
                                    static_cast<float>(dirY) * speed + (dirY == 0 ? 1.2f : 0.0f) +
                                        (nextRandom() - 0.5f) * spread * 0.5f,
                                    static_cast<float>(dirZ) * speed +
                                        (nextRandom() - 0.5f) * spread * (dirZ == 0 ? 1.0f : 0.3f)};
                if (!shot.dropper && source.isCraftItem() &&
                    source.craftItem == CraftItem::Arrow) { // REDSTONE_DISPENSER_ARROWS
                    const float arrowSpeed = 20.0f;
                    const Vec3 arrowOrigin{static_cast<float>(shot.position.x) + 0.5f +
                                               static_cast<float>(dirX) * 0.7f,
                                           static_cast<float>(shot.position.y) + 0.5f +
                                               static_cast<float>(dirY) * 0.7f,
                                           static_cast<float>(shot.position.z) + 0.5f +
                                               static_cast<float>(dirZ) * 0.7f};
                    const Vec3 arrowVelocity{
                        static_cast<float>(dirX) * arrowSpeed + (nextRandom() - 0.5f) * 1.2f,
                        static_cast<float>(dirY) * arrowSpeed + (nextRandom() - 0.5f) * 1.2f,
                        static_cast<float>(dirZ) * arrowSpeed + (nextRandom() - 0.5f) * 1.2f};
                    entityManager.spawn(
                        std::make_unique<Arrow>(arrowOrigin, arrowVelocity, true, 6.0f));
                    if (--source.count <= 0)
                        source = ItemStack{};
                    const float hearX = arrowOrigin.x - player.position().x;
                    const float hearY = arrowOrigin.y - player.position().y;
                    const float hearZ = arrowOrigin.z - player.position().z;
                    if (hearX * hearX + hearY * hearY + hearZ * hearZ < 24.0f * 24.0f)
                        soundManager.playGlobalSound(MobSound::BowShoot);
                    continue;
                }
                if (!shot.dropper && source.isCraftItem()) { // REDSTONE_DISPENSER_ITEMS
                    const BlockPosition front{shot.position.x + dirX, shot.position.y + dirY,
                                              shot.position.z + dirZ};
                    Block frontBlock = Block::Air;
                    const bool frontKnown =
                        world.tryGetBlockAtWorld(front.x, front.y, front.z, frontBlock);
                    bool handled = false;
                    bool liquidSound = false;
                    if (frontKnown && source.count == 1 &&
                        (source.craftItem == CraftItem::WaterBucket ||
                         source.craftItem == CraftItem::LavaBucket)) {
                        const bool water = source.craftItem == CraftItem::WaterBucket;
                        const bool freeCell =
                            frontBlock == Block::Air ||
                            (water ? (isAnyWater(frontBlock) && frontBlock != Block::Water)
                                   : (isAnyLava(frontBlock) && frontBlock != Block::Lava));
                        if (freeCell && world.setBlockAtWorld(front.x, front.y, front.z,
                                                              water ? Block::Water : Block::Lava)) {
                            source = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::Bucket};
                            handled = true;
                            liquidSound = true;
                        }
                    } else if (frontKnown && source.count == 1 &&
                               source.craftItem == CraftItem::Bucket &&
                               (frontBlock == Block::Water || frontBlock == Block::Lava)) {
                        const bool water = frontBlock == Block::Water;
                        if (world.setBlockAtWorld(front.x, front.y, front.z, Block::Air)) {
                            source =
                                ItemStack{Block::Air, 1, ToolType::None, 0,
                                          water ? CraftItem::WaterBucket : CraftItem::LavaBucket};
                            handled = true;
                            liquidSound = true;
                        }
                    } else if (frontKnown && source.craftItem == CraftItem::BoneMeal &&
                               applyBoneMeal(world, front.x, front.y,
                                             front.z)) { // REDSTONE_BONE_MEAL
                        if (--source.count <= 0)
                            source = ItemStack{};
                        handled = true;
                    } else if (source.craftItem == CraftItem::Snowball) {
                        droppedItems.spawnSnowballProjectile(
                            Vec3{static_cast<float>(shot.position.x) + 0.5f +
                                     static_cast<float>(dirX) * 0.7f,
                                 static_cast<float>(shot.position.y) + 0.5f +
                                     static_cast<float>(dirY) * 0.7f,
                                 static_cast<float>(shot.position.z) + 0.5f +
                                     static_cast<float>(dirZ) * 0.7f},
                            Vec3{static_cast<float>(dirX) * 14.0f + (nextRandom() - 0.5f) * 1.0f,
                                 static_cast<float>(dirY) * 14.0f + (dirY == 0 ? 1.0f : 0.0f) +
                                     (nextRandom() - 0.5f) * 1.0f,
                                 static_cast<float>(dirZ) * 14.0f + (nextRandom() - 0.5f) * 1.0f});
                        if (--source.count <= 0)
                            source = ItemStack{};
                        soundManager.playBreak(Block::Snow);
                        handled = true;
                    }
                    if (liquidSound) {
                        const float hearX =
                            static_cast<float>(front.x) + 0.5f - player.position().x;
                        const float hearY =
                            static_cast<float>(front.y) + 0.5f - player.position().y;
                        const float hearZ =
                            static_cast<float>(front.z) + 0.5f - player.position().z;
                        if (hearX * hearX + hearY * hearY + hearZ * hearZ < 24.0f * 24.0f)
                            soundManager.playGlobalSound(MobSound::WaterBucketEmpty);
                    }
                    if (handled)
                        continue;
                }
                if (shot.dropper) { // REDSTONE_DROPPER_CONTAINERS: a container in front
                                    // takes the item
                    const BlockPosition front{shot.position.x + dirX, shot.position.y + dirY,
                                              shot.position.z + dirZ};
                    Block frontBlock = Block::Air;
                    std::size_t slotLimit = 0;
                    if (world.tryGetBlockAtWorld(front.x, front.y, front.z, frontBlock)) {
                        if (redstone::isChestLike(frontBlock) || isBarrelBlock(frontBlock))
                            slotLimit = ChestSlotCount; // TRAPPED_CHEST
                        else if (redstone::isHopper(frontBlock))
                            slotLimit = HopperSlotCount;
                        else if (redstone::isDispenser(frontBlock))
                            slotLimit = DispenserSlotCount;
                    }
                    if (slotLimit > 0) {
                        ChestState& target = chests.open(front.x, front.y, front.z);
                        ItemStack piece = source;
                        piece.count = 1;
                        bool inserted = false;
                        if (!piece.isTool() && !piece.isArmor()) {
                            for (std::size_t s = 0; s < slotLimit && !inserted; ++s) {
                                ItemStack& slot = target.slots[s];
                                if (!slot.empty() && slot.type == piece.type &&
                                    slot.craftItem == piece.craftItem && slot.tool == piece.tool &&
                                    slot.armor == piece.armor &&
                                    slot.durability == piece.durability &&
                                    slot.unbreakingLevel == piece.unbreakingLevel &&
                                    slot.mending == piece.mending &&
                                    slot.efficiencyLevel == piece.efficiencyLevel &&
                                    slot.count < itemStackLimit(slot)) {
                                    ++slot.count;
                                    inserted = true;
                                }
                            }
                        }
                        for (std::size_t s = 0; s < slotLimit && !inserted; ++s) {
                            if (target.slots[s].empty()) {
                                target.slots[s] = piece;
                                inserted = true;
                            }
                        }
                        if (inserted && --source.count <= 0)
                            source = ItemStack{};
                        continue; // full container: nothing is dropped
                    }
                }
                ItemStack one = source;
                one.count = 1;
                const bool thrown =
                    (one.isCraftItem() && one.craftItem != CraftItem::FilledMap)
                        ? droppedItems.spawnCraftStack(one.craftItem, 1, origin, velocity, false,
                                                       0.0f, 0.6f)
                        : droppedItems.spawnStack(one, origin, velocity, false, 0.0f, 0.6f);
                if (thrown) {
                    if (--source.count <= 0)
                        source = ItemStack{};
                }
            }
        }
        { // REDSTONE_NOTE_DAYLIGHT: note blocks that just got a signal
            for (const redstone::NoteEvent& noteEvent : world.takeRedstoneNotes()) {
                Block below = Block::Air;
                world.tryGetBlockAtWorld(noteEvent.position.x, noteEvent.position.y - 1,
                                         noteEvent.position.z, below);
                const float dx =
                    static_cast<float>(noteEvent.position.x) + 0.5f - player.position().x;
                const float dy =
                    static_cast<float>(noteEvent.position.y) + 0.5f - player.position().y;
                const float dz =
                    static_cast<float>(noteEvent.position.z) + 0.5f - player.position().z;
                const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                if (distance < 32.0f)
                    soundManager.playNote(noteInstrumentFor(below), noteEvent.note,
                                          1.0f - distance / 32.0f);
            }
        }
        camelSpawnTimer -= deltaTime;
        if (camelSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextCamelSpawnDelay(16.0f, 24.0f);
            camelSpawnTimer = nextCamelSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalCamels = 4;
            int camelCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Camel)
                    ++camelCount;
            }
            if (camelCount < MaximumNaturalCamels) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(12.0f, 32.0f);
                std::uniform_int_distribution<int> groupOffsetDistribution(-3, 3);
                const Vec3 playerPosition = player.position();

                for (int attempt = 0; attempt < 32 && camelCount < MaximumNaturalCamels;
                     ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    const BiomeType centerBiome = world.biomeAtWorld(centerX, centerZ);
                    const auto species = PassiveMobSpawnRules::Species::Camel;
                    if (PassiveMobSpawnRules::weight(species, centerBiome) == 0 ||
                        !std::bernoulli_distribution(PassiveMobSpawnRules::probability(
                            species, centerBiome))(naturalMobSpawnRandom))
                        continue;
                    const auto groupRange = PassiveMobSpawnRules::groupSize(species, centerBiome);
                    const int groupSize =
                        std::min(std::uniform_int_distribution<int>(
                                     groupRange.minimum, groupRange.maximum)(naturalMobSpawnRandom),
                                 MaximumNaturalCamels - camelCount);

                    for (int member = 0; member < groupSize && camelCount < MaximumNaturalCamels;
                         ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (PassiveMobSpawnRules::weight(species, world.biomeAtWorld(x, z)) == 0) {
                            continue;
                        }
                        const int surface = world.terrainHeightAt(x, z);
                        Block ground = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, surface, z, ground) ||
                            ground != Block::Sand) {
                            continue;
                        }

                        bool clearAbove = true;
                        for (int y = surface + 1; y <= surface + 3; ++y) {
                            Block block = Block::Air;
                            if (!world.tryGetBlockAtWorld(x, y, z, block) || block != Block::Air) {
                                clearAbove = false;
                                break;
                            }
                        }
                        if (!clearAbove)
                            continue;

                        bool crowded = false;
                        for (const auto& entity : entityManager.entities()) {
                            const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                            const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                            if (dx * dx + dz * dz < 36.0f) {
                                crowded = true;
                                break;
                            }
                        }
                        if (crowded)
                            continue;

                        const bool baby = std::bernoulli_distribution(0.10)(naturalMobSpawnRandom);
                        entityManager.spawn(std::make_unique<Camel>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f},
                            baby));
                        ++camelCount;
                    }
                    if (camelCount > 0)
                        break;
                }
            }
        }
        armadilloSpawnTimer -= deltaTime;
        if (armadilloSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextArmadilloSpawnDelay(16.0f, 24.0f);
            armadilloSpawnTimer = nextArmadilloSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalArmadillos = 5;
            int armadilloCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Armadillo)
                    ++armadilloCount;
            }
            const auto armadilloGround = [](Block block) {
                return block == Block::Grass || block == Block::Dirt || block == Block::DirtPath ||
                       block == Block::CoarseDirt || block == Block::RedSand ||
                       isTerracottaBlock(block);
            };
            if (armadilloCount < MaximumNaturalArmadillos) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(12.0f, 34.0f);
                std::uniform_int_distribution<int> groupOffsetDistribution(-3, 3);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    const BiomeType centerBiome = world.biomeAtWorld(centerX, centerZ);
                    const auto species = PassiveMobSpawnRules::Species::Armadillo;
                    if (PassiveMobSpawnRules::weight(species, centerBiome) == 0 ||
                        !std::bernoulli_distribution(PassiveMobSpawnRules::probability(
                            species, centerBiome))(naturalMobSpawnRandom))
                        continue;
                    const auto groupRange = PassiveMobSpawnRules::groupSize(species, centerBiome);
                    const int groupSize =
                        std::min(std::uniform_int_distribution<int>(
                                     groupRange.minimum, groupRange.maximum)(naturalMobSpawnRandom),
                                 MaximumNaturalArmadillos - armadilloCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        const BiomeType biome = world.biomeAtWorld(x, z);
                        if (PassiveMobSpawnRules::weight(species, biome) == 0) {
                            continue;
                        }
                        const int surface = world.terrainHeightAt(x, z);
                        Block ground = Block::Air;
                        Block lower = Block::Air;
                        Block upper = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, surface, z, ground) ||
                            !armadilloGround(ground) ||
                            !world.tryGetBlockAtWorld(x, surface + 1, z, lower) ||
                            lower != Block::Air ||
                            !world.tryGetBlockAtWorld(x, surface + 2, z, upper) ||
                            upper != Block::Air) {
                            continue;
                        }
                        bool crowded = false;
                        for (const auto& entity : entityManager.entities()) {
                            const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                            const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                            if (dx * dx + dz * dz < 25.0f) {
                                crowded = true;
                                break;
                            }
                        }
                        if (crowded)
                            continue;
                        const bool baby = std::bernoulli_distribution(0.10)(naturalMobSpawnRandom);
                        entityManager.spawn(std::make_unique<Armadillo>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f},
                            baby));
                        ++armadilloCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0)
                        break;
                }
            }
        }
        horseSpawnTimer -= deltaTime;
        if (horseSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextHorseSpawnDelay(16.0f, 24.0f);
            horseSpawnTimer = nextHorseSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalHorses = 8;
            int horseCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Horse)
                    ++horseCount;
            }
            const auto horseGround = [](Block block) {
                return block == Block::Grass || block == Block::Dirt || block == Block::DirtPath ||
                       block == Block::CoarseDirt;
            };
            if (horseCount < MaximumNaturalHorses) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 38.0f);
                std::uniform_int_distribution<int> groupOffsetDistribution(-4, 4);
                std::uniform_int_distribution<int> variantDistribution(
                    0, static_cast<int>(HorseModel::Variant::Count) - 1);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    const BiomeType centerBiome = world.biomeAtWorld(centerX, centerZ);
                    const auto species = PassiveMobSpawnRules::Species::Horse;
                    if (PassiveMobSpawnRules::weight(species, centerBiome) == 0 ||
                        !std::bernoulli_distribution(PassiveMobSpawnRules::probability(
                            species, centerBiome))(naturalMobSpawnRandom))
                        continue;
                    const auto groupRange = PassiveMobSpawnRules::groupSize(species, centerBiome);
                    const int groupSize =
                        std::min(std::uniform_int_distribution<int>(
                                     groupRange.minimum, groupRange.maximum)(naturalMobSpawnRandom),
                                 MaximumNaturalHorses - horseCount);
                    const HorseModel::Variant herdVariant = static_cast<HorseModel::Variant>(
                        variantDistribution(naturalMobSpawnRandom));
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        const BiomeType biome = world.biomeAtWorld(x, z);
                        if (PassiveMobSpawnRules::weight(species, biome) == 0) {
                            continue;
                        }
                        const int surface = world.terrainHeightAt(x, z);
                        Block ground = Block::Air;
                        Block lower = Block::Air;
                        Block upper = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, surface, z, ground) ||
                            !horseGround(ground) ||
                            !world.tryGetBlockAtWorld(x, surface + 1, z, lower) ||
                            lower != Block::Air ||
                            !world.tryGetBlockAtWorld(x, surface + 2, z, upper) ||
                            upper != Block::Air) {
                            continue;
                        }
                        bool crowded = false;
                        for (const auto& entity : entityManager.entities()) {
                            const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                            const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                            if (dx * dx + dz * dz < 4.0f) {
                                crowded = true;
                                break;
                            }
                        }
                        if (crowded)
                            continue;
                        const bool baby = std::bernoulli_distribution(0.12)(naturalMobSpawnRandom);
                        entityManager.spawn(std::make_unique<Horse>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f},
                            baby, herdVariant));
                        ++horseCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0)
                        break;
                }
            }
        }
        donkeySpawnTimer -= deltaTime;
        if (donkeySpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextDonkeySpawnDelay(16.0f, 24.0f);
            donkeySpawnTimer = nextDonkeySpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalDonkeys = 4;
            int donkeyCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Donkey)
                    ++donkeyCount;
            }
            const auto donkeyGround = [](Block block) {
                return block == Block::Grass || block == Block::Dirt || block == Block::DirtPath ||
                       block == Block::CoarseDirt;
            };
            if (donkeyCount < MaximumNaturalDonkeys) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 38.0f);
                std::uniform_int_distribution<int> groupOffsetDistribution(-4, 4);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    const BiomeType centerBiome = world.biomeAtWorld(centerX, centerZ);
                    const auto species = PassiveMobSpawnRules::Species::Donkey;
                    if (PassiveMobSpawnRules::weight(species, centerBiome) == 0 ||
                        !std::bernoulli_distribution(PassiveMobSpawnRules::probability(
                            species, centerBiome))(naturalMobSpawnRandom))
                        continue;
                    const auto groupRange = PassiveMobSpawnRules::groupSize(species, centerBiome);
                    const int groupSize =
                        std::min(std::uniform_int_distribution<int>(
                                     groupRange.minimum, groupRange.maximum)(naturalMobSpawnRandom),
                                 MaximumNaturalDonkeys - donkeyCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        const BiomeType biome = world.biomeAtWorld(x, z);
                        if (PassiveMobSpawnRules::weight(species, biome) == 0) {
                            continue;
                        }
                        const int surface = world.terrainHeightAt(x, z);
                        Block ground = Block::Air;
                        Block lower = Block::Air;
                        Block upper = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, surface, z, ground) ||
                            !donkeyGround(ground) ||
                            !world.tryGetBlockAtWorld(x, surface + 1, z, lower) ||
                            lower != Block::Air ||
                            !world.tryGetBlockAtWorld(x, surface + 2, z, upper) ||
                            upper != Block::Air) {
                            continue;
                        }
                        bool crowded = false;
                        for (const auto& entity : entityManager.entities()) {
                            const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                            const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                            if (dx * dx + dz * dz < 4.0f) {
                                crowded = true;
                                break;
                            }
                        }
                        if (crowded)
                            continue;
                        const bool baby = std::bernoulli_distribution(0.12)(naturalMobSpawnRandom);
                        entityManager.spawn(std::make_unique<Donkey>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f},
                            baby));
                        ++donkeyCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0)
                        break;
                }
            }
        }
        llamaSpawnTimer -= deltaTime;
        if (llamaSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextLlamaSpawnDelay(16.0f, 24.0f);
            llamaSpawnTimer = nextLlamaSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalLlamas = 6;
            int llamaCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Llama)
                    ++llamaCount;
            }
            const auto llamaGround = [](Block block) {
                return block == Block::Grass || block == Block::Dirt || block == Block::DirtPath ||
                       block == Block::CoarseDirt;
            };
            if (llamaCount < MaximumNaturalLlamas) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 38.0f);
                std::uniform_int_distribution<int> groupOffsetDistribution(-4, 4);
                std::uniform_int_distribution<int> variantDistribution(
                    0, static_cast<int>(LlamaModel::Variant::Count) - 1);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    const BiomeType centerBiome = world.biomeAtWorld(centerX, centerZ);
                    const auto species = PassiveMobSpawnRules::Species::Llama;
                    if (PassiveMobSpawnRules::weight(species, centerBiome) == 0 ||
                        !std::bernoulli_distribution(PassiveMobSpawnRules::probability(
                            species, centerBiome))(naturalMobSpawnRandom))
                        continue;
                    const auto groupRange = PassiveMobSpawnRules::groupSize(species, centerBiome);
                    const int groupSize =
                        std::min(std::uniform_int_distribution<int>(
                                     groupRange.minimum, groupRange.maximum)(naturalMobSpawnRandom),
                                 MaximumNaturalLlamas - llamaCount);
                    // One colour per herd.
                    const LlamaModel::Variant herdVariant = static_cast<LlamaModel::Variant>(
                        variantDistribution(naturalMobSpawnRandom));
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        if (PassiveMobSpawnRules::weight(species, world.biomeAtWorld(x, z)) == 0)
                            continue;
                        const int surface = world.terrainHeightAt(x, z);
                        Block ground = Block::Air;
                        Block lower = Block::Air;
                        Block upper = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, surface, z, ground) ||
                            !llamaGround(ground) ||
                            !world.tryGetBlockAtWorld(x, surface + 1, z, lower) ||
                            lower != Block::Air ||
                            !world.tryGetBlockAtWorld(x, surface + 2, z, upper) ||
                            upper != Block::Air) {
                            continue;
                        }
                        bool crowded = false;
                        for (const auto& entity : entityManager.entities()) {
                            const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                            const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                            if (dx * dx + dz * dz < 4.0f) {
                                crowded = true;
                                break;
                            }
                        }
                        if (crowded)
                            continue;
                        const bool baby = std::bernoulli_distribution(0.12)(naturalMobSpawnRandom);
                        entityManager.spawn(std::make_unique<Llama>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f},
                            baby, herdVariant));
                        ++llamaCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0)
                        break;
                }
            }
        }
        foxSpawnTimer -= deltaTime;
        if (foxSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextFoxSpawnDelay(30.0f, 45.0f);
            foxSpawnTimer = nextFoxSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalFoxes = 4;
            int foxCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Fox)
                    ++foxCount;
            }
            const auto isFoxBiome = [](BiomeType biome) {
                return biome == BiomeType::Taiga || biome == BiomeType::OldGrowthTaiga ||
                       biome == BiomeType::SnowyTaiga;
            };
            if (foxCount < MaximumNaturalFoxes) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 36.0f);
                std::uniform_int_distribution<int> groupSizeDistribution(2, 4);
                std::uniform_int_distribution<int> groupOffsetDistribution(-4, 4);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    if (!isFoxBiome(world.biomeAtWorld(centerX, centerZ)))
                        continue;
                    const int groupSize = std::min(groupSizeDistribution(naturalMobSpawnRandom),
                                                   MaximumNaturalFoxes - foxCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        const BiomeType memberBiome = world.biomeAtWorld(x, z);
                        if (!isFoxBiome(memberBiome))
                            continue;
                        const int surface = world.terrainHeightAt(x, z);
                        Block ground = Block::Air;
                        Block lower = Block::Air;
                        Block upper = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, surface, z, ground) ||
                            (ground != Block::Grass && ground != Block::SnowyGrass &&
                             ground != Block::Podzol) ||
                            !world.tryGetBlockAtWorld(x, surface + 1, z, lower) ||
                            (lower != Block::Air && lower != Block::SnowLayer) ||
                            !world.tryGetBlockAtWorld(x, surface + 2, z, upper) ||
                            upper != Block::Air) {
                            continue;
                        }
                        bool crowded = false;
                        for (const auto& entity : entityManager.entities()) {
                            const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                            const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                            if (dx * dx + dz * dz < 4.0f) {
                                crowded = true;
                                break;
                            }
                        }
                        if (crowded)
                            continue;
                        const bool baby = std::bernoulli_distribution(0.1)(naturalMobSpawnRandom);
                        entityManager.spawn(std::make_unique<Fox>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f},
                            baby, FoxModel::variantForBiome(memberBiome)));
                        ++foxCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0)
                        break;
                }
            }
        }
        // SLIME_FROG: swamps have frogs (any time) and slimes (at night).
        slimeSpawnTimer -= deltaTime;
        frogSpawnTimer -= deltaTime;
        if (slimeSpawnTimer <= 0.0f || frogSpawnTimer <= 0.0f) {
            const bool slimeTurn = slimeSpawnTimer <= 0.0f;
            if (slimeTurn) {
                std::uniform_real_distribution<float> nextDelay(25.0f, 40.0f);
                slimeSpawnTimer = nextDelay(naturalMobSpawnRandom);
            } else {
                std::uniform_real_distribution<float> nextDelay(20.0f, 35.0f);
                frogSpawnTimer = nextDelay(naturalMobSpawnRandom);
            }
            int slimeCount = 0;
            int frogCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Slime)
                    ++slimeCount;
                if (entity->mobType() == MobType::Frog)
                    ++frogCount;
            }
            if (slimeTurn ? (slimeCount < 6 && dayNight.isNight()) : frogCount < 6) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(20.0f, 40.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int z =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z) ||
                        world.biomeAtWorld(x, z) != BiomeType::Swamp) {
                        continue;
                    }
                    const int surface = world.terrainHeightAt(x, z);
                    Block ground = Block::Air;
                    Block lower = Block::Air;
                    Block upper = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground) ||
                        (ground != Block::Grass && ground != Block::Dirt &&
                         ground != Block::CoarseDirt && ground != Block::MudBlock) ||
                        !world.tryGetBlockAtWorld(x, surface + 1, z, lower) ||
                        lower != Block::Air ||
                        !world.tryGetBlockAtWorld(x, surface + 2, z, upper) ||
                        upper != Block::Air) {
                        continue;
                    }
                    const Vec3 spot{static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                    static_cast<float>(z) + 0.5f};
                    if (slimeTurn) {
                        entityManager.spawn(std::make_unique<Slime>(
                            spot, 1 << static_cast<int>(naturalMobSpawnRandom() % 3U)));
                    } else {
                        entityManager.spawn(
                            std::make_unique<Frog>(spot, FrogModel::Variant::Temperate));
                    }
                    break;
                }
            }
        }
        // TADPOLE: frogspawn now and then floats on swamp water.
        frogspawnSpawnTimer -= deltaTime;
        if (frogspawnSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextDelay(30.0f, 60.0f);
            frogspawnSpawnTimer = nextDelay(naturalMobSpawnRandom);
            int spawnCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Frogspawn)
                    ++spawnCount;
            }
            if (spawnCount < 4) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(20.0f, 40.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int z =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z) ||
                        world.biomeAtWorld(x, z) != BiomeType::Swamp) {
                        continue;
                    }
                    const int seabed = world.terrainHeightAt(x, z);
                    Block water = Block::Air;
                    Block above = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, seabed + 1, z, water) ||
                        !isWaterBlock(water)) {
                        continue;
                    }
                    int surface = seabed + 1; // top water cell of the column
                    while (surface < seabed + 12 &&
                           world.tryGetBlockAtWorld(x, surface + 1, z, above) &&
                           isWaterBlock(above)) {
                        ++surface;
                    }
                    if (!world.tryGetBlockAtWorld(x, surface + 1, z, above) ||
                        above != Block::Air) {
                        continue;
                    }
                    entityManager.spawn(std::make_unique<Frogspawn>(
                        Vec3{static_cast<float>(x) + 0.5f,
                             static_cast<float>(surface) + 14.0f / 16.0f,
                             static_cast<float>(z) + 0.5f},
                        FrogModel::Variant::Temperate));
                    break;
                }
            }
        }
        // POLAR_BEAR: bears (sometimes with a cub) wander the snowy biomes.
        // PANDA_V1: follow bamboo, drop bamboo, spawn in jungles.
        {
            const ItemStack& pandaHeld = inventory.selectedStack();
            const bool holdsBamboo =
                !pandaHeld.isCraftItem() && pandaHeld.count > 0 && pandaHeld.type == Block::Bamboo;
            int pandaCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::Panda)
                    continue;
                ++pandaCount;
                Panda* panda = static_cast<Panda*>(entity.get());
                panda->setPlayerHoldsBamboo(holdsBamboo);
                const int bamboo = panda->takeBambooDrop();
                if (bamboo > 0) {
                    ItemStack drop;
                    drop.type = Block::Bamboo;
                    drop.count = bamboo;
                    droppedItems.spawnStack(
                        drop, {panda->position.x, panda->position.y + 0.45f, panda->position.z},
                        {0.0f, 2.0f, 0.0f}, false, 0.0f, 0.6f);
                }
            }
            pandaSpawnTimer -= deltaTime;
            if (pandaSpawnTimer <= 0.0f) {
                pandaSpawnTimer = 20.0f;
                std::uniform_real_distribution<float> angleRange(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceRange(16.0f, 40.0f);
                for (int attempt = 0; attempt < 24 && pandaCount < 4; ++attempt) {
                    const float angle = angleRange(naturalMobSpawnRandom);
                    const float distance = distanceRange(naturalMobSpawnRandom);
                    const int x = static_cast<int>(
                        std::floor(player.position().x + std::cos(angle) * distance));
                    const int z = static_cast<int>(
                        std::floor(player.position().z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;
                    const BiomeType biome = world.biomeAtWorld(x, z);
                    if (biome != BiomeType::BambooJungle && biome != BiomeType::Jungle)
                        continue;
                    const int surface = world.terrainHeightAt(x, z);
                    Block lower = Block::Air;
                    Block upper = Block::Air;
                    if (!world.isSolidAtBlock(x, surface, z) ||
                        !world.tryGetBlockAtWorld(x, surface + 1, z, lower) ||
                        lower != Block::Air ||
                        !world.tryGetBlockAtWorld(x, surface + 2, z, upper) || upper != Block::Air)
                        continue;
                    entityManager.spawn(
                        std::make_unique<Panda>(Vec3{x + 0.5f, surface + 1.0f, z + 0.5f},
                                                pandaCount % 3 == 2, Panda::randomVariant()));
                    ++pandaCount;
                    break;
                }
            }
        }
        // OCELOT_V1: fish in hand (trusting ocelots follow it) and natural spawns in jungles.
        {
            const ItemStack& ocelotHeld =
                inventory.slot(Inventory::MainSlotCount + inventory.selectedHotbar());
            Ocelot::playerHoldsFish = ocelotHeld.count > 0 && ocelotHeld.isCraftItem() &&
                                      (ocelotHeld.craftItem == CraftItem::RawCod ||
                                       ocelotHeld.craftItem == CraftItem::RawSalmon);
            int ocelotCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Ocelot)
                    ++ocelotCount;
            }
            ocelotSpawnTimer -= deltaTime;
            if (ocelotSpawnTimer <= 0.0f) {
                ocelotSpawnTimer = 25.0f;
                std::uniform_real_distribution<float> angleRange(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceRange(16.0f, 40.0f);
                for (int attempt = 0; attempt < 24 && ocelotCount < 3; ++attempt) {
                    const float angle = angleRange(naturalMobSpawnRandom);
                    const float distance = distanceRange(naturalMobSpawnRandom);
                    const int x = static_cast<int>(
                        std::floor(player.position().x + std::cos(angle) * distance));
                    const int z = static_cast<int>(
                        std::floor(player.position().z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;
                    const BiomeType biome = world.biomeAtWorld(x, z);
                    if (biome != BiomeType::BambooJungle && biome != BiomeType::Jungle)
                        continue;
                    const int surface = world.terrainHeightAt(x, z);
                    Block lower = Block::Air;
                    Block upper = Block::Air;
                    if (!world.isSolidAtBlock(x, surface, z) ||
                        !world.tryGetBlockAtWorld(x, surface + 1, z, lower) ||
                        lower != Block::Air ||
                        !world.tryGetBlockAtWorld(x, surface + 2, z, upper) || upper != Block::Air)
                        continue;
                    entityManager.spawn(std::make_unique<Ocelot>(
                        Vec3{x + 0.5f, surface + 1.0f, z + 0.5f}, ocelotCount == 1));
                    ++ocelotCount;
                    break;
                }
            }
        }
        // PARROT_V1: natural spawns in jungles (at most 4).
        {
            int parrotCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Parrot)
                    ++parrotCount;
            }
            parrotSpawnTimer -= deltaTime;
            if (parrotSpawnTimer <= 0.0f) {
                parrotSpawnTimer = 20.0f;
                std::uniform_real_distribution<float> angleRange(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceRange(16.0f, 40.0f);
                for (int attempt = 0; attempt < 24 && parrotCount < 4; ++attempt) {
                    const float angle = angleRange(naturalMobSpawnRandom);
                    const float distance = distanceRange(naturalMobSpawnRandom);
                    const int x = static_cast<int>(
                        std::floor(player.position().x + std::cos(angle) * distance));
                    const int z = static_cast<int>(
                        std::floor(player.position().z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;
                    const BiomeType biome = world.biomeAtWorld(x, z);
                    if (biome != BiomeType::BambooJungle && biome != BiomeType::Jungle)
                        continue;
                    const int surface = world.terrainHeightAt(x, z);
                    Block lower = Block::Air;
                    if (!world.isSolidAtBlock(x, surface, z) ||
                        !world.tryGetBlockAtWorld(x, surface + 1, z, lower) || lower != Block::Air)
                        continue;
                    entityManager.spawn(std::make_unique<Parrot>(
                        Vec3{x + 0.5f, surface + 1.0f, z + 0.5f}, Parrot::randomVariant()));
                    ++parrotCount;
                    break;
                }
            }
        }
        polarBearSpawnTimer -= deltaTime;
        if (polarBearSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextPolarBearSpawnDelay(30.0f, 45.0f);
            polarBearSpawnTimer = nextPolarBearSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalPolarBears = 5;
            int polarBearCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::PolarBear)
                    ++polarBearCount;
            }
            // Feet height of a free snowy spot at (x, z), or a negative number.
            const auto polarBearSpot = [&](int x, int z) -> float {
                if (!world.isChunkLoadedAt(x, z))
                    return -1.0f;
                const BiomeType biome = world.biomeAtWorld(x, z);
                if (biome != BiomeType::SnowyPlains && biome != BiomeType::IceSpikes) {
                    return -1.0f;
                }
                const int surface = world.terrainHeightAt(x, z);
                Block ground = Block::Air;
                Block lower = Block::Air;
                Block upper = Block::Air;
                if (!world.tryGetBlockAtWorld(x, surface, z, ground) ||
                    (ground != Block::Snow && ground != Block::SnowyGrass &&
                     ground != Block::SnowLayer) ||
                    !world.tryGetBlockAtWorld(x, surface + 1, z, lower) ||
                    (lower != Block::Air && lower != Block::SnowLayer) ||
                    !world.tryGetBlockAtWorld(x, surface + 2, z, upper) || upper != Block::Air) {
                    return -1.0f;
                }
                for (const auto& entity : entityManager.entities()) {
                    const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                    const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                    if (dx * dx + dz * dz < 4.0f)
                        return -1.0f;
                }
                return static_cast<float>(surface + 1) + (lower == Block::SnowLayer ? 0.2f : 0.0f);
            };
            if (polarBearCount < MaximumNaturalPolarBears) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(20.0f, 40.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int z =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    const float feetY = polarBearSpot(x, z);
                    if (feetY < 0.0f)
                        continue;
                    entityManager.spawn(std::make_unique<PolarBear>(
                        Vec3{static_cast<float>(x) + 0.5f, feetY, static_cast<float>(z) + 0.5f},
                        false));
                    ++polarBearCount;
                    if (polarBearCount < MaximumNaturalPolarBears &&
                        std::bernoulli_distribution(0.3)(naturalMobSpawnRandom)) {
                        constexpr int CubOffsets[4][2] = {{2, 0}, {-2, 0}, {0, 2}, {0, -2}};
                        for (const auto& offset : CubOffsets) {
                            const float cubY = polarBearSpot(x + offset[0], z + offset[1]);
                            if (cubY < 0.0f)
                                continue;
                            entityManager.spawn(std::make_unique<PolarBear>(
                                Vec3{static_cast<float>(x + offset[0]) + 0.5f, cubY,
                                     static_cast<float>(z + offset[1]) + 0.5f},
                                true));
                            ++polarBearCount;
                            break;
                        }
                    }
                    break;
                }
            }
        }
        goatSpawnTimer -= deltaTime;
        if (goatSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextGoatSpawnDelay(30.0f, 45.0f);
            goatSpawnTimer = nextGoatSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalGoats = 6;
            int goatCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Goat)
                    ++goatCount;
            }
            const auto isGoatBiome = [](BiomeType biome) {
                return biome == BiomeType::Meadow || biome == BiomeType::Grove ||
                       biome == BiomeType::SnowySlopes || biome == BiomeType::JaggedPeaks ||
                       biome == BiomeType::FrozenPeaks || biome == BiomeType::Mountains;
            };
            const auto isGoatGround = [](Block block) {
                return block == Block::Grass || block == Block::SnowyGrass ||
                       block == Block::Stone || block == Block::Gravel || block == Block::Snow ||
                       block == Block::Dirt;
            };
            if (goatCount < MaximumNaturalGoats) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 36.0f);
                std::uniform_int_distribution<int> groupSizeDistribution(1, 3);
                std::uniform_int_distribution<int> groupOffsetDistribution(-4, 4);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    if (!isGoatBiome(world.biomeAtWorld(centerX, centerZ)))
                        continue;
                    const int groupSize = std::min(groupSizeDistribution(naturalMobSpawnRandom),
                                                   MaximumNaturalGoats - goatCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        if (!isGoatBiome(world.biomeAtWorld(x, z)))
                            continue;
                        const int surface = world.terrainHeightAt(x, z);
                        Block ground = Block::Air;
                        Block lower = Block::Air;
                        Block upper = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, surface, z, ground) ||
                            !isGoatGround(ground) ||
                            !world.tryGetBlockAtWorld(x, surface + 1, z, lower) ||
                            (lower != Block::Air && lower != Block::SnowLayer) ||
                            !world.tryGetBlockAtWorld(x, surface + 2, z, upper) ||
                            upper != Block::Air) {
                            continue;
                        }
                        bool crowded = false;
                        for (const auto& entity : entityManager.entities()) {
                            const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                            const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                            if (dx * dx + dz * dz < 4.0f) {
                                crowded = true;
                                break;
                            }
                        }
                        if (crowded)
                            continue;
                        const bool baby = std::bernoulli_distribution(0.1)(naturalMobSpawnRandom);
                        entityManager.spawn(std::make_unique<Goat>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f},
                            baby));
                        ++goatCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0)
                        break;
                }
            }
        }
        passiveAnimalSpawnTimer -= deltaTime;
        if (passiveAnimalSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextSpawnDelay(16.0f, 24.0f);
            passiveAnimalSpawnTimer = nextSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalPassiveMobs = 10;
            constexpr int MaximumNaturalMobsPerSpecies = 5;
            int cowCount = 0;
            int sheepCount = 0;
            int pigCount = 0;
            int chickenCount = 0;
            int wolfCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Cow)
                    ++cowCount;
                if (entity->mobType() == MobType::Sheep)
                    ++sheepCount;
                if (entity->mobType() == MobType::Pig)
                    ++pigCount;
                if (entity->mobType() == MobType::Chicken)
                    ++chickenCount;
                if (entity->mobType() == MobType::Wolf)
                    ++wolfCount;
            }

            const int passiveCount = cowCount + sheepCount + pigCount + chickenCount + wolfCount;
            if (passiveCount < MaximumNaturalPassiveMobs) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(12.0f, 34.0f);
                std::uniform_int_distribution<int> groupOffsetDistribution(-4, 4);
                const Vec3 playerPosition = player.position();

                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX =
                        static_cast<int>(std::floor(playerPosition.x + std::cos(angle) * distance));
                    const int centerZ =
                        static_cast<int>(std::floor(playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ))
                        continue;
                    const BiomeType biome = world.biomeAtWorld(centerX, centerZ);

                    const auto speciesWeight = [&](PassiveMobSpawnRules::Species species) {
                        return PassiveMobSpawnRules::weight(species, biome);
                    };
                    const int cowBaseWeight = speciesWeight(PassiveMobSpawnRules::Species::Cow);
                    const int sheepBaseWeight = speciesWeight(PassiveMobSpawnRules::Species::Sheep);
                    const int pigBaseWeight = speciesWeight(PassiveMobSpawnRules::Species::Pig);
                    const int chickenBaseWeight =
                        speciesWeight(PassiveMobSpawnRules::Species::Chicken);
                    const int wolfBaseWeight = speciesWeight(PassiveMobSpawnRules::Species::Wolf);
                    const int commonWeightTotal = cowBaseWeight + sheepBaseWeight + pigBaseWeight +
                                                  chickenBaseWeight + wolfBaseWeight;
                    const int biomeWeightTotal = PassiveMobSpawnRules::totalWeight(biome);
                    if (commonWeightTotal == 0 || biomeWeightTotal == 0)
                        continue;

                    const int surface = world.terrainHeightAt(centerX, centerZ);
                    Block ground = Block::Air;
                    Block lowerSpace = Block::Air;
                    Block upperSpace = Block::Air;
                    if (!world.tryGetBlockAtWorld(centerX, surface, centerZ, ground) ||
                        (ground != Block::Grass && ground != Block::SnowyGrass &&
                         ground != Block::Podzol && ground != Block::Mycelium) // MOOSHROOM
                        || !world.tryGetBlockAtWorld(centerX, surface + 1, centerZ, lowerSpace) ||
                        (lowerSpace != Block::Air && lowerSpace != Block::SnowLayer) ||
                        !world.tryGetBlockAtWorld(centerX, surface + 2, centerZ, upperSpace) ||
                        upperSpace != Block::Air) {
                        continue;
                    }

                    // Wiki weights are relative within the creature category; these
                    // timer-based cycles use the category share as an approximate rate.
                    const float spawnChance = PassiveMobSpawnRules::creaturePackChance(biome) *
                                              static_cast<float>(commonWeightTotal) /
                                              static_cast<float>(biomeWeightTotal);
                    if (!std::bernoulli_distribution(spawnChance)(naturalMobSpawnRandom)) {
                        continue;
                    }

                    const double cowWeight =
                        cowCount < MaximumNaturalMobsPerSpecies ? cowBaseWeight : 0.0;
                    const double sheepWeight =
                        sheepCount < MaximumNaturalMobsPerSpecies ? sheepBaseWeight : 0.0;
                    const double pigWeight =
                        pigCount < MaximumNaturalMobsPerSpecies ? pigBaseWeight : 0.0;
                    const double chickenWeight =
                        chickenCount < MaximumNaturalMobsPerSpecies ? chickenBaseWeight : 0.0;
                    const double wolfWeight =
                        wolfCount < MaximumNaturalMobsPerSpecies ? wolfBaseWeight : 0.0;
                    if (cowWeight + sheepWeight + pigWeight + chickenWeight + wolfWeight == 0.0) {
                        continue;
                    }
                    std::discrete_distribution<int> speciesDistribution{
                        cowWeight, sheepWeight, pigWeight, chickenWeight, wolfWeight};
                    const int species = speciesDistribution(naturalMobSpawnRandom);
                    const int speciesCount = species == 0   ? cowCount
                                             : species == 1 ? sheepCount
                                             : species == 2 ? pigCount
                                             : species == 3 ? chickenCount
                                                            : wolfCount;
                    const int groupSize = std::min({4, MaximumNaturalPassiveMobs - passiveCount,
                                                    MaximumNaturalMobsPerSpecies - speciesCount});

                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        const float dx = entity->position.x - (static_cast<float>(centerX) + 0.5f);
                        const float dz = entity->position.z - (static_cast<float>(centerZ) + 0.5f);
                        if (dx * dx + dz * dz < 36.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded)
                        continue;

                    int spawned = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        for (int memberAttempt = 0; memberAttempt < 4; ++memberAttempt) {
                            const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                            const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                            if (!world.isChunkLoadedAt(x, z))
                                continue;
                            const BiomeType memberBiome = world.biomeAtWorld(x, z);
                            const auto selectedSpecies =
                                species == 0   ? PassiveMobSpawnRules::Species::Cow
                                : species == 1 ? PassiveMobSpawnRules::Species::Sheep
                                : species == 2 ? PassiveMobSpawnRules::Species::Pig
                                : species == 3 ? PassiveMobSpawnRules::Species::Chicken
                                               : PassiveMobSpawnRules::Species::Wolf;
                            if (PassiveMobSpawnRules::weight(selectedSpecies, memberBiome) == 0)
                                continue;

                            const int memberSurface = world.terrainHeightAt(x, z);
                            Block memberGround = Block::Air;
                            Block memberLower = Block::Air;
                            Block memberUpper = Block::Air;
                            if (!world.tryGetBlockAtWorld(x, memberSurface, z,
                                                          memberGround) ||
                                (memberGround != Block::Grass &&
                                 memberGround != Block::SnowyGrass &&
                                 memberGround != Block::Podzol &&
                                 memberGround != Block::Mycelium) // MOOSHROOM
                                ||
                                !world.tryGetBlockAtWorld(x, memberSurface + 1, z, memberLower) ||
                                (memberLower != Block::Air && memberLower != Block::SnowLayer) ||
                                !world.tryGetBlockAtWorld(x, memberSurface + 2, z, memberUpper) ||
                                memberUpper != Block::Air) {
                                continue;
                            }

                            const Vec3 spawnPosition{static_cast<float>(x) + 0.5f,
                                                     static_cast<float>(memberSurface + 1),
                                                     static_cast<float>(z) + 0.5f};
                            const bool baby =
                                std::bernoulli_distribution(0.10)(naturalMobSpawnRandom);
                            if (species == 0) {
                                entityManager.spawn(std::make_unique<Cow>(
                                    spawnPosition, CowModel::variantForBiome(memberBiome), baby));
                                ++cowCount;
                            } else if (species == 1) {
                                entityManager.spawn(std::make_unique<Sheep>(spawnPosition, baby));
                                ++sheepCount;
                            } else if (species == 2) {
                                entityManager.spawn(std::make_unique<Pig>(
                                    spawnPosition, PigModel::variantForBiome(memberBiome), baby));
                                ++pigCount;
                            } else if (species == 3) {
                                entityManager.spawn(std::make_unique<Chicken>(
                                    spawnPosition, baby,
                                    ChickenModel::variantForBiome(memberBiome)));
                                ++chickenCount;
                            } else {
                                entityManager.spawn(std::make_unique<Wolf>(
                                    spawnPosition, baby, WolfModel::variantForBiome(memberBiome)));
                                ++wolfCount;
                            }
                            ++spawned;
                            break;
                        }
                    }
                    if (spawned > 0)
                        break;
                }
            }
        }
        if (cactusDamageCooldown > 0.0f) {
            cactusDamageCooldown = std::max(0.0f, cactusDamageCooldown - deltaTime);
        }
        const Vec3 playerFeet = player.position();
        bool touchingCactus = false;
        bool touchingSweetBerryBush = false;
        for (int x = static_cast<int>(std::floor(playerFeet.x - Player::Width * 0.5f));
             x <= static_cast<int>(std::floor(playerFeet.x + Player::Width * 0.5f)) &&
             !touchingCactus;
             ++x) {
            for (int z = static_cast<int>(std::floor(playerFeet.z - Player::Width * 0.5f));
                 z <= static_cast<int>(std::floor(playerFeet.z + Player::Width * 0.5f)) &&
                 !touchingCactus;
                 ++z) {
                for (int y = static_cast<int>(std::floor(playerFeet.y));
                     y <= static_cast<int>(std::floor(playerFeet.y + Player::Height)); ++y) {
                    Block block = Block::Air;
                    if (world.tryGetBlockAtWorld(x, y, z, block) && block == Block::Cactus &&
                        player.intersectsBlock(x, y, z)) {
                        touchingCactus = true;
                        break;
                    }
                    if (world.tryGetBlockAtWorld(x, y, z, block) &&
                        block >= Block::SweetBerryBush1 && block <= Block::SweetBerryBush3 &&
                        player.intersectsBlock(x, y, z)) {
                        touchingSweetBerryBush = true;
                    }
                }
            }
        }
        if (touchingCactus && cactusDamageCooldown <= 0.0f) {
            if (survival.damage(1.0f, inventory)) {
                soundManager.playGlobalSound(MobSound::PlayerHurt);
                survival.addExhaustion(0.1f);
            }
            cactusDamageCooldown = 0.75f;
        }
        if (touchingSweetBerryBush && cactusDamageCooldown <= 0.0f) {
            if (survival.damage(1.0f, inventory)) {
                soundManager.playGlobalSound(MobSound::PlayerHurt);
                survival.addExhaustion(0.1f);
            }
            cactusDamageCooldown = 0.75f;
        }
        const SurvivalTickResult survivalEvents = survival.update(deltaTime);
        if (survivalEvents.starvationDamage) {
            soundManager.playGlobalSound(MobSound::PlayerHurt, 0.55f);
        }
        // AIR_UPDATE: breath meter and drowning.
        const AirTickResult airEvents = survival.updateAir(
            deltaTime, player.headUnderwater() && !statusEffects.canBreatheUnderwater(),
            inventory.equippedArmor(ArmorSlot::Helmet)
                .extraEnchantments[enchantmentIndex(EnchantmentId::Respiration)]);
        if (airEvents.drowned)
            soundManager.playGlobalSound(MobSound::PlayerHurt, 0.55f);
        if (airEvents.bubbleLost)
            soundManager.playGlobalSound(MobSound::BubbleBurst, 0.5f);
        if (meleeCooldown > 0.0f) {
            meleeCooldown -= deltaTime;
            if (meleeCooldown < 0.0f)
                meleeCooldown = 0.0f;
        }
        // AMBIENT_PARTICLES: bubbles, splashes, falling leaves, fire sparks, smoke
        // and fireflies.
        {
            const auto blockAt = [&world](int x, int y, int z, Block& block) {
                return world.tryGetBlockAtWorld(x, y, z, block);
            };
            const auto isWaterAt = [&](int x, int y, int z) {
                Block block = Block::Air;
                return blockAt(x, y, z, block) && isWaterBlock(block);
            };
            const auto isSolidAt = [&](int x, int y, int z) {
                Block block = Block::Air;
                return blockAt(x, y, z, block) && block != Block::Air && block != Block::Fire &&
                       !isWaterBlock(block) && !isPlantBlock(block);
            };
            const auto fragmentCollides = [&](Vec3 position, float radius) {
                const int minX = static_cast<int>(std::floor(position.x - radius));
                // Walls and fences can extend 1/2 block above their cell.
                const int minY = static_cast<int>(std::floor(position.y - radius)) - 1;
                const int minZ = static_cast<int>(std::floor(position.z - radius));
                const int maxX = static_cast<int>(std::floor(position.x + radius));
                const int maxY = static_cast<int>(std::floor(position.y + radius));
                const int maxZ = static_cast<int>(std::floor(position.z + radius));
                const auto hasPartialPlantCollision = [](Block value) {
                    return isPointedDripstone(value) || value == Block::Bamboo ||
                           value == Block::BambooSmallLeaves || value == Block::BambooLargeLeaves ||
                           value == Block::Azalea || value == Block::FloweringAzalea ||
                           value == Block::Cactus;
                };
                for (int blockX = minX; blockX <= maxX; ++blockX) {
                    for (int blockY = minY; blockY <= maxY; ++blockY) {
                        for (int blockZ = minZ; blockZ <= maxZ; ++blockZ) {
                            Block block = Block::Air;
                            if (!blockAt(blockX, blockY, blockZ, block) ||
                                (!world.isSolidAtBlock(blockX, blockY, blockZ) &&
                                 !isThinGroundCover(block) && !hasPartialPlantCollision(block)))
                                continue;
                            BlockBox fullCell{0.0f, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f};
                            BlockBox shapeBoxes[MaxShapeBoxes];
                            int shapeCount = 0;
                            if (isShapedBlock(block))
                                shapeCount = blockShapeBoxes(world, block, blockX, blockY, blockZ,
                                                             ShapeUse::Collide, shapeBoxes);
                            if (block == Block::BigDripleaf || block == Block::BigDripleafTilted) {
                                shapeBoxes[0] = {0.0f, 11.0f / 16.0f, 0.0f, 1.0f, 1.0f, 1.0f};
                                shapeCount = 1;
                            } else if (isCarpetBlock(block) || block == Block::MossCarpet ||
                                       block == Block::PaleMossCarpet ||
                                       block == Block::LeafLitter) {
                                shapeBoxes[0] = {0.0f, 0.0f, 0.0f, 1.0f, 1.0f / 16.0f, 1.0f};
                                shapeCount = 1;
                            } else if (block == Block::SnowLayer) {
                                shapeBoxes[0] = {0.0f, 0.0f, 0.0f, 1.0f, 2.0f / 16.0f, 1.0f};
                                shapeCount = 1;
                            } else if (block == Block::Bamboo ||
                                       block == Block::BambooSmallLeaves ||
                                       block == Block::BambooLargeLeaves) {
                                shapeBoxes[0] = {0.40625f, 0.0f, 0.40625f,
                                                 0.59375f, 1.0f, 0.59375f};
                                shapeCount = 1;
                            } else if (block == Block::Azalea || block == Block::FloweringAzalea) {
                                shapeBoxes[0] = {0.0f, 0.5f, 0.0f, 1.0f, 1.0f, 1.0f};
                                shapeBoxes[1] = {0.375f, 0.0f, 0.375f, 0.625f, 0.5f, 0.625f};
                                shapeCount = 2;
                            } else if (block == Block::Cactus) {
                                shapeBoxes[0] = {1.0f / 16.0f,  0.0f, 1.0f / 16.0f,
                                                 15.0f / 16.0f, 1.0f, 15.0f / 16.0f};
                                shapeCount = 1;
                            } else if (redstone::isPistonHead(block) ||
                                       (redstone::isPiston(block) &&
                                        redstone::pistonExtended(block))) {
                                const int facing = redstone::pistonFacing(block);
                                const int axis = facing <= 1 ? 1 : (facing <= 3 ? 2 : 0);
                                const bool positive = facing == 1 || facing == 3 || facing == 5;
                                const auto pistonBox = [axis, positive](float t0, float t1,
                                                                        float low, float high) {
                                    float lo[3] = {low, low, low};
                                    float hi[3] = {high, high, high};
                                    lo[axis] = positive ? t0 : 1.0f - t1;
                                    hi[axis] = positive ? t1 : 1.0f - t0;
                                    return BlockBox{lo[0], lo[1], lo[2], hi[0], hi[1], hi[2]};
                                };
                                constexpr float RodLow = 6.0f / 16.0f;
                                constexpr float RodHigh = 10.0f / 16.0f;
                                constexpr float PlateEnd = 12.0f / 16.0f;
                                if (redstone::isPistonHead(block)) {
                                    shapeBoxes[0] = pistonBox(PlateEnd, 1.0f, 0.0f, 1.0f);
                                    shapeBoxes[1] = pistonBox(0.0f, PlateEnd, RodLow, RodHigh);
                                } else {
                                    shapeBoxes[0] = pistonBox(0.0f, PlateEnd, 0.0f, 1.0f);
                                    shapeBoxes[1] = pistonBox(PlateEnd, 1.0f, RodLow, RodHigh);
                                }
                                shapeCount = 2;
                            } else if (block == Block::IronBars || isGlassPaneBlock(block)) {
                                const int connections = ironBarsConnections([&](int dx, int dz) {
                                    Block neighbour = Block::Air;
                                    if (!blockAt(blockX + dx, blockY, blockZ + dz, neighbour))
                                        return Block::Air;
                                    return neighbour;
                                });
                                shapeCount = ironBarsBoxes(connections, shapeBoxes);
                            } else if (isPointedDripstone(block)) {
                                std::uint32_t hash =
                                    static_cast<std::uint32_t>(blockX) * 3129871U ^
                                    static_cast<std::uint32_t>(blockZ) * 116129781U;
                                hash ^= hash >> 15U;
                                hash *= 0x2c1b3c6dU;
                                hash ^= hash >> 12U;
                                const float centerX =
                                    0.5f +
                                    (static_cast<float>(hash & 0xffU) / 255.0f - 0.5f) * 0.5f;
                                const float centerZ =
                                    0.5f +
                                    (static_cast<float>((hash >> 8U) & 0xffU) / 255.0f - 0.5f) *
                                        0.5f;
                                float halfWidth = 3.0f / 16.0f;
                                float low = 0.0f;
                                float high = 1.0f;
                                switch (pointedThickness(block)) {
                                case PointedThickness::Frustum:
                                    halfWidth = 4.0f / 16.0f;
                                    break;
                                case PointedThickness::Middle:
                                    halfWidth = 5.0f / 16.0f;
                                    break;
                                case PointedThickness::Base:
                                    halfWidth = 6.0f / 16.0f;
                                    break;
                                case PointedThickness::Tip:
                                    if (isStalagmiteBlock(block))
                                        high = 11.0f / 16.0f;
                                    else
                                        low = 5.0f / 16.0f;
                                    break;
                                default:
                                    break;
                                }
                                shapeBoxes[0] = {centerX - halfWidth, low,  centerZ - halfWidth,
                                                 centerX + halfWidth, high, centerZ + halfWidth};
                                shapeCount = 1;
                            } else if (isBedBlock(block)) {
                                shapeBoxes[0] = {0.0f, 0.0f, 0.0f, 1.0f, 9.0f / 16.0f, 1.0f};
                                shapeCount = 1;
                            } else if (isComposterBlock(block)) {
                                constexpr float wall = 2.0f / 16.0f;
                                constexpr float floor = 2.0f / 16.0f;
                                constexpr float rim = 14.0f / 16.0f;
                                shapeBoxes[0] = {0.0f, 0.0f, 0.0f, 1.0f, floor, 1.0f};
                                shapeBoxes[1] = {0.0f, floor, 0.0f, wall, rim, 1.0f};
                                shapeBoxes[2] = {1.0f - wall, floor, 0.0f, 1.0f, rim, 1.0f};
                                shapeBoxes[3] = {wall, floor, 0.0f, 1.0f - wall, rim, wall};
                                shapeBoxes[4] = {wall, floor, 1.0f - wall, 1.0f - wall, rim, 1.0f};
                                shapeBoxes[5] = {0.0f, rim, 0.0f, 1.0f, 1.0f, 1.0f};
                                shapeCount = 6;
                                const int level = composterLevel(block);
                                if (level > 0) {
                                    const float fillTop =
                                        floor + static_cast<float>(level) * (rim - floor) / 7.0f;
                                    shapeBoxes[shapeCount++] = {wall,        floor,   wall,
                                                                1.0f - wall, fillTop, 1.0f - wall};
                                }
                            } else if (isCauldron(block)) {
                                constexpr float wall = 2.0f / 16.0f;
                                constexpr float floor = 5.0f / 16.0f;
                                shapeBoxes[0] = {0.0f, 0.0f, 0.0f, 1.0f, floor, 1.0f};
                                shapeBoxes[1] = {0.0f, floor, 0.0f, wall, 1.0f, 1.0f};
                                shapeBoxes[2] = {1.0f - wall, floor, 0.0f, 1.0f, 1.0f, 1.0f};
                                shapeBoxes[3] = {wall, floor, 0.0f, 1.0f - wall, 1.0f, wall};
                                shapeBoxes[4] = {wall, floor, 1.0f - wall, 1.0f - wall, 1.0f, 1.0f};
                                shapeCount = 5;
                            } else if (redstone::isHopper(block)) {
                                constexpr float p = 1.0f / 16.0f;
                                shapeBoxes[0] = {0.0f, 10.0f * p, 0.0f, 1.0f, 11.0f * p, 1.0f};
                                shapeBoxes[1] = {0.0f, 11.0f * p, 0.0f, 2.0f * p, 1.0f, 1.0f};
                                shapeBoxes[2] = {14.0f * p, 11.0f * p, 0.0f, 1.0f, 1.0f, 1.0f};
                                shapeBoxes[3] = {2.0f * p,  11.0f * p, 0.0f,
                                                 14.0f * p, 1.0f,      2.0f * p};
                                shapeBoxes[4] = {2.0f * p,  11.0f * p, 14.0f * p,
                                                 14.0f * p, 1.0f,      1.0f};
                                shapeBoxes[5] = {4.0f * p,  4.0f * p,  4.0f * p,
                                                 12.0f * p, 10.0f * p, 12.0f * p};
                                const int facing = redstone::hopperFacing(block);
                                if (facing == 1)
                                    shapeBoxes[6] = {6.0f * p,  4.0f * p, 0.0f,
                                                     10.0f * p, 8.0f * p, 4.0f * p};
                                else if (facing == 2)
                                    shapeBoxes[6] = {12.0f * p, 4.0f * p, 6.0f * p,
                                                     1.0f,      8.0f * p, 10.0f * p};
                                else if (facing == 3)
                                    shapeBoxes[6] = {6.0f * p,  4.0f * p, 12.0f * p,
                                                     10.0f * p, 8.0f * p, 1.0f};
                                else if (facing == 4)
                                    shapeBoxes[6] = {0.0f,     4.0f * p, 6.0f * p,
                                                     4.0f * p, 8.0f * p, 10.0f * p};
                                else
                                    shapeBoxes[6] = {6.0f * p,  0.0f,     6.0f * p,
                                                     10.0f * p, 4.0f * p, 10.0f * p};
                                shapeCount = 7;
                            } else if (block == Block::BrewingStand) {
                                shapeBoxes[0] = {7.0f / 16.0f, 0.0f,          7.0f / 16.0f,
                                                 9.0f / 16.0f, 14.0f / 16.0f, 9.0f / 16.0f};
                                shapeBoxes[1] = {9.0f / 16.0f,  0.0f,         5.0f / 16.0f,
                                                 15.0f / 16.0f, 2.0f / 16.0f, 11.0f / 16.0f};
                                shapeBoxes[2] = {2.0f / 16.0f, 0.0f,         1.0f / 16.0f,
                                                 8.0f / 16.0f, 2.0f / 16.0f, 7.0f / 16.0f};
                                shapeBoxes[3] = {2.0f / 16.0f, 0.0f,         9.0f / 16.0f,
                                                 8.0f / 16.0f, 2.0f / 16.0f, 15.0f / 16.0f};
                                shapeCount = 4;
                            } else if (block == Block::FlowerPot) {
                                shapeBoxes[0] = {4.0f / 16.0f,  1.0f / 16.0f, 4.0f / 16.0f,
                                                 12.0f / 16.0f, 7.0f / 16.0f, 12.0f / 16.0f};
                                shapeCount = 1;
                            } else if (block == Block::Chest || block == Block::TrappedChest ||
                                       block == Block::TrappedChestOpen || isBarrelBlock(block)) {
                                shapeBoxes[0] = {1.0f / 16.0f,  0.0f,          1.0f / 16.0f,
                                                 15.0f / 16.0f, 14.0f / 16.0f, 15.0f / 16.0f};
                                shapeCount = 1;
                            }
                            const auto overlaps = [&](const BlockBox& box) {
                                const float boxMinX = blockX + box.minX;
                                const float boxMinY = blockY + box.minY;
                                const float boxMinZ = blockZ + box.minZ;
                                const float boxMaxX = blockX + box.maxX;
                                const float boxMaxY = blockY + box.maxY;
                                const float boxMaxZ = blockZ + box.maxZ;
                                return position.x + radius > boxMinX &&
                                       position.x - radius < boxMaxX &&
                                       position.y + radius > boxMinY &&
                                       position.y - radius < boxMaxY &&
                                       position.z + radius > boxMinZ &&
                                       position.z - radius < boxMaxZ;
                            };
                            if (shapeCount == 0) {
                                if (!isShapedBlock(block) && overlaps(fullCell))
                                    return true;
                                continue;
                            }
                            for (int boxIndex = 0; boxIndex < shapeCount; ++boxIndex) {
                                if (overlaps(shapeBoxes[boxIndex]))
                                    return true;
                            }
                        }
                    }
                }
                return false;
            };
            const auto unit = [&]() { return ambientParticles.random01(); };

            static bool ambientWasInWater = false;
            static float ambientLastVelocityY = 0.0f;
            static float bubbleTimer = 0.0f;
            static float leafTimer = 0.0f;
            static float fireTimer = 0.0f;
            static float fireScanTimer = 0.0f;
            static float fireflyTimer = 0.0f;
            static std::vector<Vec3> nearbyFires;

            const Vec3 eye = camera.position;
            const Vec3 feet{eye.x, eye.y - 1.5f, eye.z};
            const bool nowInWater = player.inWater();

            // Splash when entering or leaving the water.
            if (nowInWater != ambientWasInWater) {
                const float impact = std::clamp(std::fabs(ambientLastVelocityY), 1.0f, 12.0f);
                const int cellX = static_cast<int>(std::floor(feet.x));
                const int cellZ = static_cast<int>(std::floor(feet.z));
                int cellY = static_cast<int>(std::floor(feet.y));
                for (int guard = 0; guard < 4 && isWaterAt(cellX, cellY + 1, cellZ); ++guard)
                    ++cellY;
                const float surfaceY = static_cast<float>(cellY) + 14.0f / 16.0f;
                const int drops = nowInWater ? 10 + static_cast<int>(impact * 2.5f) : 8;
                for (int i = 0; i < drops; ++i) {
                    const float angle = unit() * 6.28318530718f;
                    const float spread = 0.4f + unit() * (0.5f + impact * 0.12f);
                    particleEngine.createParticle(
                        AmbientParticleKind::Droplet,
                        Vec3{feet.x + (unit() - 0.5f) * 0.6f, surfaceY + 0.05f,
                             feet.z + (unit() - 0.5f) * 0.6f},
                        Vec3{std::cos(angle) * spread, 1.8f + unit() * (1.0f + impact * 0.25f),
                             std::sin(angle) * spread},
                        0.72f, 0.86f, 1.0f, 0.05f + unit() * 0.04f, 0.5f + unit() * 0.35f);
                }
                if (nowInWater) {
                    for (int i = 0; i < 6; ++i) {
                        particleEngine.createParticle(AmbientParticleKind::Bubble,
                                                      Vec3{feet.x + (unit() - 0.5f) * 0.7f,
                                                           surfaceY - 0.2f - unit() * 0.6f,
                                                           feet.z + (unit() - 0.5f) * 0.7f},
                                                      Vec3{0.0f, 0.6f, 0.0f}, 1.0f, 1.0f, 1.0f,
                                                      0.07f + unit() * 0.06f, 1.5f + unit() * 1.5f);
                    }
                }
            }
            ambientWasInWater = nowInWater;
            ambientLastVelocityY = player.velocity().y;

            // ENTITY_SPLASH: arrows and mobs splash when they cross the water surface
            // fast enough.
            {
                struct SplashState {
                    bool inWater;
                    Vec3 position;
                    float cooldown;
                    unsigned long long seen;
                };
                static std::unordered_map<const Entity*, SplashState> splashStates;
                static unsigned long long splashFrame = 0;
                ++splashFrame;
                for (const auto& other : entityManager.entities()) {
                    Entity* body = other.get();
                    if (body->dead || body->dying || body->mobType() == MobType::Frogspawn)
                        continue;
                    const float awayX = body->position.x - camera.position.x;
                    const float awayZ = body->position.z - camera.position.z;
                    if (awayX * awayX + awayZ * awayZ > 48.0f * 48.0f)
                        continue;
                    const int bodyX = static_cast<int>(std::floor(body->position.x));
                    const int bodyY = static_cast<int>(std::floor(body->position.y + 0.1f));
                    const int bodyZ = static_cast<int>(std::floor(body->position.z));
                    const bool bodyInWater = isWaterAt(bodyX, bodyY, bodyZ);
                    const auto known = splashStates.find(body);
                    if (known == splashStates.end()) {
                        splashStates.emplace(
                            body, SplashState{bodyInWater, body->position, 0.0f, splashFrame});
                        continue;
                    }
                    SplashState& state = known->second;
                    state.seen = splashFrame;
                    state.cooldown -= deltaTime;
                    const float moveX = body->position.x - state.position.x;
                    const float moveY = body->position.y - state.position.y;
                    const float moveZ = body->position.z - state.position.z;
                    const float speed =
                        deltaTime > 0.0001f
                            ? std::sqrt(moveX * moveX + moveY * moveY + moveZ * moveZ) / deltaTime
                            : 0.0f;
                    if (bodyInWater != state.inWater && state.cooldown <= 0.0f && speed > 2.0f &&
                        (bodyInWater || isWaterAt(bodyX, bodyY - 1, bodyZ))) {
                        const float scale = std::clamp(speed / 6.0f, 0.3f, 1.6f);
                        int cellY = bodyInWater ? bodyY : bodyY - 1;
                        for (int guard = 0; guard < 4 && isWaterAt(bodyX, cellY + 1, bodyZ);
                             ++guard)
                            ++cellY;
                        const float surfaceY = static_cast<float>(cellY) + 14.0f / 16.0f;
                        const float radius = 0.15f + body->width * 0.4f;
                        const int drops = bodyInWater ? 4 + static_cast<int>(10.0f * scale)
                                                      : 3 + static_cast<int>(4.0f * scale);
                        for (int i = 0; i < drops; ++i) {
                            const float angle = unit() * 6.28318530718f;
                            const float spread = 0.3f + unit() * (0.4f + scale * 0.3f);
                            particleEngine.createParticle(
                                AmbientParticleKind::Droplet,
                                Vec3{body->position.x + (unit() - 0.5f) * 2.0f * radius,
                                     surfaceY + 0.05f,
                                     body->position.z + (unit() - 0.5f) * 2.0f * radius},
                                Vec3{std::cos(angle) * spread,
                                     1.4f + unit() * (0.8f + scale * 0.5f),
                                     std::sin(angle) * spread},
                                0.72f, 0.86f, 1.0f, 0.05f + unit() * 0.04f, 0.5f + unit() * 0.35f);
                        }
                        if (bodyInWater) {
                            const int bubbles = 2 + static_cast<int>(3.0f * scale);
                            for (int i = 0; i < bubbles; ++i) {
                                particleEngine.createParticle(
                                    AmbientParticleKind::Bubble,
                                    Vec3{body->position.x + (unit() - 0.5f) * 2.0f * radius,
                                         surfaceY - 0.15f - unit() * 0.5f,
                                         body->position.z + (unit() - 0.5f) * 2.0f * radius},
                                    Vec3{0.0f, 0.6f, 0.0f}, 1.0f, 1.0f, 1.0f,
                                    0.07f + unit() * 0.06f, 1.5f + unit() * 1.5f);
                            }
                        }
                        state.cooldown = 0.5f;
                    }
                    state.inWater = bodyInWater;
                    state.position = body->position;
                }
                for (auto it = splashStates.begin(); it != splashStates.end();) {
                    if (it->second.seen != splashFrame)
                        it = splashStates.erase(it);
                    else
                        ++it;
                }
            }

            // Bubbles rise from the face while the head is under water.
            static float waterAmbientTimer = 4.0f;
            if (player.headUnderwater()) {
                waterAmbientTimer -= deltaTime;
                if (waterAmbientTimer <= 0.0f) {
                    waterAmbientTimer = 6.0f + unit() * 8.0f;
                    soundManager.playGlobalSound(MobSound::WaterAmbient, 0.4f);
                }
                bubbleTimer -= deltaTime;
                if (bubbleTimer <= 0.0f) {
                    bubbleTimer = 0.25f + unit() * 0.5f;
                    if (unit() < 0.25f)
                        soundManager.playGlobalSound(MobSound::BubbleBurst, 0.35f);
                    const Vec3 forward = camera.forward();
                    const int count = 1 + static_cast<int>(unit() * 2.5f);
                    for (int i = 0; i < count; ++i) {
                        particleEngine.createParticle(
                            AmbientParticleKind::Bubble,
                            Vec3{eye.x + forward.x * 0.4f + (unit() - 0.5f) * 0.25f,
                                 eye.y - 0.15f + (unit() - 0.5f) * 0.15f,
                                 eye.z + forward.z * 0.4f + (unit() - 0.5f) * 0.25f},
                            Vec3{0.0f, 0.8f + unit() * 0.4f, 0.0f}, 1.0f, 1.0f, 1.0f,
                            0.06f + unit() * 0.08f, 2.5f + unit() * 2.5f);
                    }
                }
            } else {
                // Falling leaves under tree canopies near the player.
                leafTimer -= deltaTime;
                if (leafTimer <= 0.0f) {
                    leafTimer = 0.08f; // LEAF_FX: more falling leaves (was 0.18f)
                    const int cellX = static_cast<int>(std::floor(eye.x + (unit() - 0.5f) * 24.0f));
                    const int cellZ = static_cast<int>(std::floor(eye.z + (unit() - 0.5f) * 24.0f));
                    const int topY = static_cast<int>(std::floor(eye.y)) + 14;
                    const int bottomY = static_cast<int>(std::floor(eye.y)) - 8;
                    for (int y = topY; y >= bottomY; --y) {
                        Block block = Block::Air;
                        Block below = Block::Air;
                        if (!blockAt(cellX, y, cellZ, block) || !isLeavesBlock(block))
                            continue;
                        if (!blockAt(cellX, y - 1, cellZ, below) || below != Block::Air)
                            break;
                        const bool cherry = block == Block::CherryLeaves;
                        if (unit() > (cherry ? 0.9f : 0.5f))
                            break;
                        float red = 0.36f, green = 0.56f, blue = 0.18f; // oak
                        if (block == Block::BirchLeaves) {
                            red = 0.50f;
                            green = 0.65f;
                            blue = 0.30f;
                        } else if (block == Block::SpruceLeaves) {
                            red = 0.25f;
                            green = 0.42f;
                            blue = 0.26f;
                        } else if (block == Block::JungleLeaves) {
                            red = 0.20f;
                            green = 0.60f;
                            blue = 0.10f;
                        } else if (block == Block::AcaciaLeaves) {
                            red = 0.50f;
                            green = 0.60f;
                            blue = 0.20f;
                        } else if (cherry) {
                            red = 1.00f;
                            green = 0.72f;
                            blue = 0.82f;
                        } else if (block == Block::DarkOakLeaves) {
                            red = 0.24f;
                            green = 0.42f;
                            blue = 0.14f;
                        } // LEAF_COLORS
                        else if (block == Block::MangroveLeaves) {
                            red = 0.33f;
                            green = 0.48f;
                            blue = 0.15f;
                        }
                        particleEngine.createParticle(cherry ? AmbientParticleKind::Petal
                                                             : AmbientParticleKind::Leaf, // LEAF_FX
                                                      Vec3{static_cast<float>(cellX) + unit(),
                                                           static_cast<float>(y) - 0.05f,
                                                           static_cast<float>(cellZ) + unit()},
                                                      Vec3{0.0f, -0.55f, 0.0f}, red, green, blue,
                                                      0.10f + unit() * 0.05f, 6.0f + unit() * 3.0f);
                        break;
                    }
                }
            }

            // Fire: rescan the surroundings twice a second, spawn from the stored
            // cells.
            fireScanTimer -= deltaTime;
            if (fireScanTimer <= 0.0f) {
                fireScanTimer = 0.5f;
                nearbyFires.clear();
                const int baseX = static_cast<int>(std::floor(eye.x));
                const int baseY = static_cast<int>(std::floor(eye.y));
                const int baseZ = static_cast<int>(std::floor(eye.z));
                for (int dz = -6; dz <= 6 && nearbyFires.size() < 12; ++dz) {
                    for (int dx = -6; dx <= 6 && nearbyFires.size() < 12; ++dx) {
                        for (int dy = -4; dy <= 4 && nearbyFires.size() < 12; ++dy) {
                            Block block = Block::Air;
                            if (blockAt(baseX + dx, baseY + dy, baseZ + dz, block) &&
                                block == Block::Fire) {
                                nearbyFires.push_back(Vec3{static_cast<float>(baseX + dx),
                                                           static_cast<float>(baseY + dy),
                                                           static_cast<float>(baseZ + dz)});
                            }
                        }
                    }
                }
            }
            static float crackleTimer = 0.0f;
            crackleTimer -= deltaTime;
            if (crackleTimer <= 0.0f) {
                crackleTimer = 0.8f + unit() * 2.2f;
                if (!nearbyFires.empty()) {
                    const Vec3& crackling =
                        nearbyFires[static_cast<std::size_t>(
                                        unit() * static_cast<float>(nearbyFires.size())) %
                                    nearbyFires.size()];
                    soundManager.playMobSound(
                        MobSound::FireCrackle,
                        Vec3{crackling.x + 0.5f, crackling.y + 0.5f, crackling.z + 0.5f},
                        camera.position, camera.yaw, 0.8f);
                }
            }
            fireTimer -= deltaTime;
            if (fireTimer <= 0.0f) {
                fireTimer = 0.12f;
                for (const Vec3& fire : nearbyFires) {
                    if (unit() < 0.5f) {
                        spawnDescribedParticle(
                            "flame",
                            Vec3{fire.x + 0.2f + unit() * 0.6f, fire.y + 0.3f + unit() * 0.4f,
                                 fire.z + 0.2f + unit() * 0.6f},
                            Vec3{(unit() - 0.5f) * 0.5f, 0.7f + unit() * 0.9f,
                                 (unit() - 0.5f) * 0.5f},
                            1.0f, 0.6f, 0.2f, 0.05f + unit() * 0.03f, 0.5f + unit() * 0.6f, 0.35f,
                            1.1f, 2.5f, false, 0.0f, 0.7f);
                    }
                    if (unit() < 0.25f) {
                        spawnDescribedParticle("smoke",
                                               Vec3{fire.x + 0.3f + unit() * 0.4f, fire.y + 0.8f,
                                                    fire.z + 0.3f + unit() * 0.4f},
                                               Vec3{(unit() - 0.5f) * 0.1f, 0.5f + unit() * 0.4f,
                                                    (unit() - 0.5f) * 0.1f},
                                               0.60f, 0.60f, 0.60f, 0.22f + unit() * 0.10f,
                                               1.2f + unit() * 0.8f, -0.05f, 0.8f, 0.45f, false,
                                               0.0f, 0.7f, true);
                    }
                }
            }
            // TORCH_FX: like Java, each tick looks at random blocks around the player
            // (667 within 16 and 667 within 32), so near blocks are picked more often.
            {
                static float animateTimer = 0.0f;
                animateTimer = std::min(animateTimer + deltaTime, 0.1f);
                const auto torchFire = [&](Vec3 tip) {
                    // SmokeParticle: dark grey, rises slowly, 8..40 ticks
                    const float grey = unit() * 0.3f;
                    spawnDescribedParticle(
                        "smoke", tip,
                        Vec3{(unit() - 0.5f) * 0.1f, 0.2f + (unit() - 0.5f) * 0.1f,
                             (unit() - 0.5f) * 0.1f},
                        grey, grey, grey, 0.15f + unit() * 0.15f,
                        std::floor(8.0f / (unit() * 0.8f + 0.2f)) / 20.0f, -1.6f, 0.816f, 0.0f,
                        false, 0.0f, 0.7f, true);
                    // FlameParticle: almost still, shrinks, 12..44 ticks
                    const Vec3 jitter{(unit() - unit()) * 0.05f, (unit() - unit()) * 0.05f,
                                      (unit() - unit()) * 0.05f};
                    spawnDescribedParticle(
                        "flame", tip + jitter, Vec3{0.0f, 0.02f, 0.0f}, 1.0f, 1.0f, 1.0f,
                        0.2f + unit() * 0.2f,
                        (std::floor(8.0f / (unit() * 0.8f + 0.2f)) + 4.0f) / 20.0f, 0.0f, 0.816f,
                        0.0f, false, 0.0f, 0.7f, false, false);
                };
                const int centreX = static_cast<int>(std::floor(eye.x));
                const int centreY = static_cast<int>(std::floor(eye.y));
                const int centreZ = static_cast<int>(std::floor(eye.z));
                while (animateTimer >= 0.05f) {
                    animateTimer -= 0.05f;
                    for (int attempt = 0; attempt < 1334; ++attempt) {
                        const int range = attempt < 667 ? 16 : 32;
                        const auto offset = [&unit, range]() {
                            return static_cast<int>(unit() * static_cast<float>(range)) -
                                   static_cast<int>(unit() * static_cast<float>(range));
                        };
                        const int x = centreX + offset();
                        const int y = centreY + offset();
                        const int z = centreZ + offset();
                        Block block = Block::Air;
                        if (!blockAt(x, y, z, block) || block == Block::Air)
                            continue;
                        const Vec3 corner{static_cast<float>(x), static_cast<float>(y),
                                          static_cast<float>(z)};
                        if (block == Block::Torch) {
                            torchFire(corner + Vec3{0.5f, 0.7f, 0.5f});
                        } else if (block == Block::WallTorchNorth || block == Block::WallTorchEast ||
                                   block == Block::WallTorchSouth || block == Block::WallTorchWest) {
                            // 0.27 towards the wall and 0.22 up (WallTorchBlock)
                            Vec3 tip = corner + Vec3{0.5f, 0.92f, 0.5f};
                            if (block == Block::WallTorchNorth)
                                tip.z -= 0.27f;
                            else if (block == Block::WallTorchEast)
                                tip.x += 0.27f;
                            else if (block == Block::WallTorchSouth)
                                tip.z += 0.27f;
                            else
                                tip.x -= 0.27f;
                            torchFire(tip);
                        } else if (block == Block::Lava && unit() < 0.01f) {
                            Block above = Block::Lava;
                            if (!blockAt(x, y + 1, z, above) || above != Block::Air)
                                continue;
                            // LavaParticle: jumps high and falls, 16..80 ticks
                            spawnDescribedParticle(
                                "lava", corner + Vec3{unit(), 1.0f, unit()},
                                Vec3{(unit() - 0.5f) * 3.0f, 1.0f + unit() * 8.0f,
                                     (unit() - 0.5f) * 3.0f},
                                1.0f, 1.0f, 1.0f, (0.2f + unit() * 0.2f) * (unit() * 2.0f + 0.2f),
                                std::floor(16.0f / (unit() * 0.8f + 0.2f)) / 20.0f, 12.0f, 0.02f,
                                0.0f, true, 0.0f, 0.7f, false, false);
                        }
                    }
                }
            }
            // FURNACE_FX: a lit furnace shows a small flame and some smoke at its
            // front, like vanilla.
            {
                static float furnaceScanTimer = 0.0f;
                static float furnaceSpawnTimer = 0.0f;
                static std::vector<Vec3> litFurnaces;
                static int furnaceFrontX = 0;
                static int furnaceFrontZ = 1;
                static bool furnaceFrontKnown = false;
                if (!furnaceFrontKnown) {
                    // Which side of the block carries the lit-front texture? (fixed per
                    // block)
                    furnaceFrontKnown = true;
                    constexpr int sideFaces[4] = {
                        static_cast<int>(BlockFace::Left), static_cast<int>(BlockFace::Right),
                        static_cast<int>(BlockFace::Back), static_cast<int>(BlockFace::Front)};
                    constexpr int sideNormals[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
                    for (int side = 0; side < 4; ++side) {
                        const TextureTile tile =
                            Chunk::textureForBlock(Block::LitFurnace, sideFaces[side]);
                        if (tile == TextureTile::FurnaceFrontOn ||
                            tile == TextureTile::FurnaceFront) {
                            furnaceFrontX = sideNormals[side][0];
                            furnaceFrontZ = sideNormals[side][1];
                            break;
                        }
                    }
                }
                furnaceScanTimer -= deltaTime;
                if (furnaceScanTimer <= 0.0f) {
                    furnaceScanTimer = 0.5f;
                    litFurnaces.clear();
                    const int baseX = static_cast<int>(std::floor(eye.x));
                    const int baseY = static_cast<int>(std::floor(eye.y));
                    const int baseZ = static_cast<int>(std::floor(eye.z));
                    for (int dz = -8; dz <= 8 && litFurnaces.size() < 10; ++dz) {
                        for (int dx = -8; dx <= 8 && litFurnaces.size() < 10; ++dx) {
                            for (int dy = -4; dy <= 4 && litFurnaces.size() < 10; ++dy) {
                                Block block = Block::Air;
                                if (blockAt(baseX + dx, baseY + dy, baseZ + dz, block) &&
                                    (block == Block::LitFurnace ||
                                     block == Block::LitBlastFurnace ||
                                     block == Block::LitSmoker)) {
                                    litFurnaces.push_back(Vec3{static_cast<float>(baseX + dx),
                                                               static_cast<float>(baseY + dy),
                                                               static_cast<float>(baseZ + dz)});
                                }
                            }
                        }
                    }
                }
                furnaceSpawnTimer -= deltaTime;
                if (furnaceSpawnTimer <= 0.0f) {
                    furnaceSpawnTimer = 0.1f;
                    const float frontX = static_cast<float>(furnaceFrontX);
                    const float frontZ = static_cast<float>(furnaceFrontZ);
                    for (const Vec3& furnace : litFurnaces) {
                        const float along = (unit() - 0.5f) * 0.6f; // across the front face
                        const float spawnX =
                            furnace.x + 0.5f + frontX * 0.52f + (furnaceFrontZ != 0 ? along : 0.0f);
                        const float spawnZ =
                            furnace.z + 0.5f + frontZ * 0.52f + (furnaceFrontX != 0 ? along : 0.0f);
                        const float low = furnace.y + unit() * 0.375f; // lower 6/16 of the block
                        if (unit() < 0.7f) {
                            spawnDescribedParticle(
                                "flame", Vec3{spawnX, low, spawnZ},
                                Vec3{frontX * 0.15f, 0.15f + unit() * 0.25f, frontZ * 0.15f}, 1.0f,
                                0.6f, 0.2f, 0.07f + unit() * 0.04f, 0.25f + unit() * 0.20f, 0.28f,
                                1.0f, 1.4f, false, 0.0f, 0.7f);
                        }
                        if (unit() < 0.5f) {
                            spawnDescribedParticle(
                                "smoke", Vec3{spawnX, low + 0.1f, spawnZ},
                                Vec3{frontX * 0.1f, 0.35f + unit() * 0.30f, frontZ * 0.1f}, 0.60f,
                                0.60f, 0.60f, 0.14f + unit() * 0.08f, 0.9f + unit() * 0.7f, -0.04f,
                                0.75f, 0.6f, false, 0.0f, 0.7f, true);
                        }
                    }
                }
            }
            // SNOW_WEATHER: snow comes and goes; it fades in and out.
            static bool snowing = true;
            static float weatherTimer = 90.0f;
            static float snowIntensity = 0.0f;
            static float snowAge = 0.0f; // seconds the current snowfall has lasted
            weatherTimer -= deltaTime;
            if (weatherTimer <= 0.0f) {
                snowing = !snowing;
                weatherTimer = snowing ? 60.0f + unit() * 90.0f : 90.0f + unit() * 150.0f;
                if (!snowing)
                    snowAge = 0.0f;
            }
            snowIntensity +=
                ((snowing ? 1.0f : 0.0f) - snowIntensity) * std::min(1.0f, deltaTime * 0.4f);
            worldWeatherIntensity = snowIntensity;
            // THUNDERSTORM: some rain fronts turn into thunderstorms with lightning.
            {
                static bool stormFront = false;
                static bool lastSnowing = false;
                static float lightningTimer = 10.0f;
                static float pendingThunder = -1.0f; // WEATHER_SOUND: seconds until thunder
                static float pendingThunderGain = 1.0f;
                const auto stormCold = [&](int x, int z) {
                    const BiomeType biome = world.biomeAtWorld(x, z);
                    return biome == BiomeType::SnowyPlains || biome == BiomeType::IceSpikes ||
                           biome == BiomeType::SnowySlopes || biome == BiomeType::Grove ||
                           biome == BiomeType::FrozenPeaks || biome == BiomeType::JaggedPeaks ||
                           biome == BiomeType::FrozenOcean || biome == BiomeType::DeepFrozenOcean ||
                           biome == BiomeType::FrozenRiver || biome == BiomeType::SnowyTaiga;
                };
                // THUNDERSTORM_KEY: apply the request made with the I key.
                if (debugWeatherRequest != 0) {
                    if (debugWeatherRequest == 1) {
                        snowing = true;
                        weatherTimer = 150.0f;
                        snowIntensity = std::max(snowIntensity, 0.8f);
                        stormFront = true;
                        lightningTimer = 2.0f;
                    } else {
                        snowing = false;
                        weatherTimer = 150.0f;
                        stormFront = false;
                    }
                    lastSnowing = snowing;
                    debugWeatherRequest = 0;
                }
                if (snowing != lastSnowing) {
                    lastSnowing = snowing;
                    stormFront = snowing && unit() < 0.35f; // 35% of fronts are storms
                    lightningTimer = 6.0f + unit() * 10.0f;
                }
                const bool stormHere =
                    stormFront && !stormCold(static_cast<int>(std::floor(eye.x)),
                                             static_cast<int>(std::floor(eye.z)));
                worldThunderIntensity += ((stormHere ? 1.0f : 0.0f) - worldThunderIntensity) *
                                         std::min(1.0f, deltaTime * 0.35f);
                worldLightningFlash = std::max(0.0f, worldLightningFlash - deltaTime * 2.4f);
                // LIGHTNING_FIRE: rain puts out fires that are open to the sky.
                {
                    static float rainFireTimer = 0.0f;
                    rainFireTimer -= deltaTime;
                    if (rainFireTimer <= 0.0f) {
                        rainFireTimer = 1.0f;
                        if (worldWeatherIntensity > 0.5f &&
                            !stormCold(static_cast<int>(std::floor(eye.x)),
                                       static_cast<int>(std::floor(eye.z)))) {
                            for (const FireCell& rainFire : fires.cells()) {
                                bool openToSky = true;
                                for (int y = rainFire.y + 1; y < 192 && openToSky; ++y)
                                    openToSky = !isSolidAt(rainFire.x, y, rainFire.z);
                                if (openToSky && unit() < 0.3f)
                                    world.setBlockAtWorld(rainFire.x, rainFire.y, rainFire.z,
                                                          Block::Air);
                            }
                        }
                    }
                }
                // WEATHER_SOUND: delayed thunder, then a rain loop in warm biomes.
                if (pendingThunder >= 0.0f) {
                    pendingThunder -= deltaTime;
                    if (pendingThunder < 0.0f) {
                        soundManager.playThunder(pendingThunderGain);
                        pendingThunder = -1.0f;
                    }
                }
                {
                    const int soundX = static_cast<int>(std::floor(eye.x));
                    const int soundZ = static_cast<int>(std::floor(eye.z));
                    if (worldWeatherIntensity > 0.1f && !stormCold(soundX, soundZ) &&
                        soundManager.rainNeedsNext()) {
                        const int soundY = static_cast<int>(std::floor(eye.y));
                        bool sheltered = false; // a roof or leaves above muffles the rain
                        for (int up = 1; up < 24 && !sheltered; ++up)
                            sheltered = isSolidAt(soundX, soundY + up, soundZ);
                        soundManager.playRain(worldWeatherIntensity * (sheltered ? 0.3f : 0.7f));
                    }
                }
                if (worldThunderIntensity > 0.6f && worldWeatherIntensity > 0.5f) {
                    lightningTimer -= deltaTime;
                    if (lightningTimer <= 0.0f) {
                        lightningTimer = 7.0f + unit() * 18.0f;
                        const float angle = unit() * 6.28318530718f;
                        // LIGHTNING_PLAYER: a very rare strike lands on the player.
                        static std::mt19937 playerStrikeRandom{std::random_device{}()};
                        constexpr int PlayerStrikeOdds = 1000000; // 1 in a million strikes
                        const bool strikesPlayer =
                            std::uniform_int_distribution<int>(0, PlayerStrikeOdds -
                                                                      1)(playerStrikeRandom) == 0;
                        const float distance = strikesPlayer ? 0.0f : 8.0f + unit() * 40.0f;
                        const int strikeX =
                            static_cast<int>(std::floor(eye.x + std::cos(angle) * distance));
                        const int strikeZ =
                            static_cast<int>(std::floor(eye.z + std::sin(angle) * distance));
                        int strikeY = -1;
                        for (int y = 191; y >= 1; --y) {
                            if (isSolidAt(strikeX, y, strikeZ)) {
                                strikeY = y + 1;
                                break;
                            }
                        }
                        if (strikeY > 0) {
                            // THUNDER_SOFT: a thin, smooth bolt. The path wanders gently (drift
                            // with momentum) and converges on the strike point; it is drawn with
                            // small dense sprites plus a faint bluish halo.
                            {
                                const float targetX = static_cast<float>(strikeX) + 0.5f;
                                const float targetZ = static_cast<float>(strikeZ) + 0.5f;
                                const int topY = std::min(strikeY + 70, 198);
                                const float span = static_cast<float>(std::max(1, topY - strikeY));
                                float wanderX = 0.0f;
                                float wanderZ = 0.0f;
                                float driftX = 0.0f;
                                float driftZ = 0.0f;
                                for (int y = topY; y >= strikeY; --y) {
                                    driftX = driftX * 0.82f + (unit() - 0.5f) * 0.20f;
                                    driftZ = driftZ * 0.82f + (unit() - 0.5f) * 0.20f;
                                    wanderX += driftX;
                                    wanderZ += driftZ;
                                    // 1 at the top of the bolt, 0 at the ground.
                                    const float height = static_cast<float>(y - strikeY) / span;
                                    const float boltX = targetX + wanderX * height;
                                    const float boltZ = targetZ + wanderZ * height;
                                    for (int part = 0; part < 3; ++part) {
                                        spawnDescribedParticle(
                                            "smoke",
                                            Vec3{boltX, static_cast<float>(y) + part * 0.34f,
                                                 boltZ},
                                            Vec3{0.0f, 0.0f, 0.0f}, 0.93f, 0.96f, 1.0f, 0.28f,
                                            0.30f + unit() * 0.12f, 0.0f, 0.0f, 0.0f, false, 0.0f,
                                            0.7f, false, false);
                                    }
                                    if (y % 3 == 0) {
                                        spawnDescribedParticle(
                                            "smoke", Vec3{boltX, static_cast<float>(y), boltZ},
                                            Vec3{0.0f, 0.0f, 0.0f}, 0.55f, 0.66f, 1.0f, 0.80f,
                                            0.22f + unit() * 0.10f, 0.0f, 0.0f, 0.0f, false, 0.0f,
                                            0.7f, false, false);
                                    }
                                }
                            }
                            // Sparks where it hits the ground.
                            for (int spark = 0; spark < 14; ++spark) {
                                const float sparkAngle = unit() * 6.28318530718f;
                                spawnDescribedParticle(
                                    "smoke",
                                    Vec3{static_cast<float>(strikeX) + 0.5f,
                                         static_cast<float>(strikeY) + 0.2f,
                                         static_cast<float>(strikeZ) + 0.5f},
                                    Vec3{std::cos(sparkAngle) * 2.0f, 1.5f + unit() * 2.5f,
                                         std::sin(sparkAngle) * 2.0f},
                                    1.0f, 0.95f, 0.6f, 0.16f, 0.5f + unit() * 0.4f, 6.0f, 0.4f,
                                    8.0f, true, 0.2f, 0.7f, false, false);
                            }
                            // Nearby strikes flash the whole sky more strongly.
                            const float nearness = 1.0f - std::min(1.0f, distance / 60.0f);
                            worldLightningFlash =
                                std::max(worldLightningFlash, 0.55f + 0.45f * nearness);
                            // LIGHTNING_FIRE: the strike tries to set fire to the ground it
                            // hits and to up to three cells around it, like Minecraft.
                            for (int attempt = 0; attempt < 4; ++attempt) {
                                const int spreadX =
                                    attempt == 0 ? 0
                                                 : static_cast<int>(std::floor(unit() * 3.0f)) - 1;
                                const int spreadY =
                                    attempt == 0 ? 0
                                                 : static_cast<int>(std::floor(unit() * 3.0f)) - 1;
                                const int spreadZ =
                                    attempt == 0 ? 0
                                                 : static_cast<int>(std::floor(unit() * 3.0f)) - 1;
                                BlockRayHit fireHit{};
                                fireHit.blockType = Block::Air;
                                fireHit.placement.x = strikeX + spreadX;
                                fireHit.placement.y = strikeY + spreadY;
                                fireHit.placement.z = strikeZ + spreadZ;
                                fireHit.block = fireHit.placement;
                                fires.ignite(world, fireHit);
                            }
                            // LIGHTNING_PLAYER: it only hits the player if nothing is above.
                            if (strikesPlayer &&
                                strikeY <= static_cast<int>(std::floor(eye.y)) + 1) {
                                worldLightningFlash = 1.0f;
                                if (!statusEffects.fireImmune()) {
                                    if (survival.damage(5.0f, inventory))
                                        soundManager.playGlobalSound(MobSound::PlayerHurt);
                                    fireBurnTimer = std::max(fireBurnTimer, 8.0f);
                                }
                            }
                            // WEATHER_SOUND: sound travels slower than light.
                            pendingThunder = distance / 40.0f + 0.05f;
                            pendingThunderGain = 0.6f + 0.4f * nearness;
                        }
                    }
                }
            }
            if (snowing)
                snowAge += deltaTime;
            // SNOWFALL: flakes drift down around the player in cold biomes.
            {
                static float snowTimer = 0.0f;
                snowTimer -= deltaTime;
                if (snowTimer <= 0.0f) {
                    snowTimer = 0.05f;
                    const auto coldBiome = [&](int x, int z) {
                        const BiomeType biome = world.biomeAtWorld(x, z);
                        return biome == BiomeType::SnowyPlains || biome == BiomeType::IceSpikes ||
                               biome == BiomeType::SnowySlopes || biome == BiomeType::Grove ||
                               biome == BiomeType::FrozenPeaks || biome == BiomeType::JaggedPeaks ||
                               biome == BiomeType::FrozenOcean ||
                               biome == BiomeType::DeepFrozenOcean ||
                               biome == BiomeType::FrozenRiver || biome == BiomeType::SnowyTaiga;
                    };
                    if (!weatherRenderer.ready() && snowIntensity > 0.02f &&
                        ambientParticles.particleCount() < 380 &&
                        coldBiome(static_cast<int>(std::floor(eye.x)),
                                  static_cast<int>(std::floor(eye.z)))) {
                        for (int flake = 0; flake < 2; ++flake) {
                            if (unit() > snowIntensity)
                                continue; // SNOW_WEATHER: fade
                            const float x = eye.x + (unit() - 0.5f) * 24.0f;
                            const float z = eye.z + (unit() - 0.5f) * 24.0f;
                            const float y = eye.y + 3.0f + unit() * 7.0f;
                            const int bx = static_cast<int>(std::floor(x));
                            const int bz = static_cast<int>(std::floor(z));
                            if (!coldBiome(bx, bz))
                                continue;
                            bool covered = false; // a block above: no snow under roofs and trees
                            for (int up = 0; up < 18 && !covered; ++up) {
                                covered = isSolidAt(bx, static_cast<int>(std::floor(y)) + up, bz);
                            }
                            if (covered)
                                continue;
                            spawnDescribedParticle("snowflake", Vec3{x, y, z},
                                                   Vec3{0.0f, -1.4f, 0.0f}, 1.0f, 1.0f, 1.0f,
                                                   0.07f + unit() * 0.05f, 9.0f, 0.38f, 0.18f, 1.8f,
                                                   true, 0.0f, 0.7f, true);
                        }
                    }
                }
            }
            // RAIN_WEATHER: use the same changing weather front as snowfall, but
            // render rain instead in warmer biomes. Roofs and leaves shelter the
            // player.
            {
                static float rainTimer = 0.0f;
                rainTimer -= deltaTime;
                if (rainTimer <= 0.0f) {
                    rainTimer = 0.045f;
                    const auto coldBiome = [&](int x, int z) {
                        const BiomeType biome = world.biomeAtWorld(x, z);
                        return biome == BiomeType::SnowyPlains || biome == BiomeType::IceSpikes ||
                               biome == BiomeType::SnowySlopes || biome == BiomeType::Grove ||
                               biome == BiomeType::FrozenPeaks || biome == BiomeType::JaggedPeaks ||
                               biome == BiomeType::FrozenOcean ||
                               biome == BiomeType::DeepFrozenOcean ||
                               biome == BiomeType::FrozenRiver || biome == BiomeType::SnowyTaiga;
                    };
                    const int playerX = static_cast<int>(std::floor(eye.x));
                    const int playerZ = static_cast<int>(std::floor(eye.z));
                    if (!weatherRenderer.ready() && worldWeatherIntensity > 0.03f &&
                        !coldBiome(playerX, playerZ) && ambientParticles.particleCount() < 440) {
                        const int drops = 3 + static_cast<int>(worldWeatherIntensity * 4.0f) +
                                          static_cast<int>(worldThunderIntensity * 4.0f);
                        for (int drop = 0; drop < drops; ++drop) {
                            const float x = eye.x + (unit() - 0.5f) * 22.0f;
                            const float z = eye.z + (unit() - 0.5f) * 22.0f;
                            const float y = eye.y + 3.0f + unit() * 8.0f;
                            const int bx = static_cast<int>(std::floor(x));
                            const int bz = static_cast<int>(std::floor(z));
                            if (coldBiome(bx, bz))
                                continue;
                            bool covered = false;
                            for (int up = 0; up < 18 && !covered; ++up) {
                                covered = isSolidAt(bx, static_cast<int>(std::floor(y)) + up, bz);
                            }
                            if (covered)
                                continue;
                            spawnDescribedParticle(
                                "rain", Vec3{x, y, z}, Vec3{(unit() - 0.5f) * 1.1f, -15.0f, 0.0f},
                                0.70f, 0.82f, 0.94f, 0.18f, 0.8f, 2.0f, 0.08f, 18.0f, true, 0.0f);
                        }
                    }
                }
            }
            // SNOW_WEATHER: after a while of snowfall, layers of snow pile up near
            // the player.
            {
                static float layerTimer = 0.0f;
                layerTimer -= deltaTime;
                if (snowing && snowAge > 20.0f && layerTimer <= 0.0f) {
                    layerTimer = 0.25f;
                    const int x = static_cast<int>(std::floor(eye.x + (unit() - 0.5f) * 40.0f));
                    const int z = static_cast<int>(std::floor(eye.z + (unit() - 0.5f) * 40.0f));
                    const BiomeType layerBiome = world.biomeAtWorld(x, z);
                    const bool layerCold =
                        layerBiome == BiomeType::SnowyPlains ||
                        layerBiome == BiomeType::IceSpikes ||
                        layerBiome == BiomeType::SnowySlopes || layerBiome == BiomeType::Grove ||
                        layerBiome == BiomeType::FrozenPeaks ||
                        layerBiome == BiomeType::JaggedPeaks ||
                        layerBiome == BiomeType::FrozenOcean ||
                        layerBiome == BiomeType::DeepFrozenOcean ||
                        layerBiome == BiomeType::FrozenRiver || layerBiome == BiomeType::SnowyTaiga;
                    if (layerCold) {
                        const int top = static_cast<int>(std::floor(eye.y)) + 14;
                        const int bottom = std::max(1, static_cast<int>(std::floor(eye.y)) - 24);
                        for (int y = top; y >= bottom; --y) {
                            Block block = Block::Air;
                            if (!blockAt(x, y, z, block))
                                break; // chunk not loaded
                            if (block == Block::Air)
                                continue;
                            // the first thing below the sky: snow can rest on it?
                            const bool restsOn =
                                y < top && (block == Block::Snow || block == Block::SnowyGrass ||
                                            block == Block::Ice || block == Block::Stone ||
                                            block == Block::Dirt || block == Block::Grass ||
                                            block == Block::Cobblestone || block == Block::Gravel ||
                                            isLeavesBlock(block));
                            if (restsOn)
                                world.setBlockAtWorld(x, y + 1, z, Block::SnowLayer);
                            break;
                        }
                    }
                }
            }
            fireflyTimer -= deltaTime;
            if (fireflyTimer <= 0.0f) {
                fireflyTimer = 0.20f;
                if (dayNight.isNight() &&
                    ambientParticles.count(AmbientParticleKind::Firefly) < 60 &&
                    ambientParticles.particleCount() < 440) {
                    for (int attempt = 0; attempt < 4; ++attempt) {
                        const int x = static_cast<int>(std::floor(eye.x + (unit() - 0.5f) * 32.0f));
                        const int z = static_cast<int>(std::floor(eye.z + (unit() - 0.5f) * 32.0f));
                        if (world.biomeAtWorld(x, z) != BiomeType::Swamp)
                            continue;

                        const int surface = world.terrainHeightAt(x, z);
                        const int y = surface + 1;
                        Block block = Block::Air;
                        if (!blockAt(x, y, z, block) || block != Block::Air)
                            continue;
                        const float height = static_cast<float>(y) + 0.7f + unit() * 2.8f;
                        Block flightCell = Block::Air;
                        if (!blockAt(x, static_cast<int>(std::floor(height)), z, flightCell) ||
                            flightCell != Block::Air) {
                            continue;
                        }
                        particleEngine.createParticle(
                            AmbientParticleKind::Firefly,
                            Vec3{static_cast<float>(x) + 0.5f, height,
                                 static_cast<float>(z) + 0.5f},
                            Vec3{0.0f, 0.0f, 0.0f}, 0.72f + unit() * 0.20f, 1.0f,
                            0.30f + unit() * 0.18f, 0.28f + unit() * 0.14f, 2.8f + unit() * 1.6f);
                        break;
                    }
                }
            }
            // NAUTILUS: bubbles while it dashes and now and then while it swims.
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::Nautilus)
                    continue;
                Nautilus* nautilus = static_cast<Nautilus*>(entity.get());
                const int bubbles = nautilus->takeBubbles();
                const Vec3 origin = nautilus->bubbleOrigin();
                for (int i = 0; i < bubbles; ++i) {
                    particleEngine.createParticle(
                        AmbientParticleKind::Bubble,
                        Vec3{origin.x + (unit() - 0.5f) * 0.6f, origin.y + (unit() - 0.5f) * 0.5f,
                             origin.z + (unit() - 0.5f) * 0.6f},
                        Vec3{(unit() - 0.5f) * 0.3f, 0.5f + unit() * 0.5f, (unit() - 0.5f) * 0.3f},
                        1.0f, 1.0f, 1.0f, 0.06f + unit() * 0.07f, 1.5f + unit() * 1.5f);
                }
            }
            // BREEDING: hearts above animals in love, and a burst when fed or after a
            // birth.
            for (const auto& breeder : entityManager.entities()) {
                if (breeder->dead || (breeder->loveTimer <= 0.0f && breeder->heartBurst <= 0)) {
                    continue;
                }
                breeder->heartEmitTimer -= deltaTime;
                if (breeder->heartBurst <= 0 && breeder->heartEmitTimer > 0.0f)
                    continue;
                std::uniform_real_distribution<float> breedJitter(-0.3f, 0.3f);
                const int hearts = breeder->heartBurst > 0 ? breeder->heartBurst : 1;
                for (int heart = 0; heart < hearts; ++heart) {
                    spawnDescribedParticle(
                        "heart",
                        Vec3{breeder->position.x + breedJitter(naturalMobSpawnRandom),
                             breeder->position.y + breeder->height + 0.2f +
                                 breedJitter(naturalMobSpawnRandom) * 0.5f,
                             breeder->position.z + breedJitter(naturalMobSpawnRandom)},
                        Vec3{0.0f, 0.5f, 0.0f}, 1.0f, 0.2f, 0.3f, 0.25f, 1.1f, 0.45f, 0.35f, 1.0f,
                        true, 0.0f, 0.7f, false, false);
                }
                breeder->heartBurst = 0;
                breeder->heartEmitTimer = 0.6f;
            }
            particleEngine.update(deltaTime, isWaterAt, isSolidAt, fragmentCollides);
        }

        BlockRayHit target{};
        const bool hasTarget =
            raycastBlocks(world, camera.position, camera.forward(), InteractionDistance, target);
        const bool leftMouseDown = glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_LEFT) == GLFW_PRESS;
        const bool rightMouseDown =
            glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS;
        if (inventoryOpen || craftingOpen) {
            if (leftMouseDown || rightMouseDown)
                worldMouseBlockedUntilRelease = true;
        } else if (!leftMouseDown && !rightMouseDown) {
            worldMouseBlockedUntilRelease = false;
        }
        const bool leftClicked = leftMouseDown && !leftMouseWasDown;
        const bool rightClicked = rightMouseDown && !rightMouseWasDown;
        // STONECUTTER_SCROLL: the mouse wheel and the scroll bar of the stonecutter
        // screen.
        static bool stonecutterScrolling = false;
        if (stonecutterOpen) {
            double scrollCursorX = 0.0;
            double scrollCursorY = 0.0;
            glfwGetCursorPos(window, &scrollCursorX, &scrollCursorY);
            int scrollFramebufferWidth = 0;
            int scrollFramebufferHeight = 0;
            glfwGetFramebufferSize(window, &scrollFramebufferWidth, &scrollFramebufferHeight);
            int scrollWindowWidth = 0;
            int scrollWindowHeight = 0;
            glfwGetWindowSize(window, &scrollWindowWidth, &scrollWindowHeight);
            if (scrollWindowWidth > 0 && scrollWindowHeight > 0) {
                scrollCursorX *= static_cast<double>(scrollFramebufferWidth) / scrollWindowWidth;
                scrollCursorY *= static_cast<double>(scrollFramebufferHeight) / scrollWindowHeight;
            }
            if (stonecutterWheelRows != 0) {
                if (loomScreen) { // LOOM
                    const int rows =
                        (static_cast<int>(
                             loomPatterns(
                                 chests.open(stonecutterX, stonecutterY, stonecutterZ).slots[2])
                                 .size()) +
                         3) /
                        4;
                    loomScroll =
                        std::clamp(loomScroll + stonecutterWheelRows, 0, std::max(0, rows - 4));
                } else
                    inventoryUI.scrollStonecutter(stonecutterWheelRows);
                stonecutterWheelRows = 0;
            }
            if (leftClicked &&
                inventoryUI.stonecutterScrollerAt(scrollFramebufferWidth, scrollFramebufferHeight,
                                                  scrollCursorX, scrollCursorY)) {
                stonecutterScrolling = true;
            }
            if (!leftMouseDown)
                stonecutterScrolling = false;
            if (stonecutterScrolling) {
                inventoryUI.dragStonecutterScroll(scrollFramebufferWidth, scrollFramebufferHeight,
                                                  scrollCursorY);
            }
        } else {
            stonecutterScrolling = false;
            stonecutterWheelRows = 0;
        }

        // VILLAGER_TRADES: close the trading screen when the villager is gone or too far away,
        // and handle the mouse wheel and the scroll bar of the offer list.
        static bool merchantScrolling = false;
        if (merchantOpen) {
            bool villagerHere = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity.get() == merchantVillager && !entity->dying && !entity->dead) {
                    villagerHere = true;
                    break;
                }
            }
            if (villagerHere) {
                const Vec3 playerNow = player.position();
                const float awayX = merchantVillager->position.x - playerNow.x;
                const float awayY = merchantVillager->position.y - playerNow.y;
                const float awayZ = merchantVillager->position.z - playerNow.z;
                if (awayX * awayX + awayY * awayY + awayZ * awayZ > 64.0f)
                    villagerHere = false;
            }
            if (!villagerHere) {
                if (merchantVillager != nullptr) {
                    bool stillListed = false;
                    for (const auto& entity : entityManager.entities()) {
                        if (entity.get() == merchantVillager)
                            stillListed = true;
                    }
                    if (!stillListed)
                        merchantVillager = nullptr; // already gone
                }
                merchantScrolling = false;
                closeScreens();
            } else {
                double tradeCursorX = 0.0;
                double tradeCursorY = 0.0;
                glfwGetCursorPos(window, &tradeCursorX, &tradeCursorY);
                int tradeFramebufferWidth = 0;
                int tradeFramebufferHeight = 0;
                glfwGetFramebufferSize(window, &tradeFramebufferWidth, &tradeFramebufferHeight);
                int tradeWindowWidth = 0;
                int tradeWindowHeight = 0;
                glfwGetWindowSize(window, &tradeWindowWidth, &tradeWindowHeight);
                if (tradeWindowWidth > 0 && tradeWindowHeight > 0) {
                    tradeCursorX *= static_cast<double>(tradeFramebufferWidth) / tradeWindowWidth;
                    tradeCursorY *= static_cast<double>(tradeFramebufferHeight) / tradeWindowHeight;
                }
                if (merchantWheelRows != 0) {
                    tradeMenu.scrollBy(merchantWheelRows);
                    merchantWheelRows = 0;
                }
                if (leftClicked && inventoryUI.merchantScrollerAt(
                                       tradeFramebufferWidth, tradeFramebufferHeight, tradeCursorX,
                                       tradeCursorY, tradeMenu.offerCount())) {
                    merchantScrolling = true;
                }
                if (!leftMouseDown)
                    merchantScrolling = false;
                if (merchantScrolling) {
                    tradeMenu.scroll = inventoryUI.merchantScrollFromCursor(
                        tradeFramebufferWidth, tradeFramebufferHeight, tradeCursorY,
                        tradeMenu.offerCount());
                }
            }
        } else {
            merchantScrolling = false;
            merchantWheelRows = 0;
        }

        Entity* meleeTarget = nullptr;
        float meleeDistance = 0.0f;
        const bool combatEnabled =
            !inventoryOpen && !craftingOpen && !signEditorOpen && !worldMouseBlockedUntilRelease;
        // SPEARS: a spear reaches 1.5 blocks further than any other weapon.
        const ItemStack& meleeReachStack = inventory.selectedStack();
        const float meleeReach =
            meleeReachStack.isTool() && isSpearTool(meleeReachStack.tool) ? 4.5f : 3.0f;
        bool mobInFront =
            combatEnabled && entityManager.raycast(camera.position, camera.forward(), meleeReach,
                                                   meleeTarget, meleeDistance);
        if (mobInFront && hasTarget && target.distance < meleeDistance) {
            mobInFront = false;
        }
        if (mobInFront && leftClicked) {
            const auto unit = [&ambientParticles]() { return ambientParticles.random01(); };
            float dx = meleeTarget->position.x - player.position().x;
            float dz = meleeTarget->position.z - player.position().z;
            const float length = std::sqrt(dx * dx + dz * dz);
            if (length > 0.0001f) {
                dx /= length;
                dz /= length;
            }
            const ItemStack& heldItem = inventory.selectedStack();
            const ToolType heldTool = heldItem.isTool() ? heldItem.tool : ToolType::None;
            const Vec3 playerVelocity = player.velocity();
            // JAVA_PLAYER: the charge of the attack, 0..1 (Player.getAttackStrengthScale)
            const float attackPeriod = std::max(0.05f, toolAttackCooldown(heldTool));
            const float strength = std::clamp(
                (attackPeriod - meleeCooldown + 0.025f) / attackPeriod, 0.0f, 1.0f);
            const bool fullStrength = strength > 0.9f;
            const bool sprintHit = player.isSprinting() && fullStrength;
            const bool criticalHit = fullStrength && !player.isGrounded() &&
                                     playerVelocity.y < 0.0f && !player.inWater() &&
                                     riddenNautilus == nullptr && !player.isSprinting();
            if (criticalHit) { // CRIT_FX
                const Vec3 hitCenter{meleeTarget->position.x,
                                     meleeTarget->position.y + meleeTarget->height * 0.6f,
                                     meleeTarget->position.z};
                for (int particle = 0; particle < 48; ++particle) { // JAVA_PARTICLES
                    const Vec3 aim{unit() * 2.0f - 1.0f, unit() * 2.0f - 1.0f,
                                   unit() * 2.0f - 1.0f};
                    if (dot(aim, aim) > 1.0f)
                        continue; // Java skips the tries outside the sphere
                    // x/z: a quarter of the width, y: a quarter of the height from the middle
                    const Vec3 at{meleeTarget->position.x + aim.x * 0.25f * meleeTarget->width,
                                  meleeTarget->position.y +
                                      meleeTarget->height * (0.5f + aim.y * 0.25f),
                                  meleeTarget->position.z + aim.z * 0.25f * meleeTarget->width};
                    const float grey = 0.6f + unit() * 0.3f;
                    const float ticks = std::floor(6.0f / (unit() * 0.8f + 0.6f));
                    spawnDescribedParticle("crit", at,
                                           Vec3{aim.x * 8.0f, (aim.y + 0.2f) * 8.0f, aim.z * 8.0f},
                                           grey * 1.0f, grey * 1.0f, grey,
                                           0.15f + unit() * 0.15f, ticks / 20.0f, 8.0f, 7.13f,
                                           0.0f, false, 0.0f, 0.7f, false, false,
                                           -static_cast<float>(particle / 16) * 0.05f);
                }
            }
            bool enchantedWeaponHit = false;
            for (int level : heldItem.extraEnchantments)
                enchantedWeaponHit = enchantedWeaponHit || level > 0;
            if (enchantedWeaponHit) {
                const Vec3 hitCenter{meleeTarget->position.x,
                                     meleeTarget->position.y + meleeTarget->height * 0.55f,
                                     meleeTarget->position.z};
                for (int particle = 0; particle < 48; ++particle) { // JAVA_PARTICLES
                    const Vec3 aim{unit() * 2.0f - 1.0f, unit() * 2.0f - 1.0f,
                                   unit() * 2.0f - 1.0f};
                    if (dot(aim, aim) > 1.0f)
                        continue; // Java skips the tries outside the sphere
                    // x/z: a quarter of the width, y: a quarter of the height from the middle
                    const Vec3 at{meleeTarget->position.x + aim.x * 0.25f * meleeTarget->width,
                                  meleeTarget->position.y +
                                      meleeTarget->height * (0.5f + aim.y * 0.25f),
                                  meleeTarget->position.z + aim.z * 0.25f * meleeTarget->width};
                    const float grey = 0.6f + unit() * 0.3f;
                    const float ticks = std::floor(6.0f / (unit() * 0.8f + 0.6f));
                    spawnDescribedParticle("enchanted_hit", at,
                                           Vec3{aim.x * 8.0f, (aim.y + 0.2f) * 8.0f, aim.z * 8.0f},
                                           grey * 0.3f, grey * 0.8f, grey,
                                           0.15f + unit() * 0.15f, ticks / 20.0f, 8.0f, 7.13f,
                                           0.0f, false, 0.0f, 0.7f, false, false,
                                           -static_cast<float>(particle / 16) * 0.05f);
                }
            }
            // ENCHANT_EFFECTS: Sharpness adds 0.5 * level + 0.5 damage after the
            // critical multiplier; Knockback adds 5 horizontal speed per level (0.5
            // strength in the game; a normal hit is about 4 here).
            const ItemStack& enchantedWeapon = inventory.selectedStack();
            const int sharpnessLevel =
                enchantedWeapon.isTool()
                    ? enchantedWeapon.extraEnchantments[enchantmentIndex(EnchantmentId::Sharpness)]
                    : 0;
            const int knockbackLevel =
                enchantedWeapon.isTool()
                    ? enchantedWeapon.extraEnchantments[enchantmentIndex(EnchantmentId::Knockback)]
                    : 0;
            const float damage =
                std::max(0.0f,
                         toolAttackDamage(heldTool, meleeTarget->mobType()) -
                             statusEffects.weaknessPenalty() +
                             statusEffects.strengthBonus()) // FERMENTED_SPIDER_EYE: Weakness, REDSTONE_STRENGTH_POTION: Strength
                    * (0.2f + 0.8f * strength * strength) * (criticalHit ? 1.5f : 1.0f)
                + (sharpnessLevel > 0 ? 0.5f * static_cast<float>(sharpnessLevel) + 0.5f : 0.0f) * strength;
            const float knockbackPower =
                toolKnockback(heldTool) + 5.0f * static_cast<float>(knockbackLevel) +
                (sprintHit ? 5.0f : 0.0f);
            const int fireAspectLevel =
                enchantedWeapon.isTool() // ENCHANT_FIRE
                    ? enchantedWeapon.extraEnchantments[enchantmentIndex(EnchantmentId::FireAspect)]
                    : 0;
            // SWEEP_FX: a sword hit that is not critical, on the ground, not
            // sprinting.
            const bool heldSword =
                heldTool == ToolType::IronSword || heldTool == ToolType::DiamondSword ||
                heldTool == ToolType::GoldSword || heldTool == ToolType::WoodenSword ||
                heldTool == ToolType::StoneSword || heldTool == ToolType::CopperSword ||
                heldTool == ToolType::NetheriteSword;
            const bool sweepAttack = heldSword && !criticalHit && player.isGrounded() &&
                                     fullStrength && !player.isSprinting() && !player.inWater();
            soundManager.playGlobalSound(criticalHit   ? MobSound::PlayerAttackCritical
                                         : sweepAttack ? MobSound::PlayerAttackSweep // SWEEP_FX
                                         : sprintHit ? MobSound::PlayerAttackKnockback
                                         : heldTool == ToolType::None
                                             ? MobSound::PlayerHit
                                             : MobSound::PlayerAttackStrong);

            if (damage > 2.0f) { // DAMAGE_FX: one broken heart per 2 damage, like vanilla
                spawnDamageIndicators(Vec3{meleeTarget->position.x,
                                           meleeTarget->position.y + meleeTarget->height * 0.5f,
                                           meleeTarget->position.z},
                                      static_cast<int>(damage * 0.5f));
            }
            meleeTarget->hurt(damage, {dx * knockbackPower, 2.0f, dz * knockbackPower}, true);
            if (fireAspectLevel > 0) { // ENCHANT_FIRE: 4 s of fire per level, 1 damage per second
                meleeTarget->ignite(4.0f * static_cast<float>(fireAspectLevel));
            }
            if (sweepAttack) { // SWEEP_FX
                // Vanilla: the other creatures close to the target (1 block sideways,
                // 0.25 up or down) and within 3 blocks of the player take 1 damage and
                // a small push.
                const Vec3 sweepFeet = player.position();
                for (const auto& other : entityManager.entities()) {
                    Entity* victim = other.get();
                    if (victim == meleeTarget || victim->dying || victim->dead ||
                        victim->mobType() == MobType::LlamaSpit ||
                        victim->mobType() == MobType::Arrow // SKELETON
                        || victim == riddenNautilus)
                        continue;
                    const float reach = (victim->width + meleeTarget->width) * 0.5f + 1.0f;
                    if (std::fabs(victim->position.x - meleeTarget->position.x) > reach ||
                        std::fabs(victim->position.z - meleeTarget->position.z) > reach)
                        continue;
                    if (victim->position.y >
                            meleeTarget->position.y + meleeTarget->height + 0.25f ||
                        victim->position.y + victim->height < meleeTarget->position.y - 0.25f)
                        continue;
                    const float awayX = victim->position.x - sweepFeet.x;
                    const float awayY = victim->position.y - sweepFeet.y;
                    const float awayZ = victim->position.z - sweepFeet.z;
                    if (awayX * awayX + awayY * awayY + awayZ * awayZ >= 9.0f)
                        continue;
                    const float awayLength = std::sqrt(awayX * awayX + awayZ * awayZ);
                    const float pushX = awayLength > 0.0001f ? awayX / awayLength : 0.0f;
                    const float pushZ = awayLength > 0.0001f ? awayZ / awayLength : 0.0f;
                    victim->hurt(1.0f, {pushX * knockbackPower, 2.0f, pushZ * knockbackPower},
                                 true);
                }
                // The arc: 1 block in front of the player, at chest height.
                const Vec3 sweepLook = camera.forward();
                const float sweepLookLength =
                    std::sqrt(sweepLook.x * sweepLook.x + sweepLook.z * sweepLook.z);
                const float sweepForwardX =
                    sweepLookLength > 0.0001f ? sweepLook.x / sweepLookLength : 0.0f;
                const float sweepForwardZ =
                    sweepLookLength > 0.0001f ? sweepLook.z / sweepLookLength : 1.0f;
                spawnDescribedParticle("sweep_attack",
                                       Vec3{sweepFeet.x + sweepForwardX, sweepFeet.y + 0.9f,
                                            sweepFeet.z + sweepForwardZ},
                                       Vec3{0.0f, 0.0f, 0.0f}, 0.8f, 0.8f, 0.8f, 2.0f, 0.2f, 0.0f,
                                       0.0f, 0.0f, false, 0.0f, 0.7f, false);
            }
            survival.addExhaustion(0.1f);

            const int durabilityLoss = toolDurabilityLossOnHit(heldTool);
            if (durabilityLoss > 0) {
                inventory.damageTool(Inventory::MainSlotCount + inventory.selectedHotbar(),
                                     heldTool, durabilityLoss);
            }

            meleeCooldown = toolAttackCooldown(heldTool);
            if (sprintHit || knockbackLevel > 0)
                player.stopSprinting(); // JAVA_PLAYER
            lastHitMob = meleeTarget;
            lastHitWasZombie =
                meleeTarget->mobType() == MobType::Pillager || // PILLAGER
                meleeTarget->mobType() == MobType::Zombie ||
                meleeTarget->mobType() == MobType::Skeleton    // SKELETON: 5 xp like the zombie
                || meleeTarget->mobType() == MobType::Enderman // REDSTONE_ENDERMAN
                || meleeTarget->mobType() == MobType::Phantom  // REDSTONE_PHANTOM
                || meleeTarget->mobType() == MobType::Witch    // REDSTONE_WITCH
                || meleeTarget->mobType() == MobType::Creeper;
            lastHitTime = glfwGetTime();
        }
        // WANDERING_TRADER: flees zombies and illagers; his llamas spit when he is attacked.
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() != MobType::WanderingTrader || entity->dying || entity->dead)
                continue;
            auto* trader = static_cast<WanderingTrader*>(entity.get());
            const bool attacked = trader->takeAttacked();
            for (const auto& other : entityManager.entities()) {
                if (attacked && other->leashHolder == trader &&
                    other->mobType() == MobType::Llama)
                    static_cast<Llama*>(other.get())->defend();
                float range = 0.0f;
                if (other->mobType() == MobType::Zombie || other->mobType() == MobType::Vex)
                    range = 8.0f;
                else if (other->mobType() == MobType::Pillager)
                    range = 15.0f;
                const float dx = other->position.x - trader->position.x;
                const float dz = other->position.z - trader->position.z;
                if (range > 0.0f && !other->dying && !other->dead &&
                    dx * dx + dz * dz < range * range)
                    trader->flee(other->position);
            }
        }
        // ITEM_FRAME: a hit takes the item out, then the frame; so does losing its block.
        {
            bool changed = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::ItemFrame || entity->dead)
                    continue;
                auto* frame = static_cast<ItemFrame*>(entity.get());
                if (!frame->hitByPlayer && !frame->supportGone)
                    continue;
                const Vec3 spot{frame->position.x + frame->face[0] * 0.2f, frame->position.y,
                                frame->position.z + frame->face[2] * 0.2f};
                const bool hadItem = !frame->item.empty();
                if (hadItem) {
                    (void)droppedItems.spawnStack(frame->item, spot, Vec3{0.0f, 1.0f, 0.0f}, false,
                                                  0.0f, 0.5f);
                    frame->item = ItemStack{};
                    soundManager.playGlobalSound(MobSound::FrameRemoveItem);
                }
                if (!hadItem || frame->supportGone) {
                    (void)droppedItems.spawnCraftStack(CraftItem::ItemFrame, 1, spot);
                    frame->dead = true;
                    soundManager.playGlobalSound(MobSound::FrameBreak);
                }
                frame->hitByPlayer = false;
                if (lastHitMob == frame)
                    lastHitMob = nullptr; // no experience for furniture
                changed = true;
            }
            if (changed)
                ItemFrame::saveAll(worldDirectory, entityManager);
        }
        // LEADS: pull the leashed mobs, drop the ropes that broke.
        {
            std::vector<Vec3> brokenLeads;
            leads::update(world, entityManager, player.position(), deltaTime, brokenLeads);
            for (const Vec3& spot : brokenLeads)
                (void)droppedItems.spawnCraftStack(CraftItem::Lead, 1, spot);
        }
        // ARMOR_STAND: a broken stand drops itself and what it wears.
        {
            bool removed = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::ArmorStand || entity->dead ||
                    !static_cast<ArmorStand*>(entity.get())->broken)
                    continue;
                auto* stand = static_cast<ArmorStand*>(entity.get());
                const Vec3 spot{stand->position.x, stand->position.y + 1.0f, stand->position.z};
                (void)droppedItems.spawnCraftStack(CraftItem::ArmorStand, 1, spot);
                for (const ItemStack& piece : stand->armor) {
                    if (!piece.empty())
                        (void)droppedItems.spawnStack(piece, spot, Vec3{0.0f, 2.0f, 0.0f}, false,
                                                      0.0f, 0.5f);
                }
                if (!stand->handItem.empty())
                    (void)droppedItems.spawnStack(stand->handItem, spot, Vec3{0.0f, 2.0f, 0.0f},
                                                  false, 0.0f, 0.5f);
                soundManager.playMobSound(MobSound::ArmorStandBreak, spot, camera.position,
                                          camera.yaw);
                stand->dead = true;
                removed = true;
                if (lastHitMob == stand)
                    lastHitMob = nullptr; // no experience for furniture
            }
            if (removed)
                ArmorStand::saveAll(worldDirectory, entityManager);
        }
        if (lastHitMob != nullptr) {
            // A mob we hit that is gone from the world was killed: give experience.
            bool stillThere = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity.get() == lastHitMob) {
                    stillThere = true;
                    break;
                }
            }
            const double sinceHit = glfwGetTime() - lastHitTime;
            if (!stillThere) {
                if (sinceHit < 6.0) {
                    const int experience =
                        lastHitWasZombie ? 5 : 1 + static_cast<int>(naturalMobSpawnRandom() % 3U);
                    survival.addExperience(experience, inventory);
                    soundManager.playGlobalSound(MobSound::ExperiencePickup);
                }
                lastHitMob = nullptr;
            } else if (sinceHit >= 6.0) {
                lastHitMob = nullptr;
            }
        }
        // SPIDER_LOOT: a spider that starts dying drops 0-2 string, and when you
        // killed it a spider eye one time in three. The spiders already handled are
        // remembered so a dying spider does not drop again every frame.
        {
            static std::unordered_set<const Entity*> spidersHandled;
            std::unordered_set<const Entity*> spidersNow;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::Spider &&
                    entity->mobType() != MobType::CaveSpider) // CAVE_SPIDER: same loot
                    continue;
                spidersNow.insert(entity.get());
                if (!(entity->dying || entity->dead))
                    continue;
                if (!spidersHandled.insert(entity.get()).second)
                    continue;
                const bool killedByPlayer =
                    entity.get() == lastHitMob && glfwGetTime() - lastHitTime < 6.0;
                const int stringCount = static_cast<int>(naturalMobSpawnRandom() % 3U);
                if (stringCount > 0) {
                    ItemStack lootString;
                    lootString.craftItem = CraftItem::String;
                    lootString.count = stringCount;
                    entity->pendingDrops.push_back(lootString);
                }
                if (killedByPlayer && naturalMobSpawnRandom() % 3U == 0U) {
                    ItemStack lootEye;
                    lootEye.craftItem = CraftItem::SpiderEye;
                    lootEye.count = 1;
                    entity->pendingDrops.push_back(lootEye);
                }
            }
            for (auto handled = spidersHandled.begin(); handled != spidersHandled.end();) {
                handled = spidersNow.count(*handled) != 0 ? std::next(handled)
                                                          : spidersHandled.erase(handled);
            }
        }
        for (const auto& entity : entityManager.entities()) {
            // LOOTING: 0..level extra of each stackable drop of a mob you are killing
            const ItemStack& lootWeapon = inventory.selectedStack();
            const int looting =
                lootWeapon.isTool() && entity.get() == lastHitMob &&
                        (entity->dying || entity->dead) && glfwGetTime() - lastHitTime < 6.0
                    ? lootWeapon.extraEnchantments[enchantmentIndex(EnchantmentId::Looting)]
                    : 0;
            for (ItemStack drop : entity->pendingDrops) {
                if (looting > 0 && !drop.isTool() && !drop.isArmor() &&
                    drop.craftItem != CraftItem::Saddle)
                    drop.count += static_cast<int>(naturalMobSpawnRandom() %
                                                   static_cast<unsigned>(looting + 1));
                if (!droppedItems.spawnCraftStack(
                        drop.craftItem, drop.count,
                        {entity->position.x, entity->position.y + 0.45f, entity->position.z})) {
                    std::cerr << "Could not spawn dropped food item\n";
                }
            }
            entity->pendingDrops.clear();
        }
        const bool carriedWasEmpty = carried.empty();
        DragSlot clickedDragSlot;
        bool dragStartedThisFrame = false;
        const auto canStartStackDrag = [&](const ItemStack& target) {
            return leftClicked && !carriedWasEmpty && carried.count > 1 && !carried.isTool() &&
                   !carried.isArmor() &&
                   (target.empty() ||
                    (stacksMerge(target, carried) && target.count < itemStackLimit(target)));
        };
        if ((inventoryOpen || craftingOpen) && (leftClicked || rightClicked)) {
            double cursorX = 0.0;
            double cursorY = 0.0;
            glfwGetCursorPos(window, &cursorX, &cursorY);
            int framebufferWidth = 0;
            int framebufferHeight = 0;
            glfwGetFramebufferSize(window, &framebufferWidth, &framebufferHeight);
            int windowWidth = 0;
            int windowHeight = 0;
            glfwGetWindowSize(window, &windowWidth, &windowHeight);
            if (windowWidth > 0 && windowHeight > 0) {
                cursorX *= static_cast<double>(framebufferWidth) / windowWidth;
                cursorY *= static_cast<double>(framebufferHeight) / windowHeight;
            }
            const bool shiftDown = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS ||
                                   glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) == GLFW_PRESS;
            if (merchantOpen) { // VILLAGER_TRADES
                const int invSlot = inventoryUI.merchantInventorySlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY);
                const int paymentSlot = inventoryUI.merchantTradeSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY);
                const int offerIndex =
                    inventoryUI.merchantOfferAt(framebufferWidth, framebufferHeight, cursorX,
                                                cursorY, tradeMenu.offerCount(), tradeMenu.scroll);
                if (invSlot >= 0) {
                    const std::size_t slotIndex = static_cast<std::size_t>(invSlot);
                    if (shiftDown) {
                        inventory.quickMove(slotIndex);
                    } else if (leftClicked) {
                        inventory.moveCarried(slotIndex, carried);
                    } else {
                        inventory.moveCarriedSplit(slotIndex, carried);
                    }
                } else if (paymentSlot == 2) {
                    bool failedTrade = false;
                    const int completedTrades =
                        tradeMenu.clickResult(carried, shiftDown, inventory, &failedTrade);
                    if (completedTrades > 0)
                        {
                        spawnVillagerTradeMood(dynamic_cast<Villager*>(merchantVillager), "happy_villager");
                        if (dynamic_cast<WanderingTrader*>(merchantVillager) != nullptr)
                            soundManager.playGlobalSound(MobSound::TraderYes);
                    }
                    else if (failedTrade)
                        {
                        spawnVillagerTradeMood(dynamic_cast<Villager*>(merchantVillager), "angry_villager");
                        if (dynamic_cast<WanderingTrader*>(merchantVillager) != nullptr)
                            soundManager.playGlobalSound(MobSound::TraderNo);
                    }
                } else if (paymentSlot >= 0) {
                    tradeMenu.clickPayment(paymentSlot, carried, leftClicked, shiftDown, inventory);
                } else if (offerIndex >= 0) {
                    if (leftClicked)
                        tradeMenu.selectOffer(offerIndex, inventory);
                } else if (!carried.empty() &&
                           !inventoryUI.merchantPanelContains(framebufferWidth, framebufferHeight,
                                                              cursorX, cursorY)) {
                    ItemStack thrown = carried;
                    if (rightClicked && thrown.count > 1)
                        thrown.count = 1;
                    if (dropStack(thrown)) {
                        carried.count -= thrown.count;
                        if (carried.count <= 0)
                            carried = ItemStack{};
                    }
                }
                lastSlotClickIndex = -1;
            } else if (chestOpen) {
                ChestState& chest = chests.open(chestX, chestY, chestZ);
                const int chestSlot =
                    inventoryUI.chestSlotAt(framebufferWidth, framebufferHeight, cursorX, cursorY);
                const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight, cursorX,
                                                    cursorY, true, false);
                if (chestSlot >= 0) {
                    const std::size_t chestIndex = static_cast<std::size_t>(chestSlot);
                    if (!shiftDown &&
                        !(hopperScreenOpen && inventoryUI.crafterScreen() && rightClicked) &&
                        (carriedWasEmpty || canStartStackDrag(chest.slots[chestIndex]))) {
                        clickedDragSlot = {DragSlotKind::Chest, chestSlot};
                    }
                    if (shiftDown)
                        chestQuickMoveOut(chest, chestIndex, inventory);
                    else if (hopperScreenOpen && inventoryUI.crafterScreen() && rightClicked &&
                             carriedWasEmpty && chestIndex < DispenserSlotCount) {
                        chest.crafterDisabledSlots ^= static_cast<std::uint16_t>(1U << chestIndex);
                    } else if (carriedWasEmpty) {
                        chestClick(chest, chestIndex, leftClicked, carried);
                    }
                } else if (slot >= 0) {
                    const std::size_t index = static_cast<std::size_t>(slot);
                    if (!shiftDown &&
                        (carriedWasEmpty || canStartStackDrag(inventory.slot(index)))) {
                        clickedDragSlot = {DragSlotKind::Inventory, slot};
                    }
                    if (shiftDown) {
                        if (hopperScreenOpen) { // HOPPER_UI
                            if (inventoryUI.crafterScreen())
                                crafterQuickMoveIn(chest, inventory, index);
                            else if (inventoryUI.dispenserScreen())
                                dispenserQuickMoveIn(chest, inventory,
                                                     index); // REDSTONE_DISPENSER_UI
                            else
                                hopperQuickMoveIn(chest, inventory, index);
                        } else
                            chestQuickMoveIn(chest, inventory, index);
                    } else if (!carriedWasEmpty && clickedDragSlot.kind != DragSlotKind::None) {
                        // Keep the carried stack intact until the drag is released.
                    } else if (leftClicked) {
                        inventory.moveCarried(index, carried);
                    } else {
                        inventory.moveCarriedSplit(index, carried);
                    }
                } else if (!carried.empty() &&
                           !inventoryUI.panelContains(framebufferWidth, framebufferHeight, cursorX,
                                                      cursorY, false)) {
                    ItemStack thrown = carried;
                    if (rightClicked && thrown.count > 1)
                        thrown.count = 1;
                    if (dropStack(thrown)) {
                        carried.count -= thrown.count;
                        if (carried.count <= 0)
                            carried = {};
                    }
                }
                lastSlotClickIndex = -1;
            } else if (furnaceOpen) {
                FurnaceState& furnace = furnaces.open(furnaceX, furnaceY, furnaceZ);
                const int furnaceSlot = inventoryUI.furnaceSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY);
                const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight, cursorX,
                                                    cursorY, true, false);
                if (furnaceSlot >= 0) {
                    ItemStack* target =
                        furnaceSlot == static_cast<int>(FurnaceSlot::Input)  ? &furnace.input
                        : furnaceSlot == static_cast<int>(FurnaceSlot::Fuel) ? &furnace.fuel
                                                                             : nullptr;
                    const bool acceptsDrag =
                        target != nullptr &&
                        (furnaceSlot == static_cast<int>(FurnaceSlot::Input)
                             ? furnaceCanSmelt(carried, furnaceScreenBlock)
                             : furnaceFuelSeconds(carried) > 0.0f) &&
                        (target->empty() || (stacksMerge(*target, carried) &&
                                             target->count < itemStackLimit(*target)));
                    if (target != nullptr && !shiftDown &&
                        (carriedWasEmpty || (acceptsDrag && canStartStackDrag(*target)))) {
                        clickedDragSlot = {DragSlotKind::Furnace, furnaceSlot};
                    }
                    if (shiftDown)
                        furnaceQuickMoveOut(furnace, furnaceSlot, inventory);
                    else if (!carriedWasEmpty && acceptsDrag && leftClicked) {
                        // The drag handler distributes the stack when the button is
                        // released.
                    } else {
                        furnaceClick(furnace, furnaceSlot, leftClicked, carried,
                                     furnaceScreenBlock);
                    }
                } else if (slot >= 0) {
                    const std::size_t index = static_cast<std::size_t>(slot);
                    if (!shiftDown &&
                        (carriedWasEmpty || canStartStackDrag(inventory.slot(index)))) {
                        clickedDragSlot = {DragSlotKind::Inventory, slot};
                    }
                    if (shiftDown) {
                        if (!furnaceQuickMoveIn(furnace, inventory, index, furnaceScreenBlock)) {
                            inventory.quickMove(index);
                        }
                    } else if (!carriedWasEmpty && clickedDragSlot.kind != DragSlotKind::None) {
                        // Keep the carried stack intact until the drag is released.
                    } else if (leftClicked) {
                        inventory.moveCarried(index, carried);
                    } else {
                        inventory.moveCarriedSplit(index, carried);
                    }
                } else if (!carried.empty() &&
                           !inventoryUI.panelContains(framebufferWidth, framebufferHeight, cursorX,
                                                      cursorY, false)) {
                    ItemStack thrown = carried;
                    if (rightClicked && thrown.count > 1)
                        thrown.count = 1;
                    if (dropStack(thrown)) {
                        carried.count -= thrown.count;
                        if (carried.count <= 0)
                            carried = {};
                    }
                }
                lastSlotClickIndex = -1;
            } else if (brewingStandOpen) {
                ChestState& stand = chests.open(brewingStandX, brewingStandY, brewingStandZ);
                const int standSlot = inventoryUI.brewingStandSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY);
                const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight, cursorX,
                                                    cursorY, true, false);
                if (standSlot >= 0) {
                    const ItemStack& target = stand.slots[static_cast<std::size_t>(standSlot)];
                    const bool accepts =
                        brewingSlotAccepts(standSlot, carried) &&
                        (target.empty() || (standSlot == 3 && stacksMerge(target, carried) &&
                                            target.count < itemStackLimit(target)));
                    if (!shiftDown && (carriedWasEmpty || (accepts && canStartStackDrag(target)))) {
                        clickedDragSlot = {DragSlotKind::BrewingStand, standSlot};
                    }
                    if (shiftDown)
                        chestQuickMoveOut(stand, static_cast<std::size_t>(standSlot), inventory);
                    else if (!carriedWasEmpty && accepts && leftClicked &&
                             canStartStackDrag(target)) {
                        // Stack drag distributes bottles across empty bottle slots.
                    } else {
                        brewingClick(stand, standSlot, leftClicked);
                    }
                } else if (slot >= 0) {
                    const std::size_t index = static_cast<std::size_t>(slot);
                    if (!shiftDown &&
                        (carriedWasEmpty || canStartStackDrag(inventory.slot(index)))) {
                        clickedDragSlot = {DragSlotKind::Inventory, slot};
                    }
                    if (shiftDown) {
                        if (!brewingQuickMoveIn(stand, index))
                            inventory.quickMove(index);
                    } else if (!carriedWasEmpty && clickedDragSlot.kind != DragSlotKind::None) {
                        // Keep the carried stack intact until the drag is released.
                    } else if (leftClicked) {
                        inventory.moveCarried(index, carried);
                    } else {
                        inventory.moveCarriedSplit(index, carried);
                    }
                } else if (!carried.empty() &&
                           !inventoryUI.panelContains(framebufferWidth, framebufferHeight, cursorX,
                                                      cursorY, false)) {
                    ItemStack thrown = carried;
                    if (rightClicked && thrown.count > 1)
                        thrown.count = 1;
                    if (dropStack(thrown)) {
                        carried.count -= thrown.count;
                        if (carried.count <= 0)
                            carried = {};
                    }
                }
                lastSlotClickIndex = -1;
            } else if (stonecutterOpen) {
                ChestState& stonecutter = chests.open(stonecutterX, stonecutterY, stonecutterZ);
                ChestState& table = stonecutter; // CARTOGRAPHY
                ItemStack& input = stonecutter.slots[0];
                const int recipeCount =
                    !input.empty() && !input.isTool() && !input.isArmor() && !input.isCraftItem()
                        ? stonecutterRecipeCount(input.type)
                        : 0;
                const bool hasStoneInput = recipeCount > 0;
                if (!hasStoneInput)
                    selectedStonecutterRecipe = -1;
                else if (selectedStonecutterRecipe < 0 ||
                         selectedStonecutterRecipe >= recipeCount) {
                    selectedStonecutterRecipe = 0;
                }
                int stationSlot = inventoryUI.stonecutterSlotAt(framebufferWidth, framebufferHeight,
                                                                cursorX, cursorY, hasStoneInput);
                if (enchantingScreen) { // ENCHANTING: item, lapis, and offer slots
                    const int enchantSlot = inventoryUI.enchantingTableSlotAt(
                        framebufferWidth, framebufferHeight, cursorX, cursorY);
                    stationSlot = enchantSlot >= 0 ? 99 : -1;
                    if (enchantSlot == 0 || enchantSlot == 1) {
                        ItemStack& target = table.slots[enchantSlot];
                        const auto accepted = [enchantSlot](const ItemStack& stack) {
                            if (enchantSlot == 1) {
                                return stack.isCraftItem() &&
                                       stack.craftItem == CraftItem::LapisLazuli;
                            }
                            return stack.isTool() || stack.isArmor() ||
                                   (stack.isCraftItem() &&
                                    (stack.craftItem == CraftItem::Book ||
                                     stack.craftItem == CraftItem::Bow ||
                                     stack.craftItem ==
                                         CraftItem::Trident)); // ENCHANT_EFFECTS /*
                                                               // REDSTONE_TRIDENT_ENCHANTS */
                        };
                        if (shiftDown && carried.empty()) {
                            // ENCHANT_SHIFT: shift-click on a table slot sends its stack back
                            // to the inventory (what does not fit stays in the slot).
                            if (!target.empty()) {
                                ItemStack moving = target;
                                insertStack(inventory, moving);
                                target = moving;
                            }
                        } else if (carried.empty()) {
                            if (leftClicked)
                                placeCarried(target, carried);
                            else
                                splitCarried(target, carried);
                        } else if (accepted(carried) &&
                                   !(enchantSlot == 0 && carried.isCraftItem() &&
                                     carried.craftItem == CraftItem::Book && !target.empty()) &&
                                   (target.empty() ||
                                    (target.isCraftItem() && carried.isCraftItem() &&
                                     target.craftItem == carried.craftItem))) {
                            if (enchantSlot == 0 && carried.isCraftItem() &&
                                carried.craftItem == CraftItem::Book) {
                                if (leftClicked) {
                                    ItemStack one = carried;
                                    one.count = 1;
                                    if (target.empty())
                                        target = one;
                                    else if (target.count < itemStackLimit(target))
                                        ++target.count;
                                    if (--carried.count <= 0)
                                        carried = {};
                                } else if (target.empty()) {
                                    target = carried;
                                    target.count = 1;
                                    if (--carried.count <= 0)
                                        carried = {};
                                }
                            } else if (leftClicked)
                                placeCarried(target, carried);
                            else
                                splitCarried(target, carried);
                        }
                    } else if (enchantSlot >= 2) {
                        const int offerIndex = enchantSlot - 2;
                        const int bookshelves = enchantingBookshelfCount(
                            world, stonecutterX, stonecutterY, stonecutterZ);
                        const auto offers =
                            makeEnchantmentOffers(enchantingSeed, bookshelves, table.slots[0]);
                        const EnchantmentOffer& offer =
                            offers[static_cast<std::size_t>(offerIndex)];
                        const int levelCost = offerIndex + 1;
                        if (carried.empty() && offer.valid &&
                            survival.experienceLevel() >= offer.levelCost &&
                            survival.experienceLevel() >= levelCost &&
                            table.slots[1].count >= levelCost) {
                            ItemStack changed = table.slots[0];
                            if (applyEnchantmentOffer(changed, offer)) {
                                table.slots[0] = changed;
                                table.slots[1].count -= levelCost;
                                if (table.slots[1].count <= 0)
                                    table.slots[1] = {};
                                survival.removeExperienceLevels(levelCost);
                                soundManager.playEnchantmentTableUse(); // ENCHANT_SOUND
                                enchantingSeed = std::random_device{}();
                            }
                        }
                    }
                } else if (loomScreen) { // LOOM
                    const int loomSlot = inventoryUI.loomSlotAt(framebufferWidth, framebufferHeight,
                                                                cursorX, cursorY);
                    stationSlot = loomSlot >= 0 ? 99 : -1;
                    if (loomSlot == 19) { // BANNER_PATTERN_ITEMS
                        ItemStack& target = table.slots[2];
                        if (shiftDown && carried.empty()) {
                            ItemStack moving = target;
                            insertStack(inventory, moving);
                            target = moving;
                        } else if (carried.empty() || loomIsPatternItem(carried)) {
                            if (leftClicked)
                                placeCarried(target, carried);
                            else
                                splitCarried(target, carried);
                        }
                        loomPattern = -1;
                        loomScroll = 0;
                    } else if (loomSlot == 0 || loomSlot == 1) {
                        ItemStack& target = table.slots[loomSlot];
                        const bool accepted =
                            carried.empty() ||
                            (loomSlot == 0 ? loomIsBanner(carried) : loomIsDye(carried));
                        if (shiftDown && carried.empty()) {
                            ItemStack moving = target;
                            insertStack(inventory, moving);
                            target = moving;
                        } else if (accepted) {
                            if (leftClicked)
                                placeCarried(target, carried);
                            else
                                splitCarried(target, carried);
                        }
                    } else if (loomSlot == 2) {
                        const LoomOffer offer = makeLoomOffer(table.slots[0], table.slots[1],
                                                              loomPattern, table.slots[2]);
                        const int design =
                            offer.valid && carried.empty()
                                ? BannerPatterns::instance().design(offer.color, offer.layers)
                                : -1;
                        if (design >= 0) {
                            carried = {
                                static_cast<Block>(static_cast<int>(Block::BannerDesign0) + design),
                                1};
                            if (--table.slots[0].count <= 0)
                                table.slots[0] = {};
                            if (--table.slots[1].count <= 0)
                                table.slots[1] = {};
                            if (shiftDown) {
                                ItemStack moving = carried;
                                insertStack(inventory, moving);
                                carried = moving;
                            }
                        }
                    } else if (loomSlot >= 3 && loomIsBanner(table.slots[0]) &&
                               loomIsDye(table.slots[1])) {
                        const std::vector<int> available = loomPatterns(table.slots[2]);
                        const int at = 4 * loomScroll + loomSlot - 3;
                        if (at < static_cast<int>(available.size()))
                            loomPattern = available[static_cast<std::size_t>(at)];
                    }
                    if (table.slots[0].empty() || table.slots[1].empty())
                        loomPattern = -1;
                } else if (grindstoneScreen) { // REDSTONE_GRINDSTONE: slots 0 / 1 = item, 2 =
                                               // result
                    const int gSlot = inventoryUI.grindstoneSlotAt(
                        framebufferWidth, framebufferHeight, cursorX, cursorY);
                    stationSlot = gSlot >= 0 ? 99 : -1;
                    if (gSlot == 0 || gSlot == 1) {
                        ItemStack& target = table.slots[gSlot];
                        if (shiftDown && carried.empty()) {
                            ItemStack moving = target;
                            insertStack(inventory, moving);
                            target = moving;
                        } else if (leftClicked) {
                            placeCarried(target, carried);
                        } else {
                            splitCarried(target, carried);
                        }
                    } else if (gSlot == 2 && carried.empty()) {
                        const GrindstoneOffer offer =
                            makeGrindstoneOffer(table.slots[0], table.slots[1]);
                        if (offer.valid) {
                            carried = offer.result;
                            table.slots[0] = {};
                            table.slots[1] = {};
                            survival.addExperience(offer.experience);
                            soundManager.playGrindstoneUse();
                        }
                    }
                } else if (smithingScreen) { // SMITHING: slots 0 = gear, 1 = ingot, 2 = result
                    inventoryUI.setSmithingMode(true);
                    const int smithingSlot = inventoryUI.anvilSlotAt(
                        framebufferWidth, framebufferHeight, cursorX, cursorY);
                    stationSlot = smithingSlot >= 0 ? 99 : -1;
                    if (smithingSlot == 0 || smithingSlot == 1) {
                        ItemStack& slot = table.slots[smithingSlot];
                        if (shiftDown && carried.empty()) {
                            ItemStack moving = slot;
                            insertStack(inventory, moving);
                            slot = moving;
                        } else if (leftClicked) {
                            placeCarried(slot, carried);
                        } else {
                            splitCarried(slot, carried);
                        }
                    } else if (smithingSlot == 2 && carried.empty()) {
                        const ItemStack upgraded =
                            smithingResult(table.slots[0], table.slots[1]);
                        if (!upgraded.empty()) {
                            carried = upgraded;
                            table.slots[0] = {};
                            if (--table.slots[1].count <= 0)
                                table.slots[1] = {};
                            soundManager.playGlobalSound(MobSound::PlayerEquipNetherite);
                        }
                    }
                } else if (anvilScreen) { // ANVIL: slots 0 = item, 1 = sacrifice, 2 = result
                    inventoryUI.setSmithingMode(false);
                    const int anvilSlot = inventoryUI.anvilSlotAt(
                        framebufferWidth, framebufferHeight, cursorX, cursorY);
                    stationSlot = anvilSlot >= 0 ? 99 : -1;
                    if (anvilSlot == 0 || anvilSlot == 1) {
                        ItemStack& target = table.slots[anvilSlot];
                        if (shiftDown && carried.empty()) {
                            ItemStack moving = target;
                            insertStack(inventory, moving);
                            target = moving;
                        } else if (leftClicked) {
                            placeCarried(target, carried);
                        } else {
                            splitCarried(target, carried);
                        }
                    } else if (anvilSlot == 2 && carried.empty()) {
                        const AnvilOffer offer = makeAnvilOffer(table.slots[0], table.slots[1]);
                        Block anvil = Block::Air;
                        if (offer.valid && !offer.tooExpensive &&
                            survival.experienceLevel() >= offer.levelCost &&
                            world.tryGetBlockAtWorld(stonecutterX, stonecutterY, stonecutterZ,
                                                     anvil) &&
                            isAnvilBlock(anvil)) {
                            carried = offer.result;
                            table.slots[0] = {};
                            table.slots[1].count -= offer.rightUsed;
                            if (table.slots[1].count <= 0)
                                table.slots[1] = {};
                            survival.removeExperienceLevels(offer.levelCost);
                            // every use has a 12% chance to damage the anvil
                            bool broke = false;
                            if (std::random_device{}() % 100 < 12) {
                                broke = anvilDamage(anvil) >= 2;
                                world.setBlockAtWorld(
                                    stonecutterX, stonecutterY, stonecutterZ,
                                    broke ? Block::Air
                                          : static_cast<Block>(static_cast<int>(anvil) + 2));
                            }
                            soundManager.playAnvil(broke);
                        }
                    }
                } else if (cartographyScreen) { // CARTOGRAPHY: slots 0 = map, 1 =
                                                // material, 2 = result
                    const int tableSlot = inventoryUI.cartographySlotAt(
                        framebufferWidth, framebufferHeight, cursorX, cursorY);
                    stationSlot = tableSlot >= 0 ? 99 : -1; // 99: no stonecutter branch runs
                    if (tableSlot == 0 || tableSlot == 1) {
                        ItemStack& target = tableSlot == 0 ? input : table.slots[1];
                        const bool accepted = tableSlot == 0 ? cartographyIsMap(carried)
                                                             : cartographyIsMaterial(carried);
                        if (shiftDown && carried.empty()) {
                            ItemStack moving = target;
                            insertStack(inventory, moving);
                            target = moving;
                        } else if (carried.empty()) {
                            if (leftClicked)
                                placeCarried(target, carried);
                            else
                                splitCarried(target, carried);
                        } else if (accepted) {
                            if (leftClicked)
                                placeCarried(target, carried);
                            else
                                splitCarried(target, carried);
                        }
                    } else if (tableSlot == 2 && carried.empty()) {
                        const CartographyAction action = cartographyAction(input, table.slots[1]);
                        ItemStack made;
                        if (action != CartographyAction::None &&
                            cartographyMake(action, input, made)) {
                            if (action != CartographyAction::Copy)
                                input = {};
                            ItemStack& material = table.slots[1];
                            if (--material.count <= 0)
                                material = {};
                            carried = made;
                        }
                    }
                }
                if (!enchantingScreen && !anvilScreen && !loomScreen && !grindstoneScreen && !smithingScreen &&
                    stationSlot == 0) {
                    if (shiftDown && carried.empty()) {
                        ItemStack moving = input;
                        insertStack(inventory, moving);
                        input = moving;
                    } else if (carried.empty()) {
                        if (leftClicked)
                            placeCarried(input, carried);
                        else
                            splitCarried(input, carried);
                    } else if (stonecutterRecipeCount(carried.type) > 0 && !carried.isTool() &&
                               !carried.isArmor() && !carried.isCraftItem()) {
                        if (leftClicked)
                            placeCarried(input, carried);
                        else
                            splitCarried(input, carried);
                    }
                    if (input.empty())
                        selectedStonecutterRecipe = -1;
                    else if (selectedStonecutterRecipe < 0)
                        selectedStonecutterRecipe = 0;
                } else if (!enchantingScreen && stationSlot >= 2 && stationSlot < 2 + recipeCount) {
                    selectedStonecutterRecipe = stationSlot - 2;
                } else if (!enchantingScreen && stationSlot == 1 && hasStoneInput &&
                           selectedStonecutterRecipe >= 0 &&
                           selectedStonecutterRecipe < recipeCount) {
                    const Block result =
                        stonecutterRecipeResult(input.type, selectedStonecutterRecipe);
                    const int outputCount =
                        stonecutterRecipeOutputCount(input.type, selectedStonecutterRecipe);
                    const auto consumeInput = [&]() {
                        if (--input.count <= 0)
                            input = {};
                        if (input.empty())
                            selectedStonecutterRecipe = -1;
                    };
                    if (shiftDown && carried.empty()) {
                        for (int count = 0; count < 64 && !input.empty(); ++count) {
                            Inventory updatedInventory = inventory;
                            if (updatedInventory.add(result, outputCount) != 0)
                                break;
                            inventory = std::move(updatedInventory);
                            consumeInput();
                        }
                    } else if (carried.empty()) {
                        carried = {result, outputCount};
                        consumeInput();
                    } else if (!carried.isTool() && !carried.isArmor() && !carried.isCraftItem() &&
                               carried.type == result &&
                               carried.count + outputCount <= Inventory::MaximumStackSize) {
                        carried.count += outputCount;
                        consumeInput();
                    }
                } else if (stationSlot < 0) {
                    const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight,
                                                        cursorX, cursorY, true, false);
                    if (slot >= 0) {
                        const std::size_t index = static_cast<std::size_t>(slot);
                        const ItemStack stack = inventory.slot(index);
                        const bool shiftStoneIntoInput =
                            !enchantingScreen && !loomScreen && shiftDown && carried.empty() &&
                            stonecutterRecipeCount(stack.type) > 0 && !stack.isTool() &&
                            !stack.isArmor() && !stack.isCraftItem() &&
                            (input.empty() || input.type == stack.type);
                        // ENCHANT_SHIFT: shift-click on a stack of the inventory while the
                        // enchanting table is open: lapis to the lapis slot, one enchantable item
                        // to the item slot.
                        bool shiftedIntoTable = false;
                        if (loomScreen && shiftDown && carried.empty() &&
                            (loomIsBanner(stack) || loomIsDye(stack) ||
                             loomIsPatternItem(stack))) { // LOOM
                            ItemStack& tableSlot = table.slots[loomIsDye(stack)           ? 1
                                                               : loomIsPatternItem(stack) ? 2
                                                                                          : 0];
                            if (tableSlot.empty()) {
                                tableSlot = stack;
                                inventory.setSlot(index, {});
                                shiftedIntoTable = true;
                            }
                        }
                        if (enchantingScreen && shiftDown && carried.empty() && !stack.empty()) {
                            const bool isLapis =
                                stack.isCraftItem() && stack.craftItem == CraftItem::LapisLazuli;
                            const bool enchantable =
                                stack.isTool() || stack.isArmor() ||
                                (stack.isCraftItem() &&
                                 (stack.craftItem == CraftItem::Book ||
                                  stack.craftItem == CraftItem::Bow ||
                                  stack.craftItem ==
                                      CraftItem::Trident)); /* REDSTONE_TRIDENT_ENCHANTS */
                            ItemStack& tableSlot = table.slots[isLapis ? 1 : 0];
                            int amount = 0;
                            if (isLapis && (tableSlot.empty() ||
                                            (tableSlot.isCraftItem() &&
                                             tableSlot.craftItem == CraftItem::LapisLazuli))) {
                                amount = std::min(stack.count,
                                                  static_cast<int>(Inventory::MaximumStackSize) -
                                                      (tableSlot.empty() ? 0 : tableSlot.count));
                            } else if (!isLapis && enchantable && tableSlot.empty()) {
                                amount = 1;
                            }
                            if (amount > 0) {
                                if (tableSlot.empty()) {
                                    tableSlot = stack;
                                    tableSlot.count = amount;
                                } else
                                    tableSlot.count += amount;
                                ItemStack remainder = stack;
                                remainder.count -= amount;
                                if (remainder.count <= 0)
                                    remainder = {};
                                inventory.setSlot(index, remainder);
                                shiftedIntoTable = true;
                            }
                        }
                        if (shiftedIntoTable) {
                            // done: the stack moved into the table
                        } else if (shiftStoneIntoInput) {
                            const int capacity =
                                Inventory::MaximumStackSize - (input.empty() ? 0 : input.count);
                            const int moved = std::min(capacity, stack.count);
                            if (moved > 0) {
                                if (input.empty())
                                    input = {stack.type, moved};
                                else
                                    input.count += moved;
                                ItemStack remainder = stack;
                                remainder.count -= moved;
                                if (remainder.count <= 0)
                                    remainder = {};
                                inventory.setSlot(index, remainder);
                                if (selectedStonecutterRecipe < 0)
                                    selectedStonecutterRecipe = 0;
                            }
                        } else {
                            if (!shiftDown &&
                                (carriedWasEmpty || canStartStackDrag(inventory.slot(index)))) {
                                clickedDragSlot = {DragSlotKind::Inventory, slot};
                            }
                            if (shiftDown) {
                                inventory.quickMove(index);
                            } else if (!carriedWasEmpty &&
                                       clickedDragSlot.kind != DragSlotKind::None) {
                                // Keep the carried stack intact until the drag is released.
                            } else if (leftClicked) {
                                inventory.moveCarried(index, carried);
                            } else {
                                inventory.moveCarriedSplit(index, carried);
                            }
                        }
                    } else if (!carried.empty() &&
                               !inventoryUI.panelContains(framebufferWidth, framebufferHeight,
                                                          cursorX, cursorY, false)) {
                        ItemStack thrown = carried;
                        if (rightClicked && thrown.count > 1)
                            thrown.count = 1;
                        if (dropStack(thrown)) {
                            carried.count -= thrown.count;
                            if (carried.count <= 0)
                                carried = {};
                        }
                    }
                }
                lastSlotClickIndex = -1;
            } else if (leftClicked && inventoryUI.toggleRecipeBookButtonAt(
                                          framebufferWidth, framebufferHeight, cursorX, cursorY,
                                          craftingGridSize, recipeBook.open)) {
                recipeBook.searchFocused = false;
                if (!recipeBook.open)
                    recipeBook.close();
            } else {
                bool bookControl = false;
                if (leftClicked && recipeBook.open) {
                    const int pageCount = recipePageCount(visibleRecipes.size());
                    const int tab = inventoryUI.recipeTabAt(framebufferWidth, framebufferHeight,
                                                            cursorX, cursorY, true);
                    const int pageStep =
                        inventoryUI.recipePageButtonAt(framebufferWidth, framebufferHeight, cursorX,
                                                       cursorY, true, pageCount, recipeBook.page);
                    if (tab >= 0) {
                        recipeBook.tab = tab;
                        recipeBook.page = 0;
                        bookControl = true;
                    } else if (inventoryUI.recipeFilterButtonAt(framebufferWidth, framebufferHeight,
                                                                cursorX, cursorY, true)) {
                        recipeBook.craftableOnly = !recipeBook.craftableOnly;
                        recipeBook.page = 0;
                        bookControl = true;
                    } else if (pageStep != 0) {
                        recipeBook.page += pageStep;
                        bookControl = true;
                    }
                    recipeBook.searchFocused =
                        !bookControl &&
                        inventoryUI.recipeSearchBoxAt(framebufferWidth, framebufferHeight, cursorX,
                                                      cursorY, true);
                    if (recipeBook.searchFocused)
                        bookControl = true;
                } else if (leftClicked) {
                    recipeBook.searchFocused = false;
                }
                const int recipeIndex =
                    leftClicked ? inventoryUI.recipeAt(framebufferWidth, framebufferHeight, cursorX,
                                                       cursorY, recipeBook.open,
                                                       visibleRecipes.size(), recipeBook.page)
                                : -1;
                const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight, cursorX,
                                                    cursorY, true, recipeBook.open);
                const int gridSlot = inventoryUI.craftingSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY, inventoryOpen,
                    craftingOpen, craftingGridSize, recipeBook.open);
                const bool onOutput =
                    inventoryUI.craftingOutputAt(framebufferWidth, framebufferHeight, cursorX,
                                                 cursorY, craftingGridSize, recipeBook.open);
                const int armorSlot =
                    inventoryUI.armorSlotAt(framebufferWidth, framebufferHeight, cursorX, cursorY,
                                            inventoryOpen && !craftingOpen, recipeBook.open);
                if (bookControl) {
                    // handled above
                } else if (recipeIndex >= 0) {
                    const CraftRecipeId recipeId =
                        visibleRecipes[static_cast<std::size_t>(recipeIndex)];
                    recipeBook.selected = static_cast<int>(recipeId);
                    prepareCraftingRecipe(inventory, craftingGrid, recipeId, craftingGridSize);
                } else if (armorSlot >= 0) {
                    const ArmorSlot worn = static_cast<ArmorSlot>(armorSlot);
                    if (shiftDown) {
                        const ItemStack equipped = inventory.equippedArmor(worn);
                        if (inventory.quickUnequip(worn) && equipped.isArmor()) {
                            soundManager.playGlobalSound(armorEquipSound(equipped.armor));
                        }
                    } else if (!carried.empty() && carried.isArmor()) {
                        const ArmorType incomingArmor = carried.armor;
                        if (inventory.equipCarried(worn, carried)) {
                            soundManager.playGlobalSound(armorEquipSound(incomingArmor));
                        }
                    } else {
                        const ItemStack equipped = inventory.equippedArmor(worn);
                        if (inventory.equipCarried(worn, carried) && equipped.isArmor()) {
                            soundManager.playGlobalSound(armorEquipSound(equipped.armor));
                        }
                    }
                    lastSlotClickIndex = -1;
                } else if (slot >= 0) {
                    const std::size_t index = static_cast<std::size_t>(slot);
                    if (armorSlot < 0 && !shiftDown &&
                        (carriedWasEmpty || canStartStackDrag(inventory.slot(index)))) {
                        clickedDragSlot = {DragSlotKind::Inventory, slot};
                    }
                    const double clickTime = glfwGetTime();
                    if (!carriedWasEmpty && clickedDragSlot.kind != DragSlotKind::None) {
                        // The drag handler performs the transfer on button release.
                    } else if (inventory.slot(index).isArmor() && carried.empty() &&
                               (shiftDown || rightClicked)) {
                        const ArmorType incomingArmor = inventory.slot(index).armor;
                        if (inventory.quickEquip(index)) {
                            soundManager.playGlobalSound(armorEquipSound(incomingArmor));
                        }
                        lastSlotClickIndex = -1;
                    } else if (shiftDown) {
                        inventory.quickMove(index);
                        lastSlotClickIndex = -1;
                    } else if (leftClicked && !carried.empty() && lastSlotClickIndex >= 0 &&
                               clickTime - lastSlotClickTime < 0.3) {
                        inventory.collectToCarried(carried);
                        lastSlotClickIndex = -1;
                    } else if (leftClicked) {
                        inventory.moveCarried(index, carried);
                        lastSlotClickIndex = slot;
                        lastSlotClickTime = clickTime;
                    } else {
                        inventory.moveCarriedSplit(index, carried);
                        lastSlotClickIndex = -1;
                    }
                } else if (gridSlot >= 0 && gridSlot < craftingGridSize * craftingGridSize) {
                    const ItemStack& target = craftingGrid[static_cast<std::size_t>(gridSlot)];
                    if (!shiftDown && (carriedWasEmpty || canStartStackDrag(target))) {
                        clickedDragSlot = {DragSlotKind::Crafting, gridSlot};
                    }
                    ItemStack& cell = craftingGrid[static_cast<std::size_t>(gridSlot)];
                    if (shiftDown)
                        insertStack(inventory, cell);
                    else if (!carriedWasEmpty && clickedDragSlot.kind != DragSlotKind::None) {
                        // Keep the carried stack intact until the drag is released.
                    } else if (leftClicked)
                        placeCarried(cell, carried);
                    else
                        splitCarried(cell, carried);
                    lastSlotClickIndex = -1;
                } else if (onOutput) {
                    if (shiftDown) {
                        for (int i = 0;
                             i < 64 && craftFromGrid(inventory, craftingGrid, craftingGridSize);
                             ++i) {
                        }
                    } else {
                        craftToCarried(craftingGrid, craftingGridSize, carried);
                    }
                    recipeBook.selected = -1;
                    lastSlotClickIndex = -1;
                } else if (!inventoryUI.panelContains(framebufferWidth, framebufferHeight, cursorX,
                                                      cursorY, recipeBook.open) &&
                           !carried.empty()) {
                    ItemStack thrown = carried;
                    if (rightClicked && thrown.count > 1)
                        thrown.count = 1;
                    if (dropStack(thrown)) {
                        carried.count -= thrown.count;
                        if (carried.count <= 0)
                            carried = {};
                    }
                    lastSlotClickIndex = -1;
                }
            }
        }
        if (dragButton == DragButton::None && clickedDragSlot.kind != DragSlotKind::None &&
            !carried.empty()) {
            dragButton = leftClicked ? DragButton::Left : DragButton::Right;
            dragTargets.clear();
            dragStackTemplate = carried;
            dragStackCount = carried.count;
            if (carriedWasEmpty) {
                dragSource = clickedDragSlot;
            } else {
                dragSource = {};
            }
            dragStartedThisFrame = true;
        }

        const auto cursorDragSlot = [&]() {
            DragSlot target;
            if (merchantOpen)
                return target; // VILLAGER_TRADES: no stack dragging there
            if (!(inventoryOpen || craftingOpen || chestOpen || furnaceOpen || brewingStandOpen ||
                  stonecutterOpen))
                return target;
            double cursorX = 0.0;
            double cursorY = 0.0;
            glfwGetCursorPos(window, &cursorX, &cursorY);
            int framebufferWidth = 0;
            int framebufferHeight = 0;
            glfwGetFramebufferSize(window, &framebufferWidth, &framebufferHeight);
            int windowWidth = 0;
            int windowHeight = 0;
            glfwGetWindowSize(window, &windowWidth, &windowHeight);
            if (windowWidth > 0 && windowHeight > 0) {
                cursorX *= static_cast<double>(framebufferWidth) / windowWidth;
                cursorY *= static_cast<double>(framebufferHeight) / windowHeight;
            }

            if (chestOpen) {
                const int chestSlot =
                    inventoryUI.chestSlotAt(framebufferWidth, framebufferHeight, cursorX, cursorY);
                if (chestSlot >= 0)
                    return DragSlot{DragSlotKind::Chest, chestSlot};
                const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight, cursorX,
                                                    cursorY, true, false);
                if (slot >= 0)
                    return DragSlot{DragSlotKind::Inventory, slot};
            } else if (furnaceOpen) {
                const int furnaceSlot = inventoryUI.furnaceSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY);
                if (furnaceSlot >= 0) {
                    return DragSlot{DragSlotKind::Furnace, furnaceSlot};
                }
                const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight, cursorX,
                                                    cursorY, true, false);
                if (slot >= 0)
                    return DragSlot{DragSlotKind::Inventory, slot};
            } else if (brewingStandOpen) {
                const int standSlot = inventoryUI.brewingStandSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY);
                if (standSlot >= 0)
                    return DragSlot{DragSlotKind::BrewingStand, standSlot};
                const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight, cursorX,
                                                    cursorY, true, false);
                if (slot >= 0)
                    return DragSlot{DragSlotKind::Inventory, slot};
            } else if (stonecutterOpen) {
                const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight, cursorX,
                                                    cursorY, true, false);
                if (slot >= 0)
                    return DragSlot{DragSlotKind::Inventory, slot};
            } else {
                const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight, cursorX,
                                                    cursorY, true, recipeBook.open);
                if (slot >= 0)
                    return DragSlot{DragSlotKind::Inventory, slot};
                const int gridSlot = inventoryUI.craftingSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY, inventoryOpen,
                    craftingOpen, craftingGridSize, recipeBook.open);
                if (gridSlot >= 0 && gridSlot < craftingGridSize * craftingGridSize) {
                    return DragSlot{DragSlotKind::Crafting, gridSlot};
                }
            }
            return target;
        };
        const auto dragTargetAccepts = [&](const DragSlot& target) {
            const ItemStack& moving =
                dragButton == DragButton::Left && dragStackCount > 0 ? dragStackTemplate : carried;
            if (moving.empty())
                return false;
            const ItemStack* slot = nullptr;
            switch (target.kind) {
            case DragSlotKind::Inventory:
                if (target.index < 0 || target.index >= static_cast<int>(Inventory::SlotCount))
                    return false;
                slot = &inventory.slot(static_cast<std::size_t>(target.index));
                break;
            case DragSlotKind::Crafting:
                if (target.index < 0 || target.index >= static_cast<int>(craftingGrid.size()))
                    return false;
                slot = &craftingGrid[static_cast<std::size_t>(target.index)];
                break;
            case DragSlotKind::Chest:
                if (!chestOpen || target.index < 0 ||
                    target.index >= static_cast<int>(ChestSlotCount))
                    return false;
                if (hopperScreenOpen && inventoryUI.crafterScreen() &&
                    target.index < static_cast<int>(DispenserSlotCount) &&
                    (chests.open(chestX, chestY, chestZ).crafterDisabledSlots &
                     (std::uint16_t{1} << target.index)) != 0)
                    return false;
                slot = &chests.open(chestX, chestY, chestZ)
                            .slots[static_cast<std::size_t>(target.index)];
                break;
            case DragSlotKind::Furnace: {
                if (!furnaceOpen || target.index < 0 ||
                    target.index >= static_cast<int>(FurnaceSlot::Output))
                    return false;
                const bool accepted = target.index == static_cast<int>(FurnaceSlot::Input)
                                          ? furnaceCanSmelt(moving, furnaceScreenBlock)
                                          : furnaceFuelSeconds(moving) > 0.0f;
                if (!accepted)
                    return false;
                FurnaceState& furnace = furnaces.open(furnaceX, furnaceY, furnaceZ);
                slot = target.index == static_cast<int>(FurnaceSlot::Input) ? &furnace.input
                                                                            : &furnace.fuel;
                break;
            }
            case DragSlotKind::BrewingStand: {
                if (!brewingStandOpen || target.index < 0 || target.index >= 5 ||
                    !brewingSlotAccepts(target.index, moving))
                    return false;
                ChestState& stand = chests.open(brewingStandX, brewingStandY, brewingStandZ);
                slot = &stand.slots[static_cast<std::size_t>(target.index)];
                if (target.index < 3 || target.index == 4)
                    return slot->empty();
                break;
            }
            case DragSlotKind::None:
                return false;
            }
            return slot->empty() ||
                   (stacksMerge(*slot, moving) && slot->count < itemStackLimit(*slot));
        };
        const auto getDragTargetStack = [&](const DragSlot& target) {
            switch (target.kind) {
            case DragSlotKind::Inventory:
                if (target.index >= 0 && target.index < static_cast<int>(Inventory::SlotCount)) {
                    return inventory.slot(static_cast<std::size_t>(target.index));
                }
                break;
            case DragSlotKind::Crafting:
                if (target.index >= 0 && target.index < static_cast<int>(craftingGrid.size())) {
                    return craftingGrid[static_cast<std::size_t>(target.index)];
                }
                break;
            case DragSlotKind::Chest:
                if (chestOpen && target.index >= 0 &&
                    target.index < static_cast<int>(ChestSlotCount)) {
                    return chests.open(chestX, chestY, chestZ)
                        .slots[static_cast<std::size_t>(target.index)];
                }
                break;
            case DragSlotKind::Furnace:
                if (furnaceOpen && target.index >= 0 &&
                    target.index < static_cast<int>(FurnaceSlot::Output)) {
                    FurnaceState& furnace = furnaces.open(furnaceX, furnaceY, furnaceZ);
                    return target.index == static_cast<int>(FurnaceSlot::Input) ? furnace.input
                                                                                : furnace.fuel;
                }
                break;
            case DragSlotKind::BrewingStand:
                if (brewingStandOpen && target.index >= 0 && target.index < 5) {
                    return chests.open(brewingStandX, brewingStandY, brewingStandZ)
                        .slots[static_cast<std::size_t>(target.index)];
                }
                break;
            case DragSlotKind::None:
                break;
            }
            return ItemStack{};
        };
        const auto setDragTargetStack = [&](const DragSlot& target, const ItemStack& stack) {
            switch (target.kind) {
            case DragSlotKind::Inventory:
                return target.index >= 0 && target.index < static_cast<int>(Inventory::SlotCount) &&
                       inventory.setSlot(static_cast<std::size_t>(target.index), stack);
            case DragSlotKind::Crafting:
                if (target.index >= 0 && target.index < static_cast<int>(craftingGrid.size())) {
                    craftingGrid[static_cast<std::size_t>(target.index)] = stack;
                    return true;
                }
                break;
            case DragSlotKind::Chest:
                if (chestOpen && target.index >= 0 &&
                    target.index < static_cast<int>(ChestSlotCount)) {
                    chests.open(chestX, chestY, chestZ)
                        .slots[static_cast<std::size_t>(target.index)] = stack;
                    return true;
                }
                break;
            case DragSlotKind::Furnace:
                if (furnaceOpen && target.index >= 0 &&
                    target.index < static_cast<int>(FurnaceSlot::Output)) {
                    FurnaceState& furnace = furnaces.open(furnaceX, furnaceY, furnaceZ);
                    ItemStack& slot = target.index == static_cast<int>(FurnaceSlot::Input)
                                          ? furnace.input
                                          : furnace.fuel;
                    if (target.index == static_cast<int>(FurnaceSlot::Input) &&
                        (slot.type != stack.type || slot.craftItem != stack.craftItem)) {
                        furnace.cookProgress = 0.0f;
                    }
                    slot = stack;
                    return true;
                }
                break;
            case DragSlotKind::BrewingStand:
                if (brewingStandOpen && target.index >= 0 && target.index < 5 &&
                    brewingSlotAccepts(target.index, stack) &&
                    ((target.index == 3) || stack.empty() || stack.count == 1)) {
                    chests.open(brewingStandX, brewingStandY, brewingStandZ)
                        .slots[static_cast<std::size_t>(target.index)] = stack;
                    return true;
                }
                break;
            case DragSlotKind::None:
                break;
            }
            return false;
        };
        const auto updateLeftDragDistribution = [&]() {
            if (dragTargets.empty() || dragStackCount <= 0)
                return;
            const int divisor = static_cast<int>(dragTargets.size());
            const int perTarget = dragStackCount / divisor;
            const int remainder = dragStackCount % divisor;
            int placed = 0;
            for (std::size_t index = 0; index < dragTargets.size(); ++index) {
                DragTarget& target = dragTargets[index];
                ItemStack slot = target.initialStack;
                const int initialCount =
                    target.initialStack.empty() ? 0 : target.initialStack.count;
                const int maxCount = target.slot.kind == DragSlotKind::BrewingStand &&
                                             (target.slot.index < 3 || target.slot.index == 4)
                                         ? 1
                                         : itemStackLimit(carried);
                const int capacity = std::max(0, maxCount - initialCount);
                const int desired = perTarget + (static_cast<int>(index) < remainder ? 1 : 0);
                const int amount = std::min(desired, capacity);
                if (amount > 0) {
                    if (slot.empty()) {
                        slot = dragStackTemplate;
                        slot.count = amount;
                    } else {
                        slot.count += amount;
                    }
                    placed += amount;
                }
                setDragTargetStack(target.slot, slot);
            }
            carried = dragStackTemplate;
            carried.count = dragStackCount - placed;
            if (carried.count <= 0)
                carried = {};
        };
        const auto placeOneByDrag = [&](const DragSlot& target) {
            switch (target.kind) {
            case DragSlotKind::Inventory:
                return inventory.moveCarriedOne(static_cast<std::size_t>(target.index), carried);
            case DragSlotKind::Crafting:
                return moveOneCarried(craftingGrid[static_cast<std::size_t>(target.index)],
                                      carried);
            case DragSlotKind::Chest:
                if (hopperScreenOpen && inventoryUI.crafterScreen() &&
                    target.index < static_cast<int>(DispenserSlotCount) &&
                    (chests.open(chestX, chestY, chestZ).crafterDisabledSlots &
                     (std::uint16_t{1} << target.index)) != 0)
                    return false;
                return moveOneCarried(chests.open(chestX, chestY, chestZ)
                                          .slots[static_cast<std::size_t>(target.index)],
                                      carried);
            case DragSlotKind::Furnace: {
                FurnaceState& furnace = furnaces.open(furnaceX, furnaceY, furnaceZ);
                ItemStack& slot = target.index == static_cast<int>(FurnaceSlot::Input)
                                      ? furnace.input
                                      : furnace.fuel;
                const ItemStack before = slot;
                const bool moved = moveOneCarried(slot, carried);
                if (moved && target.index == static_cast<int>(FurnaceSlot::Input) &&
                    (before.type != slot.type || before.craftItem != slot.craftItem)) {
                    furnace.cookProgress = 0.0f;
                }
                return moved;
            }
            case DragSlotKind::BrewingStand: {
                ChestState& stand = chests.open(brewingStandX, brewingStandY, brewingStandZ);
                return moveOneCarried(stand.slots[static_cast<std::size_t>(target.index)], carried);
            }
            case DragSlotKind::None:
                return false;
            }
            return false;
        };

        if (dragButton != DragButton::None) {
            if (!(inventoryOpen || craftingOpen || chestOpen || furnaceOpen || brewingStandOpen ||
                  stonecutterOpen)) {
                dragButton = DragButton::None;
                dragTargets.clear();
            } else {
                const bool buttonDown =
                    dragButton == DragButton::Left ? leftMouseDown : rightMouseDown;
                const DragSlot hovered = cursorDragSlot();
                const bool shouldCollectTarget = buttonDown || dragButton == DragButton::Left;
                if (shouldCollectTarget && !dragStartedThisFrame &&
                    hovered.kind != DragSlotKind::None && !(hovered == dragSource) &&
                    dragTargetAccepts(hovered) &&
                    std::none_of(
                        dragTargets.begin(), dragTargets.end(),
                        [&](const DragTarget& target) { return target.slot == hovered; })) {
                    dragTargets.push_back({hovered, getDragTargetStack(hovered)});
                    if (dragButton == DragButton::Right && buttonDown) {
                        placeOneByDrag(hovered);
                    } else if (dragButton == DragButton::Left) {
                        updateLeftDragDistribution();
                    }
                }
                if (!buttonDown) {
                    dragButton = DragButton::None;
                    dragTargets.clear();
                    dragStackTemplate = {};
                    dragStackCount = 0;
                }
            }
        }
        if (inventoryOpen || craftingOpen) {
            double hoverX = 0.0;
            double hoverY = 0.0;
            glfwGetCursorPos(window, &hoverX, &hoverY);
            int hoverFbW = 0;
            int hoverFbH = 0;
            glfwGetFramebufferSize(window, &hoverFbW, &hoverFbH);
            int hoverWinW = 0;
            int hoverWinH = 0;
            glfwGetWindowSize(window, &hoverWinW, &hoverWinH);
            if (hoverWinW > 0 && hoverWinH > 0) {
                hoverX *= static_cast<double>(hoverFbW) / hoverWinW;
                hoverY *= static_cast<double>(hoverFbH) / hoverWinH;
            }
            const int hovered =
                inventoryUI.slotAt(hoverFbW, hoverFbH, hoverX, hoverY, true, recipeBook.open);
            const bool controlDown = glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS ||
                                     glfwGetKey(window, GLFW_KEY_RIGHT_CONTROL) == GLFW_PRESS;
            const bool dropKeyDown = glfwGetKey(window, GLFW_KEY_Q) == GLFW_PRESS;
            if (dropKeyDown && !dropKeyWasDown && hovered >= 0 && !recipeBook.searchFocused) {
                const ItemStack& source = inventory.slot(static_cast<std::size_t>(hovered));
                if (!source.empty()) {
                    ItemStack taken{};
                    if (inventory.takeFromSlot(static_cast<std::size_t>(hovered), controlDown,
                                               taken) &&
                        !dropStack(taken)) {
                        insertStack(inventory, taken);
                    }
                }
            }
            dropKeyWasDown = dropKeyDown;
            for (int key = 0; key < 9; ++key) {
                const bool keyDown = glfwGetKey(window, GLFW_KEY_1 + key) == GLFW_PRESS;
                if (keyDown && !numberKeyWasDown[static_cast<std::size_t>(key)] && hovered >= 0 &&
                    carried.empty() && !recipeBook.searchFocused) {
                    inventory.swapWithHotbar(static_cast<std::size_t>(hovered),
                                             static_cast<std::size_t>(key));
                }
                numberKeyWasDown[static_cast<std::size_t>(key)] = keyDown;
            }
        }
        if (!inventoryOpen && !craftingOpen && !signEditorOpen && !worldMouseBlockedUntilRelease &&
            leftMouseDown && hasTarget && !mobInFront) {
            const MiningModifiers miningModifiers{
                selectedTool.isTool() ? selectedTool.efficiencyLevel : 0,
                0,
                0,
                player.headUnderwater(),
                false,
                player.isGrounded()};
            static float crackTimer = 0.0f; // MC_PARTICLES: 20 cracks per second
            crackTimer += deltaTime;
            if (crackTimer >= 0.05f) {
                crackTimer = 0.0f;
                breakParticles.spawnHit(
                    target.blockType,
                    {static_cast<float>(target.block.x), static_cast<float>(target.block.y),
                     static_cast<float>(target.block.z)},
                    target.face,
                    world.breakParticleTint(target.blockType, target.block.x, target.block.z));
            }
            if (miningProgress.advance(deltaTime, target.block.x, target.block.y, target.block.z,
                                       target.blockType, selectedToolSlot, miningTool,
                                       miningModifiers)) {
                const bool furnaceTarget = isFurnaceLikeBlock(target.blockType);
                const bool brewingTarget =
                    target.blockType == Block::BrewingStand ||
                    redstone::isHopper(target.blockType)       // HOPPER_BLOCK
                    || redstone::isDispenser(target.blockType) // REDSTONE_DISPENSER_UI:
                                                               // contents go to the player
                    || redstone::isTrappedChest(
                           target.blockType); // TRAPPED_CHEST: its items come back too
                const bool stonecutterTarget =
                    target.blockType == Block::Stonecutter ||
                    target.blockType == Block::CartographyTable // CARTOGRAPHY
                    || isAnvilBlock(target.blockType)           // ANVIL
                    || target.blockType == Block::Grindstone    // REDSTONE_GRINDSTONE
                    || target.blockType == Block::Loom;         // LOOM
                if (target.blockType == Block::Chest)           // LOOT: breaking an unopened chest
                    structureLoot.fill(world, chests, target.block.x, target.block.y,
                                       target.block.z);
                if ((!furnaceTarget || furnaces.canRelease(target.block.x, target.block.y,
                                                           target.block.z, inventory)) &&
                    (target.blockType != Block::Chest ||
                     chests.canRelease(target.block.x, target.block.y, target.block.z,
                                       inventory)) &&
                    (!isBarrelBlock(target.blockType) ||
                     chests.canRelease(target.block.x, target.block.y, target.block.z,
                                       inventory)) &&
                    (!brewingTarget || chests.canRelease(target.block.x, target.block.y,
                                                         target.block.z, inventory)) &&
                    (!stonecutterTarget || chests.canRelease(target.block.x, target.block.y,
                                                             target.block.z, inventory)) &&
                    breakTargetedBlock(world, droppedItems, breakParticles, inventory,
                                       selectedToolSlot, target)) {
                    if (redstone::isBeeNest(target.blockType)) { // BEE_ANGER: the nest was broken
                        angerBeesAround(
                            entityManager,
                            {target.block.x + 0.5f, target.block.y + 0.5f, target.block.z + 0.5f},
                            16.0f, 40.0f);
                    }
                    if (furnaceTarget) {
                        furnaces.release(target.block.x, target.block.y, target.block.z, inventory);
                    }
                    if (target.blockType == Block::Chest) {
                        chests.release(target.block.x, target.block.y, target.block.z, inventory);
                    }
                    if (isBarrelBlock(target.blockType)) {
                        chests.release(target.block.x, target.block.y, target.block.z, inventory);
                    }
                    if (brewingTarget) {
                        chests.release(target.block.x, target.block.y, target.block.z, inventory);
                    }
                    if (stonecutterTarget) {
                        chests.release(target.block.x, target.block.y, target.block.z, inventory);
                    }
                    const bool shelfMushroom = target.blockType == Block::RedMushroom ||
                                               target.blockType == Block::BrownMushroom;
                    soundManager.playBreak(isPlantBlock(target.blockType) && !shelfMushroom
                                               ? Block::Grass
                                               : target.blockType);
                    const int experience =
                        experienceForBlock(target.blockType, miningTool, naturalMobSpawnRandom);
                    survival.addExperience(experience, inventory);
                    if (experience > 0) {
                        soundManager.playGlobalSound(MobSound::ExperiencePickup);
                    }
                }
            }
        } else {
            miningProgress.reset();
        }
        bool shearedSheep = false;
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Sheep) {
            const std::size_t shearSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& shearHeld = inventory.slot(shearSlot);
            Sheep* sheep = static_cast<Sheep*>(meleeTarget);
            if (shearHeld.isCraftItem() && isDyeItem(shearHeld.craftItem) &&
                sheep->dye(dyeColorOf(shearHeld.craftItem))) {
                inventory.remove(shearSlot, 1);
                sheep->pendingSounds.push_back(MobSound::SheepSay);
                shearedSheep = true;
            } else if (shearHeld.isTool() && shearHeld.tool == ToolType::Shears && sheep->shear()) {
                inventory.damageTool(shearSlot, ToolType::Shears);
                shearedSheep = true;
            }
        }
        // ITEM_FRAME: hang it on a block face; click to put an item in, click again to turn it.
        if (rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease) {
            const std::size_t heldSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack held = inventory.slot(heldSlot);
            if (mobInFront && meleeTarget->mobType() == MobType::ItemFrame) {
                auto* frame = static_cast<ItemFrame*>(meleeTarget);
                bool changed = false;
                if (!frame->item.empty()) {
                    frame->rotation = (frame->rotation + 1) % 8;
                    soundManager.playGlobalSound(MobSound::FrameRotate);
                    changed = true;
                } else if (!held.empty()) {
                    frame->item = held;
                    frame->item.count = 1;
                    (void)inventory.remove(heldSlot, 1);
                    soundManager.playGlobalSound(MobSound::FrameAddItem);
                    changed = true;
                }
                if (changed)
                    ItemFrame::saveAll(worldDirectory, entityManager);
                shearedSheep = true; // nothing else happens with this click
            } else if (!mobInFront && hasTarget && held.craftItem == CraftItem::ItemFrame) {
                const int nx = target.placement.x - target.block.x;
                const int ny = target.placement.y - target.block.y;
                const int nz = target.placement.z - target.block.z;
                Block front = Block::Stone;
                bool taken = false;
                for (const auto& entity : entityManager.entities()) {
                    if (entity->mobType() != MobType::ItemFrame || entity->dead)
                        continue;
                    const auto* other = static_cast<const ItemFrame*>(entity.get());
                    taken = taken || (other->support[0] == target.block.x &&
                                      other->support[1] == target.block.y &&
                                      other->support[2] == target.block.z && other->face[0] == nx &&
                                      other->face[1] == ny && other->face[2] == nz);
                }
                if (!taken && std::abs(nx) + std::abs(ny) + std::abs(nz) == 1 &&
                    world.tryGetBlockAtWorld(target.placement.x, target.placement.y,
                                             target.placement.z, front) &&
                    front == Block::Air) {
                    entityManager.spawn(std::make_unique<ItemFrame>(
                        target.block.x, target.block.y, target.block.z, nx, ny, nz));
                    (void)inventory.remove(heldSlot, 1);
                    ItemFrame::saveAll(worldDirectory, entityManager);
                    soundManager.playGlobalSound(MobSound::FramePlace);
                    shearedSheep = true;
                }
            }
        }
        // ARMOR_STAND: right click with armor puts it on (or swaps), with an empty hand takes
        // a piece back; with the stand item on a block it places a new stand.
        {
            const bool usable = rightClicked && !inventoryOpen && !craftingOpen &&
                                !signEditorOpen && !worldMouseBlockedUntilRelease;
            const std::size_t heldSlot =
                Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack held = inventory.slot(heldSlot);
            if (usable && mobInFront && meleeTarget->mobType() == MobType::ArmorStand) {
                auto* stand = static_cast<ArmorStand*>(meleeTarget);
                bool changed = false;
                if (held.isArmor()) {
                    ItemStack& piece =
                        stand->armor[static_cast<std::size_t>(armorSlotFor(held.armor))];
                    if (inventory.setSlot(heldSlot, piece)) {
                        piece = held;
                        changed = true;
                    }
                } else if (held.empty()) {
                    // The height the view ray reaches on the stand picks the piece.
                    const Vec3 look = camera.forward();
                    const float flat = std::sqrt(look.x * look.x + look.z * look.z);
                    const float dx = stand->position.x - camera.position.x;
                    const float dz = stand->position.z - camera.position.z;
                    const float along = flat > 0.001f ? std::sqrt(dx * dx + dz * dz) / flat : 0.0f;
                    const float height = camera.position.y + look.y * along - stand->position.y;
                    // slots: 0 helmet, 1 chestplate, 2 leggings, 3 boots
                    const std::size_t aimed = height >= 1.5f    ? 0
                                              : height >= 0.9f  ? 1
                                              : height >= 0.35f ? 2
                                                                : 3;
                    ItemStack* piece = &stand->armor[aimed];
                    if (piece->empty() && (aimed == 1 || aimed == 2))
                        piece = &stand->handItem;
                    if (!piece->empty() && inventory.setSlot(heldSlot, *piece)) {
                        *piece = ItemStack{};
                        changed = true;
                    }
                } else if (stand->handItem.empty()) {
                    ItemStack rest = held;
                    if (--rest.count <= 0)
                        rest = ItemStack{};
                    if (inventory.setSlot(heldSlot, rest)) {
                        stand->handItem = held;
                        stand->handItem.count = 1;
                        changed = true;
                    }
                }
                if (changed)
                    ArmorStand::saveAll(worldDirectory, entityManager);
            } else if (usable && !mobInFront && hasTarget &&
                       held.craftItem == CraftItem::ArmorStand && held.count > 0) {
                const auto cell = target.placement;
                Block low = Block::Stone;
                Block high = Block::Stone;
                if (world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, low) &&
                    world.tryGetBlockAtWorld(cell.x, cell.y + 1, cell.z, high) &&
                    low == Block::Air && high == Block::Air) {
                    const Vec3 spot{static_cast<float>(cell.x) + 0.5f, static_cast<float>(cell.y),
                                    static_cast<float>(cell.z) + 0.5f};
                    const float facing = std::atan2(player.position().x - spot.x,
                                                    player.position().z - spot.z) *
                                         57.29577951f;
                    entityManager.spawn(std::make_unique<ArmorStand>(
                        spot, std::round(facing / 45.0f) * 45.0f));
                    (void)inventory.remove(heldSlot, 1);
                    soundManager.playPlace(Block::Wood);
                    ArmorStand::saveAll(worldDirectory, entityManager);
                }
            }
        }
        // MINECART_RIDE: right click a cart to sit in it.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Minecart && riddenMinecart == nullptr &&
            riddenBoat == nullptr && riddenNautilus == nullptr) {
            if (static_cast<Minecart*>(meleeTarget)->hasChest) { // CHEST_MINECART
                openCart = static_cast<Minecart*>(meleeTarget);
                chestX = 0;
                chestY = CartChestY;
                chestZ = 0;
                chests.open(chestX, chestY, chestZ) = openCart->cargo;
                barrelBlockOpened = false;
                chestOpen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                soundManager.playGlobalSound(MobSound::ChestOpen);
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else {
                riddenMinecart = static_cast<Minecart*>(meleeTarget);
                player.setRiding(true);
            }
            shearedSheep = true; // the click is used up
        }
        // BOAT: right click a boat to sit in it.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Boat && riddenBoat == nullptr &&
            riddenMinecart == nullptr && riddenNautilus == nullptr) {
            Boat* boat = static_cast<Boat*>(meleeTarget);
            if (boat->hasChest && glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS) {
                openBoat = boat; // sneak + right click opens the chest
                chestX = 0;
                chestY = CartChestY;
                chestZ = 0;
                chests.open(chestX, chestY, chestZ) = boat->cargo;
                barrelBlockOpened = false;
                chestOpen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                soundManager.playGlobalSound(MobSound::ChestOpen);
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else {
                riddenBoat = boat;
                player.setRiding(true);
            }
            shearedSheep = true; // the click is used up
        }
        // BOAT: place it on the first water or ground cell along the view (5 blocks).
        else if (rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
                 !worldMouseBlockedUntilRelease && !mobInFront &&
                 inventory.selectedStack().isCraftItem() &&
                 isBoatItem(inventory.selectedStack().craftItem)) {
            const Vec3 look = camera.forward();
            for (float distance = 0.5f; distance <= 5.0f; distance += 0.1f) {
                const int bx = static_cast<int>(std::floor(camera.position.x + look.x * distance));
                const int by = static_cast<int>(std::floor(camera.position.y + look.y * distance));
                const int bz = static_cast<int>(std::floor(camera.position.z + look.z * distance));
                Block block = Block::Air;
                if (!world.tryGetBlockAtWorld(bx, by, bz, block))
                    break;
                const bool water = isWaterBlock(block);
                if (!water && !world.isSolidAtBlock(bx, by, bz))
                    continue;
                if (water || !world.isSolidAtBlock(bx, by + 1, bz)) {
                    auto boat =
                        std::make_unique<Boat>(Vec3{static_cast<float>(bx) + 0.5f,
                                                    static_cast<float>(by) + (water ? 0.7f : 1.0f),
                                                    static_cast<float>(bz) + 0.5f},
                                               std::atan2(look.x, look.z) * 57.2957795f);
                    boat->hasChest = isChestBoatItem(inventory.selectedStack().craftItem);
                    boat->wood = boatTypeOf(inventory.selectedStack().craftItem);
                    entityManager.spawn(std::move(boat));
                    inventory.remove(Inventory::MainSlotCount + inventory.selectedHotbar(), 1);
                    shearedSheep = true;
                }
                break;
            }
        }
        // NAUTILUS: a fish heals it (a pufferfish may tame it), a saddle equips a
        // tamed one, and a saddled one can be ridden. The click is used up like the
        // shears on a sheep.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Nautilus && riddenNautilus == nullptr) {
            Nautilus* nautilus = static_cast<Nautilus*>(meleeTarget);
            const std::size_t nautilusSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& nautilusHand = inventory.slot(nautilusSlot);
            if (nautilusHand.isCraftItem() && nautilusHand.count > 0 &&
                nautilus->feed(nautilusHand.craftItem)) {
                inventory.remove(nautilusSlot, 1);
                shearedSheep = true;
            } else if (nautilusHand.isCraftItem() && nautilusHand.count > 0 &&
                       nautilusHand.craftItem == CraftItem::Saddle && nautilus->saddle()) {
                inventory.remove(nautilusSlot, 1);
                shearedSheep = true;
            } else if (nautilus->isTamed() && !nautilus->isBaby() &&
                       glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS) {
                // NAUTILUS_SCREEN: sneak + right click opens the nautilus screen
                // (saddle slot). It reuses the furnace screen, with a dummy furnace far
                // away as its slots.
                nautilusScreen = nautilus;
                furnaceX = 1000000;
                furnaceY = 64;
                furnaceZ = 1000000;
                furnaceScreenBlock = Block::Furnace;
                FurnaceState& screenSlots = furnaces.open(furnaceX, furnaceY, furnaceZ);
                screenSlots = FurnaceState{};
                if (nautilus->isSaddled()) {
                    screenSlots.input =
                        ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::Saddle};
                }
                furnaceNautilusMode = true;
                inventoryUI.setNautilusMode(true);
                furnaceOpen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
                shearedSheep = true;
            } else if (nautilus->isTamed() && nautilus->isSaddled() && !nautilus->isBaby() &&
                       !(nautilusHand.count > 0 &&
                         (nautilusHand.isCraftItem() // BREED_NAUTILUS
                              ? nautilusHand.craftItem == CraftItem::Pufferfish
                              : nautilusHand.type == Block::Seagrass))) {
                riddenNautilus = nautilus;
                player.setRiding(true);
                shearedSheep = true;
            }
        }
        // VILLAGER_TRADES: right-click a villager that has a job to open the trading screen.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Villager) {
            Villager* tradeVillager = static_cast<Villager*>(meleeTarget);
            if (tradeVillager->trader().canTrade() && !tradeVillager->dying &&
                !tradeVillager->dead) {
                merchantVillager = tradeVillager;
                setMerchantTrading(merchantVillager, true); // it stops and looks at the player
                tradeMenu.open(tradeVillager->trader(), raid.tradeBonus()); // RAID: hero
                merchantOpen = true;
                merchantWheelRows = 0;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            }
            shearedSheep = true; // the click is used up: nothing is placed
        }
        // LEADS: right click a mob with a lead to leash it, again to let it go; click a fence
        // to tie the mobs you are leading.
        if (rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease) {
            if (mobInFront && meleeTarget != nullptr && leads::canLeash(meleeTarget->mobType()) &&
                !meleeTarget->dying) {
                const std::size_t heldSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
                const bool holdsLead = inventory.slot(heldSlot).craftItem == CraftItem::Lead;
                if (meleeTarget->leashed && meleeTarget->leashHolder == nullptr) {
                    meleeTarget->leashed = meleeTarget->leashTied = false;
                    (void)inventory.add(CraftItem::Lead, 1);
                    shearedSheep = true;
                } else if (holdsLead) {
                    meleeTarget->leashed = true;
                    meleeTarget->leashTied = false;
                    meleeTarget->leashHolder = nullptr;
                    meleeTarget->leashEnd = player.position();
                    (void)inventory.remove(heldSlot, 1);
                    shearedSheep = true;
                }
            } else if (!mobInFront && hasTarget) {
                Block clicked = Block::Air;
                if (world.tryGetBlockAtWorld(target.block.x, target.block.y, target.block.z,
                                             clicked) &&
                    isFenceBlock(clicked) &&
                    leads::tieToFence(entityManager, target.block.x, target.block.y,
                                      target.block.z))
                    shearedSheep = true; // nothing is placed
            }
        }
        // WANDERING_TRADER: same trading screen as the villagers.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::WanderingTrader && !meleeTarget->dying &&
            !meleeTarget->dead) {
            auto* trader = static_cast<WanderingTrader*>(meleeTarget);
            merchantVillager = trader;
            trader->setTrading(true);
            trader->yaw = std::atan2(player.position().x - trader->position.x,
                                     player.position().z - trader->position.z) *
                          57.29577951f; // looks at the customer
            tradeMenu.open(trader->trader());
            merchantOpen = true;
            merchantWheelRows = 0;
            craftingOpen = true;
            craftingGridSize = 3;
            recipeBook.close();
            glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
            firstMouse = true;
            shearedSheep = true; // the click is used up
        }
        // MILK_BUCKET: an empty bucket used on an adult cow or mooshroom fills with
        // milk.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Cow) {
            const std::size_t milkSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& milkHeld = inventory.slot(milkSlot);
            if (milkHeld.isCraftItem() && milkHeld.craftItem == CraftItem::Bucket &&
                !animalIsBaby(*static_cast<Cow*>(meleeTarget), 0) &&
                inventory.remove(milkSlot, 1)) {
                (void)inventory.add(CraftItem::MilkBucket, 1);
                soundManager.playGlobalSound(MobSound::WaterBucketFill);
                shearedSheep = true; // the click is used up
            }
        }
        // AXOLOTL_BUCKET: a water bucket used on an axolotl scoops it up (the
        // axolotl is removed).
        static int axolotlBucketVariant = 0; // variant of the last scooped axolotl
        bool axolotlCaptured = false;
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Axolotl && !meleeTarget->dying &&
            !meleeTarget->dead) {
            const std::size_t bucketSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack bucketHeld = inventory.slot(bucketSlot);
            if (bucketHeld.isCraftItem() && bucketHeld.craftItem == CraftItem::WaterBucket &&
                bucketHeld.count > 0) {
                Inventory candidate = inventory;
                const bool swapped =
                    bucketHeld.count == 1
                        ? candidate.setSlot(bucketSlot, {Block::Air, 1, ToolType::None, 0,
                                                         CraftItem::AxolotlBucket})
                        : (candidate.remove(bucketSlot, 1) &&
                           candidate.add(CraftItem::AxolotlBucket, 1) == 0);
                if (swapped) {
                    inventory = candidate;
                    axolotlBucketVariant =
                        static_cast<int>(static_cast<Axolotl*>(meleeTarget)->variant());
                    meleeTarget->dead = true;
                    axolotlCaptured = true;
                    shearedSheep = true; // the click is used up
                    soundManager.playGlobalSound(MobSound::AxolotlBucketFill);
                }
            }
        }
        // TADPOLE_BUCKET: a water bucket used on a tadpole scoops it up (it is
        // removed).
        static int tadpoleBucketVariant = 0; // frog variant of the last scooped tadpole
        if (!axolotlCaptured && mobInFront && rightClicked && !inventoryOpen && !craftingOpen &&
            !signEditorOpen && !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Tadpole && !meleeTarget->dying &&
            !meleeTarget->dead) {
            const std::size_t tadpoleSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack tadpoleHeld = inventory.slot(tadpoleSlot);
            if (tadpoleHeld.isCraftItem() && tadpoleHeld.craftItem == CraftItem::WaterBucket &&
                tadpoleHeld.count > 0) {
                Inventory candidate = inventory;
                const bool swapped =
                    tadpoleHeld.count == 1
                        ? candidate.setSlot(tadpoleSlot, {Block::Air, 1, ToolType::None, 0,
                                                          CraftItem::TadpoleBucket})
                        : (candidate.remove(tadpoleSlot, 1) &&
                           candidate.add(CraftItem::TadpoleBucket, 1) == 0);
                if (swapped) {
                    inventory = candidate;
                    tadpoleBucketVariant =
                        static_cast<int>(static_cast<Tadpole*>(meleeTarget)->variant());
                    meleeTarget->dead = true;
                    axolotlCaptured = true; // the click is used up (no pouring)
                    shearedSheep = true;
                    soundManager.playGlobalSound(MobSound::WaterBucketFill);
                }
            }
        }
        // FISH_BUCKET: a water bucket used on a fish scoops it up (the fish is
        // removed).
        static int tropicalBucketVariant = static_cast<int>(FishModel::Variant::TropicalA1);
        if (!axolotlCaptured && mobInFront && rightClicked && !inventoryOpen && !craftingOpen &&
            !signEditorOpen && !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Fish && !meleeTarget->dying && !meleeTarget->dead) {
            const std::size_t fishSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack fishHeld = inventory.slot(fishSlot);
            if (fishHeld.isCraftItem() && fishHeld.craftItem == CraftItem::WaterBucket &&
                fishHeld.count > 0) {
                const FishModel::Variant scooped = static_cast<Fish*>(meleeTarget)->fishVariant();
                const CraftItem fishBucket =
                    scooped == FishModel::Variant::Cod          ? CraftItem::CodBucket
                    : scooped == FishModel::Variant::Salmon     ? CraftItem::SalmonBucket
                    : scooped == FishModel::Variant::Pufferfish ? CraftItem::PufferfishBucket
                                                                : CraftItem::TropicalFishBucket;
                Inventory candidate = inventory;
                const bool swapped =
                    fishHeld.count == 1
                        ? candidate.setSlot(fishSlot,
                                            {Block::Air, 1, ToolType::None, 0, fishBucket})
                        : (candidate.remove(fishSlot, 1) && candidate.add(fishBucket, 1) == 0);
                if (swapped) {
                    inventory = candidate;
                    if (fishBucket == CraftItem::TropicalFishBucket) {
                        tropicalBucketVariant = static_cast<int>(scooped);
                    }
                    meleeTarget->dead = true;
                    axolotlCaptured = true; // the click is used up (no pouring)
                    shearedSheep = true;
                    soundManager.playGlobalSound(MobSound::WaterBucketFill);
                }
            }
        }
        // MAPS: right click with an empty map makes a map of the area around the
        // player.
        if (!axolotlCaptured && rightClicked && !inventoryOpen && !craftingOpen &&
            !signEditorOpen && !worldMouseBlockedUntilRelease) {
            const std::size_t mapSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack mapHeld = inventory.slot(mapSlot);
            if (mapHeld.isCraftItem() && mapHeld.craftItem == CraftItem::EmptyMap &&
                mapHeld.count > 0) {
                const int mapId =
                    MapSystem::createMap(static_cast<int>(std::floor(player.position().x)),
                                         static_cast<int>(std::floor(player.position().z)));
                if (mapId > 0) {
                    const ItemStack filledMap{Block::Air, 1, ToolType::None, mapId,
                                              CraftItem::FilledMap};
                    Inventory candidate = inventory;
                    bool made = false;
                    if (mapHeld.count == 1) {
                        made = candidate.setSlot(mapSlot, filledMap);
                    } else if (candidate.remove(mapSlot, 1)) {
                        for (std::size_t index = 0; index < Inventory::SlotCount && !made;
                             ++index) {
                            if (candidate.slot(index).empty()) {
                                made = candidate.setSlot(index, filledMap);
                            }
                        }
                    }
                    if (made) {
                        inventory = candidate;
                        axolotlCaptured = true; // the click is used up
                        shearedSheep = true;
                    }
                }
            }
        }
        // BUCKET: scoop water with an empty bucket, pour it with a full one.
        bool usedBucket = false;
        bool usedGlassBottle = false;
        bool drankPotion = false;
        if (!inventoryOpen && !craftingOpen && !signEditorOpen && !worldMouseBlockedUntilRelease &&
            rightClicked) {
            const CraftItem heldItem = inventory.selectedStack().craftItem;
            usedBucket = !axolotlCaptured // AXOLOTL_BUCKET
                         && useBucket(world, inventory, camera.position, camera.forward(),
                                      InteractionDistance, hasTarget ? &target : nullptr);
            usedGlassBottle =
                !usedBucket && useGlassBottle(world, inventory, camera.position, camera.forward(),
                                              InteractionDistance, hasTarget ? &target : nullptr);
            if (usedGlassBottle && hasTarget &&
                redstone::isBeeNest(target.blockType)) { // BEE_ANGER: honey taken
                angerBeesAround(
                    entityManager,
                    {target.block.x + 0.5f, target.block.y + 0.5f, target.block.z + 0.5f}, 16.0f,
                    40.0f);
            }
            // TADPOLE_BUCKET: the Bucket of Tadpole was emptied: the tadpole swims
            // out.
            if (usedBucket && hasTarget && heldItem == CraftItem::TadpoleBucket) {
                const BlockPosition tadpoleCells[2] = {target.placement, target.block};
                for (const BlockPosition& tadpoleCell : tadpoleCells) {
                    Block tadpoleBlock = Block::Air;
                    if (world.tryGetBlockAtWorld(tadpoleCell.x, tadpoleCell.y, tadpoleCell.z,
                                                 tadpoleBlock) &&
                        tadpoleBlock == Block::Water) {
                        entityManager.spawn(std::make_unique<Tadpole>(
                            Vec3{static_cast<float>(tadpoleCell.x) + 0.5f,
                                 static_cast<float>(tadpoleCell.y) + 0.3f,
                                 static_cast<float>(tadpoleCell.z) + 0.5f},
                            static_cast<FrogModel::Variant>(tadpoleBucketVariant)));
                        break;
                    }
                }
            }
            // FISH_BUCKET: a fish bucket was emptied: the fish swims out.
            if (usedBucket && hasTarget &&
                (heldItem == CraftItem::CodBucket || heldItem == CraftItem::SalmonBucket ||
                 heldItem == CraftItem::PufferfishBucket ||
                 heldItem == CraftItem::TropicalFishBucket)) {
                const FishModel::Variant releasedFish =
                    heldItem == CraftItem::CodBucket      ? FishModel::Variant::Cod
                    : heldItem == CraftItem::SalmonBucket ? FishModel::Variant::Salmon
                    : heldItem == CraftItem::PufferfishBucket
                        ? FishModel::Variant::Pufferfish
                        : static_cast<FishModel::Variant>(tropicalBucketVariant);
                const BlockPosition fishCells[2] = {target.placement, target.block};
                for (const BlockPosition& fishCell : fishCells) {
                    Block fishBlock = Block::Air;
                    if (world.tryGetBlockAtWorld(fishCell.x, fishCell.y, fishCell.z, fishBlock) &&
                        fishBlock == Block::Water) {
                        entityManager.spawn(
                            std::make_unique<Fish>(Vec3{static_cast<float>(fishCell.x) + 0.5f,
                                                        static_cast<float>(fishCell.y) + 0.3f,
                                                        static_cast<float>(fishCell.z) + 0.5f},
                                                   releasedFish));
                        break;
                    }
                }
            }
            // AXOLOTL_BUCKET: the Axolotl Bucket was emptied: the axolotl swims out.
            if (usedBucket && heldItem == CraftItem::AxolotlBucket && hasTarget) {
                const BlockPosition releaseCells[2] = {target.placement, target.block};
                for (const BlockPosition& releaseCell : releaseCells) {
                    Block releaseBlock = Block::Air;
                    if (world.tryGetBlockAtWorld(releaseCell.x, releaseCell.y, releaseCell.z,
                                                 releaseBlock) &&
                        releaseBlock == Block::Water) {
                        entityManager.spawn(std::make_unique<Axolotl>(
                            Vec3{static_cast<float>(releaseCell.x) + 0.5f,
                                 static_cast<float>(releaseCell.y) + 0.3f,
                                 static_cast<float>(releaseCell.z) + 0.5f},
                            static_cast<AxolotlModel::Variant>(axolotlBucketVariant), false));
                        break;
                    }
                }
            }
            if (usedBucket || usedGlassBottle) {
                soundManager.playGlobalSound(heldItem == CraftItem::Bucket ||
                                                     heldItem == CraftItem::EmptyGlassBottle
                                                 ? MobSound::WaterBucketFill
                                                 : MobSound::WaterBucketEmpty);
            }
        }
        // HOLD_TO_DRINK: hold the right mouse button for DrinkSeconds. The hand
        // reuses the eating animation; the effect only starts when the drink is
        // finished.
        {
            const std::size_t selected = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack heldPotion =
                inventory.slot(selected); // copy: remove() may empty the slot
            const bool potionInHand =
                heldPotion.isCraftItem() &&
                (isDrinkablePotion(heldPotion.craftItem) ||
                 heldPotion.craftItem == CraftItem::MilkBucket || // MILK_BUCKET
                 heldPotion.craftItem == CraftItem::OminousBottle);
            const bool canDrink = potionInHand && rightMouseDown && !inventoryOpen &&
                                  !craftingOpen && !signEditorOpen &&
                                  !worldMouseBlockedUntilRelease;
            if (drinkTimer >= 0.0f && (!canDrink || selected != drinkSlot)) {
                drinkTimer = -1.0f; // released, switched slot or opened a screen
            }
            if (canDrink && drinkTimer < 0.0f && rightClicked && !usedBucket && !usedGlassBottle) {
                drinkTimer = 0.0f;
                drinkSlot = selected;
                drinkSoundTimer = EatFirstBiteSeconds;
                drankPotion = true; // this click starts drinking: no other right-click action
            } else if (canDrink && drinkTimer >= 0.0f) {
                drinkTimer += deltaTime;
                drinkSoundTimer -= deltaTime;
                if (drinkTimer >= DrinkSeconds) {
                    drinkTimer = -1.0f;
                    if (inventory.remove(selected, 1)) {
                        if (heldPotion.craftItem == CraftItem::SpeedPotion) {
                            statusEffects.add(EffectType::Speed, 180.0f);
                        } else if (heldPotion.craftItem == CraftItem::FireResistancePotion) {
                            statusEffects.add(EffectType::FireResistance, 180.0f);
                        } else if (heldPotion.craftItem == CraftItem::NightVisionPotion) {
                            statusEffects.add(EffectType::NightVision, 180.0f);
                        } else if (heldPotion.craftItem == CraftItem::RegenerationPotion) {
                            statusEffects.add(EffectType::Regeneration, 45.0f);
                        } else if (heldPotion.craftItem == CraftItem::WaterBreathingPotion) {
                            statusEffects.add(EffectType::WaterBreathing, 180.0f);
                        } else if (heldPotion.craftItem == CraftItem::JumpBoostPotion) {
                            statusEffects.add(EffectType::JumpBoost, 180.0f);
                        } else if (heldPotion.craftItem == CraftItem::SlownessPotion) {
                            statusEffects.add(EffectType::Slowness,
                                              90.0f); // FERMENTED_SPIDER_EYE
                        } else if (heldPotion.craftItem == CraftItem::InvisibilityPotion) {
                            statusEffects.add(EffectType::Invisibility,
                                              180.0f); // INVISIBILITY
                        } else if (heldPotion.craftItem ==
                                   CraftItem::SlowFallingPotion) { // REDSTONE_SLOW_FALLING
                            statusEffects.add(EffectType::SlowFalling, 90.0f);
                        } else if (heldPotion.craftItem ==
                                   CraftItem::PoisonPotion) { // REDSTONE_POISON_POTION
                            statusEffects.add(EffectType::Poison, 45.0f);
                        } else if (heldPotion.craftItem == CraftItem::StrengthPotion) { // REDSTONE_STRENGTH_POTION
                            statusEffects.add(EffectType::Strength, 180.0f);
                        } else if (heldPotion.craftItem == CraftItem::WeaknessPotion) {
                            statusEffects.add(EffectType::Weakness, 90.0f);
                        } else if (heldPotion.craftItem == CraftItem::HarmingPotion) {
                            // Harming is instant magic damage: armor does not help.
                            if (survival.damage(6.0f, 0))
                                soundManager.playGlobalSound(MobSound::PlayerHurt);
                            spawnDescribedPotionBurst(player.position(), 0.40f, 0.05f,
                                                      0.07f); // POTION_FX
                        } else if (heldPotion.craftItem == CraftItem::OminousBottle) {
                            raid.giveBadOmen(); // OMINOUS_BOTTLE
                        } else if (heldPotion.craftItem == CraftItem::MilkBucket) {
                            statusEffects.clear(); // MILK_BUCKET: milk cures every effect
                            raid.clearBadOmen();   // RAID
                        } else {
                            (void)survival.heal(8.0f); // Healing is instant, not a timed effect
                            spawnDescribedPotionBurst(player.position(), 0.97f, 0.14f,
                                                      0.14f); // POTION_FX
                        }
                        if (heldPotion.craftItem != CraftItem::OminousBottle) { // it is used up
                            (void)inventory.add(heldPotion.craftItem == CraftItem::MilkBucket
                                                    ? CraftItem::Bucket
                                                    : CraftItem::EmptyGlassBottle,
                                                1);
                        }
                        drankPotion = true;
                    }
                } else if (drinkSoundTimer <= 0.0f) {
                    soundManager.playGlobalSound(MobSound::PlayerEat);
                    drinkSoundTimer += EatBiteInterval;
                }
            }
        }
        // BRUSH: brushing a calm armadillo drops a scute and wears the brush down.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Armadillo) {
            const std::size_t brushSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& brushHeld = inventory.slot(brushSlot);
            Armadillo* brushedArmadillo = static_cast<Armadillo*>(meleeTarget);
            if (brushHeld.isTool() && brushHeld.tool == ToolType::Brush &&
                !brushedArmadillo->isRolledUp()) {
                brushedArmadillo->pendingSounds.push_back(MobSound::ArmadilloBrush);
                brushedArmadillo->pendingSounds.push_back(MobSound::ArmadilloScuteDrop);
                ItemStack scute;
                scute.craftItem = CraftItem::ArmadilloScute;
                scute.count = 1;
                brushedArmadillo->pendingDrops.push_back(scute);
                inventory.damageTool(brushSlot, ToolType::Brush, 13);
                shearedSheep = true; // the click is used up
            }
        }
        // SNOWBALL_THROW: right click with a snowball in hand throws it.
        bool threwSnowball = false;
        if (rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease) {
            const std::size_t snowSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& snowHeld = inventory.slot(snowSlot);
            const CraftItem thrownItem = snowHeld.craftItem; // REDSTONE_ENDER_PEARL
            if (snowHeld.isCraftItem() &&
                (thrownItem == CraftItem::Snowball || thrownItem == CraftItem::EnderPearl ||
                 isSplashPotion(thrownItem)) /* REDSTONE_SPLASH_POTIONS */
                && snowHeld.count > 0 && inventory.remove(snowSlot, 1)) {
                const Vec3 f = camera.forward();
                droppedItems.spawnProjectile(
                    thrownItem,
                    Vec3{camera.position.x + f.x * 0.5f, camera.position.y - 0.12f + f.y * 0.5f,
                         camera.position.z + f.z * 0.5f},
                    isSplashPotion(thrownItem)
                        ? Vec3{f.x * 14.0f, f.y * 14.0f + 3.5f, f.z * 14.0f}
                        : Vec3{f.x * 22.0f, f.y * 22.0f + 1.0f, f.z * 22.0f});
                soundManager.playBreak(Block::Snow);
                threwSnowball = true;
            }
        }
        // PLAYER_BOW: hold the right mouse button with a bow in hand to draw it,
        // release to shoot.
        {
            static float bowDrawSeconds = 0.0f;
            bowHandFrame = 0; // BOW_ANIM
            const std::size_t bowSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& bowHeld = inventory.slot(bowSlot);
            const bool holdingBow =
                bowHeld.isCraftItem() && bowHeld.craftItem == CraftItem::Bow && bowHeld.count > 0;
            const bool bowUsable = holdingBow && !inventoryOpen && !craftingOpen &&
                                   !signEditorOpen && !worldMouseBlockedUntilRelease &&
                                   inventory.count(CraftItem::Arrow) > 0;
            if (bowUsable && rightMouseDown) {
                bowDrawSeconds = std::min(bowDrawSeconds + deltaTime, 1.0f);
                bowHandFrame = bowDrawSeconds >= 0.9f ? 3 : (bowDrawSeconds >= 0.65f ? 2 : 1);
            } else {
                if (bowUsable && bowDrawSeconds >= 0.15f) {
                    const float drawn = bowDrawSeconds; // vanilla: (f * f + f * 2) / 3
                    const float power = std::min(1.0f, (drawn * drawn + drawn * 2.0f) / 3.0f);
                    bool paid = false;
                    for (std::size_t arrowSlot = 0; arrowSlot < Inventory::SlotCount && !paid;
                         ++arrowSlot) {
                        const ItemStack& stack = inventory.slot(arrowSlot);
                        if (stack.isCraftItem() && stack.craftItem == CraftItem::Arrow &&
                            stack.count > 0) {
                            paid = inventory.remove(arrowSlot, 1);
                        }
                    }
                    if (paid) {
                        const Vec3 f = camera.forward();
                        const float speed = 40.0f * power;
                        // ENCHANT_EFFECTS: Power I = +50% damage ... Power V = +150%
                        const int powerLevel =
                            bowHeld.extraEnchantments[enchantmentIndex(EnchantmentId::Power)];
                        const float baseShotDamage = power >= 1.0f ? 9.0f : std::ceil(6.0f * power);
                        const float shotDamage =
                            powerLevel > 0 ? baseShotDamage *
                                                 (1.0f + 0.25f * static_cast<float>(powerLevel + 1))
                                           : baseShotDamage;
                        entityManager.spawn(std::make_unique<Arrow>(
                            Vec3{camera.position.x + f.x * 0.6f,
                                 camera.position.y - 0.1f + f.y * 0.6f,
                                 camera.position.z + f.z * 0.6f},
                            Vec3{f.x * speed, f.y * speed, f.z * speed}, true, shotDamage));
                        soundManager.playGlobalSound(MobSound::BowShoot);
                        inventory.damageBow(bowSlot); // BOW_PICKUP_DURABILITY: one use per shot
                    }
                }
                bowDrawSeconds = 0.0f;
            }
        }
        // REDSTONE_TRIDENT_ITEM: hold the right mouse button with a trident for 0.5 s, release to
        // throw it.
        {
            float& tridentChargeSeconds = g_tridentChargeSeconds; // REDSTONE_TRIDENT_CHARGE
            const std::size_t tridentSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& tridentHeld = inventory.slot(tridentSlot);
            const bool tridentUsable = tridentHeld.isCraftItem() &&
                                       tridentHeld.craftItem == CraftItem::Trident &&
                                       tridentHeld.count > 0 && !inventoryOpen && !craftingOpen &&
                                       !signEditorOpen && !worldMouseBlockedUntilRelease;
            if (tridentUsable && rightMouseDown) {
                tridentChargeSeconds = std::min(tridentChargeSeconds + deltaTime, 1.0f);
            } else {
                // REDSTONE_TRIDENT_RIPTIDE: a Riptide trident is not thrown: it launches the player
                // when it is wet
                const int riptideLevel =
                    tridentUsable
                        ? tridentHeld.extraEnchantments[enchantmentIndex(EnchantmentId::Riptide)]
                        : 0;
                if (riptideLevel > 0 && tridentChargeSeconds >= 0.5f) {
                    const int riptideX = static_cast<int>(std::floor(camera.position.x));
                    const int riptideZ = static_cast<int>(std::floor(camera.position.z));
                    bool riptideWet = player.inWater();
                    if (!riptideWet && worldWeatherIntensity > 0.3f) {
                        const BiomeType riptideBiome = world.biomeAtWorld(riptideX, riptideZ);
                        const bool coldBiome = riptideBiome == BiomeType::SnowyPlains ||
                                               riptideBiome == BiomeType::IceSpikes ||
                                               riptideBiome == BiomeType::SnowySlopes ||
                                               riptideBiome == BiomeType::Grove ||
                                               riptideBiome == BiomeType::FrozenPeaks ||
                                               riptideBiome == BiomeType::JaggedPeaks ||
                                               riptideBiome == BiomeType::FrozenOcean ||
                                               riptideBiome == BiomeType::DeepFrozenOcean ||
                                               riptideBiome == BiomeType::FrozenRiver ||
                                               riptideBiome == BiomeType::SnowyTaiga;
                        bool openToSky = !coldBiome;
                        const int riptideY = static_cast<int>(std::floor(camera.position.y));
                        for (int up = 1; up < 64 && openToSky; ++up) {
                            Block above = Block::Air;
                            if (world.tryGetBlockAtWorld(riptideX, riptideY + up, riptideZ,
                                                         above) &&
                                above != Block::Air && !isPlantBlock(above) && !isWaterBlock(above))
                                openToSky = false;
                        }
                        riptideWet = openToSky;
                    }
                    if (riptideWet) {
                        const Vec3 look = camera.forward();
                        const float launch =
                            8.0f + 6.0f * static_cast<float>(riptideLevel); // 14 / 20 / 26 blocks/s
                        player.addImpulse(
                            {look.x * launch,
                             std::max(look.y * launch, player.isGrounded() ? 3.0f : 0.0f),
                             look.z * launch});
                        g_riptideSpinSeconds = 0.9f;
                        g_riptideHit.clear();
                        soundManager.playGlobalSound(
                            riptideLevel >= 3 ? MobSound::TridentRiptide3
                            : riptideLevel == 2
                                ? MobSound::TridentRiptide2
                                : MobSound::TridentRiptide1); /* REDSTONE_TRIDENT_SOUNDS */
                    }
                }
                const int thrownLoyalty = tridentHeld.extraEnchantments[enchantmentIndex(
                    EnchantmentId::Loyalty)]; // REDSTONE_TRIDENT_ENCHANTS
                const int thrownImpaling =
                    tridentHeld.extraEnchantments[enchantmentIndex(EnchantmentId::Impaling)];
                if (tridentUsable && riptideLevel == 0 && tridentChargeSeconds >= 0.5f &&
                    inventory.remove(tridentSlot, 1)) { /* REDSTONE_TRIDENT_RIPTIDE */
                    const Vec3 f = camera.forward();
                    auto thrownTrident = std::make_unique<Arrow>(
                        Vec3{camera.position.x + f.x * 0.6f, camera.position.y - 0.1f + f.y * 0.6f,
                             camera.position.z + f.z * 0.6f},
                        Vec3{f.x * 32.0f, f.y * 32.0f, f.z * 32.0f}, true, 8.0f);
                    thrownTrident->setTrident(true);
                    thrownTrident->setTridentEnchants(thrownLoyalty,
                                                      thrownImpaling); // REDSTONE_TRIDENT_ENCHANTS
                    entityManager.spawn(std::move(thrownTrident));
                    soundManager.playGlobalSound(
                        MobSound::TridentThrow); /* REDSTONE_TRIDENT_SOUNDS */
                }
                tridentChargeSeconds = 0.0f;
            }
        }
        // REDSTONE_TRIDENT_RIPTIDE: spin attack, every mob touched while the launch lasts takes 8
        // damage once
        if (g_riptideSpinSeconds > 0.0f) {
            g_riptideSpinSeconds -= deltaTime;
            const Vec3 spinCenter{player.position().x, player.position().y + 0.9f,
                                  player.position().z};
            for (const auto& spinEntity : entityManager.entities()) {
                Entity* touched = spinEntity.get();
                if (touched->mobType() == MobType::Arrow || g_riptideHit.count(touched) != 0)
                    continue;
                const float sx = touched->position.x - spinCenter.x;
                const float sz = touched->position.z - spinCenter.z;
                const float sy = touched->position.y + touched->height * 0.5f - spinCenter.y;
                if (sx * sx + sz * sz + sy * sy > 1.8f * 1.8f)
                    continue;
                g_riptideHit.insert(touched);
                const Vec3 away = camera.forward();
                touched->hurt(8.0f, {away.x * 4.0f, 3.0f, away.z * 4.0f}, true);
            }
        }
        // WOLF_BEG_SHAKE: wolves tilt their heads at a bone (wild) or at meat /
        // fish (tamed) in the player's hand.
        {
            const ItemStack& begHeld =
                inventory.slot(Inventory::MainSlotCount + inventory.selectedHotbar());
            const bool begItem = begHeld.isCraftItem() && begHeld.count > 0;
            Wolf::playerHoldsBone = begItem && begHeld.craftItem == CraftItem::Bone;
            Wolf::playerHoldsTreat = begItem && Wolf::isFood(begHeld.craftItem);
        }
        // WOLF_FEED (FISH_WORLD): cooked cod / cooked salmon heal a hurt wolf.
        bool fedWolf = false;
        // WOLF_TAME: a bone tames a wild wolf that is not angry (1 chance in 3 per
        // bone).
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Wolf && !meleeTarget->dying) {
            Wolf* boneWolf = static_cast<Wolf*>(meleeTarget);
            const std::size_t boneSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& boneHeld = inventory.slot(boneSlot);
            if (!boneWolf->isTamed() && !boneWolf->isAngry() && boneHeld.isCraftItem() &&
                boneHeld.count > 0 && boneHeld.craftItem == CraftItem::Bone &&
                inventory.remove(boneSlot, 1)) {
                if (naturalMobSpawnRandom() % 3U == 0U) {
                    boneWolf->tame();
                    boneWolf->heartBurst = 7;
                }
                fedWolf = true;
                shearedSheep = true; // the click is used up
            }
        }
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Wolf && !meleeTarget->dying && !fedWolf // WOLF_TAME
            && meleeTarget->health < static_cast<Wolf*>(meleeTarget)->maxHealthValue()) {
            const std::size_t wolfSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& wolfHeld = inventory.slot(wolfSlot);
            if (wolfHeld.isCraftItem() && wolfHeld.count > 0 &&
                (wolfHeld.craftItem == CraftItem::CookedCod ||
                 wolfHeld.craftItem == CraftItem::CookedSalmon ||
                 (static_cast<Wolf*>(meleeTarget)->isTamed() // WOLF_TAME
                  && Wolf::isFood(wolfHeld.craftItem)))) {
                const float heal =
                    static_cast<Wolf*>(meleeTarget)->isTamed()
                        ? static_cast<float>(foodNutrition(wolfHeld.craftItem))
                        : (wolfHeld.craftItem == CraftItem::CookedCod ? 10.0f : 12.0f);
                if (inventory.remove(wolfSlot, 1)) {
                    meleeTarget->health =
                        std::min(static_cast<Wolf*>(meleeTarget)->maxHealthValue(),
                                 meleeTarget->health + heal);
                    meleeTarget->pendingSounds.push_back(MobSound::WolfSay);
                    fedWolf = true;
                    shearedSheep = true; // the click is used up
                }
            }
        }
        // DOLPHIN: raw cod / raw salmon on a dolphin: it eats it (heals, calms
        // down).
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Dolphin && !meleeTarget->dying && !fedWolf) {
            const std::size_t dolphinSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& dolphinHeld = inventory.slot(dolphinSlot);
            if (dolphinHeld.isCraftItem() && dolphinHeld.count > 0 &&
                static_cast<Dolphin*>(meleeTarget)->tryFeed(dolphinHeld.craftItem) &&
                inventory.remove(dolphinSlot, 1)) {
                fedWolf = true; // the click is used up (no eating the fish, no placing)
                shearedSheep = true;
            }
        }
        // TURTLE: seagrass on a baby turtle makes it grow up faster.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Turtle && meleeTarget->isBaby() &&
            !meleeTarget->dying && !fedWolf) {
            const std::size_t turtleSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& turtleFood = inventory.slot(turtleSlot);
            if (!turtleFood.isCraftItem() && turtleFood.count > 0 &&
                turtleFood.type == Block::Seagrass &&
                static_cast<Turtle*>(meleeTarget)->tryFeedSeagrass() &&
                inventory.remove(turtleSlot, 1)) {
                fedWolf = true; // the click is used up (no placing the seagrass)
                shearedSheep = true;
            }
        }
        // FISH_BUCKET: a Bucket of Tropical Fish on an adult axolotl: it falls in
        // love and the empty bucket comes back.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Axolotl && !meleeTarget->dying && !fedWolf) {
            const std::size_t axolotlFeedSlot =
                Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack axolotlFeed = inventory.slot(axolotlFeedSlot);
            if (axolotlFeed.isCraftItem() &&
                axolotlFeed.craftItem == CraftItem::TropicalFishBucket && axolotlFeed.count > 0 &&
                Breeding::tryFeed(*meleeTarget, CraftItem::TropicalFish)) {
                Inventory candidate = inventory;
                const bool swapped =
                    axolotlFeed.count == 1
                        ? candidate.setSlot(axolotlFeedSlot,
                                            {Block::Air, 1, ToolType::None, 0, CraftItem::Bucket})
                        : (candidate.remove(axolotlFeedSlot, 1) &&
                           candidate.add(CraftItem::Bucket, 1) == 0);
                if (swapped)
                    inventory = candidate;
                fedWolf = true; // the click is used up
                shearedSheep = true;
            }
        }
        // BREEDING: the right food on an animal puts an adult in love (a baby grows
        // faster).
        bool fedAnimal = false;
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr && !meleeTarget->dying) {
            const std::size_t feedSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& feedHeld = inventory.slot(feedSlot);
            if (feedHeld.count > 0 // HAY_BALE: items and blocks
                && (feedHeld.isCraftItem() ? Breeding::tryFeed(*meleeTarget, feedHeld.craftItem)
                                           : Breeding::tryFeedBlock(*meleeTarget, feedHeld.type)) &&
                inventory.remove(feedSlot, 1)) {
                fedAnimal = true;
                shearedSheep = true; // the click is used up
            }
        }
        // WOLF_COLLAR_DYE: a dye on a tamed wolf changes the colour of its collar
        // (the same colour: it sits as before).
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Wolf && !meleeTarget->dying && !fedWolf &&
            !fedAnimal && !threwSnowball && !shearedSheep &&
            static_cast<Wolf*>(meleeTarget)->isTamed()) {
            const std::size_t collarSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& collarHeld = inventory.slot(collarSlot);
            if (collarHeld.isCraftItem() && collarHeld.count > 0 &&
                isDyeItem(collarHeld.craftItem)) {
                const int newCollar = static_cast<int>(dyeColorOf(collarHeld.craftItem));
                Wolf* collarWolf = static_cast<Wolf*>(meleeTarget);
                if (newCollar != collarWolf->collarColor() && inventory.remove(collarSlot, 1)) {
                    collarWolf->setCollarColor(newCollar);
                    collarWolf->pendingSounds.push_back(MobSound::WolfSay);
                    fedWolf = true; // the click is used up (the wolf does not sit)
                    shearedSheep = true;
                }
            }
        }
        // WOLF_TAME: right click on a tamed wolf (nothing else used the click): it
        // sits / stands up.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Wolf && !meleeTarget->dying && !fedWolf &&
            !fedAnimal && !threwSnowball && !shearedSheep &&
            static_cast<Wolf*>(meleeTarget)->isTamed()) {
            static_cast<Wolf*>(meleeTarget)->toggleSit();
            fedWolf = true; // the click is used up (no eating, no placing)
            shearedSheep = true;
        }
        // CAT: a dye on a tamed cat changes its collar; any other right click (nothing else used
        // it) makes it sit / stand up.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Cat && !meleeTarget->dying && !fedWolf &&
            !fedAnimal && !threwSnowball && !shearedSheep &&
            static_cast<Cat*>(meleeTarget)->isTamed()) {
            Cat* tamedCat = static_cast<Cat*>(meleeTarget);
            const std::size_t catSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& catHeld = inventory.slot(catSlot);
            if (catHeld.isCraftItem() && catHeld.count > 0 && isDyeItem(catHeld.craftItem)) {
                const int newCollar = static_cast<int>(dyeColorOf(catHeld.craftItem));
                if (newCollar != tamedCat->collarColor() && inventory.remove(catSlot, 1))
                    tamedCat->setCollarColor(newCollar);
            } else {
                tamedCat->toggleSit();
            }
            fedWolf = true; // the click is used up (no eating, no placing)
            shearedSheep = true;
        }
        bool ateFood = false;
        // EATING_PARTICLES: crumbs of the eaten food fly out of the mouth (first
        // person only).
        const auto spawnEatCrumbs = [&](CraftItem food, std::size_t amount) {
            if (thirdPerson)
                return;
            const int tile = craftItemUiTile(food);
            if (tile < 0)
                return;
            const Vec3 f = camera.forward();
            const Vec3 mouth{camera.position.x + f.x * 0.45f,
                             camera.position.y - 0.2f + f.y * 0.45f,
                             camera.position.z + f.z * 0.45f};
            breakParticles.spawnEatBurst(tile, mouth, f, amount);
        };
        // HOLD_TO_EAT: hold the right mouse button for foodEatSeconds(), a bite
        // every 0.2 s.
        {
            const std::size_t selected = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& held = inventory.slot(selected);
            const bool plantingRootCrop =
                hasTarget && isFarmlandBlock(target.blockType) && held.isCraftItem() &&
                (held.craftItem == CraftItem::Carrot || held.craftItem == CraftItem::Potato);
            const bool harvestingSweetBerries =
                hasTarget && (target.blockType == Block::SweetBerryBush2 ||
                              target.blockType == Block::SweetBerryBush3);
            // LUSH_GLOW_EAT: glow berries plant a cave vine on the underside of a
            // block and are picked off a lit vine; they are only eaten when neither
            // is meant.
            const bool glowBerryAction =
                hasTarget &&
                ((held.isCraftItem() && held.craftItem == CraftItem::GlowBerries &&
                  target.face == BlockFace::Bottom && !isPlantBlock(target.blockType) &&
                  !isThinGroundCover(target.blockType)) ||
                 target.blockType == Block::CaveVinesLit ||
                 target.blockType == Block::CaveVinesPlantLit);
            const bool foodInHand = !plantingRootCrop && !harvestingSweetBerries &&
                                    !glowBerryAction && held.isCraftItem() &&
                                    foodNutrition(held.craftItem) > 0;
            bool canEat = false;
            if (foodInHand && rightMouseDown && !inventoryOpen && !craftingOpen &&
                !signEditorOpen && !worldMouseBlockedUntilRelease) {
                // Ask a copy whether this food can be eaten now (hunger bar not full).
                SurvivalStats probe = survival;
                Inventory probeInventory = inventory;
                canEat = probe.consumeFood(probeInventory, selected);
            }
            if (eatTimer >= 0.0f && (!canEat || selected != eatSlot)) {
                eatTimer = -1.0f; // released, switched slot, or the hunger bar is full
            }
            if (canEat && eatTimer < 0.0f && rightClicked && !fedWolf && !fedAnimal) { // FISH_WORLD
                eatTimer = 0.0f;
                eatSlot = selected;
                eatBiteTimer = EatFirstBiteSeconds;
                ateFood = true; // this click starts eating: no other right-click action
            } else if (canEat && eatTimer >= 0.0f) {
                eatTimer += deltaTime;
                eatBiteTimer -= deltaTime;
                if (eatTimer >= foodEatSeconds(held.craftItem)) {
                    const CraftItem eatenFood =
                        held.craftItem; // read before the stack can be emptied
                    ateFood = survival.consumeFood(inventory, selected);
                    if (ateFood) { // FOOD_EFFECTS
                        if (eatenFood ==
                            CraftItem::HoneyBottle) { // HONEY_BOTTLE: the bottle comes back
                            (void)inventory.add(CraftItem::EmptyGlassBottle, 1);
                        }
                        spawnEatCrumbs(eatenFood, BlockBreakParticles::EatParticlesPerBite + 3);
                        std::uniform_real_distribution<float> chance(0.0f, 1.0f);
                        applyFoodEffects(eatenFood, statusEffects,
                                         [&]() { return chance(naturalMobSpawnRandom); });
                    }
                    eatTimer = -1.0f;
                } else if (eatBiteTimer <= 0.0f) {
                    soundManager.playGlobalSound(MobSound::PlayerEat);
                    eatBiteTimer += EatBiteInterval;
                    spawnEatCrumbs(held.craftItem, BlockBreakParticles::EatParticlesPerBite);
                }
            }
        }
        if (!ateFood && !usedBucket && !usedGlassBottle && !drankPotion && !shearedSheep &&
            !threwSnowball && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && hasTarget && rightClicked) {
            const std::size_t toolSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack carvingTool = inventory.slot(toolSlot);
            if (target.blockType == Block::Pumpkin && carvingTool.isTool() &&
                carvingTool.tool == ToolType::Shears &&
                world.setBlockAtWorld(target.block.x, target.block.y, target.block.z,
                                      Block::CarvedPumpkin)) {
                inventory.damageTool(toolSlot, carvingTool.tool);
                soundManager.playPumpkinCarve();
            } else if (stripLog(world, inventory, toolSlot, target)) {
                soundManager.playStrip();
            } else if (harvestSweetBerryBush(world, droppedItems, target)) {
                soundManager.playSweetBerryPick();
            } else if (pickGlowBerries(world, droppedItems,
                                       target)) { // LUSH_GLOW_BERRIES
                soundManager.playSweetBerryPick();
            } else if (placeGlowBerries(world, inventory, toolSlot, target)) {
                soundManager.playSweetBerryPick();
            } else if (isBedBlock(target.blockType)) {
                const std::size_t dyeSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
                const ItemStack& dyeHeld = inventory.slot(dyeSlot);
                const bool dyeingBed = dyeHeld.isCraftItem() && isDyeItem(dyeHeld.craftItem);
                if (dyeingBed) {
                    const DyeColor color = dyeColorOf(dyeHeld.craftItem);
                    const int facing = bedFacing(target.blockType);
                    const int bedY = target.block.y;
                    Block partner = Block::Air;
                    const bool targetHead = isBedHead(target.blockType);
                    const int dx = bedDx(facing);
                    const int dz = bedDz(facing);
                    const int partnerX = target.block.x + (targetHead ? dx : -dx);
                    const int partnerZ = target.block.z + (targetHead ? dz : -dz);
                    if (world.tryGetBlockAtWorld(partnerX, bedY, partnerZ, partner) &&
                        isBedBlock(partner)) {
                        const bool changed = dyedBedColor(target.blockType) != color ||
                                             !isDyedBedBlock(target.blockType);
                        if (changed) {
                            world.setBlockAtWorld(target.block.x, bedY, target.block.z,
                                                  makeDyedBedBlock(color, targetHead, facing));
                            world.setBlockAtWorld(partnerX, bedY, partnerZ,
                                                  makeDyedBedBlock(color, !targetHead, facing));
                            inventory.remove(dyeSlot, 1);
                        }
                    }
                } else {
                    // BED: sleep through the night (only at night, no monsters nearby).
                    if (sleepTimer < 0.0f) {
                        bool monsterNear = false;
                        for (const auto& entity : entityManager.entities()) {
                            const MobType kind = entity->mobType();
                            if (kind != MobType::Zombie && kind != MobType::Spider &&
                                kind != MobType::CaveSpider && kind != MobType::Creeper &&
                                kind != MobType::Skeleton && kind != MobType::Pillager) // PILLAGER
                                continue;                                               // SKELETON
                            const float dx = entity->position.x - player.position().x;
                            const float dy = entity->position.y - player.position().y;
                            const float dz = entity->position.z - player.position().z;
                            if (dx * dx + dz * dz < 64.0f && std::abs(dy) < 5.0f) {
                                monsterNear = true;
                                break;
                            }
                        }
                        if (!dayNight.isNight()) {
                            sleepMessage = "You can only sleep at night";
                            sleepMessageTimer = 2.5f;
                        } else if (monsterNear) {
                            sleepMessage = "You may not rest now, there are monsters nearby";
                            sleepMessageTimer = 2.5f;
                        } else {
                            sleepTimer = 0.0f;
                            sleepSkipped = false;
                            Phantom::timeSinceRest = 0.0f; // REDSTONE_PHANTOM
                        }
                    }
                }
            } else if (isComposterBlock(target.blockType)) { // COMPOSTER
                const int levelBeforeUse = composterLevel(target.blockType);
                if (useComposter(world, inventory, target)) {
                    if (levelBeforeUse >= 7) {
                        soundManager.playComposter("empty");
                    } else {
                        Block afterUse = Block::Air;
                        if (world.tryGetBlockAtWorld(target.block.x, target.block.y, target.block.z,
                                                     afterUse) &&
                            composterLevel(afterUse) >= 7) {
                            soundManager.playComposter("ready");
                        } else if (world.tryGetBlockAtWorld(target.block.x, target.block.y,
                                                            target.block.z, afterUse) &&
                                   composterLevel(afterUse) > levelBeforeUse) {
                            soundManager.playComposter("fill_success");
                        } else {
                            soundManager.playComposter("fill");
                        }
                    }
                }
            } else if (isOakDoorBlock(target.blockType)) {
                const bool wasOpen = isOakDoorOpen(target.blockType);
                if (toggleInteractiveBlock(world, target)) {
                    soundManager.playDoor(!wasOpen);
                }
            } else if (isOakTrapdoorBlock(target.blockType)) {
                const bool wasOpen = isOakTrapdoorOpen(target.blockType);
                if (toggleInteractiveBlock(world, target)) {
                    soundManager.playTrapdoor(!wasOpen);
                }
            } else if (isCandleBlock(target.blockType) &&
                       !(inventory.selectedStack().isCraftItem() &&
                         inventory.selectedStack().craftItem == CraftItem::FlintAndSteel)) {
                // CANDLES: an empty hand toggles state; flint is handled by its item action below.
                if (toggleInteractiveBlock(world, target))
                    soundManager.playGlobalSound(MobSound::FireIgnite, 0.55f);
            } else if (isWaterCauldron(target.blockType) &&
                       !inventory.selectedStack().isCraftItem() &&
                       isBannerDesign(inventory.selectedStack().type)) { // BANNER_WASH
                // the last layer comes off and one level of water is used
                const std::size_t held = Inventory::MainSlotCount + inventory.selectedHotbar();
                const Block design = inventory.selectedStack().type;
                std::vector<BannerLayer> layers = bannerItemLayers(design);
                if (!layers.empty())
                    layers.pop_back();
                const int color = bannerColor(design);
                const int washed =
                    layers.empty() ? -1 : BannerPatterns::instance().design(color, layers);
                const Block result =
                    washed >= 0
                        ? static_cast<Block>(static_cast<int>(Block::BannerDesign0) + washed)
                        : bannerBlock(color);
                Inventory candidate = inventory;
                const bool swapped =
                    candidate.selectedStack().count == 1
                        ? candidate.setSlot(held, {result, 1})
                        : (candidate.remove(held, 1) && candidate.add(result, 1) == 0);
                if (swapped && (layers.empty() || washed >= 0) &&
                    world.setBlockAtWorld(target.block.x, target.block.y, target.block.z,
                                          cauldronWithWater(cauldronWater(target.blockType) - 1))) {
                    inventory = candidate;
                }
            } else if (isBellBlock(target.blockType)) { // BELL
                if (bellAnimation.ring(world, target.block.x, target.block.y, target.block.z)) {
                    soundManager.playBellRing();
                    raid.revealRaiders(); // RAID_BELL
                }
            } else if (isSignBlock(target.blockType)) { // WOOD_SIGN_TEXT
                // GLOW_INK: a glow ink sac in hand makes a written sign glow
                const SignText* written =
                    signs.find(target.block.x, target.block.y, target.block.z);
                ItemStack held = inventory.selectedStack();
                if (written != nullptr && !written->glowing &&
                    held.craftItem == CraftItem::GlowInkSac && held.count > 0) {
                    SignText glowingText = *written;
                    glowingText.glowing = true;
                    signs.set(target.block.x, target.block.y, target.block.z, glowingText);
                    std::string glowError;
                    if (!saveSigns(worldDirectory, signs, glowError))
                        std::cerr << glowError << '\n';
                    if (--held.count == 0)
                        held = {};
                    (void)inventory.setSlot(
                        Inventory::MainSlotCount + inventory.selectedHotbar(), held);
                } else {
                    openSignEditor(target.block.x, target.block.y, target.block.z, false);
                }
            } else if (isFenceGateBlock(target.blockType)) { // WOOD_FENCES
                const bool wasOpen = isFenceGateOpen(target.blockType);
                const int gateWood = fenceGateWoodType(target.blockType); // WOOD_FENCE_ITEMS
                if (toggleInteractiveBlock(world, target)) {
                    soundManager.playFenceGate(!wasOpen, gateWood);
                }
            } else if (redstone::isNoteBlock(target.blockType) ||
                       redstone::isDaylightSensor(target.blockType)) { // REDSTONE_NOTE_DAYLIGHT
                if (toggleInteractiveBlock(world, target) &&
                    redstone::isNoteBlock(target.blockType)) {
                    Block tuned = Block::Air;
                    Block overNote = Block::Air; // REDSTONE_NOTE_AIR
                    world.tryGetBlockAtWorld(target.block.x, target.block.y + 1, target.block.z,
                                             overNote);
                    Block below = Block::Air;
                    world.tryGetBlockAtWorld(target.block.x, target.block.y - 1, target.block.z,
                                             below);
                    if (world.tryGetBlockAtWorld(target.block.x, target.block.y, target.block.z,
                                                 tuned) &&
                        redstone::isNoteBlock(tuned) && overNote == Block::Air)
                        soundManager.playNote(noteInstrumentFor(below),
                                              redstone::noteBlockNote(tuned), 1.0f);
                }
            } else if (redstone::isRedstoneButton(target.blockType) ||
                       redstone::isRepeater(target.blockType)) {
                toggleInteractiveBlock(world, target);
            } else if (target.blockType == Block::CraftingTable) {
                craftingOpen = true;
                craftingGridSize = 3;
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else if (redstone::isDispenser(target.blockType)) { // REDSTONE_DISPENSER_UI
                chestX = target.block.x;
                chestY = target.block.y;
                chestZ = target.block.z;
                chests.open(chestX, chestY, chestZ);
                barrelBlockOpened = false;
                hopperScreenOpen = true;
                inventoryUI.setHopperMode(true);
                inventoryUI.setDispenserMode(true, redstone::dispenserIsDropper(target.blockType),
                                             redstone::isCrafter(target.blockType)); // CRAFTER
                chestOpen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else if (redstone::isHopper(target.blockType)) { // HOPPER_UI
                chestX = target.block.x;
                chestY = target.block.y;
                chestZ = target.block.z;
                chests.open(chestX, chestY, chestZ);
                barrelBlockOpened = false;
                hopperScreenOpen = true;
                inventoryUI.setHopperMode(true);
                chestOpen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else if (redstone::isChestLike(target.blockType) // TRAPPED_CHEST
                       || isBarrelBlock(target.blockType)) {
                chestX = target.block.x;
                chestY = target.block.y;
                chestZ = target.block.z;
                const bool isBarrel = isBarrelBlock(target.blockType);
                const bool openedBlock =
                    !isBarrel || target.blockType == Block::BarrelOpen ||
                    world.setTransientBlockAtWorld(chestX, chestY, chestZ, Block::BarrelOpen);
                if (!openedBlock) {
                    std::cerr << "Could not open the barrel block\n";
                } else {
                    barrelBlockOpened = isBarrel;
                    if (target.blockType == Block::Chest) // LOOT: first opening
                        structureLoot.fill(world, chests, chestX, chestY, chestZ);
                    chests.open(chestX, chestY, chestZ);
                    trappedChestScreen =
                        redstone::isTrappedChest(target.blockType); // TRAPPED_CHEST
                    if (target.blockType == Block::TrappedChest) {
                        world.setBlockAtWorld(chestX, chestY, chestZ, Block::TrappedChestOpen);
                    }
                    if (isBarrel)
                        soundManager.playBarrel(true);
                    else
                        soundManager.playGlobalSound(MobSound::ChestOpen);
                    chestOpen = true;
                    craftingOpen = true;
                    craftingGridSize = 3;
                    recipeBook.close();
                    glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                    firstMouse = true;
                }
            } else if (isFurnaceLikeBlock(target.blockType)) {
                furnaceX = target.block.x;
                furnaceY = target.block.y;
                furnaceZ = target.block.z;
                furnaceScreenBlock = unlitFurnaceBlock(target.blockType);
                furnaces.open(furnaceX, furnaceY, furnaceZ);
                furnaceOpen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else if (target.blockType == Block::BrewingStand) {
                if (brewingStandX != target.block.x || brewingStandY != target.block.y ||
                    brewingStandZ != target.block.z) {
                    brewingProgress = 0.0f;
                }
                brewingStandX = target.block.x;
                brewingStandY = target.block.y;
                brewingStandZ = target.block.z;
                chests.open(brewingStandX, brewingStandY, brewingStandZ);
                brewingStandOpen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else if (target.blockType == Block::SmithingTable) { // NETHERITE
                stonecutterX = target.block.x; // SMITHING: open the screen
                stonecutterY = target.block.y;
                stonecutterZ = target.block.z;
                chests.open(stonecutterX, stonecutterY, stonecutterZ);
                selectedStonecutterRecipe = -1;
                stonecutterOpen = true;
                cartographyScreen = false;
                enchantingScreen = false;
                anvilScreen = false;
                loomScreen = false;
                grindstoneScreen = false;
                smithingScreen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else if (target.blockType == Block::Loom) { // LOOM
                stonecutterX = target.block.x;
                stonecutterY = target.block.y;
                stonecutterZ = target.block.z;
                chests.open(stonecutterX, stonecutterY, stonecutterZ);
                selectedStonecutterRecipe = -1;
                stonecutterOpen = true;
                cartographyScreen = false;
                enchantingScreen = false;
                anvilScreen = false;
                grindstoneScreen = false; // REDSTONE_GRINDSTONE
                loomScreen = true;
                loomPattern = -1;
                loomScroll = 0;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else if (target.blockType == Block::Grindstone) { // REDSTONE_GRINDSTONE
                stonecutterX = target.block.x;
                stonecutterY = target.block.y;
                stonecutterZ = target.block.z;
                chests.open(stonecutterX, stonecutterY, stonecutterZ);
                selectedStonecutterRecipe = -1;
                stonecutterOpen = true;
                cartographyScreen = false;
                enchantingScreen = false;
                anvilScreen = false;
                loomScreen = false;
                grindstoneScreen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else if (isAnvilBlock(target.blockType)) { // ANVIL
                stonecutterX = target.block.x;
                stonecutterY = target.block.y;
                stonecutterZ = target.block.z;
                chests.open(stonecutterX, stonecutterY, stonecutterZ);
                selectedStonecutterRecipe = -1;
                stonecutterOpen = true;
                anvilScreen = true;
                grindstoneScreen = false; // REDSTONE_GRINDSTONE
                cartographyScreen = false;
                enchantingScreen = false;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else if (target.blockType == Block::CartographyTable) { // CARTOGRAPHY
                stonecutterX = target.block.x;
                stonecutterY = target.block.y;
                stonecutterZ = target.block.z;
                chests.open(stonecutterX, stonecutterY, stonecutterZ);
                selectedStonecutterRecipe = -1;
                stonecutterOpen = true;
                cartographyScreen = true;
                anvilScreen = false;      // ANVIL
                grindstoneScreen = false; // REDSTONE_GRINDSTONE
                enchantingScreen = false;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else if (target.blockType == Block::EnchantingTable) { // ENCHANTING
                stonecutterX = target.block.x;
                stonecutterY = target.block.y;
                stonecutterZ = target.block.z;
                chests.open(stonecutterX, stonecutterY, stonecutterZ);
                selectedStonecutterRecipe = -1;
                stonecutterOpen = true;
                cartographyScreen = false;
                anvilScreen = false;      // ANVIL
                grindstoneScreen = false; // REDSTONE_GRINDSTONE
                enchantingScreen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else if (target.blockType == Block::Stonecutter) {
                stonecutterX = target.block.x;
                cartographyScreen = false; // CARTOGRAPHY
                enchantingScreen = false;  // ENCHANTING
                anvilScreen = false;       // ANVIL
                grindstoneScreen = false;  // REDSTONE_GRINDSTONE
                stonecutterY = target.block.y;
                stonecutterZ = target.block.z;
                const ChestState& station = chests.open(stonecutterX, stonecutterY, stonecutterZ);
                selectedStonecutterRecipe =
                    !station.slots[0].empty() && stonecutterRecipeCount(station.slots[0].type) > 0
                        ? 0
                        : -1;
                stonecutterOpen = true;
                inventoryUI.resetStonecutterScroll(); // STONECUTTER_SCROLL
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else {
                // Plants are built over, so the block goes into the plant's own cell.
                const BlockPosition& buildCell =
                    (isPlantBlock(target.blockType) || target.blockType == Block::SnowLayer)
                        ? target.block
                        : target.placement;
                const bool intersects =
                    player.intersectsBlock(buildCell.x, buildCell.y, buildCell.z);
                const std::size_t selectedSlot =
                    Inventory::MainSlotCount + inventory.selectedHotbar();
                if (useFarmingItem(world, inventory, target, selectedSlot)) {
                    soundManager.playPlace(Block::Grass);
                } else if (inventory.selectedStack().isCraftItem() &&
                           isDoorItem(inventory.selectedStack().craftItem)) { // WOOD_DOORS
                    if (placeOakDoor(world, inventory, target, camera.forward(),
                                     [&](int bx, int by, int bz) {
                                         return player.intersectsBlock(bx, by, bz);
                                     })) {
                        soundManager.playPlace(Block::Wood);
                    }
                } else if (!inventory.selectedStack().isCraftItem() &&
                           isShapedItemBlock(inventory.selectedStack().type)) { // SHAPED_BLOCKS
                    const Block shapedItem = inventory.selectedStack().type;
                    if (placeShapedBlock(world, inventory, target, camera.position,
                                         camera.forward(), [&](int blockX, int blockY, int blockZ) {
                                             return player.intersectsBlock(blockX, blockY, blockZ);
                                         })) {
                        soundManager.playPlace(shapedItem);
                    }
                } else if (!inventory.selectedStack().isCraftItem() &&
                           isBannerBlock(inventory.selectedStack().type)) { // BANNER
                    if (placeBanner(world, inventory, target, camera.forward())) {
                        soundManager.playPlace(Block::Wood);
                    }
                } else if (!inventory.selectedStack().isCraftItem() &&
                           inventory.selectedStack().type == Block::AnvilState0) { // ANVIL
                    const Vec3 look = camera.forward();
                    if (!player.intersectsBlock(target.placement.x, target.placement.y,
                                                target.placement.z) &&
                        placeSelectedBlock(world, inventory, target, false)) {
                        if (std::abs(look.x) > std::abs(look.z))
                            world.setBlockAtWorld(
                                target.placement.x, target.placement.y, target.placement.z,
                                static_cast<Block>(static_cast<int>(Block::AnvilState0) + 1));
                        soundManager.playPlace(Block::AnvilState0);
                    }
                } else if (!inventory.selectedStack().isCraftItem() &&
                           inventory.selectedStack().type == Block::BellState0) { // BELL
                    if (!player.intersectsBlock(target.placement.x, target.placement.y,
                                                target.placement.z) &&
                        placeBell(world, inventory, target, camera.forward())) {
                        soundManager.playPlace(Block::BellState0);
                    }
                } else if (!inventory.selectedStack().isCraftItem() &&
                           isSignItemBlock(inventory.selectedStack().type)) { // WOOD_SIGNS
                    if (placeSign(world, inventory, target, camera.forward())) {
                        soundManager.playPlace(Block::Wood);
                        // WOOD_SIGN_TEXT: the editor opens on the new sign
                        BlockPosition signCell = target.placement;
                        Block placedSign = Block::Air;
                        if (!world.tryGetBlockAtWorld(signCell.x, signCell.y, signCell.z,
                                                      placedSign) ||
                            !isSignBlock(placedSign)) {
                            signCell = target.block; // it replaced a plant
                        }
                        openSignEditor(signCell.x, signCell.y, signCell.z, true);
                    }
                } else if (!inventory.selectedStack().isCraftItem() &&
                           isFenceGateItemBlock(inventory.selectedStack().type)) { // WOOD_FENCES
                    if (placeFenceGate(world, inventory, target, camera.forward(),
                                       [&](int blockX, int blockY, int blockZ) {
                                           return player.intersectsBlock(blockX, blockY, blockZ);
                                       })) {
                        soundManager.playPlace(Block::Wood);
                    }
                } else {
                    if (inventory.selectedStack().isCraftItem() &&
                        (inventory.selectedStack().craftItem == CraftItem::Minecart ||
                         inventory.selectedStack().craftItem ==
                             CraftItem::ChestMinecart)) { // RAILS
                        if (isRailBlock(target.blockType)) {
                            const Vec3 forward = camera.forward();
                            auto cart = std::make_unique<Minecart>(
                                Vec3{static_cast<float>(target.block.x) + 0.5f,
                                     static_cast<float>(target.block.y) + 0.08f,
                                     static_cast<float>(target.block.z) + 0.5f},
                                Vec3{forward.x, 0.0f, forward.z});
                            cart->hasChest =
                                inventory.selectedStack().craftItem == CraftItem::ChestMinecart;
                            entityManager.spawn(std::move(cart));
                            inventory.remove(selectedSlot, 1);
                        }
                    } else if (inventory.selectedStack().isCraftItem() &&
                               (inventory.selectedStack().craftItem == CraftItem::Bed ||
                                isDyedBedItem(inventory.selectedStack().craftItem))) {
                        if (placeBed(world, inventory, target, camera.forward(),
                                     [&](int bx, int by, int bz) {
                                         return player.intersectsBlock(bx, by, bz);
                                     })) {
                            soundManager.playPlace(Block::Wood);
                        }
                    } else if (inventory.selectedStack().isCraftItem() &&
                               inventory.selectedStack().craftItem == CraftItem::FlintAndSteel) {
                        if (isTntBlock(target.blockType)) {
                            if (armTnt(target.block.x, target.block.y, target.block.z))
                                inventory.damageFlintAndSteel(selectedSlot);
                        } else if (isCandleBlock(target.blockType) &&
                                   !isCandleLit(target.blockType)) {
                            if (world.setBlockAtWorld(target.block.x, target.block.y,
                                                      target.block.z,
                                                      candleWithLit(target.blockType, true))) {
                                soundManager.playGlobalSound(MobSound::FireIgnite, 1.0f);
                                inventory.damageFlintAndSteel(selectedSlot);
                            }
                        } else if (igniteNetherPortal(world, target)) {
                            soundManager.playGlobalSound(MobSound::FireIgnite, 1.0f);
                            inventory.damageFlintAndSteel(selectedSlot);
                        } else if (target.blockType != Block::Obsidian &&
                                   fires.ignite(world, target)) {
                            soundManager.playGlobalSound(MobSound::FireIgnite, 1.0f);
                            inventory.damageFlintAndSteel(selectedSlot);
                        }
                    } else {
                        const ItemStack& held = inventory.selectedStack();
                        Block placedBlock = held.type;
                        if (held.isCraftItem()) {
                            if (held.craftItem == CraftItem::CraftingTable) {
                                placedBlock = Block::CraftingTable;
                            } else if (held.craftItem == CraftItem::Furnace) {
                                placedBlock = Block::Furnace;
                            } else if (held.craftItem == CraftItem::Chest) {
                                placedBlock = Block::Chest;
                            } else if (held.craftItem == CraftItem::FlowerPot) {
                                placedBlock = Block::FlowerPot;
                            } else if (held.craftItem == CraftItem::Hopper) {
                                placedBlock = Block::IronBlock; // HOPPER_BLOCK: metal sound
                            } else if (held.craftItem == CraftItem::BrewingStand) {
                                placedBlock = Block::BrewingStand; // BREWING_STAND_ICONS
                            }
                        }
                        if (placeSelectedBlock(world, inventory, target, intersects)) {
                            soundManager.playPlace(placedBlock);
                            // GOLEMS: the new block may finish an iron golem or a snowman.
                            // It lands in `placement`, or in `block` when it replaces a plant.
                            for (const BlockPosition& cell : {target.placement, target.block}) {
                                if (trySpawnIronGolemFromBlocks(world, entityManager, cell.x,
                                                                cell.y, cell.z) ||
                                    trySpawnSnowmanFromBlocks(world, entityManager, cell.x, cell.y,
                                                              cell.z))
                                    break;
                            }
                        }
                    }
                }
            }
        }
        leftMouseWasDown = leftMouseDown;
        rightMouseWasDown = rightMouseDown;

        // SIT: T sits on the ground; a move key, jumping, falling or water stands
        // you up.
        {
            static bool sitKeyWasDown = false;
            const bool sitKeyDown = glfwGetKey(window, GLFW_KEY_T) == GLFW_PRESS;
            const bool moveKeyDown = glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS ||
                                     glfwGetKey(window, GLFW_KEY_A) == GLFW_PRESS ||
                                     glfwGetKey(window, GLFW_KEY_S) == GLFW_PRESS ||
                                     glfwGetKey(window, GLFW_KEY_D) == GLFW_PRESS ||
                                     glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS;
            if (sitKeyDown && !sitKeyWasDown && !inventoryOpen && !craftingOpen &&
                !signEditorOpen && riddenNautilus == nullptr && player.isGrounded() &&
                !player.inWater()) {
                player.setSitting(!player.isSitting());
            }
            if (player.isSitting() && (moveKeyDown || !player.isGrounded() || player.inWater() ||
                                       riddenNautilus != nullptr)) {
                player.setSitting(false);
            }
            sitKeyWasDown = sitKeyDown;
        }
        // The parrots need the camera yaw and the sneak key every frame.
        Parrot::playerYaw = camera.yaw;
        Parrot::playerSneaking = player.isSneaking();
        // BREEDING: . (period) = every adult breedable animal within 12 blocks
        // falls in love.   // KEY_FIX
        static bool breedKeyWasDown = false;
        const bool breedKeyDown = glfwGetKey(window, GLFW_KEY_PERIOD) == GLFW_PRESS;
        if (breedKeyDown && !breedKeyWasDown && !inventoryOpen && !craftingOpen &&
            !signEditorOpen) {
            const Vec3 breedCenter = player.position();
            for (const auto& animal : entityManager.entities()) {
                const float bx = animal->position.x - breedCenter.x;
                const float bz = animal->position.z - breedCenter.z;
                if (bx * bx + bz * bz <= 12.0f * 12.0f)
                    Breeding::makeLove(*animal);
            }
        }
        breedKeyWasDown = breedKeyDown;
        // RAID_PREVIEW: U pillager, I vindicator, N evoker, K ravager, H witch.
        // The mob appears 5 blocks in front of the player.
        {
            static std::array<bool, 5> wasDown{};
            constexpr int previewKeys[5] = {GLFW_KEY_U, GLFW_KEY_I, GLFW_KEY_N, GLFW_KEY_K,
                                            GLFW_KEY_H};
            for (std::size_t i = 0; i < wasDown.size(); ++i) {
                const bool down = glfwGetKey(window, previewKeys[i]) == GLFW_PRESS;
                if (down && !wasDown[i] && !inventoryOpen && !craftingOpen && !chestOpen &&
                    !signEditorOpen) {
                    const Vec3 f = camera.forward();
                    const float length = std::sqrt(f.x * f.x + f.z * f.z);
                    const float fx = length > 0.001f ? f.x / length : 1.0f;
                    const float fz = length > 0.001f ? f.z / length : 0.0f;
                    const Vec3 at = player.position();
                    const Vec3 feet{at.x + fx * 5.0f, at.y + 0.5f, at.z + fz * 5.0f};
                    std::unique_ptr<Entity> mob;
                    switch (i) {
                    case 0: // U: Pillager
                        mob = std::make_unique<Pillager>(feet);
                        break;
                    case 1: // I: Vindicator
                        mob = std::make_unique<Pillager>(feet, true);
                        break;
                    case 2: // N: Evoker
                        mob = std::make_unique<Pillager>(feet, false, true);
                        break;
                    case 3: // K: Ravager
                        mob = std::make_unique<Ravager>(feet);
                        break;
                    default: // H: Witch
                        mob = std::make_unique<Witch>(feet);
                        break;
                    }
                    entityManager.spawn(std::move(mob));
                }
                wasDown[i] = down;
            }
        }

        int width = 0;
        int height = 0;
        glfwGetFramebufferSize(window, &width, &height);
        if (width > 0 && height > 0) {
            glViewport(0, 0, width, height);
            const DayNightLighting lighting = dayNight.lighting();
            // BIOME_ATMOSPHERE: sky/fog tint and water colour follow the biome around
            // the camera (5 samples, smoothed over time, so borders fade).
            struct BiomeAtmosphere {
                float fog[3];
                float water[3];
            };
            const auto atmosphereOf = [](BiomeType biome) -> BiomeAtmosphere {
                switch (biome) {
                case BiomeType::Forest:
                    return {{0.96f, 1.00f, 0.96f}, {0.07f, 0.25f, 0.50f}};
                case BiomeType::Desert:
                    return {{1.06f, 0.99f, 0.90f}, {0.07f, 0.30f, 0.45f}};
                case BiomeType::Mountains:
                    return {{0.95f, 0.98f, 1.03f}, {0.07f, 0.20f, 0.52f}};
                case BiomeType::Jungle:
                case BiomeType::BambooJungle: // BAMBOO_JUNGLE
                case BiomeType::SparseJungle:
                    return {{0.93f, 1.04f, 0.93f}, {0.05f, 0.30f, 0.45f}};
                case BiomeType::Savanna:
                    return {{1.05f, 1.00f, 0.90f}, {0.09f, 0.30f, 0.45f}};
                case BiomeType::SnowyPlains:
                case BiomeType::IceSpikes:
                case BiomeType::Grove:
                case BiomeType::SnowySlopes:
                case BiomeType::FrozenPeaks:
                case BiomeType::JaggedPeaks:
                case BiomeType::FrozenRiver:
                case BiomeType::FrozenOcean:
                case BiomeType::DeepFrozenOcean:
                    return {{0.92f, 0.97f, 1.08f}, {0.12f, 0.18f, 0.56f}};
                case BiomeType::Taiga:
                    return {{0.95f, 0.99f, 1.02f}, {0.06f, 0.20f, 0.50f}};
                case BiomeType::BirchForest:
                    return {{0.97f, 1.00f, 0.97f}, {0.08f, 0.24f, 0.52f}};
                case BiomeType::ErodedBadlands: // ERODED_BADLANDS: same sky and water
                                                // mood
                case BiomeType::WoodedBadlands: // WOODED_BADLANDS
                case BiomeType::Badlands:
                    return {{1.08f, 0.98f, 0.88f}, {0.08f, 0.28f, 0.42f}};
                case BiomeType::CherryGrove:
                    return {{1.04f, 0.98f, 1.03f}, {0.10f, 0.26f, 0.55f}};
                case BiomeType::SnowyTaiga:
                    return {{0.93f, 0.98f, 1.06f}, {0.12f, 0.18f, 0.56f}};
                case BiomeType::Meadow:
                    return {{0.98f, 1.01f, 1.00f}, {0.08f, 0.24f, 0.52f}};
                case BiomeType::OldGrowthTaiga:
                    return {{0.94f, 0.99f, 0.98f}, {0.06f, 0.20f, 0.48f}};
                case BiomeType::OldGrowthPineTaiga:
                    return {{0.94f, 0.99f, 0.98f}, {0.06f, 0.20f, 0.48f}};
                case BiomeType::DarkForest:
                    return {{0.88f, 0.94f, 0.87f}, {0.06f, 0.20f, 0.48f}};
                case BiomeType::PaleGarden:
                    return {{0.80f, 0.83f, 0.84f}, {0.27f, 0.34f, 0.45f}}; // PALE_GARDEN: grey fog
                case BiomeType::WindsweptHills:
                case BiomeType::WindsweptGravellyHills: // WINDSWEPT_VARIANTS
                case BiomeType::WindsweptForest:
                    return {{0.95f, 0.98f, 1.03f}, {0.07f, 0.20f, 0.52f}};
                default:
                    return {{1.00f, 1.00f, 1.00f}, {0.08f, 0.24f, 0.52f}};
                }
            };
            static float atmosphereFog[3] = {1.0f, 1.0f, 1.0f};
            static float atmosphereWater[3] = {0.08f, 0.24f, 0.52f};
            static float atmosphereFogTarget[3] = {1.0f, 1.0f, 1.0f};
            static float atmosphereWaterTarget[3] = {0.08f, 0.24f, 0.52f};
            static float atmosphereTimer = 0.0f;
            static bool atmosphereReady = false;
            atmosphereTimer -= deltaTime;
            if (atmosphereTimer <= 0.0f) {
                atmosphereTimer = 0.25f;
                const int sampleX = static_cast<int>(std::floor(camera.position.x));
                const int sampleZ = static_cast<int>(std::floor(camera.position.z));
                constexpr int SampleOffsets[5][2] = {{0, 0}, {14, 0}, {-14, 0}, {0, 14}, {0, -14}};
                for (int i = 0; i < 3; ++i) {
                    atmosphereFogTarget[i] = 0.0f;
                    atmosphereWaterTarget[i] = 0.0f;
                }
                for (const auto& offset : SampleOffsets) {
                    const BiomeAtmosphere sample =
                        atmosphereOf(world.biomeAtWorld(sampleX + offset[0], sampleZ + offset[1]));
                    for (int i = 0; i < 3; ++i) {
                        atmosphereFogTarget[i] += sample.fog[i] * 0.2f;
                        atmosphereWaterTarget[i] += sample.water[i] * 0.2f;
                    }
                }
            }
            const float atmosphereBlend = atmosphereReady ? std::min(1.0f, deltaTime * 1.2f) : 1.0f;
            atmosphereReady = true;
            for (int i = 0; i < 3; ++i) {
                atmosphereFog[i] += (atmosphereFogTarget[i] - atmosphereFog[i]) * atmosphereBlend;
                atmosphereWater[i] +=
                    (atmosphereWaterTarget[i] - atmosphereWater[i]) * atmosphereBlend;
            }
            SkyColors skyColors = SkyRenderer::computeColors(lighting, dayNight.phase());
            // WEATHER_VANILLA: Minecraft counts the rain without the thunder, then the thunder.
            const float rainOnly = std::max(0.0f, worldWeatherIntensity - worldThunderIntensity);
            const auto blendToGrey = [](float* color, float brightness, float amount) {
                const float grey =
                    (color[0] * 0.3f + color[1] * 0.59f + color[2] * 0.11f) * brightness;
                for (int i = 0; i < 3; ++i)
                    color[i] += (grey - color[i]) * amount;
            };
            blendToGrey(skyColors.zenith, 0.6f, 0.75f * rainOnly);
            skyColors.horizon[0] *= 1.0f - 0.5f * rainOnly;
            skyColors.horizon[1] *= 1.0f - 0.5f * rainOnly;
            skyColors.horizon[2] *= 1.0f - 0.4f * rainOnly;
            skyColors.day *= 1.0f - worldWeatherIntensity * 0.18f;
            // THUNDERSTORM: a darker, heavier sky, plus the lightning flash.
            {
                blendToGrey(skyColors.zenith, 0.24f, 0.94f * worldThunderIntensity);
                skyColors.horizon[0] *= 1.0f - 0.75f * worldThunderIntensity;
                skyColors.horizon[1] *= 1.0f - 0.75f * worldThunderIntensity;
                skyColors.horizon[2] *= 1.0f - 0.70f * worldThunderIntensity;
                skyColors.day *= 1.0f - worldThunderIntensity * 0.25f;
                constexpr float FlashSky[3] = {0.86f, 0.89f, 1.0f};
                const float flash = std::min(1.0f, worldLightningFlash) * 0.85f;
                for (int i = 0; i < 3; ++i) {
                    skyColors.zenith[i] += (FlashSky[i] - skyColors.zenith[i]) * flash;
                    skyColors.horizon[i] += (FlashSky[i] - skyColors.horizon[i]) * flash;
                }
            }
            const float atmosphereDaylight =
                lighting.brightness * (1.0f - worldWeatherIntensity * 0.16f);
            {
                const float tintStrength = 0.3f + 0.7f * skyColors.day; // weaker at night
                for (int i = 0; i < 3; ++i) {
                    const float factor = 1.0f + (atmosphereFog[i] - 1.0f) * tintStrength;
                    skyColors.zenith[i] = std::min(1.0f, skyColors.zenith[i] * factor);
                    skyColors.horizon[i] = std::min(1.0f, skyColors.horizon[i] * factor);
                }
            }
            // SWIMMING: blue fog and no sky while the eyes are under water.
            // CAMERA_WATER_FIX: the camera eye (behind the player in F5) decides the
            // fog.
            Vec3 viewEye = camera.position;
            if (thirdPerson) {
                // THIRD_PERSON_FRONT: in front of the player when the front view is on.
                const Vec3 back = camera.forward() * (thirdPersonFront ? 1.0f : -1.0f);
                float backDistance = 4.0f;
                BlockRayHit cameraHit{};
                if (raycastBlocks(world, camera.position, back, backDistance, cameraHit)) {
                    backDistance = std::max(0.3f, cameraHit.distance - 0.3f);
                }
                viewEye = camera.position + back * backDistance;
            }
            bool underwater = false;
            {
                const int eyeCellX = static_cast<int>(std::floor(viewEye.x));
                const int eyeCellY = static_cast<int>(std::floor(viewEye.y));
                const int eyeCellZ = static_cast<int>(std::floor(viewEye.z));
                Block eyeBlock = Block::Air;
                Block aboveEye = Block::Air;
                if (world.tryGetBlockAtWorld(eyeCellX, eyeCellY, eyeCellZ, eyeBlock) &&
                    isWaterBlock(eyeBlock)) { // SEAGRASS
                    world.tryGetBlockAtWorld(eyeCellX, eyeCellY + 1, eyeCellZ, aboveEye);
                    // The water surface is drawn 2/16 below the top of its block.
                    underwater = isWaterBlock(aboveEye) ||
                                 viewEye.y - static_cast<float>(eyeCellY) < 14.0f / 16.0f;
                }
            }
            // FLUID_FOG: lava around the eyes, and how well the player sees under water
            bool eyeInLava = false;
            {
                Block lavaEye = Block::Air;
                eyeInLava =
                    world.tryGetBlockAtWorld(static_cast<int>(std::floor(viewEye.x)),
                                             static_cast<int>(std::floor(viewEye.y)),
                                             static_cast<int>(std::floor(viewEye.z)), lavaEye) &&
                    isAnyLava(lavaEye);
            }
            static float waterVisionSeconds = 0.0f;
            waterVisionSeconds = underwater ? waterVisionSeconds + deltaTime : 0.0f;
            float waterVision = 1.0f;
            {
                const float ticks = waterVisionSeconds * 20.0f;
                if (ticks < 600.0f) {
                    const float early = std::clamp(ticks / 100.0f, 0.0f, 1.0f);
                    const float late =
                        ticks < 100.0f ? 0.0f : std::clamp((ticks - 100.0f) / 500.0f, 0.0f, 1.0f);
                    waterVision = early * 0.6f + late * 0.4f;
                }
            }
            const float waterLight = std::max(lighting.brightness, 0.30f);
            const float underwaterFog[3] = {atmosphereWater[0] * waterLight,
                                            atmosphereWater[1] * waterLight,
                                            atmosphereWater[2] * waterLight};
            sceneBuffer.begin(width, height); // RENDER_SCALE
            if (eyeInLava) {
                glClearColor(0.6f, 0.098f, 0.0f, 1.0f); // FLUID_FOG: #991900
            } else if (underwater) {
                glClearColor(underwaterFog[0], underwaterFog[1], underwaterFog[2], 1.0f);
            } else {
                glClearColor(skyColors.horizon[0], skyColors.horizon[1], skyColors.horizon[2],
                             1.0f);
            }
            glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
            // ---- first-person feel: sprint FOV and view bobbing ----
            const Vec3 moveVelocity = player.velocity();
            const float walkSpeedNow =
                playerUpdated
                    ? std::sqrt(moveVelocity.x * moveVelocity.x + moveVelocity.z * moveVelocity.z)
                    : 0.0f;
            const bool walkingOnGround =
                playerUpdated && player.isGrounded() && walkSpeedNow > 0.15f;
            const bool sprintingNow = walkingOnGround && player.isSprinting();
            const float blendStep = std::min(1.0f, deltaTime * 10.0f);
            sprintBlend += ((sprintingNow ? 1.0f : 0.0f) - sprintBlend) * blendStep;
            bobAmount +=
                ((walkingOnGround ? 0.1f : 0.0f) * ViewBobStrength - bobAmount) * blendStep;
            if (playerUpdated)
                walkDistance += walkSpeedNow * deltaTime;
            const float bobPhase = walkDistance * 1.885f;
            const Mat4 bobMatrix =
                translationMatrix({std::sin(bobPhase) * bobAmount * 0.5f,
                                   -std::fabs(std::cos(bobPhase)) * bobAmount, 0.0f}) *
                rotationZMatrix(std::sin(bobPhase) * bobAmount * 3.0f) *
                rotationXMatrix(std::fabs(std::cos(bobPhase - 0.2f)) * bobAmount * 5.0f);
            // FOOD_EFFECTS: nausea makes the picture sway and breathe.
            const float nausea = statusEffects.nauseaStrength();
            const float nauseaTime = static_cast<float>(glfwGetTime());
            const Mat4 nauseaMatrix =
                rotationZMatrix(std::sin(nauseaTime * 1.9f) * 4.0f * nausea) *
                rotationXMatrix(std::sin(nauseaTime * 1.3f + 1.0f) * 1.5f * nausea);
            constexpr float BaseFieldOfView = 1.22173f; // 70 degrees, Minecraft default
            const float fieldOfView =
                BaseFieldOfView *
                (1.0f + 0.10f * sprintBlend + 0.04f * std::sin(nauseaTime * 2.4f) * nausea);
            const float aspectRatio = static_cast<float>(width) / static_cast<float>(height);
            const Mat4 projection = Mat4::perspective(fieldOfView, aspectRatio, 0.1f, 220.0f);
            // THIRD_PERSON: viewEye is computed above (CAMERA_WATER_FIX).
            const Mat4 view = (thirdPerson ? Mat4::identity() : bobMatrix) * nauseaMatrix *
                              Mat4::lookAt(viewEye,
                                           thirdPersonFront ? viewEye - camera.forward()
                                                            : viewEye + camera.forward(),
                                           {0.0f, 1.0f, 0.0f});
            const float sunAngle = (dayNight.phase() - 0.25f) * 6.28318530718f;
            const Vec3 sunDirection{std::cos(sunAngle), std::sin(sunAngle), 0.0f};
            // Vanilla Minecraft has no shadow map; it makes the picture blurry.
            constexpr bool EnableDynamicShadows = false;
            if (EnableDynamicShadows) {
                shadowMap.render(world, camera.position, sunDirection, textureAtlas);
            }
            debugOverlay.passBegin(debugScreen); // GPU_PASSES
            if (!underwater)
                skyRenderer.draw(camera.position, camera.forward(), fieldOfView, aspectRatio,
                                 skyColors, static_cast<float>(glfwGetTime()));
            debugOverlay.passMark("sky");
            glUseProgram(program);
            const Mat4 model = Mat4::identity();
            glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                               model.value.data());
            glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                               projection.value.data());
            glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE,
                               view.value.data());
            glUniform1f(glGetUniformLocation(program, "daylight"), atmosphereDaylight);
            glUniform1f(glGetUniformLocation(program, "nightVision"),
                        0.0f); // NIGHT_VISION: not the sun/moon
            shadowMap.bind(program);
            glActiveTexture(GL_TEXTURE0);
            glBindTexture(GL_TEXTURE_2D, textureAtlas);
            glVertexAttrib1f(4, 1.0f);
            glVertexAttrib4f(5, 1.0f, 1.0f, 1.0f, 0.0f);
            glUniform1f(glGetUniformLocation(program, "fogStart"), 1.0e6f);
            glUniform1f(glGetUniformLocation(program, "fogEnd"), 2.0e6f);
            celestialRenderer.draw(program, projection, view, camera, dayNight);
            debugOverlay.passMark("sun/moon+setup");
            glUseProgram(program);
            glActiveTexture(GL_TEXTURE0);
            glBindTexture(GL_TEXTURE_2D, textureAtlas);
            glUniform1f(glGetUniformLocation(program, "daylight"), atmosphereDaylight);
            glUniform1f(glGetUniformLocation(program, "nightVision"),
                        std::max(nightVision ? 1.0f : 0.0f,
                                 statusEffects.nightVisionScale())); // NIGHT_VISION
            glUniform1f(glGetUniformLocation(program, "windTime"),
                        static_cast<float>(glfwGetTime())); // WIND_SWAY
            const AtlasUvRect sawUv =
                TextureAtlasLayout::blockTileUv(static_cast<int>(TextureTile::StonecutterSaw));
            glUniform4f(glGetUniformLocation(program, "stonecutterSawUvBounds"), sawUv.u0,
                        sawUv.vTop, sawUv.u1, sawUv.vBottom);
            glUniform1f(glGetUniformLocation(program, "stonecutterSawFrame"),
                        std::fmod(std::floor(static_cast<float>(glfwGetTime()) * 6.0f), 3.0f));
            glUniform1f(glGetUniformLocation(program, "stonecutterSawAvailable"),
                        uiAssets.stonecutterSawAnimation != 0 ? 1.0f : 0.0f);
            glActiveTexture(GL_TEXTURE2);
            glBindTexture(GL_TEXTURE_2D, uiAssets.stonecutterSawAnimation);
            glUniform1i(glGetUniformLocation(program, "stonecutterSawTexture"), 2);
            glActiveTexture(GL_TEXTURE0);
            glUniform3f(glGetUniformLocation(program, "fogColor"),
                        eyeInLava ? 0.6f : (underwater ? underwaterFog[0] : skyColors.horizon[0]),
                        eyeInLava ? 0.098f : (underwater ? underwaterFog[1] : skyColors.horizon[1]),
                        eyeInLava ? 0.0f : (underwater ? underwaterFog[2] : skyColors.horizon[2]));
            // Fog must finish just inside the render distance, otherwise the
            // edge of the loaded world is visible as a hard cut.
            const float renderDistance = static_cast<float>(World::RenderRadius) * 16.0f;
            // VANILLA_FOG: like Minecraft's render-distance fog, the same day and night.
            const float fogEndPoint = renderDistance - 6.0f;
            const float fogSpan = std::clamp(renderDistance / 10.0f, 4.0f, 64.0f);
            float fogNear = fogEndPoint - fogSpan;
            float fogFar = fogEndPoint;
            if (eyeInLava) { // FLUID_FOG
                fogNear = statusEffects.fireImmune() ? 0.0f : 0.25f;
                fogFar = statusEffects.fireImmune() ? 5.0f : 1.0f;
            } else if (underwater) {
                fogNear = -8.0f;
                fogFar = 96.0f * std::max(0.25f, waterVision);
            }
            glUniform1f(glGetUniformLocation(program, "fogStart"), fogNear);
            glUniform1f(glGetUniformLocation(program, "fogEnd"), fogFar);
            // FRUSTUM_CULL: skip chunks outside the view (also for the water pass).
            const Frustum frustum = Frustum::fromViewProjection(projection * view);
            world.setViewer(camera.position.x, camera.position.y,
                            camera.position.z); // CAVE_CULL
            glUniform1f(glGetUniformLocation(program, "terrainPass"), 1.0f);
            world.draw(frustum);
            glUniform1f(glGetUniformLocation(program, "terrainPass"), 0.0f);
            debugOverlay.passMark("terrain");
            droppedItems.draw(program, projection, view, textureAtlas, uiAtlas, false,
                              uiAssets.enchantedGlintItem); // ENCHANT_ITEM_GLINT
            entityManager.draw(program);
            leads::draw(program, entityManager); // LEADS
            // ARMOR_STAND: the item in its hand
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::ArmorStand || entity->dead)
                    continue;
                const auto* stand = static_cast<const ArmorStand*>(entity.get());
                if (!stand->handItem.empty())
                    droppedItems.drawHeld(program, projection, view, textureAtlas, uiAtlas,
                                          stand->handItem, stand->handModel());
            }
            // ITEM_FRAME: the items shown in the frames
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::ItemFrame || entity->dead)
                    continue;
                const auto* frame = static_cast<const ItemFrame*>(entity.get());
                if (!frame->item.empty())
                    droppedItems.drawHeld(program, projection, view, textureAtlas, uiAtlas,
                                          frame->item, frame->itemModel(), 0, true);
            }
            illagerMagic.draw(program); // RAID: evoker fangs
            // CHEST_ANIMATION
            chestAnimation.update(world, deltaTime,
                                  chestOpen && !hopperScreenOpen && !trappedChestScreen &&
                                      !barrelBlockOpened,
                                  chestX, chestY, chestZ);
            chestAnimation.draw(program);
            // BELL: arrows ring too
            for (const auto& cell : bellHitQueue()) {
                if (bellAnimation.ring(world, cell[0], cell[1], cell[2])) {
                    soundManager.playBellRing();
                    raid.revealRaiders(); // RAID_BELL
                }
            }
            bellHitQueue().clear();
            bellAnimation.update(world, deltaTime);
            bellAnimation.draw(world, program);
            if (raid.revealsRaiders()) {
                // RAID_BELL: draw the raiders again in a depth range in front of the world
                glDepthRange(0.0, 0.02);
                for (const auto& entity : entityManager.entities()) {
                    if (entity->raider)
                        entity->draw(program);
                }
                glDepthRange(0.0, 1.0);
            }
            for (int design : BannerPatterns::instance().takeFresh()) // BANNER_DESIGNS
                droppedItems.refreshBannerModel(
                    static_cast<Block>(static_cast<int>(Block::BannerDesign0) + design));
            { // REDSTONE_ENDERMAN_BLOCKS: the block in an enderman's hands
                bool anyCarried = false;
                for (const auto& entity : entityManager.entities()) {
                    if (entity->mobType() != MobType::Enderman)
                        continue;
                    const Enderman* enderman = static_cast<const Enderman*>(entity.get());
                    if (enderman->carriedBlock() == Block::Air)
                        continue;
                    carriedBlockRenderer.spawn(enderman->carriedBlock(),
                                               enderman->carriedPosition());
                    anyCarried = true;
                }
                if (anyCarried) {
                    carriedBlockRenderer.draw(program, projection, view, textureAtlas, uiAtlas);
                    while (!carriedBlockRenderer.items().empty())
                        carriedBlockRenderer.removeLast();
                }
            }
            signRenderer.drawWorldText(world, signs, uiAssets, projection, view,
                                       camera.position); // WOOD_SIGN_TEXT
            debugOverlay.passMark("items+mobs");
            {
                // THIRD_PERSON
                const Vec3 avatarVelocity = player.velocity();
                const float avatarSpeed = std::sqrt(avatarVelocity.x * avatarVelocity.x +
                                                    avatarVelocity.z * avatarVelocity.z);
                const bool avatarSwims =
                    player.headUnderwater() || (player.inWater() && !player.isGrounded());
                // PLAYER_ANIM: attack / mine swing (same inputs as the first-person hand).
                const bool avatarHandBusy = inventoryOpen || craftingOpen || chestOpen ||
                                            furnaceOpen || brewingStandOpen ||
                                            worldMouseBlockedUntilRelease;
                playerAvatar.setSwing(leftMouseDown && !avatarHandBusy,
                                      rightClicked && !avatarHandBusy && !shieldReady &&
                                          eatTimer < 0.0f && drinkTimer < 0.0f);
                // HURT_OVERLAY: red flash when the player loses health.
                static float avatarLastHealth = -1.0f;
                const float avatarHealth = survival.health();
                if (avatarLastHealth >= 0.0f && avatarHealth < avatarLastHealth - 0.001f)
                    playerAvatar.flashHurt();
                avatarLastHealth = avatarHealth;
                playerAvatar.setUsing(eatTimer >= 0.0f, drinkTimer >= 0.0f); // EAT_DRINK
                playerAvatar.setBowDrawn(bowHandFrame != 0);                 // BOW
                playerAvatar.setTridentRaised(g_tridentChargeSeconds >
                                              0.12f);            // REDSTONE_TRIDENT_CHARGE
                playerAvatar.setDead(survival.health() <= 0.0f); // DEATH
                playerAvatar.setBlocking(shieldReady);           // SHIELD
                playerAvatar.setSneaking(player.isSneaking());   // SNEAK
                playerAvatar.update(deltaTime, camera.yaw, camera.pitch, avatarSpeed, avatarSwims,
                                    player.isSeated());
                if (thirdPerson &&
                    !statusEffects.active(EffectType::Invisibility)) { // INVISIBILITY
                    playerAvatar.setArmor(inventory.equippedArmorView()); // ARMOR
                    playerAvatar.draw(program, player.position());
                    // ITEM_IN_HAND: the held item in the right hand
                    Mat4 handArmModel;
                    if (playerAvatar.rightArmModel(handArmModel)) {
                        droppedItems.drawHeld(
                            program, projection, view, textureAtlas, uiAtlas,
                            inventory.selectedStack(), handArmModel,
                            (g_tridentChargeSeconds > 0.12f
                                 ? 9
                                 : bowHandFrame)); // BOW_PULLING, REDSTONE_TRIDENT_CHARGE: 9 =
                                                   // trident raised
                        const ItemStack& heldForShield = inventory.selectedStack();
                        if (heldForShield.isCraftItem() &&
                            heldForShield.craftItem == CraftItem::Shield) { // SHIELD_IN_HAND
                            handRenderer.drawWorldShield(projection, view, handArmModel,
                                                         playerAvatar.shieldTilt(), 0.9f);
                        }
                    }
                }
            }
            {
                // WATER_GEN: translucent water, after everything opaque.
                glUseProgram(program);
                glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                                   model.value.data());
                glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                                   projection.value.data());
                glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE,
                                   view.value.data());
                glUniform1f(glGetUniformLocation(program, "daylight"), atmosphereDaylight);
                glUniform4f(glGetUniformLocation(program, "hurtTint"), 0.0f, 0.0f, 0.0f, 0.0f);
                glUniform1f(glGetUniformLocation(program, "fogStart"), fogNear);
                glUniform1f(glGetUniformLocation(program, "fogEnd"), fogFar);
                glUniform1f(glGetUniformLocation(program, "terrainPass"), 1.0f);
                glActiveTexture(GL_TEXTURE0);
                glBindTexture(GL_TEXTURE_2D, textureAtlas);
                glEnable(GL_BLEND);
                glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                glDepthMask(GL_FALSE);
                world.drawWater(frustum);
                glUniform1f(glGetUniformLocation(program, "terrainPass"), 0.0f);
                debugOverlay.passMark("water");
                glDepthMask(GL_TRUE);
                glDisable(GL_BLEND);
            }
            // WEATHER_COLUMNS: rain and snow columns around the player, like Minecraft
            if (!underwater && weatherRenderer.ready() && worldWeatherIntensity > 0.01f) {
                const auto weatherProbe = [&](int x, int z, int yLow, int yHigh) {
                    WeatherRenderer::Column column;
                    const BiomeType biome = world.biomeAtWorld(x, z);
                    if (biome == BiomeType::Desert || biome == BiomeType::Badlands)
                        return column; // no precipitation there
                    const bool cold =
                        biome == BiomeType::SnowyPlains || biome == BiomeType::IceSpikes ||
                        biome == BiomeType::SnowySlopes || biome == BiomeType::Grove ||
                        biome == BiomeType::FrozenPeaks || biome == BiomeType::JaggedPeaks ||
                        biome == BiomeType::FrozenOcean || biome == BiomeType::DeepFrozenOcean ||
                        biome == BiomeType::FrozenRiver || biome == BiomeType::SnowyTaiga;
                    column.kind = cold ? 2 : 1;
                    for (int y = yHigh; y >= yLow; --y) {
                        Block block = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, y, z, block)) {
                            column.kind = 0; // chunk not loaded
                            return column;
                        }
                        if (world.isSolidAtBlock(x, y, z) || isWaterBlock(block)) {
                            column.top = y;
                            break;
                        }
                    }
                    return column;
                };
                weatherRenderer.update(camera.position, deltaTime, weatherProbe);
                weatherRenderer.draw(projection, view, camera.position,
                                     static_cast<float>(glfwGetTime()), worldWeatherIntensity,
                                     std::max(atmosphereDaylight, 0.18f));
            }
            {   // PARTICLE_LIGHT: the same light curves as the terrain shader
                const float seeing = std::max(nightVision ? 1.0f : 0.0f,
                                              statusEffects.nightVisionScale());
                breakParticles.setLightSampler([&world, atmosphereDaylight, seeing](Vec3 p) {
                    const int x = static_cast<int>(std::floor(p.x));
                    const int y = static_cast<int>(std::floor(p.y));
                    const int z = static_cast<int>(std::floor(p.z));
                    // a stairs or slab cell holds no light: look one block higher too
                    const float sky = static_cast<float>(std::max(
                        world.skyLightAt(x, y, z), world.skyLightAt(x, y + 1, z))) / 15.0f;
                    const float block = static_cast<float>(std::max(
                        world.blockLightAt(x, y, z), world.blockLightAt(x, y + 1, z))) / 15.0f;
                    const float level = std::clamp(atmosphereDaylight * sky, 0.0f, 1.0f);
                    const float curve = level / std::max(0.25f, 4.0f - 3.0f * level);
                    const float lit = std::min(1.0f, 0.039f + level + (curve - level) * 0.22f +
                                                         block / std::max(0.25f, 4.0f - 3.0f * block));
                    return lit + (std::max(lit, 0.9f) - lit) * std::min(seeing, 1.0f);
                });
            }
            particleEngine.draw(projection, view, textureAtlas, uiAtlas);
            if (!inventoryOpen && hasTarget) {
                BlockBox partialBox{};              // DOOR_OUTLINE
                BlockBox shapeBoxes[MaxShapeBoxes]; // WOOD_FENCES
                const int shapeCount =
                    (isFenceBlock(target.blockType) || isFenceGateBlock(target.blockType) ||
                     isSignBlock(target.blockType)        /* WOOD_SIGNS */
                     || isShapedPartial(target.blockType) // SHAPED_BLOCKS
                     || isBannerBlock(target.blockType) || isBellBlock(target.blockType))
                        ? blockShapeBoxes(world, target.blockType, target.block.x, target.block.y,
                                          target.block.z, ShapeUse::Select, shapeBoxes)
                        : 0;
                if (shapeCount > 0) {
                    for (int index = 0; index < shapeCount; ++index) {
                        const BlockBox& box = shapeBoxes[index];
                        outline.drawBox(target.block, projection, view,
                                        {box.minX, box.minY, box.minZ},
                                        {box.maxX, box.maxY, box.maxZ});
                    }
                } else if (target.blockType == Block::IronBars ||
                           isGlassPaneBlock(target.blockType)) { // BARS_OUTLINE
                    // One frame per part of the bars: the post and every arm.
                    const int barConnections = ironBarsConnections([&](int dx, int dz) {
                        Block neighbour = Block::Air;
                        if (!world.tryGetBlockAtWorld(target.block.x + dx, target.block.y,
                                                      target.block.z + dz, neighbour)) {
                            neighbour = Block::Air;
                        }
                        return neighbour;
                    });
                    BlockBox barBoxes[5];
                    const int barBoxCount = ironBarsBoxes(barConnections, barBoxes);
                    for (int barIndex = 0; barIndex < barBoxCount; ++barIndex) {
                        outline.drawBox(target.block, projection, view,
                                        {barBoxes[barIndex].minX, barBoxes[barIndex].minY,
                                         barBoxes[barIndex].minZ},
                                        {barBoxes[barIndex].maxX, barBoxes[barIndex].maxY,
                                         barBoxes[barIndex].maxZ});
                    }
                } else if (target.blockType == Block::Chest ||
                           redstone::isTrappedChest(target.blockType)) { // CHEST_LATCH
                    outline.drawBox(target.block, projection, view,
                                    {1.0f / 16.0f, 0.0f, 1.0f / 16.0f},
                                    {15.0f / 16.0f, 14.0f / 16.0f, 15.0f / 16.0f});
                } else if (partialBlockBox(target.blockType, partialBox)) {
                    outline.drawBox(target.block, projection, view,
                                    {partialBox.minX, partialBox.minY, partialBox.minZ},
                                    {partialBox.maxX, partialBox.maxY, partialBox.maxZ});
                } else {
                    outline.draw(target.block, projection, view,
                                 target.blockType == Block::SnowLayer ? 2.0f / 16.0f
                                 : isBedBlock(target.blockType)       ? 9.0f / 16.0f
                                                                      : 1.0f);
                }
            }
            {
                // How much sky is above the player: the hand is dimmer in caves.
                const int eyeX = static_cast<int>(std::floor(camera.position.x));
                const int eyeY = static_cast<int>(std::floor(camera.position.y));
                const int eyeZ = static_cast<int>(std::floor(camera.position.z));
                float exposure = 1.0f;
                for (int above = 1; above <= 40 && exposure > 0.0f; ++above) {
                    Block cell = Block::Air;
                    if (!world.tryGetBlockAtWorld(eyeX, eyeY + above, eyeZ, cell))
                        break;
                    if (cell == Block::Air || isPlantBlock(cell))
                        continue;
                    if (cell == Block::Leaves || cell == Block::JungleLeaves ||
                        cell == Block::AcaciaLeaves) {
                        exposure *= 0.7f;
                    } else if (cell == Block::Glass) {
                        exposure *= 0.9f;
                    } else {
                        exposure = 0.0f;
                    }
                }
                handExposure += (exposure - handExposure) * std::min(1.0f, deltaTime * 3.0f);

                HandRenderer::Frame handFrame;
                handFrame.deltaTime = deltaTime;
                handFrame.aspect = aspectRatio;
                handFrame.fieldOfView = BaseFieldOfView;
                handFrame.light = lighting.brightness * (0.30f + 0.70f * handExposure);
                if (nightVision || statusEffects.active(EffectType::NightVision)) {
                    handFrame.light = std::max(handFrame.light, 0.85f);
                } // NIGHT_VISION
                const bool handBusy = inventoryOpen || craftingOpen || chestOpen || furnaceOpen ||
                                      brewingStandOpen || worldMouseBlockedUntilRelease;
                handFrame.swingHeld = leftMouseDown && !handBusy;
                handFrame.swingNow = rightClicked && !handBusy && !shieldReady && eatTimer < 0.0f &&
                                     drinkTimer < 0.0f; // HOLD_TO_EAT/DRINK: own animation
                handFrame.blocking = shieldReady;
                handFrame.eatProgress =
                    eatTimer >= 0.0f ? eatTimer / foodEatSeconds(inventory.slot(eatSlot).craftItem)
                    : drinkTimer >= 0.0f ? drinkTimer / DrinkSeconds
                                         : -1.0f; // HOLD_TO_EAT/DRINK
                // THIRD_PERSON: the hand paddles while swimming.
                const bool handSwims = player.inWater() && !player.isGrounded();
                swimHandBlend +=
                    ((handSwims ? 1.0f : 0.0f) - swimHandBlend) * std::min(1.0f, deltaTime * 6.0f);
                if (handSwims)
                    swimHandPhase += deltaTime * (3.0f + walkSpeedNow * 1.5f);
                const Mat4 swimHandMatrix =
                    translationMatrix(
                        {0.0f,
                         -0.10f * swimHandBlend + std::sin(swimHandPhase) * 0.05f * swimHandBlend,
                         0.0f}) *
                    rotationXMatrix(std::sin(swimHandPhase) * 12.0f * swimHandBlend);
                handFrame.bob = bobMatrix * swimHandMatrix;
                if (!thirdPerson) {
                    HandRenderer::TridentCharge =
                        std::min(1.0f, g_tridentChargeSeconds / 0.5f); // REDSTONE_TRIDENT_CHARGE
                    handRenderer.draw(inventory.selectedStack(), textureAtlas, uiAtlas, handFrame,
                                      uiAssets.enchantedGlintItem);
                }
            }
            debugOverlay.passMark("particles+hand");
            sceneBuffer.end(width, height); // RENDER_SCALE
            { // MAPS: the held map is shown in the bottom right corner
                const ItemStack& shownMap = inventory.selectedStack();
                if (shownMap.isCraftItem() && shownMap.craftItem == CraftItem::FilledMap &&
                    shownMap.durability > 0 && !inventoryOpen && !craftingOpen && !signEditorOpen) {
                    const Vec3 mapLook = camera.forward();
                    MapSystem::draw(width, height, shownMap.durability, player.position().x,
                                    player.position().z, mapLook.x, mapLook.z);
                }
            }
            double cursorX = 0.0;
            double cursorY = 0.0;
            glfwGetCursorPos(window, &cursorX, &cursorY);
            int windowWidth = 0;
            int windowHeight = 0;
            glfwGetWindowSize(window, &windowWidth, &windowHeight);
            if (windowWidth > 0 && windowHeight > 0) {
                cursorX *= static_cast<double>(width) / windowWidth;
                cursorY *= static_cast<double>(height) / windowHeight;
            }
            const std::vector<CraftRecipeId> drawRecipes =
                (inventoryOpen || craftingOpen)
                    ? filteredRecipes(recipeBook, inventory, craftingGridSize)
                    : std::vector<CraftRecipeId>{};
            if (brewingStandOpen) {
                (void)tryBrewPotion(chests.open(brewingStandX, brewingStandY, brewingStandZ),
                                    deltaTime, brewingProgress);
            }
            if (chestOpen) {
                const ChestState* shownChest = chests.find(chestX, chestY, chestZ);
                const ChestState emptyChest{};
                if (hopperScreenOpen) { // HOPPER_UI
                    Block openedContainerBlock = Block::Air;
                    const bool crafterPowered =
                        inventoryUI.crafterScreen() &&
                        world.tryGetBlockAtWorld(chestX, chestY, chestZ, openedContainerBlock) &&
                        redstone::crafterTriggered(openedContainerBlock);
                    inventoryUI.drawHopper(width, height, inventory, carried, cursorX, cursorY,
                                           shownChest != nullptr ? *shownChest : emptyChest,
                                           textureAtlas, uiAtlas, crafterPowered);
                } else {
                    inventoryUI.drawChest(width, height, inventory, carried, cursorX, cursorY,
                                          shownChest != nullptr ? *shownChest : emptyChest,
                                          textureAtlas, uiAtlas,
                                          barrelBlockOpened ? "Barrel" : "Chest");
                }
            } else if (furnaceOpen) {
                const FurnaceState* shownFurnace = furnaces.find(furnaceX, furnaceY, furnaceZ);
                const FurnaceState emptyFurnace{};
                if (nautilusScreen != nullptr) {
                    inventoryUI.drawNautilus(width, height, inventory, carried, cursorX, cursorY,
                                             shownFurnace != nullptr ? *shownFurnace : emptyFurnace,
                                             textureAtlas, uiAtlas);
                } else {
                    inventoryUI.drawFurnace(width, height, inventory, carried, cursorX, cursorY,
                                            shownFurnace != nullptr ? *shownFurnace : emptyFurnace,
                                            furnaceScreenBlock, textureAtlas, uiAtlas);
                }
            } else if (brewingStandOpen) {
                const ChestState* shownStand =
                    chests.find(brewingStandX, brewingStandY, brewingStandZ);
                const ChestState emptyStand{};
                inventoryUI.drawBrewingStand(width, height, inventory, carried, cursorX, cursorY,
                                             shownStand != nullptr ? *shownStand : emptyStand,
                                             brewingProgress, textureAtlas, uiAtlas);
            } else if (merchantOpen) { // VILLAGER_TRADES
                inventoryUI.drawMerchant(width, height, inventory, carried, cursorX, cursorY,
                                         tradeMenu.view(), textureAtlas, uiAtlas);
            } else if (stonecutterOpen) {
                const ChestState* station = chests.find(stonecutterX, stonecutterY, stonecutterZ);
                const ChestState emptyStation{};
                if (loomScreen) { // LOOM
                    inventoryUI.drawLoom(width, height, inventory, carried, cursorX, cursorY,
                                         station != nullptr ? *station : emptyStation, loomPattern,
                                         loomScroll, textureAtlas, uiAtlas);
                } else if (grindstoneScreen) { // REDSTONE_GRINDSTONE
                    inventoryUI.drawGrindstone(width, height, inventory, carried, cursorX, cursorY,
                                               station != nullptr ? *station : emptyStation,
                                               textureAtlas, uiAtlas);
                } else if (smithingScreen) { // SMITHING
                    inventoryUI.setSmithingMode(true);
                    inventoryUI.drawAnvil(width, height, inventory, carried, cursorX, cursorY,
                                          station != nullptr ? *station : emptyStation,
                                          survival.experienceLevel(), textureAtlas, uiAtlas);
                } else if (anvilScreen) { // ANVIL
                    inventoryUI.setSmithingMode(false);
                    inventoryUI.drawAnvil(width, height, inventory, carried, cursorX, cursorY,
                                          station != nullptr ? *station : emptyStation,
                                          survival.experienceLevel(), textureAtlas, uiAtlas);
                } else if (cartographyScreen) { // CARTOGRAPHY
                    inventoryUI.drawCartography(width, height, inventory, carried, cursorX, cursorY,
                                                station != nullptr ? *station : emptyStation,
                                                textureAtlas, uiAtlas);
                } else if (enchantingScreen) { // ENCHANTING
                    const ChestState& slots = station != nullptr ? *station : emptyStation;
                    const int bookshelves =
                        enchantingBookshelfCount(world, stonecutterX, stonecutterY, stonecutterZ);
                    const auto offers =
                        makeEnchantmentOffers(enchantingSeed, bookshelves, slots.slots[0]);
                    inventoryUI.drawEnchantingTable(width, height, inventory, carried, cursorX,
                                                    cursorY, slots, offers, textureAtlas, uiAtlas,
                                                    survival.experienceLevel(),
                                                    enchantingSeed); // ENCHANT_UI_V2
                } else {
                    inventoryUI.drawStonecutter(width, height, inventory, carried, cursorX, cursorY,
                                                station != nullptr ? *station : emptyStation,
                                                selectedStonecutterRecipe, textureAtlas, uiAtlas);
                }
            } else {
                inventoryUI.draw(width, height, inventory, carried, cursorX, cursorY, inventoryOpen,
                                 craftingOpen, craftingGridSize, craftingGrid, recipeBook,
                                 drawRecipes, textureAtlas, uiAtlas, program, droppedItems,
                                 survival, armorProtectionPoints(inventory), statusEffects);
            }
            // BED: fade to black while sleeping, and the "cannot sleep" message.
            {
                const float fade = sleepTimer < 0.0f ? 0.0f
                                   : sleepTimer < 1.5f
                                       ? sleepTimer / 1.5f
                                       : std::max(0.0f, 1.0f - (sleepTimer - 1.5f) / 1.5f);
                const char* shownMessage = sleepMessageTimer > 0.0f ? sleepMessage : "";
                if (fade > 0.0f || *shownMessage != '\0') {
                    inventoryUI.drawSleepOverlay(width, height, fade, shownMessage);
                }
            }
            if (const char* toast = advancements.toast()) { // ADVANCEMENTS
                inventoryUI.drawToast(width, height, "Advancement Made!", toast);
            }
            if (signEditorOpen) { // WOOD_SIGN_TEXT
                signRenderer.drawEditor(uiAssets, width, height, signEdit, glfwGetTime());
            }
            debugOverlay.passMark("hud");
            // DEBUG_F3: the F3 debug screen (own font and shader, see
            // DebugOverlay.hpp).
            if (debugScreen) {
                debugOverlay.tick(now);
                const Vec3 feet = player.position();
                const Vec3 look = camera.forward();
                const int blockX = static_cast<int>(std::floor(feet.x));
                const int blockY = static_cast<int>(std::floor(feet.y));
                const int blockZ = static_cast<int>(std::floor(feet.z));
                const int chunkSize = static_cast<int>(Chunk::Size);
                const auto floorDivide = [](int value, int divisor) {
                    int quotient = value / divisor;
                    if (value % divisor != 0 && ((value < 0) != (divisor < 0)))
                        --quotient;
                    return quotient;
                };
                const int chunkX = floorDivide(blockX, chunkSize);
                const int chunkZ = floorDivide(blockZ, chunkSize);
                const BiomeType biome = world.biomeAtWorld(blockX, blockZ);
                const char* biomeName = "Other";
                switch (biome) {
                case BiomeType::Plains:
                    biomeName = "Plains";
                    break;
                case BiomeType::SunflowerPlains:
                    biomeName = "Sunflower Plains";
                    break; // SUNFLOWER_PLAINS
                case BiomeType::Forest:
                    biomeName = "Forest";
                    break;
                case BiomeType::FlowerForest:
                    biomeName = "Flower Forest";
                    break;
                case BiomeType::BirchForest:
                    biomeName = "Birch Forest";
                    break;
                case BiomeType::Taiga:
                    biomeName = "Taiga";
                    break;
                case BiomeType::OldGrowthTaiga:
                    biomeName = "Old Growth Taiga";
                    break;
                case BiomeType::OldGrowthPineTaiga:
                    biomeName = "Old Growth Pine Taiga";
                    break;
                case BiomeType::DarkForest:
                    biomeName = "Dark Forest";
                    break;
                case BiomeType::PaleGarden:
                    biomeName = "Pale Garden";
                    break; // PALE_GARDEN
                case BiomeType::WindsweptHills:
                    biomeName = "Windswept Hills";
                    break;
                case BiomeType::WindsweptGravellyHills: // WINDSWEPT_VARIANTS
                    biomeName = "Windswept Gravelly Hills";
                    break;
                case BiomeType::WindsweptForest:
                    biomeName = "Windswept Forest";
                    break;
                case BiomeType::SnowyTaiga:
                    biomeName = "Snowy Taiga";
                    break;
                case BiomeType::SnowyPlains:
                    biomeName = "Snowy Plains";
                    break;
                case BiomeType::IceSpikes:
                    biomeName = "Ice Spikes";
                    break;
                case BiomeType::Grove:
                    biomeName = "Grove";
                    break;
                case BiomeType::SnowySlopes:
                    biomeName = "Snowy Slopes";
                    break;
                case BiomeType::FrozenPeaks:
                    biomeName = "Frozen Peaks";
                    break;
                case BiomeType::JaggedPeaks:
                    biomeName = "Jagged Peaks";
                    break;
                case BiomeType::FrozenRiver:
                    biomeName = "Frozen River";
                    break;
                case BiomeType::FrozenOcean:
                    biomeName = "Frozen Ocean";
                    break;
                case BiomeType::DeepFrozenOcean:
                    biomeName = "Deep Frozen Ocean";
                    break;
                case BiomeType::Desert:
                    biomeName = "Desert";
                    break;
                case BiomeType::Badlands:
                    biomeName = "Badlands";
                    break;
                case BiomeType::ErodedBadlands:
                    biomeName = "Eroded Badlands";
                    break;                      // ERODED_BADLANDS
                case BiomeType::WoodedBadlands: // WOODED_BADLANDS
                    biomeName = "Wooded Badlands";
                    break;
                case BiomeType::Savanna:
                    biomeName = "Savanna";
                    break;
                case BiomeType::WindsweptSavanna:
                    biomeName = "Windswept Savanna";
                    break;
                case BiomeType::SavannaPlateau:
                    biomeName = "Savanna Plateau";
                    break;
                case BiomeType::StonyPeaks:
                    biomeName = "Stony Peaks";
                    break;
                case BiomeType::Jungle:
                    biomeName = "Jungle";
                    break;
                case BiomeType::SparseJungle:
                    biomeName = "Sparse Jungle";
                    break;
                case BiomeType::BambooJungle:
                    biomeName = "Bamboo Jungle";
                    break; // BAMBOO_JUNGLE
                case BiomeType::MushroomFields:
                    biomeName = "Mushroom Fields";
                    break; // MUSHROOM_FIELDS
                case BiomeType::Meadow:
                    biomeName = "Meadow";
                    break;
                case BiomeType::Mountains:
                    biomeName = "Mountains";
                    break;
                case BiomeType::CherryGrove:
                    biomeName = "Cherry Grove";
                    break;
                default:
                    break;
                }
                const char* facing = std::fabs(look.x) > std::fabs(look.z)
                                         ? (look.x > 0.0f ? "east (+X)" : "west (-X)")
                                         : (look.z > 0.0f ? "south (+Z)" : "north (-Z)");
                unsigned long long entityCount = 0;
                for (const auto& entity : entityManager.entities()) {
                    (void)entity;
                    ++entityCount;
                }
                std::vector<std::string> debugLeft;
                debugLeft.push_back(DebugOverlay::format("Mini Voxel (%.0f fps, %.1f ms)",
                                                         debugOverlay.fps(),
                                                         debugOverlay.frameMilliseconds()));
                debugLeft.push_back(
                    DebugOverlay::format("XYZ: %.3f / %.3f / %.3f", feet.x, feet.y, feet.z));
                debugLeft.push_back(
                    DebugOverlay::format("Block: %d %d %d", blockX, blockY, blockZ));
                debugLeft.push_back(DebugOverlay::format("Chunk: %d %d in %d %d", chunkX, chunkZ,
                                                         blockX - chunkX * chunkSize,
                                                         blockZ - chunkZ * chunkSize));
                debugLeft.push_back(DebugOverlay::format("Facing: %s (yaw %.1f, pitch %.1f)",
                                                         facing, camera.yaw, camera.pitch));
                debugLeft.push_back(
                    DebugOverlay::format("Biome: %s (#%d)", biomeName, static_cast<int>(biome)));
                debugLeft.push_back(DebugOverlay::format("Surface height: %d",
                                                         world.terrainHeightAt(blockX, blockZ)));
                if (hasTarget) {
                    const char* targetName = blockDisplayName(target.blockType);
                    debugLeft.push_back(DebugOverlay::format(
                        "Looking at: %s (%d %d %d), %.1f m",
                        targetName != nullptr ? targetName : "?", target.block.x, target.block.y,
                        target.block.z, target.distance));
                } else {
                    debugLeft.push_back("Looking at: nothing");
                }
                debugLeft.push_back(DebugOverlay::format("Time: %s (phase %.2f)",
                                                         dayNight.isNight() ? "night" : "day",
                                                         dayNight.phase()));
                debugLeft.push_back(DebugOverlay::format(
                    "Entities: %llu   Dropped items: %llu", entityCount,
                    static_cast<unsigned long long>(droppedItems.items().size())));
                debugLeft.push_back(
                    DebugOverlay::format("Water updates queued: %llu",
                                         static_cast<unsigned long long>(waterFlow.pending())));
                debugLeft.push_back(DebugOverlay::format(
                    "Camera: %s   Night vision: %s",
                    thirdPerson ? (thirdPersonFront ? "third person (front)" : "third person")
                                : "first person",
                    (nightVision || statusEffects.active(EffectType::NightVision)) ? "on" : "off"));
                // LUSH_FINISH: say so when the player is inside a lush cave (moss,
                // vines, roots ... all around).
                {
                    const Vec3 here = player.position();
                    const int hereX = static_cast<int>(std::floor(here.x));
                    const int hereY = static_cast<int>(std::floor(here.y)) + 1;
                    const int hereZ = static_cast<int>(std::floor(here.z));
                    int lushBlocks = 0;
                    for (int dy = -3; dy <= 4; ++dy) {
                        for (int dz = -5; dz <= 5; ++dz) {
                            for (int dx = -5; dx <= 5; ++dx) {
                                Block nearby = Block::Air;
                                if (!world.tryGetBlockAtWorld(hereX + dx, hereY + dy, hereZ + dz,
                                                              nearby))
                                    continue;
                                if (nearby == Block::MossBlock || nearby == Block::MossCarpet ||
                                    nearby == Block::RootedDirt || nearby == Block::HangingRoots ||
                                    nearby == Block::SporeBlossom ||
                                    (nearby >= Block::CaveVines &&
                                     nearby <= Block::CaveVinesPlantLit)) {
                                    ++lushBlocks;
                                }
                            }
                        }
                    }
                    if (lushBlocks >= 12)
                        debugLeft.push_back("Cave: Lush Caves");
                }
                debugLeft.push_back(DebugOverlay::format(
                    "Seed: %llu", static_cast<unsigned long long>(world.seed())));
                const auto glText = [](GLenum name) {
                    const GLubyte* text = glGetString(name);
                    return std::string(text != nullptr ? reinterpret_cast<const char*>(text) : "?");
                };
                debugLeft.push_back(DebugOverlay::format(
                    "Render scale: %d%% (%dx%d)  [F4]",
                    static_cast<int>(sceneBuffer.scale() * 100.0f + 0.5f),
                    sceneBuffer.renderWidth(width), sceneBuffer.renderHeight(height)));
                debugLeft.push_back(DebugOverlay::format(
                    "Terrain drawn: %d/%d chunks, %.0fk vertices", world.drawnChunkCount,
                    world.loadedChunkCount,
                    static_cast<double>(world.drawnVertexCount) / 1000.0)); // RENDER_SCALE
                std::vector<std::string> debugRight;
                debugRight.push_back("OpenGL " + glText(GL_VERSION));
                debugRight.push_back(glText(GL_RENDERER));
                debugRight.push_back(DebugOverlay::format("Display: %dx%d", width, height));
                debugRight.push_back(DebugOverlay::format("Render distance: %d chunks",
                                                          static_cast<int>(World::RenderRadius)));
                for (const std::string& passLine : debugOverlay.passLines()) {
                    debugLeft.push_back(passLine); // GPU_PASSES
                }
                debugOverlay.draw(width, height, debugLeft, debugRight);
                debugOverlay.passMark("f3 text");
            }
            if (!inventoryOpen) { // RAID
                int raidWidth = 0;
                int raidHeight = 0;
                glfwGetFramebufferSize(window, &raidWidth, &raidHeight);
                raidHud.draw(raidWidth, raidHeight, raid);
            }
            glfwSwapBuffers(window);
            debugOverlay.passMark("swap/vsync");
        }
        glfwPollEvents();
    }

    for (const TntFuse& fuse : tntFuses)
        world.setBlockAtWorld(fuse.x, fuse.y, fuse.z, Block::Tnt);
    fires.extinguishAll(world); // FIRE: do not leave fires in the save
    clearBiomePreview();
    world.clear();
    droppedItemsError.clear();
    if (droppedItemsLoaded &&
        !saveDroppedItems(worldDirectory, droppedItems.items(), droppedItemsError)) {
        std::cerr << "Could not save dropped items: " << droppedItemsError << '\n';
    }
    {
        // WOOD_SIGN_TEXT: a sign that is still being edited keeps what was typed
        if (signEditorOpen)
            signs.set(signEdit.x, signEdit.y, signEdit.z, signEdit.text);
        std::string signSaveError;
        if (!saveSigns(worldDirectory, signs, signSaveError)) {
            std::cerr << "Could not save signs: " << signSaveError << '\n';
        }
    }
    {
        if (openBoat != nullptr) { // BOAT: don't save the screen's copy
            chests.open(0, CartChestY, 0) = {};
            chests.release(0, CartChestY, 0, inventory);
        }
        if (openCart != nullptr) { // CHEST_MINECART: don't save the screen's copy
            chests.open(0, CartChestY, 0) = {};
            chests.release(0, CartChestY, 0, inventory);
        }
        std::string chestSaveError;
        if (!saveChests(worldDirectory, chests, chestSaveError)) {
            std::cerr << "Could not save chests: " << chestSaveError << '\n';
        }
    }
    {
        std::string furnaceSaveError;
        if (!saveFurnaces(worldDirectory, furnaces, furnaceSaveError)) {
            std::cerr << "Could not save furnaces: " << furnaceSaveError << '\n';
        }
    }
    inventoryError.clear();
    const bool craftingGridReturned = returnCraftingGrid(inventory, craftingGrid);
    if (!craftingGridReturned) {
        std::cerr << "Could not return crafting ingredients; keeping the last valid "
                     "inventory save\n";
    }
    if (inventoryLoaded && craftingGridReturned &&
        !saveInventory(worldDirectory, inventory, carried, inventoryError)) {
        std::cerr << "Could not save player inventory: " << inventoryError << '\n';
    }
    if (survivalSaveAllowed) {
        std::string survivalSaveError;
        if (!saveSurvivalStats(worldDirectory, survival, survivalSaveError)) {
            std::cerr << "Could not save player survival stats: " << survivalSaveError << '\n';
        }
    }
    {
        std::string experienceSaveError;
        if (!saveExperience(worldDirectory, survival, experienceSaveError)) {
            std::cerr << "Could not save experience: " << experienceSaveError << '\n';
        }
    }
    outline.clear();
    signRenderer.clear(); // WOOD_SIGN_TEXT
    storeVehicles();
    if (!raid.save(worldDirectory)) { // RAID_SAVE
        std::cerr << "Could not save the raid\n";
    }
    if (!saveTime(worldDirectory, dayNight)) { // TIME-SAVE
        std::cerr << "Could not save the time of day\n";
    }
    { // VILLAGER-SAVE
        std::string villagerError;
        if (!villagerStore.save(worldDirectory, entityManager, villagerError)) {
            std::cerr << "Could not save villagers: " << villagerError << '\n';
        }
    }
    entityManager.clear();
    raidHud.shutdown(); // RAID
    illagerMagic.shutdown();
    ZombieModel::shutdown();
    VillagerModel::shutdown();
    CreakingModel::shutdown();    // CREAKING
    SkeletonModel::shutdown();    // SKELETON
    PillagerModel::shutdown();    // PILLAGER
    RavagerModel::shutdown();     // RAID
    VexModel::shutdown();         // RAID
    WitchModel::shutdown();       // REDSTONE_WITCH
    Arrow::releaseTridentModel(); // REDSTONE_TRIDENT_MODEL
    SpiderModel::shutdown();
    CreeperModel::shutdown();
    PhantomModel::shutdown();  // REDSTONE_PHANTOM
    EndermanModel::shutdown(); // REDSTONE_ENDERMAN
    SheepModel::shutdown();
    CowModel::shutdown();
    PigModel::shutdown();
    CamelModel::shutdown();
    RabbitModel::shutdown();
    NautilusModel::shutdown();
    GoatModel::shutdown();
    FoxModel::shutdown();
    WolfModel::shutdown();
    BeeModel::shutdown();
    ChickenModel::shutdown();
    LlamaModel::shutdown();
    PolarBearModel::shutdown(); // POLAR_BEAR
    ParrotModel::shutdown();    // PARROT_V1
    OcelotModel::shutdown();    // OCELOT_V1
    PandaModel::shutdown();     // PANDA_V1
    SlimeModel::shutdown();     // SLIME_FROG
    FrogModel::shutdown();
    TadpoleModel::shutdown();  // TADPOLE
    MinecartModel::shutdown(); // RAILS
    BoatModel::shutdown();     // BOAT
    DonkeyModel::shutdown();
    SnowmanModel::shutdown();    // SNOWMAN
    CatModel::shutdown();        // CAT
    SilverfishModel::shutdown(); // SILVERFISH
    IronGolemModel::shutdown();  // IRON_GOLEM
    HorseModel::shutdown();
    ArmadilloModel::shutdown();
    FishModel::shutdown();
    AxolotlModel::shutdown(); // AXOLOTL
    MapSystem::shutdown();    // MAPS
    SquidModel::shutdown();
    Bat::shutdown(); // BAT
    ArmorStand::shutdown(); // ARMOR_STAND
    leads::shutdown();
    ItemFrame::shutdown(); // ITEM_FRAME
    TurtleModel::shutdown();  // TURTLE
    DolphinModel::shutdown(); // DOLPHIN
    soundManager.shutdown();
    shadowMap.clear();
    skyRenderer.clear();
    weatherRenderer.clear(); // WEATHER_COLUMNS
    handRenderer.clear();
    playerAvatar.clear();
    celestialRenderer.clear();
    inventoryUI.clear();
    debugOverlay.clear(); // DEBUG_F3
    releaseUiAssets(uiAssets);
    particleEngine.clearRenderers();
    droppedItems.clearRenderer();
    activeInventory = nullptr;
    glDeleteTextures(1, &uiAtlas);
    sceneBuffer.clear(); // RENDER_SCALE
    glDeleteTextures(1, &textureAtlas);
    glDeleteProgram(program);
    glfwDestroyWindow(window);
    glfwTerminate();
    return EXIT_SUCCESS;
}
