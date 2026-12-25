#pragma once

// One coordinator per camera/model/transform and trial. The queue serializes
// TensorRT on its camera lane. Keep one immutable input until ALL readers finish.
struct FrameReaders {
  Pipeline& p;
  SharedFrames& frames;
  int clients;
  bool reuse;
  FastVision* pinned = nullptr;
  int cache_id = 0;
  int label = -1;
  double score = 0;
  struct Batch { int seq, label, executions; double age_ms; };

  FrameReaders(Pipeline& pipe, SharedFrames& cam, int n, bool merge)
      : p(pipe), frames(cam), clients(n), reuse(merge) {
    p.vision.custom = [this](bool){ return pinned->run(true); };
  }
  ~FrameReaders(){ p.vision.custom = {}; }
  Batch read(Time deadline) {
    auto lease = frames.latest(true);
    check(lease->captured_ns>0 && lease->seq>=cache_id,"stale camera slot");
    int calls = 0;
    if (!reuse || lease->seq != cache_id) {
      pinned = lease->slot->graph.get();
      edge::Options opt;
      opt.deadline = deadline;
      // Same model, weights and preprocessing, same immutable frame id.
      // Independent requests in D; shared completion in E.
      vector<shared_future<edge::Result>> jobs;
      jobs.reserve(clients);
      for(int i=0; i<clients; ++i) {
        if (reuse && i) jobs.push_back(jobs.front());
        else {
          jobs.push_back(p.rt.submit_async("yolox", Request{{'o'},0}, opt).result.share());
          ++calls;
        }
      }
      for(int i=0;i<clients;++i) {
        auto& r=jobs[i].get();
        check(r.status==edge::Status::Completed,"camera request failed");
        double v=any_cast<const Answer&>(r.value).check_sum;
        if(!i) score=v;
        check(score==v,"different scores on the same frame");
      }
      label=pinned->label();
      cache_id=lease->seq;
      pinned=nullptr;
    }
    const auto now=chrono::duration_cast<chrono::nanoseconds>(Clock::now().time_since_epoch()).count();
    return {cache_id,label,calls,(now-lease->captured_ns)/1e6};
  }
};
