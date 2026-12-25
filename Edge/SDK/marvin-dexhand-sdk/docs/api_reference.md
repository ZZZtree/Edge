# API 参考（v0.6.0）

头文件：`include/marvin_hand/protocol.hpp`（纯协议，无厂商依赖）与 `include/marvin_hand/sdk.hpp`（需要链接厂商库）。

## 1. 纯协议层 `marvin_hand`

| 符号 | 契约 |
|---|---|
| `encodeMotion(HandCommand)` | 返回16字节wire帧；黄金向量见 `docs/protocol_reference.md` |
| `encodeFeedbackConfig(board, enable)` | 9字节，周期约30ms |
| `encodeClearError(board)` | 9字节 `board,0,0,0,03,A4,0,0,0` |
| `parseHandFrame(ptr,n,ch)` | 无副作用纯解析；输出 `FrameKind` 与反馈字段；错误/无效/其他帧不乱填 |
| `isHealthyFeedback/isMotorError` | 正常且非零且无锁存err / 有锁存err |
| `countsToDegrees` | raw/100；例如3000→30.0° |
| `kBoards[]` | 左侧六板及两轴的官方命名 |

## 2. `RobotSession`

`static std::unique_ptr<RobotSession> open(std::string& error)`：先 `CheckSDKTypeCompat` 再 `OnLinkTo`；失败返回null并写原因。析构 `OnRelease`。禁止拷贝；一个控制器只允许一个拥有者。

只读/控制器：

| 方法 | 行为/返回 |
|---|---|
| `snapshot(RobotSnapshot&)` | `OnGetBuf` → 两臂 state/cmd/error/pdo/7关节角/温度；`ArmStatus::positionReady()` 仅 `state==1 && error==0` |
| `servoErrors(ServoErrors&)` | 两臂各7个原始伺服码；`clean()`全0 |
| `clearControllerErrors()` | 厂商 `ClearErr()`，清双臂锁存错误参数 |
| `disableArms()` | `Disable('A'/'B')`，目标 state0 下伺服/复位；返回两调用是否成功 |
| `enableArmsPosition(v,a,timeout)` | `SetJointMode('A',v,a)`、`'B'`；轮询两臂 positionReady；不发送关节目标 |

手部传输：

| 方法 | 行为/返回 |
|---|---|
| `setHandTelemetry(board,on)` / `setHandTelemetryAll(on)` | 只开关周期反馈，不是电机使能；调用者成功后应成对关闭 |
| `clearHandBoard(board)` | 发协议清错，仅入队成功；是否恢复看后续反馈，不保证故障根因消失 |
| `send(HandCommand)` | 校验board1..6/enable1..3/current≥10/speed≤32767，发16字节；成功仅代表入队 |
| `readHandFrame(HandFrame&)` | 非阻塞取一个pending帧；true表示读到任意帧，须查kind |
| `drainHandFrames(last)` | 取完当前pending；返回数量 |
| `recoverHandBoard(board,policy,&residual)` | 清错→等fresh健康正常反馈持续500ms→true；超时false；不负责判断根因或重发 |
| `graspThumb(rotGoalRaw,flexGoalRaw,policy)` | 高层受保护拇指协同抓握；返回 `MotionReport` |
| `graspThumbSequential` | 旧顺序诊断：先转th_rot完成再屈曲；已不被CLI默认调用 |
| `resetHandJointsZero(policy)` | 全手六板十二电机分步归零到raw0，`CASCADED_PID 0x44`；返回 `HandResetReport` |
| `resetHandJointsZeroSequential` | 旧v0.3逐板自适应多轮诊断实现；已不被CLI默认调用 |
| `makeFist(FistTargets,policy)` | **默认软件同步握拳**：每tick同时给全部活动板发同一归一化进度目标，`IMPEDANCE_GRASP 0x77`；返回 `FistReport` |
| `makeFistSequential(FistTargets,policy)` | 旧v0.4顺序诊断模式，逐板完成再下一个；不是同步动作 |

`graspThumb`目标校验 `rot 0..15000`、`flex 0..9000`。它自行开启/关闭板1/2遥测，不在结束时主动松开（保持最后目标）。若无法开遥测/基线不健康/硬电流/手臂非健康则 `aborted`，不发更多目标；已有板锁存错会尝试恢复。某板超时不等于 `aborted`，只是未达标/park，详情看 `MotionReport.detail`。

`MotionReport`字段：`attempted`是否发过运动；`goalReached`旋轴与屈轴目标都达容差；`parkedByFault`该板因重复故障/恢复失败被停；`aborted`全局安全中止；`recoveries/faultFrames`；`lastPos1/lastPos2`为板1 th_dip/th_mcp最后实测；`detail`含逐步骤目标/实测/峰值及`FAULT_EVENT/RECOVERY`事件。

`HandResetReport`字段：`attempted`；`roundsUsed`实际使用的自动收敛轮数；`reached[1..6]`每板两轴最终是否都≤容差80（结束时按最终实测统一重算）；`boardsAtZero`；`allZero`（六板全部）；`parkedByFault[1..6]`；`finalPos1/finalPos2[1..6]`；`recoveries/faultFrames/aborted`；`detail`含每步与每轮`ROUND_SUMMARY`。

