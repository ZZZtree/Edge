#pragma once
// Marvin + DexHand high-level SDK (C++17, Linux aarch64 host side).
// The implementation wraps the vendor Marvin SDK; callers never include vendor
// headers or touch raw sockets/CAN. One process must own at most one session.
#include "marvin_hand/protocol.hpp"
#include <array>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace marvin_hand {

inline constexpr const char* kSdkVersion = "0.6.0";
inline constexpr const char* kControllerIp = "192.168.1.190";
inline constexpr const char* kHostInterface = "eno1";

struct ArmStatus {
    int state = -1;       // 0 servo-off/reset, 1 position-follow, 100 error, 101..103 switching
    int command = -1;     // informational m_CmdState; -1 is normal after enable, NOT an error
    int error = -1;       // m_ERRCode, 0 = healthy
    float pdo = 0.0f;     // diagnostic only, often 0
    std::array<float, 7> jointDeg{};
    std::array<float, 7> temperature{};
    bool positionReady() const { return state == 1 && error == 0; }
};
struct RobotSnapshot {
    int frameSerial = 0;
    std::array<ArmStatus, 2> arms{};
};
struct ServoErrors {
    std::array<long, 7> left{};
    std::array<long, 7> right{};
    bool clean() const;
};
struct SafetyPolicy {
    int softCurrentMa = 90;          // stop increasing flexion
    int hardCurrentMa = 140;         // abort whole trial
    int feedbackTimeoutMs = 500;
    int maxRecoveriesPerBoard = 2;   // then park that board only
    int recoveryTimeoutMs = 3000;
    int recoveryHealthyMs = 500;
    int stepCounts = 300;            // 3.00 degrees for thumb ramps
    int settleTimeoutMs = 6000;
    int minStepMs = 250;
    int arrivalTolerance = 80;
    int resetMaxRounds = 12;          // outer convergence sweeps inside one call
    int resetNoProgressRounds = 2;    // per-axis consecutive sweeps without progress
    int resetProgressCounts = 40;     // minimum decrease counted as progress
    int syncTickMs = 350;              // minimum pacing between synchronized gesture ticks
    std::uint16_t speed = 3000;
    std::uint8_t currentMa = 20;
};

struct MotionReport {
    bool attempted = false;
    bool goalReached = false;
    bool parkedByFault = false;
    bool aborted = false;
    int recoveries = 0;
    int faultFrames = 0;
    int ticksPlanned = 0;
    int ticksCompleted = 0;
    std::string detail;
    int lastPos1 = 0, lastPos2 = 0;
};
struct HandResetReport {
    bool attempted = false;
    bool allZero = false;       // every board's both axes within arrivalTolerance of raw 0
    bool aborted = false;
    int boardsAtZero = 0;
    int recoveries = 0;
    int faultFrames = 0;
    int roundsUsed = 0;
    int ticksPlanned = 0;
    int ticksCompleted = 0;
    std::array<bool, 7> reached{};       // per wire board 1..6
    std::array<bool, 7> parkedByFault{};
    std::array<int, 7> finalPos1{};
    std::array<int, 7> finalPos2{};
    std::string detail;
};
struct FistTargets {
    // Raw 0.01-degree targets. Defaults follow DexRobot's official FIST demo:
    // long fingers 90 deg, thumb rotation 120 deg, thumb MCP/DIP 30 deg.
    int thRot = 12000;
    int thMcp = 3000;
    int thDip = 3000;
    int fingerMcp = 9000;
    int fingerDip = 9000;
};
struct FistReport {
    bool attempted = false;
    bool allReached = false;
    bool aborted = false;
    int roundsUsed = 0;
    int ticksPlanned = 0;
    int ticksCompleted = 0;
    int boardsAtGoal = 0;
    int recoveries = 0;
    int faultFrames = 0;
    std::array<bool, 7> reached{};
    std::array<bool, 7> parkedByFault{};
    std::array<int, 7> finalPos1{};
    std::array<int, 7> finalPos2{};
    std::string detail;
};

class RobotSession {
public:
    // Connects to 192.168.1.190 through the vendor SDK. Returns nullptr on
    // failure and fills error. The destructor calls OnRelease().
    static std::unique_ptr<RobotSession> open(std::string& error);
    ~RobotSession();
    RobotSession(const RobotSession&) = delete;
    RobotSession& operator=(const RobotSession&) = delete;

    // ---- arm/controller layer (no joint motion targets are generated here) ----
    bool snapshot(RobotSnapshot& out);
    bool servoErrors(ServoErrors& out);
    bool clearControllerErrors();                 // vendor ClearErr()
    bool disableArms();                           // vendor Disable('A'), Disable('B')
    bool enableArmsPosition(int velocityPct = 10, int accelerationPct = 10,
                            int timeoutMs = 6000); // vendor SetJointMode('A'/'B')

    // ---- hand transport layer ----
    bool setHandTelemetry(int board, bool enable);
    bool setHandTelemetryAll(bool enable);
    bool clearHandBoard(int board);               // CLEAR_ERROR 0x03 0xA4
    bool send(const HandCommand& command);        // validated raw MotorCommand
    bool readHandFrame(HandFrame& out);           // one pending frame, if any
    int drainHandFrames(HandFrame* last = nullptr);

    // Guard: clears a hand-board fault and waits for fresh, error-free normal
    // feedback. Returns true only after healthy feedback is sustained.
    bool recoverHandBoard(int board, const SafetyPolicy& policy,
                          int* residualFaultFrames = nullptr);

    // Convenience: vendor-recommended assisted thumb grasp, tested on hardware.
    // Goals are raw 0.01-degree counts; 3000 = 30.00 degrees.
    // Phase 1 drives th_rot (board2 motor1 only), phase 2 drives th_mcp while
    // bringing th_dip along (board1 both motors) in IMPEDANCE_GRASP mode.
    // DEFAULT: synchronized thumb grasp. th_rot, th_mcp and th_dip progress
    // together from measured starts on the same ticks.
    MotionReport graspThumb(int rotGoalRaw, int flexGoalRaw,
                            const SafetyPolicy& policy = {});
    MotionReport graspThumbSequential(int rotGoalRaw, int flexGoalRaw,
                                      const SafetyPolicy& policy = {});

    // Guarded full-hand zero reset, matching the official reset_joints()
    // semantics (all 12 motors -> raw 0 with CASCADED_PID 0x44), but ramped
    // axis-by-axis with low speed/current and bounded per-board recovery.
    // This is a LARGE motion and must only be called with explicit authorization.
    // DEFAULT: synchronized full-hand zero reset. All active axes descend in
    // lockstep from measured starts; no board waits for another to finish.
    HandResetReport resetHandJointsZero(const SafetyPolicy& policy = {});
    HandResetReport resetHandJointsZeroSequential(const SafetyPolicy& policy = {});

    // DEFAULT: software-synchronized whole-left-hand fist. All five fingers are
    // driven in lockstep by normalized progress each tick (six board frames per
    // tick), using IMPEDANCE_GRASP (0x77). Motors hold final targets.
    FistReport makeFist(const FistTargets& targets = {}, const SafetyPolicy& policy = {});
    // Legacy diagnostic only: one board at a time. Not simultaneous motion.
    FistReport makeFistSequential(const FistTargets& targets = {},
                                  const SafetyPolicy& policy = {});

private:
    struct Impl;
    explicit RobotSession(std::unique_ptr<Impl> impl);
    std::unique_ptr<Impl> impl_;
};

const char* resultName(FrameKind kind);
std::string controlModeName(ControlMode mode);
}  // namespace marvin_hand
