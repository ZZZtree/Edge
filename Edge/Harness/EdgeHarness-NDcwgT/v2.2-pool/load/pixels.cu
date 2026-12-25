#include <cuda_runtime.h>
using Key = unsigned long long;
constexpr int pixels = 640 * 640;
__global__ void pack(const unsigned char* src, float* dst) {
  int i = blockIdx.x * blockDim.x + threadIdx.x;
  if (i >= pixels) return;
  for (int c = 0; c < 3; c++) dst[i + c * pixels] = src[i * 3 + c];
}
// Nonnegative probabilities sort by IEEE bits. Smaller indices win ties.
// Select the class *before* multiplying to preserve FP32 rounding semantics.
__device__ Key rankScore(float x, int i) {
  return (Key(__float_as_uint(x)) << 32) | unsigned(~i);
}
__device__ Key warpMax(Key x) {
  for (int d = 16; d; d /= 2) x = max(x, __shfl_down_sync(0xffffffff, x, d));
  return x;
}
__global__ void reduceTop(const float* output, Key* result) {
  int lane = threadIdx.x % 32, warp = threadIdx.x / 32;
  int row = blockIdx.x * 8 + warp;
  const float* p = output + 85 * row;
  Key best = 0;
  for (int c = lane; c < 80; c += 32) {
    float x = p[c + 5];
    if (!(x >= 0 && x <= 1))
      best = ~Key(0);
    else if (x > 0)
      best = max(best, rankScore(x, c));
  }
  best = warpMax(best);
  __shared__ Key rows[8];
  if (!lane) {
    float obj = p[4];
    float score = obj * __uint_as_float(unsigned(best >> 32));
    rows[warp] = best == ~Key(0) || !(obj >= 0 && obj <= 1) ? ~Key(0)
                 : score > 0 ? rankScore(score, 80 * row + int(~unsigned(best)))
                             : 0;
  }
  __syncthreads();
  if (!warp) {
    Key winner = warpMax(lane < 8 ? rows[lane] : 0);
    if (!lane) atomicMax(result, winner);
  }
}
void launchPack(const unsigned char* src, float* dst, cudaStream_t s) {
  pack<<<pixels / 256, 256, 0, s>>>(src, dst);
}
void launchReduce(const float* output, Key* result, cudaStream_t s) {
  reduceTop<<<8400 / 8, 256, 0, s>>>(output, result);
}

// Match Qt::FastTransformation pixel centers. Fuse RGB/BGR and HWC/CHW.
__global__ void resizePack(const unsigned char* src,float* dst) {
  int i=blockIdx.x*blockDim.x+threadIdx.x;
  if(i>=pixels)return;
  int x=(2*(i%640)+1)*800/1280, y=(2*(i/640)+1)*540/1280;
  for(int c=0;c<3;++c) dst[i+c*pixels]=src[(y*800+x)*3+2-c];
}
void launchRGB(const unsigned char* src,float* dst,cudaStream_t stream){
  resizePack<<<pixels/256,256,0,stream>>>(src,dst);
}
#include "warp_rgb.cuh"
void launchWarpRGB(const unsigned char* src,float* dst,cudaStream_t s) {
  warpRGB<<<pixels/256,256,0,s>>>(src,dst);
}
