"""Run one command at a time, no expected action passed to the controller."""

from brain_execute import *
from brain_intent import compile_intent


def main():
    m = Memory(OUT / "experience.db")
    m.activate(2)
    examples = [
        "抓起红色物体向上10厘米，向右移动10厘米后保持",
        "请观察这个红色物体",
        "抓起来向上移动10厘米并保持",
        "向左移动20厘米",
        "停止动作",
    ]
    with (OUT / "demo.jsonl").open("w") as f:

        def prompts():
            yield dict(text="只观察", intent=True)
            for text in examples:
                b.reset(dict(pose=pose(1, 35)))
                obs = b.observe(b.d)
                yield dict(
                    intent=True,
                    text=(
                        "右臂可见红色物体尺寸" + str(obs["size_mm"]) + "毫米。" + text
                        if obs
                        else "目标不可见。" + text
                    ),
                )

        def callback(i, req, result):
            if i == 0:
                return
            obs = b.observe(b.d)
            code = compile_intent(result, obs, m)
            rec = dict(text=examples[i - 1], intent=result, program=code)
            if len(code) > 1:
                rec["execution"] = execute(
                    m, b, None, code, goal="X" if result == "搬" else ""
                )
            elif code == "S":
                m.change("stop")
            elif code == "I":
                rec["obs"] = obs
            print(json.dumps(rec, ensure_ascii=False), file=f, flush=True)

        b = RGBBench(1)
        b.seed = 3501
        try:
            run(prompts(), "demo_calls", callback)
        finally:
            b.close()
            m.db.close()


if __name__ == "__main__":
    main()
