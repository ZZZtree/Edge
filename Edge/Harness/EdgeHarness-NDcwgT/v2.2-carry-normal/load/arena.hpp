#pragma once
#include <algorithm>
#include <cstdint>
#include <map>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <vector>

// A lease owns a contiguous, aligned region. The caller provides backing
// storage and must keep it alive until all device work and leases have ended.
class Arena {
 public:
  struct Stats {
    size_t used = 0, peak = 0, allocations = 0, releases = 0, largest_free = 0;
  };
  struct Block {
    uint8_t* data = nullptr;
    size_t bytes = 0;
  };
  using Lease = std::shared_ptr<Block>;

 private:
  std::map<size_t, size_t> free_;
  std::mutex mu_;
  Stats stats_;
  uint8_t* base_;
  size_t cap_;
  void release(size_t offset, size_t n) {
    std::lock_guard<std::mutex> g(mu_);
    stats_.used -= n;
    stats_.releases++;
    auto next = free_.lower_bound(offset);
    if (next != free_.end() && next->first == offset + n) {
      n += next->second;
      next = free_.erase(next);
    }
    if (next != free_.begin()) {
      auto prev = std::prev(next);
      if (prev->first + prev->second == offset) {
        prev->second += n;
        return;
      }
    }
    free_[offset] = n;
  }

 public:
  Arena(void* p, size_t cap) : base_(static_cast<uint8_t*>(p)), cap_(cap) {
    if (!p || !cap) throw std::invalid_argument("empty arena");
    free_[0] = cap;
  }
  size_t capacity() const { return cap_; }
  Lease take(size_t n, size_t align = 256) {
    if (!n || !align || (align & (align - 1)))
      throw std::invalid_argument("size/alignment");
    std::unique_lock<std::mutex> g(mu_);
    auto best = free_.end();
    size_t padding = 0;
    for (auto it = free_.begin(); it != free_.end(); ++it) {
      auto pad =
          (-reinterpret_cast<uintptr_t>(base_ + it->first)) & (align - 1);
      if (pad <= it->second && n <= it->second - pad &&
          (best == free_.end() || it->second < best->second)) {
        best = it;
        padding = pad;
      }
    }
    if (best == free_.end()) return {};
    size_t begin = best->first, off = begin + padding,
           end = begin + best->second;
    auto block = new Block{base_ + off, n};
    free_.erase(best);
    if (padding) free_[begin] = padding;
    if (off + n < end) free_[off + n] = end - off - n;
    stats_.used += n;
    stats_.peak = std::max(stats_.peak, stats_.used);
    stats_.allocations++;
    g.unlock();
    return Lease(block, [this, off, n](Block* b) {
      delete b;
      release(off, n);
    });
  }
  Stats snapshot() {
    std::lock_guard<std::mutex> g(mu_);
    auto s = stats_;
    for (const auto& p : free_)
      s.largest_free = std::max(s.largest_free, p.second);
    return s;
  }
};

// Exact token keys scoped to a single immutable model/context. CPU snapshots
// include all sequence memory, including recurrent state on hybrid models.
class PrefixStore {
 public:
  using Key = std::vector<int32_t>;
  struct Entry {
    Key key;
    Arena::Lease data;
    uint64_t touched;
  };

 private:
  Arena& arena_;
  std::vector<Entry> entries_;
  uint64_t tick_ = 0;

 public:
  size_t hits = 0, misses = 0, evictions = 0;
  explicit PrefixStore(Arena& a) : arena_(a) {}
  void clear() { entries_.clear(); }
  Arena::Lease lookup(const Key& key) {
    for (auto& e : entries_)
      if (e.key == key) {
        e.touched = ++tick_;
        hits++;
        return e.data;
      }
    misses++;
    return {};
  }
  Arena::Lease allocate(size_t n) {
    if (!n || n > arena_.capacity()) return {};
    for (;;) {
      if (auto p = arena_.take(n)) return p;
      auto oldest = entries_.end();
      for (auto it = entries_.begin(); it != entries_.end(); ++it)
        if (it->data.use_count() == 1 &&
            (oldest == entries_.end() || it->touched < oldest->touched))
          oldest = it;
      if (oldest == entries_.end()) return {};
      entries_.erase(oldest);
      evictions++;
    }
  }
  void put(Key k, Arena::Lease b) {
    if (!b) return;
    for (auto& e : entries_)
      if (e.key == k) {
        e.data = std::move(b);
        e.touched = ++tick_;
        return;
      }
    entries_.push_back({std::move(k), std::move(b), ++tick_});
  }
};
