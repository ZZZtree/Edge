#include <iostream>
#include <stdexcept>
#include <thread>

#include "arena.hpp"
#include "controller.hpp"
using namespace std;
#define TEST(x) \
  if (!(x)) throw runtime_error(#x)
int main() {
  alignas(256) uint8_t data[4096];
  Arena a(data, sizeof(data));
  {
    auto x = a.take(511), y = a.take(777), z = a.take(256);
    TEST(x && y && z && uintptr_t(y->data) % 256 == 0);
    TEST(!a.take(8192));
    auto hold = y;
    y.reset();
    TEST(a.snapshot().used == 1544);
    auto ptr = hold->data;
    hold.reset();
    auto small = a.take(768);
    TEST(small->data == ptr);
  }
  TEST(a.snapshot().used == 0 && a.snapshot().largest_free == 4096);
  PrefixStore cache(a);
  cache.put({1}, cache.allocate(2048));
  cache.put({2}, cache.allocate(2048));
  auto pin = cache.lookup({1});
  TEST(pin);
  cache.put({3}, cache.allocate(2048));
  TEST(!cache.lookup({2}) && cache.lookup({3}) && cache.evictions == 1);
  TEST(!cache.allocate(4097));
  auto pin2 = cache.lookup({3});
  TEST(!cache.allocate(1024));
  cache.clear();
  TEST(a.snapshot().used == 4096);
  pin.reset();
  pin2.reset();
  vector<thread> threads;
  for (int i = 0; i < 8; i++)
    threads.emplace_back([&] {
      for (int k = 0; k < 500; k++) {
        auto v = a.take(256);
        TEST(v);
        v->data[0] = 7;
      }
    });
  for (auto& t : threads) t.join();
  auto s = a.snapshot();
  TEST(!s.used && s.allocations == s.releases && s.largest_free == 4096);
  Control c;
  TEST(c.choose({}) == 64);
  TEST(c.choose({0, 88, 0, 0}) == 32);
  TEST(c.choose({}) == 32);
  TEST(c.choose({}) == 64);
  c.observe(1, 25);
  TEST(c.choose({}) == 32);
  cout << "PASS alignment, best fit, coalescing, shared lifetime, LRU, pins, "
          "4000 concurrent leases, hysteresis\n";
}
