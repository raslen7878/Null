
cmake_minimum_required(VERSION 3.16)
project(MiniVoxel LANGUAGES CXX)

find_program(CCACHE_PROGRAM ccache)
if(CCACHE_PROGRAM)
    set(CMAKE_CXX_COMPILER_LAUNCHER "${CCACHE_PROGRAM}")
endif()

# Default to Release when no build type is specified.
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Villages from the .nbt files (tools/make_villages.py); the stub is used when not generated.
if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/src/VillageData.cpp")
    set(VILLAGE_DATA src/VillageData.cpp)
else()
    set(VILLAGE_DATA src/VillageDataStub.cpp)
endif()

find_package(OpenGL REQUIRED)
find_package(Threads REQUIRED)
find_package(PkgConfig REQUIRED)

pkg_check_modules(GLFW REQUIRED IMPORTED_TARGET glfw3)
pkg_check_modules(GLEW REQUIRED IMPORTED_TARGET glew)
pkg_check_modules(PNG REQUIRED IMPORTED_TARGET libpng)
pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)

# ============================================================
# OVERWORLD
# ============================================================

add_executable(mini_voxel
    nether/NetherChunk.cpp
    nether/NetherPlayer.cpp
    nether/NetherPlayerModel.cpp
    nether/NetherWorld.cpp

    nether/NetherFortress.cpp
    src/biomes/Biome.cpp
    src/ImageAnalysis.cpp
    src/RecipeBook.cpp
    src/UiAssets.cpp
    src/BlockOutline.cpp
    src/BlockBreakParticles.cpp
    src/ParticleEngine.cpp
    src/BlockInteraction.cpp
    src/BlockRaycast.cpp
    src/CelestialRenderer.cpp
    src/CelestialTextureProcessing.cpp
    src/DayNightCycle.cpp
    src/Crafting.cpp
    src/DroppedItems.cpp
    src/EnchantingTable.cpp src/Anvil.cpp src/AnvilMenu.cpp src/LootTables.cpp
    src/EnchantBook.cpp
    src/Inventory.cpp
    src/InventorySave.cpp
    src/InventoryUI.cpp
    src/main.cpp
    src/Leads.cpp
    src/entities/mobs/hostile/vex/Vex.cpp
    src/IllagerMagic.cpp
    src/entities/mobs/hostile/ravager/Ravager.cpp
    src/Raid.cpp src/RaidHud.cpp
    src/VillageStructure.cpp ${VILLAGE_DATA}
    src/Chunk.cpp
    src/Player.cpp
    src/PlayerModel.cpp
    src/PlayerAvatar.cpp
    src/SoundManager.cpp
    src/SurvivalSave.cpp
    src/SurvivalStats.cpp
    src/ShadowMap.cpp
    src/WaterAnimation.cpp
    src/Tools.cpp
    src/TextureAtlas.cpp
    src/World.cpp src/StructureData.cpp src/VillageStructure.cpp ${VILLAGE_DATA}
    src/redstone/Redstone.cpp
    src/MapSystem.cpp
    src/WorldSave.cpp
    src/Furnace.cpp
    src/Chest.cpp
)

target_include_directories(mini_voxel PRIVATE src)

target_link_libraries(mini_voxel PRIVATE
    OpenGL::GL
    PkgConfig::GLFW
    PkgConfig::GLEW
    PkgConfig::PNG
    PkgConfig::SDL2
    Threads::Threads
    ${CMAKE_DL_LIBS}
)

target_compile_options(mini_voxel PRIVATE
    -Wall -Wextra -Wpedantic
)

# Overworld entity sources
file(GLOB_RECURSE ENTITY_SOURCES CONFIGURE_DEPENDS
    "${CMAKE_SOURCE_DIR}/src/entities/*.cpp"
)

target_sources(mini_voxel PRIVATE ${ENTITY_SOURCES})

# ============================================================
# NETHER
# ============================================================

