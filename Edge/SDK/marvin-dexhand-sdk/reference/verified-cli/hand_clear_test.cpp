// Verify the documented DexHand per-board CLEAR_ERROR command:
// payload [0x03, 0xA4] sent to board N as sub-command 1.
// Reads feedback before/after and only sends CLEAR_ERROR to boards whose
// normal feedback reports a latched motor error. No motion target is sent.
#include "MarvinSDK.h"
#include <algorithm>
#include <chrono>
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
static bool config(int id, bool on) {
    unsigned char a[256] = {(unsigned char)id, 0, 0, 0, 3, 0x74, 1, 3,
                            (unsigned char)on};
    bool ok = OnSetChDataA(a, 9, 1);
    usleep(12000);
    return ok;
}
static bool clearBoard(int id) {
    // ClearErrorCommand in pyzlg_dexhand.dexhand_protocol.commands.
    unsigned char a[256] = {(unsigned char)id, 0, 0, 0, 0x03, 0xA4, 0, 0, 0};
    bool ok = OnSetChDataA(a, 9, 1);
    usleep(15000);
    return ok;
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
    usleep(300000);
    if (!OnGetBuf(&d) || d.m_State[0].m_CurState != 1 || d.m_State[1].m_CurState != 1 ||
        d.m_State[0].m_ERRCode || d.m_State[1].m_ERRCode) {
        puts("arm controller not in healthy position state");
        return 2;
    }
    for (int j = 1; j <= 6; ++j)
        if (!config(j, true)) return 3;
    struct Off {
        ~Off() {
            for (int j = 1; j <= 6; ++j) printf("feedback_off_%d=%d\n", j, config(j, false));
        }
    } off;
    int err1[7] = {}, err2[7] = {}, posx[7] = {}, posy[7] = {}, frames[7] = {};
    auto readFor = [&](int duration, bool verboseFault) {
        long start = ms();
        while (ms() - start < duration) {
            unsigned char a[256] = {};
            long ch = 1, n = OnGetChDataA(a, &ch);
            if (n >= 4 && a[1] == 6) {
                if (verboseFault) {
                    printf("fault_frame board=%d raw=", a[0]);
                    for (int k = 0; k < (n < 12 ? n : 12); ++k) printf("%02x", a[k]);
                    putchar('\n');
                }
            } else if (n == 68 && ch == 1 && a[1] == 1 && a[0] >= 129 && a[0] <= 134) {
                int j = a[0] - 128;
                bool zero = true;
                for (int k = 4; k < 68; ++k) zero &= a[k] == 0;
                if (zero) continue;
                err1[j] = a[50];
                err2[j] = a[51];
                posx[j] = s16(a, 16);
                posy[j] = s16(a, 18);
                ++frames[j];
            }
            usleep(800);
        }
    };
    printf("before clear\n");
    readFor(600, true);
    for (int j = 1; j <= 6; ++j)
        printf("board%d pos=%d,%d err=%d,%d frames=%d\n", j, posx[j], posy[j], err1[j],
               err2[j], frames[j]);
    bool any = false;
    for (int j = 1; j <= 6; ++j) {
        if (err1[j] || err2[j]) {
            bool q = clearBoard(j);
            printf("CLEAR_ERROR board%d queued=%d\n", j, q);
            any = true;
        }
    }
    if (!any) puts("no latched motor error reported");
    usleep(200000);
    memset(err1, 0, sizeof(err1));
    memset(err2, 0, sizeof(err2));
    memset(frames, 0, sizeof(frames));
    readFor(1500, true);
    bool clean = true;
    for (int j = 1; j <= 6; ++j) {
        printf("after board%d pos=%d,%d err=%d,%d frames=%d\n", j, posx[j], posy[j],
               err1[j], err2[j], frames[j]);
        clean &= frames[j] > 5 && !err1[j] && !err2[j];
    }
    printf("CLEAR_RESULT clean=%d\n", clean);
    return clean ? 0 : 4;
}
