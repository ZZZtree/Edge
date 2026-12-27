"""Run on Orin from harness_trials/v3a. Inference only; no access to evaluation labels in prompts."""

from dualloop.brain import Brain
from pathlib import Path
import sys, json, time, os, re

root = Path(sys.argv[1]).absolute()
i = int(sys.argv[2])


def read(n):
    return json.loads((root / n).read_text())


os.environ["DUAL_STD_LOG"] = str(root / f"brain{i}.log")
os.environ["DUAL_REQ_LOG"] = str(root / f"brain{i}.jsonl")
system = "你是运动网络训练实验设计员。依据开发集数据推断瓶颈并选择下一轮采样分布。按格式仅输出一个原因代号和四个数字。"
desc = """原始训练为直线和铰链门，半径140至360毫米、轴倾角0至24度。四步RGB试探后预测四步拉动。历史成功数据保留。每轮增加1400条合成轨迹。开发集每组18个布局，plain常规，size小尺寸半径110至135毫米，tilt倾角30至49度，stress遮挡抖动，tiny半径85至105毫米。tracking为跟踪超差，short为行程不足。其余为视觉或接合异常。目标提高总通过率且保持常规能力。曲率=1000/半径毫米。
选择主因：A曲率覆盖 B轴倾角 C视觉噪声 D过拟合 E其他。再选四个数字，每个1到5分别索引以下参数从左到右：
最大绝对曲率[5,8,11,13,16]；最大绝对轴倾角(度)[15,30,45,55,70]；最大视觉噪声标准差(毫米)[0.3,0.8,1.4,2,3]；集中在所选曲率上界附近(上界的70%至100%)的额外采样比例[0,20,40,60,80]%。其他样本均匀采样。"""
brain = Brain()
try:
    target = root / f"advice{i}.json"
    results = read(target.name) if target.exists() else {}
    if target.exists():
        target.rename(root / f"incomplete-{i}-{time.time_ns()}.json")
    for m in ["A3"] if i == 1 else ["A3", "A4"]:
        if m in results and re.fullmatch(r"[A-E][1-5]{4}", results[m]["raw"]):
            continue
        logs = []
        for j in range(i):
            logs.append(
                dict(
                    stats=read(f"dev{j}.json")[m if j else "A0"],
                    previous=read(f"advice{j}.json")[m]["raw"] if j else None,
                )
            )
        history = "每组18例，仅列失败数。"
        for r in logs:
            history += (
                (r["previous"] or "初始")
                + " "
                + str(
                    {
                        k: {j: n for j, n in v.items() if j != "ok"}
                        for k, v in r["stats"].items()
                        if v.get("ok", 0) < 18
                    }
                )
            )
        req = dict(
            system=system,
            text=desc
            + "本组迭代记录："
            + (history if i > 1 else json.dumps(logs, ensure_ascii=False)),
            grammar="root ::= [ABCDE] [1-5] [1-5] [1-5] [1-5]",
        )
        t = time.monotonic()
        attempts = []
        for attempt in range(3):
            if attempt:
                req["text"] = (
                    "选择失败归因A曲率B倾角C噪声D过拟合E其他，后接四位数字1到5表示曲率上限[5,8,11,13,16]、倾角[15,30,45,55,70]、噪声[0.3,0.8,1.4,2,3]、高曲率占比[0,20,40,60,80]。tiny半径85到105毫米，stress遮挡，tracking跟踪偏差。"
                    + history
                    + str(attempt)
                    + "次请求"
                )
            raw = brain(req)
            attempts.append(raw)
            if re.fullmatch(r"[A-E][1-5]{4}", raw):
                break
        else:
            raise RuntimeError("teacher unavailable")
        results[m] = dict(
            raw=raw, attempts=attempts, ms=(time.monotonic() - t) * 1000, prompt=req
        )
        print(m, raw)
    if i == 1:
        results["A4"] = results["A3"]
    with (root / f"advice{i}.json").open("x") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
finally:
    brain.close()
