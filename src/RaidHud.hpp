// The raid bar (top of the screen) and the Bad Omen / Hero of the Village icons.
#pragma once

class Raid;

class RaidHud {
  public:
    // Call while the OpenGL context is current. A missing picture is replaced by a
    // plain colour.
    bool initialize();
    void shutdown();
    void draw(int width, int height, const Raid& raid) const;

  private:
    unsigned int program{0};
    unsigned int vertexArray{0};
    unsigned int barBack{0};
    unsigned int barFill{0};
    unsigned int omenIcon{0};
    unsigned int heroIcon{0};
    unsigned int victoryText{0};
    unsigned int defeatText{0};
};
