#include "fast.hpp"
#include "pipeline.hpp"
int main(int argc,char**argv){
 Pipeline p(argv[1],"",1,8192,true);
 auto &ll=*p.lm;
 vector<vector<int>> inputs;
 for(int i=0;i<6;i++){
   auto text=string("<|im_start|>user\nStation ")+to_string(i+1)+". Select A for left, B for right. Pick from the "+(i%2?"right":"left")+" side. Output only A or B.<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n";
   auto prompt=ll.prompt;
   vector<int> tail(256);
   int n=llama_tokenize(llama_model_get_vocab(ll.model),text.data(),text.size(),tail.data(),tail.size(),false,true);
   check(n>0 && n<=96,"tail");copy_n(tail.begin(),n,prompt.end()-n);
   inputs.push_back(prompt);
 }
 ofstream out("bench_equal/cache.csv");
 out<<"round,policy,shared,idx,saved,first_ms,wall_ms,token,margin\n";
 auto run=[&](int round,bool use,bool shared,int count){
   p.reset();p.rt.configure_pool(use);
   for(int i=0;i<count;i++){
     Request req{{'o',use?0:32},0};
     req.prompt_override=inputs[i];
     if(!shared)req.prompt_override[100]=32+i;
     req.choose_block=[](int,int){return 32;};
     req.state_only=true;req.choices={32,33};req.outputs=1;req.decision_only=true;
     double margin=0;
     req.decision=[&](int,double m){margin=m;};
     auto start=Clock::now();
     auto ticket=p.rt.submit_async("qwen",req);
     auto done=ticket.result.get();
     check(done.status==edge::Status::Completed,"job failed");
     auto wall=diff(Clock::now(),start);
     auto a=any_cast<Answer>(done.value);
     if(round>=0)out<<round<<','<<use<<','<<shared<<','<<i<<','<<a.saved<<','<<a.ttft<<','<<wall<<','<<a.text<<','<<margin<<endl;
   }
 };
 run(-1,false,true,1);run(-1,true,true,2);
 for(int j=0;j<4;j++)for(int k=0;k<2;k++)run(j,(k+j)%2,true,6);
 for(int k=0;k<2;k++)run(4,k,false,6);
}
