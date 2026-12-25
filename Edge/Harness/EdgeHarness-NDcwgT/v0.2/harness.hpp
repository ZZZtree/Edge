#pragma once
#include "common.hpp"
#include "language.hpp"
#include "speech.hpp"
#include "trt.hpp"
struct Record {
  int id;
  double release, start, end, first, checksum;
  string ids;
};
template <class Yield>
Record generate(Language& llm, int chunk, Yield guard) {
  auto begin = Clock::now();
  llama_memory_clear(llama_get_memory(llm.ctx), true);
  for (int i = 0; i < 512; i += chunk) {
    guard();
    llm.step(llm.prompt.data() + i, min(512 - i, chunk));
  }
  int token = llm.next();
  auto first = Clock::now();
  string seq = to_string(token);
  for (int k = 1; k < 16; k++) {
    guard();
    llm.step(&token, 1);
    token = llm.next();
    seq += ":" + to_string(token);
  }
  return {0,
          0,
          diff(begin, Time{}),
          diff(Clock::now(), Time{}),
          diff(first, begin),
          double(token),
          seq};
}
struct Harness {
  Time zero;
  int period[2]{20, 33};
  vector<Record> results[4];
  int duration;
  string mode;
  void foreground(int lane, Net& net) {
    for (int i = 0, ms = 0; ms < duration; i++, ms += period[lane]) {
      this_thread::sleep_until(zero + Ms(ms));

      auto t = Clock::now();
      double s = net.run();
      auto end = Clock::now();

      results[lane].push_back(
          {i, double(ms), diff(t, zero), diff(end, zero), 0, s, {}});
    }
  }
  void request(Language& llm, int id, int release, int chunk) {
    auto r = generate(llm, chunk, [] {});
    r.id = id;
    r.release = release;
    r.start += diff(Time{}, zero);
    r.end += diff(Time{}, zero);
    results[2].push_back(std::move(r));
  }
  void run(Net& p, Net& v, Speech& asr, Language& llm, string m, int rounds,
           int gap, int chunk) {
    mode = m;
    duration = rounds * gap;

    for (auto& x : results) x.clear();
    zero = Clock::now() + Ms(100);
    thread voice([&] {
      for (int i = 0; i < rounds; i++) {
        int rel = i * gap + 60;
        this_thread::sleep_until(zero + Ms(rel));
        auto t = Clock::now();
        auto text = asr.run();
        auto end = Clock::now();
        results[3].push_back({i, double(rel), diff(t, zero), diff(end, zero), 0,
                              double(text.size()), text});
      }
    });
    thread a([&] { foreground(0, p); }), b([&] { foreground(1, v); });
    for (int i = 0; i < rounds; i++) {
      int rel = i * gap + 100;
      this_thread::sleep_until(zero + Ms(rel));
      request(llm, i, rel, m == "direct" ? 512 : chunk);
    }
    a.join();
    b.join();
    voice.join();
  }
  void save(ofstream& f, int trial) {
    const char* names[] = {"policy", "vision", "llm", "asr"};
    for (int i = 0; i < 4; i++)
      for (const auto& r : results[i]) {
        f << trial << ',' << mode << ',' << names[i] << ',' << r.id << ','
          << r.release << ',' << r.start << ',' << r.end << ',' << r.first
          << ',' << r.checksum << ',' << std::quoted(r.ids) << '\n';
      }
    f.flush();
  }
};
