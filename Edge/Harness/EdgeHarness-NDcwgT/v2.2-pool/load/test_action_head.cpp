// Matched final 32 tokens after one state-only block. Time only final block.
#include "language.hpp"
#include <cuda_profiler_api.h>
#include <nvtx3/nvToolsExt.h>
#include <dlfcn.h>

int main(int argc,char**argv) {
  check(argc==3,"GGUF measure|trace");
  auto select_head=reinterpret_cast<unsigned(*)(int)>(dlsym(RTLD_DEFAULT,"edge_ab_select"));
  check(select_head,"isolated head required");
  Language ll(argv[1],"从左侧开始检查。",4);
  auto voc=llama_model_get_vocab(ll.model);
  check(ll.vocab==248320 && ll.decode_text({32})=="A" && ll.decode_text({33})=="B","A/B ids");
  bool trace=string(argv[2])=="trace";
  auto run=[&](int rep,bool narrow){
    auto tokens=ll.prompt;
    // Both paths see identical token IDs. Vary the final instruction across pairs.
    string question=string("任务")+to_string(rep)+(rep%2?"：从右侧开始检查。":"：从左侧开始检查。")+
        " A 左，B 右。只选一个字母。\n答案：";
    vector<int> tail(128);
    int len=llama_tokenize(voc,question.c_str(),question.size(),tail.data(),tail.size(),false,true);
    check(len>0 && len<=64,"probe tail");
    copy_n(tail.begin(),len,tokens.begin()+64-len);
    auto before=select_head(narrow?1:0);
    llama_memory_clear(llama_get_memory(ll.ctx),true);
    ll.state_only(tokens.data(),32);
    if(trace && rep>=0)nvtxRangePushA(narrow?"pair":"full");
    auto t=Clock::now();
    ll.step(tokens.data()+32,32);
    auto elapsed=diff(Clock::now(),t);
    if(trace && rep>=0)nvtxRangePop();
    auto logits=llama_get_logits_ith(ll.ctx,-1);
    check(logits && isfinite(logits[32]) && isfinite(logits[33]),"missing logits");
    check(select_head(-1)==before+unsigned(narrow),"head dispatch");
    if(narrow)for(int i=0;i<ll.vocab;i++)if(i!=32 && i!=33)
      check(isinf(logits[i]) && logits[i]<0,"unmasked score");
    if(rep>=0)cout<<rep<<','<<int(narrow)<<','<<elapsed<<','<<logits[32]<<','<<logits[33]<<endl;
    return make_pair(logits[32],logits[33]);
  };
  cout<<fixed<<setprecision(9)<<"rep,narrow,ms,score_a,score_b"<<endl;
  if(trace)cu(cudaProfilerStart());
  for(int rep=-3;rep<(trace?2:24);rep++){
    auto a=run(rep,rep%2==0);
    auto b=run(rep,rep%2!=0);
    check(a==b,"A/B score mismatch");
  }
  if(trace)cu(cudaProfilerStop());
}
