#include "broadcast.hpp"
#include <atomic>
#include <sched.h>
void cores(int first,int last){
 if(!getenv("PARTITION"))return;
 cpu_set_t set; CPU_ZERO(&set);
 for(int i=first;i<=last;++i)CPU_SET(i,&set);
 if(sched_setaffinity(0,sizeof(set),&set))abort();
}

std::atomic<int> missing{},aligned{};

#include <algorithm>
#include <chrono>
#include <thread>
#include <vector>
#include <string>
#include <iostream>
#include <cstring>
#include <memory>
#include <cassert>
#include <sys/resource.h>
using namespace std;
using namespace chrono;
using namespace harness;
using Clock=steady_clock;
using Stamp=Clock::time_point;
constexpr size_t R=3, Bytes=800*540*3;
struct Sample {uint32_t id;float v[6];};
struct Block {Stamp due;uint64_t seq;int n;Sample data[48];};
// Timestamp-indexed snapshot window, one publisher and concurrent readers.
struct Window {
 std::mutex lock;
 std::condition_variable changed;
 Block entries[256]{};
 std::atomic<int> waits{},invalid{};
 void push(const Block& b){
   {std::lock_guard<std::mutex> g(lock);entries[(b.seq/b.n)%256]=b;}
   changed.notify_all();
 }
 bool get(uint64_t tick,Stamp target,Stamp deadline){
   std::unique_lock<std::mutex> g(lock);
   auto& b=entries[tick%256];
   auto ready=[&]{return b.n>0 && b.due==target;};
   if(!ready()){
     ++waits;
     if(!changed.wait_until(g,deadline,ready))return false;
   }
   if(b.seq!=tick*b.n || b.data[b.n-1].id!=unsigned(b.n-1)){
     ++invalid;return false;
   }
   return true;
 }
} snapshots;
struct Image {Stamp due;uint64_t seq;array<unsigned char,Bytes> data;};
struct Stats{
 vector<double> age;
 uint64_t count=0,gaps=0,expected=0,bad=0,hash=0;
 void check(uint64_t seq,Stamp due,int n){
   if(seq!=expected)++gaps;
   expected=seq+n;count+=n;
   age.push_back(duration<double,milli>(Clock::now()-due).count());
 }
 void operator()(const Block& b){
   for(int k=0;k<b.n;++k){
     auto &s=b.data[k];bad+=s.id!=(b.seq+k)%channels;
     for(int j=0;j<6;j++)bad+=s.v[j]!=float((b.seq+k)*6+j);
   }
   if(primary)snapshots.push(b);
   check(b.seq,b.due,b.n);
 }
 int channels=0; bool primary=false;
 void operator()(const Image& f){
   for(size_t k=0;k<Bytes;k+=4096){bad+=f.data[k]!=uint8_t(f.seq);hash+=f.data[k];}
   bad+=f.data.back()!=uint8_t(f.seq);
   if(primary){
     auto k=f.seq*1000/60;
     auto target=f.due.time_since_epoch().count()-(f.seq*1000000000LL/60)%1000000;
     if(snapshots.get(k,Stamp(nanoseconds(target)),f.due+microseconds(900)))++aligned;else ++missing;
   }
   check(f.seq,f.due,1);
 }
};
template<class T,size_t C> struct Stream{
 using Shared=Broadcast<T,C,R>;
 using Single=Broadcast<T,C,1>;
 unique_ptr<Shared> ring;
 array<unique_ptr<Single>,R> queues;
 array<Stats,R> stats;
 vector<thread> workers;
 bool share;
 uint64_t copied=0;
 Stream(bool shared,int channels,int ticks):share(shared){
   if(share)ring=make_unique<Shared>();
   else for(auto &q:queues)q=make_unique<Single>();
   for(auto &s:stats){s.channels=channels;s.age.reserve(ticks);}
   stats[0].primary=true;launch<0>();launch<1>();launch<2>();
 }
 template<size_t I> void launch(){
   workers.emplace_back([this]{
    if(share)ring->template drain<I>(ref(stats[I]));
    else queues[I]->template drain<0>(ref(stats[I]));
   });
 }
 template<class Fill> void write(Fill fill,T& tmp){
   if(share)ring->publish(fill);
   else{
     fill(tmp);
     for(auto &q:queues)q->publish([&](T& x){x=tmp;copied+=sizeof(T);});
   }
 }
 void finish(){
   if(share)ring->close();else for(auto &q:queues)q->close();
   for(auto &t:workers)t.join();
 }
 bool report(string name,uint64_t expected,double budget){
   uint64_t lost=0,peak=0,bad=0,gaps=0,count=0;
   auto add=[&](auto &q){lost+=q->rejected;peak=max(peak,q->peak);};
   if(share)add(ring);else for(auto &q:queues)add(q);
   vector<double> a;
   for(auto &s:stats){
     a.insert(a.end(),s.age.begin(),s.age.end());
     bad+=s.bad;gaps+=s.gaps;count+=s.count;
   }
   sort(a.begin(),a.end());
   auto p=[&](double q){return a.empty()?-1.:a[size_t(q*(a.size()-1))];};
   cout<<name<<','<<count<<','<<expected*R<<','<<lost<<','<<gaps<<','<<bad<<','<<peak<<','<<copied<<','<<p(.5)<<','<<p(.99)<<','<<p(.999)<<','<<p(1)<<','<<100.*(a.end()-upper_bound(a.begin(),a.end(),budget))/max<size_t>(1,a.size())<<endl;
   return count==expected*R&&!bad&&!gaps&&!lost;
 }
};
using Frames=Stream<Image,8>;
using Sensors=Stream<Block,512>;
double cpu(){return double(clock())/CLOCKS_PER_SEC;}
int main(int argc,char**argv){
 if(argc!=6)return 2;
 string mode=argv[1];int sec=stoi(argv[2]),cams=stoi(argv[3]),hz=stoi(argv[4]),channels=stoi(argv[5]);
 if((mode!="copy"&&mode!="share"&&mode!="single")||sec<1||sec>60||cams<1||cams>4||hz<1||hz>120||channels<1||channels>48)return 2;
 bool share=mode!="copy",batch=mode!="single";
 cores(0,3);
 Sensors sensors(true,channels,sec*1000*(batch?1:channels));
 cores(4,7);
 vector<unique_ptr<Frames>> streams;
 vector<unique_ptr<Image>> scratch;
 for(int c=0;c<cams;c++){
   streams.emplace_back(make_unique<Frames>(share,0,sec*hz));
   scratch.emplace_back(make_unique<Image>());
 }
 vector<thread> prod;
 static_assert(Clock::period::den==1000000000 && Clock::period::num==1);
 if(hz!=60||!batch)return 2;
 cout<<"READY"<<endl;
 long long ns;if(!(cin>>ns))return 2;
 Stamp start{nanoseconds(ns)};
 for(int c=0;c<cams;c++)prod.emplace_back([&,c]{
   for(int i=0;i<sec*hz;i++){
     auto due=start+nanoseconds(i*1000000000LL/hz);
     this_thread::sleep_until(due);
     streams[c]->write([&](Image& x){x.seq=i;x.due=due;memset(x.data.data(),uint8_t(i),Bytes);},*scratch[c]);
   }
   streams[c]->finish();
 });
 cores(0,3);this_thread::sleep_until(start-milliseconds(5));
 rusage a{},b{};getrusage(RUSAGE_SELF,&a);double t=cpu();
 Block tmp{};
 for(int i=0;i<sec*1000;i++){
   auto due=start+milliseconds(i);
   this_thread::sleep_until(due);
   int n=batch?channels:1;
   for(int k=0;k<channels;k+=n)sensors.write([&](Block& x){
     x.seq=uint64_t(i)*channels+k;x.n=n;x.due=due;
     for(int j=0;j<n;j++){
       x.data[j].id=k+j;
       for(int l=0;l<6;l++)x.data[j].v[l]=float((x.seq+j)*6+l);
     }
   },tmp);
 }
 sensors.finish();for(auto &p:prod)p.join();
 double wall=duration<double>(Clock::now()-start).count(),used=cpu()-t;
 getrusage(RUSAGE_SELF,&b);
 cout<<"system,"<<wall<<','<<used<<','<<used/wall<<','<<b.ru_maxrss/1024.<<','<<b.ru_nvcsw-a.ru_nvcsw<<','<<b.ru_nivcsw-a.ru_nivcsw<<','<<1+R+cams*(R+1)<<endl;
 cout<<"sync,"<<ns<<","<<aligned<<","<<missing<<','<<snapshots.waits<<','<<snapshots.invalid<<endl;
 bool ok=sensors.report("sensors",sec*1000*channels,1);
 for(int i=0;i<cams;i++)ok&=streams[i]->report("cam"+to_string(i),sec*hz,1000./hz);
 return ok?0:3;
}
