// Controller-level reset using only documented Marvin SDK operations:
// ClearErr() clears latched errors; Disable("A"/"B") requests state 0
// (servo-off/reset) on both arms. No motion targets are sent.
#include "MarvinSDK.h"
#include <cstdio>
#include <unistd.h>

static void report(DCSS &d, int frames, const char *tag) {
    printf("%s samples=%d serial=%d\n", tag, frames, d.m_Out[0].m_OutFrameSerial);
    for (int a = 0; a < 2; ++a) {
        const auto &s = d.m_State[a];
        printf("%s arm%d state=%d cmd=%d err=%d\n", tag, a, s.m_CurState,
               s.m_CmdState, s.m_ERRCode);
    }
}
int main() {
    puts("marvin_controller_reset begin");
    int order = -1;
    if (CheckSDKTypeCompat(&order) < 0 || order != 0 || !OnLinkTo(192, 168, 1, 190)) {
        puts("connect_failed");
        return 1;
    }
    struct Release {
        ~Release() { printf("release=%d\n", OnRelease()); }
    } release;
    OnLocalLogOff();
    DCSS d{};
    int frames = 0, seen = -1;
    usleep(300000);
    for (int i = 0; i < 10; ++i) {
        usleep(130000);
        if (!OnGetBuf(&d)) continue;
        if (d.m_Out[0].m_OutFrameSerial != seen) {
            seen = d.m_Out[0].m_OutFrameSerial;
            ++frames;
        }
    }
    report(d, frames, "before");
    long ea[7] = {}, eb[7] = {};
    OnGetServoErr_A(ea);
    usleep(10000);
    OnGetServoErr_B(eb);
    printf("before servoA=%ld,%ld,%ld,%ld,%ld,%ld,%ld servoB=%ld,%ld,%ld,%ld,%ld,%ld,%ld\n",
           ea[0], ea[1], ea[2], ea[3], ea[4], ea[5], ea[6], eb[0], eb[1], eb[2],
           eb[3], eb[4], eb[5], eb[6]);

    ClearErr();  // documented: clear errors on both arms
    usleep(800000);
    bool disabledA = Disable('A');  // documented: target state 0 = servo-off/reset
    bool disabledB = Disable('B');
    printf("ClearErr=requested DisableA=%d DisableB=%d\n", disabledA, disabledB);
    usleep(1000000);
    frames = 0;
    seen = -1;
    for (int i = 0; i < 12; ++i) {
        usleep(130000);
        if (!OnGetBuf(&d)) continue;
        if (d.m_Out[0].m_OutFrameSerial != seen) {
            seen = d.m_Out[0].m_OutFrameSerial;
            ++frames;
        }
    }
    report(d, frames, "after");
    OnGetServoErr_A(ea);
    usleep(10000);
    OnGetServoErr_B(eb);
    printf("after servoA=%ld,%ld,%ld,%ld,%ld,%ld,%ld servoB=%ld,%ld,%ld,%ld,%ld,%ld,%ld\n",
           ea[0], ea[1], ea[2], ea[3], ea[4], ea[5], ea[6], eb[0], eb[1], eb[2],
           eb[3], eb[4], eb[5], eb[6]);
    return 0;
}
