"""Generate a sibling Qt entry point, leaving the original application intact."""

from pathlib import Path

root = Path(__file__).resolve().parent


def patch(s, a, b):
    if s.count(a) != 1:
        raise ValueError(a)
    return s.replace(a, b)


src = (root / "angle_arm.py").read_text("utf-8-sig")
src = patch(
    src,
    "if len(path) == 1:\n                    q = next(",
    """if len(path)==1 and getattr(self,'elbow_search',False):
                    from pose_paths import paths
                    from pose_ik import Branches
                    q,self.branch_status=paths(self,point,Rot.from_quat(rot[[1,2,3,0]]).as_matrix(),self.start,Branches(a))
                elif len(path) == 1:
                    q = next(""",
)
src = patch(
    src,
    'q = a.solve("r", (point, rot), q)',
    """prior=q
                    q = a.solve("r", (point, rot), q)
                    if q is None and getattr(self,'elbow_search',False):
                        from pose_paths import paths
                        from pose_ik import Branches
                        alt,self.branch_status=paths(self,point,Rot.from_quat(rot[[1,2,3,0]]).as_matrix(),prior,Branches(a))
                        if alt is not None and max(abs(alt[27:34]-prior[27:34]))<.2:q=alt""",
)
(root / "pose_arm.py").write_text(src, encoding="utf8")
s = (root / "BrainDesk.py").read_text("utf-8-sig")
s = patch(
    s,
    "class Desk(AngleArm):",
    "from pose_arm import AngleArm as PoseArm\nclass Desk(PoseArm):",
)
s = patch(
    s,
    "STAGES = dict(",
    'STAGES = dict(rotate="旋转", lower="下降", release="松手", retreat="撤手", settle="立稳检查",',
)
s = patch(s, 'return "当前位姿不可达"', 'return "未找到通过检查的路径 " + s')
s = patch(
    s,
    "        raw = infer(cmd,",
    """        stand = bool(re.search("立起来|立放|竖起来|竖直放",cmd))
        if stand:
            if re.search("别|禁止|不|停止|取消|移|右|左|观察|查看",cmd):
                raise ValueError("实验立放仅支持单物体原地立放")
            log("立放规则分解 · 先请求抓取抬升，再由仿真预演旋转和释放")
            cmd="把"+ITEMS[idx][1]+"抬高10厘米并保持"
        raw = infer(cmd,""",
)
s = patch(
    s,
    "        b.carry_requested = carry",
    """        if stand and carry:raise ValueError("立放不能附加搬运")
        b.carry_requested = carry""",
)
s = patch(
    s,
    "        for j, v in enumerate([[0] * 6] + extra):",
    """        y=o["yaw"]
        base=np.clip(y if abs(y)>=7 else 0,-8,19)
        variants=[([0]*6,False)]
        if stand:
            variants.extend(([0,0,0,0,0,dz],False) for dz in [-2,-1,1])
        variants.extend((v,False) for v in extra)
        if abs(y)>7:
            variants.extend(([0,0,0,target-base,0,0],True) for target in (y,y-180*np.sign(y)))
        def preview_options():
            yield from variants
            if not stand:
                from slant import candidates
                log("原候选未通过，搜索斜向接近姿态")
                for proposal in candidates(b,o,hand,carry):
                    yield proposal,True
        for j,(v,b.elbow_search) in enumerate(preview_options()):
            if j>=len(variants):
                log(f"斜向接近 · 侧移 {v[0]} mm · 俯仰 {(20 if hand=='B' else 25)+v[2]}° · 翻滚 {v[1]}°")
            if b.elbow_search:log(f"整臂构型搜索 · 目标偏航 {base+v[3]:+.1f}°")""",
)
s = patch(
    s,
    '            if result["accept"]:',
    """            if result["accept"] and result["audit_ok"]:
                if stand:
                    from upright import trial
                    saved=b.d
                    b.d=copy.copy(saved)
                    try:
                        frames=[]
                        lifted=attempt(b,o,v,True,hand=hand,carry=False,servo=Record)
                        if not (lifted["accept"] and lifted["audit_ok"]):continue
                        def capture(stage,d):
                            if cancel.is_set():raise InterruptedError()
                            frames.append((stage,d.qpos.copy()))
                        n=len(frames)
                        for spin,dx in [(8,.015),(0,0),(-10,0),(14,.015),(0,.015),(24,.015),(-10,.015),(35,.015),(8,.02),(12,.025)]:
                            if cancel.is_set():raise InterruptedError()
                            del frames[n:]
                            why=trial(b,-1,spin,dx,capture)
                            log(f"立放预演 {spin}° / {dx*1000:.0f} mm · {why}")
                            if why=="upright":
                                return frames,"仿真立放成功 · 已松手并静置 1.2 秒",True
                            if len(frames)>=len(best):best=list(frames)
                    finally:
                        b.d=saved
                    continue""",
)
s = patch(
    s,
    "            if len(frames) >= len(best):",
    """            if result["accept"] and not result["audit_ok"]:
                result["reason"]="物理审计未通过"
                log("接触或落点审计未通过，继续预演")
            if len(frames) >= len(best):""",
)
s = patch(
    s,
    '("仅观察", "观察{}"),',
    '("仅观察", "观察{}"),\n            ("实验立放", "把{}立起来"),',
)
s = patch(s, "RSI 经验检索   ·   最多三次预演", "RSI 经验检索   ·   整臂搜索始终开启")
s = patch(s, "多物体抓取实验台", "多物体抓取实验台 · 整臂斜抓版")
(root / "PoseDesk.py").write_text(s, encoding="utf8")


s = patch(
    s,
    "    def swapCenter(self):",
    """    def preset(self,stand):
        self.idx=0
        layout=([[15,10,30],[-145,-105,24],[145,-100,18],[-145,105,68]]
                if stand else [[15,10,-70],[-111,-58,24],[125,-64,18],[-104,85,68]])
        self.layoutNew(layout)
        self.cmd.setText("把红色圆柱立起来" if stand else "把红色圆柱抬高10厘米，再向右移动10厘米并保持")

    def swapCenter(self):""",
)
s = patch(
    s,
    "        col.addLayout(line(self.rnd, self.center, self.reset))",
    """        col.addLayout(line(self.rnd, self.center, self.reset))
        self.demoLift=btn("−70° 搬运示例",lambda: self.preset(False))
        self.demoStand=btn("30° 立放示例",lambda: self.preset(True))
        col.addLayout(line(self.demoLift,self.demoStand))""",
)
s = patch(
    s, "            self.rnd,", "            self.rnd,self.demoLift,self.demoStand,"
)
s = patch(s, "RSI 经验检索   ·   整臂搜索始终开启", "RSI 经验检索 · 失败后搜索整臂构型")
s = patch(
    s,
    "支持观察、抬升 100 mm、抬升后向右移动 100 mm 并保持。目标按颜色或名称匹配，未指名时使用选中物体。",
    "支持观察、抬升和右移 100 mm。立放为仿真实验，使用物体真实位姿。",
)
(root / "PoseDesk.py").write_text(s, encoding="utf8")

