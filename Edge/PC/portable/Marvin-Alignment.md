# Marvin 双臂与四模块工程对齐

本次交付是迁移起点。现有工程仍按原路径运行。portable/robots/marvin 已包含从 Orin v2.0-marvin/model 复制的仿真资产和初版适配器，v2.2-pool/model 指向同一目录。其余模块尚未迁移。当前不连接硬件。

## 四个模块的职责与依赖

| 模块 | 承担的工作 | 边界 |
|---|---|---|
| Brain | Agent 维护目标、动态任务图、记忆、验证与恢复，模型策略根据观测提出动作，RSI 离线评估策略修改 | 查询能力列表，使用技能名、物体 ID、带坐标系的位姿和版本，不导入厂商 SDK |
| EdgeHarness | 为 Brain 提供推理服务，调度可提前计算的节点，管理取消、资源租约、KV 和共享帧 | 负责请求何时执行，任务依赖的语义由 Brain 决定。撤销推理不等于停止运动 |
| Motion | 处理动作资源互斥、预演、轨迹校验、双缓冲、超时和停止，调用注入的机器人适配器 | 通用执行流程不依赖 Marvin 的关节名、手指数量或控制器协议 |
| Robots / Marvin | 提供模型资产、各侧关节映射及限位、工具坐标系、手势模板、运动学及仿真和真机驱动 | 手臂、末端工具、安装支架及工位标定分别配置。切换夹爪时同步更换工具描述与动作能力 |

建议运行链路为机器人上报带时间戳的状态与三路图像 → EdgeHarness 管理共享帧和模型调用 → Brain 生成带版本号的技能请求 → Motion 核对版本、预演、执行 → Marvin 返回实测状态及错误 → Brain 验证结果。模型也可输出动作段，由 Motion 校验动作维度、关节顺序、单位、时间及本体版本。约定上层使用米、弧度、秒，位姿显式声明 frame_id，四元数顺序 wxyz。厂商单位换算留给驱动。

固定工位只需三视角标定。分别保存相机投影类型、内参、相对工位的外参、左右臂基座变换和工具中心点。用已知标志点验证跨视角重投影和基座定位误差。当前没有实机标定值。工位变更需要更新标定并使旧坐标计划失效。

## 厂商资料核对

1. [手册与图档](https://alidocs.dingtalk.com/i/p/WO4GjWeoDKJeQzDR/docs/lyQod3RxJKOGPPD7CYAlwnpjJkb4Mw9r)　索引包含 M6S-CCS-696、809，M3S-CCS-920，M6S-Lite-CCS-615、680 等左右臂图档和 URDF。按实物铭牌与左右侧选择。021Pro 文件名不足以确定臂型。
2. [使用说明书](https://alidocs.dingtalk.com/i/p/WO4GjWeoDKJeQzDR/docs/Obva6QBXJwMaGGzEF7XMeBbkWn4qY5Pr)　M6S/Lite V3.2，资料号 1121200066。核对安装、末端法兰、工具负载与重心约束，不能将仿真控制参数直接套用。
3. [安装接线教程](https://alidocs.dingtalk.com/i/p/WO4GjWeoDKJeQzDR/docs/lyQod3RxJKOGPPD7CYAlQxrLJkb4Mw9r)　区分新旧支架。安装方向和底座尺寸影响外参。
4. [上位机与 SDK](https://alidocs.dingtalk.com/i/p/WO4GjWeoDKJeQzDR/docs/XPwkYGxZV3vZ11axUrnpg0a2WAgozOKL)　100341 及之前用旧 contrlSDK 和 100341 上位机。100343 用 contrlSDK100343 和匹配上位机。其他版本需另核实。页面出货版本不代表现场固件。
5. [常用操作设置](https://alidocs.dingtalk.com/i/p/WO4GjWeoDKJeQzDR/docs/93NwLYZXWyNnKKaEU07jGO5nVkyEqBQm)　设置索引包括负载辨识、IP、日志、急停、安装方向、IMU、报警及末端六维力。设备配置与本体资产分开保存。

[厂商 SDK 仓库](https://github.com/cynthia-you/TJ_FX_ROBOT_CONTRL_SDK)提供控制、运动学和 Python 等入口。以上核对范围为五页可读正文及文件索引，未逐件验证附件、接线视频、二进制库的 ARM64 兼容性和真机 API。实际臂型、控制器固件、末端手驱动与映射均待核实。

## 已落地与迁移顺序

- adapter.py 的 describe 读取 MJCF 的位置执行器并检查网格依赖。hand_targets 仅生成 grasp13 右手侧握和两指捏的原始弧度模板。它不包含腕姿、补偿、限幅、接触判定或硬件发送。在 portable 下运行 python check_adapter.py 与相邻的 MotionRuntime/grasp13/sim.py 比较。
- 原 hand13.py 在加载整机后构造右手专用台架。原 sim.py 的 target 包含手腕偏移、姿态对应的预设参数和毫米换算。后续一并迁入机器人包。物品清单、几何尺寸与测试随机种子归场景，不放进机器人包。
- 先在原始台架比较轨迹及接触结果，再接完整双臂运动学、左右臂互斥和碰撞检查。完整双臂模型有 56 个位置执行器，右手 20 维向量不可直接覆盖整机控制数组。厂商手臂 SDK 和末端手驱动应分别核实。
