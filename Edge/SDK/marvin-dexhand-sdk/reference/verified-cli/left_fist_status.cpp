// Read-only status probe for the Marvin controller.
// This program never sends motion, configuration, reset, or enable commands.
#include "MarvinSDK.h"
#include <cstdio>
#include <unistd.h>

int main() {
    printf("read-only status probe; no commands will be sent\n");
    int order = -1;
    if (CheckSDKTypeCompat(&order) < 0 || order != 0 || !OnLinkTo(192, 168, 1, 190)) {
        puts("connect_failed");
        return 1;
    }
    struct Release {
        ~Release() { printf("release=%d\n", OnRelease()); }
    } release;

    OnLocalLogOff();
    usleep(300000);
    long errA[7] = {}, errB[7] = {};
    OnGetServoErr_A(errA);
    usleep(10000);
    OnGetServoErr_B(errB);
    printf("arm servo error codes A:");
    for (long v : errA) printf(" %ld", v);
    printf(" B:");
    for (long v : errB) printf(" %ld", v);
    putchar('\n');

    DCSS d{};
    int last = -1;
    for (int i = 0; i < 8; ++i) {
        usleep(125000);
        if (!OnGetBuf(&d) || last == d.m_Out[0].m_OutFrameSerial) continue;
        last = d.m_Out[0].m_OutFrameSerial;
        for (int arm = 0; arm < 2; ++arm)
            printf("arm%d frame=%d state=%d cmd=%d err=%d PDO=%g\n", arm, last,
                   d.m_State[arm].m_CurState, d.m_State[arm].m_CmdState,
                   d.m_State[arm].m_ERRCode, d.m_Out[arm].m_EST_Cart_FN[3]);
    }

    int frames = 0;
    for (int i = 0; i < 120; ++i) {
        unsigned char a[256] = {};
        long ch = 1;
        long n = OnGetChDataA(a, &ch);
        if (n > 0) {
            printf("pending hand-A frame n=%ld ch=%ld bytes=", n, ch);
            for (int k = 0; k < (n < 12 ? n : 12); ++k) printf("%02x", a[k]);
            putchar('\n');
            ++frames;
        }
        usleep(1000);
    }
    printf("pending_hand_frames=%d\n", frames);
    return 0;
}
