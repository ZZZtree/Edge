#pragma once
#include <array>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <cstdint>

namespace harness {
// One sorted source per window, monotonic timestamps shared by all sources.
// A newer sample is a watermark: earlier samples can no longer arrive.
template<class T, size_t N>
class History {
 static_assert(N>1);
 using Clock=std::chrono::steady_clock;
 struct Entry {int64_t ns{};T value{};};
 std::array<Entry,N> entries{};
 size_t write=0,used=0;
 std::mutex mu;
 std::condition_variable changed;
 bool stopped=false;
 const Entry& back(size_t age)const{return entries[(write+N-1-age)%N];}
public:
 enum class Status {matched,expired,too_old,timeout,closed};
 bool push(int64_t ns,const T& v){
  {
   std::lock_guard<std::mutex> l(mu);
   if(stopped || (used&&ns<=back(0).ns))return false;
   entries[write]={ns,v};
   write=(write+1)%N;
   if(used<N)++used;
  }
  changed.notify_all();return true;
 }
 // Pass floor(frame_time/period)*period as target for periodic sampling.
 // For irregular sources use frame_time and allow enough skew for a prior sample.
 Status previous(int64_t target,uint64_t max_age,Clock::time_point deadline,T& out,int64_t& stamp){
  std::unique_lock<std::mutex> l(mu);
  if(!changed.wait_until(l,deadline,[&]{return stopped||(used&&back(0).ns>=target);}))
    return Status::timeout;
  if(!used || back(0).ns<target)return Status::closed;
  size_t a=0,b=used;
  while(a<b){
    auto mid=(a+b)/2;
    if(back(mid).ns>target)a=mid+1;else b=mid;
  }
  if(a==used)return Status::expired;
  const auto& e=back(a);
  if(uint64_t(target)-uint64_t(e.ns)>max_age)return Status::too_old;
  stamp=e.ns;out=e.value;
  return Status::matched;
 }
 void close(){
  {std::lock_guard<std::mutex> l(mu);stopped=true;}
  changed.notify_all();
 }
};
}
