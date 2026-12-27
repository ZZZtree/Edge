# 两条状态管理路径的仿真对照

本轮是实验入口。生产 Qt 和 Qwen 权重没有变化。Orin 上调用 Qwen3.5-9B Q4_K_M 及原有 Brain9 LoRA。模型接收文字和结构化观测，采用受限短码输出，未接收原始图像。

## 四组

A0 居中优先并在下一步使用新观测。A1 使用物体尺寸与后续目标计算避让方向，版本化记录前置条件。A2 由千问输出相对关系和第一步偏移，在线时还输出执行建议。A3 对照几何验证语义关系，冲突时使用确定性几何结果。坐标完整时 A3 的选择与 A1 相同。另有 language 组，用千问从文本读出方向，只提供无符号间距给第一步排序。绿色目的地仍取任务给定的真实目标。

## 证据范围

- branches.csv 为原 temporal_v1/test 12 个布局 × 三个条件的同分支回放，3 个条件初始观测失败计入分母。只比较首步选择，不包含实时执行判断。offsets 偏移单位毫米。
- online.csv 为四个新布局各两种方向的在线双步实验，同一场景共用相同物理分支。先放橙件，再放绿件，末尾复查橙件。A2 的反馈为执行建议。橙件已放稳由物理验收通过给出，手部空闲为动作正常释放后的假设，未使用真实持物传感器。
- events.csv 和 fact_results.csv 为合成语义探针，A 原计划，B 修正，C 重观测，D 挂起。structured 为直接提供标记的输入，不能与模型读文本的准确率等同。held 表示新措辞，调用并非独立物理实验。效果预测另存 effects.jsonl。
- faults.csv 为三个成功中转布局各六个分支。shift 在副本中移动绿色目标，lost 移动已放置物使其离开目标区，missing 和 late 注入缺失和过期观测，unrelated 更新无关对象。interlock 表示独立测试保护层禁止执行，不算模型处理正确。手动注入的事件已分类，未测试从原始像素自动识别所有异常。故障组先等待千问再检查版本，记录首次推理冷启动导致的过期。state_refresh 单独复测重新观测，未混入主组。
- 预演和验收使用 MuJoCo 接触与位姿。仅测试两步左手桌面任务，未验证自动生成任意 DAG、实际机器人或长期自恢复。模型耗时包括请求和短码生成，不包括仿真时间。资源读数为模型子进程的 Linux RSS，不能解释为额外显存。

## 复现

在 ~/Edge/DualRuntime 下执行，依赖原 temporal_v1/test 数据、现有动作模型与 Brain9。以下命令重写同名实验记录。

```bash
source <(tail -n+2 robot_bus/env.sh)
export CROWD_HEAD=forward45 PYTHONPATH="$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for module in state_brain state_semantic state_fact state_live state_fault state_refresh; do
  python3 -Bu -m dualloop.$module || break
done
python3 -B -m dualloop.state_summary final
```

结果位于 dualloop/dual_data/state_ab1。实际执行的建议架构是低频语义提取、结构化观测验证、版本失效后按需重新观测。
## 实测摘要

顺序为 A0、A1、A2、A3。物理分支回放分别完成 23、22、21、22 个条件（各 36），在线验证分别完成 6、6、5、6 个条件（各 8）。两组分开统计。未证明混合路径能提高常规成功率。

18 个注入分支中，三次移动绿色物体约 67 mm，旧抓点 0/3，重算 2/3。三次橙件离开目标区，千问都建议重算，状态管理器挂起。首次反馈推理耗时 5.29 s，超过 2 s 有效期，单独取新帧复测通过。

同一组 42 个文本探针从直接决策 30/42 提升到事实分类 38/42，新增 12 个措辞测试通过 12/12。空间关系事实提取在新增措辞上只通过 6/8。暂不将模型单独作为执行许可来源。
