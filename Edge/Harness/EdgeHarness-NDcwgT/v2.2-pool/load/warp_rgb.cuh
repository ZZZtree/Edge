#pragma once
#include <cuda_runtime.h>

// One warp consumes exactly 40 contiguous RGB pixels (120 bytes) per
// 32 output pixels, in 30 aligned words. The 800-pixel pitch is /4.
__global__ void warpRGB(const unsigned char* src,float* dst) {
  constexpr int n=640*640;
  int i=blockIdx.x*blockDim.x+threadIdx.x;
  int lane=threadIdx.x&31;
  int y=(2*(i/640)+1)*540/1280;
  int base=y*600+(i%640/32)*30;
  unsigned w=lane<30 ? reinterpret_cast<const unsigned*>(src)[base+lane] : 0;
  int offset=3*((10*lane+5)/8);
  unsigned a=__shfl_sync(0xffffffff,w,offset/4);
  unsigned b=__shfl_sync(0xffffffff,w,offset/4+1);
  unsigned rgb=__funnelshift_r(a,b,8*(offset&3));
  dst[i]=(rgb>>16)&255;
  dst[i+n]=(rgb>>8)&255;
  dst[i+2*n]=rgb&255;
}
