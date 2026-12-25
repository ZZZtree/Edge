from brain_stack import *
from brain_language import items


def compile_intent(result, obs, memory):
    if result not in ("提", "搬"):
        return {"观": "I", "停": "S"}.get(result, "N")
    if not obs:
        return "N"
    k = memory.recall(obs) or "A"
    return "PD" + k + "L" + ("X" if result == "搬" else "") + "H"


if __name__ == "__main__":
    extra = {
        "X": [
            "把红件举高十厘米再往右挪同样距离拿好",
            "抓起上移10cm后向右10cm保持",
            "右手拿起目标向上向右各100毫米，保持不动",
        ],
        "": [
            "抓起后不要水平移动",
            "竖直向上拿高100毫米并保持",
            "抓起来上移10厘米，取消右移",
        ],
        "S": ["停止工作", "先停一下", "撤回操作"],
        "I": ["请观察红色目标", "看看红色物品", "别拿，只看"],
        "N": ["只向左移十厘米", "搬到另一个房间", "把杯子倒扣过来"],
    }
    run(
        [dict(text="只观察", goal="I", intent=True)]
        + [
            dict(text="右臂可见红色物品尺寸25×25×100毫米。" + cmd, goal=g, intent=True)
            for dataset in (items, extra)
            for g, phrases in dataset.items()
            for cmd in phrases
        ],
        "intent",
    )
