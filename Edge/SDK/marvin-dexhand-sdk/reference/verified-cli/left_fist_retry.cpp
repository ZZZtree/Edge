// Second guarded left-hand flexion attempt.
// Improvements over the first trial:
//  * each motor axis advances only after that axis has reached its prior target
//  * longer settling window (the controller moves in coarse encoder steps)
//  * an axis that stops responding is left at its last target; the other axis
//    and the other fingers can continue
//  * a hand-board fault stops only that board; any arm-controller fault,
//    stale feedback during a move, motor error status, or hard current limit
//    aborts the whole trial.
#include "MarvinSDK.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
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

static constexpr int FEEDBACK_TIMEOUT_MS = 500;
static constexpr int SOFT_CURRENT_MA = 90;
static constexpr int HARD_CURRENT_MA = 140;
static constexpr int SPEED = 250;
static constexpr int CURRENT_MA = 20;
static constexpr int STEP = 100;
static constexpr int STEP_MIN_MS = 250;
static constexpr int SETTLE_MS = 6000;
static constexpr int TRACK_TOL = 70;

struct Sample {
    int x = 0, y = 0, c1 = 0, c2 = 0, err1 = 0, err2 = 0;
    int frames = 0;
    long last = 0;
};
struct Failure {
    const char *what = nullptr;
    int board = 0, detail = 0;
};
struct Monitor {
    Sample s[7];
    int peakX[7] = {}, peakY[7] = {};
    int lastFaultBoard = 0, faultFrames = 0;
    Failure failure;
    int armSerial = -1;
    long lastArm = 0;
};
static bool fail(Monitor &m, const char *what, int board = 0, int detail = 0) {
    if (!m.failure.what) m.failure = {what, board, detail};
    return false;
}
static long carrier() {
    long n = -1;
    int up = 0;
    if (!(std::ifstream("/sys/class/net/eno1/carrier_changes") >> n) ||
        !(std::ifstream("/sys/class/net/eno1/carrier") >> up) || up != 1)
        return -1;
    return n;
}
static bool armHealthy(Monitor &m, DCSS &d) {
    if (!OnGetBuf(&d)) return fail(m, "arm_feedback_failed");
    if (m.armSerial == d.m_Out[0].m_OutFrameSerial) return true;
    m.armSerial = d.m_Out[0].m_OutFrameSerial;
    for (int arm = 0; arm < 2; ++arm) {
        const auto &s = d.m_State[arm];
        // Normal powered position-follow state after SetJointMode is 1.
        // m_CmdState is a recently received command code (often -1), not an
        // error indicator; health is determined by state and m_ERRCode.
        if (s.m_CurState != 1 || s.m_ERRCode)
            return fail(m, "arm_not_idle", arm, s.m_ERRCode);
    }
    return true;
}
// Drain hand feedback without writing anything to the robot.
static bool poll(Monitor &m, DCSS &d, bool verboseFault = true) {
    unsigned char a[256] = {};
    long ch = 1;
    long n = OnGetChDataA(a, &ch);
    if (n > 0) {
        if (n >= 4 && a[1] == 6) {
            m.lastFaultBoard = a[0];
            ++m.faultFrames;
            if (verboseFault) {
                printf("EVENT hand_fault_frame board=%d code=%d raw=", a[0], a[1]);
                for (int k = 0; k < 8; ++k) printf("%02x", a[k]);
                putchar('\n');
                fflush(stdout);
            }
        } else if (n == 68 && ch == 1 && a[1] == 1 && a[0] >= 129 && a[0] <= 134) {
            int j = a[0] - 128;
            bool zero = true;
            for (int k = 4; k < 68; ++k) zero &= a[k] == 0;
            if (!zero) {
                auto &s = m.s[j];
                s.x = s16(a, 16);
                s.y = s16(a, 18);
                s.c1 = s16(a, 4);
                s.c2 = s16(a, 10);
                s.err1 = a[50];
                s.err2 = a[51];
                s.last = ms();
                ++s.frames;
                m.peakX[j] = std::max(m.peakX[j], std::abs(s.c1));
                m.peakY[j] = std::max(m.peakY[j], std::abs(s.c2));
                if (s.err1 || s.err2)
                    return fail(m, "motor_error_status", j, s.err1 ? s.err1 : s.err2);
                if (std::abs(s.c1) > HARD_CURRENT_MA || std::abs(s.c2) > HARD_CURRENT_MA)
                    return fail(m, "hard_current_limit", j,
                                std::max(std::abs(s.c1), std::abs(s.c2)));
            }
        }
    }
    long now = ms();
    if (!m.lastArm || now - m.lastArm >= 180) {
        m.lastArm = now;
        if (!armHealthy(m, d)) return false;
    }
    return true;
}
static bool configureFeedback(int id, bool on) {
    unsigned char a[256] = {(unsigned char)id, 0, 0, 0, 3, 0x74, 1, 3,
                            (unsigned char)on};
    bool ok = OnSetChDataA(a, 9, 1);
    usleep(12000);
    return ok;
}
static bool sendPosition(int board, int x, int y) {
    if (x < -32768 || x > 32767 || y < -32768 || y > 32767) return false;
    unsigned char msg[256] = {(unsigned char)board, 1, 0, 0, 0x44, 3, 0, 0,
                              0, 0, 0, 0, 0, 0, (unsigned char)CURRENT_MA,
                              (unsigned char)CURRENT_MA};
    msg[6] = x & 255;
    msg[7] = (x >> 8) & 255;
    msg[8] = y & 255;
    msg[9] = (y >> 8) & 255;
    msg[10] = SPEED & 255;
    msg[11] = (SPEED >> 8) & 255;
    msg[12] = SPEED & 255;
    msg[13] = (SPEED >> 8) & 255;
    bool ok = OnSetChDataA(msg, 16, 1);
    usleep(10000);
    return ok;
}
static void printBoard(const Monitor &m, int j, const char *tag) {
    const auto &s = m.s[j];
    printf("%s board%d pos=%d,%d current=%d,%d peakXY=%d,%d frames=%d\n", tag, j,
           s.x, s.y, s.c1, s.c2, m.peakX[j], m.peakY[j], s.frames);
    fflush(stdout);
}
static bool validRange(int j, int x, int y) {
    if (j == 2) return std::abs(x) <= 120 && std::abs(y) <= 120;
    if (j == 1) return x >= 0 && x <= 1500 && y >= 0 && y <= 6000;
    return x >= 2225 && x <= 6000 && y >= 2225 && y <= 6000;
}

