#pragma once
#include "pool.hpp"
#include <algorithm>
#include <any>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <functional>
#include <future>
#include <map>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>
#include <vector>

namespace edge {
using Clock = std::chrono::steady_clock;
using Time = Clock::time_point;
using Bytes = std::uint64_t;
using Id = std::uint64_t;
using Handler = std::function<std::any(const std::any&)>;
enum class Order { FIFO, Priority, EDF };
enum class Status { Completed, Cancelled, Expired, Rejected, Failed };
struct Spec {
  std::string name, lane;
  Bytes resident = 0, scratch = 0;
  int priority = 0;  // larger first
  bool foreground = false;
  unsigned gpu_slots = 0;
  Usage demand() const { return {1,gpu_slots,scratch}; }
};
struct Options {
  Time release = Clock::now();
  Time deadline = Time::max();  // soft: record late completions
  Time expires = Time::max();   // hard: discard stale result
};
struct Result {
  Id id = 0;
  Status status = Status::Rejected;
  std::string reason;
  Time submitted{}, started{}, ended{};
  bool missed = false;
  std::any value;
};
struct Ticket {
  Id id;
  std::future<Result> result;
};
struct Stats {
  Bytes resident = 0, reserved = 0, peak = 0;
  size_t outstanding = 0, running = 0, high_water = 0;
  uint64_t submitted = 0, completed = 0, rejected = 0, cancelled = 0,
           expired = 0, failed = 0, missed = 0;
};

// One worker per execution lane. A lane can serialize several models.
// Handlers must finish device access before returning (including on error).
class Runtime {
  struct Job {
    Spec spec;
    Options opt;
    Result result;
    std::promise<Result> promise;
    std::any input;
    bool running = false, cancel = false, blocked = false;
  };
  using Ptr = std::shared_ptr<Job>;
  struct Model {
    Spec spec;
    Handler call;
  };
  std::map<std::string, Model> models;
  std::map<Id, Ptr> jobs;
  std::vector<std::thread> workers;
  mutable std::mutex mu;
  std::condition_variable cv;
  Resources pool;
  bool pooled = false;
  Bytes budget;
  size_t capacity;
  Order order;
  Stats stats;
  bool started = false, closing = false;

