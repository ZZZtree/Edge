#pragma once
#include <functional>

#include "arena.hpp"
#include "common.hpp"
struct Pinned {
  void* ptr = nullptr;
  Pinned(size_t n, unsigned flags=cudaHostAllocDefault) { cu(cudaHostAlloc(&ptr, n, flags)); }
  ~Pinned() { cudaFreeHost(ptr); }
};
struct Net {
  vector<Arena::Lease> buffers;
  Arena::Lease lease;
  cudaGraphExec_t graph{};

  unique_ptr<IRuntime> rt;
  unique_ptr<ICudaEngine> engine;
  unique_ptr<IExecutionContext> ctx;
  cudaStream_t stream{};
  float *input{}, *output{}, *host{};
  size_t size{}, inputCount{};
  std::function<double(bool)> custom;
  Net(const Net&) = delete;
  Net(const char* path, Arena& pool,Arena& device_pool) {
    ifstream file(path, ios::binary);
    check(bool(file), path);
    vector<char> buf((istreambuf_iterator<char>(file)), {});
    rt.reset(createInferRuntime(logger));
    engine.reset(rt->deserializeCudaEngine(buf.data(), buf.size()));
    check(engine && engine->getNbIOTensors() == 2, "Expected two I/O tensors");
    ctx.reset(engine->createExecutionContext());
    check(bool(ctx), "execution context");
    cu(cudaStreamCreateWithFlags(&stream, cudaStreamNonBlocking));
    for (int i = 0; i < 2; i++) {
      auto name = engine->getIOTensorName(i);
      auto d = engine->getTensorShape(name);
      int64_t n = 1;
      for (int k = 0; k < d.nbDims; k++) {
        check(d.d[k] > 0, "static shape required");
        n *= d.d[k];
      }
      check(engine->getTensorDataType(name) == DataType::kFLOAT,
            "FP32 IO required");
      bool in = engine->getTensorIOMode(name) == TensorIOMode::kINPUT;
      float*& p = in ? input : output;
      auto slab=device_pool.take(n*sizeof(float));
      check(bool(slab),"device budget");p=reinterpret_cast<float*>(slab->data);
      buffers.push_back(slab);
      check(ctx->setTensorAddress(name, p), "address");
      cerr << path << " " << name << " elements=" << n << "\n";
      if (in) {
        inputCount = n;
        vector<float> x(n);
        if (n == 3 * 640 * 640) {
          ifstream image("frame.bin", ios::binary);
          check(bool(image.read(reinterpret_cast<char*>(x.data()),
                                n * sizeof(float))),
                "frame.bin");
        } else {
          check(n == 480, "unexpected G1 observation shape");
          if (auto path = getenv("OBSERVATION")) {
            ifstream obs(path, ios::binary);
            check(bool(obs.read(reinterpret_cast<char*>(x.data()),
                                n * sizeof(float))) &&
                      obs.peek() == EOF &&
                      all_of(x.begin(), x.end(),
                             [](float v) { return isfinite(v); }),
                  "need 480 finite FP32 values in OBSERVATION");
          } else {
            for (int64_t k = 0; k < n; k++) x[k] = float(sin(.07 * k) * .1);
          }
        }
        cu(cudaMemcpy(p, x.data(), n * sizeof(float), cudaMemcpyHostToDevice));
      } else {
        size = n;
        lease = pool.take(n * sizeof(float));
        check(bool(lease), "pinned arena exhausted");
        host = reinterpret_cast<float*>(lease->data);
      }
    }
  }
  void record() {
    check(ctx->enqueueV3(stream), "enqueueV3");
    cu(cudaMemcpyAsync(host, output, size * sizeof(float),
                       cudaMemcpyDeviceToHost, stream));
  }
  void capture() {
    run(false);
    vector<float> reference(host, host + size);
    cu(cudaStreamBeginCapture(stream, cudaStreamCaptureModeThreadLocal));
    record();
    cudaGraph_t g{};
    cu(cudaStreamEndCapture(stream, &g));
    cu(cudaGraphInstantiate(&graph, g, nullptr, nullptr, 0));
    cu(cudaGraphDestroy(g));
    run(true);
    for (size_t i = 0; i < size; i++)
      check(isfinite(host[i]) && abs(host[i] - reference[i]) < 1e-5f,
            "graph output mismatch");
    cerr << "Graph verified floats=" << size << endl;
  }
  double run(bool replay = false) {
    if (custom) return custom(replay);
    if (replay && graph)
      cu(cudaGraphLaunch(graph, stream));
    else
      record();
    cu(cudaStreamSynchronize(stream));
    double s = 0;
    for (size_t i = 0; i < size; i += 1 + size / 256) s += host[i];
    check(isfinite(s), "nonfinite TRT result");
    return s;
  }
  int topClass() {
    check(size == 8400 * 85, "YOLOX-S output");
    float best = 0;
    int label = -1;
    for (size_t i = 0; i < size; i += 85) {
      float* scores = host + i + 5;
      int cls = max_element(scores, scores + 80) - scores;
      float score = host[i + 4] * scores[cls];
      if (score > best) {
        best = score;
        label = cls;
      }
    }
    cerr << "YOLOX top COCO class=" << label << " score=" << best << endl;
    return label;
  }
  ~Net() {
    cudaStreamSynchronize(stream);
    if (graph) cudaGraphExecDestroy(graph);
    ctx.reset();
    
    

    cudaStreamDestroy(stream);
  }
};
