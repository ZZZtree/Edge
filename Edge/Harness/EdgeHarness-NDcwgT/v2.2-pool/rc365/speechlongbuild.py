from pathlib import Path
def derive(src,dst,pairs):
 s=Path(src).read_text()
 for a,b in pairs:
  assert a in s,a
  s=s.replace(a,b)
 Path(dst).write_text(s)
derive('speechbench.cpp','speechlong.cpp',[('int rc=vosk_recognizer_accept_waveform','if(!bytes)return vosk_recognizer_final_result(rec);\n int rc=vosk_recognizer_accept_waveform')])
derive('speechmanager.py','longmanager.py',[('libspeechbench','libspeechlong')])
derive('speechcompile.sh','longcompile.sh',[('speechbench','speechlong')])
derive('speechshort.py','speechlong.py',[
 ('speechmanager','longmanager'),('stream.wav','long.wav'),('102400,b\'\\0\')*2','102400,b\'\\0\')*10'),('range(192)','range(960)'),('range(640)','range(3200)'),('range(128)','range(640)'),('6.4','32.0'),('goals*2','goals*10'),('voice.jsonl','long.jsonl'),('FABCDEEDCBAF','EG'),('E=(2,40)','G=(2,40),E=(2,40)'),('  for i in range(0,len(audio)','  active=False;quiet=0\n  for i in range(0,len(audio)'),
 ('   z=clock();pack','''   if code=='G':
    rms=np.mean(np.frombuffer(data,dtype='<i2').astype(float)**2)**.5
    if rms>75:active=True;quiet=0
    elif active:quiet+=1
    if json.loads(buf.value).get('text'):active=False;quiet=0
    elif active and quiet>=10:
     assert x.lib.stream_feed(b'',0,buf)==0
     assert x.lib.stream_reset(1)==0
     active=False;quiet=0
   z=clock();pack''')])
