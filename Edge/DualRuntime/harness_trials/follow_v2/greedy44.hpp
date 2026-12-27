#pragma once
// Only used for this fixed grammar + greedy CPU chain, before accept().
static std::atomic<int> variant44{0};
static std::atomic<int64_t> counters44[9]{};
extern "C" void select44(int mask){
 variant44.store(mask);
 for(auto &c:counters44)c.store(0);
}
extern "C" void profile44(int64_t* out){
 for(int i=0;i<9;i++)out[i]=counters44[i].load();
}
static llama_token shortlist44(Language& ll,llama_sampler* grammar){
 auto ctx=ll.ctx;
 if(llama_get_sampled_token_ith(ctx,-1)!=LLAMA_TOKEN_NULL ||
    llama_get_sampled_probs_ith(ctx,-1)||llama_get_sampled_logits_ith(ctx,-1))return LLAMA_TOKEN_NULL;
 const float* z=llama_get_logits_ith(ctx,-1);
 constexpr size_t K=32;
 if(!z||ll.vocab<int(K))return LLAMA_TOKEN_NULL;
 std::array<llama_token_data,K> v;
 auto better=[](const llama_token_data& a,const llama_token_data& b){
  return a.logit>b.logit || (a.logit==b.logit && a.id<b.id);
 };
 for(int i=0;i<int(K);++i){
  if(!std::isfinite(z[i]))return LLAMA_TOKEN_NULL;
  v[i]={i,z[i],0};
 }
 std::make_heap(v.begin(),v.end(),better);
 for(int i=K;i<ll.vocab;i++){
  if(!std::isfinite(z[i]))return LLAMA_TOKEN_NULL;
  // Equal scores cannot beat an earlier token.
  if(z[i]<=v.front().logit)continue;
  std::pop_heap(v.begin(),v.end(),better);v.back()={i,z[i],0};
  std::push_heap(v.begin(),v.end(),better);
 }
 std::sort_heap(v.begin(),v.end(),better);
 llama_token_data_array set{v.data(),v.size(),-1,false};
 llama_sampler_apply(grammar,&set);
 for(const auto& item:v)if(std::isfinite(item.logit))return item.id;
 return LLAMA_TOKEN_NULL;
}
static llama_token sample44(Language& ll,llama_sampler* chain,llama_sampler* g,int mask){
 const auto start=tick41();counters44[0]++;
 llama_token candidate=LLAMA_TOKEN_NULL;
 if(mask&1){
  candidate=shortlist44(ll,g);
  if(candidate==LLAMA_TOKEN_NULL)counters44[2]++;
  else counters44[1]++;
 }
 llama_token token;
 if(candidate==LLAMA_TOKEN_NULL || (mask&4)){
  token=llama_sampler_sample(chain,ll.ctx,-1);
  if(candidate!=LLAMA_TOKEN_NULL){
   counters44[3]++;
   if(token!=candidate)counters44[4]++;
  }
 }else{
  token=candidate;llama_sampler_accept(chain,token);
 }
 counters44[5]+=tick41()-start;
 return token;
}

