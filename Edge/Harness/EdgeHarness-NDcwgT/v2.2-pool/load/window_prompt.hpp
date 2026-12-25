#pragma once
#include "pipeline.hpp"
// Same first decision and prompt as the Marvin integration test.
struct WindowPrompt {
  vector<int> prompt;
  array<int,2> choices{};
  explicit WindowPrompt(Pipeline& p) {
  auto& ll=*p.lm;
  auto encode=[&](const string& s){
    vector<int> ids(4096);
    int n=llama_tokenize(llama_model_get_vocab(ll.model),s.data(),s.size(),ids.data(),ids.size(),false,true);
    check(n>0,"tokenize");ids.resize(n);return ids;
  };
  auto A=encode("A"), B=encode("B");
  check(A.size()==1 && B.size()==1,"options");
  vector<vector<int>> prompts;
  for(string text:{"从左侧开始检查。"}){
    auto tail=encode("<|im_start|>user\n按指令选动作。A 左侧或放下，B 右侧或保持。只先输出一个字母，再说明理由。指令："+text+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n");
    check(tail.size()<=96,"instruction length");
    auto v=ll.prompt;
    copy(tail.begin(),tail.end(),v.end()-tail.size());
    prompts.push_back(v);
  }

    prompt=prompts.front();
    choices={A[0],B[0]};
  }
  Request get(bool prefix) const {
    Request r{{'o'},0};
    r.prime=prefix;
    r.prompt_override=prompt;
    if(prefix)fill(r.prompt_override.begin()+416,r.prompt_override.end(),0);
    r.choices=choices;
    r.outputs=12;
    return r;
  }
};
