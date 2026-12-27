#pragma once
#include "controller.hpp"
#include "managed_language.hpp"
#include "live_runtime.hpp"
#include "speech.hpp"
#include "managed_net.hpp"
static std::atomic<int> coop{1};
constexpr size_t MiB = 1ull << 20;
struct Features {
  char mode;
  // Nonzero for controlled prefill experiments only. -1 keeps the normal
  // adaptive policy. Bypass prefix reuse so 512 is exactly one decode call.
  int uncached_block = 0;
  bool graph() const {
    return mode == 'o' || mode == 'c' || mode == 'r' || mode == 'g' || mode == 'h' || mode == 'w' || mode == 'p' || mode == 'g' ||
           mode == 'x' || mode == 't';
  }
  bool resident() const { return !uncached_block && (mode == 'o' || mode == 'c' || mode == 'r'); }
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
  // Optional closed-set first token for the interactive simulator.
  array<int,2> choices{-1,-1};
  function<void(int,double)> decision{};
  int outputs = 64; int prefix=0; function<int()> sample; function<bool(int,int)> halt;
  bool prime = false;
  bool state_only = false;
  // Only a complete, closed-set decision can terminate a request early.
  bool decision_only = false;
  vector<int> prompt_override{};
  // Called only at synchronized prefill boundaries. Optional, never on decode.
  function<int(int,int)> choose_block{};
  function<void(int,int,double)> record_block{};
};
static atomic<int> phase42{0};
static atomic<long long> step42{0},duration42{0};
struct Measure42 {
  int phase;
  Time start=Clock::now();
  Measure42(int p):phase(p){phase42.store(p);}
  ~Measure42(){
    if(phase==2){
      duration42.fetch_add(chrono::duration_cast<chrono::nanoseconds>(Clock::now()-start).count());
      step42.fetch_add(1);
    }
    phase42.store(0);
  }
};
struct Pipeline {
  Pinned backing{4 * MiB};
  Arena io{backing.ptr, 4 * MiB};
  unique_ptr<Net> vision;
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
    auto net = [this](int lane, Net& n, const any& arg) {
      const auto& req = any_cast<const Request&>(arg);
      Answer a;
      auto start = Clock::now();
      a.check_sum = n.run(req.flags.graph());
      ctrl.observe(lane, diff(Clock::now(), start));
      return a;
    };
    auto py=[](const any& v){if(any_cast<int(*)()>(v)()!=0)throw runtime_error("vision callback failed");return Answer{};};
    rt.register_model({"world","cam-world",256*MiB,32*MiB,3,true,1},py);
    rt.register_model({"segment","cpu-mask",MiB,8*MiB,2,true,0},py);
    rt.register_model({"hand", "motor", MiB, MiB, 3, true}, [](const any& fn) {
      any_cast<const function<void()>&>(fn)();
      return Answer{};
    });
    rt.register_model({"yolox", "camera", 192 * MiB, 4 * MiB, 2, true, 1},
                      [this, net](const any& v) { return net(1, *vision, v); });
    rt.register_model(
        {"qwen", "language", (7168 + cache_size + 4) * MiB, 128 * MiB, 0, false, 1},
        [this](const any& arg) { return generate(any_cast<Request>(arg)); });
    if (forecast) {
      rt.register_model({"forecast","simulation",64*MiB,24*MiB},
        [forecast](const any&){ Answer a; a.check_sum=forecast(); return a; });
    }
    rt.register_model({"vosk","voice",256*MiB,32*MiB},[](const any& fn){
      Answer a;a.text=any_cast<const function<string()>&>(fn)();return a;
    });
    if(!getenv("EH43_DIRECT"))rt.start();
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
    check(!req.decision_only || (req.decision && !req.prime),"decision contract missing");
    auto begin = Clock::now();
    Answer a;
    auto& ll = *lm;
    auto tokens = req.prompt_override.empty() ? ll.prompt : req.prompt_override;
    int length=tokens.size(); check(length>1 && length<=512 && req.outputs>=1 && req.outputs<=120 && req.prefix<length && req.id==0 && prefixes==1, "generation shape");
    check(!req.prime || req.flags.resident(), "prime requires resident KV");
    auto f = req.flags;
    int pos = 0;
    int boundary=req.prefix;
    PrefixStore::Key key(tokens.begin(), tokens.begin() + boundary);
    int fork_at=req.prefix;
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
    auto guard = [&] { if(!coop.load())return;
      if (f.mode == 'w') {
        // Bound waiting at synchronized boundaries. No in-flight kernel
        // preemption.
        auto t = Clock::now();
        auto s = sensor(sensor_path);
        if (s.emc >= 0) a.emc_reads++;
        if (s.emc < 0 || s.emc <= 20) pressure = false;
        if (s.emc >= 25) pressure = true;
        a.hot_reads += pressure;
        bool prefill = pos < length;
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
        bool pf = pos < length;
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
    while (pos < length) {
      if(req.halt && req.halt(1,a.saved))return a;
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
      if (f.uncached_block > 0) block = f.uncached_block;
      if (req.choose_block) {
        block=req.choose_block(pos,req.prime?fork_at:length);
        check(block>0 && block<=512,"invalid window chunk");
      }
      int n = min(block, (f.cache() && pos < boundary ? boundary : length) - pos);
      if (f.resident() && pos < fork_at) n = min(n, fork_at - pos);
      if (n == 32) a.small++;
      if (n == 64) a.large++;
      const bool no_output=req.state_only && (req.prime || pos+n<length);
      bool omit = f.patch() && pos + n < length && ll.skip;
      a.skips += omit || no_output;
      auto started=req.record_block ? Clock::now() : Time{};
      if (no_output) ll.state_only(tokens.data()+pos,n);
      else {Measure42 mark(1);ll.step(tokens.data() + pos, n, omit);}
      if(req.record_block) req.record_block(pos,n,diff(Clock::now(),started));
      pos += n;
      if (f.resident() && pos == fork_at) {
        auto t = Clock::now();
        llama_memory_seq_cp(mem,0,1,-1,-1);
        if (llama_memory_seq_pos_max(mem,1) == fork_at - 1)
          resident_key.assign(tokens.begin(), tokens.begin()+fork_at);
        a.cache_ms += diff(Clock::now(), t);
        if (req.prime) {
          check(resident_key.size()==fork_at, "prefix priming");
          return a;
        }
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
    if(req.sample){
      vector<int> ids;
      for(int n=0;n<req.outputs;n++){
        if(req.halt && req.halt(2,a.saved))return a;
        int id=req.sample();
        if(!n)a.ttft=diff(Clock::now(),begin);
        if(llama_vocab_is_eog(llama_model_get_vocab(ll.model),id))break;
        ids.push_back(id);
        guard();
        if(req.halt && req.halt(3,a.saved))return a;
        {Measure42 mark(2);ll.step(&id,1);}
      }
      a.text=ll.decode_text(ids);
      return a;
    }
    int token = req.decision ? -1 : ll.next();
    if (req.decision) {
      auto scores = llama_get_logits_ith(ll.ctx,-1);
      int x=req.choices[0], y=req.choices[1];
      check(x>=0 && y>=0 && x<ll.vocab && y<ll.vocab && x!=y,"action tokens");
      double margin = scores[x] - scores[y];
      check(isfinite(margin),"action scores");
      token = margin>=0 ? x : y;
      req.decision(token,margin);
    }
    a.ttft = diff(Clock::now(), begin);
    a.text = to_string(token);
    if (req.decision_only) return a;
    for (int k = 1; k < req.outputs; k++) {
      guard();
      ll.step(&token, 1);
      token = ll.next();
      a.text += ":" + to_string(token);
    }
    return a;
  }
};
