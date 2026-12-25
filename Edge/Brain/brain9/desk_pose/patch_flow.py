from pathlib import Path

p = Path(__file__).resolve().parent
s = (p / "PoseDesk.py").read_text(encoding="utf-8-sig")
start = s.index("        extra = [z[3]")
end = s.index("    finally:\n        b.close()", start)
s = (
    s[:start]
    + """        from slant import candidates
        from place_check import trial
        y=o["yaw"]
        base=np.clip(y if abs(y)>=7 else 0,-8,19)
        far=np.linalg.norm((np.array(o["xyz"])-T)[:2])>.12
        prefer=far or abs(y)>40
        def options():
            def slants():
                group=list(candidates(b,o,hand,carry))
                if stand and hand=="A":
                    group.sort(key=lambda v:abs(v[2]-15)+abs(abs(v[1])-45))
                for v in group:yield v,True,"斜抓"
            if prefer:yield from slants()
            if stand:yield [0,0,0,0,0,-2],False,"高度修正"
            yield [0]*6,False,"基础"
            if not prefer:yield from slants()
            if stand:
                for dz in [-1,1]:yield [0,0,0,0,0,dz],False,"高度修正"
            if rsi:
                for _,_,_,v in suggest(o,read("pool")):yield v,False,"经验"
            if abs(y)>7:
                for target in (y,y-180*np.sign(y)):
                    yield [0,0,0,target-base,0,0],True,"整臂"
        def placements():
            # Explore both signs of the undirected long axis; keep original red-cylinder path.
            yield (1,-45,0,0) if far else (-1,0,0,.015)
            for plan in [(-1,8,.015,.015),(-1,0,0,0),(1,-20,0,.015),(-1,-10,0,0),
                         (1,0,0,0),(-1,14,.015,.015),(-1,0,.015,.015),(1,-45,0,.015),
                         (-1,24,.015,.015),(-1,-10,.015,.015),(-1,35,.015,.015),
                         (-1,8,.02,.015),(-1,12,.025,.015)]:
                yield plan
        last="无可用姿态"
        post=""
        count=0
        for j,(v,b.elbow_search,kind) in enumerate(options(),1):
            if cancel.is_set():raise InterruptedError()
            frames=[]
            log(f"抓取候选 {j} · {kind} · 偏航 {base+v[3]:+.1f}° 俯仰 {(20 if hand=='B' else 25)+v[2]}° 翻滚 {v[1]}°")
            saved=b.d
            try:
                # Servo owns a simulation copy. Keep the accepted end state for placement.
                result=attempt(b,o,v,True,hand=hand,carry=carry,servo=Record)
                if not result["accept"] or not result["audit_ok"]:
                    last=reason(result["reason"]) if not result["accept"] else "物理审计未通过"
                    log("抓取未通过 · "+last)
                    if result["reason"]=="target_changed":break
                    continue
                if not stand:
                    frames.append(("hold",b.d.qpos.copy()))
                    return frames,"搬运成功" if carry else "抬升成功",True
                log("抬升通过 · 继续验证旋转、下降、释放与立稳")
                n=len(frames)
                def capture(stage,d):
                    if cancel.is_set():raise InterruptedError()
                    frames.append((stage,d.qpos.copy()))
                for sign,spin,dx,dy in placements():
                    if cancel.is_set():raise InterruptedError()
                    del frames[n:]
                    count+=1
                    status=trial(b,sign,spin,dx,capture,dy)
                    if status=="upright":
                        log(f"立放候选 {count} 通过 · 方向 {sign:+d} · 转角补偿 {spin}°")
                        return frames,"立放成功 · 已松手并静置 1.2 秒",True
                    stage=status.split('_')[0]
                    detail={"rotate":"旋转","lower":"下降","release":"释放","retreat":"撤手","settle":"静置"}.get(stage,"立稳")
                    if "_ik" in status or "_path" in status:detail+="路径不可行"
                    elif "_lost" in status:detail+="时失握"
                    elif "collision" in status:detail+="碰撞"
                    elif status.startswith("tilted"):detail="姿态或落点超差"
                    else:detail+="未通过"
                    post=detail
                    log(f"立放候选 {count} · {detail} ({status})")
            finally:
                b.d=saved
        if stand:
            why="抬升通过，立放未完成 · "+post if post else "抬升未通过，未进入旋转 · "+last
            return [],why,False
        return [],"预演失败 · "+last,False
"""
    + s[end:]
)
s = s.replace(
    "立起来|立放|竖起来|竖直放", "立起来|立放|实验立方|竖起来|竖直放"
).replace('+ "  →  保持"', '+ ("  →  旋转、放下、松手、验稳" if stand else "  →  保持")')
s = s.replace("整臂斜抓版", "整臂斜抓版 v2").replace(
    "            self.status.setText(self.final)\n            self.busy(False)",
    "            self.status.setText(self.final)\n            self.logs.append(self.final)\n            self.busy(False)",
)
(p / "FlowDesk.py").write_text(s, encoding="utf8")

s = s.replace(
    "        self.examples = []",
    '        self.examples = [btn("蓝盒示例", self.blue_demo)]',
)
s = s.replace(
    "    def preset(self,",
    """    def blue_demo(self):
        self.idx=1
        self.layoutNew([[-141,-75,52],[131,89,28],[-18,-16,-32],[111,-38,-22]])
        self.cmd.setText("把蓝色方盒立起来")

    def preset(self,""",
)
s = s.replace(
    "    window.show()",
    '    if "--blue" in sys.argv:window.blue_demo()\n    window.show()',
)
(p / "FlowDesk.py").write_text(s, encoding="utf8")
