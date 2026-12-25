// Thumb-only grasp using the vendor DexRobot/pyzlg_dexhand mapping:
//   board 1 motor1 = th_dip (thumb distal flexion)
//   board 1 motor2 = th_mcp (thumb MCP flexion)
//   board 2 motor1 = th_rot (thumb rotation/opposition)
// The official recommended grasping mode IMPEDANCE_GRASP (0x77) is used.
// Commands are per-board, low current (20 mA), ramped in 3-degree steps.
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
static constexpr unsigned char MODE_IMPEDANCE_GRASP = 0x77;
static constexpr int STEP_COUNTS = 300;   // 3.00 degrees, units = 0.01 degree
static constexpr int SPEED = 3000;
static constexpr int CURRENT_MA = 20;
static constexpr int ARRIVE_TOL = 80;
static constexpr int MIN_STEP_MS = 250;
static constexpr int SETTLE_MS = 6000;
static constexpr int FEEDBACK_TIMEOUT_MS = 500;
static constexpr int SOFT_CURRENT_MA = 90;
static constexpr int HARD_CURRENT_MA = 140;
static constexpr int ROT_GOAL = 3000;     // th_rot 30 degrees
static constexpr int FLEX_GOAL = 3000;    // th_mcp/th_dip 30 degrees
static constexpr int MAX_RETRIES_PER_BOARD = 2;

