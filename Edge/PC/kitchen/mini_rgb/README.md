# Orin 最小视觉闭环
从 ~/EdgeHarness-NDcwgT/v2.2-pool 运行。依赖原工程 v23、perf、sensors、MuJoCo、llama.cpp 及本地模型。此实验单独运行千问，不同时运行多模型基准。

~~~bash
mkdir -p /dev/shm/ehmini
curl -fL https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/main/mmproj-F16.gguf -o /dev/shm/ehmini/mm.gguf
bash mini/start.sh
# 第二终端
bash v23/env.sh mini/ground.py run_new
~~~

first 至 seventh 依次使用 closed_loop.py、refined.py、visual.py、confirmed.py、fused.py、minimal.py、ground.py。每轮调试复用同一场景，不能视作独立泛化测试。系统提示见各轮 prefix.txt。每次 JSON 保存输入、受约束输出格式、图片文件名、原始回答、计时。physics 文件由独立仿真验收产生，不发送给模型。

scene.py 按 v23 的 Place 模板切分技能，面向本题红色物体和绿色支撑物，位置由仿真提供给底层执行器。模型可选其他颜色，但错误会触发联锁。预期动作序列仅用于拦截，未写入用户指令。历史成功记录只在执行通过验收后推进。反事实查询不执行。故障注入时第一条 lift 指令不送执行器并重拍，已完成技能列表保持不变，因此重试正确也不能单独证明看懂故障。第七轮从 RGB 像素提取红绿颜色中位坐标，不使用深度信息。图像判决是阶段级，等待期间暂停物理推进。
第八轮 eighth 使用 tactile.py，额外提供当前左右手与红块接触的信号。首轮的失败抬升与搬运失败使用替换图片的反事实测试。所有调试轮次均保留，测试集仅包含一个任务。
第九轮 ninth 使用 relations.py。在第八轮基础上，用像素中位数差值派生水平对齐、明显抬高、同台面高度三个布尔量。阈值只适用于本场景的固定相机与方块尺度。这是人工特征辅助判决。
