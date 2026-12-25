#include "trt.hpp"
#include "runtime.hpp"
constexpr size_t MB=1ull<<20;
constexpr int n=8,bursts=6;
constexpr size_t chunk=32*MB;
struct Client{
  cudaStream_t stream;
  unsigned char* test;
  Client(){cu(cudaStreamCreateWithFlags(&stream,cudaStreamNonBlocking));cu(cudaMallocHost(&test,1));}
  ~Client(){cudaStreamDestroy(stream);cudaFreeHost(test);}
};
int main(int argc,char** argv){
  check(argc==2,"output dir");
  string path=argv[1];
  ofstream jobs(path+"/gpu_jobs.csv"),stats(path+"/gpu.csv");
  stats<<"trial,rep,mode,start,end,peak_scratch,peak_gpu,peak_allocated,leases,yields\n";
  jobs<<"trial,kind,at,wait_ms,service_ms,latency_ms\n";
  stats<<fixed<<setprecision(6);jobs<<fixed<<setprecision(6);
  Pinned buf(4*MB);Arena storage(buf.ptr,4*MB);
  Net vision("vision.plan",storage);
  for(int i=0;i<10;i++)vision.run();
  vision.capture();
  auto ref=vision.run(true);
  unique_ptr<Arena> scratch;
  Client client[n];
  atomic<int> live{0},peak{0},yields{0};
  int policy=0;
  edge::Runtime rt(4096*MB,256,edge::Order::EDF);
  rt.register_model({"vision","camera",192*MB,4*MB,2,true,1},[&](const any&){
    check(vision.run(true)==ref,"YOLOX output changed");return true;
  });
  for(int i=0;i<n;i++){
    string name=to_string(i);
    rt.register_model({name,name,0,chunk,0,false,1},[&,i](const any&){
      auto& user=client[i];
      unsigned char* ptr;
      Arena::Lease block;
      if(scratch){
        block=scratch->take(chunk);
        check(bool(block),"GPU pool full");
        ptr=block->data;
      }else cu(cudaMalloc(&ptr,chunk));
      int count=++live, old=peak.load();
      while(old<count && !peak.compare_exchange_weak(old,count)){}
      cu(cudaMemsetAsync(ptr,13+i,chunk/2,user.stream));
      // 512 MiB of offered copy payload per client per burst.
      for(int j=0;j<32;j++) {
        cu(cudaMemcpyAsync(ptr+chunk/2,ptr,chunk/2,cudaMemcpyDeviceToDevice,user.stream));
        if(policy>=4 && (j+1)%4==0 && j<31) {
          cu(cudaStreamSynchronize(user.stream));
          if(policy==5 && rt.yield_to_foreground(chrono::microseconds(0),Ms(8))) ++yields;
        }
      }
      cu(cudaMemcpyAsync(user.test,ptr+chunk-1,1,cudaMemcpyDeviceToHost,user.stream));
      cu(cudaStreamSynchronize(user.stream));
      check(*user.test==13+i,"GPU result mismatch");
      --live;
      if(block)block.reset();else cu(cudaFree(ptr));
      return true;
    });
  }
  rt.start();
  const string name[]={"wide","slots","bytes","arena","sync4","yield4"};
  const int order[6]={0,1,5,2,4,3};
  int trial=0;
  for(int rep=-1;rep<6;rep++)for(int base_mode:order){
    int mode=(base_mode+rep+6)%6;
    policy=mode;
    yields=0;
    edge::Capacity cap;
    cap.cpu=n+1;cap.gpu=(mode==1?3:n+1);
    cap.reserve_bytes=4*MB;
    cap.scratch=cap.reserve_bytes+(mode>=2?2:n)*chunk;
    rt.configure_pool(true,cap);
    peak=0;
    void* base=nullptr;
    if(mode>=3){
      cu(cudaMalloc(&base,2*chunk));
      scratch=make_unique<Arena>(base,2*chunk);
    }
    struct Job {bool fg;int at;edge::Ticket ticket;};
    vector<Job> batch;
    auto start=Clock::now()+Ms(35);
    auto post=[&](int at,int id){
      edge::Options o;o.release=start+Ms(at);o.deadline=o.release+Ms(id<0?33:198);
      batch.push_back({id<0,at,rt.submit_async(id<0?"vision":to_string(id),0,o)});
    };
    for(int j=0;j<bursts;j++){
      for(int k=0;k<n;k++)post(j*198,k);
      for(int k=0;k<6;k++)post(j*198+3+k*33,-1);
    }
    Time end=start;
    for(auto& j:batch){
      auto r=j.ticket.result.get();
      check(r.status==edge::Status::Completed,"dropped GPU work");
      end=max(end,r.ended);
      if(rep>=0)jobs<<trial<<','<<(j.fg?"vision":"copy")<<','<<j.at<<','
         <<diff(r.started,start+Ms(j.at))<<','<<diff(r.ended,r.started)<<','<<diff(r.ended,start+Ms(j.at))<<'\n';
    }
    auto snap=rt.pool_stats();
    check(!live && snap.granted==snap.returned && snap.returned==batch.size(),"GPU lifetime");
    if(scratch){
      check(!scratch->snapshot().used,"GPU pool leak");scratch.reset();cu(cudaFree(base));
    }
    if(rep>=0){
      stats<<trial++<<','<<rep<<','<<name[mode]<<','<<chrono::duration<double>(start.time_since_epoch()).count()
       <<','<<chrono::duration<double>(end.time_since_epoch()).count()<<','<<snap.peak.bytes/MB<<','<<snap.peak.gpu
       <<','<<(mode>=3?64:peak.load()*32)<<','<<snap.returned<<','<<yields.load()<<endl;
      jobs.flush();
    }
  }
  rt.stop();cout<<"PASS GPU admission trials\n";
}
