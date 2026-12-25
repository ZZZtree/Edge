#pragma once
#include "common.hpp"
#include <map>

// Only the camera release calendar is known ahead of time. No future GPU
// completion or measured trial duration is visible to the policy.
struct Window {
  char mode;
  Time base;
  const vector<int>& frames;
  atomic<int> completed{0};
  double pause=0, slack=0, pred=0;
  map<int,double> cost{{32,105},{64,145},{96,215},{128,220},
                       {192,335},{256,420},{416,700}};
  Window(char m,Time t,const vector<int>& f):mode(m),base(t),frames(f){}
  double elapsed() const { return diff(Clock::now(),base); }
  double available() const {
    int i=completed.load();
    return (i<int(frames.size())?frames[i]:frames.back()+40)-elapsed();
  }
  // Limit a wait for an announced idle window by the prefix deadline.
  // The worker holds its background lease, never the vision lane.
  void defer() {
    for(int i=1;i<int(frames.size());++i) {
      int from=frames[i-1],to=frames[i];
      if(from<elapsed() || to-from<cost[256]+40)continue;
      if(from+40+cost[256]+cost[128]+cost[32]+100>1600)break;
      this_thread::sleep_until(base+Ms(from));
      while(completed<i && elapsed()<from+40) this_thread::sleep_for(chrono::microseconds(250));
      return;
    }
  }
  int choose(int pos,int end,bool prime) {
    double begin=elapsed();
    bool adaptive=mode=='R'||mode=='W';
    if(prime && pos==0 && (mode=='W'||mode=='T'))defer();
    // When a request coincides with a camera release, let that frame start
    // first. This wait is bounded, including when the producer is late.
    if(adaptive && !prime && pos==416 && available()<=2) {
      double until=elapsed()+22;
      while(available()<=2 && elapsed()<until) this_thread::sleep_for(chrono::microseconds(250));
    }
    pause=elapsed()-begin;
    slack=available();
    int left=end-pos;
    if(!adaptive) {
      static const map<char,int> blocks{{'A',32},{'B',64},{'C',96},{'D',128},
                               {'F',192},{'G',256},{'H',416},{'T',128}};
      int n=min(left,blocks.at(mode));pred=cost[n];return n;
    }
    for(int n:{416,256,192,128,96,64,32}) {
      if(n<=left && cost[n]+12<=slack) {pred=cost[n];return n;}
    }
    // Even 32 tokens exceed a 40 ms frame period. Under continuous
    // capture, allow bounded-size cooperative overlap rather than starving.
    int cap=slack>=23?128:slack>=8?64:32;
    int n=min(left,cap);
    pred=cost[n];
    return n;
  }
  void learn(int n,double dt){
    cost[n]=max(dt*1.06,0.85*cost[n]+0.15*dt*1.1);
  }
};
