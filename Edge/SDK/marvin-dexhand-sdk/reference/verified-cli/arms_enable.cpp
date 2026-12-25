// Bring both arms back from state 0 to documented position state 1 using the
// vendor's SetJointMode() with low speed/acceleration (10%). No joint target
// command is sent, so the arms hold their current powered-down posture.
#include "MarvinSDK.h"
#include <cstdio>
#include <unistd.h>

int main() {
    puts("marvin_arms_enable begin");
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
    usleep(300000);
    bool a = SetJointMode('A', 10, 10);
    printf("SetJointMode_A_10_10=%d\n", a);
    usleep(500000);
    bool b = SetJointMode('B', 10, 10);
    printf("SetJointMode_B_10_10=%d\n", b);
    for (int k = 0; k < 20; ++k) {
        usleep(250000);
        if (!OnGetBuf(&d)) continue;
        printf("arm0 state=%d cmd=%d err=%d low_speed=%d temp1=%.1f\n",
               d.m_State[0].m_CurState, d.m_State[0].m_CmdState,
               d.m_State[0].m_ERRCode, (int)d.m_Out[0].m_LowSpdFlag,
               d.m_Out[0].m_FB_Joint_Them[0]);
        printf("arm1 state=%d cmd=%d err=%d low_speed=%d temp1=%.1f\n",
               d.m_State[1].m_CurState, d.m_State[1].m_CmdState,
               d.m_State[1].m_ERRCode, (int)d.m_Out[1].m_LowSpdFlag,
               d.m_Out[1].m_FB_Joint_Them[0]);
        if (d.m_State[0].m_CurState == 1 && d.m_State[1].m_CurState == 1 &&
            !d.m_State[0].m_ERRCode && !d.m_State[1].m_ERRCode)
            break;
    }
    for (int arm = 0; arm < 2; ++arm) {
        printf("arm%d joints(deg):", arm);
        for (int j = 0; j < 7; ++j) printf(" %.2f", d.m_Out[arm].m_FB_Joint_Pos[j]);
        putchar('\n');
    }
    bool ok = d.m_State[0].m_CurState == 1 && d.m_State[1].m_CurState == 1 &&
              !d.m_State[0].m_ERRCode && !d.m_State[1].m_ERRCode;
    printf("arms_position_mode_ok=%d\n", ok);
    return ok ? 0 : 9;
}
