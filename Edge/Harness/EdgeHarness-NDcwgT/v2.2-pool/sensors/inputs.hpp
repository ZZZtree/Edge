#pragma once
#include "broadcast.hpp"
#include <array>
#include <cstdint>
#include <algorithm>
namespace harness {
// A producer owns one stream. Timestamps are ns in a common monotonic domain.
// Publish immediately: never wait for another sensor to complete a batch.
struct Reading {
 uint64_t time_ns,sequence;
 uint32_t sensor;
 std::array<float,6> values;
};
struct Packet {
 std::array<Reading,48> samples;
 size_t count;
};
template<size_t Readers,size_t Slots=512>
class Telemetry {
 Broadcast<Packet,Slots,Readers> ring;
public:
 uint64_t dropped_samples=0;
 bool push(const Reading* src,size_t n){
   if(!src||!n||n>48)return false;
   bool ok=ring.publish([&](Packet& b){
     b.count=n;std::copy_n(src,n,b.samples.begin());
   });
   if(!ok)dropped_samples+=n;
   return ok;
 }
 template<size_t Id,class F>void read(F consume){
   ring.template drain<Id>([&](const Packet& b){consume(b.samples.data(),b.count);});
 }
 void close(){ring.close();}
};
template<size_t Bytes>struct Frame {
 uint64_t time_ns,sequence;
 uint32_t camera;
 std::array<uint8_t,Bytes> pixels;
};
template<size_t Bytes,size_t Readers,size_t Slots=8>
using Camera=Broadcast<Frame<Bytes>,Slots,Readers>;
}
