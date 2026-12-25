#pragma once
#include <NvInfer.h>
#include <cuda_runtime.h>
#include <llama.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <numeric>
#include <sstream>
#include <thread>
#include <utility>
#include <vector>
using namespace std;
using Clock = chrono::steady_clock;
using Time = Clock::time_point;
using Ms = chrono::milliseconds;
static double diff(Time t, Time zero) {
  return chrono::duration<double, milli>(t - zero).count();
}
static void check(bool ok, const char* msg) {
  if (!ok) {
    cerr << msg << endl;
    exit(2);
  }
}
static void cu(cudaError_t err) {
  check(err == cudaSuccess, cudaGetErrorString(err));
}
struct Logger : nvinfer1::ILogger {
  void log(Severity s, const char* m) noexcept override {
    if (s <= Severity::kWARNING) cerr << m << '\n';
  }
};
inline Logger logger;
using namespace nvinfer1;
