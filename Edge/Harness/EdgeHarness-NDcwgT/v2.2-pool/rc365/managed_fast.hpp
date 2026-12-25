#pragma once
#include <cstring>

#include "managed_net.hpp"
using Key64 = unsigned long long;
void launchWarpRGB(const unsigned char*, float*, cudaStream_t);
void launchRGB(const unsigned char*, float*, cudaStream_t);
void launchPack(const unsigned char*, float*, cudaStream_t);
void launchReduce(const float*, Key64*, cudaStream_t);
// One in-flight frame. The camera producer must await completion before reuse.
struct FastVision {
  Net& n;
  Arena::Lease frame;
  cudaStream_t stream;
  bool rgb, coalesced=false;
  unsigned char *canvas{}, *mapped{};
  Key64 *device{}, *host{};
  cudaGraphExec_t graph{};
  FastVision(const FastVision&) = delete;
  explicit FastVision(Net& net, Arena& camera,cudaStream_t raw=nullptr) : n(net), stream(raw ? raw : net.stream), rgb(raw!=nullptr) {
    check(n.size == 8400 * 85 && n.inputCount == 640 * 640 * 3, "YOLOX shape");
    frame = camera.take(rgb ? 800*540*3 : 640*640*3);
    check(bool(frame), "camera pool exhausted");
    canvas = frame->data;
    cu(cudaHostGetDevicePointer(&mapped, canvas, 0));
    cu(cudaMalloc(&device, sizeof(Key64)));
    cu(cudaMallocHost(&host, sizeof(Key64)));
  }
  void record() {
    if (rgb && coalesced) launchWarpRGB(mapped,n.input,stream);
    else if (rgb) launchRGB(mapped,n.input,stream);
    else launchPack(mapped,n.input,stream);
    cu(cudaGetLastError());
    check(n.ctx->enqueueV3(stream), "YOLOX enqueue");
    cu(cudaMemsetAsync(device, 0, sizeof(Key64), stream));
    launchReduce(n.output, device, stream);
    cu(cudaGetLastError());
    cu(cudaMemcpyAsync(host, device, sizeof(Key64), cudaMemcpyDeviceToHost,
                       stream));
  }
  void set_coalesced(bool enabled) {
    if (enabled==coalesced) return;
    // Called only at a trial boundary after all previous jobs have joined.
    check(rgb && graph,"expected captured shared frame");
    cu(cudaGraphExecDestroy(graph));
    graph=nullptr;
    coalesced=enabled;
    capture();
  }
  void capture() {
    cu(cudaStreamBeginCapture(stream, cudaStreamCaptureModeThreadLocal));
    record();
    cudaGraph_t g{};
    cu(cudaStreamEndCapture(stream, &g));
    cu(cudaGraphInstantiate(&graph, g, nullptr, nullptr, 0));
    cu(cudaGraphDestroy(g));
  }
  int label() const { return *host ? int((~unsigned(*host)) % 80u) : -1; }
  double run(bool replay) {
    if (replay)
      cu(cudaGraphLaunch(graph, stream));
    else
      record();
    cu(cudaStreamSynchronize(stream));
    check(*host != ~Key64(0), "invalid YOLOX probabilities");
    unsigned bits = unsigned(*host >> 32);
    float score;
    memcpy(&score, &bits, sizeof(score));
    return score;
  }
  ~FastVision() {
    cudaStreamSynchronize(stream);
    if (graph) cudaGraphExecDestroy(graph);
    cudaFreeHost(host);
    cudaFree(device);

  }
};
