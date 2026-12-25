cmake_minimum_required(VERSION 3.16)
project(MiniVoxelEnd LANGUAGES CXX)

find_package(OpenGL REQUIRED)
find_package(PkgConfig REQUIRED)
find_package(Python3 REQUIRED COMPONENTS Interpreter)
# The guards let this folder be built on its own or through add_subdirectory(end).
if(NOT TARGET PkgConfig::GLFW)
    pkg_check_modules(GLFW REQUIRED IMPORTED_TARGET glfw3)
endif()
if(NOT TARGET PkgConfig::GLEW)
    pkg_check_modules(GLEW REQUIRED IMPORTED_TARGET glew)
endif()
if(NOT TARGET PkgConfig::PNG)
    pkg_check_modules(PNG REQUIRED IMPORTED_TARGET libpng)
endif()
if(NOT TARGET PkgConfig::SDL2)
    pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(end_world
    EndChunk.cpp
    EndPlayer.cpp
    EndPlayerModel.cpp
    EndWorld.cpp
    EndCity.cpp
    EndCityData.cpp
    EndSave.cpp
)
target_include_directories(end_world PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_compile_options(end_world PRIVATE -Wall -Wextra -Wpedantic)

# Sounds: SDL audio + libsndfile loaded at runtime, same approach as the Nether.
add_library(end_sound EndSound.cpp)
target_include_directories(end_sound PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(end_sound PUBLIC PkgConfig::SDL2 ${CMAKE_DL_LIBS})
target_compile_options(end_sound PRIVATE -Wall -Wextra -Wpedantic)

# Creatures: the shared entity code (core, ai, render) and the Ender Dragon.
add_library(end_entities
    entities/core/EntityManager.cpp
    entities/ai/DragonFlight.cpp
    entities/render/SkinModel.cpp
    entities/render/TextureLoader.cpp
    entities/render/PngReader.cpp
    entities/render/BitmapFont.cpp
    entities/mobs/boss/ender_dragon/EnderDragon.cpp
    entities/mobs/boss/ender_dragon/EnderDragonModel.cpp
    entities/mobs/boss/ender_dragon/DragonDeathRays.cpp
    entities/mobs/boss/ender_dragon/DragonBreath.cpp
    entities/core/EntityPhysics.cpp
    entities/ai/EndermanBrain.cpp
    entities/mobs/hostile/enderman/Enderman.cpp
    entities/mobs/hostile/enderman/EndermanModel.cpp
    entities/mobs/hostile/shulker/Shulker.cpp
    entities/mobs/hostile/shulker/ShulkerBullet.cpp
    entities/mobs/hostile/shulker/ShulkerModel.cpp
    entities/decor/dragon_head/DragonHeadBlock.cpp
    entities/decor/dragon_head/DragonHeadModel.cpp
)
target_include_directories(end_entities PUBLIC
    "${CMAKE_CURRENT_SOURCE_DIR}/entities/core"
    "${CMAKE_CURRENT_SOURCE_DIR}/entities/ai"
    "${CMAKE_CURRENT_SOURCE_DIR}/entities/render"
    "${CMAKE_CURRENT_SOURCE_DIR}/entities/mobs/boss/ender_dragon"
    "${CMAKE_CURRENT_SOURCE_DIR}/entities/mobs/hostile/enderman"
    "${CMAKE_CURRENT_SOURCE_DIR}/entities/mobs/hostile/shulker"
    "${CMAKE_CURRENT_SOURCE_DIR}/entities/decor/dragon_head"
)
target_link_libraries(end_entities PUBLIC end_world OpenGL::GL PkgConfig::GLEW PkgConfig::PNG)
target_compile_options(end_entities PRIVATE -Wall -Wextra -Wpedantic)

set(END_RUNTIME_DIR "${CMAKE_CURRENT_BINARY_DIR}")
set(END_ATLAS "${END_RUNTIME_DIR}/end_atlas.png")
set(END_TEXTURE_FILES
    end_stone obsidian bedrock chorus_plant chorus_flower chorus_flower_dead
    purpur_block purpur_pillar purpur_pillar_top end_stone_bricks
    magenta_stained_glass end_rod ladder
    destroy_stage_0 destroy_stage_1 destroy_stage_2 destroy_stage_3 destroy_stage_4
    destroy_stage_5 destroy_stage_6 destroy_stage_7 destroy_stage_8 destroy_stage_9)
set(END_ATLAS_DEPENDENCIES
    "${CMAKE_CURRENT_SOURCE_DIR}/generate_atlas.py"
    "${CMAKE_CURRENT_SOURCE_DIR}/../assets/textures/generate_atlas.py")
foreach(texture IN LISTS END_TEXTURE_FILES)
    list(APPEND END_ATLAS_DEPENDENCIES
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/${texture}.png")
endforeach()
foreach(chest_texture
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/normal.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/../assets/textures/entity/chest/normal.png")
    if(EXISTS "${chest_texture}")
        list(APPEND END_ATLAS_DEPENDENCIES "${chest_texture}")
    endif()
endforeach()
add_custom_command(
    OUTPUT "${END_ATLAS}"
    COMMAND "${CMAKE_COMMAND}" -E make_directory "${END_RUNTIME_DIR}"
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/generate_atlas.py"
            --output "${END_ATLAS}"
    DEPENDS ${END_ATLAS_DEPENDENCIES}
    VERBATIM
)
add_custom_target(end_texture_atlas ALL DEPENDS "${END_ATLAS}")

add_executable(mini_end
    EndGame.cpp
    "${CMAKE_CURRENT_SOURCE_DIR}/../src/TextureAtlas.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/../src/Chest.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/../src/Inventory.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/../src/Tools.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/../src/InventorySave.cpp"
)
target_include_directories(mini_end PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}"
    "${CMAKE_CURRENT_SOURCE_DIR}/../src"
)
target_link_libraries(mini_end PRIVATE
    end_world
    end_sound
    end_entities
    OpenGL::GL
    PkgConfig::GLFW
    PkgConfig::GLEW
    PkgConfig::PNG
)
target_compile_definitions(mini_end PRIVATE
    END_ATLAS_PATH="${END_ATLAS}"
    END_CRYSTAL_TEXTURE_PATH="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/end_crystal.png"
    END_AUDIO_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"
    END_WORLD_DIR="${CMAKE_CURRENT_SOURCE_DIR}/../worlds/end"
    END_CRYSTAL_BEAM_TEXTURE_PATH="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/gui/end_crystal_beam.png"
    END_GATEWAY_BEAM_TEXTURE_PATH="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/gui/end_gateway_beam.png"
    END_BOSS_BAR_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/gui/boss_bar"
    END_FONT_PATH="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/font/ascii.png"
    END_DRAGON_TEXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/entity/enderdragon"
    END_ENDERMAN_TEXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/entity/enderman"
    END_SHULKER_TEXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/entity/shulker"
)
target_compile_options(mini_end PRIVATE -Wall -Wextra -Wpedantic)
set_target_properties(mini_end PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${END_RUNTIME_DIR}")
add_dependencies(mini_end end_texture_atlas)

enable_testing()
add_executable(end_world_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndWorldTests.cpp")
target_link_libraries(end_world_tests PRIVATE end_world)
target_compile_options(end_world_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_world_tests COMMAND end_world_tests)

add_executable(end_city_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndCityTests.cpp")
target_link_libraries(end_city_tests PRIVATE end_world)
target_compile_options(end_city_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_city_tests COMMAND end_city_tests)

add_executable(end_stairs_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndStairsTests.cpp")
target_link_libraries(end_stairs_tests PRIVATE end_world)
target_compile_options(end_stairs_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_stairs_tests COMMAND end_stairs_tests)

add_executable(end_ladder_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndLadderTests.cpp")
target_link_libraries(end_ladder_tests PRIVATE end_world)
target_compile_options(end_ladder_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_ladder_tests COMMAND end_ladder_tests)

add_executable(end_save_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndSaveTests.cpp")
target_link_libraries(end_save_tests PRIVATE end_world)
target_compile_options(end_save_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_save_tests COMMAND end_save_tests)

add_executable(end_dragon_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndDragonTests.cpp")
target_link_libraries(end_dragon_tests PRIVATE end_entities)
target_compile_options(end_dragon_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_dragon_tests COMMAND end_dragon_tests)

add_executable(end_enderman_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndEndermanTests.cpp")
target_link_libraries(end_enderman_tests PRIVATE end_entities)
target_compile_options(end_enderman_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_enderman_tests COMMAND end_enderman_tests)

add_executable(end_font_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndFontTests.cpp")
target_link_libraries(end_font_tests PRIVATE end_entities)
target_compile_options(end_font_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_font_tests COMMAND end_font_tests)

add_executable(end_sound_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndSoundTests.cpp")
target_link_libraries(end_sound_tests PRIVATE end_sound)
target_compile_options(end_sound_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_sound_tests COMMAND end_sound_tests)
add_test(NAME end_sound_assets COMMAND end_sound_tests
         "${CMAKE_CURRENT_SOURCE_DIR}/assets/audio")
set_tests_properties(end_sound_assets PROPERTIES
    ENVIRONMENT "SDL_AUDIODRIVER=dummy")
