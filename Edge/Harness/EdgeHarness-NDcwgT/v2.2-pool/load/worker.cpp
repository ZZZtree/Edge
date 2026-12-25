#include <sys/file.h>
#include <unistd.h>

#include <filesystem>

#include "shared_frames.hpp"
#include "pipeline.hpp"
#ifdef EDGE_STRESS
#include "forecast.hpp"
#include "readers.hpp"
#endif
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
#ifdef EDGE_STRESS
  Forecast forecast(root.string());
  Pipeline p(argv[1], "", 1, 8192, true,[&](){return forecast.evaluate();});
#else
  Pipeline p(argv[1], "", 1, 8192, true);
#endif
  // Graph's input address stays leased until the graph is destroyed.
  Pinned frames(3*N, cudaHostAllocMapped);
  Arena camera(frames.ptr,3*N);
  FastVision fast(p.vision, camera);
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
  unique_ptr<SharedFrames> frames3;
  if (fs::exists(root/"slot0"))
    frames3=make_unique<SharedFrames>(p.vision,root);
  cout << "READY" << endl;
  string line;
  while (getline(cin, line)) {
    if (line == "exit") break;
    check(line.size()==1 && string("buhgcrioem").find(line.front())!=string::npos, "mode");
    char mode = line.front();
    // b and u share the direct path. Only prompt block size differs.
    bool optimized = mode=='o' || mode=='e' || mode=='m';
    bool pooled = mode=='i' || optimized;
    check(!optimized || frames3,"missing mapped ring");
    edge::Capacity cap;
    if (mode=='e' || mode=='m') cap.cpu=4;
    p.rt.configure_pool(pooled,cap);
    bool managed = mode != 'b' && mode != 'u';
    if (optimized) p.vision.custom = [&](bool){ return frames3->run(); };
    else if (managed) p.vision.custom = [&](bool g) { return fast.run(g); };
    p.reset();
    atomic<int> lastLabel{-1};
#ifdef EDGE_STRESS
    if (frames3 && getenv("EDGE_READERS"))
      for(auto& slot:frames3->slots)
        slot.graph->set_coalesced(mode=='m' && !getenv("EDGE_BASIC_PACK"));
#endif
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
    auto issue = [&](string name, int at, int period) {
      edge::Options opts;
      if (pooled) opts.deadline = start + Ms(at+period);
      auto r = p.rt.submit_async(name, Request{{optimized ? 'o' : (mode=='i' ? 'r' : mode)}, 0},opts).result.get();
      check(r.status == edge::Status::Completed, "lane failure");
      auto answer=any_cast<Answer>(r.value);
#ifdef EDGE_STRESS
      double wait=diff(r.started,r.submitted);
      record("D"+name,at,diff(r.ended,start),0,wait);
      if (name=="qwen") answer.ttft+=wait;
#endif
      return answer;
    };
    cout << "START " << mode << endl;
#ifdef EDGE_STRESS
    const int readers=getenv("EDGE_READERS") ? stoi(getenv("EDGE_READERS")) : 0;
    check(!readers || ((mode=='e'||mode=='m') && readers>=1 && readers<=8),"reader config");
    unique_ptr<FrameReaders> fan;
    if(readers) fan=make_unique<FrameReaders>(p,*frames3,readers,mode=='m');
    // Fixed releases ensure identical work counts even when the pool queues.
    vector<thread> probes;
    for(int at : {600,4550,6850,8550}) probes.emplace_back([&,at](){
      this_thread::sleep_until(start+Ms(at));
      if(stopping())return;
      auto a=issue("forecast",at,1500);
      record("F",at,ms(),0,a.check_sum);
    });
#endif
    thread vision([&] {
      schedule(33, 0, [&](int at, int skip) {
#ifdef EDGE_STRESS
        if(fan) {
          auto batch=fan->read(start+Ms(at+33));
          double end=ms();
          p.recent.observe(end-at);
          lastLabel=batch.label;
          record("W",at,batch.age_ms,batch.executions,readers,batch.seq);
          record("V",at,end,skip,batch.label,batch.seq);
          return;
        }
#endif
        if (optimized) {
          issue("yolox",at,33);
          double end=ms();
          p.recent.observe(end-at);
          lastLabel=frames3->label;
          record("V",at,end,skip,frames3->label,frames3->seq);
          return;
        }
        auto dst = managed ? fast.canvas : bgr.data();
        int seq = 0;
        check(flock(fd, LOCK_SH) == 0, "frame lock");
        bool ok =
            pread(fd, dst, 3 * N, 0) == 3 * N && pread(fd, &seq, 4, 3 * N) == 4;
        flock(fd, LOCK_UN);
        check(ok, "short frame");
        int label = -1;
        if (managed) {
          issue("yolox",at,33);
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
        auto text = managed ? issue("vosk",at,4000).text : p.speech.run();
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
        auto a = managed ? issue("qwen",at,5500) : p.generate({{mode}, 0});
        record("Q", at, ms(), skip, before + a.ttft - at, a.saved);
        record("P", a.large, p.recent.value(), 0);
        record("K", a.small, a.wait, a.prefill_yields, a.cache_ms, a.decode_yields);
      });
    });
    vision.join();
    llm.join();
#ifdef EDGE_STRESS
    for(auto& probe:probes)probe.join();
#endif
    speech.join();
    p.vision.custom = {};
    p.lm->prompt = base;
    auto stats=p.rt.pool_stats();
    check(stats.granted==stats.returned && !stats.live.cpu && !stats.live.gpu && !stats.live.bytes, "pool leak");
    cout << "POOL " << stats.granted << " " << stats.returned << " " << stats.peak.cpu
         << " " << stats.peak.gpu << " " << stats.peak.bytes << " " << stats.contended << endl;
    cout << "DONE " << mode << endl;
  }
  close(fd);
}
