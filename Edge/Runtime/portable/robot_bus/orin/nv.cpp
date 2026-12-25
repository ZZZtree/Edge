#include <nvbufsurface.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>
#include <cstring>
#include <fstream>
#include <cassert>
#include <cstdio>
int main(){
 unsigned char depth[480000];
 std::ifstream src("cam0.bin",std::ios::binary);src.seekg(360000);assert(src.read((char*)depth,sizeof depth));
 int pair[2];assert(!socketpair(AF_UNIX,SOCK_SEQPACKET,0,pair));int pid=fork();assert(pid>=0);
 close(pair[!pid]);int sock=pair[!!pid];
 NvBufSurfaceMapParams mp{};NvBufSurface *b=nullptr;
 iovec io{&mp,sizeof mp};msghdr m{};alignas(cmsghdr) char c[CMSG_SPACE(sizeof(int))]={};m.msg_control=c;m.msg_controllen=sizeof c;m.msg_iov=&io;m.msg_iovlen=1;
 if(pid){
 NvBufSurfaceCreateParams p{};p.width=400;p.height=300;p.layout=NVBUF_LAYOUT_PITCH;p.memType=NVBUF_MEM_SURFACE_ARRAY;p.colorFormat=NVBUF_COLOR_FORMAT_RGBA;
 assert(!NvBufSurfaceCreate(&b,1,&p));assert(!NvBufSurfaceGetMapParams(b,0,&mp));
 }else{
 assert(recvmsg(sock,&m,0)==sizeof mp);auto h=CMSG_FIRSTHDR(&m);assert(h&&h->cmsg_type==SCM_RIGHTS);int f;memcpy(&f,CMSG_DATA(h),4);mp.fd=f;
 assert(!NvBufSurfaceImport(&b,&mp));}
 b->numFilled=1;assert(!NvBufSurfaceMap(b,0,0,NVBUF_MAP_READ_WRITE));if(!pid)assert(!NvBufSurfaceSyncForCpu(b,0,0));
 auto &s=b->surfaceList[0];assert(s.pitch>=1600);
 for(int j=0;j<300;j++){auto row=(char*)s.mappedAddr.addr[0]+s.pitch*j;
 if(pid)memcpy(row,depth+j*1600,1600);else assert(!memcmp(row,depth+j*1600,1600));}
 if(pid){
 assert(!NvBufSurfaceSyncForDevice(b,0,0));auto h=CMSG_FIRSTHDR(&m);h->cmsg_len=CMSG_LEN(4);h->cmsg_type=SCM_RIGHTS;h->cmsg_level=SOL_SOCKET;int f=mp.fd;memcpy(CMSG_DATA(h),&f,4);
 assert(sendmsg(sock,&m,0)==sizeof mp);int status;assert(waitpid(pid,&status,0)==pid&&status==0);puts("PASS NvBufSurface SCM_RIGHTS import 480000 bytes");}
 NvBufSurfaceUnMap(b,0,0);NvBufSurfaceDestroy(b);
}
