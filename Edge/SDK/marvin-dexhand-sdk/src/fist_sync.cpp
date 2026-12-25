// Software-synchronized whole-hand fist. This is the default makeFist().
// Every tick computes one normalized progress ratio and sends a target to every
// active board before waiting for the next tick, so all five fingers move
// concurrently rather than one board completing before the next starts.
#include "marvin_hand/sdk.hpp"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <unistd.h>

namespace marvin_hand {
namespace {
using Clock = std::chrono::steady_clock;
long nowMs() {
    return std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count();
}
void append(std::string& s, const char* fmt, ...) {
    char buf[640];
    va_list ap;
    va_start(ap, fmt);
    std::vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    if (!s.empty()) s += '\n';
    s += buf;
}
struct FeedbackGuard {
    RobotSession* s;
    ~FeedbackGuard() { s->setHandTelemetryAll(false); }
};
}  // namespace

FistReport RobotSession::makeFist(const FistTargets& targets, const SafetyPolicy& p) {
    FistReport out;
    std::string& log = out.detail;
    if (targets.thRot < 0 || targets.thRot > 15000 || targets.thDip < 0 || targets.thDip > 9000 ||
        targets.thMcp < 0 || targets.thMcp > 9000 || targets.fingerDip < 0 || targets.fingerDip > 9000 ||
        targets.fingerMcp < 0 || targets.fingerMcp > 9000) {
        out.aborted = true;
        log = "fist target outside official angle range";
        return out;
    }
    FeedbackGuard guard{this};
    if (!setHandTelemetryAll(true)) {
        out.aborted = true;
        log = "could not enable telemetry boards 1..6";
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
        long start = nowMs(), healthySince = 0;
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
            } else healthySince = 0;
            usleep(800);
        }
        append(log, "recovery board=%d success=0", board);
        return false;
    };
    long warm = nowMs();
    while (nowMs() - warm < 1000) {
        pollOnce();
        if (aborted) break;
        usleep(800);
    }
    for (int j = 1; j <= 6; ++j) {
        if (st[j].frames < 5 || !st[j].last || nowMs() - st[j].last > p.feedbackTimeoutMs) {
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
    const bool activeY[7] = {false, true, false, true, true, true, true};
    int startX[7] = {}, startY[7] = {};
    bool needX[7] = {}, needY[7] = {};
    int maxTravel = 1;
    for (int j = 1; j <= 6; ++j) {
        startX[j] = st[j].f.pos1;
        startY[j] = st[j].f.pos2;
        needX[j] = activeX[j] && startX[j] < goalX[j] - p.arrivalTolerance;
        needY[j] = activeY[j] && startY[j] < goalY[j] - p.arrivalTolerance;
        if (needX[j]) maxTravel = std::max(maxTravel, goalX[j] - startX[j]);
        if (needY[j]) maxTravel = std::max(maxTravel, goalY[j] - startY[j]);
    }
    const int ticks = std::max(1, (maxTravel + p.stepCounts - 1) / std::max(1, p.stepCounts));
    out.ticksPlanned = ticks;
    out.roundsUsed = 1;
    append(log, "fist_sync mode=IMPEDANCE_GRASP(0x77) scheduling=ALL_BOARDS_PER_TICK "
                "planned_ticks=%d tick_ms=%d targets_deg finger_mcp=%.2f finger_dip=%.2f "
                "th_rot=%.2f th_mcp=%.2f th_dip=%.2f",
           ticks, std::max(p.syncTickMs, p.minStepMs), targets.fingerMcp / 100.0,
           targets.fingerDip / 100.0, targets.thRot / 100.0, targets.thMcp / 100.0,
           targets.thDip / 100.0);
    {
        std::string b;
        char cell[96];
        for (int j = 1; j <= 6; ++j) {
            std::snprintf(cell, sizeof(cell), "%s%d:%d,%d", j > 1 ? " " : "", j, st[j].f.pos1,
                          st[j].f.pos2);
            b += cell;
        }
        append(log, "baseline %s", b.c_str());
    }
    int retries[7] = {};
    bool parked[7] = {}, softStop[7] = {};
    for (int j = 1; j <= 6; ++j) {
        if (st[j].bad) {
            if (recover(j)) ++out.recoveries;
            else parked[j] = true;
        }
    }
    // Service any fault indication from the boards. At most one bounded clear
    // per indication; repeated faults beyond maxRecoveriesPerBoard park board.
    auto serviceFaults = [&](int tick) {
        for (int j = 1; j <= 6 && !aborted; ++j) {
            if (parked[j] || softStop[j]) continue;
            bool indicated = st[j].bad || lastFaultBoard == j;
            if (!indicated) continue;
            if (lastFaultBoard == j) lastFaultBoard = 0;
            append(log, "FAULT_EVENT tick=%d board%d attempt=%d", tick, j, ++retries[j]);
            if (retries[j] > p.maxRecoveriesPerBoard) {
                parked[j] = true;
                append(log, "park board%d max_recoveries pos=%d,%d", j, st[j].f.pos1, st[j].f.pos2);
                continue;
            }
            if (recover(j)) ++out.recoveries;
            else {
                parked[j] = true;
                append(log, "park board%d recovery_failed pos=%d,%d", j, st[j].f.pos1, st[j].f.pos2);
            }
        }
        if (lastFaultBoard && (lastFaultBoard < 1 || lastFaultBoard > 6)) lastFaultBoard = 0;
    };
    const int tickMs = std::max(p.syncTickMs, p.minStepMs);
    for (int tick = 1; tick <= ticks && !aborted; ++tick) {
        serviceFaults(tick);
        if (aborted) break;
        long tickStart = nowMs();
        int sentBoards = 0;
        for (int j = 1; j <= 6 && !aborted; ++j) {
            if (parked[j] || softStop[j] || (!needX[j] && !needY[j])) continue;
            // Interpolate from the measured start, never from an assumed zero.
            // Axes already within tolerance are held at their measured value.
            int tx = needX[j] ? startX[j] + (int)(((long long)(goalX[j] - startX[j]) * tick + ticks / 2) / ticks)
                              : startX[j];
            int ty = needY[j] ? startY[j] + (int)(((long long)(goalY[j] - startY[j]) * tick + ticks / 2) / ticks)
                              : (activeY[j] ? startY[j] : 0);
            HandCommand c;
            c.board = j;
            c.mode = ControlMode::ImpedanceGrasp;
            c.enableMask = j == 2 ? 0x01 : 0x03;  // never enable ff_spr on board2
            c.pos1 = tx;
            c.pos2 = ty;
            c.speed1 = c.speed2 = p.speed;
            c.current1 = c.current2 = p.currentMa;
            if (!send(c)) {
                aborted = true;
                append(log, "send_rejected tick=%d board=%d", tick, j);
                break;
            }
            out.attempted = true;
            ++sentBoards;
        }
        if (aborted) break;
        while (nowMs() - tickStart < tickMs && !aborted) {
            pollOnce();
            serviceFaults(tick);
            if (aborted) break;
            usleep(800);
        }
        for (int j = 1; j <= 6; ++j) {
            if (parked[j] || softStop[j]) continue;
            if (st[j].peak1 > p.softCurrentMa || st[j].peak2 > p.softCurrentMa) {
                softStop[j] = true;
                append(log, "LIMIT tick=%d board%d soft_current peak=%d,%d", tick, j, st[j].peak1,
                       st[j].peak2);
            }
        }
        std::string pos;
        char cell[64];
        for (int j = 1; j <= 6; ++j) {
            std::snprintf(cell, sizeof(cell), "%s%d:%d,%d", j > 1 ? " " : "", j, st[j].f.pos1,
                          st[j].f.pos2);
            pos += cell;
        }
        append(log, "SYNC tick=%d/%d progress=%.4f boards_sent=%d positions=%s", tick, ticks,
               (double)tick / ticks, sentBoards, pos.c_str());
        out.ticksCompleted = tick;
    }
    if (!aborted) {
        // Hold final targets and give lagging (but healthy) axes the normal
        // convergence window. No extra targets beyond the planned endpoint.
        long settle = nowMs();
        while (nowMs() - settle < p.settleTimeoutMs) {
            pollOnce();
            serviceFaults(out.ticksCompleted);
            if (aborted) break;
            bool allAtGoal = true;
            for (int j = 1; j <= 6; ++j) {
                if (parked[j] || softStop[j]) continue;
                if (activeX[j] && (int)st[j].f.pos1 < goalX[j] - p.arrivalTolerance) allAtGoal = false;
                if (activeY[j] && (int)st[j].f.pos2 < goalY[j] - p.arrivalTolerance) allAtGoal = false;
            }
            if (allAtGoal) break;
            usleep(800);
        }
        append(log, "final_settle_ms=%ld motors_hold_targets=1 auto_release=0", nowMs() - settle);
    }
    out.aborted = aborted;
    out.boardsAtGoal = 0;
    for (int j = 1; j <= 6; ++j) {
        out.parkedByFault[j] = parked[j];
        out.finalPos1[j] = st[j].f.pos1;
        out.finalPos2[j] = st[j].f.pos2;
        bool rx = !activeX[j] || (int)st[j].f.pos1 >= goalX[j] - p.arrivalTolerance;
        bool ry = !activeY[j] || (int)st[j].f.pos2 >= goalY[j] - p.arrivalTolerance;
        out.reached[j] = !parked[j] && rx && ry;
        if (out.reached[j]) ++out.boardsAtGoal;
    }
    out.allReached = !aborted && out.boardsAtGoal == 6;
    return out;
}
}  // namespace marvin_hand
