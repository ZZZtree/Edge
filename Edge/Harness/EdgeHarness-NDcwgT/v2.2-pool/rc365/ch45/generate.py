from pathlib import Path
d=Path(__file__).resolve().parent
src=d.parent/'op44'
def generate(name,a,b):
 s=(src/name).read_text()
 assert s.count(a)==1
 (d/name).write_text(s.replace(a,b))
generate('managed.py','libeh44.so','libeh45.so')
generate('managed.cpp','q.state_only=(mask&2)!=0;', '''q.state_only=(mask&2)!=0;
 int chunk=mask>>8;
 if(chunk>0)q.choose_block=[chunk](int,int){return chunk;};''')

