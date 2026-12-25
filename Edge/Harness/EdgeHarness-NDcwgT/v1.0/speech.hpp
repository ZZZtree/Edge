#pragma once
#include "common.hpp"
extern "C" {
struct VoskModel;
struct VoskRecognizer;
VoskModel* vosk_model_new(const char*);
void vosk_model_free(VoskModel*);
VoskRecognizer* vosk_recognizer_new(VoskModel*, float);
void vosk_recognizer_free(VoskRecognizer*);
int vosk_recognizer_accept_waveform(VoskRecognizer*, const char*, int);
const char* vosk_recognizer_final_result(VoskRecognizer*);
void vosk_set_log_level(int);
}
// One CPU worker owns this model. Each utterance gets independent decoder
// state.
struct Speech {
  VoskModel* model;
  Speech(const Speech&) = delete;
  vector<char> pcm;
  Speech(const char* dir, const char* audio) {
    vosk_set_log_level(-1);
    model = vosk_model_new(dir);
    check(model, "vosk_model_new");
    ifstream f(audio, ios::binary);
    pcm.assign(istreambuf_iterator<char>(f), {});
    check(!pcm.empty() && pcm.size() % 2 == 0,
          "16 kHz mono int16 PCM expected");
  }
  string run() {
    auto r = vosk_recognizer_new(model, 16000);
    check(r, "Vosk recognizer");
    check(vosk_recognizer_accept_waveform(r, pcm.data(), pcm.size()) >= 0,
          "ASR decode");
    string json = vosk_recognizer_final_result(r);
    vosk_recognizer_free(r);
    auto key = json.find("\"text\"");
    check(key != string::npos, "ASR missing text");
    auto left = json.find('"', json.find(':', key) + 1);
    auto right = json.find('"', left + 1);
    check(left != string::npos && right != string::npos, "ASR result");
    return json.substr(left + 1, right - left - 1);
  }
  ~Speech() { vosk_model_free(model); }
};
