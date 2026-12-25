#include <algorithm>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <vector>

#include "arena.hpp"
using namespace std;
using Timer = chrono::steady_clock;

static volatile uint8_t sink;
static void touch(uint8_t* p, size_t n) {
  for (size_t i = 0; i < n; i += 4096) {
    p[i] = static_cast<uint8_t>(i / 4096);
    sink = p[i];
  }
}
int main() {
  constexpr size_t N = 2000, capacity = 4 * 1024 * 1024;
  vector<uint8_t> storage(capacity);
  Arena arena(storage.data(), storage.size());
  vector<double> samples[2];
  auto run = [&](int kind, size_t n) {
    auto start = Timer::now();
    if (kind == 0) {
      auto p = new uint8_t[n];
      touch(p, n);
      delete[] p;
    } else {
      auto lease = arena.take(n);
      if (!lease) throw runtime_error("pool");
      touch(lease->data, n);
    }
    return chrono::duration<double, micro>(Timer::now() - start).count();
  };
  for (size_t i = 0; i < N + 100; i++) {
    size_t n = (i % 3 == 0 ? 2856000 : i % 3 == 1 ? 65536 : 524288);
    for (int j = 0; j < 2; j++) {
      int kind = (i + j) % 2;
      auto v = run(kind, n);
      if (i >= 100) samples[kind].push_back(v);
    }
  }
  cout << "strategy,n,p50_us,p99_us\n";
  for (int i = 0; i < 2; i++) {
    auto& v = samples[i];
    sort(v.begin(), v.end());
    cout << (i ? "arena" : "new_delete") << "," << v.size() << ","
         << v[v.size() / 2 - 1] << "," << v[v.size() * 99 / 100 - 1] << "\n";
  }
  auto st = arena.snapshot();
  return (st.used || st.allocations != st.releases ||
          st.largest_free != capacity)
             ? 1
             : 0;
}
