# 协议参考与故障帧

## 1. 分层

```text
应用 / marvinctl / SDK 高层
  → marvin_hand::encodeMotion / encodeClearError / encodeFeedbackConfig
  → Marvin OnSetChDataA(frame, len, set_ch=1)        [厂商 SDK，UDP 到控制器]
  → 控制器左手末端 485/CAN-FD                        [厂商固件搬运]
  → DexHand 六块板（每板2电机）                       [DexRobot 协议]
```

读方向：`OnGetChDataA(buf,&ch)` 返回一个已封装的帧；`ch` 是子通道。本 SDK 只消费 `ch=1` 的左手帧。官方 DexRobot 库走 ZCAN USB 接口，而本机手接在 Marvin 手臂末端，所以使用 Marvin 作网关、复用官方 payload 语义。

## 2. 主机→手：三种已验证帧

### 2.1 周期反馈配置（9 字节）

```text
wire: [board, 0, 0, 0, 0x03, 0x74, 0x01, 0x03, enable]
                          └CONFIG  └CONFIG_FEEDBACK
                                  mode=PERIODIC, period_units=3 → 30 ms
```

`enable=1` 开、`0` 关。实际调用后从配置应答切到正常68字节数据帧。开遥测本身不产生位置目标；但会启用板卡周期反馈，应事后关闭，避免占用总线。

### 2.2 `CLEAR_ERROR`（9 字节）

```text
[board, 0, 0, 0, 0x03, 0xA4, 0, 0, 0]
```

对应官方 `ClearErrorCommand`：`CONFIG_COMMAND 0x03` + `CLEAR_ERROR 0xA4`。不是 `ClearErr()` 的 `RESET0/RESET1` 手臂参数，二者层级不同。

实机验证：板1正常反馈 `err=4` 时发送该帧；约200 ms后再采样1.5 s，板1 `err=0,0` 且有约57个正常帧。原故障帧示例见下。

### 2.3 运动命令（16 字节 = 4 字节路由 + 12 字节 MotorCommand）

```text
[board,1,0,0, mode,enable, p1L,p1H, p2L,p2H, s1L,s1H, s2L,s2H, i1,i2]
```

官方 `ControlMode`：

| 值 | 名称 | 本项目状态 |
|---:|---|---|
| `0x00` | ZERO_TORQUE | 未用于实机 |
| `0x11` | CURRENT | 未用于实机 |
| `0x22` | SPEED | 未用于实机 |
| `0x33` | HALL_POSITION | 未用于实机 |
| `0x44` | CASCADED_PID | 历史刚性位置实验，非拇指；不应作为拇指标配 |
| `0x55` | PROTECT_HALL_POSITION | 未用；官方称需零位启动 |
| `0x66` | MIT_TORQUE | 未用 |
| `0x77` | IMPEDANCE_GRASP | **本 SDK 推荐/实机验证的拇指抓握模式** |

黄金向量（`tests/protocol_tests.cpp` 精确断言）：

```text
板1 两电机 0x77 p1=2945 p2=3000 s=3000 i=20,20
01 01 00 00 77 03 81 0B B8 0B B8 0B B8 0B 14 14

板2 仅motor1 0x77 p1=348 p2=0 s=3000 i=20,20
02 01 00 00 77 01 5C 01 00 00 B8 0B B8 0B 14 14
```

小端有符号16位位置；速度/电流按官方 `MotorCommand` 编码。`impedance_grasp` 文档说明接触时自动减力、保持位置直到接触。它不是“零力”，也不是碰撞认证。

## 3. 手→主机：反馈解析

### 3.1 正常运动反馈

条件（实测稳定成立）：`length==68 && channel==1 && a[1]==1 && 0x81<=a[0]<=0x86`。`board=a[0]-0x80`。字段偏移见 `hardware_mapping.md`。SDK `HandFrame.kind=MotionFeedback`。

`a[4..67]` 全零时 `zeroPayload=true`，不是“位置归零”；不得更新时间戳、不得判到位。其他长度/消息类型（如 `a[1]==0` 的配置应答）为 `Other`，不能拿去更新运动状态。

### 3.2 错误状态有两种表现

1. **正常反馈携带锁存错误**：`a[50]` 或 `a[51]` 非零，例板1 `err1=4,err2=0`。SDK `isMotorError(frame)==true`。这会影响该板后续命令，需定位原因并清错。
2. **独立故障事件帧**：实测68字节前缀：

```text
board=1: 01 06 00 00 EE 01 04 00 ...
board=5: 05 06 00 00 FF FF FF FF FF FF ...
board=6: 06 06 00 00 FF FF FF FF FF FF ...
其他板（如历史日志中的 0506、0606、0906 前缀）同样出现过故障事件；具体原因需保留原帧，不能仅按 board1 的 EE 参数错误解码。
```

SDK 识别规则：`length>=4 && a[1]==6`；`board=a[0]`。`a[4..6]` 的 `EE 01 04` 按官方 `messages.py::_decode_error` 可读为：`0xEE=MOTOR_ERROR`，`0x01=MOTOR1_ERROR`，`0x04=PARAM_ERROR`。`FF` 类帧是另一种保护/故障上报，不能仅靠 `EE` 模式解码全部原因；保留原字节用于复盘。`errorFlags`是正常反馈的 `a[50]/a[51]`，不是故障事件的 `EE` 字节，避免混淆。

官方错误码枚举：`CURRENT_OVERLOAD=1,HALL_ERROR=2,STALL_ERROR=3,PARAM_ERROR=4`。这次拇指单轴硬推对应4，是参数/控制错误；不能把它当普通接触力信号继续硬顶。其他板历史出现过故障事件6、锁存4等。

## 4. Marvin 手臂 API 使用注意

- 所有厂商全局接口非线程安全；`OnLinkTo` 后必须 `OnRelease`。析构 RAII。
- `OnSetChDataA` 是发送队列：成功返回只代表入队，不代表手已动/到位；必须以反馈为准。首版曾因队列连发过快导致故障，之后加最小步间隔250 ms并等待位置。
- `OnLocalLogOff()`抑制大量厂商日志；`OnGetServoErr_A/B(long[7])` 与 `OnGetBuf(DCSS*)` 为只读。
- 官方仓库检出的 `libMarvinSDK.so` 在ARM主机 link失败（wrong format）；用`g++ *.cpp -shared -DCMPL_LIN -lpthread -lrt`从厂商源码编译。
- 历史程序链接的 `~/marvin-middle.H2JmT9/libcheck.so` 是早期调试副本，本 SDK 不依赖它；正式构建使用厂商源码生成的 `build/libMarvinSDK.so`。