# Nether owns its executable, libraries, atlas and its own tests.
add_subdirectory(nether)

# NETHER_DIMENSION: the Nether runtime is callable from the main game's existing
# GLFW window as well as from the standalone mini_nether launcher.
file(GLOB_RECURSE NETHER_ENTITY_SOURCES CONFIGURE_DEPENDS
    "${CMAKE_CURRENT_SOURCE_DIR}/nether/entities/*.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/nether/entity/*.cpp"
)
# Old standalone Piglin experiments are not part of mini_nether and use a
# different sound API; keep the shared runtime source list aligned with it.
list(FILTER NETHER_ENTITY_SOURCES EXCLUDE REGEX "/Piglin/(Piglin|PiglinModel)\\.cpp$")
target_sources(mini_voxel PRIVATE
    nether/NetherGame.cpp
    ${NETHER_ENTITY_SOURCES}
)
target_include_directories(mini_voxel PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/nether")
target_link_libraries(mini_voxel PRIVATE nether_sound)
target_compile_definitions(mini_voxel PRIVATE
    OVERWORLD_BLOCK_ATLAS_PATH="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/atlas.png"
    NETHER_ATLAS_PATH="${CMAKE_BINARY_DIR}/nether/nether/nether_atlas.png"
    NETHER_AUDIO_DIR="${CMAKE_CURRENT_SOURCE_DIR}/nether/assets/audio"
    OVERWORLD_AUDIO_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"
    NETHER_PIGLIN_TEXTURE_PATH="${CMAKE_CURRENT_SOURCE_DIR}/nether/assets/textures/entity/Piglin/piglin.png"
    NETHER_HOGLIN_TEXTURE_PATH="${CMAKE_CURRENT_SOURCE_DIR}/nether/assets/textures/entity/hoglin/hoglin.png"
)
add_dependencies(mini_voxel nether_texture_atlas)

# ============================================================
# END
# ============================================================

add_subdirectory(end)

# ============================================================
# OVERWORLD TESTS
# ============================================================

enable_testing()

add_executable(village_placement_tests tests/VillagePlacementTests.cpp) # VILLAGE_SPACING
target_include_directories(village_placement_tests PRIVATE src)
add_test(NAME village_placement_tests COMMAND village_placement_tests)

add_executable(redstone_infrastructure_tests
    tests/RedstoneInfrastructureTests.cpp
    src/redstone/Redstone.cpp
)

target_include_directories(redstone_infrastructure_tests PRIVATE src)

target_compile_options(redstone_infrastructure_tests PRIVATE
    -Wall -Wextra -Wpedantic
)

add_test(
    NAME redstone_infrastructure_tests
    COMMAND redstone_infrastructure_tests
)

add_executable(world_persistence_tests
    tests/WorldPersistenceTests.cpp
    src/biomes/Biome.cpp
    src/Chunk.cpp
    src/World.cpp src/StructureData.cpp src/VillageStructure.cpp ${VILLAGE_DATA}
    src/WorldSave.cpp
)

target_include_directories(world_persistence_tests PRIVATE src)

target_link_libraries(world_persistence_tests PRIVATE
    OpenGL::GL
    PkgConfig::GLEW
    Threads::Threads
)

target_compile_options(world_persistence_tests PRIVATE
    -Wall -Wextra -Wpedantic
)

target_compile_definitions(world_persistence_tests PRIVATE
    MINI_VOXEL_HEADLESS_TESTS
)

add_test(
    NAME world_persistence_tests
    COMMAND world_persistence_tests
)

add_executable(voxel_lighting_tests
    tests/VoxelLightingTests.cpp
)

target_include_directories(voxel_lighting_tests PRIVATE src)

target_compile_options(voxel_lighting_tests PRIVATE
    -Wall -Wextra -Wpedantic
)

add_test(
    NAME voxel_lighting_tests
    COMMAND voxel_lighting_tests
)

add_executable(biome_tests
    tests/BiomeTests.cpp
    src/biomes/Biome.cpp
)

target_include_directories(biome_tests PRIVATE src)

target_compile_options(biome_tests PRIVATE
    -Wall -Wextra -Wpedantic
)

add_test(
    NAME biome_tests
    COMMAND biome_tests
)

add_executable(inventory_tests
    src/biomes/Biome.cpp
    src/TextureAtlas.cpp
    src/ImageAnalysis.cpp
    src/RecipeBook.cpp
    src/UiAssets.cpp
    tests/InventoryTests.cpp
    src/BlockBreakParticles.cpp
    src/ParticleEngine.cpp
    src/BlockInteraction.cpp
    src/BlockRaycast.cpp
    src/Crafting.cpp
    src/DroppedItems.cpp
    src/Chunk.cpp
    src/Inventory.cpp
    src/InventorySave.cpp
    src/InventoryUI.cpp
    src/SurvivalStats.cpp
    src/Furnace.cpp
    src/Tools.cpp
    src/World.cpp src/StructureData.cpp src/VillageStructure.cpp ${VILLAGE_DATA}
    src/WorldSave.cpp
)

target_include_directories(inventory_tests PRIVATE src)

target_link_libraries(inventory_tests PRIVATE
    OpenGL::GL
    PkgConfig::GLEW
    PkgConfig::PNG
    Threads::Threads
)

target_compile_options(inventory_tests PRIVATE
    -Wall -Wextra -Wpedantic
)

target_compile_definitions(inventory_tests PRIVATE
    MINI_VOXEL_HEADLESS_TESTS
)

add_test(
    NAME inventory_tests
    COMMAND inventory_tests
)

add_executable(survival_stats_tests
    tests/SurvivalStatsTests.cpp
    src/SurvivalStats.cpp
    src/SurvivalSave.cpp
    src/Inventory.cpp
    src/Tools.cpp
)

target_include_directories(survival_stats_tests PRIVATE src)

target_compile_options(survival_stats_tests PRIVATE
    -Wall -Wextra -Wpedantic
)

add_test(
    NAME survival_stats_tests
    COMMAND survival_stats_tests
)

add_executable(day_night_cycle_tests
    tests/DayNightCycleTests.cpp
    src/CelestialTextureProcessing.cpp
    src/DayNightCycle.cpp
)

target_include_directories(day_night_cycle_tests PRIVATE src)

target_compile_options(day_night_cycle_tests PRIVATE
    -Wall -Wextra -Wpedantic
)

add_test(
    NAME day_night_cycle_tests
    COMMAND day_night_cycle_tests
)

add_executable(sound_manager_tests
    tests/SoundManagerTests.cpp
    src/SoundManager.cpp
)

target_include_directories(sound_manager_tests PRIVATE src)

target_link_libraries(sound_manager_tests PRIVATE
    PkgConfig::SDL2
    ${CMAKE_DL_LIBS}
)

target_compile_options(sound_manager_tests PRIVATE
    -Wall -Wextra -Wpedantic
)

add_test(
    NAME sound_manager_tests
    COMMAND sound_manager_tests "${CMAKE_BINARY_DIR}/assets/audio"
)

set_tests_properties(sound_manager_tests PROPERTIES
    ENVIRONMENT "SDL_AUDIODRIVER=dummy"
)

# ============================================================
# TEXTURE ATLAS TEST
# ============================================================

find_package(Python3 COMPONENTS Interpreter QUIET)

if(Python3_Interpreter_FOUND)
    add_test(
        NAME texture_atlas_tests
        COMMAND "${Python3_EXECUTABLE}"
                "${CMAKE_SOURCE_DIR}/tests/TextureAtlasTests.py"
                "${CMAKE_SOURCE_DIR}/assets/textures/generate_atlas.py"
                "${CMAKE_SOURCE_DIR}/assets/textures"
    )
endif()

# ============================================================
# ASSETS
# ============================================================

file(COPY assets DESTINATION "${CMAKE_BINARY_DIR}")