  void finish(Ptr j, Status status, std::string reason = {},
              std::any output = {}, Time end = Clock::now()) {
    auto& r = j->result;
    r.ended = end;
    r.status = status;
    r.reason = std::move(reason);
    if (j->running) {
      --stats.running;
      if (pooled) pool.give(j->spec.lane,j->spec.demand(),j->spec.foreground);
    }
    --stats.outstanding;
    stats.reserved -= j->spec.scratch;
    switch (status) {
      case Status::Completed:
        r.missed = end > j->opt.deadline;
        stats.missed += r.missed;
        ++stats.completed;
        r.value = std::move(output);
        break;
      case Status::Cancelled:
        ++stats.cancelled;
        break;
      case Status::Expired:
        ++stats.expired;
        break;
      case Status::Failed:
        ++stats.failed;
        break;
      default:
        break;
    }
    jobs.erase(r.id);
    j->promise.set_value(std::move(r));
    cv.notify_all();
  }
  bool earlier(const Job& a, const Job& b) const {
    if (order == Order::EDF && a.opt.deadline != b.opt.deadline)
      return a.opt.deadline < b.opt.deadline;
    if (order == Order::Priority && a.spec.priority != b.spec.priority)
      return a.spec.priority > b.spec.priority;
    return a.result.id < b.result.id;
  }
  void worker(std::string lane, unsigned index) {
    std::unique_lock<std::mutex> lk(mu);
    while (!closing) {
      auto now = Clock::now();
      Time wake = Time::max();
      Ptr best;
      for (auto& entry : jobs) {
        auto& j = entry.second;
        if (j->running || (pooled ? index >= pool.workers() : j->spec.lane != lane)) continue;
        if (pooled && pool.workers()>=3 && ((j->spec.lane=="motor") != (index==2))) continue;
        if (j->opt.release > now) {
          wake = std::min(wake, j->opt.release);
          continue;
        }
        if (pooled && !pool.ready(j->spec.lane,j->spec.demand(),j->spec.foreground)) {
          if (!j->blocked) { j->blocked = true; pool.wait_once(); }
          continue;
        }
        if (!best || earlier(*j, *best)) best = j;
      }
      if (!best) {
        if (wake == Time::max())
          cv.wait(lk);
        else
          cv.wait_until(lk, wake);
        continue;
      }
      auto& call = models.at(best->spec.name).call;
      auto begin = Clock::now();
      if (best->opt.expires <= begin) {
        finish(best, Status::Expired, "expired before dispatch");
        continue;
      }
      if (pooled) pool.take(best->spec.lane,best->spec.demand(),best->spec.foreground);
      best->running = true;
      ++stats.running;
      best->result.started = begin;
      lk.unlock();
      std::any value;
      std::string error;
      bool failed = false;
      try {
        value = call(best->input);
      } catch (const std::exception& e) {
        failed = true;
        error = e.what();
      } catch (...) {
        failed = true;
        error = "unknown backend exception";
      }
      auto end = Clock::now();
      lk.lock();
      if (best->cancel)
        finish(best, Status::Cancelled, "cancelled after execution", {}, end);
      else if (failed)
        finish(best, Status::Failed, std::move(error), {}, end);
      else if (end >= best->opt.expires)
        finish(best, Status::Expired, "expired in flight", {}, end);
      else
        finish(best, Status::Completed, {}, std::move(value), end);
    }
  }
  void expire_queued() {
    std::unique_lock<std::mutex> lk(mu);
    while (!closing) {
      Time wake = Time::max(), now = Clock::now();
      for (auto it = jobs.begin(); it != jobs.end();) {
        Ptr j = (it++)->second;
        if (j->running) continue;
        if (j->opt.expires <= now)
          finish(j, Status::Expired, "expired in queue");
        else
          wake = std::min(wake, j->opt.expires);
      }
      if (wake == Time::max())
        cv.wait(lk);
      else
        cv.wait_until(lk, wake);
    }
  }

