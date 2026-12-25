#include <llama.h>
#include <algorithm>
#include <iostream>
#include <sstream>
#include <string>
int main(int argc,char** argv) {
  if(argc!=2)return 2;
  auto params=llama_model_default_params();
  params.vocab_only=true;
  auto model=llama_model_load_from_file(argv[1],params);
  if(!model)return 3;
  auto vocab=llama_model_get_vocab(model);
  std::string line;
  std::getline(std::cin,line);
  while(std::getline(std::cin,line)){
    auto tokens=line.substr(line.find_last_of(',')+1);
    std::replace(tokens.begin(),tokens.end(),':',' ');
    std::istringstream input(tokens);
    std::cout<<"\n--- "<<line.substr(0,line.find(','))<<" ---\n";
    int id,count=0;
    while(input>>id){
      char piece[1024];
      int n=llama_token_to_piece(vocab,id,piece,sizeof(piece),0,true);
      if(n<0)return 4;
      std::cout.write(piece,n);
      ++count;
    }
    if(count!=64)return 5;
    std::cout<<"\n";
  }
  llama_model_free(model);
}
