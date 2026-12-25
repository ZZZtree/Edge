import json, random, itertools
from pathlib import Path

d = Path(__file__).resolve().parent


def read(n):
    return list(
        map(json.loads, (d.parent / f"results/brain3/{n}.jsonl").open(encoding="utf8"))
    )


def save(n, a):
    (d / (n + ".jsonl")).write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in a), encoding="utf8"
    )


labels = "停观提搬拒"
mapping = {"S": "停", "I": "观", "": "提", "X": "搬", "N": "拒"}
prefix = "右臂可见红色物品尺寸25×25×100毫米。"
teacher = {x["text"]: x["raw"] for x in read("intent")}


def original(n):
    return [
        dict(text=x["text"], label=mapping[x["goal"]], teacher=teacher[x["text"]])
        for x in read(n)
    ]


test = original("language")
more = [x for x in original("intent") if x["text"] not in {r["text"] for r in test}]
system = read("intent_native")[0]["system"]
strict = "分类当前指令。只输出一个字。以最后有效要求为准。停：暂停、终止、取消任务。观：只查看。提：抓起并抬高10厘米，原地保持。搬：抓起抬高10厘米后右移10厘米保持。拒：左移、旋转、释放、目标不可见、其他距离和未支持的任务。十厘米=一分米=100毫米。"
rng = random.Random(414)
phrases = [
    "紧急暂停|现在刹住|撤回这次操作|别做了|停止手里的任务|终止当前流程|暂停运行|马上中断|刚说的不用做了|取消前一条",
    "确认一下东西在哪|只要看看就好|检查目标|扫描台面|仅查看位置|只用眼睛看|观察即可不要抓|帮我找一找|查看一下|识别它",
    "抓住抬高十厘米保持原位|夹起来上移10cm|捏住升高100毫米|上提一分米不做平移|握紧提起10厘米|抓住朝上升十厘米不要横移|不用搬到右边只上升10厘米|先说右移现在取消平移只提起10厘米|向上拿起一分米保持|夹取后升高十厘米停住",
    "提起十厘米后向右移动十厘米|夹取上升100毫米再右挪100毫米|往上提10cm再往右10cm|抓住向上和向右各移动一分米|抬升10厘米然后向右搬10厘米|向上十厘米接着向右十厘米|夹起上提100毫米再右移一分米|抓取后上移和右移各十厘米|抬起10cm再右移10cm|拿起来向上向右各100毫米",
    "向左挪10厘米|向下压三厘米|提起20厘米|抬高10厘米后右移30厘米|右转一下|把东西放回桌面|叠两个积木|倒杯水|提起来再松开|把它推走",
]
train = []
for y, ps in zip(labels, phrases):
    for pre, txt in itertools.product(
        ["", prefix, "右手前方检测到目标。", "看见一个红罐子。"], ps.split("|")
    ):
        train.append(dict(text=pre + txt, label=y))
rng.shuffle(train)


# Separate correction pool, never use the historical evaluation labels for updates.
def rows(group):
    return [
        dict(text=prefix + t, label=y)
        for y, ps in zip(labels, group)
        for t in ps.split("|")
    ]


correction = rows(
    [
        "抓取指令作废|马上停机|不要继续之前的操作",
        "只检测不执行|瞧瞧物品|看清楚就行",
        "垂直向上十厘米后别动|拿高一分米别往右|去掉右移这步只上提100毫米",
        "先上移十公分再右移十公分|握住提一分米右挪十厘米|抓起来上升0.1米接着右移0.1米",
        "举高半米|往左搬一分米|升高10厘米右移5厘米",
    ]
)
stress = rows(
    [
        "撤销所有操作|给我停|别继续抓了|先把运动停住",
        "看看红色物体有多宽|只检测位置不碰它|别抓只观察|报告目标方位",
        "夹住后竖直抬高十公分|取消向右平移仍然提起一分米|别横着移动只拿高100毫米|握住往上10cm停下",
        "先提一分米然后向右十公分|夹住上升0.1米向右100毫米|拿高十厘米再往右走一分米|右移10厘米之前先上提10厘米",
        "上提三十厘米|提起一分米再左移一分米|抬高100毫米后往右移动50毫米|抓起来旋转再放回",
    ]
)
if __name__ == "__main__":
    allrows = train + correction + test + more + stress
    assert len({x["text"] for x in allrows}) == len(allrows)
    for name in ["train", "correction", "test", "more", "stress"]:
        save(name, globals()[name])
    print(
        "9B historical",
        [(len(a), sum(x["teacher"] == x["label"] for x in a)) for a in (test, more)],
    )
