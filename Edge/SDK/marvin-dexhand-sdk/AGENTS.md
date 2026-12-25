# AGENTS.md — 其他 AI 模型接入本 SDK 前必须遵守的契约

版本：`0.6.0`（2026-12-25）。本文件是操作约束，不是建议列表。硬件运动具有物理风险；不确定时停在只读模式并询问人类。

## 1. 先认识系统边界

- 主控：NVIDIA Jetson，Ubuntu，`aarch64`，主机名 `ubuntu`，用户 `rock`。
- 控制器：Marvin 双臂控制器，SDK 连接 IPv4 `192.168.1.190`；主机 `eno1` 正常为 `192.168.1.100/24`、carrier=1。
- 本 SDK 控制的是**左手 DexHand**以及手臂控制器的复位/使能；不要碰右臂/右手，除非任务明确授权且重新验证映射。
- Marvin 与 DexHand 是两层不同设备：Marvin SDK 的 `OnGet/SetChDataA(..., set_ch=1)` 只是左手 485 子通道的搬运层；内层是 DexRobot/ZLG DexHand CAN-FD 协议。
- `state` 是手臂当前状态，`cmd` 只是最近指令码，`err` 才是错误码。正常使能后常见 `state=1, cmd=-1, err=0`；**`cmd=-1` 不是错误**。

## 2. 强制安全规则

1. 未得到用户明确动作授权时，只允许运行只读命令：`marvinctl status`、`marvinctl observe --seconds N`。
2. `marvinctl thumb`、`fist`、`reset-hand-zero`、`clear-errors`、`reset-controller`、`enable-arms` 以及参考程序中的任何 motion 都会改变硬件/状态；不要在“整理文档/测试 SDK”时顺便执行运动。`reset-hand-zero` 与 `fist` 都是大行程动作，必须单独明确授权；`fist` 完成后电机保持最后目标，不会自动松开。
3. 发运动前必须同时满足：双臂 `state==1 && err==0`、左右臂 7 个伺服错误码全 0、通信反馈帧持续刷新、目标在手部明确映射内。
4. 使用厂商推荐抓握模式 `IMPEDANCE_GRASP (0x77)` 做拇指/抓握；`CASCADED_PID (0x44)` 是刚性位置控制，历史上仅用于非拇指手指的缓慢屈曲实验，不应盲目用于拇指耦合关节。
5. 低电流起步：本 SDK 默认 `20 mA`、速度 `3000`、步长 `300` 原始计数（=3°）。观测电流软限 `90 mA`（停止继续屈曲）、硬限 `140 mA`（中止）。这些是本项目保守阈值，不是厂商安全认证值；不要擅自提高。
6. 每次只改变小步目标；等待真实反馈到达后再走下一步。不要按固定延时连续灌多条越来越大的目标。
7. 清错不等于故障原因消失。`CLEAR_ERROR` 后必须重新读取实测位置、检查故障码清零，再从实测位置继续；同板最多自动恢复 2 次，重复故障必须停该板。
8. 拇指不能再犯的历史错误：不要把 `th_dip` 单独一直推；它是耦合远端轴，必须让 `th_mcp` 主动屈曲并让 `th_rot` 参与对掌。

## 3. 板号与自由度（左手，wire board = index+1）

| 板号 | motor1 → 反馈 `pos1/x` | motor2 → 反馈 `pos2/y` | 备注 |
|---|---|---|---|
| 1 | `th_dip` 拇指耦合远端屈曲 | `th_mcp` 拇指掌指屈曲 | 抓握时两电机同时 enable=0x03 协同 |
| 2 | `th_rot` 拇指旋转/对掌 | `ff_spr` 食指张开（四指展开） | 只转拇指时 enable=0x01，别带 motor2 |
| 3 | `ff_dip` 食指远端 | `ff_mcp` 食指掌指 | 非拇指屈曲轴 |
| 4 | `mf_dip` 中指远端 | `mf_mcp` 中指掌指 |  |
| 5 | `rf_dip` 无名指远端 | `rf_mcp` 无名指掌指 | 第二轴较易停 |
| 6 | `lf_dip` 小指远端 | `lf_mcp` 小指掌指 |  |

