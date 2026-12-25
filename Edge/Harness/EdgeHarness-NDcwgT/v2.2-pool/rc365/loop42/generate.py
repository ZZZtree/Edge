from pathlib import Path
d=Path(__file__).resolve().parent
src=d.parent/'loop41'
def read(name):return (src/name).read_text()
def change(s,a,b):
 assert s.count(a)==1,a
 return s.replace(a,b)
for name in ['live.py','loop.py','managed_language.hpp','managed_fast.hpp','managed_net.hpp','live_runtime.hpp','scene.py']:
 (d/name).write_text(read(name))
(d/'managed.py').write_text(change(read('managed.py'),'libeh41.so','libeh42.so'))
s=read('managed_pipe.hpp')
s=change(s,'    rt.start();','''    rt.register_model({"vosk","voice",256*MiB,32*MiB},[](const any& fn){
      Answer a;a.text=any_cast<const function<string()>&>(fn)();return a;
    });
    rt.start();''')
s=change(s,'struct Pipeline {','''static atomic<int> phase42{0};
static atomic<long long> step42{0},duration42{0};
struct Measure42 {
  int phase;
  Time start=Clock::now();
  Measure42(int p):phase(p){phase42.store(p);}
  ~Measure42(){
    if(phase==2){
      duration42.fetch_add(chrono::duration_cast<chrono::nanoseconds>(Clock::now()-start).count());
      step42.fetch_add(1);
    }
    phase42.store(0);
  }
};
struct Pipeline {''')
s=change(s,'else ll.step(tokens.data() + pos, n, omit);','else {Measure42 mark(1);ll.step(tokens.data() + pos, n, omit);}')
s=change(s,'ll.step(&id,1);','{Measure42 mark(2);ll.step(&id,1);}')
(d/'managed_pipe.hpp').write_text(s)
s=read('managed.cpp')+'''
extern "C" int phase_eh(){return phase42.load();}
extern "C" long long steps_eh(){return step42.load();}
extern "C" long long duration_eh(){return duration42.load();}
extern "C" unsigned long long key_eh(){return *fast->host;}
static unique_ptr<Speech> speech;
static VoskRecognizer* rec=nullptr;
extern "C" int init_speech(int on){
 try{
  if(rec){vosk_recognizer_free(rec);rec=nullptr;}
  if(!on){speech.reset();return 0;}
  if(!speech)speech=make_unique<Speech>("vosk-model-small-cn-0.22","command.pcm");
  rec=vosk_recognizer_new(speech->model,16000);return rec?0:-1;
 }catch(...){return -1;}
}
extern "C" const char* vosk_recognizer_result(VoskRecognizer*);
extern "C" int audio_eh(const char* data,int bytes,char* result){
 try{
  if(!rec||bytes<0||bytes%2)return -1;
  function<string()> fn=[=]()->string{
   if(!bytes)return vosk_recognizer_final_result(rec);
   int rc=vosk_recognizer_accept_waveform(rec,data,bytes);
   if(rc<0)return "";
   return rc?vosk_recognizer_result(rec):"{}";
  };
  auto s=dispatch("vosk",fn,2000).text;
  if(s.empty()||s.size()>8191)return -2;
  strcpy(result,s.c_str());return 0;
 }catch(...){return -3;}
}
'''
(d/'managed.cpp').write_text(s)

