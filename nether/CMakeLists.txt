cmake_minimum_required(VERSION 3.16)
project(MiniVoxelNether LANGUAGES CXX)

find_package(OpenGL REQUIRED)
find_package(PkgConfig REQUIRED)
find_package(Python3 REQUIRED COMPONENTS Interpreter)
pkg_check_modules(GLFW REQUIRED IMPORTED_TARGET glfw3)
pkg_check_modules(GLEW REQUIRED IMPORTED_TARGET glew)
pkg_check_modules(PNG REQUIRED IMPORTED_TARGET libpng)
pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(nether_world
    NetherChunk.cpp
    NetherFortress.cpp
    NetherPlayer.cpp
    NetherPlayerModel.cpp
    NetherWorld.cpp
)
target_include_directories(nether_world PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_compile_options(nether_world PRIVATE -Wall -Wextra -Wpedantic)

# Block sounds (SDL audio + libsndfile loaded at runtime), same approach as the overworld.
add_library(nether_sound NetherSound.cpp)
target_include_directories(nether_sound PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(nether_sound PUBLIC nether_world PkgConfig::SDL2 ${CMAKE_DL_LIBS})
target_compile_options(nether_sound PRIVATE -Wall -Wextra -Wpedantic)

set(NETHER_RUNTIME_DIR "${CMAKE_CURRENT_BINARY_DIR}/nether")
set(NETHER_ATLAS "${NETHER_RUNTIME_DIR}/nether_atlas.png")
add_custom_command(
    OUTPUT "${NETHER_ATLAS}"
    COMMAND "${CMAKE_COMMAND}" -E make_directory "${NETHER_RUNTIME_DIR}"
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/generate_atlas.py"
            --output "${NETHER_ATLAS}"
    DEPENDS
        "${CMAKE_CURRENT_SOURCE_DIR}/generate_atlas.py"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/netherrack.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/nether_quartz_ore.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/soul_sand.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/bedrock.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/soul_soil.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/glowstone.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/nether_gold_ore.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/lava_still.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/gravel.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/basalt_side.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/basalt_top.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/blackstone.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/blackstone_top.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/bone_block_side.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/bone_block_top.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/soul_fire_0.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/spawner.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_nylium.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_nylium_side.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_stem.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_stem_top.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_wart_block.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/shroomlight.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_fungus.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_roots.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/nether_sprouts.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/twisting_vines.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/twisting_vines_plant.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/crimson_nylium.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/crimson_nylium_side.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/crimson_stem.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/crimson_stem_top.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/nether_wart_block.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/crimson_fungus.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/crimson_roots.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/nether_bricks.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/destroy_stage_0.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/destroy_stage_1.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/destroy_stage_2.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/destroy_stage_3.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/destroy_stage_4.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/destroy_stage_5.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/destroy_stage_6.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/destroy_stage_7.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/destroy_stage_8.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/destroy_stage_9.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/../assets/textures/generate_atlas.py"
    VERBATIM
)
add_custom_target(nether_texture_atlas ALL DEPENDS "${NETHER_ATLAS}")

add_executable(mini_nether
    NetherStandalone.cpp
    entities/EntityRegistry.cpp
    entities/EntityRenderRegistry.cpp
    entities/NetherEntityRegistration.cpp
    entities/NetherEntityManager.cpp
    entities/NetherEntityPhysics.cpp
    entities/NetherMobRenderer.cpp
    entities/NetherTextureCache.cpp
    entity/hostile/Piglin/NetherPiglin.cpp
    entity/hostile/hoglin/NetherHoglin.cpp
    entity/hostile/ghast/NetherGhast.cpp
    entity/hostile/witherskeleton/NetherWitherSkeleton.cpp
    entity/hostile/blaze/NetherBlaze.cpp
    entity/hostile/blaze/NetherSpawnerBlaze.cpp
    entity/projectile/fireball/NetherFireball.cpp
    entity/projectile/fireball/NetherBlazeFireball.cpp
    entity/environment/flame/NetherFlame.cpp
    entity/hostile/Piglin/NetherPiglinModel.cpp
    entity/hostile/hoglin/NetherHoglinModel.cpp
    entity/hostile/ghast/NetherGhastModel.cpp
    entity/hostile/witherskeleton/NetherWitherSkeletonModel.cpp
    entity/hostile/blaze/NetherBlazeModel.cpp
    entity/projectile/fireball/NetherFireballModel.cpp
    entity/environment/flame/NetherFlameModel.cpp
    NetherGame.cpp
    "${CMAKE_CURRENT_SOURCE_DIR}/../src/TextureAtlas.cpp"
    MapSystemStub.cpp # REDSTONE_NETHER_LINK
)
target_include_directories(mini_nether PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}"
    "${CMAKE_CURRENT_SOURCE_DIR}/../src"
)
target_link_libraries(mini_nether PRIVATE
    nether_world
    nether_sound
    OpenGL::GL
    PkgConfig::GLFW
    PkgConfig::GLEW
    PkgConfig::PNG
)
target_compile_definitions(mini_nether PRIVATE
    NETHER_ATLAS_PATH="${NETHER_ATLAS}"
    NETHER_AUDIO_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"
    OVERWORLD_AUDIO_DIR="${CMAKE_CURRENT_SOURCE_DIR}/../assets/audio"
    NETHER_PIGLIN_TEXTURE_PATH="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/entity/Piglin/piglin.png" NETHER_HOGLIN_TEXTURE_PATH="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/entity/hoglin/hoglin.png"
)
target_compile_options(mini_nether PRIVATE -Wall -Wextra -Wpedantic)
set_target_properties(mini_nether PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${NETHER_RUNTIME_DIR}"
)
add_dependencies(mini_nether nether_texture_atlas)

enable_testing()
add_executable(nether_world_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/../tests/NetherWorldTests.cpp"
)
target_link_libraries(nether_world_tests PRIVATE nether_world)
add_dependencies(nether_world_tests nether_texture_atlas)
target_compile_options(nether_world_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME nether_world_tests COMMAND nether_world_tests)

add_executable(nether_player_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/../tests/NetherPlayerTests.cpp"
)
target_link_libraries(nether_player_tests PRIVATE nether_world)
target_compile_options(nether_player_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME nether_player_tests COMMAND nether_player_tests)

add_executable(nether_fortress_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/../tests/NetherFortressTests.cpp"
)
target_link_libraries(nether_fortress_tests PRIVATE nether_world)
target_compile_options(nether_fortress_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME nether_fortress_tests COMMAND nether_fortress_tests)

add_executable(nether_sound_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/../tests/NetherSoundTests.cpp"
)
target_link_libraries(nether_sound_tests PRIVATE nether_sound)
target_compile_options(nether_sound_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME nether_sound_tests COMMAND nether_sound_tests)
add_test(NAME nether_sound_assets COMMAND nether_sound_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"
    "${CMAKE_CURRENT_SOURCE_DIR}/../assets/audio")

# Wither Skeleton: AI and model (no OpenGL calls: only the vertex struct is used).
add_executable(nether_witherskeleton_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/../tests/NetherWitherSkeletonTests.cpp"
    entities/NetherEntityPhysics.cpp
    entity/hostile/witherskeleton/NetherWitherSkeleton.cpp
    entity/hostile/witherskeleton/NetherWitherSkeletonModel.cpp
)
target_include_directories(nether_witherskeleton_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(nether_witherskeleton_tests PRIVATE nether_world PkgConfig::GLEW)
target_compile_options(nether_witherskeleton_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME nether_witherskeleton_tests COMMAND nether_witherskeleton_tests)

# Blaze: AI, fireball and model (no OpenGL calls: only the vertex struct is used).
add_executable(nether_blaze_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/../tests/NetherBlazeTests.cpp"
    entities/NetherEntityPhysics.cpp
    entity/hostile/blaze/NetherBlaze.cpp
    entity/hostile/blaze/NetherBlazeModel.cpp
    entity/hostile/blaze/NetherSpawnerBlaze.cpp
    entity/projectile/fireball/NetherBlazeFireball.cpp
)
target_include_directories(nether_blaze_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(nether_blaze_tests PRIVATE nether_world PkgConfig::GLEW)
target_compile_options(nether_blaze_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME nether_blaze_tests COMMAND nether_blaze_tests)
