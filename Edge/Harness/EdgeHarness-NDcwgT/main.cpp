#include "harness.hpp"
int main(int argc, char** argv) {
  if (argc != 7) {
    cerr << "bench MODEL.gguf OUTPUT.csv MODE_LIST ROUNDS GAP_MS CHUNK\n";
    return 1;
  }
  cu(cudaSetDevice(0));
  Net policy("policy.plan"), vision("vision.plan");
  Speech asr("vosk-model-small-cn-0.22", "command.pcm");
  string command = asr.run();
  check(!command.empty(), "no ASR transcript");
  cerr << "Command: " << command << endl;
  vision.run();
  int label = vision.topClass();
  Language llm(argv[1], command, label);
  Harness h;
  int rounds = stoi(argv[4]), gap = stoi(argv[5]), chunk = stoi(argv[6]);
  check(chunk >= 1 && chunk <= 512 && rounds > 0 && gap > 100 &&
            1LL * rounds * gap < 100000000,
        "invalid config");
  ofstream out(argv[2]);
  check(bool(out), "output file");
  out << "trial,mode,task,id,release_ms,start_ms,end_ms,first_ms,checksum,"
         "output\n"
      << fixed << setprecision(6);
  for (int i = 0; i < 20; i++) {
    policy.run();
    vision.run();
  }
  h.zero = Clock::now();
  h.request(llm, 0, 0, 512);
  h.request(llm, 0, 0, chunk);
  for (auto& x : h.results) x.clear();
  h.zero = Clock::now();
  h.mode = "solo";
  for (int j = 0; j < 2; j++)
    for (int i = 0; i < 100; i++) {
      auto t = Clock::now();
      double s = (j == 0 ? policy : vision).run();
      double start = diff(t, h.zero);
      h.results[j].push_back(
          {i, start, start, diff(Clock::now(), h.zero), 0, s, {}});
    }
  for (int i = 0; i < 4; i++) {
    h.request(llm, i, int(diff(Clock::now(), h.zero)),
              i % 2 == 0 ? 512 : chunk);
    auto& r = h.results[2].back();
    cerr << "Solo " << i << " ttft=" << r.first << " total=" << r.end - r.start
         << " ms\n";
  }
  for (int i = 0; i < 3; i++) {
    auto t = Clock::now();
    auto text = asr.run();
    h.results[3].push_back({i, diff(t, h.zero), diff(t, h.zero),
                            diff(Clock::now(), h.zero), 0, double(text.size()),
                            text});
  }
  h.save(out, 0);
  int trial = 0;
  for (char code : string(argv[3])) {
    if (code == 's') continue;
    check(code == 'd' || code == 'c' || code == 'h', "mode code");
    string mode = code == 'd' ? "direct" : code == 'c' ? "chunk" : "harness";
    h.run(policy, vision, asr, llm, mode, rounds, gap, chunk);
    h.save(out, ++trial);
    cerr << "Trial " << trial << " " << mode << " done\n";
  }
}
