#include "runtime.hpp"
#include <mujoco/mujoco.h>
#include <sys/resource.h>
#include <cmath>
#include <fstream>
#include <iostream>
#include <iomanip>
#include <array>
using namespace std;
using namespace edge;
using Ms=chrono::milliseconds;
double sec(Time t){return chrono::duration<double>(t.time_since_epoch()).count();}
double ms(Time x,Time y){return 1000*(sec(x)-sec(y));}
void check(bool b){if(!b)throw runtime_error("CPU trial verification failed");}
constexpr int lanes=16, cycles=8, fg=10;
int main(int argc,char** argv){
  check(argc==2);
  string root=argv[1];
  mjModel* model=mj_loadModel((root+"/scene.mjb").c_str(),nullptr);
  check(model && fabs(model->opt.timestep-.001)<1e-9);
  int body=mj_name2id(model,mjOBJ_BODY,"payload");
  check(body>=0);
  vector<double> state(model->nq+model->nv+model->nu);
  ifstream file(root+"/robot.bin",ios::binary);
  check(bool(file.read((char*)state.data(),state.size()*sizeof(double))));
  vector<mjData*> data;
  Runtime rt(1ull<<30,512,Order::EDF);
  auto simulate=[&](int id,int steps){
    auto d=data[id];
    mj_resetData(model,d);
    mju_copy(d->qpos,state.data(),model->nq);
    mju_copy(d->qvel,state.data()+model->nq,model->nv);
    mju_copy(d->ctrl,state.data()+model->nq+model->nv,model->nu);
    for(int i=0;i<steps;++i) mj_step(model,d);
    for(int w=0;w<mjNWARNING;++w) check(!d->warning[w].number);
    return d->xpos[3*body+2]+d->qpos[0]+d->qvel[0];
  };
  for(int i=0;i<=lanes;i++){
    data.push_back(mj_makeData(model));
    check(data.back());
    string key=to_string(i);
    rt.register_model({key,key,0,1<<20,i==0?3:0,i==0,0},
      [&,i](const any&){return simulate(i,i==0?5:32);});
  }
  rt.start();
  double ref_fg=simulate(0,5),ref_bg=simulate(1,32);
  ofstream detail(root+"/cpu_jobs.csv"),summary(root+"/cpu.csv");
  detail<<"trial,kind,at,wait_ms,compute_ms,latency_ms\n";
  summary<<"trial,rep,mode,start,end,context_switches,cpu_s,leases,peak_workers\n";
  detail<<fixed<<setprecision(6);summary<<fixed<<setprecision(6);
  int trial=0;
  const string modes[]={"dedicated","pool4","reserve4","reserve8"};
  const int orders[4][4]={{0,1,3,2},{1,2,0,3},{2,3,1,0},{3,0,2,1}};
  for(int rep=-1;rep<8;rep++)for(int idx:orders[(rep+4)%4]){
    Capacity c;
    c.cpu=idx==3?8:4;
    c.reserve_cpu=idx>=2?1:0;
    rt.configure_pool(idx!=0,c);
    struct Work{int lane,at; Ticket ticket;};
    vector<Work> work;
    auto start=Clock::now()+Ms(30);
    auto post=[&](int id,int at){
      Options opt;
      opt.release=start+Ms(at);
      opt.deadline=opt.release+Ms(id?200:10);
      work.push_back({id,at,rt.submit_async(to_string(id),0,opt)});
    };
    for(int cycle=0;cycle<cycles;cycle++){
      for(int i=1;i<=lanes;i++) post(i,100*cycle);
      for(int i=0;i<fg;i++) post(0,100*cycle+2+i*10);
    }
    this_thread::sleep_until(start-Ms(2));
    rusage a,b;
    getrusage(RUSAGE_SELF,&a);
    vector<Result> results;
    for(auto& w:work) results.push_back(w.ticket.result.get());
    getrusage(RUSAGE_SELF,&b);
    Time end=start;
    for(size_t i=0;i<work.size();i++){
      auto& w=work[i];auto& x=results[i];
      check(x.status==Status::Completed && abs(any_cast<double>(x.value)-(w.lane?ref_bg:ref_fg))<1e-10);
      end=max(end,x.ended);
      Time at=start+Ms(w.at);
      if(rep>=0)detail<<trial<<','<<(w.lane?"bg":"fg")<<','<<w.at<<','<<ms(x.started,at)<<','<<ms(x.ended,x.started)<<','<<ms(x.ended,at)<<'\n';
    }
    auto p=rt.pool_stats();
    check(p.granted==p.returned && p.granted==(idx?work.size():0));
    auto seconds=[](timeval v){return v.tv_sec+v.tv_usec*1e-6;};
    if(rep>=0){
      summary<<trial++<<','<<rep<<','<<modes[idx]<<','<<sec(start)<<','<<sec(end)<<','
        <<(b.ru_nvcsw+b.ru_nivcsw-a.ru_nvcsw-a.ru_nivcsw)<<','
        <<seconds(b.ru_stime)+seconds(b.ru_utime)-seconds(a.ru_stime)-seconds(a.ru_utime)<<','
        <<p.granted<<','<<p.peak.cpu<<endl;
      detail.flush();
    }
  }
  rt.stop();
  for(auto d:data)mj_deleteData(d);
  mj_deleteModel(model);
  cout<<"PASS 32 CPU trials, deterministic replay\n";
}
