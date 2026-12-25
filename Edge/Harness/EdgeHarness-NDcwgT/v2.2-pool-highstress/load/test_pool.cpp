#include "runtime.hpp"
#include "arena.hpp"
#include <cassert>
#include <iostream>
using namespace edge;
using namespace std::chrono_literals;
int main(){
  // Hold two background lanes. A third background job must wait while an
  // urgent job can still take the last CPU, GPU and scratch reservation.
  Runtime rt(4096,16,Order::EDF);
  std::promise<void> unblock, started, audio_started;
  auto gate=unblock.get_future().share();
  rt.register_model({"big","llm",0,128,0,false,1},[&](const auto&){
    started.set_value();gate.wait();return 7;});
  rt.register_model({"audio","asr",0,32},[&](const auto&){
    audio_started.set_value();gate.wait();return 2;});
  rt.register_model({"small","other",0,10,0,false,1},[](const auto&){return 3;});
  rt.register_model({"camera","vision",0,32,1,true,1},[](const auto&){return 5;});
  rt.register_model({"oversize","x",0,161},[](const auto&){return 1;});
  rt.register_model({"exception","z",0,8},[](const auto&)->int{throw std::runtime_error("test");});
  rt.start();
  rt.configure_pool(true,{3,2,192,1,1,32});
  auto big=rt.submit_async("big");
  auto audio=rt.submit_async("audio");
  started.get_future().wait();audio_started.get_future().wait();
  auto queued=rt.submit_async("small");
  assert(queued.result.wait_for(5ms)==std::future_status::timeout);
  assert(rt.submit_async("oversize").result.get().status==Status::Rejected);
  auto urgent=rt.submit_async("camera");
  assert(urgent.result.wait_for(1s)==std::future_status::ready);
  assert(std::any_cast<int>(urgent.result.get().value)==5);
  assert(rt.cancel(queued.id));
  assert(queued.result.get().status==Status::Cancelled);
  Options opt;opt.expires=Clock::now()+10ms;
  assert(rt.submit_async("small",{},opt).result.get().status==Status::Expired);
  assert(rt.cancel(big.id));
  assert(rt.pool_stats().live.bytes==160);
  unblock.set_value();
  assert(big.result.get().status==Status::Cancelled);
  assert(audio.result.get().status==Status::Completed);
  assert(rt.submit_async("exception").result.get().status==Status::Failed);
  auto p=rt.pool_stats();
  assert(p.granted==p.returned && !p.live.bytes && !p.live.gpu && !p.live.cpu);
  assert(p.peak.cpu==3 && p.peak.gpu==2 && p.peak.bytes==192 && p.contended);
  rt.configure_pool(false);
  assert(rt.submit_async("small").result.get().status==Status::Completed);
  rt.stop();
  // Serialize the same backend even with spare workers. EDF breaks ties
  // between ready requests after an earlier call releases the shared lane.
  Runtime lanes(4096,16,Order::EDF);
  std::promise<void> entered,release;
  auto turn=release.get_future().share();
  std::vector<int> order;
  std::mutex lock;
  lanes.register_model({"net","trt",0,32,1,true,1},[&](const auto& input){
    const int id=std::any_cast<int>(input);
    if (!id) { entered.set_value(); turn.wait(); }
    std::lock_guard<std::mutex> guard(lock);
    order.push_back(id);
    return id;
  });
  lanes.start();
  lanes.configure_pool(true);
  auto busy=lanes.submit_async("net",0);
  entered.get_future().wait();
  Options late;late.deadline=Clock::now()+3s;
  auto later=lanes.submit_async("net",1,late);
  Options early;early.deadline=Clock::now()+2s;
  auto sooner=lanes.submit_async("net",2,early);
  assert(sooner.result.wait_for(10ms)==std::future_status::timeout);
  bool refused=false;
  try {lanes.configure_pool(false);} catch(const std::logic_error&) {refused=true;}
  assert(refused);
  release.set_value();
  busy.result.get();later.result.get();sooner.result.get();
  assert((order==std::vector<int>{0,2,1}));
  assert(lanes.pool_stats().peak.cpu==1);
  lanes.stop();
  alignas(256) unsigned char data[1024];
  Arena a(data,1024);
  auto frame=a.take(1024);
  assert(frame && !a.take(10));
  frame.reset();
  assert(a.take(1024));
  std::cout<<"PASS EDF, exclusion, idle-only configuration, reservations, oversize, cancellation, expiry, backend faults, drain, release, arena reuse\n";
}
