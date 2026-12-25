#pragma once
#include "controller.hpp"
#include "language.hpp"
#include "runtime.hpp"
#include "speech.hpp"
#include "trt.hpp"
constexpr size_t MiB = 1ull << 20;
struct Features {
  char mode;
  bool graph() const {
    return mode == 'o' || mode == 'c' || mode == 'r' || mode == 'g' || mode == 'h' || mode == 'w' || mode == 'p' || mode == 'g' ||
           mode == 'x' || mode == 't';
  }
  bool resident() const { return mode == 'o' || mode == 'c' || mode == 'r'; }
  bool adaptive() const { return mode == 'a' || mode == 'x'; }
  bool patch() const {
    return mode == 'p' || mode == 'w' || mode == 'l' || mode == 'x';
  }
  bool cache() const { return mode == 'k' || mode == 'x' || mode == 't'; }
};
struct Answer {
  double check_sum = 0, ttft = 0, cache_ms = 0, wait = 0;
  string text;
  int saved = 0, small = 0, large = 0, skips = 0, throttles = 0, emc_reads = 0;
  int prefill_yields = 0, decode_yields = 0, hot_reads = 0;
  size_t snapshot_bytes = 0;
};
struct Request {
  Features flags;
  int id;
};
struct Pipeline {
  Pinned backing{4 * MiB};
  Arena io{backing.ptr, 4 * MiB};
  Net vision{"vision.plan", io};
  Speech speech{"vosk-model-small-cn-0.22", "command.pcm"};
  unique_ptr<Language> lm;
  vector<uint8_t> cache_bytes;
  Arena snapshots;
  PrefixStore cache;
  // A single exact-prefix slot in the same llama context. Never shared across trials.
  PrefixStore::Key resident_key;
  // Hysteresis on completed vision jobs. No synchronization with CUDA streams
  // except the existing backend completion fence.
  struct Feedback {
    atomic<int> slack{0};
    void observe(double ms) {
      if (ms>=28) slack=0;
      else if (ms<24) slack=min(5,slack.load()+1);
      else slack=max(0,slack.load()-1);
    }
    int value() const {return slack.load();}
  } recent;
  Control ctrl;
  string sensor_path, spoken;
  int label = -1;
  edge::Runtime rt;
  bool graphs = false;
  int prefixes = 1;
  Pipeline(const char* gguf, string path, int cache_size, int budget,
           bool need_graph, function<double()> forecast = {})
      : cache_bytes(cache_size * MiB),
        snapshots(cache_bytes.data(), cache_bytes.size()),
        cache(snapshots),
        sensor_path(std::move(path)),
        rt(budget * MiB, 64, edge::Order::EDF) {
    if (auto s = getenv("PREFIXES")) prefixes = stoi(s);
    check(prefixes >= 1 && prefixes <= 10, "PREFIXES must be 1..10");
    for (int i = 0; i < 10; i++) {
      vision.run();
    }
    if (need_graph) {
      vision.capture();
      graphs = true;
    }
    label = vision.topClass();
    spoken = speech.run();
    check(!spoken.empty(), "empty ASR");
    cerr << "Recognized: " << spoken << endl;
    lm = make_unique<Language>(gguf, spoken, label);
    cerr << "Optimized backend available=" << (lm->skip != nullptr) << endl;
    auto net = [this](int lane, Net& n, const any& arg) {
      const auto& req = any_cast<const Request&>(arg);
      Answer a;
      auto start = Clock::now();
      a.check_sum = n.run(req.flags.graph());
      ctrl.observe(lane, diff(Clock::now(), start));
      return a;
    };
    rt.register_model({"hand", "motor", MiB, MiB, 3, true}, [](const any& fn) {
      any_cast<const function<void()>&>(fn)();
      return Answer{};
    });
    rt.register_model({"yolox", "camera", 192 * MiB, 4 * MiB, 2, true, 1},
                      [this, net](const any& v) { return net(1, vision, v); });
    rt.register_model({"vosk", "voice", 256 * MiB, 32 * MiB},
                      [this](const any&) {
                        Answer a;
                        a.text = speech.run();
                        return a;
                      });
    rt.register_model(
        {"qwen", "language", (7168 + cache_size + 4) * MiB, 128 * MiB, 0, false, 1},
        [this](const any& arg) { return generate(any_cast<Request>(arg)); });
    if (forecast) {
      rt.register_model({"forecast","simulation",64*MiB,24*MiB},
        [forecast](const any&){ Answer a; a.check_sum=forecast(); return a; });
    }
    rt.start();
  }
  ~Pipeline() { rt.stop(); }
  void reset() {
    recent.slack=0;
    cache.clear();
    resident_key.clear();
    ctrl.tight = false;
    ctrl.clean = 0;
    ctrl.vision_ms = 0;
    ctrl.policy_ms = 0;
  }
  Answer generate(Request req) {
    auto begin = Clock::now();
    Answer a;
    auto& ll = *lm;
    auto tokens = ll.prompt;
    // Every request keeps the same 384-token context but has a different
    // tail. Only copy tokens from this prompt to maintain a valid vocabulary.
    if (req.id > 0) tokens[420] = ll.prompt[5 + req.id % 60];
    if (req.id % prefixes) tokens[100] = ll.prompt[10 + req.id % prefixes];
    auto f = req.flags;
    int pos = 0;
    constexpr int boundary = 384;
    PrefixStore::Key key(tokens.begin(), tokens.begin() + boundary);
    constexpr int fork_at = 416;
    auto mem = llama_get_memory(ll.ctx);
    auto t_lookup = Clock::now();
    if (f.resident() && resident_key.size() == fork_at &&
        equal(resident_key.begin(),resident_key.end(),tokens.begin()) &&
        llama_memory_seq_pos_max(mem,1) == fork_at - 1 &&
        llama_memory_seq_rm(mem,0,-1,-1)) {
      llama_memory_seq_cp(mem,1,0,-1,-1);
      if (llama_memory_seq_pos_max(mem,0) == fork_at - 1)
        a.saved = pos = fork_at;
    }
    if (!pos) {
      resident_key.clear();
      llama_memory_clear(mem,true);
    }
    a.cache_ms = diff(Clock::now(),t_lookup);
    if (f.cache()) {
      auto t = Clock::now();
      if (auto saved = cache.lookup(key)) {
        size_t got =
            llama_state_seq_set_data(ll.ctx, saved->data, saved->bytes, 0);
        if (got == saved->bytes) {
          a.saved = pos = boundary;
          a.snapshot_bytes = got;
        } else {
          cache.clear();
          llama_memory_clear(llama_get_memory(ll.ctx), true);
        }
      }
      a.cache_ms += diff(Clock::now(), t);
    }
    bool pressure = false;
    auto guard = [&] {
      if (f.mode == 'w') {
        // Bound waiting at synchronized boundaries. No in-flight kernel
        // preemption.
        auto t = Clock::now();
        auto s = sensor(sensor_path);
        if (s.emc >= 0) a.emc_reads++;
        if (s.emc < 0 || s.emc <= 20) pressure = false;
        if (s.emc >= 25) pressure = true;
        a.hot_reads += pressure;
        bool prefill = pos < 512;
        // Always yield during prefill. For decode, only under EMC pressure.
        if ((prefill || pressure) &&
            rt.yield_to_foreground(chrono::microseconds(0),
                                   Ms(pressure ? 4 : 2))) {
          if (prefill)
            ++a.prefill_yields;
          else
            ++a.decode_yields;
        }
        a.wait += diff(Clock::now(), t);
        return;
      }
      if (f.mode == 'r' || f.mode=='o') {
        // Yield only to released foreground work, never sleep unconditionally.
        auto t = Clock::now();
        bool pf = pos < 512;
        if (rt.yield_to_foreground(chrono::microseconds(0),Ms(pf ? 3 : 1))) {
          if (pf) ++a.prefill_yields;
          else ++a.decode_yields;
        }
        a.wait += diff(Clock::now(), t);
        return;
      }
      if (!f.adaptive()) return;
      auto t = Clock::now();
      rt.yield_to_foreground(chrono::microseconds(500), Ms(8));
      a.wait += diff(Clock::now(), t);
    };
    while (pos < 512) {
      guard();
      int block = (f.mode == 'c' || f.mode == 'g' || f.mode == 'd' || f.mode == 'b') ? 512 : 32;
      if (f.mode=='o' && recent.value()>=3) block=64;
      if (f.adaptive()) {
        auto sm = sensor(sensor_path);
        if (sm.emc >= 0) a.emc_reads++;
        block = ctrl.choose(sm);
        if (sm.watts >= 24 || sm.temp >= 78) {
          auto t = Clock::now();
          this_thread::sleep_for(Ms(2));
          a.wait += diff(Clock::now(), t);
          ++a.throttles;
        }
      }
      int n = min(block, (f.cache() && pos < boundary ? boundary : 512) - pos);
      if (f.resident() && pos < fork_at) n = min(n, fork_at - pos);
      if (n == 32) a.small++;
      if (n == 64) a.large++;
      bool omit = f.patch() && pos + n < 512 && ll.skip;
      a.skips += omit;
      ll.step(tokens.data() + pos, n, omit);
      pos += n;
      if (f.resident() && pos == fork_at) {
        auto t = Clock::now();
        llama_memory_seq_cp(mem,0,1,-1,-1);
        if (llama_memory_seq_pos_max(mem,1) == fork_at - 1)
          resident_key.assign(tokens.begin(), tokens.begin()+fork_at);
        a.cache_ms += diff(Clock::now(), t);
      }
      if (f.cache() && pos == boundary) {
        auto t = Clock::now();
        size_t bytes = llama_state_seq_get_size(ll.ctx, 0);
        auto saved = cache.allocate(bytes);
        if (saved &&
            llama_state_seq_get_data(ll.ctx, saved->data, bytes, 0) == bytes) {
          cache.put(key, saved);
          a.snapshot_bytes = bytes;
        }
        a.cache_ms += diff(Clock::now(), t);
      }
    }
    int token = ll.next();
    a.ttft = diff(Clock::now(), begin);
    a.text = to_string(token);
    for (int k = 1; k < 64; k++) {
      guard();
      ll.step(&token, 1);
      token = ll.next();
      a.text += ":" + to_string(token);
    }
    return a;
  }
};
