from pathlib import Path
d=Path(__file__).resolve().parent
src=d.parent/'lane42'
def patch(name,pairs):
 s=(src/name).read_text()
 for a,b in pairs:
  assert s.count(a)==1,a
  s=s.replace(a,b)
 (d/name).write_text(s)
patch('managed_pipe.hpp',[('    rt.start();','    if(!getenv("EH43_DIRECT"))rt.start();')])
patch('managed.cpp',[
 ('static int mode;', 'static int mode;static bool plain_reuse=false;\nextern "C" void direct43(int reuse){mode=0;plain_reuse=reuse;p->reset();}'),
 ('auto s=dispatch("vosk",fn,2000).text;', 'auto s=mode?dispatch("vosk",fn,2000).text:fn();'),
 ("Request q{{mode==2?'o'", "Request q{{(mode==2||plain_reuse)?'o'"),
 ('auto scratch=p->io.take(4096);\n if(!scratch)return -5;', 'auto scratch=mode?p->io.take(4096):Arena::Lease{};\n if(mode&&!scratch)return -5;int temporary[1024];'),
 ('auto* v=reinterpret_cast<int*>(scratch->data);','auto* v=mode?reinterpret_cast<int*>(scratch->data):temporary;'),
 ('   if(!stop->load())','   if(!stop||!stop->load())'),
 ('if(mode)dispatch("yolox"', 'if(mode)dispatch("yolox"')
])
patch('managed.py',[('libeh42.so','libeh43.so')])

