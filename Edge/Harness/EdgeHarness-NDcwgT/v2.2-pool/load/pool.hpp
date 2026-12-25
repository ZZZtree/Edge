#pragma once
#include <cstdint>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <algorithm>
namespace edge {
// Scheduler owns one of these ledgers. All methods run under Runtime::mu.
// GPU counts represent outstanding backend invocations, never an SM quota.
// Scratch is a declared high-water estimate, not a second physical allocation.
struct Capacity {
  unsigned cpu = 3, gpu = 2;
  uint64_t scratch = 192ull << 20;
  unsigned reserve_cpu = 1, reserve_gpu = 1;
  uint64_t reserve_bytes = 8ull << 20;
};
struct Usage {
  unsigned cpu = 0, gpu = 0;
  uint64_t bytes = 0;
};
struct PoolStats {
  Usage live, peak;
  uint64_t granted = 0, returned = 0, contended = 0;
};
class Resources {
  Capacity cap;
  PoolStats stats;
  Usage bg;
  std::unordered_map<std::string, bool> lanes;
  static bool room(Usage a, Usage b, unsigned cpu, unsigned gpu, uint64_t bytes) {
    return b.cpu <= cpu - a.cpu && b.gpu <= gpu - a.gpu && b.bytes <= bytes - a.bytes;
  }
  static void add(Usage& a, Usage b) {
    a.cpu += b.cpu; a.gpu += b.gpu; a.bytes += b.bytes;
  }
  static void sub(Usage& a, Usage b) {
    a.cpu -= b.cpu; a.gpu -= b.gpu; a.bytes -= b.bytes;
  }
  bool fits(Usage all, Usage background, Usage d, bool fg) const {
    return room(all,d,cap.cpu,cap.gpu,cap.scratch) &&
        (fg || room(background,d,cap.cpu-cap.reserve_cpu,cap.gpu-cap.reserve_gpu,
                    cap.scratch-cap.reserve_bytes));
  }
 public:
  explicit Resources(Capacity c = {}) : cap(c) {
    if (!c.cpu || c.cpu < c.reserve_cpu || c.gpu < c.reserve_gpu ||
        c.scratch < c.reserve_bytes) throw std::invalid_argument("invalid reservations");
  }
  bool accepts(Usage d,bool fg) const { return d.cpu && fits({},{},d,fg); }
  bool ready(const std::string& lane, Usage d, bool fg) const {
    auto it=lanes.find(lane);
    return (it==lanes.end() || !it->second) && fits(stats.live,bg,d,fg);
  }
  void wait_once() { ++stats.contended; }
  void take(const std::string& lane, Usage d, bool fg) {
    if (!ready(lane,d,fg)) throw std::logic_error("unavailable lease");
    lanes[lane]=true;
    auto& a=stats.live;
    add(a,d);
    if (!fg) add(bg,d);
    auto& p=stats.peak;
    p.cpu=std::max(a.cpu,p.cpu);
    p.gpu=std::max(a.gpu,p.gpu);
    p.bytes=std::max(a.bytes,p.bytes);
    ++stats.granted;
  }
  void give(const std::string& lane, Usage d, bool fg) {
    if (!lanes.at(lane)) throw std::logic_error("duplicate release");
    lanes.at(lane)=false;
    sub(stats.live,d);
    if (!fg) sub(bg,d);
    ++stats.returned;
  }
  PoolStats snapshot() const { return stats; }
  unsigned workers() const { return cap.cpu; }
};
} // namespace edge
