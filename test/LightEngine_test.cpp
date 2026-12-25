#include "LightEngine.hpp"   // build: g++ -std=c++17 -O2 LightEngine_test.cpp -o light_test && ./light_test
#include <cstdio>
#include <cstdlib>
#include <map>
#include <random>
constexpr int H = 48;
struct W { std::map<std::array<int,3>, int> b; int kind(int x,int y,int z) const { auto i=b.find({x,y,z}); return i==b.end()?0:i->second; } };
// kinds: 0 air, 1 stone, 2 leaves/water (opacity 3), 3 torch (emit 14), 4 glowstone (solid, emit 15), 5 glass
int opacityOf(int k){ return k==1||k==4?15:k==2?3:0; }
int emitOf(int k){ return k==3?14:k==4?15:0; }
LightEngine make(W& w){ return LightEngine(H,{[&w](int x,int y,int z){return opacityOf(w.kind(x,y,z));},[&w](int x,int y,int z){return emitOf(w.kind(x,y,z));}}); }
int compare(LightEngine& a, LightEngine& b){ int bad=0; for(int x=-48;x<48;++x)for(int z=-48;z<48;++z)for(int y=0;y<H;++y){ if(a.skyLight(x,y,z)!=b.skyLight(x,y,z)||a.blockLight(x,y,z)!=b.blockLight(x,y,z)){ if(bad<5) std::printf("diff at %d %d %d sky %d/%d block %d/%d\n",x,y,z,a.skyLight(x,y,z),b.skyLight(x,y,z),a.blockLight(x,y,z),b.blockLight(x,y,z)); ++bad; } } return bad; }
int main(){
  std::mt19937 rng(7); W w;
  for(int x=-48;x<48;++x)for(int z=-48;z<48;++z){ int h=14+(int)(6*std::sin(x*0.2)+4*std::cos(z*0.3)); for(int y=0;y<=h;++y) w.b[{x,y,z}]=1; }
  for(int i=0;i<1500;++i){ int x=rng()%96-48,y=rng()%20,z=rng()%96-48; w.b.erase({x,y,z}); }          // caves
  for(int i=0;i<120;++i){ int x=rng()%96-48,y=rng()%40,z=rng()%96-48; w.b[{x,y,z}]=2; }
  for(int i=0;i<40;++i){ int x=rng()%96-48,y=rng()%24,z=rng()%96-48; w.b[{x,y,z}]=3; }
  LightEngine a=make(w);
  for(int cx=-3;cx<3;++cx)for(int cz=-3;cz<3;++cz) a.chunkLoaded(cx,cz);
  int fails=0;
  for(int round=0;round<12;++round){
    for(int i=0;i<40;++i){ int x=rng()%80-40,y=rng()%36,z=rng()%80-40; int k=rng()%6; if(k==0) w.b.erase({x,y,z}); else w.b[{x,y,z}]=k; a.blockChanged(x,y,z); }
    LightEngine b=make(w);
    for(int cz=2;cz>=-3;--cz)for(int cx=2;cx>=-3;--cx) b.chunkLoaded(cx,cz);   // other load order
    int bad=compare(a,b); std::printf("round %d: %d differences\n",round,bad); fails+=bad;
  }
  std::printf(fails? "FAIL\n":"ALL OK\n"); return fails!=0;
}
