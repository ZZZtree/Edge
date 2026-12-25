// Enable only left-hand telemetry, read the resting posture for a short window,
// then disable telemetry. No motor command is sent.
#include "MarvinSDK.h"
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <unistd.h>

using Clock = std::chrono::steady_clock;
static long ms() {
    return std::chrono::duration_cast<std::chrono::milliseconds>(
               Clock::now().time_since_epoch())
        .count();
}
static short s16(const unsigned char *a, int k) {
    short v;
    memcpy(&v, a + k, 2);
    return v;
}
int main() {
    int order = -1;
    if (CheckSDKTypeCompat(&order) < 0 || order != 0 || !OnLinkTo(192, 168, 1, 190))
        return 1;
    struct Release {
        ~Release() { printf("release=%d\n", OnRelease()); }
    } release;
    OnLocalLogOff();
    DCSS d{};
    for (int i = 0; i < 3; ++i) {
        usleep(150000);
        if (!OnGetBuf(&d)) return 2;
    }
    for (int j = 0; j < 2; ++j) {
        printf("arm%d state=%d cmd=%d err=%d\n", j, d.m_State[j].m_CurState,
               d.m_State[j].m_CmdState, d.m_State[j].m_ERRCode);
        // Normal powered position-follow is state 1. m_CmdState is not an
        // error flag; only current state and controller error code matter.
        if (d.m_State[j].m_CurState != 1 || d.m_State[j].m_ERRCode)
            return 3;
    }
    auto cfg = [](int id, bool on) {
        unsigned char a[256] = {(unsigned char)id, 0, 0, 0, 3, 0x74, 1, 3,
                                (unsigned char)on};
        bool ok = OnSetChDataA(a, 9, 1);
        usleep(12000);
        return ok;
    };
    struct Cleanup {
        decltype(cfg) &f;
        ~Cleanup() {
            for (int j = 1; j <= 6; ++j) printf("feedback_off_%d=%d\n", j, f(j, false));
        }
    } cleanup{cfg};
    for (int j = 1; j <= 6; ++j)
        if (!cfg(j, true)) return 4;

    struct Stat {
        int frames = 0, mnx = 65536, mxx = -65536, mny = 65536, mxy = -65536;
        int minc1 = 65536, maxc1 = -65536, minc2 = 65536, maxc2 = -65536;
        int err50 = 0, err51 = 0;
        long last = 0;
    } st[7];
    long start = ms();
    while (ms() - start < 2000) {
        unsigned char a[256] = {};
        long ch = 1, n = OnGetChDataA(a, &ch);
        if (n <= 0) {
            usleep(800);
            continue;
        }
        if (a[1] == 6) {
            printf("FAULT board=%d raw_first8=", a[0]);
            for (int k = 0; k < 8; ++k) printf("%02x", a[k]);
            putchar('\n');
            break;
        }
        if (n == 68 && ch == 1 && a[1] == 1 && a[0] >= 129 && a[0] <= 134) {
            int j = a[0] - 128;
            bool zero = true;
            for (int k = 4; k < 68; ++k) zero &= a[k] == 0;
            if (zero) continue;
            auto &s = st[j];
            int x = s16(a, 16), y = s16(a, 18), c1 = s16(a, 4), c2 = s16(a, 10);
            ++s.frames;
            if (x < s.mnx) s.mnx = x;
            if (x > s.mxx) s.mxx = x;
            if (y < s.mny) s.mny = y;
            if (y > s.mxy) s.mxy = y;
            if (c1 < s.minc1) s.minc1 = c1;
            if (c1 > s.maxc1) s.maxc1 = c1;
            if (c2 < s.minc2) s.minc2 = c2;
            if (c2 > s.maxc2) s.maxc2 = c2;
            s.err50 = a[50];
            s.err51 = a[51];
            s.last = ms();
        }
    }
    for (int j = 1; j <= 6; ++j) {
        auto &s = st[j];
        if (!s.frames) {
            printf("board%d NO_FEEDBACK\n", j);
            continue;
        }
        printf("board%d frames=%d age_ms=%ld pos1=%d..%d pos2=%d..%d "
               "current1=%d..%d current2=%d..%d err=%d,%d\n",
               j, s.frames, ms() - s.last, s.mnx, s.mxx, s.mny, s.mxy, s.minc1,
               s.maxc1, s.minc2, s.maxc2, s.err50, s.err51);
    }
    return 0;
}