enum BoardResult { REACHED, PARTIAL, BOARD_FAULT };

int main(int argc, char **argv) {
    bool trial = argc == 2 && !strcmp(argv[1], "--grasp");
    if (!trial && !(argc == 2 && !strcmp(argv[1], "--observe"))) {
        fputs("usage: left_fist_retry --observe | --grasp\n", stderr);
        return 64;
    }
    printf("mode=%s step=%d min_step_ms=%d settle_ms=%d track_tol=%d "
           "speed=%d current_mA=%d soft_mA=%d hard_mA=%d\n",
           trial ? "grasp" : "observe", STEP, STEP_MIN_MS, SETTLE_MS, TRACK_TOL,
           SPEED, CURRENT_MA, SOFT_CURRENT_MA, HARD_CURRENT_MA);
    const long baseline = carrier();
    auto link = [&]() { return baseline >= 0 && carrier() == baseline; };
    if (!link()) {
        puts("link unavailable");
        return 8;
    }
    int order = -1;
    if (CheckSDKTypeCompat(&order) < 0 || order != 0 ||
        !OnLinkTo(192, 168, 1, 190)) {
        puts("connect_failed");
        return 1;
    }
    struct Release {
        ~Release() { printf("release=%d\n", OnRelease()); }
    } release;
    OnLocalLogOff();
    Monitor m;
    DCSS d{};
    for (int k = 0; k < 3; ++k) {
        usleep(150000);
        if (!armHealthy(m, d)) {
            printf("ABORT %s board=%d detail=%d\n", m.failure.what,
                   m.failure.board, m.failure.detail);
            return 3;
        }
    }
    long servoA[7] = {}, servoB[7] = {};
    OnGetServoErr_A(servoA);
    usleep(10000);
    OnGetServoErr_B(servoB);
    for (int k = 0; k < 7; ++k)
        if (servoA[k] || servoB[k]) {
            puts("arm servo error present");
            return 3;
        }
    struct FeedbackCleanup {
        ~FeedbackCleanup() {
            for (int j = 1; j <= 6; ++j)
                printf("feedback_off_%d=%d\n", j, configureFeedback(j, false));
            fflush(stdout);
        }
    } cleanup;
    for (int j = 1; j <= 6; ++j)
        if (!configureFeedback(j, true)) {
            puts("feedback enable rejected");
            return 4;
        }
    long warm = ms();
    while (ms() - warm < 900) {
        if (!poll(m, d)) break;
        usleep(800);
    }
    if (m.failure.what) {
        printf("ABORT %s board=%d detail=%d\n", m.failure.what, m.failure.board,
               m.failure.detail);
        return 5;
    }
    for (int j = 1; j <= 6; ++j) {
        if (m.s[j].frames < 5 || ms() - m.s[j].last > FEEDBACK_TIMEOUT_MS ||
            !validRange(j, m.s[j].x, m.s[j].y)) {
            printf("invalid baseline board=%d frames=%d age=%ld pos=%d,%d\n", j,
                   m.s[j].frames, ms() - m.s[j].last, m.s[j].x, m.s[j].y);
            return 6;
        }
        printBoard(m, j, "baseline");
    }
    if (!trial) {
        puts("observation_only=1 motion_sent=0");
        return 0;
    }
    int startX[7] = {}, startY[7] = {};
    for (int j = 1; j <= 6; ++j) {
        startX[j] = m.s[j].x;
        startY[j] = m.s[j].y;
    }

    struct Goal {
        int board, x, y;
        bool driveX, driveY;
    };
    // Post-reset attempt from the opened/reference posture. Both axes of the
    // long fingers are driven again, with a conservative target for the
    // ring-finger second axis (previously demonstrated up to ~3054 counts).
    const Goal goals[] = {
        {4, 5000, 5000, true, true},
        {3, 4800, 4800, true, true},
        {5, 5000, 3100, true, true},
        {1, 1500, startY[1], true, false},
        {6, 4000, 3800, true, true},
    };
    int completed = 0, partial = 0, faulted = 0;
    for (const auto &g : goals) {
        int j = g.board;
        if (!g.driveX && !g.driveY) continue;
        int gx = g.driveX ? g.x : m.s[j].x;
        int gy = g.driveY ? g.y : m.s[j].y;
        if (!validRange(j, gx, gy)) {
            printf("SKIP board%d goal_out_of_range=%d,%d\n", j, gx, gy);
            continue;
        }
        if (!link()) {
            printf("ABORT link_changed board=%d\n", j);
            break;
        }
        m.lastFaultBoard = 0;
        int cmdX = m.s[j].x, cmdY = m.s[j].y;
        bool limitedX = !g.driveX, limitedY = !g.driveY, fault = false;
        printf("BEGIN board%d start=%d,%d goal=%d,%d driveX=%d driveY=%d\n", j,
               cmdX, cmdY, gx, gy, g.driveX, g.driveY);
        fflush(stdout);
        while ((!limitedX && m.s[j].x < gx - TRACK_TOL) ||
               (!limitedY && m.s[j].y < gy - TRACK_TOL)) {
            // Advance an axis only when its measured position has reached the
            // previously commanded target (overshoot is acceptable).
            bool canX = !limitedX && m.s[j].x < gx - TRACK_TOL && m.s[j].x >= cmdX - TRACK_TOL;
            bool canY = !limitedY && m.s[j].y < gy - TRACK_TOL && m.s[j].y >= cmdY - TRACK_TOL;
            if (!canX && !canY) break;
            if (canX) cmdX = std::min(gx, std::max(cmdX, m.s[j].x) + STEP);
            if (canY) cmdY = std::min(gy, std::max(cmdY, m.s[j].y) + STEP);
            if (!validRange(j, cmdX, cmdY)) {
                fail(m, "target_out_of_range", j, 0);
                break;
            }
            if (!link()) {
                fail(m, "link_changed", j, 0);
                break;
            }
            long sent = ms();
            if (!sendPosition(j, cmdX, cmdY)) {
                fail(m, "send_rejected", j, 0);
                break;
            }
            printf("cmd board%d target=%d,%d advancedX=%d advancedY=%d\n", j,
                   cmdX, cmdY, canX, canY);
            fflush(stdout);
            bool okX = !canX, okY = !canY;
            while (ms() - sent < SETTLE_MS) {
                if (!poll(m, d)) break;
                if (m.lastFaultBoard == j) {
                    fault = true;
                    break;
                }
                if (ms() - sent < STEP_MIN_MS) {
                    usleep(800);
                    continue;
                }
                if (!m.s[j].last || ms() - m.s[j].last > FEEDBACK_TIMEOUT_MS) {
                    fail(m, "feedback_stale", j, (int)(ms() - m.s[j].last));
                    break;
                }
                okX = !canX || m.s[j].x >= cmdX - TRACK_TOL;
                okY = !canY || m.s[j].y >= cmdY - TRACK_TOL;
                if (okX && okY) break;
                usleep(800);
            }
            if (!m.failure.what && !fault)
                printf("feedback board%d pos=%d,%d current=%d,%d peakXY=%d,%d "
                       "arrivedX=%d arrivedY=%d elapsed_ms=%ld\n",
                       j, m.s[j].x, m.s[j].y, m.s[j].c1, m.s[j].c2, m.peakX[j],
                       m.peakY[j], okX, okY, ms() - sent);
            fflush(stdout);
            if (m.failure.what || fault) break;
            if (canX && !okX) {
                printf("LIMIT board%d axis1_stalled target=%d measured=%d\n", j,
                       cmdX, m.s[j].x);
                limitedX = true;
            }
            if (canY && !okY) {
                printf("LIMIT board%d axis2_stalled target=%d measured=%d\n", j,
                       cmdY, m.s[j].y);
                limitedY = true;
            }
            if (m.peakX[j] > SOFT_CURRENT_MA) {
                printf("LIMIT board%d axis1_soft_current peak=%d\n", j, m.peakX[j]);
                limitedX = true;
            }
            if (m.peakY[j] > SOFT_CURRENT_MA) {
                printf("LIMIT board%d axis2_soft_current peak=%d\n", j, m.peakY[j]);
                limitedY = true;
            }
            fflush(stdout);
        }
        if (m.failure.what) break;
        if (fault) {
            // Stop driving this board. Drain briefly, without sending anything,
            // so any already-accepted motion can settle and be reported.
            m.lastFaultBoard = 0;
            long drain = ms();
            while (ms() - drain < 900) {
                poll(m, d, false);
                if (m.failure.what) break;
                usleep(1000);
            }
            printf("BOARD_RESULT board%d fault=1 last_target=%d,%d measured=%d,%d "
                   "peakXY=%d,%d\n",
                   j, cmdX, cmdY, m.s[j].x, m.s[j].y, m.peakX[j], m.peakY[j]);
            ++faulted;
        } else {
            bool reachedX = limitedX || m.s[j].x >= gx - TRACK_TOL;
            bool reachedY = limitedY || m.s[j].y >= gy - TRACK_TOL;
            bool hitLimit = limitedX || limitedY;
            // A limit flag on an axis is expected only if it still had target
            // remaining or exceeded the soft current threshold.
            bool goalReached = (!g.driveX || m.s[j].x >= gx - TRACK_TOL) &&
                               (!g.driveY || m.s[j].y >= gy - TRACK_TOL);
            printf("BOARD_RESULT board%d fault=0 goal_reached=%d goal=%d,%d "
                   "measured=%d,%d last_target=%d,%d limitedX=%d limitedY=%d "
                   "peakXY=%d,%d\n",
                   j, goalReached, gx, gy, m.s[j].x, m.s[j].y, cmdX, cmdY,
                   limitedX, limitedY, m.peakX[j], m.peakY[j]);
            if (goalReached) ++completed; else ++partial;
            (void)reachedX; (void)reachedY; (void)hitLimit;
        }
        fflush(stdout);
    }
    if (m.failure.what) {
        printf("ABORT %s board=%d detail=%d\n", m.failure.what, m.failure.board,
               m.failure.detail);
        puts("TRIAL_RESULT=aborted");
    } else {
        long hold = ms();
        while (ms() - hold < 1500) {
            if (!poll(m, d, false)) break;
            usleep(800);
        }
        if (m.failure.what) {
            printf("ABORT_DURING_HOLD %s board=%d detail=%d\n", m.failure.what,
                   m.failure.board, m.failure.detail);
            puts("TRIAL_RESULT=aborted_during_hold");
        } else {
            puts("HOLD_CHECK stable=1 duration_ms=1500 arm_state=position_1");
        }
    }
    puts("--- final feedback ---");
    for (int j = 1; j <= 6; ++j) {
        printBoard(m, j, "final");
        printf("delta board%d dpos=%d,%d\n", j, m.s[j].x - startX[j],
               m.s[j].y - startY[j]);
    }
    printf("board_results completed=%d partial=%d faulted=%d fault_frames=%d\n",
           completed, partial, faulted, m.faultFrames);
    fflush(stdout);
    return m.failure.what ? 12 : 0;
}
