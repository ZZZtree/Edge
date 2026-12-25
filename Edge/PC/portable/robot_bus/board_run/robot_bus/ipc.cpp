#include <bits/stdc++.h>
#include <fcntl.h>
#include <sys/epoll.h>
#include <sys/eventfd.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/wait.h>
using namespace std;
constexpr int N = 840000, K = 360;
using Frame = array<unsigned char, N>;
struct Ring {
  alignas(64) atomic<int> w{0};
  alignas(64) atomic<int> r{0};
  Frame data[4];
};
static_assert(atomic<int>::is_always_lock_free);
long ns() {
  timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec * 1000000000L + t.tv_nsec;
}
void check(bool b) {
  if (!b) {
    perror("test");
    abort();
  }
}
void pass(int s, int *fds, bool tx) {
  char x = 0;
  iovec i{&x, 1};
  alignas(cmsghdr) char buf[CMSG_SPACE(sizeof(int) * 2)] = {};
  msghdr m{};
  m.msg_iov = &i;
  m.msg_iovlen = 1;
  m.msg_control = buf;
  m.msg_controllen = sizeof(buf);
  if (tx) {
    auto c = CMSG_FIRSTHDR(&m);
    c->cmsg_level = SOL_SOCKET;
    c->cmsg_type = SCM_RIGHTS;
    c->cmsg_len = CMSG_LEN(8);
    memcpy(CMSG_DATA(c), fds, 8);
    check(sendmsg(s, &m, 0) == 1);
  } else {
    check(recvmsg(s, &m, 0) == 1);
    auto c = CMSG_FIRSTHDR(&m);
    check(c && c->cmsg_type == SCM_RIGHTS && c->cmsg_len == CMSG_LEN(8));
    memcpy(fds, CMSG_DATA(c), 8);
  }
}
Frame frames[3], tmp;
void bench(bool shared) {
  int fd[2];
  check(!socketpair(AF_UNIX, SOCK_STREAM, 0, fd));
  int child = fork();
  check(child >= 0);
  int s = fd[!child];
  close(fd[!!child]);
  int f[2];
  Ring *p = nullptr;
  if (shared) {
    if (child) {
      string name = "/marvin" + to_string(getpid());
      f[0] = shm_open(name.c_str(), O_CREAT | O_EXCL | O_RDWR, 0600);
      check(f[0] >= 0);
      shm_unlink(name.c_str());
      check(!ftruncate(f[0], sizeof(Ring)));
      f[1] = eventfd(0, EFD_SEMAPHORE);
    } else
      pass(s, f, false);
    p = (Ring *)mmap(nullptr, sizeof(Ring), PROT_READ | PROT_WRITE, MAP_SHARED,
                     f[0], 0);
    check(p != MAP_FAILED);
    if (child) {
      new (p) Ring;
      pass(s, f, true);
    }
  }
  int ep = epoll_create1(0);
  epoll_event ev{};
  ev.events = EPOLLIN;
  check(!epoll_ctl(ep, EPOLL_CTL_ADD, shared ? f[1] : s, &ev));
  auto t = ns();
  for (int j = 0; j < K; j++) {
    auto &src = frames[j % 3];
    if (child) {
      if (shared) {
        while (j - p->r.load(memory_order_acquire) >= 4)
          sched_yield();
        p->data[j % 4] = src;
        p->w.store(j + 1, memory_order_release);
        check(!eventfd_write(f[1], 1));
      } else
        for (int off = 0; off < N;) {
          int n = write(s, src.data() + off, N - off);
          check(n > 0);
          off += n;
        }
    } else {
      check(epoll_wait(ep, &ev, 1, 3000) == 1);
      if (shared) {
        eventfd_t v;
        check(!eventfd_read(f[1], &v) && p->w.load(memory_order_acquire) > j);
        check(p->data[j % 4] == src);
        p->r.store(j + 1, memory_order_release);
      } else
        check(recv(s, tmp.data(), N, MSG_WAITALL) == N && tmp == src);
    }
  }
  if (!child)
    _exit(0);
  int status;
  check(waitpid(child, &status, 0) == child && status == 0);
  cout << "shared " << shared << " MB/s " << double(K) * N * 1000 / (ns() - t)
       << endl;
  if (shared) {
    munmap(p, sizeof(Ring));
    close(f[0]);
    close(f[1]);
  }
  close(s);
  close(ep);
}
int main(int argc, char **argv) {
  if (argc > 1) {
    int m = atoi(argv[1]);
    cpu_set_t cp;
    CPU_ZERO(&cp);
    CPU_SET(1, &cp);
    int a = m >= 2 ? sched_setaffinity(0, sizeof(cp), &cp) : -2;
    long errs[2000];
    int l = m >= 3 ? mlockall(MCL_CURRENT | MCL_FUTURE) : -2;
    sched_param sp{1};
    int rt = m >= 3 ? sched_setscheduler(0, SCHED_FIFO, &sp) : -2;
    auto start = ns(), prev = start;
    int misses = 0;
    long worst = 0;
    for (int i = 1; i <= 2000; i++) {
      long target = (m ? start + i * 1000000L : prev + 1000000L);
      timespec t{target / 1000000000L, target % 1000000000L};
      check(!clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &t, nullptr));
      long now = ns();
      errs[i - 1] = labs(now - prev - 1000000);
      misses += now > start + (i + 1) * 1000000L;
      prev = now;
    }
    sort(errs, errs + 2000);
    cout << m << " affinity lock fifo " << a << " " << l << " " << rt
         << " p99_us " << errs[1979] / 1000. << " drift_ms "
         << (prev - start - 2000000000) / 1e6 << " late " << misses << endl;
    return 0;
  }
  for (int i = 0; i < 3; i++)
    check(bool(ifstream("cam" + to_string(i) + ".bin", ios::binary)
                   .read((char *)frames[i].data(), N)));
  for (int i : {0, 1, 1, 0, 0, 1})
    bench(i);
}
