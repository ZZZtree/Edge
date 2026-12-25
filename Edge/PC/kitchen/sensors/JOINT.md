# 多传感器与多模型并发测试

从设备上的 ~/EdgeHarness-NDcwgT/v2.2-pool 运行。沿用 perf 中的接触优化、命令行帧缓冲优化、动作头、MuJoCo、Qwen、Vosk 和 YOLOX 环境。仅使用普通权限，未改系统频率、电源模式或实时调度策略。原始厨房入口不受影响。

## 复测

设备已编译，可直接运行 `bash sensors/replay.sh`。每次创建独立目录。若要重编译测试程序，在工程根目录执行以下命令。

```bash
g++ -std=c++17 -pthread -O3 sensors/joint.cpp -o sensors/joint
g++ -std=c++17 -pthread -O3 sensors/aligned.cpp -o sensors/aligned
g++ -std=c++17 -pthread -O2 sensors/test_history.cpp -o sensors/history_test
./sensors/history_test
bash sensors/replay.sh
```

jrun.py、jstream.py 和 jmonitor.py 是从 perf 的对应文件生成的独立副本。只需在同步上游代码时运行 `python3 sensors/setup.py` 重新生成，生成后应复核差异。仓库路径、Linux 线程亲和性和 12 核拓扑针对本台 Orin。

## 组别

- solo 运行三模型与控制，不加额外传感器。
- copy 与 share 都把 44 个同步样本合并为一包。copy 对三位读者分别复制图像，share 直接写共享槽。
- pin 对 share 加 CPU 亲和性，0–3 号核用于六维数据，4–7 号核用于相机，仿真和模型后台线程初始允许 4–10 号核，主控制线程在动作开始时绑定 11 号核。这些范围部分重叠，不排除系统其他进程。
- cache 在 pin 上复用预热后的 416 token 公共前缀，未复用指令尾部。
- aligned 在 share 上增加 256 毫秒历史窗口；paced 在 aligned 上使用 pin 的亲和性。两者均用原 G 动态前缀。aligned.cpp 保存完整六维数据包，按合成时间戳取对应包并验证序号。目标包未到时，第一位图像读者最多等到计划帧时间加 900 微秒，其他读者独立运行。该值是条件等待的截止时间，线程实际恢复时间可能更晚。未对齐仅计数，不用未来值替代。
- history.hpp 另提供不规则采样接口，按源维护递增时间戳。previous 在水位到达后取不晚于目标时刻的最近数据，校验最大允许年龄。乱序、时间过旧、超时、结束均可检测。单元测试覆盖回绕、超时、边界、等待和关闭。联合跑分用周期性索引实现，不包含这套通用接口的性能。

## 数据口径

每段用 steady_clock 与 Python monotonic 共享预定的开始时间。三路消费者只做载荷校验，联合仿真共享计算资源，不将合成数据送入决策或控制算法。摄像头同步统计使用同一单调时钟上的计划采样时间，不验证硬件时钟漂移。每段 .load 依次为系统、同步、六维和四路图像记录。RSS 在部分组改为采集 /proc 的常驻页，早期组留空。profile.csv 给出各段聚合值，REPORT.md 为两段合并结果。命令行可在本地有 NumPy 的 Python 环境重算。

```bash
python profile_joint.py mixed-EcUR435e
python report_joint.py mixed-EcUR435e
```
