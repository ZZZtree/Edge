#pragma once
#include <sys/mman.h>
#include <sys/file.h>
#include <unistd.h>
#include <filesystem>
#include "fast.hpp"

// The producer publishes 800x540 RGB plus a monotonically increasing frame ID.
// One persistent CUDA Graph per slot; no capture on the control path.
struct SharedFrames {
  static constexpr int bytes = 800*540*3;
  static constexpr size_t region = (bytes+4+4095)/4096*4096;
  struct Slot {
    int fd = -1;
    unsigned char* base = nullptr;
    unique_ptr<Arena> storage;
    unique_ptr<FastVision> graph;
    ~Slot() {
      graph.reset();
      storage.reset();
      if (base) {
        cudaHostUnregister(base);
        munmap(base,region);
      }
      if (fd>=0) close(fd);
    }
    void init(Net& net,const filesystem::path& file,cudaStream_t stream) {
      fd=open(file.c_str(),O_RDWR);
      check(fd>=0 && lseek(fd,0,SEEK_END)>=long(region),"invalid camera buffer");
      base=static_cast<unsigned char*>(mmap(nullptr,region,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0));
      check(base!=MAP_FAILED,"map frame");
      cu(cudaHostRegister(base,region,cudaHostRegisterMapped));
      storage=make_unique<Arena>(base,bytes);
      graph=make_unique<FastVision>(net,*storage,stream);
      graph->capture();
    }
  };
  struct ReadLock {
    Slot* slot;
    int seq=0;
    int64_t captured_ns=0;
    explicit ReadLock(Slot& s, bool try_only=false) : slot(&s) {
      if(flock(slot->fd,LOCK_SH | (try_only ? LOCK_NB : 0))!=0){
        check(try_only && errno==EWOULDBLOCK,"lease camera");
        slot=nullptr;
        return;
      }
      memcpy(&seq,slot->base+bytes,sizeof(seq));
      memcpy(&captured_ns,slot->base+bytes+8,sizeof(captured_ns));
    }
    ReadLock(const ReadLock&)=delete;
    ~ReadLock(){ if(slot) flock(slot->fd,LOCK_UN); }
  };
  struct Queue {
    cudaStream_t stream{};
    Queue() {
      int low,high;
      cu(cudaDeviceGetStreamPriorityRange(&low,&high));
      cu(cudaStreamCreateWithPriority(&stream,cudaStreamNonBlocking,high));
    }
    ~Queue(){cudaStreamDestroy(stream);}
  } queue;
  array<Slot,3> slots;
  SharedFrames(Net& net,const filesystem::path& root) {
    for (unsigned i=0;i<slots.size();i++)
      slots[i].init(net,root/("slot"+to_string(i)),queue.stream);
  }
  int seq=0,label=-1;
  unique_ptr<ReadLock> latest(bool try_only=false) {
    // Keep only the newest lease; writer skips busy slots without waiting.
    unique_ptr<ReadLock> chosen;
    for (auto& s: slots) {
      auto frame = make_unique<ReadLock>(s,try_only);
      if (!frame->slot) continue;
      if (!chosen || frame->seq > chosen->seq) chosen=std::move(frame);
    }
    if(try_only && (!chosen || !chosen->seq)) return latest(false);
    check(chosen && chosen->seq>0,"camera not primed");
    return chosen;
  }
  double run() {
    auto chosen=latest();
    auto& graph=*chosen->slot->graph;
    double score=graph.run(true);
    seq=chosen->seq;
    label=graph.label();
    return score;
  }
};
