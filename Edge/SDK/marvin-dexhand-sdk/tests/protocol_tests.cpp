#include "marvin_hand/protocol.hpp"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
using namespace marvin_hand;
static std::vector<std::uint8_t> bytes(std::initializer_list<int> v) {
    std::vector<std::uint8_t> r;
    for (int x : v) r.push_back(static_cast<std::uint8_t>(x));
    return r;
}
template <size_t N>
static void expect(const std::array<std::uint8_t, N>& got, const std::vector<std::uint8_t>& want) {
    assert(got.size() == want.size());
    for (size_t i = 0; i < N; ++i) {
        if (got[i] != want[i]) {
            std::fprintf(stderr, "byte %zu got=%02x want=%02x\n", i, got[i], want[i]);
            assert(false);
        }
    }
}
int main() {
    // Exact frame used successfully for board 1, IMPEDANCE_GRASP, both motors.
    HandCommand c;
    c.board = 1;
    c.mode = ControlMode::ImpedanceGrasp;
    c.enableMask = 3;
    c.pos1 = 2945;
    c.pos2 = 3000;
    c.speed1 = c.speed2 = 3000;
    c.current1 = c.current2 = 20;
    expect(encodeMotion(c), bytes({0x01, 0x01, 0, 0, 0x77, 0x03, 0x81, 0x0B, 0xB8, 0x0B,
                                   0xB8, 0x0B, 0xB8, 0x0B, 0x14, 0x14}));
    // th_rot probe: board 2, motor1 only, 3.48 degrees.
    HandCommand rot;
    rot.board = 2;
    rot.mode = ControlMode::ImpedanceGrasp;
    rot.enableMask = 1;
    rot.pos1 = 348;
    rot.pos2 = 0;
    rot.speed1 = rot.speed2 = 3000;
    rot.current1 = rot.current2 = 20;
    expect(encodeMotion(rot), bytes({0x02, 0x01, 0, 0, 0x77, 0x01, 0x5C, 0x01, 0, 0,
                                     0xB8, 0x0B, 0xB8, 0x0B, 0x14, 0x14}));
    // Legacy CASCADED_PID frame that successfully drove fingers 3..6.
    c.mode = ControlMode::CascadedPid;
    c.pos1 = 5200;
    c.pos2 = 4963;
    c.speed1 = c.speed2 = 250;
    expect(encodeMotion(c), bytes({0x01, 0x01, 0, 0, 0x44, 0x03, 0x50, 0x14, 0x63, 0x13,
                                   0xFA, 0, 0xFA, 0, 0x14, 0x14}));
    // Guarded full-hand zero-reset target: board3 both motors -> raw 0.
    HandCommand zero;
    zero.board = 3;
    zero.mode = ControlMode::CascadedPid;
    zero.enableMask = 0x03;
    zero.pos1 = zero.pos2 = 0;
    zero.speed1 = zero.speed2 = 250;
    zero.current1 = zero.current2 = 20;
    expect(encodeMotion(zero), bytes({0x03, 0x01, 0, 0, 0x44, 0x03, 0, 0, 0, 0,
                                      0xFA, 0, 0xFA, 0, 0x14, 0x14}));
    expect(encodeFeedbackConfig(1, true), bytes({1, 0, 0, 0, 3, 0x74, 1, 3, 1}));
    expect(encodeFeedbackConfig(6, false), bytes({6, 0, 0, 0, 3, 0x74, 1, 3, 0}));
    expect(encodeClearError(1), bytes({1, 0, 0, 0, 3, 0xA4, 0, 0, 0}));

    // Normal 68-byte left-hand feedback from the captured wire layout.
    std::uint8_t a[68] = {};
    a[0] = 0x81;
    a[1] = 1;
    std::int16_t v = 5;
    std::memcpy(a + 4, &v, 2);
    v = 6;
    std::memcpy(a + 10, &v, 2);
    v = 2945;
    std::memcpy(a + 16, &v, 2);
    v = 3000;
    std::memcpy(a + 18, &v, 2);
    HandFrame f = parseHandFrame(a, 68, 1);
    assert(f.kind == FrameKind::MotionFeedback && f.board == 1);
    assert(f.pos1 == 2945 && f.pos2 == 3000 && f.current1 == 5 && f.current2 == 6);
    assert(isHealthyFeedback(f) && !isMotorError(f));
    // All-zero payload is not a position measurement.
    std::uint8_t z[68] = {};
    z[0] = 0x83;
    z[1] = 1;
    HandFrame zf = parseHandFrame(z, 68, 1);
    assert(zf.kind == FrameKind::MotionFeedback && zf.zeroPayload && !isHealthyFeedback(zf));
    // Latched motor error in normal feedback (captured board1 err=4).
    a[50] = 4;
    f = parseHandFrame(a, 68, 1);
    assert(isMotorError(f) && f.errorFlags[0] == 4);
    // Wrong channel must not be accepted as feedback.
    assert(parseHandFrame(a, 68, 2).kind == FrameKind::Other);
    // Exact captured hardware fault frame prefix; rest padded with zero.
    std::uint8_t fault[68] = {};
    auto prefix = bytes({0x01, 0x06, 0x00, 0x00, 0xEE, 0x01, 0x04, 0x00});
    std::memcpy(fault, prefix.data(), prefix.size());
    HandFrame ff = parseHandFrame(fault, 68, 1);
    assert(ff.kind == FrameKind::FaultEvent && ff.board == 1);
    assert(ff.rawPrefix[4] == 0xEE && ff.rawPrefix[5] == 0x01 && ff.rawPrefix[6] == 0x04);
    assert(std::string(kBoards[0].motor1) == "th_dip" && std::string(kBoards[0].motor2) == "th_mcp");
    assert(std::string(kBoards[1].motor1) == "th_rot" && std::string(kBoards[1].motor2) == "ff_spr");
    assert(boardFinger(4) == "middle" && countsToDegrees(3000) == 30.0);
    std::puts("protocol_tests: all assertions passed");
    return 0;
}
