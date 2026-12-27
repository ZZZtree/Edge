import os,pathlib
root=pathlib.Path(os.environ['R'])
f=root/'managed_pipe.hpp'
s=f.read_text()
a='    rt.register_model({"hand"'
assert a in s
s=s.replace(a,'''    auto py=[](const any& v){if(any_cast<int(*)()>(v)()!=0)throw runtime_error("vision callback failed");return Answer{};};
    rt.register_model({"world","cam-world",256*MiB,32*MiB,3,true,1},py);
    rt.register_model({"segment","cpu-mask",MiB,8*MiB,2,true,0},py);
'''+a)
f.write_text(s)
with (root/'managed.cpp').open('a') as out:out.write("""
extern "C" int submit_world(int seg,int (*cb)()){
 try{dispatch(seg?"segment":"world",cb,80);return 0;}
 catch(const exception& e){cerr<<e.what()<<endl;return -1;}
}
""")
