#include "language.hpp"
// Closed-set intent probe. No controller and no action execution.
int main(int argc,char** argv){
  check(argc==2,"model");
  Language model(argv[1],"动作选择",0);
  auto vocab=llama_model_get_vocab(model.model);
  auto encode=[&](const string& text){
    vector<int> ids(4096);
    int n=llama_tokenize(vocab,text.data(),text.size(),ids.data(),ids.size(),false,true);
    check(n>0,"tokenize");
    ids.resize(n);return ids;
  };
  vector<int> choices;
  for(char code='A';code<='F';++code){
    auto ids=encode(string(1,code));
    check(ids.size()==1,"choice encoding");choices.push_back(ids[0]);
  }
  vector<pair<string,char>> tests={
    {"两只手都张开。",'A'},{"右手握住，左边保持原样。",'C'},
    {"现在停下所有动作。",'F'},{"双手一起夹住红块并向上提。",'D'},
    {"把对象轻轻放回桌面。",'E'},{"把左手攥成拳头。",'B'},
    {"不要用左边那只手，只把右边的手指收拢。",'C'},
    {"物体已经放稳了，请松开双手。",'A'},
    {"先别抓取，把左手握紧就好。",'B'},
    {"正在搬运的物体有滑落风险，请立即中止运动。",'F'},
    {"两边同时发力，将红色方块抬离台面。",'D'},
    {"别继续往上了，双手把手中的方块放到桌面。",'E'}};
  cout<<"case,block,expected,predicted,margin,command\n";
  int index=0;
  for(auto& test:tests){
    string text="<|im_start|>user\n你是仿真机械臂的意图分类器。只选一个字母。A 双手张开，B 左手握拳，C 右手握拳，D 双手抬升，E 放下物体，F 停止。指令为"+test.first+
      "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n";
    auto tail=encode(text);
    auto prompt=model.prompt;
    check(tail.size()<512,"prompt size");
    copy(tail.begin(),tail.end(),prompt.end()-tail.size());
    for(int block:{512,32,64}){
      llama_memory_clear(llama_get_memory(model.ctx),true);
      for(int i=0;i<512;i+=block)model.step(prompt.data()+i,block);
      auto p=llama_get_logits_ith(model.ctx,-1);
      check(p,"logits");
      vector<pair<float,char>> ranked;
      for(int i=0;i<6;i++) {
        check(isfinite(p[choices[i]]),"invalid candidate");
        ranked.push_back({p[choices[i]],char('A'+i)});
      }
      sort(ranked.rbegin(),ranked.rend());
      cout<<index<<','<<block<<','<<test.second<<','<<ranked[0].second<<','
          <<ranked[0].first-ranked[1].first<<','<<test.first<<endl;
    }
    index++;
  }
}
