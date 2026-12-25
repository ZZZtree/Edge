#pragma once
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <string>
#include <thread>
struct Sample {
  double t = 0, emc = -1, watts = -1, temp = -1;
};
inline double mono() {
  return std::chrono::duration<double>(
             std::chrono::steady_clock::now().time_since_epoch())
      .count();
}
inline Sample sensor(const std::string& path) {
  Sample s;
  if (path.empty() ||
      !(std::ifstream(path) >> s.t >> s.emc >> s.watts >> s.temp) ||
      std::abs(mono() - s.t) > 1.0)
    return {};
  return s;
}
struct Control {
  std::atomic<double> policy_ms{0}, vision_ms{0};
  bool tight = false;
  unsigned clean = 0;
  void observe(int lane, double response) {
    auto& a = lane ? vision_ms : policy_ms;
    a.store(std::max(response, 0.70 * a.load()));
  }
  int choose(const Sample& s) {
    // Hysteresis: give up large blocks quickly and require two quiet samples.
    if (policy_ms.load() >= 6 || vision_ms.load() >= 18 || s.emc >= 25 ||
        s.watts >= 24) {
      tight = true;
      clean = 0;
    } else if (++clean >= 2)
      tight = false;
    return tight ? 32 : 64;
  }
};
