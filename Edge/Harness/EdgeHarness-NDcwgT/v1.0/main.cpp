#include <filesystem>

#include "pipeline.hpp"
namespace fs = std::filesystem;
struct Event {
  int lane, id, ms;
};
struct Pending {
  Event e;
  edge::Ticket t;
};
const string names[] = {"g1", "yolox", "vosk", "qwen"};
void trial(Pipeline& p, ofstream& file, ofstream& ledger, int trial_id,
           char code, int rounds, int gap) {
  p.reset();
  vector<Event> plan;
  int period[] = {20, 33, gap, gap};
  for (int lane = 0; lane < 4; lane++) {
    int offset = lane == 2 ? 60 : lane == 3 ? 100 : 0;
    for (int i = 0; offset + i * period[lane] < rounds * gap; i++)
      plan.push_back({lane, i, offset + i * period[lane]});
  }
  stable_sort(plan.begin(), plan.end(),
              [](auto x, auto y) { return x.ms < y.ms; });
  vector<Pending> pending;
  pending.reserve(plan.size());
  auto before = p.rt.snapshot();
  auto zero = Clock::now() + Ms(50);
  double stamp = chrono::duration<double>(zero.time_since_epoch()).count();
  const bool direct = code == 'b' || code == 'c';
  vector<edge::Result> rows(plan.size());
  vector<future<void>> lanes;
  if (direct) {
    // Independent threads, no Runtime dispatch or admission in this baseline.
    for (int lane = 0; lane < 4; ++lane)
      lanes.push_back(async(launch::async, [&, lane] {
        for (size_t i = 0; i < plan.size(); ++i) {
          auto e = plan[i];
          if (e.lane != lane) continue;
          auto& r = rows[i];
          this_thread::sleep_until(zero + Ms(e.ms));
          r.started = Clock::now();
          Answer a;
          if (lane < 2) a.check_sum = (lane ? p.vision : p.policy).run();
          if (lane == 2) a.text = p.speech.run();
          if (lane == 3) a = p.generate({{code}, e.id});
          r.ended = Clock::now();
          r.missed = lane < 2 && r.ended > zero + Ms(e.ms + period[lane]);
          r.value = move(a);
          r.status = edge::Status::Completed;
        }
      }));
    for (auto& lane : lanes) lane.get();
  } else
    for (auto e : plan) {
      edge::Options opt;
      opt.release = zero + Ms(e.ms);
      if (e.lane < 2) opt.deadline = opt.release + Ms(period[e.lane]);
      this_thread::sleep_until(opt.release - Ms(4));
      pending.push_back(
          {e, p.rt.submit_async(names[e.lane], Request{{code}, e.id}, opt)});
    }
  int errors = 0;
  double last = rounds * gap;
  int late = 0;
  for (size_t i = 0; i < plan.size(); ++i) {
    auto e = plan[i];
    auto r = direct ? move(rows[i]) : pending[i].t.result.get();
    late += r.missed;
    if (r.status != edge::Status::Completed) {
      ++errors;
      cerr << r.reason << '\n';
      continue;
    }
    auto a = any_cast<Answer>(r.value);
    auto end = diff(r.ended, zero);
    last = max(last, end);
    file << trial_id << ',' << code << ',' << names[e.lane] << ',' << e.id
         << ',' << e.ms << ',' << diff(r.started, zero) << ',' << end << ','
         << r.missed << ',' << a.ttft << ',' << a.check_sum << ','
         << quoted(a.text) << ',' << a.small << ',' << a.large << ',' << a.saved
         << ',' << a.snapshot_bytes << ',' << a.cache_ms << ',' << a.skips
         << ',' << a.wait << ',' << a.throttles << ',' << a.emc_reads << '\n';
  }
  this_thread::sleep_until(zero + Ms(rounds * gap));
  auto after = p.rt.snapshot();
  ledger << trial_id << ',' << code << ',' << stamp << ',' << last << ','
         << (direct ? plan.size() : after.submitted - before.submitted) << ','
         << (direct ? plan.size() : after.completed - before.completed) << ','
         << (direct ? late : after.missed - before.missed) << ','
         << after.reserved << ',' << (direct ? 0 : after.high_water) << ','
         << p.io.snapshot().used << ',' << p.snapshots.snapshot().used << ','
         << p.cache.evictions << endl;
  file.flush();
  check(errors == 0 && after.reserved == 0 && after.outstanding == 0,
        "Incomplete trial");
  cerr << "Trial " << trial_id << " mode " << code << " complete" << endl;
}
int main(int argc, char** argv) {
  try {
    check(argc == 8,
          "edge_bench GGUF OUT MODES ROUNDS GAP_MS CACHE_MIB BUDGET_MIB");
    string modes = argv[3];
    int rounds = stoi(argv[4]), gap = stoi(argv[5]), cache = stoi(argv[6]),
        budget = stoi(argv[7]);
    check(rounds > 0 && rounds <= 100 && gap >= 500 && gap <= 60000 &&
              cache >= 1 && cache <= 1024 && budget >= 7808 + cache &&
              budget <= 65536,
          "invalid load or budget");
    check(
        !modes.empty() && modes.find_first_not_of("bcdfaglkxt") == string::npos,
        "invalid mode");
    fs::path out = argv[2];
    cu(cudaSetDevice(0));
    Pipeline p(argv[1], (out / "sensor").string(), cache, budget,
               modes.find_first_of("gxt") != string::npos);
    if (modes.find_first_of("lx") != string::npos)
      check(p.lm->skip, "private backend required for l and x");
    auto warm = p.generate({{'f'}, 0});
    auto cold = p.generate({{'k'}, 0});
    auto hit = p.generate({{'k'}, 0});
    cerr << "KV snapshot bytes=" << cold.snapshot_bytes
         << " restored=" << hit.saved << " tokens" << endl;
    check(warm.text == cold.text && warm.text == hit.text,
          "prefix state output mismatch");
    if (p.lm->skip)
      check(p.generate({{'l'}, 0}).text == warm.text, "prefill patch mismatch");
    ofstream demo(out / "demo.txt");
    vector<int> ids;
    stringstream tokens(warm.text);
    string word;
    while (getline(tokens, word, ':')) ids.push_back(stoi(word));
    demo << "ASR: " << p.spoken << "\nYOLOX COCO index: " << p.label
         << "\nQwen greedy first 16 tokens: " << p.lm->decode_text(ids) << "\n";
    demo.close();
    ofstream file(out / "requests.csv"), ledger(out / "ledger.csv");
    check(bool(file) && bool(ledger), "output");
    file << fixed << setprecision(6)
         << "trial,mode,task,id,release,start,end,miss,first,checksum,output,"
            "blocks32,blocks64,reused,cache_bytes,cache_ms,skips,wait_ms,"
            "throttles,emc_reads\n";
    ledger << fixed << setprecision(6)
           << "trial,mode,mono_start,duration_ms,submitted,completed,missed,"
              "reserved,high_water,pinned_bytes,cache_bytes,evictions\n";
    int i = 0;
    for (auto code : modes) trial(p, file, ledger, ++i, code, rounds, gap);
    p.reset();
    check(p.snapshots.snapshot().used == 0, "cache leak");
    ofstream report(out / "resources.txt");
    auto a = p.snapshots.snapshot();
    report << "snapshot_peak_bytes=" << a.peak
           << "\nsnapshot_allocations=" << a.allocations
           << "\nsnapshot_releases=" << a.releases
           << "\npinned_peak_bytes=" << p.io.snapshot().peak
           << "\npinned_leases=" << p.io.snapshot().allocations << "\n";
    return 0;
  } catch (const exception& e) {
    cerr << e.what() << endl;
    return 1;
  }
}
