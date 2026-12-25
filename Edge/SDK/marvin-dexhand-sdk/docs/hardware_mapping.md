# 硬件映射与单位

## 1. 物理/网络

| 项 | 已验证值 |
|---|---|
| 主机 | `ubuntu`，用户 `rock`，Linux `5.15.148-tegra`，`aarch64` |
| 主机有线口 | `eno1`，`192.168.1.100/24`，carrier=1 |
| 控制器 | `192.168.1.190`，控制系统版本 `100343009`，可从主机 ping 通 |
| 左手末端总线 | Marvin SDK `OnGetChDataA/OnSetChDataA` 的 `set_ch=1`（485/CAN 子通道） |
| 右手 | 历史程序的 B 通道/板7..12；**本 SDK 未测试也不封装右手运动** |

厂商 `contrlSDK100343` 是当前维护版；旧 `contrlSDK/` 协议不向下兼容。SDK 根目录中的 `MarvinSDK.h` 注释和 `c++_doc_contrl.md`/`README.md` 的 git blob 是行为依据。

## 2. 左手板/电机表

映射来源：官方 `DexRobot/pyzlg_dexhand` 仓库 `pyzlg_dexhand/dexhand_interface.py` 的 `joint_names`（`th_dip,th_mcp | th_rot,ff_spr | ff_dip,ff_mcp | ...`）以及 `get_firmware_versions()` 的 `board_to_joints`。本次还由真实反馈变化验证。

| wire board | 官方 board_idx | motor1（反馈 `pos1`） | motor2（反馈 `pos2`） | 实测要点 |
|---:|---:|---|---|---|
| 1 | 0 | `th_dip`：拇指耦合远端屈曲 | `th_mcp`：拇指掌指屈曲 | 两个轴必须协同；只推 motor1 会在约13°报 PARAM_ERROR |
| 2 | 1 | `th_rot`：拇指旋转/对掌 | `ff_spr`：四指张开 | 只转拇指用 enable `0x01`；实测 `th_rot` 可平稳从0.48°到29.85° |
| 3 | 2 | `ff_dip`：食指远端耦合 | `ff_mcp`：食指掌指 | 两轴都能分段屈曲，较慢 |
| 4 | 3 | `mf_dip`：中指远端耦合 | `mf_mcp`：中指掌指 | 本机反应最佳，可达约52° |
| 5 | 4 | `rf_dip`：无名指远端耦合 | `rf_mcp`：无名指掌指 | 第一轴可达约52°；第二轴常停/慢，约30°附近 |
| 6 | 5 | `lf_dip`：小指远端耦合 | `lf_mcp`：小指掌指 | 低速、可达约37°/30°；曾报故障，需有限恢复 |

注意命名约定：官方注释把每指第二电机叫 MCP、“coupled DIP”对应另一个电机；不要把 `motor1` 想当然当成 MCP。本表 motor1/motor2 指命令和反馈中的顺序。

## 3. 反馈字段（正常 MotionFeedback）

SDK 返回 `n=68, channel=1, a[0]=0x81..0x86, a[1]=1` 时，有效 payload 从 `a[4]` 开始：

| 含义 | 原始字节 | 类型 | 说明 |
|---|---|---|---|
| motor1 电流 | `a[4..5]` | int16 LE | 协议名义 mA；调试观测值0..68 |
| motor1 速度 | `a[6..7]` | int16 LE | 单位以固件为准，主要诊断 |
| motor2 电流 | `a[10..11]` | int16 LE | 与 motor1 独立 |
| motor2 速度 | `a[12..13]` | int16 LE |  |
| `pos1` 位置传感器1 | `a[16..17]` | int16 LE | 0.01°原始单位；即 SDK `f.pos1/x` |
| `pos2` 位置传感器2 | `a[18..19]` | int16 LE | 0.01°原始单位；即 `f.pos2/y` |
| motor1 错误状态 | `a[50]` | uint8 | 正常反馈内的锁存错误，例：板1 `err=4` |
| motor2 错误状态 | `a[51]` | uint8 | 0=正常 |

厂商官方 `messages.py::_decode_feedback` 把 `current` 叫 mA、`position_sensor` 叫 angle=raw/100。`a[46..]` 等字节曾用于 encoder 等扩展字段，本 SDK 不赋予额外语义。全零 payload 必须判无效。

位置读数不是连续平滑值：编码器/量化步长约54计数（0.54°）。同一次静止采样可能在相邻档位跳，如板4 `2945/3000`、板5 `4909..4963`、小指 `2890..2945`。到位容差70–80计数是有意的。

## 4. 命令单位与模式

Marvin `OnSetChDataA` 只负责把字节送到左手末端总线。本 SDK 组装：

```text
wire[0..3] = board, 1, 0, 0            # DDSS 路由头
wire[4..15] = MotorCommand 12 bytes
  mode, enableMask,
  pos1 int16 LE, pos2 int16 LE,
  speed1 uint16 LE, speed2 uint16 LE,
  current1 u8 mA, current2 u8 mA
```

- `enableMask`: `0x01` motor1 only，`0x02` motor2 only，`0x03` both。总线上用0x02未在本项目重点验证；SDK 仅允许1或3，避免误动作。
- `pos = angle_deg × 100` 对 `CASCADED_PID 0x44` 和 `IMPEDANCE_GRASP 0x77` 成立（官方 `_scale_angle` 非Hall模式）。`3000` 代表30°。
- `current` 官方范围10–599 mA；默认20 mA最低档附近。本 SDK 拒绝<10。
- `speed` 官方默认15000；本 SDK 抓握默认3000，非拇指旧实验用250非常慢。范围0..32767。
- 官方 `control_modes.rst`：`IMPEDANCE_GRASP 0x77`是抓握默认/推荐，接触时自适应降力；`CASCADED_PID 0x44`是更硬的位置控制。本机 `0x77` 在拇指三轴实机验证成功；旧 `0x44` 仅在非拇指手指数千计数缓慢屈曲中有历史数据，且误用于单轴拇指失败。
- `th_rot` 官方范围0–150°，`th_mcp/th_dip` 0–90°。不要把我方历史实验的目标范围/停顿当成机械极限。

## 5. Marvin 手臂状态与 SDK 调试接口

- 官方状态：`0`下伺服/复位；`1`位置跟随；`2`PVT；`3`扭矩/阻抗；`4`协作释放；`100`错误待清；`101..103`切换瞬态。
- `m_CmdState` 是最近指令码，不是故障。实机正常使能后一直可见 `cmd=-1`。
- 健康判据：`state==1 && err==0` 且 14 个伺服错误码全0；不要要求 `cmd==0` 或 `state==0`。
- `ClearErr()` 写复位参数 `RESET0/RESET1`；实测把 `state=100,err=15` 清到 `state=0,err=0`。但若已正常，旧脚本 `reset` 的严格前置检查可能退出7，不要误判为清错失败；直接查 status/SDK reset-controller。
- `Disable('A')/Disable('B')` 调用官方“下使能/复位”，设置 target state 0。实测返回成功后 `state=0, cmd=-1, err=0`，需要重新 `SetJointMode` 才能进入正常位置模式。
- `SetJointMode('A',10,10)`/`('B',10,10)` 是官方低速度/加速度使能流程；内部检查静止、错误、伺服错误、切位置。实测两臂从状态0回到状态1，切换时 `arm1` 曾短暂101后稳定1。手臂保持在当前关节位，不需要也不应擅下发新关节目标。
- 重新使能后手部位置可能继续缓慢收敛/轻微变化（实测手臂仍原位，但手板反馈与使能前略有差异），以反馈为准。
