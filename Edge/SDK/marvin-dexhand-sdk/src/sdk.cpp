#include "marvin_hand/sdk.hpp"
#include "MarvinSDK.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <unistd.h>

namespace marvin_hand {
namespace {
using Clock = std::chrono::steady_clock;
long nowMs() {
    return std::chrono::duration_cast<std::chrono::milliseconds>(
               Clock::now().time_since_epoch())
        .count();
}
void append(std::string& s, const char* fmt, ...) {
    char buf[512];
    va_list ap;
    va_start(ap, fmt);
    std::vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    if (!s.empty()) s += '\n';
    s += buf;
}
struct FeedbackEnableGuard {
    RobotSession* session;
    int firstBoard;
    int lastBoard;
    ~FeedbackEnableGuard() {
        for (int j = firstBoard; j <= lastBoard; ++j) session->setHandTelemetry(j, false);
    }
};
}  // namespace

bool ServoErrors::clean() const {
    for (long v : left)
        if (v) return false;
    for (long v : right)
        if (v) return false;
    return true;
}

struct RobotSession::Impl {
    bool connected = true;
    long lastArmPoll = 0;
};

std::unique_ptr<RobotSession> RobotSession::open(std::string& error) {
    int order = -1;
    if (CheckSDKTypeCompat(&order) < 0 || order != 0) {
        error = "CheckSDKTypeCompat failed or non-little-endian ABI";
        return nullptr;
    }
    if (!OnLinkTo(192, 168, 1, 190)) {
        error = "OnLinkTo(192.168.1.190) failed (link/controller busy or unreachable)";
        return nullptr;
    }
    auto impl = std::make_unique<Impl>();
    OnLocalLogOff();
    usleep(300000);
    return std::unique_ptr<RobotSession>(new RobotSession(std::move(impl)));
}
RobotSession::RobotSession(std::unique_ptr<Impl> impl) : impl_(std::move(impl)) {}
RobotSession::~RobotSession() {
    if (impl_ && impl_->connected) OnRelease();
}

bool RobotSession::snapshot(RobotSnapshot& out) {
    DCSS d{};
    if (!OnGetBuf(&d)) return false;
    out.frameSerial = d.m_Out[0].m_OutFrameSerial;
    for (int i = 0; i < 2; ++i) {
        auto& a = out.arms[i];
        a.state = d.m_State[i].m_CurState;
        a.command = d.m_State[i].m_CmdState;
        a.error = d.m_State[i].m_ERRCode;
        a.pdo = d.m_Out[i].m_EST_Cart_FN[3];
        for (int j = 0; j < 7; ++j) {
            a.jointDeg[j] = d.m_Out[i].m_FB_Joint_Pos[j];
            a.temperature[j] = d.m_Out[i].m_FB_Joint_Them[j];
        }
    }
    return true;
}
bool RobotSession::servoErrors(ServoErrors& out) {
    long a[7] = {}, b[7] = {};
    OnGetServoErr_A(a);
    usleep(10000);
    OnGetServoErr_B(b);
    for (int i = 0; i < 7; ++i) {
        out.left[i] = a[i];
        out.right[i] = b[i];
    }
    return true;
}
bool RobotSession::clearControllerErrors() {
    ClearErr();
    usleep(800000);
    return true;
}
bool RobotSession::disableArms() {
    bool a = Disable('A');
    bool b = Disable('B');
    usleep(800000);
    return a && b;
}
bool RobotSession::enableArmsPosition(int velocityPct, int accelerationPct, int timeoutMs) {
    if (!SetJointMode('A', velocityPct, accelerationPct)) return false;
    usleep(500000);
    if (!SetJointMode('B', velocityPct, accelerationPct)) return false;
    const long start = nowMs();
    RobotSnapshot s{};
    while (nowMs() - start < timeoutMs) {
        usleep(250000);
        if (snapshot(s) && s.arms[0].positionReady() && s.arms[1].positionReady()) return true;
    }
    return false;
}
bool RobotSession::setHandTelemetry(int board, bool enable) {
    if (!validBoard(board)) return false;
    auto f = encodeFeedbackConfig(board, enable);
    bool ok = OnSetChDataA(const_cast<unsigned char*>(f.data()), 9, 1);
    usleep(12000);
    return ok;
}
bool RobotSession::setHandTelemetryAll(bool enable) {
    bool ok = true;
    for (int b = 1; b <= 6; ++b) ok = setHandTelemetry(b, enable) && ok;
    return ok;
}
bool RobotSession::clearHandBoard(int board) {
    if (!validBoard(board)) return false;
    auto f = encodeClearError(board);
    bool ok = OnSetChDataA(const_cast<unsigned char*>(f.data()), 9, 1);
    usleep(15000);
    return ok;
}
bool RobotSession::send(const HandCommand& c) {
    if (!validBoard(c.board) || c.enableMask < 1 || c.enableMask > 3) return false;
    if (c.current1 < 10 || c.current2 < 10) return false;
    if (c.speed1 > 32767 || c.speed2 > 32767) return false;
    auto f = encodeMotion(c);
    bool ok = OnSetChDataA(const_cast<unsigned char*>(f.data()), 16, 1);
    usleep(15000);
    return ok;
}
bool RobotSession::readHandFrame(HandFrame& out) {
    unsigned char data[256] = {};
    long channel = 1;
    long n = OnGetChDataA(data, &channel);
    if (n <= 0) return false;
    out = parseHandFrame(data, n, channel);
    return true;
}
int RobotSession::drainHandFrames(HandFrame* last) {
    int count = 0;
    HandFrame f;
    while (readHandFrame(f)) {
        ++count;
        if (last) *last = f;
    }
    return count;
}
bool RobotSession::recoverHandBoard(int board, const SafetyPolicy& policy,
                                    int* residualFaultFrames) {
    if (!validBoard(board) || !clearHandBoard(board)) return false;
    const long start = nowMs();
    long healthySince = 0;
    long lastGood = 0;
    int residual = 0;
    HandFrame f;
    while (nowMs() - start < policy.recoveryTimeoutMs) {
        while (readHandFrame(f)) {
            long now = nowMs();
            if (f.kind == FrameKind::FaultEvent) ++residual;
            if (f.kind == FrameKind::MotionFeedback && f.board == board &&
                !f.zeroPayload && !isMotorError(f)) {
                lastGood = now;
            }
        }
        if (lastGood > start) {
            if (!healthySince) healthySince = nowMs();
            if (nowMs() - healthySince >= policy.recoveryHealthyMs) {
                if (residualFaultFrames) *residualFaultFrames = residual;
                return true;
            }
        } else {
            healthySince = 0;
        }
        usleep(800);
    }
    if (residualFaultFrames) *residualFaultFrames = residual;
    return false;
}

MotionReport RobotSession::graspThumbSequential(int rotGoalRaw, int flexGoalRaw, const SafetyPolicy& p) {
    MotionReport out;
    std::string& log = out.detail;
    if (rotGoalRaw < 0 || rotGoalRaw > 15000 || flexGoalRaw < 0 || flexGoalRaw > 9000) {
        out.aborted = true;
        log = "goal out of official range: th_rot 0..15000, th_mcp/th_dip 0..9000";
        return out;
    }
    FeedbackEnableGuard guard{this, 1, 2};
    if (!setHandTelemetry(1, true) || !setHandTelemetry(2, true)) {
        out.aborted = true;
        log = "could not enable thumb telemetry";
        return out;
    }
    struct State {
        HandFrame f;
        long last = 0;
        int frames = 0, peak1 = 0, peak2 = 0;
        bool bad = false;
    } st[3];
    int lastFaultBoard = 0;
    bool aborted = false;
    long lastArmCheck = 0;
    auto pollOnce = [&]() {
        HandFrame f;
        while (readHandFrame(f)) {
            if (f.kind == FrameKind::FaultEvent) {
                lastFaultBoard = f.board;
                ++out.faultFrames;
                append(log, "fault_frame board=%d raw=%02x%02x%02x%02x", f.board,
                       f.rawPrefix[0], f.rawPrefix[1], f.rawPrefix[2], f.rawPrefix[3]);
            } else if (f.kind == FrameKind::MotionFeedback &&
                       (f.board == 1 || f.board == 2) && !f.zeroPayload) {
                auto& s = st[f.board];
                s.f = f;
                s.last = nowMs();
                ++s.frames;
                s.peak1 = std::max(s.peak1, std::abs((int)f.current1));
                s.peak2 = std::max(s.peak2, std::abs((int)f.current2));
                s.bad = isMotorError(f);
                if (s.peak1 > p.hardCurrentMa || s.peak2 > p.hardCurrentMa) {
                    aborted = true;
                    append(log, "hard_current_limit board=%d peak=%d,%d", f.board, s.peak1, s.peak2);
                }
            }
        }
        long now = nowMs();
        if (!lastArmCheck || now - lastArmCheck >= 200) {
            lastArmCheck = now;
            RobotSnapshot snap{};
            if (!snapshot(snap) || !snap.arms[0].positionReady() || !snap.arms[1].positionReady()) {
                aborted = true;
                append(log, "arm_controller_not_healthy_position");
            }
        }
    };
    auto recover = [&](int board) {
        append(log, "recovery board=%d action=CLEAR_ERROR", board);
        if (!clearHandBoard(board)) return false;
        lastFaultBoard = 0;
        const long start = nowMs();
        long healthySince = 0;
        while (nowMs() - start < p.recoveryTimeoutMs) {
            pollOnce();
            if (aborted) return false;
            if (lastFaultBoard) lastFaultBoard = 0;
            const auto& s = st[board];
            bool freshHealthy = s.last > start && !s.bad && !isMotorError(s.f);
            if (freshHealthy) {
                if (!healthySince) healthySince = nowMs();
                if (nowMs() - healthySince >= p.recoveryHealthyMs) {
                    append(log, "recovery board=%d success elapsed_ms=%ld", board, nowMs() - start);
                    return true;
                }
            } else {
                healthySince = 0;
            }
            usleep(800);
        }
        append(log, "recovery board=%d success=0", board);
        return false;
    };
    auto healthyEnough = [&](int board) {
        return st[board].frames >= 5 && st[board].last && nowMs() - st[board].last <= p.feedbackTimeoutMs;
    };
    long warm = nowMs();
    while (nowMs() - warm < 900) {
        pollOnce();
        if (aborted) break;
        usleep(800);
    }
    if (aborted || !healthyEnough(1) || !healthyEnough(2)) {
        out.aborted = true;
        append(log, "baseline_failed abort=%d healthy1=%d healthy2=%d", aborted,
               healthyEnough(1), healthyEnough(2));
        out.lastPos1 = st[1].f.pos1;
        out.lastPos2 = st[1].f.pos2;
        return out;
    }
    append(log, "baseline th_dip=%d th_mcp=%d th_rot=%d", st[1].f.pos1, st[1].f.pos2,
           st[2].f.pos1);
    for (int j = 1; j <= 2; ++j) {
        if (st[j].bad && recover(j)) ++out.recoveries;
    }
    int retries[3] = {};
    bool rotReached = st[2].f.pos1 >= rotGoalRaw - p.arrivalTolerance;
    // ---- phase 1: th_rot, board 2 motor1 only ----
    int rotTarget = st[2].f.pos1;
    while (!rotReached && !aborted && !out.parkedByFault) {
        int next = std::min(rotGoalRaw, std::max(rotTarget, (int)st[2].f.pos1) + p.stepCounts);
        HandCommand c;
        c.board = 2;
        c.mode = ControlMode::ImpedanceGrasp;
        c.enableMask = 0x01;
        c.pos1 = next;
        c.pos2 = 0;
        c.speed1 = c.speed2 = p.speed;
        c.current1 = c.current2 = p.currentMa;
        if (!send(c)) {
            out.aborted = true;
            append(log, "send_rejected board2");
            break;
        }
        out.attempted = true;
        long sent = nowMs();
        bool arrived = false, fault = false;
        while (nowMs() - sent < p.settleTimeoutMs) {
            pollOnce();
            if (aborted) break;
            if (lastFaultBoard == 2 || st[2].bad) {
                fault = true;
                break;
            }
            if (nowMs() - sent >= p.minStepMs && st[2].f.pos1 >= next - p.arrivalTolerance) {
                arrived = true;
                break;
            }
            usleep(800);
        }
        if (aborted) break;
        if (fault) {
            append(log, "FAULT_EVENT board2 th_rot attempt=%d", ++retries[2]);
            if (retries[2] > p.maxRecoveriesPerBoard) {
                out.parkedByFault = true;
                append(log, "park board2 max_recoveries");
                break;
            }
            if (!recover(2)) {
                out.parkedByFault = true;
                append(log, "park board2 recovery_failed");
                break;
            }
            ++out.recoveries;
            rotTarget = st[2].f.pos1;
            continue;
        }
        append(log, "th_rot target=%d measured=%d peak=%d,%d ms=%ld", next, st[2].f.pos1,
               st[2].peak1, st[2].peak2, nowMs() - sent);
        rotTarget = next;
        if (!arrived) {
            append(log, "LIMIT th_rot settled_or_stalled latest=%d", st[2].f.pos1);
            break;
        }
        if (st[2].peak1 > p.softCurrentMa || st[2].peak2 > p.softCurrentMa) {
            append(log, "LIMIT th_rot soft_current");
            break;
        }
        rotReached = st[2].f.pos1 >= rotGoalRaw - p.arrivalTolerance;
    }
    if (!aborted && rotReached) append(log, "th_rot goal reached");
    // ---- phase 2: th_mcp active, th_dip coupled ----
    bool flexReached = st[1].f.pos2 >= flexGoalRaw - p.arrivalTolerance;
    if (!aborted && !out.parkedByFault) {
        const int holdDip = st[1].f.pos1;
        int mcpTarget = st[1].f.pos2;
        while (!flexReached && !aborted && !out.parkedByFault) {
            int nextY = std::min(flexGoalRaw, std::max(mcpTarget, (int)st[1].f.pos2) + p.stepCounts);
            int nextX = std::max(holdDip, nextY);
            HandCommand c;
            c.board = 1;
            c.mode = ControlMode::ImpedanceGrasp;
            c.enableMask = 0x03;
            c.pos1 = nextX;
            c.pos2 = nextY;
            c.speed1 = c.speed2 = p.speed;
            c.current1 = c.current2 = p.currentMa;
            if (!send(c)) {
                out.aborted = true;
                append(log, "send_rejected board1");
                break;
            }
            out.attempted = true;
            long sent = nowMs();
            bool arrived = false, fault = false;
            while (nowMs() - sent < p.settleTimeoutMs) {
                pollOnce();
                if (aborted) break;
                if (lastFaultBoard == 1 || st[1].bad) {
                    fault = true;
                    break;
                }
                if (nowMs() - sent >= p.minStepMs && st[1].f.pos2 >= nextY - p.arrivalTolerance) {
                    arrived = true;
                    break;
                }
                usleep(800);
            }
            if (aborted) break;
            if (fault) {
                append(log, "FAULT_EVENT board1 th_mcp/th_dip attempt=%d", ++retries[1]);
                if (retries[1] > p.maxRecoveriesPerBoard) {
                    out.parkedByFault = true;
                    append(log, "park board1 max_recoveries");
                    break;
                }
                if (!recover(1)) {
                    out.parkedByFault = true;
                    append(log, "park board1 recovery_failed");
                    break;
                }
                ++out.recoveries;
                mcpTarget = st[1].f.pos2;
                continue;
            }
            append(log, "th_mcp target=%d measured=%d th_dip target=%d measured=%d peak=%d,%d ms=%ld",
                   nextY, st[1].f.pos2, nextX, st[1].f.pos1, st[1].peak1, st[1].peak2,
                   nowMs() - sent);
            mcpTarget = nextY;
            if (!arrived) {
                append(log, "LIMIT th_mcp settled_or_stalled latest=%d", st[1].f.pos2);
                break;
            }
            if (st[1].peak1 > p.softCurrentMa || st[1].peak2 > p.softCurrentMa) {
                append(log, "LIMIT board1 soft_current");
                break;
            }
            flexReached = st[1].f.pos2 >= flexGoalRaw - p.arrivalTolerance;
        }
    }
    if (!aborted && flexReached) append(log, "th_mcp goal reached");
    out.lastPos1 = st[1].f.pos1;
    out.lastPos2 = st[1].f.pos2;
    out.aborted = aborted;
    out.goalReached = rotReached && flexReached && !aborted && !out.parkedByFault;
    if (!aborted) {
        long hold = nowMs();
        while (nowMs() - hold < 1500) {
            pollOnce();
            usleep(800);
        }
        append(log, "hold_check final th_dip=%d th_mcp=%d th_rot=%d", st[1].f.pos1,
               st[1].f.pos2, st[2].f.pos1);
    }
    return out;
}

HandResetReport RobotSession::resetHandJointsZeroSequential(const SafetyPolicy& p) {
    HandResetReport out;
    std::string& log = out.detail;
    FeedbackEnableGuard guard{this, 1, 6};
    if (!setHandTelemetryAll(true)) {
        out.aborted = true;
        log = "could not enable telemetry for boards 1..6";
        return out;
    }
    struct State {
        HandFrame f;
        long last = 0;
        int frames = 0, peak1 = 0, peak2 = 0;
        bool bad = false;
    };
    std::array<State, 7> st{};
    int lastFaultBoard = 0;
    bool aborted = false;
    long lastArmCheck = 0;
    auto pollOnce = [&]() {
        HandFrame f;
        while (readHandFrame(f)) {
            if (f.kind == FrameKind::FaultEvent) {
                lastFaultBoard = f.board;
                ++out.faultFrames;
                append(log, "fault_frame board=%d raw=%02x%02x%02x%02x%02x%02x", f.board,
                       f.rawPrefix[0], f.rawPrefix[1], f.rawPrefix[2], f.rawPrefix[3],
                       f.rawPrefix[4], f.rawPrefix[5]);
            } else if (f.kind == FrameKind::MotionFeedback && f.board >= 1 && f.board <= 6 &&
                       !f.zeroPayload) {
                auto& s = st[f.board];
                s.f = f;
                s.last = nowMs();
                ++s.frames;
                s.peak1 = std::max(s.peak1, std::abs((int)f.current1));
                s.peak2 = std::max(s.peak2, std::abs((int)f.current2));
                s.bad = isMotorError(f);
                if (s.peak1 > p.hardCurrentMa || s.peak2 > p.hardCurrentMa) {
                    aborted = true;
                    append(log, "hard_current_limit board=%d peak=%d,%d", f.board, s.peak1, s.peak2);
                }
            }
        }
        long now = nowMs();
        if (!lastArmCheck || now - lastArmCheck >= 200) {
            lastArmCheck = now;
            RobotSnapshot snap{};
            if (!snapshot(snap) || !snap.arms[0].positionReady() || !snap.arms[1].positionReady()) {
                aborted = true;
                append(log, "arm_controller_not_healthy_position");
            }
        }
    };
    auto recover = [&](int board) {
        append(log, "recovery board=%d action=CLEAR_ERROR", board);
        if (!clearHandBoard(board)) return false;
        lastFaultBoard = 0;
        const long start = nowMs();
        long healthySince = 0;
        while (nowMs() - start < p.recoveryTimeoutMs) {
            pollOnce();
            if (aborted) return false;
            lastFaultBoard = 0;  // residual frames from the fault are discarded
            const auto& s = st[board];
            bool freshHealthy = s.last > start && !s.bad && !isMotorError(s.f);
            if (freshHealthy) {
                if (!healthySince) healthySince = nowMs();
                if (nowMs() - healthySince >= p.recoveryHealthyMs) {
                    append(log, "recovery board=%d success elapsed_ms=%ld pos=%d,%d", board,
                           nowMs() - start, s.f.pos1, s.f.pos2);
                    return true;
                }
            } else {
                healthySince = 0;
            }
            usleep(800);
        }
        append(log, "recovery board=%d success=0", board);
        return false;
    };
    auto fresh = [&](int j) {
        return st[j].frames >= 5 && st[j].last && nowMs() - st[j].last <= p.feedbackTimeoutMs;
    };
    long warm = nowMs();
    while (nowMs() - warm < 1000) {
        pollOnce();
        if (aborted) break;
        usleep(800);
    }
    for (int j = 1; j <= 6; ++j) {
        if (!fresh(j)) {
            aborted = true;
            append(log, "baseline_missing_or_stale board=%d frames=%d", j, st[j].frames);
        }
    }
    if (aborted) {
        out.aborted = true;
        append(log, "aborted_before_motion");
        return out;
    }
    std::string baselineText = [&]() {
        std::string s;
        char b[160];
        for (int j = 1; j <= 6; ++j) {
            std::snprintf(b, sizeof(b), "%s%d:%d,%d(e%d)", j > 1 ? " " : "", j, st[j].f.pos1,
                          st[j].f.pos2, st[j].f.errorFlags[0] ? st[j].f.errorFlags[0] : st[j].f.errorFlags[1]);
            s += b;
        }
        return s;
    }();
    append(log, "baseline %s", baselineText.c_str());
    for (int j = 1; j <= 6; ++j) {
        if (!st[j].bad) continue;
        if (recover(j)) ++out.recoveries;
        else out.parkedByFault[j] = true;
    }
    // Single invocation performs bounded outer convergence sweeps. An axis that
    // misses one settle window is retried next sweep from fresh measured data.
    // Only resetNoProgressRounds consecutive sweeps without real progress park it.
    int retries[7] = {};
    int stallX[7] = {}, stallY[7] = {};
    const int maxRounds = std::max(1, p.resetMaxRounds);
    const int noProgressLimit = std::max(1, p.resetNoProgressRounds);
    const int progressCounts = std::max(1, p.resetProgressCounts);
    for (int round = 1; round <= maxRounds && !aborted; ++round) {
        out.roundsUsed = round;
        int roundStartX[7] = {}, roundStartY[7] = {};
        bool anyEligible = false;
        for (int j = 1; j <= 6 && !aborted; ++j) {
            if (out.parkedByFault[j]) continue;
            roundStartX[j] = st[j].f.pos1;
            roundStartY[j] = st[j].f.pos2;
            const bool eligibleX = roundStartX[j] > p.arrivalTolerance && stallX[j] < noProgressLimit;
            const bool eligibleY = roundStartY[j] > p.arrivalTolerance && stallY[j] < noProgressLimit;
            if (!eligibleX && !eligibleY) continue;
            anyEligible = true;
            int cmdX = roundStartX[j], cmdY = roundStartY[j];
            // Ineligible axes are still included in the per-board command with
            // a hold-at-measured target; they are never ramped further.
            bool limitedX = !eligibleX, limitedY = !eligibleY;
            bool softStopped = false;
            append(log, "ROUND %d BEGIN board%d start=%d,%d eligible=%d,%d stallRounds=%d,%d",
                   round, j, cmdX, cmdY, eligibleX ? 1 : 0, eligibleY ? 1 : 0, stallX[j],
                   stallY[j]);
            while (!aborted && !out.parkedByFault[j] &&
                   ((!limitedX && (int)st[j].f.pos1 > p.arrivalTolerance) ||
                    (!limitedY && (int)st[j].f.pos2 > p.arrivalTolerance))) {
                bool canX = !limitedX && cmdX > 0 && (int)st[j].f.pos1 <= cmdX + p.arrivalTolerance;
                bool canY = !limitedY && cmdY > 0 && (int)st[j].f.pos2 <= cmdY + p.arrivalTolerance;
                if (!canX && !canY) {
                    if (!limitedX && cmdX > 0) limitedX = true;
                    if (!limitedY && cmdY > 0) limitedY = true;
                    if ((limitedX || cmdX == 0) && (limitedY || cmdY == 0)) break;
                }
                if (canX) cmdX = std::max(0, std::min(cmdX, (int)st[j].f.pos1) - p.stepCounts);
                if (canY) cmdY = std::max(0, std::min(cmdY, (int)st[j].f.pos2) - p.stepCounts);
                HandCommand c;
                c.board = j;
                c.mode = ControlMode::CascadedPid;
                c.enableMask = 0x03;
                c.pos1 = cmdX;
                c.pos2 = cmdY;
                c.speed1 = c.speed2 = p.speed;
                c.current1 = c.current2 = p.currentMa;
                if (!send(c)) {
                    aborted = true;
                    append(log, "send_rejected board=%d", j);
                    break;
                }
                out.attempted = true;
                long sent = nowMs();
                bool fault = false, arrived = false;
                while (nowMs() - sent < p.settleTimeoutMs) {
                    pollOnce();
                    if (aborted) break;
                    if (lastFaultBoard == j || st[j].bad) {
                        fault = true;
                        break;
                    }
                    if (nowMs() - sent >= p.minStepMs) {
                        bool okX = !canX || (int)st[j].f.pos1 <= cmdX + p.arrivalTolerance;
                        bool okY = !canY || (int)st[j].f.pos2 <= cmdY + p.arrivalTolerance;
                        if (okX && okY) {
                            arrived = true;
                            break;
                        }
                    }
                    usleep(800);
                }
                if (aborted) break;
                if (fault) {
                    append(log, "FAULT_EVENT board%d reset attempt=%d", j, ++retries[j]);
                    if (retries[j] > p.maxRecoveriesPerBoard) {
                        out.parkedByFault[j] = true;
                        append(log, "park board%d max_recoveries pos=%d,%d", j, st[j].f.pos1,
                               st[j].f.pos2);
                        break;
                    }
                    if (!recover(j)) {
                        out.parkedByFault[j] = true;
                        append(log, "park board%d recovery_failed", j);
                        break;
                    }
                    ++out.recoveries;
                    cmdX = st[j].f.pos1;
                    cmdY = st[j].f.pos2;
                    limitedX = !eligibleX;
                    limitedY = !eligibleY;
                    append(log, "RESUME board%d from=%d,%d", j, cmdX, cmdY);
                    continue;
                }
                append(log, "reset board%d target=%d,%d measured=%d,%d peak=%d,%d ms=%ld", j,
                       cmdX, cmdY, st[j].f.pos1, st[j].f.pos2, st[j].peak1, st[j].peak2,
                       nowMs() - sent);
                if (!arrived) {
                    if (canX && !((int)st[j].f.pos1 <= cmdX + p.arrivalTolerance)) limitedX = true;
                    if (canY && !((int)st[j].f.pos2 <= cmdY + p.arrivalTolerance)) limitedY = true;
                }
                if (st[j].peak1 > p.softCurrentMa || st[j].peak2 > p.softCurrentMa) {
                    limitedX = limitedY = true;
                    softStopped = true;
                    append(log, "LIMIT board%d soft_current peak=%d,%d", j, st[j].peak1, st[j].peak2);
                }
            }
            if (aborted) break;
            if (!out.parkedByFault[j]) {
                if (softStopped) {
                    stallX[j] = stallY[j] = noProgressLimit;
                } else {
                    if (eligibleX) {
                        bool progressed = (int)st[j].f.pos1 <= roundStartX[j] - progressCounts ||
                                          (int)st[j].f.pos1 <= p.arrivalTolerance;
                        stallX[j] = progressed ? 0 : stallX[j] + 1;
                    }
                    if (eligibleY) {
                        bool progressed = (int)st[j].f.pos2 <= roundStartY[j] - progressCounts ||
                                          (int)st[j].f.pos2 <= p.arrivalTolerance;
                        stallY[j] = progressed ? 0 : stallY[j] + 1;
                    }
                }
                out.reached[j] = st[j].f.pos1 <= p.arrivalTolerance &&
                                 st[j].f.pos2 <= p.arrivalTolerance;
                append(log, "ROUND %d END board%d final=%d,%d reached_zero=%d stallRounds=%d,%d "
                            "peak=%d,%d%s",
                       round, j, st[j].f.pos1, st[j].f.pos2, out.reached[j] ? 1 : 0, stallX[j],
                       stallY[j], st[j].peak1, st[j].peak2,
                       softStopped ? " soft_current_stop=1" : "");
            }
        }
        if (aborted) break;
        std::string positions;
        char cell[80];
        bool allDone = true;
        for (int j = 1; j <= 6; ++j) {
            std::snprintf(cell, sizeof(cell), "%s%d:%d,%d", j > 1 ? " " : "", j, st[j].f.pos1,
                          st[j].f.pos2);
            positions += cell;
            bool eligibleX = !out.parkedByFault[j] && st[j].f.pos1 > p.arrivalTolerance &&
                             stallX[j] < noProgressLimit;
            bool eligibleY = !out.parkedByFault[j] && st[j].f.pos2 > p.arrivalTolerance &&
                             stallY[j] < noProgressLimit;
            if (eligibleX || eligibleY) allDone = false;
        }
        append(log, "ROUND_SUMMARY round=%d max=%d any_eligible=%d all_converged_or_plateau=%d "
                    "positions=%s",
               round, maxRounds, anyEligible ? 1 : 0, allDone ? 1 : 0, positions.c_str());
        if (!anyEligible || allDone) break;
    }
    if (!aborted) {
        long settle = nowMs();
        while (nowMs() - settle < 1500) {
            pollOnce();
            if (aborted) break;
            usleep(800);
        }
        append(log, "final_settle_ms=1500");
    }
    out.aborted = aborted;
    for (int j = 1; j <= 6; ++j) {
        out.finalPos1[j] = st[j].f.pos1;
        out.finalPos2[j] = st[j].f.pos2;
        out.reached[j] = !out.parkedByFault[j] &&
                         out.finalPos1[j] <= p.arrivalTolerance &&
                         out.finalPos2[j] <= p.arrivalTolerance;
        if (out.reached[j])
            ++out.boardsAtZero;
    }
    out.allZero = !aborted && out.boardsAtZero == 6;
    return out;
}

FistReport RobotSession::makeFistSequential(const FistTargets& targets, const SafetyPolicy& p) {
    FistReport out;
    std::string& log = out.detail;
    if (targets.thRot < 0 || targets.thRot > 15000 || targets.thDip < 0 || targets.thDip > 9000 ||
        targets.thMcp < 0 || targets.thMcp > 9000 || targets.fingerDip < 0 || targets.fingerDip > 9000 ||
        targets.fingerMcp < 0 || targets.fingerMcp > 9000) {
        out.aborted = true;
        log = "fist target outside official angle range";
        return out;
    }
    FeedbackEnableGuard guard{this, 1, 6};
    if (!setHandTelemetryAll(true)) {
        out.aborted = true;
        log = "could not enable telemetry for boards 1..6";
        return out;
    }
    struct State {
        HandFrame f;
        long last = 0;
        int frames = 0, peak1 = 0, peak2 = 0;
        bool bad = false;
    };
    std::array<State, 7> st{};
    int lastFaultBoard = 0;
    bool aborted = false;
    long lastArmCheck = 0;
    auto pollOnce = [&]() {
        HandFrame f;
        while (readHandFrame(f)) {
            if (f.kind == FrameKind::FaultEvent) {
                lastFaultBoard = f.board;
                ++out.faultFrames;
                append(log, "fault_frame board=%d raw=%02x%02x%02x%02x%02x%02x", f.board,
                       f.rawPrefix[0], f.rawPrefix[1], f.rawPrefix[2], f.rawPrefix[3],
                       f.rawPrefix[4], f.rawPrefix[5]);
            } else if (f.kind == FrameKind::MotionFeedback && f.board >= 1 && f.board <= 6 &&
                       !f.zeroPayload) {
                auto& s = st[f.board];
                s.f = f;
                s.last = nowMs();
                ++s.frames;
                s.peak1 = std::max(s.peak1, std::abs((int)f.current1));
                s.peak2 = std::max(s.peak2, std::abs((int)f.current2));
                s.bad = isMotorError(f);
                if (s.peak1 > p.hardCurrentMa || s.peak2 > p.hardCurrentMa) {
                    aborted = true;
                    append(log, "hard_current_limit board=%d peak=%d,%d", f.board, s.peak1, s.peak2);
                }
            }
        }
        long now = nowMs();
        if (!lastArmCheck || now - lastArmCheck >= 200) {
            lastArmCheck = now;
            RobotSnapshot snap{};
            if (!snapshot(snap) || !snap.arms[0].positionReady() || !snap.arms[1].positionReady()) {
                aborted = true;
                append(log, "arm_controller_not_healthy_position");
            }
        }
    };
    auto recover = [&](int board) {
        append(log, "recovery board=%d action=CLEAR_ERROR", board);
        if (!clearHandBoard(board)) return false;
        lastFaultBoard = 0;
        const long start = nowMs();
        long healthySince = 0;
        while (nowMs() - start < p.recoveryTimeoutMs) {
            pollOnce();
            if (aborted) return false;
            lastFaultBoard = 0;
            const auto& s = st[board];
            bool freshHealthy = s.last > start && !s.bad && !isMotorError(s.f);
            if (freshHealthy) {
                if (!healthySince) healthySince = nowMs();
                if (nowMs() - healthySince >= p.recoveryHealthyMs) {
                    append(log, "recovery board=%d success elapsed_ms=%ld pos=%d,%d", board,
                           nowMs() - start, s.f.pos1, s.f.pos2);
                    return true;
                }
            } else {
                healthySince = 0;
            }
            usleep(800);
        }
        append(log, "recovery board=%d success=0", board);
        return false;
    };
    auto fresh = [&](int j) {
        return st[j].frames >= 5 && st[j].last && nowMs() - st[j].last <= p.feedbackTimeoutMs;
    };
    long warm = nowMs();
    while (nowMs() - warm < 1000) {
        pollOnce();
        if (aborted) break;
        usleep(800);
    }
    for (int j = 1; j <= 6; ++j) {
        if (!fresh(j)) {
            aborted = true;
            append(log, "baseline_missing_or_stale board=%d frames=%d", j, st[j].frames);
        }
    }
    if (aborted) {
        out.aborted = true;
        append(log, "aborted_before_motion");
        return out;
    }
    const int goalX[7] = {0, targets.thDip, targets.thRot, targets.fingerDip, targets.fingerDip,
                          targets.fingerDip, targets.fingerDip};
    const int goalY[7] = {0, targets.thMcp, 0, targets.fingerMcp, targets.fingerMcp,
                          targets.fingerMcp, targets.fingerMcp};
    const bool activeX[7] = {false, true, true, true, true, true, true};
    // Board2 motor2 is ff_spr (spread), deliberately not part of the fist.
    const bool activeY[7] = {false, true, false, true, true, true, true};
    append(log, "fist_targets th_rot=%d th_mcp=%d th_dip=%d finger_mcp=%d finger_dip=%d mode=0x77",
           targets.thRot, targets.thMcp, targets.thDip, targets.fingerMcp, targets.fingerDip);
    {
        std::string baselineText;
        char b[160];
        for (int j = 1; j <= 6; ++j) {
            std::snprintf(b, sizeof(b), "%s%d:%d,%d(e%d)", j > 1 ? " " : "", j, st[j].f.pos1,
                          st[j].f.pos2, st[j].f.errorFlags[0] ? st[j].f.errorFlags[0] : st[j].f.errorFlags[1]);
            baselineText += b;
        }
        append(log, "baseline %s", baselineText.c_str());
    }
    for (int j = 1; j <= 6; ++j) {
        if (!st[j].bad) continue;
        if (recover(j)) ++out.recoveries;
        else out.parkedByFault[j] = true;
    }
    int retries[7] = {}, stallX[7] = {}, stallY[7] = {};
    bool softStop[7] = {};
    const int maxRounds = std::max(1, p.resetMaxRounds);
    const int noProgressLimit = std::max(1, p.resetNoProgressRounds);
    const int progressCounts = std::max(1, p.resetProgressCounts);
    auto reachedAxis = [&](int j, bool y) {
        if (y) return !activeY[j] || (int)st[j].f.pos2 >= goalY[j] - p.arrivalTolerance;
        return !activeX[j] || (int)st[j].f.pos1 >= goalX[j] - p.arrivalTolerance;
    };
    for (int round = 1; round <= maxRounds && !aborted; ++round) {
        out.roundsUsed = round;
        int roundStartX[7] = {}, roundStartY[7] = {};
        bool anyEligible = false;
        for (int j = 1; j <= 6 && !aborted; ++j) {
            if (out.parkedByFault[j]) continue;
            roundStartX[j] = st[j].f.pos1;
            roundStartY[j] = st[j].f.pos2;
            const bool eligibleX = activeX[j] && !softStop[j] &&
                                   (int)st[j].f.pos1 < goalX[j] - p.arrivalTolerance &&
                                   stallX[j] < noProgressLimit;
            const bool eligibleY = activeY[j] && !softStop[j] &&
                                   (int)st[j].f.pos2 < goalY[j] - p.arrivalTolerance &&
                                   stallY[j] < noProgressLimit;
            if (!eligibleX && !eligibleY) continue;
            anyEligible = true;
            int cmdX = roundStartX[j], cmdY = roundStartY[j];
            bool limitedX = !eligibleX, limitedY = !eligibleY;
            bool localSoftStop = false;
            append(log, "ROUND %d BEGIN board%d start=%d,%d eligible=%d,%d stallRounds=%d,%d",
                   round, j, cmdX, cmdY, eligibleX ? 1 : 0, eligibleY ? 1 : 0, stallX[j], stallY[j]);
            while (!aborted && !out.parkedByFault[j] &&
                   ((!limitedX && (int)st[j].f.pos1 < goalX[j] - p.arrivalTolerance) ||
                    (!limitedY && (int)st[j].f.pos2 < goalY[j] - p.arrivalTolerance))) {
                bool canX = !limitedX && cmdX < goalX[j] && (int)st[j].f.pos1 >= cmdX - p.arrivalTolerance;
                bool canY = !limitedY && cmdY < goalY[j] && (int)st[j].f.pos2 >= cmdY - p.arrivalTolerance;
                if (!canX && !canY) break;
                if (canX) cmdX = std::min(goalX[j], std::max(cmdX, (int)st[j].f.pos1) + p.stepCounts);
                if (canY) cmdY = std::min(goalY[j], std::max(cmdY, (int)st[j].f.pos2) + p.stepCounts);
                HandCommand c;
                c.board = j;
                c.mode = ControlMode::ImpedanceGrasp;
                c.enableMask = j == 2 ? 0x01 : 0x03;
                c.pos1 = cmdX;
                c.pos2 = activeY[j] ? cmdY : 0;
                c.speed1 = c.speed2 = p.speed;
                c.current1 = c.current2 = p.currentMa;
                if (!send(c)) {
                    aborted = true;
                    append(log, "send_rejected board=%d", j);
                    break;
                }
                out.attempted = true;
                long sent = nowMs();
                bool fault = false, arrived = false;
                while (nowMs() - sent < p.settleTimeoutMs) {
                    pollOnce();
                    if (aborted) break;
                    if (lastFaultBoard == j || st[j].bad) {
                        fault = true;
                        break;
                    }
                    if (nowMs() - sent >= p.minStepMs) {
                        bool okX = !canX || (int)st[j].f.pos1 >= cmdX - p.arrivalTolerance;
                        bool okY = !canY || (int)st[j].f.pos2 >= cmdY - p.arrivalTolerance;
                        if (okX && okY) {
                            arrived = true;
                            break;
                        }
                    }
                    usleep(800);
                }
                if (aborted) break;
                if (fault) {
                    append(log, "FAULT_EVENT board%d fist attempt=%d", j, ++retries[j]);
                    if (retries[j] > p.maxRecoveriesPerBoard) {
                        out.parkedByFault[j] = true;
                        append(log, "park board%d max_recoveries pos=%d,%d", j, st[j].f.pos1, st[j].f.pos2);
                        break;
                    }
                    if (!recover(j)) {
                        out.parkedByFault[j] = true;
                        append(log, "park board%d recovery_failed", j);
                        break;
                    }
                    ++out.recoveries;
                    cmdX = st[j].f.pos1;
                    cmdY = st[j].f.pos2;
                    limitedX = !eligibleX;
                    limitedY = !eligibleY;
                    append(log, "RESUME board%d from=%d,%d", j, cmdX, cmdY);
                    continue;
                }
                append(log, "fist board%d target=%d,%d measured=%d,%d current=%d,%d peak=%d,%d ms=%ld",
                       j, cmdX, cmdY, st[j].f.pos1, st[j].f.pos2, st[j].f.current1, st[j].f.current2,
                       st[j].peak1, st[j].peak2, nowMs() - sent);
                if (!arrived) {
                    if (canX && !((int)st[j].f.pos1 >= cmdX - p.arrivalTolerance)) limitedX = true;
                    if (canY && !((int)st[j].f.pos2 >= cmdY - p.arrivalTolerance)) limitedY = true;
                }
                if (st[j].peak1 > p.softCurrentMa || st[j].peak2 > p.softCurrentMa) {
                    limitedX = limitedY = true;
                    localSoftStop = true;
                    softStop[j] = true;
                    append(log, "LIMIT board%d soft_current peak=%d,%d", j, st[j].peak1, st[j].peak2);
                }
            }
            if (aborted) break;
            if (!out.parkedByFault[j]) {
                if (localSoftStop) {
                    stallX[j] = stallY[j] = noProgressLimit;
                } else {
                    if (eligibleX) {
                        bool progressed = (int)st[j].f.pos1 >= roundStartX[j] + progressCounts ||
                                          reachedAxis(j, false);
                        stallX[j] = progressed ? 0 : stallX[j] + 1;
                    }
                    if (eligibleY) {
                        bool progressed = (int)st[j].f.pos2 >= roundStartY[j] + progressCounts ||
                                          reachedAxis(j, true);
                        stallY[j] = progressed ? 0 : stallY[j] + 1;
                    }
                }
                out.reached[j] = reachedAxis(j, false) && reachedAxis(j, true);
                append(log, "ROUND %d END board%d final=%d,%d reached_goal=%d stallRounds=%d,%d "
                            "peak=%d,%d%s",
                       round, j, st[j].f.pos1, st[j].f.pos2, out.reached[j] ? 1 : 0, stallX[j],
                       stallY[j], st[j].peak1, st[j].peak2,
                       localSoftStop ? " soft_current_stop=1" : "");
            }
        }
        if (aborted) break;
        std::string positions;
        char cell[80];
        bool allDone = true;
        for (int j = 1; j <= 6; ++j) {
            std::snprintf(cell, sizeof(cell), "%s%d:%d,%d", j > 1 ? " " : "", j, st[j].f.pos1,
                          st[j].f.pos2);
            positions += cell;
            out.reached[j] = !out.parkedByFault[j] && reachedAxis(j, false) && reachedAxis(j, true);
            bool eligibleX = !out.parkedByFault[j] && !softStop[j] && activeX[j] &&
                             (int)st[j].f.pos1 < goalX[j] - p.arrivalTolerance &&
                             stallX[j] < noProgressLimit;
            bool eligibleY = !out.parkedByFault[j] && !softStop[j] && activeY[j] &&
                             (int)st[j].f.pos2 < goalY[j] - p.arrivalTolerance &&
                             stallY[j] < noProgressLimit;
            if (eligibleX || eligibleY) allDone = false;
        }
        append(log, "ROUND_SUMMARY round=%d max=%d any_eligible=%d all_converged_or_plateau=%d "
                    "positions=%s",
               round, maxRounds, anyEligible ? 1 : 0, allDone ? 1 : 0, positions.c_str());
        if (!anyEligible || allDone) break;
    }
    if (!aborted) {
        long settle = nowMs();
        while (nowMs() - settle < 1500) {
            pollOnce();
            if (aborted) break;
            usleep(800);
        }
        append(log, "final_settle_ms=1500 motors_hold_targets=1 auto_release=0");
    }
    out.aborted = aborted;
    out.boardsAtGoal = 0;
    for (int j = 1; j <= 6; ++j) {
        out.finalPos1[j] = st[j].f.pos1;
        out.finalPos2[j] = st[j].f.pos2;
        out.reached[j] = !out.parkedByFault[j] && reachedAxis(j, false) && reachedAxis(j, true);
        if (out.reached[j]) ++out.boardsAtGoal;
    }
    out.allReached = !aborted && out.boardsAtGoal == 6;
    return out;
}

const char* resultName(FrameKind kind) {
    switch (kind) {
        case FrameKind::None: return "none";
        case FrameKind::MotionFeedback: return "motion_feedback";
        case FrameKind::FaultEvent: return "fault_event";
        default: return "other";
    }
}
std::string controlModeName(ControlMode mode) {
    switch (mode) {
        case ControlMode::ZeroTorque: return "ZERO_TORQUE";
        case ControlMode::Current: return "CURRENT";
        case ControlMode::Speed: return "SPEED";
        case ControlMode::HallPosition: return "HALL_POSITION";
        case ControlMode::CascadedPid: return "CASCADED_PID";
        case ControlMode::ProtectHallPosition: return "PROTECT_HALL_POSITION";
        case ControlMode::MitTorque: return "MIT_TORQUE";
        case ControlMode::ImpedanceGrasp: return "IMPEDANCE_GRASP";
    }
    return "UNKNOWN";
}
}  // namespace marvin_hand
