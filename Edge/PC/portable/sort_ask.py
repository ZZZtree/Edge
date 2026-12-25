import os, sys, json
from pathlib import Path

d = Path(__file__).resolve().parent
sys.path[:0] = [str(Path.cwd() / "rc365/brain9_v1"), str(d.parents[1])]
import loop

os.environ["REQUEST_LOG"] = str(d / "sort_last.jsonl")
from edgeharness import backend as e


def ask(req):
    names = req["names"]
    prompt = "你是桌面整理机器人。按物品列表顺序逐个输出目标代码，每个物品恰好一个汉字。盘=放蓝色托盘上，盒=放入红色收纳盒，立=立放在托盘上，留=不处理，拒=指令不支持。未提到的物品用留。饮料指饮料罐。只输出汉字代码。"
    text = "物品列表：" + "、".join(names) + "。用户：" + req["cmd"]
    raw = e.ask(
        16, 1, prompt, text, "root ::= " + " ".join(["[盘盒立留拒]"] * len(names)), None
    )
    print("ANSWER=" + json.dumps(raw), flush=True)


try:
    for req in json.load(sys.stdin):
        ask(req)
finally:
    e.f.close()
    e.s.close()
    e.x.close()
