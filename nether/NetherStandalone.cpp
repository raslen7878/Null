#include "NetherGame.hpp"

#include <GL/glew.h>
#include <GLFW/glfw3.h>

#include <iostream>

int main() {
    if (glfwInit() != GLFW_TRUE) {
        std::cerr << "Could not initialize GLFW\n";
        return 1;
    }
    glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 3);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 3);
    glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);
    GLFWwindow* window = glfwCreateWindow(1100, 700, "Mini Voxel - Nether", nullptr, nullptr);
    if (window == nullptr) {
        std::cerr << "Could not create the Nether window\n";
        glfwTerminate();
        return 1;
    }
    glfwMakeContextCurrent(window);
    glfwSwapInterval(1);
    if (glewInit() != GLEW_OK) {
        std::cerr << "Could not initialize GLEW\n";
        glfwDestroyWindow(window);
        glfwTerminate();
        return 1;
    }
    glGetError();

    const int result = nether::runGame(window);
    glfwDestroyWindow(window);
    glfwTerminate();
    return result;
}
