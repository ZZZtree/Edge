#include <cuda_runtime.h>
#include <cstdio>
#include <vector>
#include <cassert>
void launchRGB(const unsigned char*,float*,cudaStream_t);
int main() {
  constexpr size_t n=640*640, bytes=800*540*3;
  std::vector<unsigned char> image(bytes), bgr(3*n);
  std::vector<float> chw(3*n);
  unsigned char* raw=nullptr;
  float* out=nullptr;
  assert(cudaMalloc(&raw,bytes)==cudaSuccess);
  assert(cudaMalloc(&out,3*n*sizeof(float))==cudaSuccess);
  for(int trial=0;trial<3;trial++) {
    assert(fread(image.data(),1,bytes,stdin)==bytes);
    assert(fread(bgr.data(),1,3*n,stdin)==3*n);
    assert(cudaMemcpy(raw,image.data(),bytes,cudaMemcpyHostToDevice)==cudaSuccess);
    launchRGB(raw,out,nullptr);
    assert(cudaMemcpy(chw.data(),out,3*n*sizeof(float),cudaMemcpyDeviceToHost)==cudaSuccess);
    for(size_t i=0;i<n;++i)
      for(size_t c=0;c<3;c++)
        assert(chw[c*n+i]==float(bgr[3*i+c]));
  }
  cudaFree(raw);
  cudaFree(out);
  puts("PASS 3 x 1228800 RGB -> BGR planar floats matched Qt");
}
