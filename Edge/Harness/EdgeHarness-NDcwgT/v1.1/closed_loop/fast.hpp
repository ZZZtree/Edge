#pragma once
#include <cstring>

#include "trt.hpp"
using Key64 = unsigned long long;
void launchPack(const unsigned char*, float*, cudaStream_t);
void launchReduce(const float*, Key64*, cudaStream_t);
// One in-flight frame. The camera producer must await completion before reuse.
struct FastVision {
  Net& n;
  unsigned char *canvas{}, *mapped{};
  Key64 *device{}, *host{};
  cudaGraphExec_t graph{};
  FastVision(const FastVision&) = delete;
  explicit FastVision(Net& net) : n(net) {
    check(n.size == 8400 * 85 && n.inputCount == 640 * 640 * 3, "YOLOX shape");
    cu(cudaHostAlloc(&canvas, 640 * 640 * 3, cudaHostAllocMapped));
    cu(cudaHostGetDevicePointer(&mapped, canvas, 0));
    cu(cudaMalloc(&device, sizeof(Key64)));
    cu(cudaMallocHost(&host, sizeof(Key64)));
  }
  void record() {
    launchPack(mapped, n.input, n.stream);
    cu(cudaGetLastError());
    check(n.ctx->enqueueV3(n.stream), "YOLOX enqueue");
    cu(cudaMemsetAsync(device, 0, sizeof(Key64), n.stream));
    launchReduce(n.output, device, n.stream);
    cu(cudaGetLastError());
    cu(cudaMemcpyAsync(host, device, sizeof(Key64), cudaMemcpyDeviceToHost,
                       n.stream));
  }
  void capture() {
    cu(cudaStreamBeginCapture(n.stream, cudaStreamCaptureModeThreadLocal));
    record();
    cudaGraph_t g{};
    cu(cudaStreamEndCapture(n.stream, &g));
    cu(cudaGraphInstantiate(&graph, g, nullptr, nullptr, 0));
    cu(cudaGraphDestroy(g));
  }
  int label() const { return *host ? int((~unsigned(*host)) % 80u) : -1; }
  double run(bool replay) {
    if (replay)
      cu(cudaGraphLaunch(graph, n.stream));
    else
      record();
    cu(cudaStreamSynchronize(n.stream));
    check(*host != ~Key64(0), "invalid YOLOX probabilities");
    unsigned bits = unsigned(*host >> 32);
    float score;
    memcpy(&score, &bits, sizeof(score));
    return score;
  }
  ~FastVision() {
    cudaStreamSynchronize(n.stream);
    if (graph) cudaGraphExecDestroy(graph);
    cudaFreeHost(host);
    cudaFree(device);
    cudaFreeHost(canvas);
  }
};
