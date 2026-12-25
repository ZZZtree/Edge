#include "inputs.hpp"
#include <cassert>
#include <thread>
#include <atomic>
using namespace harness;
int main(){
 Telemetry<2,2> bus;
 Reading a[2]={{100,4,1,{}},{107,9,2,{}}};
 assert(!bus.push(nullptr,1)&&!bus.push(a,49));
 assert(bus.push(a,2));assert(bus.push(a,1));assert(!bus.push(a,2));
 assert(bus.dropped_samples==2);
 bus.close();
 int totals[2]={};
 auto consume=[&](int i){return [&,i](const Reading* r,size_t n){
   assert(r[0].sequence==4);
   if(n==2)assert(r[1].time_ns==107&&r[1].sensor==2);
   totals[i]+=n;
 };};
 bus.read<0>(consume(0));bus.read<1>(consume(1));
 assert(totals[0]==3&&totals[1]==3);
 Camera<32,1,1> cam;
 std::atomic<bool> held{},release{};
 assert(cam.publish([](auto& f){f.sequence=17;f.pixels.fill(77);}));
 std::thread reader([&]{cam.drain<0>([&](const auto& f){
  held=true;while(!release)std::this_thread::yield();
  assert(f.sequence==17&&f.pixels.back()==77);
 });});
 while(!held)std::this_thread::yield();
 assert(!cam.publish([](auto& f){f.pixels.fill(1);}));
 release=true;cam.close();reader.join();
 assert(cam.rejected==1);
 assert(!cam.publish([](auto&){}));
 Broadcast<int,3,1> wrap;
 for(int i=0;i<3;i++)assert(wrap.publish([&](int& v){v=i;}));
 std::thread rr([&]{int n=0;wrap.drain<0>([&](int x){assert(x==n++);});assert(n==20000);});
 for(int i=3;i<20000;i++)while(!wrap.publish([&](int& v){v=i;}))std::this_thread::yield();
 wrap.close();rr.join();
}
