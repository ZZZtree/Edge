# EdgeHarness 力控实验台 1.5

Ubuntu 桌面启动器为 **EdgeHarness 力控实验台 1.5**，启动后默认进入“力控旋盖”。旧版 1.4 入口仍可使用。设备工程目录为 `~/EdgeHarness-NDcwgT/v1.5-lab`。

## 试用

1. 等待 Qwen 就绪。在仿真画面下方选择夹持力目标，默认为 10 N，可选 5 至 16 N。输入“拧开瓶盖，把盖子放到右托盘”，点“发送并执行”。录音后请先核对识别文字。
2. 点击“模型输出”查看原始 JSON。此次实测 Qwen 选择 unscrew(lid) 与 place(right)，控制器在开盖前自动添加夹持步骤。画面左上方显示设定值、五指接触力曲线和实际瓶盖转角。下方显示接触手指数、螺纹状态和瓶盖升高。
3. 重置后选 7 N，依次发送“夹住瓶盖，先不要拧开”“旋开瓶盖”“把盖子放到左托盘”。每条执行后仿真暂停，保留末态供下一条指令使用。若中途失败，重置后再试。
4. 切到“自由操作”，可试“拿起红色块，逆时针旋转90度，再放到左托盘”或“抓起蓝色罐子，握紧一点”。顺时针和逆时针每步各 90°，握紧和减力分别设为 13 N 和 6 N。原有的堆叠、相对放置、桌面清理、双手协作仍保留。力控旋盖使用独立夹具，普通桌面物品没有可拆瓶盖。

## 控制方式与边界

- brain.py 用本地 Qwen 3.5 9B Q4_K_M 规划结构化动作。control.py 校验当前状态、展开前置步骤。语音由 Vosk 识别。当前输入来自仿真状态，模型只生成高层动作。
- force.py 以 2 ms 仿真步长读取 MuJoCo 各触点法向力。目标量是五指法向力标量之和，经低通滤波后调节关节闭合量。连续 55 步保持对指接触且力误差小于 0.65 N，才进入稳定夹持状态。五指共用一个闭合控制量，并非每指独立力控。
- lid.py 中瓶身固定，瓶盖为独立自由刚体。等效螺纹用弹簧、阻尼和阻力矩模拟。旋转约 120° 并达到约 6 mm 升程时解除引导。手指通过接触带动盖子，抬起后检查是否离开瓶口并保持接触。手腕与瓶盖角差过大、丢失对指接触或测得过大法向力时停止当前任务。
- 这是简化的 MuJoCo 单手仿真。没有真实螺纹几何、自动重新抓握、反向拧紧、多圈旋盖、真实机械臂或训练得到的 VLA 策略。界面数值不可直接用于真机。

## 本次 Orin 测试

在目标 10 N、右托盘的物理测试中，旋转阶段的平均滤波力为 9.953 N，平均绝对误差 0.095 N。首次记录到脱扣时角度 120.43°，升程 6.14 mm。抬起后瓶盖中心较初始位置升高 66.52 mm。整个任务期间的瞬时接触力峰值为 11.69 N，设定值并非硬上限。

check_force.py 的 33 个确定性检查全部通过。包含五档夹持力与左右托盘的 10 种组合、五种物品与四项操作的 20 种组合、未取盖提前放置、阻力过大和无接触空转三个反例。通过这些检查不能推算随机场景成功率。

录屏捕获了 Orin 上的 Qt 窗口，按实测帧时间编码。此次模型规划用时 1.93 秒，机械执行用时 10.09 秒。录像包含发送前和完成后的短暂停留。此次未对新任务做 Harness 性能对照。

## 日志和复现

在工程目录执行 `bash start.sh`。力控数据保存在 `runs/force/`，每 10 ms 仿真时间记录一行。分步执行会从最近一次场景重置开始累计记录。filtered_N 为滤波夹持力，f0_N 至 f3_N 和 thumb_N 为四指与拇指接触力，cap_deg 为瓶盖角度，delta_z_mm 为相对初始高度，thread_Nm 为等效阻力矩，released 表示已脱扣。

源码包附带 evidence 目录，包括 force.log、ui-final.log、capture.log、plans.log、界面截图和 CSV。复现录像的原始数据文件名见 capture.log。模型文件和运行环境未打包。原设备已配置完毕。

在既有 EdgeHarness 项目旁重建目录时，需要 Ubuntu、Python 3、PyQt5、MuJoCo 3.3.7、NumPy、EGL、CUDA、TensorRT、Vosk、llama.cpp 及模型。依赖原工程的 v1.1 与 v1.4-lab，请保留相关版本。仅当依赖链接尚未建立时，在新目录执行以下命令。

```bash
for f in deps vosk vision.plan frame.bin vosk-model-small-cn-0.22; do
  ln -s "../v1.4-lab/$f" "$f"
done
bash load/build.sh
bash install.sh
bash start.sh
```

运行测试需要设置环境变量，界面测试还需要已登录的 Ubuntu 图形会话。check_ui.py 会打开独立测试窗口。capture.py 只录制自身窗口，需要一个尚不存在的 demo-frames 目录名。

```bash
export PYTHONPATH="$PWD/deps"
export MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/vosk:/usr/local/cuda/lib64:$HOME/llama.cpp/build/bin:$LD_LIBRARY_PATH"
python3 check_force.py
python3 model_check.py
python3 check_ui.py
```
