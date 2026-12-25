#pragma once
#include <array>
#include <condition_variable>
#include <mutex>
#include <cstdint>
namespace harness {
// One producer, N independent ordered readers. A slot remains pinned until
// every reader returns from its callback. No callback runs under the lock.
template<class T, size_t Capacity, size_t N>
class Broadcast {
 static_assert(Capacity && N);
 std::array<T,Capacity> slots{};
 std::array<uint64_t,N> next{};
 uint64_t head=0;
 bool closed=false;
 std::mutex mu;
 std::condition_variable ready;
public:
 uint64_t rejected=0,peak=0;
 template<class Fill> bool publish(Fill fill){
   uint64_t h;
   {
     std::lock_guard<std::mutex> g(mu);
     if(closed)return false;
     h=head;
     for(auto i:next)if(h-i>=Capacity){++rejected;return false;}
   }
   fill(slots[h%Capacity]);
   {
     std::lock_guard<std::mutex> g(mu);
     ++head;
     for(auto i:next)if(head-i>peak)peak=head-i;
   }
   ready.notify_all();
   return true;
 }
 // Call from producer only, after the final publish.
 void close(){
   {std::lock_guard<std::mutex> g(mu);closed=true;}
   ready.notify_all();
 }
 template<size_t Id,class Consume> void drain(Consume consume){
   static_assert(Id<N);
   std::unique_lock<std::mutex> g(mu);
   for(;;){
     ready.wait(g,[&]{return closed||next[Id]<head;});
     if(next[Id]==head)return;
     auto end=head;
     while(next[Id]<end){
       const auto &v=slots[next[Id]%Capacity];
       g.unlock();consume(v);g.lock();
       ++next[Id];
     }
   }
 }
};
}
