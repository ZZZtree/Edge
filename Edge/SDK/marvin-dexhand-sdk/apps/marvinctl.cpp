// Unified command-line front end for the tested SDK operations.
#include "marvin_hand/sdk.hpp"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <unistd.h>

using namespace marvin_hand;
using Clock = std::chrono::steady_clock;
static long ms() {
    return std::chrono::duration_cast<std::chrono::milliseconds>(
               Clock::now().time_since_epoch())
        .count();
}
static void usage() {
    std::string text = std::string("marvinctl ") + kSdkVersion +
         " - Marvin/DexHand control SDK CLI\n"
         "Read-only:\n"
         "  marvinctl status\n"
         "  marvinctl observe [--seconds N]\n"
         "  marvinctl clear-errors [--board N]\n"
         "Reset / enable (no arm joint target):\n"
         "  marvinctl reset-controller\n"
         "  marvinctl enable-arms [--vel 10] [--acc 10]\n"
         "Thumb grasp SYNCHRONIZED (official IMPEDANCE_GRASP mode):\n"
         "  marvinctl thumb [--rot 30] [--flex 30] [--step 3] [--speed 3000]\n"
         "                  [--current 20] [--soft 90] [--hard 140]\n"
         "  th_rot, th_mcp and th_dip progress together each tick.\n"
         "Full hand SYNCHRONIZED zero reset (all active axes together, CASCADED_PID):\n"
         "  marvinctl reset-hand-zero [--step 3] [--speed 3000] [--current 20]\n"
         "                            [--soft 90] [--hard 140]\n"
         "  Every tick descends all six boards together from measured starts.\n"
         "Full left-hand SYNCHRONIZED fist (all five fingers together, IMPEDANCE_GRASP 0x77):\n"
         "  marvinctl fist [--finger-mcp-deg 90] [--finger-dip-deg 90]\n"
         "                 [--thumb-rot-deg 120] [--thumb-mcp-deg 30] [--thumb-dip-deg 30]\n"
         "                 [--step 3] [--speed 3000] [--current 20] [--soft 90] [--hard 140]\n"
         "                 [--rounds 12] [--stall-rounds 2]\n"
         "  Every tick drives all six boards with one normalized progress ratio.\n"
         "  Motors hold final targets after the gesture (no auto release).\n"
         "All angles are degrees; positions are printed as raw 0.01-degree counts.";
    puts(text.c_str());
}
static bool argInt(int argc, char** argv, int& i, int& out) {
    if (i + 1 >= argc) return false;
    char* end = nullptr;
    long v = std::strtol(argv[++i], &end, 10);
    if (!end || *end) return false;
    out = (int)v;
    return true;
}
static bool readSnapshot(RobotSession& s, RobotSnapshot& snap) {
    return s.snapshot(snap);
}
static void printSnapshot(const RobotSnapshot& s) {
    printf("frame_serial=%d\n", s.frameSerial);
    for (int arm = 0; arm < 2; ++arm) {
        const auto& a = s.arms[arm];
        printf("arm%d state=%d cmd=%d err=%d pdo=%.3f position_ready=%d joints_deg=",
               arm, a.state, a.command, a.error, a.pdo, a.positionReady() ? 1 : 0);
        for (int j = 0; j < 7; ++j) printf("%s%.2f", j ? "," : "", a.jointDeg[j]);
        printf(" temperatures_c=");
        for (int j = 0; j < 7; ++j) printf("%s%.1f", j ? "," : "", a.temperature[j]);
        putchar('\n');
    }
}
static int cmdStatus(RobotSession& s) {
    std::this_thread::sleep_for(std::chrono::milliseconds(350));
    RobotSnapshot snap{};
    ServoErrors err;
    if (!readSnapshot(s, snap) || !s.servoErrors(err)) return 4;
    printSnapshot(snap);
    printf("servo_errors_left=");
    for (size_t i = 0; i < err.left.size(); ++i) printf("%s%ld", i ? "," : "", err.left[i]);
    printf(" servo_errors_right=");
    for (size_t i = 0; i < err.right.size(); ++i) printf("%s%ld", i ? "," : "", err.right[i]);
    putchar('\n');
    printf("servo_errors_clean=%d\n", err.clean() ? 1 : 0);
    return err.clean() ? 0 : 4;
}
static int cmdObserve(RobotSession& s, int seconds) {
    if (seconds < 1 || seconds > 30) return 2;
    if (!s.setHandTelemetryAll(true)) return 4;
    struct Stat {
        int frames = 0, mnx = 65536, mxx = -65536, mny = 65536, mxy = -65536;
        int mnc1 = 65536, mxc1 = -65536, mnc2 = 65536, mxc2 = -65536, err1 = -1, err2 = -1;
    } st[7];
    int faults = 0;
    long start = ms();
    HandFrame f;
    while (ms() - start < seconds * 1000L) {
        while (s.readHandFrame(f)) {
            if (f.kind == FrameKind::FaultEvent) {
                printf("fault_frame board=%d raw=%02x%02x%02x%02x%02x%02x%02x%02x\n", f.board,
                       f.rawPrefix[0], f.rawPrefix[1], f.rawPrefix[2], f.rawPrefix[3],
                       f.rawPrefix[4], f.rawPrefix[5], f.rawPrefix[6], f.rawPrefix[7]);
                ++faults;
            } else if (f.kind == FrameKind::MotionFeedback && f.board >= 1 && f.board <= 6 &&
                       !f.zeroPayload) {
                auto& v = st[f.board];
                ++v.frames;
                v.mnx = std::min(v.mnx, (int)f.pos1);
                v.mxx = std::max(v.mxx, (int)f.pos1);
                v.mny = std::min(v.mny, (int)f.pos2);
                v.mxy = std::max(v.mxy, (int)f.pos2);
                v.mnc1 = std::min(v.mnc1, (int)f.current1);
                v.mxc1 = std::max(v.mxc1, (int)f.current1);
                v.mnc2 = std::min(v.mnc2, (int)f.current2);
                v.mxc2 = std::max(v.mxc2, (int)f.current2);
                v.err1 = f.errorFlags[0];
                v.err2 = f.errorFlags[1];
            }
        }
        usleep(800);
    }
    s.setHandTelemetryAll(false);
    bool healthy = faults == 0;
    for (int j = 1; j <= 6; ++j) {
        const auto& v = st[j];
        printf("board%d (%s,%s) frames=%d pos1=%d..%d pos2=%d..%d current1=%d..%d "
               "current2=%d..%d err=%d,%d\n",
               j, kBoards[j - 1].motor1, kBoards[j - 1].motor2, v.frames, v.mnx, v.mxx,
               v.mny, v.mxy, v.mnc1, v.mxc1, v.mnc2, v.mxc2, v.err1, v.err2);
        healthy = healthy && v.frames > 0 && v.err1 == 0 && v.err2 == 0;
    }
    printf("observation_healthy=%d fault_frames=%d\n", healthy ? 1 : 0, faults);
    return healthy ? 0 : 4;
}
static int cmdClearErrors(RobotSession& s, int onlyBoard) {
    if (onlyBoard != 0 && !validBoard(onlyBoard)) return 2;
    if (!s.setHandTelemetryAll(true)) return 4;
    bool errFlag[7] = {};
    int frames[7] = {};
    auto read = [&](int duration) {
        long start = ms();
        HandFrame f;
        while (ms() - start < duration) {
            while (s.readHandFrame(f)) {
                if (f.kind == FrameKind::FaultEvent && f.board >= 1 && f.board <= 6) {
                    errFlag[f.board] = true;
                    printf("fault_frame board=%d\n", f.board);
                }
                if (f.kind == FrameKind::MotionFeedback && f.board >= 1 && f.board <= 6 &&
                    !f.zeroPayload) {
                    ++frames[f.board];
                    errFlag[f.board] = isMotorError(f);
                }
            }
            usleep(800);
        }
    };
    read(700);
    bool any = false;
    for (int j = 1; j <= 6; ++j) {
        if ((onlyBoard == 0 && errFlag[j]) || j == onlyBoard) {
            printf("clear_command board=%d queued=%d\n", j, s.clearHandBoard(j) ? 1 : 0);
            any = true;
        }
    }
    if (!any) puts("no latched board errors observed; nothing sent");
    usleep(200000);
    memset(errFlag, 0, sizeof(errFlag));
    memset(frames, 0, sizeof(frames));
    read(1500);
    bool clean = true;
    for (int j = 1; j <= 6; ++j) {
        printf("board%d frames=%d err=%d\n", j, frames[j], errFlag[j] ? 1 : 0);
        clean = clean && frames[j] > 5 && !errFlag[j];
    }
    s.setHandTelemetryAll(false);
    printf("hand_error_status_clean=%d\n", clean ? 1 : 0);
    return clean ? 0 : 4;
}
static int cmdResetController(RobotSession& s) {
    puts("--- before ---");
    RobotSnapshot before{}, after{};
    if (!readSnapshot(s, before)) return 4;
    printSnapshot(before);
    bool clear = s.clearControllerErrors();
    bool disabled = s.disableArms();
    sleep(1);
    if (!readSnapshot(s, after)) return 4;
    puts("--- after ---");
    printSnapshot(after);
    bool ok = clear && disabled && after.arms[0].state == 0 && after.arms[1].state == 0 &&
              after.arms[0].error == 0 && after.arms[1].error == 0;
    printf("controller_reset_ok=%d note=arms_are_now_servo_off_run_enable-arms_to_resume\n", ok ? 1 : 0);
    return ok ? 0 : 4;
}
static int cmdEnableArms(RobotSession& s, int vel, int acc) {
    RobotSnapshot before{}, after{};
    if (!readSnapshot(s, before)) return 4;
    puts("--- before ---");
    printSnapshot(before);
    bool ok = s.enableArmsPosition(vel, acc, 8000);
    usleep(300000);
    if (!readSnapshot(s, after)) return 4;
    puts("--- after ---");
    printSnapshot(after);
    ok = ok && after.arms[0].positionReady() && after.arms[1].positionReady();
    printf("arms_position_ready=%d\n", ok ? 1 : 0);
    return ok ? 0 : 4;
}
static int cmdThumb(RobotSession& s, int args[]) {
    SafetyPolicy p;
    p.stepCounts = args[0] * 100;
    p.speed = (std::uint16_t)args[1];
    p.currentMa = (std::uint8_t)args[2];
    p.softCurrentMa = args[3];
    p.hardCurrentMa = args[4];
    int rot = args[5], flex = args[6];
    printf("thumb_grasp mode=%s rot_goal_deg=%.2f flex_goal_deg=%.2f step_deg=%.2f "
           "speed=%d current_mA=%d soft_mA=%d hard_mA=%d\n",
           controlModeName(ControlMode::ImpedanceGrasp).c_str(), rot / 100.0, flex / 100.0,
           p.stepCounts / 100.0, p.speed, p.currentMa, p.softCurrentMa, p.hardCurrentMa);
    fflush(stdout);
    MotionReport r = s.graspThumb(rot, flex, p);
    puts("--- trace ---");
    puts(r.detail.c_str());
    puts("--- result ---");
    printf("attempted=%d synchronized_ticks=%d/%d goal_reached=%d parked_by_fault=%d aborted=%d "
           "recoveries=%d fault_frames=%d final_th_dip=%d final_th_mcp=%d\n",
           r.attempted ? 1 : 0, r.ticksCompleted, r.ticksPlanned, r.goalReached ? 1 : 0,
           r.parkedByFault ? 1 : 0, r.aborted ? 1 : 0, r.recoveries, r.faultFrames,
           r.lastPos1, r.lastPos2);
    return r.aborted ? 6 : (r.goalReached ? 0 : 5);
}
static int cmdResetHandZero(RobotSession& s, int args[]) {
    SafetyPolicy p;
    p.stepCounts = args[0] * 100;   // CLI --step is degrees, default 1.00 degree
    p.speed = (std::uint16_t)args[1];
    p.currentMa = (std::uint8_t)args[2];
    p.softCurrentMa = args[3];
    p.hardCurrentMa = args[4];
    p.resetMaxRounds = args[5];
    p.resetNoProgressRounds = args[6];
    printf("reset_hand_zero mode=%s target_raw=0,0 for boards1..6 step_counts=%d "
           "speed=%d current_mA=%d soft_mA=%d hard_mA=%d settle_ms=%d max_rounds=%d "
           "no_progress_rounds=%d progress_counts=%d\n",
           controlModeName(ControlMode::CascadedPid).c_str(), p.stepCounts, p.speed,
           p.currentMa, p.softCurrentMa, p.hardCurrentMa, p.settleTimeoutMs, p.resetMaxRounds,
           p.resetNoProgressRounds, p.resetProgressCounts);
    fflush(stdout);
    HandResetReport r = s.resetHandJointsZero(p);
    puts("--- trace ---");
    puts(r.detail.c_str());
    puts("--- result ---");
    for (int j = 1; j <= 6; ++j)
        printf("board%d reached_zero=%d final_pos=%d,%d parked_by_fault=%d\n", j,
               r.reached[j] ? 1 : 0, r.finalPos1[j], r.finalPos2[j],
               r.parkedByFault[j] ? 1 : 0);
    printf("attempted=%d synchronized_ticks=%d/%d boards_at_zero=%d/6 all_zero=%d aborted=%d "
           "recoveries=%d fault_frames=%d\n",
           r.attempted ? 1 : 0, r.ticksCompleted, r.ticksPlanned, r.boardsAtZero,
           r.allZero ? 1 : 0, r.aborted ? 1 : 0, r.recoveries, r.faultFrames);
    return r.aborted ? 6 : (r.allZero ? 0 : 5);
}
static int cmdFist(RobotSession& s, int args[]) {
    SafetyPolicy p;
    p.stepCounts = args[0] * 100;
    p.speed = (std::uint16_t)args[1];
    p.currentMa = (std::uint8_t)args[2];
    p.softCurrentMa = args[3];
    p.hardCurrentMa = args[4];
    p.resetMaxRounds = args[5];
    p.resetNoProgressRounds = args[6];
    FistTargets t;
    t.fingerMcp = args[7] * 100;
    t.fingerDip = args[8] * 100;
    t.thRot = args[9] * 100;
    t.thMcp = args[10] * 100;
    t.thDip = args[11] * 100;
    printf("fist mode=%s targets_deg finger_mcp=%d finger_dip=%d th_rot=%d th_mcp=%d th_dip=%d "
           "step_deg=%d speed=%d current_mA=%d soft_mA=%d hard_mA=%d settle_ms=%d max_rounds=%d "
           "stall_rounds=%d\n",
           controlModeName(ControlMode::ImpedanceGrasp).c_str(), args[7], args[8], args[9],
           args[10], args[11], args[0], args[1], args[2], args[3], args[4], p.settleTimeoutMs,
           p.resetMaxRounds, p.resetNoProgressRounds);
    fflush(stdout);
    FistReport r = s.makeFist(t, p);
    puts("--- trace ---");
    puts(r.detail.c_str());
    puts("--- result ---");
    for (int j = 1; j <= 6; ++j)
        printf("board%d reached_goal=%d final_pos=%d,%d parked_by_fault=%d\n", j,
               r.reached[j] ? 1 : 0, r.finalPos1[j], r.finalPos2[j],
               r.parkedByFault[j] ? 1 : 0);
    printf("attempted=%d synchronized_ticks=%d/%d boards_at_goal=%d/6 all_reached=%d aborted=%d "
           "recoveries=%d fault_frames=%d motors_hold_targets=1\n",
           r.attempted ? 1 : 0, r.ticksCompleted, r.ticksPlanned, r.boardsAtGoal, r.allReached ? 1 : 0,
           r.aborted ? 1 : 0, r.recoveries, r.faultFrames);
    return r.aborted ? 6 : (r.allReached ? 0 : 5);
}

