#include "language.hpp"
#include <cuda_profiler_api.h>
#include <nvtx3/nvToolsExt.h>
#include <array>
int main(int argc,char**argv){
  check(argc==3,"GGUF profile|check|bench");
  string action=argv[2];
  Language ll(argv[1],"从左侧开始检查。",4);
  auto mem=llama_get_memory(ll.ctx);
  auto clear=[&](){llama_memory_clear(mem,true);llama_synchronize(ll.ctx);};
  auto step=[&](int offset,int n,bool skip){
    auto batch=llama_batch_get_one(ll.prompt.data()+offset,n);
    array<int8_t,512> flags{};
    if(skip)batch.logits=flags.data();
    auto start=Clock::now();
    int rc=llama_decode(ll.ctx,batch);
    auto submitted=Clock::now();
    check(rc==0,"llama_decode failed");
    llama_synchronize(ll.ctx);
    auto end=Clock::now();
    return array<double,3>{diff(submitted,start),diff(end,submitted),diff(end,start)};
  };
  auto warm=[&](int n){clear();for(int i=0;i<4;i++)step(i*n,n,false);};
  if(action=="profile" || action=="lean"){
    warm(32);
    cu(cudaProfilerStart());
    for(int n:{32,96,1}){
      warm(n);
      nvtxRangePushA(("tokens_"+to_string(n)).c_str());
      auto t=step(4*n,n,action=="lean"&&n>1);
      nvtxRangePop();
      cout<<n<<","<<t[0]<<","<<t[1]<<","<<t[2]<<endl;
    }
    cu(cudaProfilerStop());return 0;
  }
  warm(32);
  cout<<"rep,skip,n,pos,submit_ms,fence_ms,wall_ms,id"<<endl;
  int reps=action=="check"?1:4;
  vector<int> sizes{16,32,64,96,128,512};
  for(int n:sizes){
    clear();
    for(int pos=0;pos<512;pos+=n)step(pos,min(n,512-pos),false);
  }
  for(int rep=0;rep<reps;rep++)for(int z=0;z<2;z++){
    bool skip=(z^(rep&1));
    for(int h=0;h<int(sizes.size());h++){
      int n=sizes[(h+rep)%sizes.size()];
      clear();
      int end=512;
      for(int i=0;i<end;i+=n){
        int len=min(n,end-i);
        auto t=step(i,len,skip && i+len<end);
        int id=i+len==end?ll.next():-1;
        cout<<rep<<","<<skip<<","<<n<<","<<i<<","<<t[0]<<","<<t[1]<<","<<t[2]<<","<<id<<endl;
      }
    }
  }
}
