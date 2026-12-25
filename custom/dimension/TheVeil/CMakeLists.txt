cmake_minimum_required(VERSION 3.16)
project(TheVeil LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(OpenGL REQUIRED)
find_package(PkgConfig REQUIRED)
pkg_check_modules(GLFW REQUIRED IMPORTED_TARGET glfw3)
pkg_check_modules(GLEW REQUIRED IMPORTED_TARGET glew)
pkg_check_modules(PNG REQUIRED IMPORTED_TARGET libpng)
pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)

add_library(the_veil
    src/VeilChunk.cpp
    src/VeilWorld.cpp
)
target_include_directories(the_veil PUBLIC src)
target_compile_options(the_veil PRIVATE -Wall -Wextra -Wpedantic)

add_executable(the_veil_viewer
    src/VeilViewer.cpp
)
target_link_libraries(the_veil_viewer PRIVATE
    the_veil
    OpenGL::GL
    PkgConfig::GLFW
    PkgConfig::GLEW
    PkgConfig::PNG
    PkgConfig::SDL2
)
target_compile_definitions(the_veil_viewer PRIVATE
    VEIL_TEXTURE_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/textures"
    VEIL_MODEL_DIR="${CMAKE_CURRENT_SOURCE_DIR}/models"
    VEIL_SOUND_DIR="${CMAKE_CURRENT_SOURCE_DIR}/sounds"
)
target_compile_options(the_veil_viewer PRIVATE -Wall -Wextra -Wpedantic)

enable_testing()
add_executable(the_veil_tests tests/VeilWorldTests.cpp)
target_link_libraries(the_veil_tests PRIVATE the_veil)
target_compile_options(the_veil_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_tests COMMAND the_veil_tests)

add_executable(the_veil_creature_tests tests/VeilCreaturePhysicsTests.cpp)
target_link_libraries(the_veil_creature_tests PRIVATE the_veil)
target_compile_options(the_veil_creature_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_creature_tests COMMAND the_veil_creature_tests)

add_executable(the_veil_creature_ai_tests tests/VeilCreatureAITests.cpp)
target_link_libraries(the_veil_creature_ai_tests PRIVATE the_veil)
target_compile_options(the_veil_creature_ai_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_creature_ai_tests COMMAND the_veil_creature_ai_tests)

add_executable(the_veil_creature_stalker_tests tests/VeilCreatureStalkerTests.cpp)
target_link_libraries(the_veil_creature_stalker_tests PRIVATE the_veil)
target_compile_options(the_veil_creature_stalker_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_creature_stalker_tests COMMAND the_veil_creature_stalker_tests)

add_executable(the_veil_creature_sound_tests tests/VeilCreatureSoundTests.cpp)
target_link_libraries(the_veil_creature_sound_tests PRIVATE the_veil)
target_compile_options(the_veil_creature_sound_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_creature_sound_tests COMMAND the_veil_creature_sound_tests)

add_executable(the_veil_creature_emergence_tests tests/VeilCreatureEmergenceTests.cpp)
target_include_directories(the_veil_creature_emergence_tests PRIVATE src)
target_compile_options(the_veil_creature_emergence_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_creature_emergence_tests COMMAND the_veil_creature_emergence_tests)

add_executable(the_veil_settlement_tests tests/VeilSettlementTests.cpp)
target_link_libraries(the_veil_settlement_tests PRIVATE the_veil)
target_compile_options(the_veil_settlement_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_settlement_tests COMMAND the_veil_settlement_tests)

add_executable(the_veil_valley_tests tests/VeilValleyTests.cpp)
target_link_libraries(the_veil_valley_tests PRIVATE the_veil)
target_compile_options(the_veil_valley_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_valley_tests COMMAND the_veil_valley_tests)

add_executable(the_veil_emergence_tests tests/VeilCreatureEmergenceTests.cpp)
target_link_libraries(the_veil_emergence_tests PRIVATE the_veil)
target_compile_options(the_veil_emergence_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_emergence_tests COMMAND the_veil_emergence_tests)
