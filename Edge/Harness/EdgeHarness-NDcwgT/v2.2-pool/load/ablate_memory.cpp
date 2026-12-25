#include "trt.hpp"
#include <pthread.h>
#include <cstring>
constexpr size_t MB=1ull<<20;
constexpr int rounds=24;
struct Record {int bytes;double acquire,transfer,release,total;};
struct User {
  cudaStream_t stream;
  unsigned char *src,*dst;
  vector<Record> samples;
  User(){
    cu(cudaStreamCreateWithFlags(&stream,cudaStreamNonBlocking));
    cu(cudaMalloc(&src,8*MB));cu(cudaMalloc(&dst,8*MB));
    cu(cudaMemsetAsync(src,197,8*MB,stream));
    cu(cudaStreamSynchronize(stream));
    samples.reserve(rounds);
  }
  ~User(){cudaFree(src);cudaFree(dst);cudaStreamDestroy(stream);}
};
unsigned char* allocate(int kind,size_t bytes){
  unsigned char* ptr=nullptr;
  if(kind==0) ptr=new unsigned char[bytes];
  if(kind==1) cu(cudaMallocHost(&ptr,bytes));
  if(kind==2) cu(cudaMalloc(&ptr,bytes));
  check(ptr,"memory allocation");return ptr;
}
void give(int kind,unsigned char* ptr){
  if(kind==0) delete[] ptr;
  else if(kind==1) cu(cudaFreeHost(ptr));
  else cu(cudaFree(ptr));
}
int main(int argc,char** argv){
  check(argc==2,"output dir");
  ofstream csv(string(argv[1])+"/allocation.csv");
  csv<<"kind,threads,rep,pooled,setup_ms,wall_ms,thread,item,mib,acquire_ms,transfer_ms,free_ms,total_ms\n";
  csv<<fixed<<setprecision(7);
  User users[4];
  const char* names[]={"heap","pinned","device"};
  for(int kind=0;kind<3;kind++) for(int n:{1,4}) for(int rep=-1;rep<6;rep++)for(int half=0;half<2;half++){
    bool pooled=half^(rep&1);
    size_t cap=n*8*MB;
    auto a=Clock::now();
    auto base=pooled?allocate(kind,cap+255):nullptr;
    unique_ptr<Arena> pool;
    if(pooled)pool=make_unique<Arena>(reinterpret_cast<void*>((reinterpret_cast<uintptr_t>(base)+255) & ~uintptr_t(255)),cap);
    double setup=diff(Clock::now(),a);
    vector<thread> threads;
    pthread_barrier_t ready;
    pthread_barrier_init(&ready,nullptr,n+1);
    for(int i=0;i<n;i++)threads.emplace_back([&,i]{
      auto& user=users[i];user.samples.clear();
      cu(cudaSetDevice(0));
      pthread_barrier_wait(&ready);
      for(int j=0;j<rounds;j++){
        int m=array<int,3>{1,4,8}[j%3];
        size_t bytes=m*MB;
        pthread_barrier_wait(&ready);
        auto t0=Clock::now();
        Arena::Lease lease;
        if(pooled){lease=pool->take(bytes);check(bool(lease),"pool exhausted");}
        auto ptr=pooled?lease->data:allocate(kind,bytes);
        auto t1=Clock::now();
        // Every variant moves exactly the same payload from device to scratch and back.
        cu(cudaMemcpyAsync(ptr,user.src,bytes,kind==2?cudaMemcpyDeviceToDevice:cudaMemcpyDeviceToHost,user.stream));
        cu(cudaMemcpyAsync(user.dst,ptr,bytes,kind==2?cudaMemcpyDeviceToDevice:cudaMemcpyHostToDevice,user.stream));
        cu(cudaStreamSynchronize(user.stream));
        auto t2=Clock::now();
        if(pooled) lease.reset(); else give(kind,ptr);
        auto t3=Clock::now();
        user.samples.push_back({m,diff(t1,t0),diff(t2,t1),diff(t3,t2),diff(t3,t0)});
        pthread_barrier_wait(&ready);
      }
    });
    pthread_barrier_wait(&ready);
    auto start=Clock::now();
    for(int j=0;j<rounds;j++){pthread_barrier_wait(&ready);pthread_barrier_wait(&ready);}
    double wall=diff(Clock::now(),start);
    for(auto& t:threads)t.join();
    pthread_barrier_destroy(&ready);
    if(pooled){
      auto s=pool->snapshot();
      check(!s.used && s.largest_free==cap && s.allocations==size_t(n*rounds) && s.allocations==s.releases,"arena lifetime");
      pool.reset();give(kind,base);
    }
    for(int i=0;i<n;i++){
      vector<unsigned char> result(8*MB);
      cu(cudaMemcpy(result.data(),users[i].dst,result.size(),cudaMemcpyDeviceToHost));
      check(all_of(result.begin(),result.end(),[](auto x){return x==197;}),"payload");
      if(rep>=0)for(int j=0;j<rounds;j++){
        auto r=users[i].samples[j];
        csv<<names[kind]<<','<<n<<','<<rep<<','<<pooled<<','<<setup<<','<<wall<<','<<i<<','<<j<<','
           <<r.bytes<<','<<r.acquire<<','<<r.transfer<<','<<r.release<<','<<r.total<<'\n';
      }
    }
    csv.flush();
  }
  cout<<"PASS allocation and transfer trials\n";
}