int main(int argc, char** argv) {
    if (argc < 2) {
        usage();
        return 2;
    }
    std::string cmd = argv[1];
    if (cmd == "--help" || cmd == "-h" || cmd == "help") {
        usage();
        return 0;
    }
    if (cmd == "version") {
        printf("marvinctl %s\n", kSdkVersion);
        return 0;
    }
    // Parse/validate options before touching hardware.
    int seconds = 2, board = 0, vel = 10, acc = 10;
    int thumbArgs[] = {3, 3000, 20, 90, 140, 3000, 3000};
    int resetArgs[] = {3, 3000, 20, 90, 140, 12, 2};
    int fistArgs[] = {3, 3000, 20, 90, 140, 12, 2, 90, 90, 120, 30, 30};
    for (int i = 2; i < argc; ++i) {
        std::string a = argv[i];
        int v = 0;
        if (!argInt(argc, argv, i, v)) {
            fprintf(stderr, "invalid/missing value for %s\n", a.c_str());
            return 2;
        }
        if (cmd == "observe" && a == "--seconds") seconds = v;
        else if (cmd == "clear-errors" && a == "--board") board = v;
        else if (cmd == "enable-arms" && a == "--vel") vel = v;
        else if (cmd == "enable-arms" && a == "--acc") acc = v;
        else if (cmd == "thumb" && a == "--rot") thumbArgs[5] = v * 100;
        else if (cmd == "thumb" && a == "--flex") thumbArgs[6] = v * 100;
        else if (cmd == "thumb" && a == "--step") thumbArgs[0] = v;
        else if (cmd == "thumb" && a == "--speed") thumbArgs[1] = v;
        else if (cmd == "thumb" && a == "--current") thumbArgs[2] = v;
        else if (cmd == "thumb" && a == "--soft") thumbArgs[3] = v;
        else if (cmd == "thumb" && a == "--hard") thumbArgs[4] = v;
        else if (cmd == "reset-hand-zero" && a == "--step") resetArgs[0] = v;
        else if (cmd == "reset-hand-zero" && a == "--speed") resetArgs[1] = v;
        else if (cmd == "reset-hand-zero" && a == "--current") resetArgs[2] = v;
        else if (cmd == "reset-hand-zero" && a == "--soft") resetArgs[3] = v;
        else if (cmd == "reset-hand-zero" && a == "--hard") resetArgs[4] = v;
        else if (cmd == "reset-hand-zero" && a == "--rounds") resetArgs[5] = v;
        else if (cmd == "reset-hand-zero" && a == "--stall-rounds") resetArgs[6] = v;
        else if (cmd == "fist" && a == "--step") fistArgs[0] = v;
        else if (cmd == "fist" && a == "--speed") fistArgs[1] = v;
        else if (cmd == "fist" && a == "--current") fistArgs[2] = v;
        else if (cmd == "fist" && a == "--soft") fistArgs[3] = v;
        else if (cmd == "fist" && a == "--hard") fistArgs[4] = v;
        else if (cmd == "fist" && a == "--rounds") fistArgs[5] = v;
        else if (cmd == "fist" && a == "--stall-rounds") fistArgs[6] = v;
        else if (cmd == "fist" && a == "--finger-mcp-deg") fistArgs[7] = v;
        else if (cmd == "fist" && a == "--finger-dip-deg") fistArgs[8] = v;
        else if (cmd == "fist" && a == "--thumb-rot-deg") fistArgs[9] = v;
        else if (cmd == "fist" && a == "--thumb-mcp-deg") fistArgs[10] = v;
        else if (cmd == "fist" && a == "--thumb-dip-deg") fistArgs[11] = v;
        else {
            fprintf(stderr, "unknown option %s for %s\n", a.c_str(), cmd.c_str());
            return 2;
        }
    }
    if (cmd == "thumb") {
        if (thumbArgs[5] < 0 || thumbArgs[5] > 15000 || thumbArgs[6] < 0 || thumbArgs[6] > 9000 ||
            thumbArgs[0] < 1 || thumbArgs[1] < 1 || thumbArgs[1] > 32767 ||
            thumbArgs[2] < 10 || thumbArgs[2] > 255 || thumbArgs[3] <= 0 ||
            thumbArgs[4] <= thumbArgs[3]) {
            fputs("thumb parameters out of safe range\n", stderr);
            return 2;
        }
    }
    if (cmd == "reset-hand-zero") {
        if (resetArgs[0] < 1 || resetArgs[0] > 15 || resetArgs[1] < 1 ||
            resetArgs[1] > 32767 || resetArgs[2] < 10 || resetArgs[2] > 255 ||
            resetArgs[3] <= 0 || resetArgs[4] <= resetArgs[3] || resetArgs[5] < 1 ||
            resetArgs[5] > 30 || resetArgs[6] < 1 || resetArgs[6] > 5) {
            fputs("reset-hand-zero parameters out of safe range\n", stderr);
            return 2;
        }
    }
    if (cmd == "fist") {
        if (fistArgs[0] < 1 || fistArgs[0] > 15 || fistArgs[1] < 1 || fistArgs[1] > 32767 ||
            fistArgs[2] < 10 || fistArgs[2] > 255 || fistArgs[3] <= 0 ||
            fistArgs[4] <= fistArgs[3] || fistArgs[5] < 1 || fistArgs[5] > 30 ||
            fistArgs[6] < 1 || fistArgs[6] > 5 || fistArgs[7] < 0 || fistArgs[7] > 90 ||
            fistArgs[8] < 0 || fistArgs[8] > 90 || fistArgs[9] < 0 || fistArgs[9] > 150 ||
            fistArgs[10] < 0 || fistArgs[10] > 90 || fistArgs[11] < 0 || fistArgs[11] > 90) {
            fputs("fist parameters out of official/safe range\n", stderr);
            return 2;
        }
    }
    std::string err;
    auto session = RobotSession::open(err);
    if (!session) {
        fprintf(stderr, "connect failed: %s\n", err.c_str());
        return 3;
    }
    if (cmd == "status") return cmdStatus(*session);
    if (cmd == "observe") return cmdObserve(*session, seconds);
    if (cmd == "clear-errors") return cmdClearErrors(*session, board);
    if (cmd == "reset-controller") return cmdResetController(*session);
    if (cmd == "enable-arms") return cmdEnableArms(*session, vel, acc);
    if (cmd == "thumb") return cmdThumb(*session, thumbArgs);
    if (cmd == "reset-hand-zero") return cmdResetHandZero(*session, resetArgs);
    if (cmd == "fist") return cmdFist(*session, fistArgs);
    fprintf(stderr, "unknown command %s\n", cmd.c_str());
    return 2;
}