struct Sample {
    int x = 0, y = 0, c1 = 0, c2 = 0, err1 = 0, err2 = 0, frames = 0;
    long last = 0;
};
struct Failure {
    const char *what = nullptr;
    int board = 0, detail = 0;
};
struct Monitor {
    Sample s[3];
    int peakX[3] = {}, peakY[3] = {};
    int lastFaultBoard = 0, faultFrames = 0;
    bool badStatus[3] = {};
    Failure failure;
    int armSerial = -1;
    long lastArm = 0;
};
static bool fail(Monitor &m, const char *what, int board = 0, int detail = 0) {
    if (!m.failure.what) m.failure = {what, board, detail};
    return false;
}
static bool armHealthy(Monitor &m, DCSS &d) {
    if (!OnGetBuf(&d)) return fail(m, "arm_feedback_failed");
    if (m.armSerial == d.m_Out[0].m_OutFrameSerial) return true;
    m.armSerial = d.m_Out[0].m_OutFrameSerial;
    for (int arm = 0; arm < 2; ++arm) {
        const auto &s = d.m_State[arm];
        if (s.m_CurState != 1 || s.m_ERRCode)
            return fail(m, "arm_not_healthy_position", arm, s.m_ERRCode);
    }
    return true;
}
static bool poll(Monitor &m, DCSS &d, bool announceFault = true) {
    unsigned char a[256] = {};
    long ch = 1, n = OnGetChDataA(a, &ch);
    if (n > 0) {
        if (n >= 4 && a[1] == 6) {
            m.lastFaultBoard = a[0];
            ++m.faultFrames;
            if (announceFault) {
                printf("EVENT hand_fault_frame board=%d code=%d raw=", a[0], a[1]);
                for (int k = 0; k < (n < 12 ? n : 12); ++k) printf("%02x", a[k]);
                putchar('\n');
                fflush(stdout);
            }
        } else if (n == 68 && ch == 1 && a[1] == 1 && a[0] >= 129 && a[0] <= 134) {
            int j = a[0] - 128;
            if (j != 1 && j != 2) return true;  // do not interfere with other fingers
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
                m.badStatus[j] = s.err1 || s.err2;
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
static bool config(int id, bool on) {
    unsigned char a[256] = {(unsigned char)id, 0, 0, 0, 3, 0x74, 1, 3,
                            (unsigned char)on};
    bool ok = OnSetChDataA(a, 9, 1);
    usleep(12000);
    return ok;
}
static bool clearBoard(int id) {
    unsigned char a[256] = {(unsigned char)id, 0, 0, 0, 0x03, 0xA4, 0, 0, 0};
    bool ok = OnSetChDataA(a, 9, 1);
    usleep(15000);
    return ok;
}
// Build the official MotorCommand payload and send it as per-board 485 subchannel 1.
static bool sendMotor(int board, unsigned char enableMask, int pos1, int pos2) {
    if (pos1 < -32768 || pos1 > 32767 || pos2 < -32768 || pos2 > 32767) return false;
    if (enableMask != 1 && enableMask != 3) return false;
    unsigned char msg[256] = {(unsigned char)board, 1, 0, 0, MODE_IMPEDANCE_GRASP,
                              enableMask, 0, 0, 0, 0, 0, 0, 0, 0,
                              (unsigned char)CURRENT_MA, (unsigned char)CURRENT_MA};
    msg[6] = pos1 & 255;
    msg[7] = (pos1 >> 8) & 255;
    msg[8] = pos2 & 255;
    msg[9] = (pos2 >> 8) & 255;
    msg[10] = SPEED & 255;
    msg[11] = (SPEED >> 8) & 255;
    msg[12] = SPEED & 255;
    msg[13] = (SPEED >> 8) & 255;
    bool ok = OnSetChDataA(msg, 16, 1);
    usleep(15000);  // vendor send rate default 150 Hz
    return ok;
}
static void report(const Monitor &m, const char *tag) {
    for (int j = 1; j <= 2; ++j) {
        const auto &s = m.s[j];
        printf("%s board%d pos=%d,%d current=%d,%d peakXY=%d,%d frames=%d err=%d,%d\n",
               tag, j, s.x, s.y, s.c1, s.c2, m.peakX[j], m.peakY[j], s.frames,
               s.err1, s.err2);
    }
    fflush(stdout);
}
static int recoverBoard(Monitor &m, DCSS &d, int j) {
    printf("RECOVERY board%d action=CLEAR_ERROR\n", j);
    fflush(stdout);
    if (!clearBoard(j)) return 0;
    m.lastFaultBoard = 0;
    long start = ms(), healthySince = 0;
    int residual = 0;
    while (ms() - start < 3000) {
        if (!poll(m, d, false)) return -1;
        if (m.lastFaultBoard) {
            ++residual;
            m.lastFaultBoard = 0;
        }
        bool clean = m.s[j].last > start && !m.s[j].err1 && !m.s[j].err2 && !m.badStatus[j];
        if (clean) {
            if (!healthySince) healthySince = ms();
            if (ms() - healthySince >= 500) {
                printf("RECOVERY board%d success=1 elapsed_ms=%ld residual=%d pos=%d,%d\n",
                       j, ms() - start, residual, m.s[j].x, m.s[j].y);
                fflush(stdout);
                return 1;
            }
        } else healthySince = 0;
        usleep(800);
    }
    printf("RECOVERY board%d success=0 residual=%d err=%d,%d\n", j, residual,
           m.s[j].err1, m.s[j].err2);
    fflush(stdout);
    return 0;
}

int main(int argc, char **argv) {
    bool trial = argc == 2 && !strcmp(argv[1], "--grasp");
    if (!trial && !(argc == 2 && !strcmp(argv[1], "--observe"))) {
        fputs("usage: left_thumb_grasp --observe | --grasp\n", stderr);
        return 64;
    }
    printf("mode=%s control=IMPEDANCE_GRASP(0x77) step=%d speed=%d current_mA=%d "
           "rot_goal=%d flex_goal=%d\n",
           trial ? "grasp" : "observe", STEP_COUNTS, SPEED, CURRENT_MA, ROT_GOAL,
           FLEX_GOAL);
    const unsigned char ip[4] = {192, 168, 1, 190};
    int order = -1;
    if (CheckSDKTypeCompat(&order) < 0 || order != 0 ||
        !OnLinkTo(ip[0], ip[1], ip[2], ip[3])) {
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
            printf("ABORT %s arm=%d detail=%d\n", m.failure.what, m.failure.board,
                   m.failure.detail);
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
    struct Off {
        ~Off() {
            for (int j = 1; j <= 2; ++j) printf("feedback_off_%d=%d\n", j, config(j, false));
            fflush(stdout);
        }
    } off;
    if (!config(1, true) || !config(2, true)) return 4;
    long warm = ms();
    while (ms() - warm < 900) {
        if (!poll(m, d)) break;
        usleep(800);
    }
    if (m.failure.what || m.s[1].frames < 5 || m.s[2].frames < 5) {
        puts("missing baseline thumb feedback");
        return 5;
    }
    report(m, "baseline");
    for (int j = 1; j <= 2; ++j) {
        if (m.badStatus[j]) {
            int r = recoverBoard(m, d, j);
            if (r != 1) {
                puts("baseline error could not be cleared");
                return 5;
            }
        }
    }
    if (!trial) {
        puts("observation_only=1 motion_sent=0");
        return 0;
    }

    int retries[3] = {}, recoveries = 0;
    // Phase 1: th_rot on board 2, motor1 only. Do not enable motor2 (ff_spr).
    puts("PHASE th_rot board2 motor1 enable=1");
    int rotTarget = m.s[2].x;
    bool rotDone = rotTarget >= ROT_GOAL - ARRIVE_TOL;
    while (!rotDone) {
        int next = std::min(ROT_GOAL, std::max(rotTarget, m.s[2].x) + STEP_COUNTS);
        long sent = ms();
        if (!sendMotor(2, 1, next, 0)) {
            fail(m, "send_rejected", 2);
            break;
        }
        printf("cmd board2 th_rot=%d\n", next);
        fflush(stdout);
        bool arrived = false, fault = false;
        int retryStart = retries[2];
        while (ms() - sent < SETTLE_MS) {
            if (!poll(m, d)) break;
            if (m.lastFaultBoard == 2 || m.badStatus[2]) {
                fault = true;
                break;
            }
            if (ms() - sent >= MIN_STEP_MS && m.s[2].x >= next - ARRIVE_TOL) {
                arrived = true;
                break;
            }
            usleep(800);
        }
        (void)retryStart;
        if (m.failure.what) break;
        if (fault) {
            if (++retries[2] > MAX_RETRIES_PER_BOARD) {
                puts("LIMIT board2 th_rot repeated_fault parked");
                break;
            }
            int r = recoverBoard(m, d, 2);
            if (r < 0) break;
            if (r == 0) {
                puts("LIMIT board2 th_rot recovery_failed parked");
                break;
            }
            ++recoveries;
            rotTarget = m.s[2].x;
            printf("RESUME board2 th_rot from=%d\n", rotTarget);
            continue;
        }
        printf("feedback board2 th_rot target=%d measured=%d current=%d,%d peak=%d,%d elapsed_ms=%ld\n",
               next, m.s[2].x, m.s[2].c1, m.s[2].c2, m.peakX[2], m.peakY[2],
               ms() - sent);
        fflush(stdout);
        rotTarget = next;
        if (!arrived) {
            puts("LIMIT board2 th_rot stalled_no_fault");
            break;
        }
        if (m.peakX[2] > SOFT_CURRENT_MA || m.peakY[2] > SOFT_CURRENT_MA) {
            puts("LIMIT board2 soft_current");
            break;
        }
        rotDone = m.s[2].x >= ROT_GOAL - ARRIVE_TOL;
    }
    report(m, "after_rot");

    // Phase 2: bring th_mcp (board1 motor2) up toward th_dip, then flex both
    // together in equal angle steps. board1 motor1=th_dip, motor2=th_mcp.
    if (!m.failure.what) puts("PHASE th_mcp+th_dip board1 both motors enable=3");
    if (!m.failure.what) {
        const int holdDip = m.s[1].x;
        int mcpTarget = m.s[1].y;
        bool done = m.s[1].y >= FLEX_GOAL - ARRIVE_TOL;
        while (!done && !m.failure.what) {
            int nextY = std::min(FLEX_GOAL, std::max(mcpTarget, m.s[1].y) + STEP_COUNTS);
            int nextX = std::max(holdDip, nextY);
            long sent = ms();
            if (!sendMotor(1, 3, nextX, nextY)) {
                fail(m, "send_rejected", 1);
                break;
            }
            printf("cmd board1 th_dip=%d th_mcp=%d\n", nextX, nextY);
            fflush(stdout);
            bool fault = false;
            long lastY = m.s[1].y;
            while (ms() - sent < SETTLE_MS) {
                if (!poll(m, d)) break;
                if (m.lastFaultBoard == 1 || m.badStatus[1]) {
                    fault = true;
                    break;
                }
                if (m.s[1].y != lastY) {
                    lastY = m.s[1].y;
                }
                // th_mcp is the actively driven MCP flexion axis. th_dip is a
                // coupled distal axis and may lag while the MCP catches up;
                // do not block the MCP ramp on that lagging position.
                if (ms() - sent >= MIN_STEP_MS && m.s[1].y >= nextY - ARRIVE_TOL)
                    break;
                usleep(800);
            }
            if (m.failure.what) break;
            if (fault) {
                if (++retries[1] > MAX_RETRIES_PER_BOARD) {
                    puts("LIMIT board1 repeated_fault parked");
                    break;
                }
                int r = recoverBoard(m, d, 1);
                if (r < 0) break;
                if (r == 0) {
                    puts("LIMIT board1 recovery_failed parked");
                    break;
                }
                ++recoveries;
                mcpTarget = m.s[1].y;
                printf("RESUME board1 from measured=%d,%d\n", m.s[1].x, m.s[1].y);
                continue;
            }
            bool arrived = m.s[1].y >= nextY - ARRIVE_TOL;
            printf("feedback board1 th_mcp target=%d measured=%d th_dip target=%d measured=%d "
                   "current=%d,%d peak=%d,%d elapsed_ms=%ld\n",
                   nextY, m.s[1].y, nextX, m.s[1].x, m.s[1].c1, m.s[1].c2,
                   m.peakX[1], m.peakY[1], ms() - sent);
            fflush(stdout);
            mcpTarget = nextY;
            if (!arrived) {
                puts("LIMIT board1 stalled_no_fault");
                break;
            }
            if (m.peakX[1] > SOFT_CURRENT_MA || m.peakY[1] > SOFT_CURRENT_MA) {
                puts("LIMIT board1 soft_current");
                break;
            }
            done = m.s[1].y >= FLEX_GOAL - ARRIVE_TOL;
        }
    }
    if (!m.failure.what) {
        long hold = ms();
        while (ms() - hold < 1500) {
            if (!poll(m, d, false)) break;
            usleep(800);
        }
        if (!m.failure.what) puts("HOLD_CHECK stable=1 duration_ms=1500");
    }
    if (m.failure.what)
        printf("ABORT %s board=%d detail=%d\n", m.failure.what, m.failure.board,
               m.failure.detail);
    report(m, "final");
    printf("thumb_result fault_frames=%d recoveries=%d board1_retries=%d board2_retries=%d\n",
           m.faultFrames, recoveries, retries[1], retries[2]);
    return m.failure.what ? 12 : 0;
}