 public:
  void set_order(Order o){std::lock_guard<std::mutex> lock(mu); order=o;}
  Runtime(Bytes bytes, size_t limit, Order policy = Order::FIFO)
      : budget(bytes), capacity(limit), order(policy) {
    if (!capacity) throw std::invalid_argument("zero capacity");
  }
  Runtime(const Runtime&) = delete;
  ~Runtime() { stop(); }
  // Lifecycle calls are owner-thread operations. Finish registration before
  // start.
  void register_model(Spec spec, Handler fn) {
    if (started || closing) throw std::logic_error("registration closed");
    if (spec.name.empty() || spec.lane.empty() || !fn ||
        models.count(spec.name))
      throw std::invalid_argument("invalid or duplicate registration");
    if (spec.resident > budget - stats.resident ||
        spec.scratch > budget - stats.resident - spec.resident)
      throw std::length_error("model exceeds budget");
    auto name = spec.name;
    auto bytes = spec.resident;
    models.emplace(name, Model{std::move(spec), std::move(fn)});
    stats.resident += bytes;
    stats.peak = stats.resident;
  }
  void start() {
    if (started || closing || models.empty())
      throw std::logic_error("cannot start");
    std::map<std::string, bool> lanes;
    for (auto& m : models) {
      if (m.second.spec.scratch > budget - stats.resident)
        throw std::length_error("insufficient headroom for " + m.first);
      lanes[m.second.spec.lane] = true;
    }
    started = true;
    unsigned index = 0;
    for (auto& l : lanes) workers.emplace_back(&Runtime::worker, this, l.first,index++);
    while (index < pool.workers()) workers.emplace_back(&Runtime::worker, this, "", index++);
    workers.emplace_back(&Runtime::expire_queued, this);
  }
  // Switch only at trial boundaries. All siblings must have drained.
  void configure_pool(bool enable, Capacity c = {}) {
    std::lock_guard<std::mutex> lk(mu);
    if (!started || closing || stats.outstanding || c.cpu >= workers.size())
      throw std::logic_error("pool needs idle running runtime and available workers");
    pool = Resources(c);
    pooled = enable;
    cv.notify_all();
  }
  PoolStats pool_stats() const {
    std::lock_guard<std::mutex> lk(mu);
    return pool.snapshot();
  }
  Ticket submit_async(const std::string& name, std::any input = {},
                      Options opts = {}) {
    std::lock_guard<std::mutex> lk(mu);
    auto j = std::make_shared<Job>();
    auto& r = j->result;
    r.id = ++stats.submitted;
    r.submitted = Clock::now();
    Ticket ticket{r.id, j->promise.get_future()};
    auto it = models.find(name);
    if (!started || closing)
      r.reason = "not running";
    else if (it == models.end())
      r.reason = "unknown model";
    else if (pooled && !pool.accepts(it->second.spec.demand(),it->second.spec.foreground))
      r.reason = "pool request exceeds capacity";
    else if (stats.outstanding >= capacity)
      r.reason = "queue full";
    else if (it->second.spec.scratch > budget - stats.resident - stats.reserved)
      r.reason = "budget exceeded";
    if (!r.reason.empty()) {
      ++stats.rejected;
      r.ended = r.submitted;
      j->promise.set_value(std::move(r));
      return ticket;
    }
    j->spec = it->second.spec;
    j->opt = opts;
    j->input = std::move(input);
    jobs.emplace(r.id, j);
    ++stats.outstanding;
    stats.reserved += j->spec.scratch;
    stats.high_water = std::max(stats.high_water, stats.outstanding);
    stats.peak = std::max(stats.peak, stats.resident + stats.reserved);
    cv.notify_all();
    return ticket;
  }
  bool cancel(Id id) {
    std::lock_guard<std::mutex> lk(mu);
    auto it = jobs.find(id);
    if (it == jobs.end() || it->second->cancel) return false;
    Ptr j = it->second;
    if (j->running)
      j->cancel = true;
    else
      finish(j, Status::Cancelled, "cancelled before dispatch");
    return true;
  }
  // Only from a background handler on a dedicated lane. Bounded wait prevents
  // starvation.
  bool yield_to_foreground(std::chrono::microseconds lead,
                           std::chrono::milliseconds max_wait) {
    std::unique_lock<std::mutex> lk(mu);
    auto until = Clock::now() + max_wait;
    bool waited = false;
    while (!closing) {
      auto t = Clock::now();
      bool busy = false;
      for (const auto& kv : jobs) {
        if (kv.second->spec.foreground && kv.second->opt.release <= t + lead) {
          busy = true;
          break;
        }
      }
      if (!busy || t >= until) break;
      waited = true;
      cv.wait_until(lk, until);
    }
    return waited;
  }
  Stats snapshot() const {
    std::lock_guard<std::mutex> lk(mu);
    return stats;
  }
  void stop() {
    {
      std::lock_guard<std::mutex> lk(mu);
      if (closing) return;
      closing = true;
      for (auto it = jobs.begin(); it != jobs.end();) {
        auto j = (it++)->second;
        if (!j->running) finish(j, Status::Cancelled, "shutdown");
      }
      cv.notify_all();
    }
    for (auto& w : workers)
      if (w.joinable()) w.join();
    std::map<std::string, Model> owned;
    {
      std::lock_guard<std::mutex> lk(mu);
      models.swap(owned);
      stats.resident = 0;
    }
  }
};
}  // namespace edge
