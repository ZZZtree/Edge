#include <deque>
#include <filesystem>
#include <mutex>
#include <opencv2/opencv.hpp>

#include "../profiling/device_probe.hpp"
#include "fast.hpp"
#include "hand.hpp"
#include "pipeline.hpp"
namespace fs = std::filesystem;
struct Sight {
  double confidence = 0, range = 0, bearing = 0;
  int label = -1;
  double time = -1;
};
struct Eye {
  cv::Mat image, canvas;
  vector<float> x;
  Eye()
      : image(
            cv::imread("/usr/src/tensorrt/data/resnet50/tabby_tiger_cat.jpg")),
        canvas(640, 640, CV_8UC3),
        x(3 * 640 * 640) {
    check(!image.empty(), "camera texture");
  }
  bool mapped = false;
  void bind(FastVision* fast) {
    mapped = fast != nullptr;
    canvas = mapped ? cv::Mat(640, 640, CV_8UC3, fast->canvas)
                    : cv::Mat(640, 640, CV_8UC3);
  }
  Sight render(const State& s, bool blank) {
    // Synthetic orthographic sensor. YOLOX identifies the picture;
    // a colored marker measures x through the same image.
    canvas.setTo(cv::Scalar(97, 103, 106));
    int center = 320 + lround(s.x * 1700), y = 320 + lround(s.y * 1700);
    double estimate = 0;
    if (!blank && center >= 92 && center < 548 && y >= 92 && y < 548) {
      cv::Mat view = canvas(cv::Rect(center - 88, y - 88, 176, 176));
      cv::resize(image, view, view.size());
      canvas(cv::Rect(center - 64, y - 92, 129, 4))
          .setTo(cv::Scalar(0, 255, 0));
      cv::Mat mask;
      cv::inRange(canvas, cv::Scalar(0, 255, 0), cv::Scalar(0, 255, 0), mask);
      auto moments = cv::moments(mask, true);
      estimate = (moments.m10 / moments.m00 - 320) / 1700.;
    }
    if (!mapped)
      for (int i = 0; i < 640 * 640; i++)
        for (int k = 0; k < 3; k++)
          x[i + k * 640 * 640] = canvas.data[3 * i + k];
    return {0, estimate, 0};
  }
  void detect(Net& n, Sight& v) {
    for (size_t i = 0; i < n.size; i += 85) {
      auto p = n.host + i;
      if (p[4] < v.confidence) continue;
      auto z = max_element(p + 5, p + 85);
      if (*z * p[4] > v.confidence) {
        v.confidence = *z * p[4];
        v.label = int(z - p - 5);
      }
    }
  }
};
vector<int> encode(Language& lm, const string& s) {
  vector<int> ids(4096);
  int n = llama_tokenize(llama_model_get_vocab(lm.model), s.data(), s.size(),
                         ids.data(), ids.size(), false, false);
  check(n > 0, "tokenization");
  ids.resize(n);
  return ids;
}
int intent(Language& lm, string command) {
  command.erase(remove(command.begin(), command.end(), ' '), command.end());
  auto p = encode(lm,
                  "请选择语音指令中的目标类别。A=猫图片，B="
                  "狗图片。只输出选项字母。\n指令：请抓住小狗图片的方块\n选项"
                  "：B\n指令：" +
                      command + "\n选项：");
  llama_memory_clear(llama_get_memory(lm.ctx), true);
  lm.step(p.data(), p.size());
  auto logits = llama_get_logits_ith(lm.ctx, -1);
  auto a = encode(lm, "A"), b = encode(lm, "B");
  check(a.size() == 1 && b.size() == 1, "choice vocab");
  return logits[a[0]] > logits[b[0]] ? 15 : 16;
}
struct Applied {
  Act act;
  Time ready;
  double at;
};
struct Shared {
  mutex mu;
  State s;
  Sight eye;
  deque<Applied> next;
  double vx = 0;
};
struct Event {
  string lane;
  int seq;
  double plan, start, end;
  int skipped;
  double score = 0, range = 0, value = 0, rendered = 0, submitted = 0,
         received = 0;
};
void trial(Pipeline& p, Hand& bot, Eye& cam, int target, fs::path out, int id,
           char mode, double speed, int duration, int phase, FastVision* fast) {
  cam.bind(fast);
  if (fast) p.vision.custom = [fast](bool replay) { return fast->run(replay); };
  bool direct = mode == 'b' || mode == 'c', blank = mode == 'n';
  char code = blank ? 'f' : mode;
  fs::path dir = out / to_string(id);
  fs::create_directory(dir);

  ofstream path(dir / "trace.csv"), jobs(dir / "events.csv"),
      responses(dir / "responses.txt");
  path << "ms,mask,lag_ms,age_ms,motor_ms";
  for (int i = 0; i < 24; i++) path << ",q" << i;
  path << "\n";
  jobs << "lane,id,plan_ms,start_ms,end_ms,skipped,score,x,value,rendered_ms,"
          "submitted_ms,received_ms\n";
  p.reset();
  bot.reset(speed);
  Shared sh;
  sh.s = bot.object();
  auto zero = Clock::now() + Ms(150);
  auto now = [&] { return diff(Clock::now(), zero); };
  vector<Event> events[4];
  auto periodic = [&](int lane, int interval, int first, auto task) {
    for (int at = first, seq = 0; at < duration; at += interval, seq++) {
      this_thread::sleep_until(zero + Ms(at));
      int skip = min((duration - 1 - at) / interval,
                     max(0, int(now() - at) / interval));
      at += skip * interval;
      seq += skip;
      Event e{lane == 0   ? "motor"
              : lane == 1 ? "camera"
              : lane == 2 ? "voice"
                          : "brain",
              seq,
              double(at),
              now(),
              0,
              skip};
      task(e);
      e.end = now();
      events[lane].push_back(e);
    }
  };
  auto run = [&](string name, int seq) {
    Request req{{code}, 0};
    if (!direct) {
      auto result = p.rt.submit_async(name, req).result.get();
      check(result.status == edge::Status::Completed, "runtime error");
      return any_cast<Answer>(result.value);
    }
    Answer ans;

    if (name == "yolox") p.vision.run();
    if (name == "vosk") ans.text = p.speech.run();
    if (name == "qwen") ans = p.generate(req);
    return ans;
  };

  thread motor([&] {
    double x = -.36 * speed;
    periodic(0, 10, 0, [&](Event& e) {
      auto tick = [&] {
        Sight v;
        {
          lock_guard<mutex> g(sh.mu);
          v = sh.eye;
        }
        bool valid =
            v.label == target && v.confidence >= .3 && e.start - v.time < 250;
        if (valid && e.plan < 1210) x = v.range;
        auto ramp = [&](double a, double b) {
          return clamp((e.plan - a) / (b - a), 0., 1.);
        };
        Act act{};
        act[0] = x;
        act[1] = -.047 * ramp(550, 1030) + .095 * ramp(1550, 2450) + .002;
        double u = ramp(1120, 1330);
        for (int i = 0; i < 5; i++) {
          act[2 + i * 3] = -.16 + .21 * u;
          act[3 + i * 3] = .3 * u;
          act[4 + i * 3] = .33 * u;
        }
        e.value = u;
        e.range = x;
        e.score = v.confidence;
        lock_guard<mutex> g(sh.mu);
        sh.next.push_back({act, Clock::now(), e.start});
      };
      if (direct)
        tick();
      else
        check(p.rt.submit_async("hand", function<void()>(tick))
                      .result.get()
                      .status == edge::Status::Completed,
              "control");
    });
  });
  thread camera([&] {
    periodic(1, 33, 0, [&](Event& e) {
      State s;
      {
        lock_guard<mutex> g(sh.mu);
        s = sh.s;
      }
      auto v = cam.render(s, blank);
      v.time = e.start;
      e.rendered = now();
      if (!fast) upload(p.vision, cam.x.data(), cam.x.size());
      e.submitted = now();
      auto prediction = run("yolox", e.seq);
      e.received = now();
      if (fast) {
        v.confidence = prediction.check_sum;
        v.label = fast->label();
      } else
        cam.detect(p.vision, v);
      e.score = v.confidence;
      e.range = v.range;
      e.value = v.label;
      {
        lock_guard<mutex> g(sh.mu);
        sh.eye = v;
      }
    });
  });
  thread voice([&] {
    periodic(2, 3000, 60, [&](Event& e) {
      auto a = run("vosk", e.seq);
      e.value = a.text == p.spoken;
    });
  });
  auto context = p.lm->prompt;
  thread language([&] {
    periodic(3, 6000, phase, [&](Event& e) {
      State s;
      Sight v;
      {
        lock_guard<mutex> g(sh.mu);
        s = sh.s;
        v = sh.eye;
      }
      string input =
          "Task: " + p.spoken + "\nSensor COCO class " + to_string(v.label) +
          "; object x " + to_string(v.range) + " m; cube height " +
          to_string(s.z) +
          " m. Report current progress briefly in Chinese.\nAssistant:";
      auto suffix = encode(*p.lm, input);
      check(suffix.size() < 128, "tail");
      auto& tokens = p.lm->prompt;
      tokens = context;
      copy(suffix.begin(), suffix.end(), tokens.end() - suffix.size());
      auto a = run("qwen", e.seq);
      e.score = a.small;
      e.range = a.large;
      e.value = a.ttft;
      responses << e.seq << " " << a.text << " wait=" << a.wait
                << " power_waits=" << a.throttles
                << " emc_reads=" << a.emc_reads << " hot_reads=" << a.hot_reads
                << " prefill_yields=" << a.prefill_yields
                << " decode_yields=" << a.decode_yields
                << " skipped_logits=" << a.skips << "\n";
    });
  });

  double last = -1;
  for (int t = 0; t < duration; t += 2) {
    auto tick = zero + Ms(t);
    this_thread::sleep_until(tick);
    double lag = now() - t;
    Sight v;
    {
      lock_guard<mutex> g(sh.mu);
      sh.s = bot.object();
      v = sh.eye;
      while (!sh.next.empty() && sh.next.front().ready <= tick) {
        auto& a = sh.next.front();
        copy(a.act.begin(), a.act.end(), bot.d->ctrl);
        last = a.at;
        sh.next.pop_front();
      }
    }
    if (t % 10 == 0) {
      path << t << ',' << bot.fingers() << ',' << lag << ','
           << (v.time < 0 ? -1 : t - v.time) << ','
           << (last < 0 ? -1 : t - last);
      for (int j = 0; j < 24; j++) path << ',' << bot.d->qpos[j];
      path << '\n';
    }
    bot.step(t, speed);
  }
  double finish = now();
  camera.join();
  motor.join();
  voice.join();
  language.join();
  p.vision.custom = {};
  p.lm->prompt = context;
  for (auto& list : events)
    for (auto& e : list)
      jobs << e.lane << ',' << e.seq << ',' << e.plan << ',' << e.start << ','
           << e.end << ',' << e.skipped << ',' << e.score << ',' << e.range
           << ',' << e.value << ',' << e.rendered << ',' << e.submitted << ','
           << e.received << '\n';

  auto obj = bot.object();
  ofstream ledger(out / "ledger.csv", ios::app);
  ledger << fixed << setprecision(6) << id << ',' << mode << ','
         << chrono::duration<double>(zero.time_since_epoch()).count() << ','
         << duration << ',' << speed << ',' << phase << ',' << finish << ','
         << obj.z << endl;
  cerr << "EP " << id << " " << mode << " speed " << speed << " z " << obj.z
       << endl;
}
int main(int argc, char** argv) {
  check(argc == 5, "loop GGUF OUT MODES SECONDS");
  string modes = argv[3];
  int secs = stoi(argv[4]);
  check(modes.find_first_not_of("bfhw") == string::npos && secs >= 4 &&
            secs <= 30,
        "mode or seconds");
  fs::path out = argv[2];
  cv::setNumThreads(1);
  cu(cudaSetDevice(0));
  DeviceProbe probe(out);
  Hand bot;
  Eye cam;
  Pipeline p(argv[1], (out / "sensor").string(), 256, 8192,
             modes.find_first_of("txhpw") != string::npos);
  ifstream file("command.pcm", ios::binary);
  p.speech.pcm.assign(istreambuf_iterator<char>(file), {});
  check(!p.speech.pcm.empty(), "voice command");
  p.spoken = p.speech.run();
  int target = intent(*p.lm, p.spoken),
      dog = intent(*p.lm, "请抓住小狗图片的方块");
  cerr << "ASR " << p.spoken << " target " << target << " dog " << dog << endl;
  check(target == 15 && dog == 16, "intent check failed");
  string context;
  for (int i = 0; i < 50; i++)
    context += "Robot grasping procedure " + to_string(i) +
               ": monitor target and balance. Report only observable facts.\n";
  auto ids = encode(*p.lm, context);
  check(ids.size() >= 512, "history");
  p.lm->prompt.assign(ids.end() - 512, ids.end());
  auto reference = p.generate({{'f'}, 0});
  if (modes.find_first_of("pw") != string::npos) {
    auto slim = p.generate({{'p'}, 0});
    check(reference.text == slim.text && slim.skips == 15,
          "prefill mismatch or missing patched backend");
    cerr << "Prefill verified 16 tokens, skipped=" << slim.skips
         << " vocab=" << p.lm->vocab << endl;
  }
  p.generate({{'b'}, 0});
  if (modes.find_first_of("ax") != string::npos) p.generate({{'a'}, 0});
  unique_ptr<FastVision> fast;
  if (modes.find_first_of("mhpw") != string::npos)
    fast = make_unique<FastVision>(p.vision);
  for (int i = 0; i < 5; i++) {
    State s;
    s.x = -.114 + .076 * (i % 4);
    if (i == 3) s.y = .01;
    s.z = .79;
    auto v = cam.render(s, i == 4);
    upload(p.vision, cam.x.data(), cam.x.size());
    p.vision.run();
    cam.detect(p.vision, v);
    if (fast) {
      memcpy(fast->canvas, cam.canvas.data, 640 * 640 * 3);
      for (bool replay : {false, true}) {
        if (replay && !fast->graph) fast->capture();
        auto score = fast->run(replay);
        vector<float> packed(cam.x.size());
        cu(cudaMemcpy(packed.data(), p.vision.input,
                      packed.size() * sizeof(float), cudaMemcpyDeviceToHost));
        check(packed == cam.x && fast->label() == v.label &&
                  score == v.confidence,
              "GPU camera mismatch");
      }
      cerr << "PACK+TOP1 exact eager+graph ";
    }
    cerr << "VIS " << s.x << " " << v.label << " " << v.confidence << endl;
  }

  ofstream(out / "ledger.csv")
      << "trial,mode,mono_start,duration_ms,speed,phase,wall_ms,z\n";
  int id = 0;
  map<char, int> counts;
  for (char mode : modes) {
    int idx = counts[mode]++ % 3;
    trial(p, bot, cam, target, out, ++id, mode,
          array<double, 3>{.14, .23, .31}[idx], secs * 1000, 930,
          (mode == 'h' || mode == 'w') ? fast.get() : nullptr);
  }
}
