import os,pathlib,runpy
p=pathlib.Path(os.environ["R"])
runpy.run_path(str(p.parent/'scheduleAB/extend.py'))
f=p/'managed.cpp'
s=f.read_text()
a='rec=vosk_recognizer_new(speech->model,16000);'
assert a in s
f.write_text('extern "C" void* vosk_recognizer_new_grm(void*,float,const char*);\n'+s.replace(a,'''const char* g=getenv("FOLLOW_WORDS");
  rec=g?static_cast<VoskRecognizer*>(vosk_recognizer_new_grm(speech->model,16000,g)):vosk_recognizer_new(speech->model,16000);'''))

