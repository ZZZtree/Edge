#include <llama.h>

#include <iostream>
#include <sstream>
#include <string>
int main(int argc, char** argv) {
  if (argc != 2) return 1;
  llama_backend_init();
  auto p = llama_model_default_params();
  p.vocab_only = true;
  auto m = llama_model_load_from_file(argv[1], p);
  if (!m) return 2;
  std::string line;
  while (std::getline(std::cin, line)) {
    std::istringstream ids(line);
    std::string s, text;
    while (std::getline(ids, s, ':')) {
      char buf[1024];
      int n = llama_token_to_piece(llama_model_get_vocab(m), std::stoi(s), buf,
                                   sizeof(buf), 0, true);
      if (n <= 0) return 3;
      text.append(buf, n);
    }
    for (char& c : text)
      if (c == '\n' || c == '\r' || c == '\t') c = ' ';
    std::cout << line << '\t' << text << '\n';
  }
  llama_model_free(m);
  llama_backend_free();
}