角度→目标：`raw_target = angle_degrees × 100`（0.01° 原始单位）。官方范围：`th_rot 0–150°`，`th_mcp/th_dip 0–90°`；其他手指典型 `0–90°`。实测位置以反馈为准，单一采样值可能量化在约 54 计数档位间跳动。

## 4. 标准操作顺序

```text
只读 status / observe
  ├─ 双臂 state=1 err=0 且伺服错误全0 → 可做授权的高层动作
  ├─ 双臂 state=100（有错）→ clear-controller 流程 → enable-arms → 复检
  ├─ 双臂 state=0（下伺服）→ enable-arms → 复检
  └─ 任一检查失败/无法解释 → 停，报告，不运动
```

- 控制器复位是两件事：`ClearErr()` 清锁存错误；`Disable('A')/Disable('B')` 下使能到 `state=0`。之后要 `SetJointMode('A',10,10)`、`SetJointMode('B',10,10)` 回到 `state=1`。`Disable` **不会**把手指机械张开。
- 手部锁存错误：定位到具体板，用 `CLEAR_ERROR`（payload `03 A4`）清；验证正常反馈 `err50=err51=0` 连续约 500 ms；再继续。
- 手指机械复位/张开：从当前实测位置向减少计数方向分步推进到初始参考；不能把“清错”当作“已张开”。参考工具使用原实测初值，可能受慢响应/量化影响，不保证每次完全归零。
- 全手硬件零位测试：v0.6.0 `reset-hand-zero`/`resetHandJointsZero` 默认与握拳相同的**同步节拍下降**：所有轴按同一进度从实测起点向raw0并发下降，每tick驱动全部活动板；软/硬限流、故障清错park保留。`resetHandJointsZeroSequential`只是旧逐板实机配方，禁止作为默认。v0.6同步复位尚未实机验证，历史多轮残差数据属于旧顺序版，不得冒充新版结果。
- 全手握拳 `fist`与`thumb`：均默认**软件同步节拍**`IMPEDANCE_GRASP(0x77)`，从实测起点按归一化进度同一节拍驱动全部活动轴。`makeFistSequential`/`graspThumbSequential`仅诊断。v0.5同步握拳已有一次实机30/30拍证据；v0.6复位与同步拇指仅编译/离线测试，未获新动作授权不能运行。

## 5. 观测和判断规则

- `pos1/pos2` 是位置传感器读数（0.01°原始计数）；`current1/current2` 是两电机电流反馈；`err50/err51` 是正常反馈里的电机错误标志。
- 全零 payload 不是位置 0，是无效帧，必须丢弃。不是 `MotionFeedback` 的帧不要更新位置/最后有效时间。
- 一个轴“本轮不动”只说明超时内没到位，不等于机械极限；它可能在进程退出后继续缓慢收敛。重新从实测位置分步是合法的；不要重复发同一超时目标形成压力累积。
- 用户提供目视反馈（例如“拇指还有很大空间”）是一等证据；与软件假设冲突时，优先重新检查映射、模式、范围与协同关系，不要坚持“已接近极限”。

## 6. 交付时的必须记录项

任何一次实机动作，报告至少包含：执行前原始位置、每步目标/实测/电流峰值、是否出现 fault frame 与原帧、恢复次数、最终原始位置、控制器 `state/cmd/err`。区分“已实机验证”“仅编译/离线测试”“推断”。不得把部分屈曲称为完全握拳，不得把清理锁存错误说成故障根因消失。

## 7. 代码入口

- 可复用 SDK：`include/marvin_hand/protocol.hpp`、`include/marvin_hand/sdk.hpp`、`src/sdk.cpp`。
- 统一 CLI：`apps/marvinctl.cpp`；构建：`scripts/build.sh`。
- 详细设计、协议、事故复盘、证据：`docs/`、`evidence/`。
- `reference/verified-cli/` 是本次实机演进中实际编译过的独立程序，作为证据/配方保留；优先使用 SDK 而不是复制粘贴旧程序。
