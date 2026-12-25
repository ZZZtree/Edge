#pragma once
#include "harness.hpp"
#include "runtime.hpp"

// Adapters bind the fixed replay inputs. The runtime itself accepts std::any
// payloads. All worker calls are synchronous up to the device completion fence.
struct Replay {
  struct Output {
    double checksum = 0;
    string text;
    double first_ms = 0;
  };
  struct Event {
    int lane, id, release;
  };
  struct Call {
    Event event;
    edge::Ticket ticket;
  };
  struct Decode {
    int chunk;
    bool protect;
  };
  static constexpr uint64_t MiB = 1024 * 1024;
  const array<string, 4> keys{"policy", "vision", "llm", "asr"};
  edge::Runtime rt;
  uint64_t stalls = 0;
  double waits = 0;
  ofstream stats;
  Replay(Net& policy, Net& vision, Speech& speech, Language& llm,
         const string& filename, uint64_t budget_mib, size_t cap)
      : rt(budget_mib * MiB, cap, edge::Order::EDF), stats(filename) {
    check(bool(stats), "runtime.csv");
    stats << "trial,mode,submitted,completed,rejected,expired,cancelled,failed,"
             "misses,peak_accounted_bytes,high_water,final_reserved_bytes,"
             "stalls,wait_ms\n";
    // Reservations are estimates, not allocator hooks.
    rt.register_model(
        {"policy", "motor", 16 * MiB, MiB, 3, true},
        [&policy](const any&) { return Output{policy.run(), {}, 0}; });
    rt.register_model(
        {"vision", "camera", 192 * MiB, 4 * MiB, 2, true},
        [&vision](const any&) { return Output{vision.run(), {}, 0}; });
    rt.register_model({"asr", "audio", 256 * MiB, 32 * MiB},
                      [&speech](const any&) {
                        auto s = speech.run();
                        return Output{double(s.size()), s, 0};
                      });
    rt.register_model(
        {"llm", "language", 7168 * MiB, 128 * MiB},
        [this, &llm](const any& payload) {
          auto d = any_cast<Decode>(payload);
          auto pause = [&] {
            if (!d.protect) return;
            auto t = Clock::now();
            if (rt.yield_to_foreground(chrono::microseconds(500), Ms(8))) {
              ++stalls;
              waits += diff(Clock::now(), t);
            }
          };
          auto r = generate(llm, d.chunk, pause);
          return Output{r.checksum, r.ids, r.first};
        });
    rt.start();
  }
  ~Replay() { rt.stop(); }
  void run(Harness& trace, int trial, string mode, int rounds, int gap,
           int chunk) {
    trace.mode = mode;
    for (auto& lane : trace.results) lane.clear();
    stalls = 0;
    waits = 0;
    vector<Event> plan;
    int duration = rounds * gap;
    for (int k = 0; k < 2; k++)
      for (int id = 0, t = 0; t < duration; id++, t += trace.period[k])
        plan.push_back({k, id, t});
    for (int id = 0; id < rounds; id++) {
      plan.push_back({2, id, id * gap + 100});
      plan.push_back({3, id, id * gap + 60});
    }
    stable_sort(plan.begin(), plan.end(), [](const auto& x, const auto& y) {
      return x.release < y.release;
    });
    vector<Call> submitted;
    submitted.reserve(plan.size());
    auto before = rt.snapshot();
    auto zero = trace.zero = Clock::now() + Ms(100);
    for (auto e : plan) {
      edge::Options opt;
      opt.release = zero + Ms(e.release);
      if (e.lane < 2) opt.deadline = opt.release + Ms(trace.period[e.lane]);
      // Keep only a short look-ahead in the queue. Workers honor release times.
      this_thread::sleep_until(opt.release - Ms(4));
      any payload;
      if (e.lane == 2) payload = Decode{chunk, mode == "harness"};
      submitted.push_back(
          {e, rt.submit_async(keys[e.lane], std::move(payload), opt)});
    }
    bool ok = true;
    for (auto& c : submitted) {
      auto r = c.ticket.result.get();
      auto e = c.event;
      if (r.status != edge::Status::Completed) {
        ok = false;
        cerr << keys[e.lane] << " request " << r.id << " " << r.reason << endl;
        continue;
      }
      auto out = any_cast<Output>(std::move(r.value));
      trace.results[e.lane].push_back(
          {e.id, double(e.release), diff(r.started, zero), diff(r.ended, zero),
           out.first_ms, out.checksum, std::move(out.text)});
    }
    auto a = rt.snapshot();
    stats << trial << ',' << mode << ',' << a.submitted - before.submitted
          << ',' << a.completed - before.completed << ','
          << a.rejected - before.rejected << ',' << a.expired - before.expired
          << ',' << a.cancelled - before.cancelled << ','
          << a.failed - before.failed << ',' << a.missed - before.missed << ','
          << a.peak << ',' << a.high_water << ',' << a.reserved << ',' << stalls
          << ',' << waits << endl;
    if (!ok || a.outstanding || a.reserved ||
        a.completed - before.completed != plan.size())
      throw runtime_error(
          "Incomplete trial: see runtime.csv; excluding partial trace");
  }
};
