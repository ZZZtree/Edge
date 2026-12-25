#include <cuda_runtime.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <vector>
using Key = unsigned long long;
void launchReduce(const float*, Key*, cudaStream_t);
void require(cudaError_t err) {
  if (err != cudaSuccess) {
    fprintf(stderr, "%s\n", cudaGetErrorString(err));
    exit(1);
  }
}
Key expected(float value, int row, int cls) {
  unsigned bits;
  memcpy(&bits, &value, sizeof(bits));
  return (Key(bits) << 32) | ~unsigned(80 * row + cls);
}
int main() {
  std::vector<float> x(8400 * 85, 0.f);
  float* device;
  Key* result;
  cudaStream_t stream;
  require(cudaStreamCreate(&stream));
  require(cudaMalloc(&device, x.size() * sizeof(float)));
  require(cudaMalloc(&result, sizeof(Key)));
  auto test = [&](const char* name, Key expect) {
    Key actual;
    require(cudaMemcpyAsync(device, x.data(), x.size() * sizeof(float),
                            cudaMemcpyHostToDevice, stream));
    require(cudaMemsetAsync(result, 0, sizeof(Key), stream));
    launchReduce(device, result, stream);
    require(cudaGetLastError());
    require(cudaMemcpyAsync(&actual, result, sizeof(Key),
                            cudaMemcpyDeviceToHost, stream));
    require(cudaStreamSynchronize(stream));
    if (actual != expect) {
      fprintf(stderr, "%s: %llx vs %llx\n", name, actual, expect);
      exit(1);
    }
    printf("OK %s\n", name);
  };
  test("empty", 0);
  x[8399 * 85 + 4] = 1.f;
  x.back() = .25f;
  test("last anchor", expected(.25f, 8399, 79));
  x[13 * 85 + 4] = .5f;
  x[13 * 85 + 5 + 70] = .5f;
  test("weighted tie across blocks", expected(.25f, 13, 70));
  x[13 * 85 + 5 + 3] = .5f;
  test("class tie", expected(.25f, 13, 3));
  x[14 * 85 + 4] = .75f;
  x[14 * 85 + 5 + 36] = .5f;
  test("same block", expected(.375f, 14, 36));
  x[85 + 5] = std::numeric_limits<float>::quiet_NaN();
  test("nonfinite", ~Key(0));
  require(cudaFree(result));
  require(cudaFree(device));
  require(cudaStreamDestroy(stream));
}
