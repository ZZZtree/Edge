#pragma once
#include "fast.hpp"

// X preserves KV, feedback and the async renderer. F changes execution
// without changing generation length. G additionally retires explanations.
struct TrialPolicy {
  char id;
  bool suite() const {return id=='X'||id=='F'||id=='G';}
  bool integrated() const {return id=='F'||id=='G';}
  bool pooled() const {return id!='A' && id!='X';}
  bool pair_head() const {return id=='P'||id=='S'||integrated();}
  bool early() const {return id=='U'||id=='S'||id=='G';}
  bool calendar() const {return id=='K'||id=='L'||id=='T'||id=='W'||integrated();}
};

// Each graph owns its input address. Only one vision job at a time can
// touch the shared TensorRT context. The producer waits for a retirement
// message before reusing a slot, including in the copied control arm.
struct MappedRing {
  // Two RGB frames per stride keep each slot aligned to 256 bytes.
  static constexpr int count=8;
  unsigned char* host;
  array<unique_ptr<Arena>,count> arenas;
  array<unique_ptr<FastVision>,count> views;
  MappedRing(Net& net,unsigned char* base,int stride) : host(base) {
    cu(cudaHostRegister(host,(stride*count+4095)/4096*4096,cudaHostRegisterMapped));
    for(int i=0;i<count;i++) {
      arenas[i]=make_unique<Arena>(base+i*stride,stride);
      views[i]=make_unique<FastVision>(net,*arenas[i],net.stream);
      views[i]->coalesced=true;
      views[i]->capture();
      views[i]->run(true);
    }
  }
  ~MappedRing(){
    for(auto& v:views)v.reset();
    for(auto& a:arenas)a.reset();
    cudaHostUnregister(host);
  }
};
