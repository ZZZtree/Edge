#include "history.hpp"
#include <cassert>
#include <thread>
using namespace std::chrono;
int main(){
 using H=harness::History<int,3>;using S=H::Status;
 H h;int v=-1;int64_t t=-1;
 auto get=[&](int target,int age=0){return h.previous(target,age,steady_clock::now(),v,t);};
 assert(get(0)==S::timeout);
 assert(h.push(100,1)&&h.push(200,2)&&h.push(301,3));
 assert(!h.push(301,9)&&!h.push(201,8));
 assert(get(199,99)==S::matched&&t==100&&v==1);
 assert(get(199,98)==S::too_old);
 assert(get(200)==S::matched&&v==2);
 assert(h.push(400,4)&&get(100)==S::expired);
 assert(get(350,49)==S::matched&&v==3);
 std::thread producer([&]{std::this_thread::sleep_for(milliseconds(3));h.push(500,5);});
 assert(h.previous(500,0,steady_clock::now()+seconds(1),v,t)==S::matched&&v==5);
 producer.join();h.close();
 assert(get(501)==S::closed&&!h.push(501,6));
 assert(get(500)==S::matched);
}
