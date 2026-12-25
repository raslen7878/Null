#pragma once

// RENDER_SCALE: draws the 3D scene into a smaller off-screen buffer and stretches it over the
// window. The cost of drawing grows with the number of pixels, so 50% means about 4 times
// fewer pixels to shade; the HUD and the F3 text are still drawn at the full window size.
//
//   begin(width, height)  right before the 3D pass is cleared
//   end(width, height)    right after the 3D pass, before the HUD
//   cycle()               F4: 100% -> 75% -> 50% -> 100%
//
// Needs an OpenGL 3.3 core context. clear() frees the buffers.

#include <GL/glew.h>

#include <algorithm>
#include <array>
#include <cstdio>

class SceneBuffer {
  public:
    static constexpr std::array<float, 3> Scales{{1.0f, 0.75f, 0.5f}};

    float scale() const {
        return Scales[static_cast<std::size_t>(scaleIndex)];
    }
    void cycle() {
        scaleIndex = (scaleIndex + 1) % static_cast<int>(Scales.size());
    }
    int renderWidth(int width) const {
        return scaled(width);
    }
    int renderHeight(int height) const {
        return scaled(height);
    }

    void begin(int width, int height) {
        active = false;
        if (scale() >= 0.999f || failed || width <= 0 || height <= 0)
            return;
        const int targetWidth = scaled(width);
        const int targetHeight = scaled(height);
        if (framebuffer == 0 || targetWidth != bufferWidth || targetHeight != bufferHeight) {
            if (!create(targetWidth, targetHeight)) {
                failed = true;
                return;
            }
        }
        glBindFramebuffer(GL_FRAMEBUFFER, framebuffer);
        glViewport(0, 0, bufferWidth, bufferHeight);
        active = true;
    }

    void end(int width, int height) {
        if (!active)
            return;
        active = false;
        // The window's own depth buffer was not used this frame: clear it for the HUD.
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        glDepthMask(GL_TRUE);
        glClear(GL_DEPTH_BUFFER_BIT);
        glBindFramebuffer(GL_READ_FRAMEBUFFER, framebuffer);
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER, 0);
        glBlitFramebuffer(0, 0, bufferWidth, bufferHeight, 0, 0, width, height, GL_COLOR_BUFFER_BIT,
                          scale() <= 0.55f ? GL_NEAREST : GL_LINEAR);
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        glViewport(0, 0, width, height);
    }

    void clear() {
        destroy();
        failed = false;
    }

  private:
    int scaleIndex{2}; // starts at 50%
    bool active{false};
    bool failed{false};
    GLuint framebuffer{0};
    GLuint colorBuffer{0};
    GLuint depthBuffer{0};
    int bufferWidth{0};
    int bufferHeight{0};

    int scaled(int size) const {
        return scale() >= 0.999f ? size : std::max(1, static_cast<int>(size * scale() + 0.5f));
    }

    void destroy() {
        if (framebuffer != 0)
            glDeleteFramebuffers(1, &framebuffer);
        if (colorBuffer != 0)
            glDeleteRenderbuffers(1, &colorBuffer);
        if (depthBuffer != 0)
            glDeleteRenderbuffers(1, &depthBuffer);
        framebuffer = 0;
        colorBuffer = 0;
        depthBuffer = 0;
        bufferWidth = 0;
        bufferHeight = 0;
    }

    bool create(int width, int height) {
        destroy();
        glGenFramebuffers(1, &framebuffer);
        glGenRenderbuffers(1, &colorBuffer);
        glGenRenderbuffers(1, &depthBuffer);
        glBindRenderbuffer(GL_RENDERBUFFER, colorBuffer);
        glRenderbufferStorage(GL_RENDERBUFFER, GL_RGBA8, width, height);
        glBindRenderbuffer(GL_RENDERBUFFER, depthBuffer);
        glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT24, width, height);
        glBindRenderbuffer(GL_RENDERBUFFER, 0);
        glBindFramebuffer(GL_FRAMEBUFFER, framebuffer);
        glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_RENDERBUFFER,
                                  colorBuffer);
        glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER,
                                  depthBuffer);
        const GLenum status = glCheckFramebufferStatus(GL_FRAMEBUFFER);
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        if (status != GL_FRAMEBUFFER_COMPLETE) {
            std::fprintf(stderr,
                         "SceneBuffer: framebuffer not complete (0x%x), "
                         "render scale disabled\n",
                         static_cast<unsigned>(status));
            destroy();
            return false;
        }
        bufferWidth = width;
        bufferHeight = height;
        return true;
    }
};
