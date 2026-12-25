#include <cuda_runtime.h>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <cstdint>
#define CK(x) do{auto e=(x);if(e!=cudaSuccess){fprintf(stderr,"%s\n",cudaGetErrorString(e));abort();}}while(0)
__global__ void work(float *p,const unsigned char *input,int n,int loops){
 int i=blockIdx.x*blockDim.x+threadIdx.x;
 if(i>=n)return;
 float v=input[i%691200]*.001f;
 for(int j=0;j<loops;j++) v=fmaf(v,.99999f,.000001f);
 p[i]=v;
}
static cudaStream_t streams[2];
static unsigned char* host,*mapped;
static float* pool;static cudaEvent_t a,b;static float last;extern "C" float timing(){return last;}
static size_t slot=3*691200;
extern "C" void startgpu(int slots,int mode){
 CK(cudaEventCreate(&a));CK(cudaEventCreate(&b));int low,high;CK(cudaDeviceGetStreamPriorityRange(&low,&high));
 CK(cudaStreamCreateWithPriority(streams,cudaStreamNonBlocking,high));
 CK(cudaStreamCreateWithPriority(streams+1,cudaStreamNonBlocking,low));
 CK(cudaHostAlloc(&host,slot*slots,cudaHostAllocMapped));
 CK(cudaHostGetDevicePointer(&mapped,host,0));
 memset(host,0,slot*slots);
 if(mode)CK(cudaMalloc(&pool,4*1024*1024));
}
extern "C" void frame(int id,int value){memset(host+slot*id,value,slot);}
extern "C" void duplicate(int dst,int src){memcpy(host+slot*dst,host+slot*src,slot);}
extern "C" void run(int id,int loops,int count,int bg){
 float *buf=pool;
 if(!buf)CK(cudaMalloc(&buf,4*1024*1024));
 auto st=streams[bg];CK(cudaEventRecord(a,st));
 for(int i=0;i<count;i++)work<<<4096,256,0,st>>>(buf,mapped+slot*id+691200*(i%3),1048576,loops);
 CK(cudaEventRecord(b,st));CK(cudaEventSynchronize(b));CK(cudaEventElapsedTime(&last,a,b));
 if(!pool)CK(cudaFree(buf));
}
extern "C" void* reserve(int mb){void *p;CK(cudaMalloc(&p,mb<<20));CK(cudaMemset(p,0,mb<<20));return p;}
extern "C" void release(void* p){CK(cudaFree(p));}
extern "C" size_t freegpu(){size_t f,t;CK(cudaMemGetInfo(&f,&t));return f;}

