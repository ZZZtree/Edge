#include <sys/file.h>
#include <unistd.h>

#include <filesystem>

#include "fast.hpp"
#include "pipeline.hpp"
namespace fs = std::filesystem;
constexpr int N = 640 * 640;
vector<int> encode(Language& lm, const string& text) {
  vector<int> ids(8192);
  int n = llama_tokenize(llama_model_get_vocab(lm.model), text.data(),
                         text.size(), ids.data(), ids.size(), false, false);
  check(n > 0, "tokens");
  ids.resize(n);
  return ids;
}
int main(int argc, char** argv) {
  check(argc == 3, "worker MODEL TMP");
  fs::path root = argv[2];
  Pipeline p(argv[1], "", 1, 8192, true);
  FastVision fast(p.vision);
  memset(fast.canvas, 120, 3 * N);
  fast.run(false);
  fast.capture();
  fast.run(true);
  vector<uint8_t> bgr(3 * N);
  vector<float> chw(3 * N);
  int fd = open((root / "pixels").c_str(), O_RDONLY);
  check(fd >= 0, "camera buffer");
  const auto base = p.lm->prompt;
  p.generate({{'f'}, 0});
  p.generate({{'b'}, 0});
  if (getenv("EDGE_VERIFY")) {
    for (char mode : string("rc")) {
      p.reset();
      p.lm->prompt = base;
      auto cold = p.generate({{mode},0});
      auto hot = p.generate({{mode},0});
      p.lm->prompt[499]=base[93];
      auto changed = p.generate({{mode},0});
      p.reset();
      auto fresh = p.generate({{mode},0});
      p.lm->prompt[13] = base[13] == base[7] ? base[17] : base[7];
      auto miss = p.generate({{mode},0});
      cout << "VERIFY " << mode << " cold=" << cold.ttft << " hot=" << hot.ttft
           << " hit=" << hot.saved << " miss=" << miss.saved
           << " repeat_equal=" << (cold.text==hot.text)
           << " tail_equal=" << (changed.text==fresh.text) << endl;
      check(!cold.saved && hot.saved == 416 && changed.saved == 416 &&
            !fresh.saved && !miss.saved && cold.text == hot.text &&
            changed.text == fresh.text,"prefix equivalence");
    }
    return 0;
  }
  cout << "READY" << endl;
  string line;
  while (getline(cin, line)) {
    if (line == "exit") break;
    check(line.size()==1 && string("buhgcr").find(line.front())!=string::npos, "mode");
    char mode = line.front();
    // b and u share the direct path. Only prompt block size differs.
    bool managed = mode != 'b' && mode != 'u';
    if (managed) p.vision.custom = [&](bool g) { return fast.run(g); };
    p.reset();
    atomic<int> lastLabel{-1};
    auto start = Clock::now() + Ms(120);
    auto ms = [&] { return diff(Clock::now(), start); };
    mutex output;
    auto record = [&](string lane, int plan, double end, int skip,
                      double aux = 0, int seq = -1) {
      lock_guard<mutex> l(output);
      cout << lane << " " << plan << " " << end << " " << skip << " " << aux
           << " " << seq << endl;
    };
    auto stopping = [&] {
      return fs::exists(root / "stop") || !fs::exists(root) || getppid() == 1;
    };
    auto schedule = [&](int delta, int first, auto job) {
      for (int at = first; at < 240000 && !stopping(); at += delta) {
        while (ms() < at && !stopping())
          this_thread::sleep_until(min(start + Ms(at), Clock::now() + Ms(25)));
        if (stopping()) break;
        int missed = max(0, int(ms() - at) / delta);
        at += missed * delta;
        job(at, missed);
      }
    };
    auto issue = [&](string name) {
      auto r = p.rt.submit_async(name, Request{{mode}, 0}).result.get();
      check(r.status == edge::Status::Completed, "lane failure");
      return any_cast<Answer>(r.value);
    };
    cout << "START " << mode << endl;
    thread vision([&] {
      schedule(33, 0, [&](int at, int skip) {
        auto dst = managed ? fast.canvas : bgr.data();
        int seq = 0;
        check(flock(fd, LOCK_SH) == 0, "frame lock");
        bool ok =
            pread(fd, dst, 3 * N, 0) == 3 * N && pread(fd, &seq, 4, 3 * N) == 4;
        flock(fd, LOCK_UN);
        check(ok, "short frame");
        int label = -1;
        if (managed) {
          issue("yolox");
          label = fast.label();
        } else {
          for (int i = 0; i < N; i++)
            for (int j = 0; j < 3; j++) chw[i + j * N] = bgr[3 * i + j];
          auto& n = p.vision;
          cu(cudaMemcpyAsync(n.input, chw.data(), 3 * N * sizeof(float),
                             cudaMemcpyHostToDevice, n.stream));
          cu(cudaStreamSynchronize(n.stream));
          n.run(false);
          float best = 0;
          for (size_t i = 0; i < n.size; i += 85) {
            auto v = n.host + i;
            if (v[4] < best) continue;
            auto z = max_element(v + 5, v + 85);
            if (*z * v[4] > best) {
              best = *z * v[4];
              label = int(z - v - 5);
            }
          }
        }
        lastLabel = label;
        record("V", at, ms(), skip, label, seq);
      });
    });
    thread speech([&] {
      schedule(4000, 180, [&](int at, int skip) {
        if (at >= 12000) return;  // three audio jobs per trial
        auto text = managed ? issue("vosk").text : p.speech.run();
        record("S", at, ms(), skip, text == p.spoken);
      });
    });
    thread llm([&] {
      schedule(5500, 360, [&](int at, int skip) {
        if (at >= 11000) return;  // two LLM jobs per trial
        string state;
        getline(ifstream(root / "state"), state);
        string t =
            "Act as robot supervisor. Current task and measured state: " +
            state + "; top detection class " + to_string(lastLabel.load()) +
            ". Describe progress and potential grasp or collision risks. "
            "Answer in Chinese.\nAssistant:";
        auto tail = encode(*p.lm, t);
        check(tail.size() < 512, "state size");
        p.lm->prompt = base;
        copy(tail.begin(), tail.end(), p.lm->prompt.end() - tail.size());
        const double before = ms();
        auto a = managed ? issue("qwen") : p.generate({{mode}, 0});
        record("Q", at, ms(), skip, before + a.ttft - at, a.saved);
        record("K", a.small, a.wait, a.prefill_yields, a.cache_ms, a.decode_yields);
      });
    });
    vision.join();
    llm.join();
    speech.join();
    p.vision.custom = {};
    p.lm->prompt = base;
    cout << "DONE " << mode << endl;
  }
  close(fd);
}
