#include <cstdio>
#include <cstdlib>
#include <chrono>
#include <vector>
#include <algorithm>
#include <cuda_runtime.h>
void launchWarpRGB(const unsigned char*,float*,cudaStream_t);
void launchRGB(const unsigned char*,float*,cudaStream_t);
static void ck(cudaError_t e) {
  if(e!=cudaSuccess){fprintf(stderr,"%s\n",cudaGetErrorString(e));exit(2);}
}

// Cycle through independent mapped camera frames. Each stream owns an output.
// Logical bandwidth counts addressed RGB bytes and written FP32 bytes once.
int main(){
  constexpr size_t frame=800*540*3, n=640*640, floats=n*3, ring=48;
  constexpr int rounds=480;
  unsigned char *host,*mapped;
  ck(cudaHostAlloc(&host,frame*ring,cudaHostAllocMapped));
  ck(cudaHostGetDevicePointer(&mapped,host,0));
  unsigned seed=5;
  for(size_t i=0;i<frame*ring;i++){
    seed=seed*1664525u+1013904223u;
    host[i]=seed>>24;
  }
  float* out[4];
  cudaStream_t streams[4];
  for(int i=0;i<4;i++){
    ck(cudaStreamCreateWithFlags(streams+i,cudaStreamNonBlocking));
    ck(cudaMalloc(out+i,floats*sizeof(float)));
  }
  std::vector<float> ref(floats),cand(floats);
  for(int i=0;i<ring;i++){
    auto src=mapped+i*frame;
    launchRGB(src,out[0],streams[0]);
    launchWarpRGB(src,out[1],streams[1]);
    ck(cudaDeviceSynchronize());
    ck(cudaMemcpy(ref.data(),out[0],floats*4,cudaMemcpyDeviceToHost));
    ck(cudaMemcpy(cand.data(),out[1],floats*4,cudaMemcpyDeviceToHost));
    if(cand!=ref){fprintf(stderr,"mismatch %d\n",i);return 1;}
  }
  fprintf(stderr,"PASS 48 independent frames (58,982,400 floats)\n");
  puts("streams,pair,warp,frames,milliseconds,logical_GBps");
  for(int k:{1,4}){
    for(int pair=-2;pair<10;pair++)for(int j=0;j<2;j++){
      int opt=(pair+j)&1;
      auto t=std::chrono::steady_clock::now();
      for(int i=0;i<rounds;i++){
        int h=i%k;
        auto src=mapped+(i%ring)*frame;
        if(opt) launchWarpRGB(src,out[h],streams[h]);
        else launchRGB(src,out[h],streams[h]);
      }
      ck(cudaDeviceSynchronize());
      double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t).count();
      if(pair>=0)printf("%d,%d,%d,%d,%.4f,%.4f\n",k,pair,opt,rounds,ms,rounds*double(floats)*5/(ms*1e6));
    }
  }
  for(int i=0;i<4;++i){ck(cudaFree(out[i]));ck(cudaStreamDestroy(streams[i]));}
  ck(cudaFreeHost(host));
}
