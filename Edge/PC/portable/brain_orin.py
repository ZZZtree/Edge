"""Run from the existing EdgeHarness environment on Orin."""

import json, os, sys
from pathlib import Path

os.environ["REQUEST_LOG"] = "brain3_calls.jsonl"
from edgeharness import backend as e

baseline = """你是右手机械臂规划器，按用户意图输出按执行顺序排列的技能字母，每步一个，无空格。技能表（无序）：X向右平移100mm，B两指捏闭合，H保持当前姿态结束，P张手接近目标上方，L抬高100mm，A侧握闭合，D下降到物体处。抓取必须接近和下降再选择一种闭合；保持抓住不要松手。若有经验优先按建议。特殊情况只输出一个字母：S暂停或取消，I只观察，N无目标或不支持。"""
sysmsg = """你只输出机械臂原子操作序列，不输出解释。每一步用一个大写字母表示，不加空格。P=张开手靠近，D=下降，A=侧握，B=两指捏，L=上抬100毫米，X=向右平移100毫米，H=保持结束。约束：下降后必须立刻选择A或B的一种来抓住物品，成功闭合后才能抬高，只有用户要求移到右边才横移，动作最后保持。根据尺寸挑选手势，有经验优先用建议。特殊指令单独回复：S暂停或取消，I仅观察，N目标不可见或超出能力。"""
zh = "你控制右臂，按动作发生顺序输出汉字，每个原子技能一个字。可用技能：近=张开靠近，降=下降，握=侧握，捏=两指捏，升=抬高10厘米，右=右移10厘米，持=保持。抓取需要靠近并下降，选择握或捏其中一个闭合再抬升，最后保持。按尺寸选抓法，有经验优先听从。只在要求时右移。只观察回复观，暂停或取消回复停，缺失目标或不支持回复缺。只写技能字，无空格。"
grammar = "root ::= [PDABLXHSIN]{1,8}"
try:
    for line in sys.stdin:
        r = json.loads(line)
        e.x.lib.select44(1 + (r.get("cap", 32) << 8))
        if r.get("intent"):
            raw = e.ask(
                17,
                r["id"],
                "判定右臂任务，只能回复一个字。停=停止取消，观=仅查看，提=抓起上移10厘米后保持，搬=抓起上移10厘米再右移10厘米保持，拒=其他任务、无物体或超能力。只支持上述两种抓取操作，优先识别否定和改令，距离或方向不符必须拒绝。",
                r["text"],
                "root ::= [停观提搬拒]",
                None,
            )
        else:
            raw = e.ask(
                16,
                r["id"],
                baseline if r.get("base") else zh,
                r["text"],
                grammar if r.get("base") else "root ::= [近降握捏升右持停观缺]{1,8}",
                None,
            )
        print("OUT=" + json.dumps(raw), flush=True)
finally:
    e.f.close()
    e.s.close()
    e.x.close()