`resetHandJointsZero` **一次调用内部自动多轮收敛**。`SafetyPolicy`相关字段：`resetMaxRounds=12`（最多轮数）、`resetNoProgressRounds=2`（单轴连续无有效进展轮数达到即park）、`resetProgressCounts=40`（实测下降至少40计数才记为该轴本轮有进展）。每轮从最新实测继续；一个轴本轮超时只结束本轮推进，下一轮仍可重新驱动；某轴有进展则连续无进展计数清零。只有连续无进展、已进容差、软限流或故障park才不再驱动该轴。全局abort条件仍为硬限流/手臂不健康/发送失败。

`FistTargets`默认值来自官方FIST演示：`thRot=12000`、`thMcp=3000`、`thDip=3000`、`fingerMcp=9000`、`fingerDip=9000`。`makeFist`对所有板使用`IMPEDANCE_GRASP`；板2只enable motor1`th_rot`，不驱动`ff_spr`；其余板双电机。每轴从实测向目标递增，达到前一目标才继续+步长；单轮超时只影响本轮，下一轮从实测重试；连续`resetNoProgressRounds`轮增长不足`resetProgressCounts`且未达容差才停轴。软限流停该板，硬限流/手臂不健康全局中止；故障清错每板最多2次。`FistReport`含`attempted/allReached/aborted/roundsUsed/boardsAtGoal/recovered/faultFrames/reached[1..6]/parkedByFault/finalPos1/finalPos2/detail`。动作结束保持最后目标，不自动松开。

v0.6.0：上述多轮语义属于`makeFistSequential`；默认`makeFist`是`src/fist_sync.cpp`同步节拍。`resetHandJointsZero`默认转到`src/reset_sync.cpp`：`ticks=ceil(maxStartTravel/stepCounts)`， tick k目标为`start - round(max(start-goal,0)*k/ticks)`；`CASCADED_PID`，所有板双电机enable3，逐板软硬限流/恢复与`HandResetReport.ticksPlanned/ticksCompleted`。`graspThumb`默认转到`src/thumb_sync.cpp`：板1双轴+板2仅motor1同节拍从实测起点线性到目标，`IMPEDANCE_GRASP`，`MotionReport.ticksPlanned/ticksCompleted`。默认`SafetyPolicy.syncTickMs=350`、`stepCounts=300`、`speed=3000`、`currentMa=20`。

v0.5.0同步语义：`makeFist`不再调用逐板顺序循环。`ticks = ceil(maxTarget / stepCounts)`（默认 `ceil(12000/300)=40`）；tick k目标=`round(goal*k/ticks)`，所以拇指MCP/DIP每拍约75计数、拇指旋转约300、四指每拍约225计数，按各自量程同一比例同时到终态。每拍先向板1..6全部活动板入队，再按`max(syncTickMs=350,minStepMs)`等待/刷新反馈；约几十毫秒内六板都已收到本拍目标，属于**软件同步**，不是CAN单帧硬同步广播。`FistReport.ticksPlanned/ticksCompleted`报告进度，`roundsUsed=1`仅兼容占位。软/硬限流、故障清错park、最终保持不变；若板故障停后会停在故障前最后节拍目标。最终settle最多`settleTimeoutMs`等待滞后的健康轴到终态。

v0.5.0仅完成代码修改、离线编译/协议测试，未重新做实机运动验证。v0.4实机结果属于顺序旧模式，不能冒充同步版结果。

CLI `reset-hand-zero`默认步长1°（100计数）、速度3000、电流20mA、settle6000ms、`--rounds 12`、`--stall-rounds 2`。顺序逐板；软电流90mA停该板；硬电流140mA全局中止；故障清错最多2次/板（重试次数在整次调用所有轮间共享，不会每轮重置）。返回5表示自动多轮后确有轴达到无进展平台或仍有残差，不是单轮没跑完，也不是程序崩溃。

`SafetyPolicy`可调整但不是“越大越快”的调参游戏；改变默认需理解风险与重新验证。手部运动失败返回路径不会擅自用更高电流重试。

## 3. CLI退出码

| 退出码 | 含义 |
|---:|---|
| 0 | 命令成功；`thumb` 表示目标达成且无中止/park（电流软限停住可能返回5） |
| 2 | 用法/参数非法 |
| 3 | 连接失败 |
| 4 | 操作/健康检查失败（如伺服不清净、清错后仍不健康、使能超时） |
| 5 | 运动已受控结束但目标未全部达到（例如轴停住，未发生全局abort） |
| 6 | `thumb` 整体安全中止（硬限流/反馈失效/手臂不健康等） |

`clear-errors`没有观察到锁存错时不发送任何命令，返回0。`reset-controller`成功后手臂是state0；必须显式`enable-arms`才能回正常位置态。`observe`需1..30秒。

## 4. 调用者责任

- 不要并发调用同一全局 SDK；库无内部锁。后台若需连续遥测，由单一owner进程管理。
- 不要绕过 `send` 直接 `OnSetChDataA` 的原始绕过高层又期望恢复保护；直接发原始帧前自行实现闭环安全。
- `graspThumb`返回后遥测已关闭，但电机可能保持。若要改姿态先读状态再决定；若要维修停机交人类执行断电/授权流程。
- 所有日志如需给其他模型，保留原始计数与故障原帧，勿只写形容词“成功/失败”。
