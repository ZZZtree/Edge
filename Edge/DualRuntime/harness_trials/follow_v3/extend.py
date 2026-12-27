import os,pathlib,runpy
p=pathlib.Path(os.environ["R"])
runpy.run_path(str(p.parent/'scheduleAB/extend.py'))
f=p/'managed.cpp'
s=f.read_text()
a='rec=vosk_recognizer_new(speech->model,16000);'
assert a in s
f.write_text('extern "C" void* vosk_recognizer_new_grm(void*,float,const char*);\n'+s.replace(a,'''const char* g=getenv("FOLLOW_WORDS");
  rec=g?static_cast<VoskRecognizer*>(vosk_recognizer_new_grm(speech->model,16000,g)):vosk_recognizer_new(speech->model,16000);'''))

h=p/'live_runtime.hpp'
s=h.read_text()
assert '  Runtime(Bytes' in s
h.write_text(s.replace('  Runtime(Bytes','  void set_order(Order o){std::lock_guard<std::mutex> lock(mu); order=o;}\n  Runtime(Bytes'))
h=p/'managed_pipe.hpp'
s=h.read_text()
assert '    auto guard = [&] {' in s
h.write_text('static std::atomic<int> coop{1};\n'.join(s.split('constexpr size_t MiB',1)) if False else s.replace('constexpr size_t MiB','static std::atomic<int> coop{1};\nconstexpr size_t MiB').replace('    auto guard = [&] {','    auto guard = [&] { if(!coop.load())return;'))
with f.open('a') as out:
    out.write('''
extern "C" void duplex_config(int order,int yield){
 p->rt.set_order(order==0?edge::Order::FIFO:order==1?edge::Order::Priority:edge::Order::EDF);
 coop.store(yield);
}
''')

