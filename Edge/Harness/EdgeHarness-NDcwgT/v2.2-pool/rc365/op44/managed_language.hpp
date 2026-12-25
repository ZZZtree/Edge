#pragma once
#include <dlfcn.h>

#include "common.hpp"
struct Language {
  using Skip = int (*)(llama_context*, llama_batch);
  Skip skip = reinterpret_cast<Skip>(dlsym(RTLD_DEFAULT, "edge_prefill_only"));
  string decode_text(const vector<int>& ids) {
    string text;
    for (int id : ids) {
      char buf[1024];
      int n = llama_token_to_piece(llama_model_get_vocab(model), id, buf, 1024,
                                   0, true);
      if (n > 0) text.append(buf, n);
    }
    return text;
  }

  llama_model* model;
  llama_context* ctx;
  vector<llama_token> prompt;
  int vocab;
  Language(const Language&) = delete;
  Language(const char* path, const string& command, int label) {
    llama_backend_init();
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = 99;
    model = llama_model_load_from_file(path, mp);
    check(model, "GGUF load");
    auto cp = llama_context_default_params();
    cp.n_ctx = 1024;
    cp.n_seq_max = 2;
    cp.kv_unified = true;
    cp.n_batch = 512;
    cp.n_ubatch = 512;
    cp.n_threads = 4;
    cp.n_threads_batch = 4;
    ctx = llama_init_from_model(model, cp);
    check(ctx, "llama context");
    auto v = llama_model_get_vocab(model);
    vocab = llama_vocab_n_tokens(v);
    string s;
    for (int i = 0; i < 48; i++)
      s += "Frame " + to_string(i) +
           ": waiting for a new instruction. The last observed COCO class "
           "index is " +
           to_string(label) + ".\n";
    s += "User: " + command +
         "\nReply in Chinese with one possible next step.\nAssistant:";
    prompt.resize(4096);
    int n = llama_tokenize(v, s.data(), s.size(), prompt.data(), prompt.size(),
                           true, false);
    check(n >= 512, "prompt length");
    prompt.resize(n);
    prompt.erase(prompt.begin(), prompt.end() - 512);
  }
  // Non-output Prefill only. Keep all model state, request no vocabulary scores.
  void state_only(llama_token* tokens, int count) {
    array<int8_t,512> output{};
    check(count>0 && count<=int(output.size()),"invalid state-only batch");
    auto batch=llama_batch_get_one(tokens,count);
    batch.logits=output.data();
    check(llama_decode(ctx,batch)==0,"state-only prefill");
    llama_synchronize(ctx);
  }
  void step(llama_token* tokens, int count, bool omit = false) {
    if (omit && skip) {
      check(skip(ctx, llama_batch_get_one(tokens, count)) == 0,
            "intermediate prefill");
      llama_synchronize(ctx);
      return;
    }
    check(llama_decode(ctx, llama_batch_get_one(tokens, count)) == 0,
          "llama_decode");
    llama_synchronize(ctx);
  }
  int next() {
    auto p = llama_get_logits_ith(ctx, -1);
    check(p, "logits");
    int id = max_element(p, p + vocab) - p;
    check(isfinite(p[id]), "nonfinite logits");
    return id;
  }
  bool shrink_or_expand(bool full){
    if(ctx && llama_n_ctx(ctx)==(full?1024u:512u))return true;
    if(ctx)llama_free(ctx);
    ctx=nullptr;
    auto cp = llama_context_default_params();
    cp.n_ctx = full?1024:512;
    cp.n_seq_max = full?2:1;
    cp.kv_unified = true;
    cp.n_batch = 512;
    cp.n_ubatch = 512;
    cp.n_threads = 4;
    cp.n_threads_batch = 4;
    ctx = llama_init_from_model(model, cp);
    return ctx!=nullptr;
  }
  ~Language() {
    if(ctx) llama_free(ctx);
    llama_model_free(model);
    llama_backend_free();
  }
};
