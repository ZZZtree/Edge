#include <cuda_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <chrono>
#include <vector>
#include <algorithm>
#define CK(x) do{auto err=(x);if(err){fprintf(stderr,"%s %d\n",cudaGetErrorString(err),__LINE__);exit(1);}}while(0)
using B=unsigned char;
constexpr int N=800*540,K=20;
__global__ void convert(B* rgb,float* dst){
 int i=threadIdx.x+blockIdx.x*blockDim.x;
 if(i<N)for(int j=0;j<3;j++)dst[j*N+i]=rgb[3*i+j]/255.f;
}
B* host;
void bench(int n,int async,int round){
 std::vector<B*> gpu(n);std::vector<float*> dst(n);
 cudaStream_t a,b; CK(cudaStreamCreateWithFlags(&a,cudaStreamNonBlocking));CK(cudaStreamCreateWithFlags(&b,cudaStreamNonBlocking));
 cudaEvent_t ready[K],done[K];
 for(int j=0;j<n;j++){
 CK(cudaMalloc(&gpu[j],N*3));CK(cudaMalloc(&dst[j],12*N));
 CK(cudaEventCreateWithFlags(&ready[j],cudaEventDisableTiming));CK(cudaEventCreateWithFlags(&done[j],cudaEventDisableTiming));}
 for(int rep=0;rep<21;rep++){
 auto t=std::chrono::steady_clock::now();
 for(int i=0;i<K;i++){
 int j=i%n;
 if(i>=n)CK(cudaStreamWaitEvent(a,done[j]));
 CK(cudaMemcpyAsync(gpu[j],host+3*N*i,N*3,cudaMemcpyHostToDevice,a));
 CK(cudaEventRecord(ready[j],a));
 auto s=async?b:a;
 CK(cudaStreamWaitEvent(s,ready[j]));
 convert<<<(N+255)/256,256,0,s>>>(gpu[j],dst[j]);CK(cudaGetLastError());
 CK(cudaEventRecord(done[j],s));}
 CK(cudaStreamSynchronize(async?b:a));
 double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t).count();
 if(rep)printf("%d,%d,%d,%d,%.6f\n",round,n,async,n*15*N,ms);
 }
 std::vector<float> check(3*N);
 for(int j=0;j<n;j++){
 CK(cudaMemcpy(check.data(),dst[j],12*N,cudaMemcpyDeviceToHost));
 for(int i=0;i<N;i+=103)for(int ch=0;ch<3;ch++)if(fabs(check[ch*N+i]-host[((K-n+j)*N+i)*3+ch]/255.f)>1e-5)exit(3);
 CK(cudaFree(gpu[j]));CK(cudaFree(dst[j]));CK(cudaEventDestroy(ready[j]));CK(cudaEventDestroy(done[j]));}
 CK(cudaStreamDestroy(a));CK(cudaStreamDestroy(b));
}
int main(){
 CK(cudaMallocHost(&host,K*N*3));for(int i=0;i<K*N*3;i++)host[i]=(i*7)%251;
 for(int i=0;i<2;i++){bench(i?2:20,i,i);bench(1,0,i);bench(i?20:2,!i,i);}
 CK(cudaFreeHost(host));fprintf(stderr,"PASS\n");
}
