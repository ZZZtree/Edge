#pragma once
// Pure wire-protocol layer for the ZLG/DexRobot DexHand CAN-FD protocol as
// carried in Marvin controller sub-channel 1 (OnGet/SetChDataA).
// This header has no vendor dependency and is unit-testable on any host.
#include <array>
#include <cstdint>
#include <cstring>
#include <string>

namespace marvin_hand {

inline constexpr int kBoardCount = 6;
inline constexpr int kMotorsPerBoard = 2;
inline constexpr int kMotorCount = 12;
inline constexpr int kRawCountsPerDegree = 100;  // CASCADED_PID / IMPEDANCE_GRASP

enum class ControlMode : std::uint8_t {
    ZeroTorque = 0x00,
    Current = 0x11,
    Speed = 0x22,
    HallPosition = 0x33,
    CascadedPid = 0x44,
    ProtectHallPosition = 0x55,
    MitTorque = 0x66,
    ImpedanceGrasp = 0x77,  // vendor-recommended for grasping
};

// Board numbers on the wire are 1..6 for the LEFT hand. Right-hand boards
// use 7..12 and are outside the scope of this SDK's tested API.
struct BoardInfo {
    int board;                 // 1..6
    const char* finger;
    const char* motor1;        // first position axis (feedback .x)
    const char* motor2;        // second position axis (feedback .y)
};
inline constexpr BoardInfo kBoards[kBoardCount] = {
    {1, "thumb", "th_dip", "th_mcp"},
    {2, "thumb_rotation+spread", "th_rot", "ff_spr"},
    {3, "index", "ff_dip", "ff_mcp"},
    {4, "middle", "mf_dip", "mf_mcp"},
    {5, "ring", "rf_dip", "rf_mcp"},
    {6, "little", "lf_dip", "lf_mcp"},
};

struct HandCommand {
    std::uint8_t board = 1;             // 1..6 on the left-hand 485 bus
    ControlMode mode = ControlMode::ImpedanceGrasp;
    std::uint8_t enableMask = 0x03;     // bit0 motor1, bit1 motor2
    std::int16_t pos1 = 0;              // 0.01 degree raw position units
    std::int16_t pos2 = 0;
    std::uint16_t speed1 = 3000;
    std::uint16_t speed2 = 3000;
    std::uint8_t current1 = 20;         // mA, valid 10..599
    std::uint8_t current2 = 20;
};

inline bool validBoard(int board) { return board >= 1 && board <= kBoardCount; }

// Marvin DDSS wrapper header [board, 1, 0, 0] + official MotorCommand payload:
// [mode, enable, pos1 LE16, pos2 LE16, speed1 LE16, speed2 LE16, i1, i2].
inline std::array<std::uint8_t, 16> encodeMotion(const HandCommand& c) {
    std::array<std::uint8_t, 16> f{};
    f[0] = c.board;
    f[1] = 1;
    f[4] = static_cast<std::uint8_t>(c.mode);
    f[5] = c.enableMask;
    std::memcpy(&f[6], &c.pos1, 2);
    std::memcpy(&f[8], &c.pos2, 2);
    std::memcpy(&f[10], &c.speed1, 2);
    std::memcpy(&f[12], &c.speed2, 2);
    f[14] = c.current1;
    f[15] = c.current2;
    return f;
}

// CONFIG_FEEDBACK: periodic feedback every 30 ms.
inline std::array<std::uint8_t, 9> encodeFeedbackConfig(int board, bool enable) {
    return {static_cast<std::uint8_t>(board), 0, 0, 0, 0x03, 0x74, 0x01, 0x03,
            static_cast<std::uint8_t>(enable ? 1 : 0)};
}

// CLEAR_ERROR: CONFIG_COMMAND 0x03 + CLEAR_ERROR 0xA4.
inline std::array<std::uint8_t, 9> encodeClearError(int board) {
    return {static_cast<std::uint8_t>(board), 0, 0, 0, 0x03, 0xA4, 0, 0, 0};
}

enum class FrameKind { None, MotionFeedback, FaultEvent, Other };

struct HandFrame {
    FrameKind kind = FrameKind::None;
    int board = 0;
    int wireLength = 0;
    std::int16_t pos1 = 0, pos2 = 0;
    std::int16_t current1 = 0, current2 = 0;
    std::int16_t velocity1 = 0, velocity2 = 0;
    std::uint8_t errorFlags[2] = {0, 0};  // payload bytes D46/D47 -> wire a[50]/a[51]
    std::array<std::uint8_t, 12> rawPrefix{};
    bool zeroPayload = false;
};

inline std::int16_t readLe16(const std::uint8_t* p) {
    std::int16_t v;
    std::memcpy(&v, p, 2);
    return v;
}

// Parse one frame returned by OnGetChDataA. `length` is its return value and
// `channel` is the ret_ch output. Normal left-hand motion feedback is 68 bytes,
// channel 1, a[0]=129..134 (0x81..0x86), a[1]=1. A fault event has a[1]=6.
inline HandFrame parseHandFrame(const std::uint8_t* a, long length, long channel) {
    HandFrame out;
    out.wireLength = static_cast<int>(length);
    if (!a || length <= 0) return out;
    for (int k = 0; k < 12 && k < length; ++k) out.rawPrefix[k] = a[k];
    if (length >= 4 && a[1] == 6) {
        out.kind = FrameKind::FaultEvent;
        out.board = a[0];
        return out;
    }
    if (length == 68 && channel == 1 && a[1] == 1 && a[0] >= 0x81 && a[0] <= 0x86) {
        out.kind = FrameKind::MotionFeedback;
        out.board = static_cast<int>(a[0]) - 0x80;
        // Official feedback payload starts at wire byte 4.
        out.current1 = readLe16(a + 4);
        out.velocity1 = readLe16(a + 6);
        out.current2 = readLe16(a + 10);
        out.velocity2 = readLe16(a + 12);
        out.pos1 = readLe16(a + 16);
        out.pos2 = readLe16(a + 18);
        out.errorFlags[0] = a[50];
        out.errorFlags[1] = a[51];
        bool zero = true;
        for (int k = 4; k < 68; ++k) zero = zero && a[k] == 0;
        out.zeroPayload = zero;
        return out;
    }
    out.kind = FrameKind::Other;
    return out;
}

inline bool isMotorError(const HandFrame& f) {
    return f.kind == FrameKind::MotionFeedback && (f.errorFlags[0] || f.errorFlags[1]);
}
inline bool isHealthyFeedback(const HandFrame& f) {
    return f.kind == FrameKind::MotionFeedback && !f.zeroPayload && !isMotorError(f);
}
inline int countsToMilliDegrees(int counts) { return counts; }
inline double countsToDegrees(int counts) { return counts / static_cast<double>(kRawCountsPerDegree); }
inline std::string boardFinger(int board) {
    return validBoard(board) ? kBoards[board - 1].finger : "invalid";
}
}  // namespace marvin_hand
