set -eu
cd "$(dirname "$0")"
sed 's/libpressure.so/libspeechbench.so/' pressure_manager.py > speechmanager.py
sed "s/mode==2?'o'/(mode==2||mode==4)?'o'/;s/mode==3?512:0/mode==3?512:mode==4?-1:0/" pressure.cpp > speechbench.cpp
cat >>speechbench.cpp <<'EOF'
extern "C" const char* vosk_recognizer_result(VoskRecognizer*);
static VoskRecognizer* rec=nullptr;
extern "C" int stream_reset(int on){
 if(rec)vosk_recognizer_free(rec);
 rec=on?vosk_recognizer_new(speech->model,16000):nullptr;
 return on&&!rec?-1:0;
}
extern "C" int stream_feed(const char* data,int bytes,char* result){
 try{
 function<string()> fn=[=]()->string{
 int rc=vosk_recognizer_accept_waveform(rec,data,bytes);
 if(rc<0)return "";
 if(rc)return vosk_recognizer_result(rec);
 return "{}";
 };
 string s=mode?dispatch("vosk",fn,2000).text:fn();
 if(s.empty()||s.size()>2047)return -1;
 strcpy(result,s.c_str());return 0;
 }catch(...){return -2;}
}
EOF
{ echo 'set -eu'; tail -4 pressure_build.sh | sed 's/pressure/speechbench/g'; } > speechcompile.sh
cd ..
bash rc365/speechcompile.sh
