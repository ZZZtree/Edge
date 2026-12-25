"""BrainDesk: interactive MuJoCo tabletop trials. No robot I/O."""

from pathlib import Path
import os, sys, math, random, re, json, time, threading, copy, hashlib, base64

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W
import mujoco as mj, numpy as np
from whole_v2 import T, scene, txt
from angle_rsi import AngleArm, sizes, attempt, suggest, read, configure
from range_run import Servo
from brain_stack import match, decode
from kitchen_video import decor
import xml.etree.ElementTree as ET

# ID, name, diameter (or box width), length, color, unambiguous synonyms.
ITEMS = [
    (102, "红色圆柱", 34, 99, "#e93e31", "红|中圆柱"),
    (5, "蓝色方盒", 32, 96, "#3485f5", "蓝|盒|长方体|方块"),
    (101, "黄色细杆", 19, 82, "#ffb523", "黄|杆|细圆柱"),
    (103, "绿色粗罐", 49, 121, "#21bd86", "绿|罐|粗圆柱"),
]
for i, _, w, l, *_ in ITEMS:
    sizes[i] = (w, l)
DEFAULT = [[15, 10, -18], [-111, -58, 24], [125, -64, 18], [-104, 85, 68]]


def rgba(color):
    return list(G.QColor(color).getRgbF())


def targets(s):
    inds = {i for i, item in enumerate(ITEMS) if re.search(item[-1], s)}
    if not inds and "圆柱" in s:
        inds = {0}
    return inds


def valid(layout):
    for i, (x, y, a) in enumerate(layout):
        for j, (u, v, b) in enumerate(layout[:i]):
            if (
                math.hypot(x - u, y - v)
                < sum(math.hypot(*ITEMS[t][2:4]) / 2 for t in [i, j]) + 4
            ):
                return False
    return True


def shuffle():
    for _ in range(60):
        result = []
        for j in range(4):
            for t in range(100):
                p = [
                    random.randint(-145, 145),
                    random.randint(-105, 105),
                    random.randint(-70, 70),
                ]
                if valid(result + [p]):
                    result.append(p)
                    break
            else:
                break
        if len(result) == 4:
            return result
    return copy.deepcopy(DEFAULT)


from pose_arm import AngleArm as PoseArm


class Desk(PoseArm):
    def __init__(self, layout, idx):
        self.index = idx
        i = ITEMS[idx][0]

        def build(root):
            scene(i)(root)
            world = root.find("worldbody")
            k = list(world).index(world.find("body[@name='object']"))
            for j, (_, name, w, l, col, _) in enumerate(ITEMS):
                if j == idx:
                    continue
                x, y, a = layout[j]
                body = ET.Element(
                    "body",
                    name=f"prop{j}",
                    pos=txt(T + np.array([x, y, w / 2 + 0.3]) / 1000),
                    quat=txt(
                        [
                            math.cos(math.radians(a + 90) / 2),
                            0,
                            0,
                            math.sin(math.radians(a + 90) / 2),
                        ]
                    ),
                )
                ET.SubElement(body, "joint", type="free", damping=".0005")
                size = np.array([w, w, l] if j == 1 else [w, l, 0]) / 2000
                ET.SubElement(
                    body,
                    "geom",
                    type="box" if j == 1 else "cylinder",
                    size=txt(size),
                    quat=".70710678 0 .70710678 0",
                    mass=".00356223",
                    rgba=txt(rgba(col)),
                )
                world.insert(k, body)

        super().__init__(i, build)
        self.m.geom_rgba[self.mask] = rgba(ITEMS[idx][4])
        self.other = []
        for j in range(4):
            if j != idx:
                self.robot.ignored.add(frozenset(("table", f"prop{j}")))
                self.other.append(self.m.body(f"prop{j}").id)
        self.seed = 9204735
        x, y, a = layout[idx]
        self.reset(dict(pose=[0, False, a, x, y]))
        for _ in range(60):
            self.step(self.d, self.start, np.zeros(20))
        self.origin = self.d.xpos[self.obj].copy()
        self.m.vis.global_.offwidth = 1000
        self.m.vis.global_.offheight = 640

    def capture(self, data):
        # Color-isolate the requested simulated body for the existing red RGB-D detector.
        saved = self.m.geom_rgba.copy()
        try:
            self.m.geom_rgba[self.mask] = [0.94, 0.08, 0.04, 1]
            self.m.geom_rgba[np.isin(self.m.geom_bodyid, self.other)] = [
                0.37,
                0.4,
                0.43,
                1,
            ]
            return super().capture(data)
        finally:
            self.m.geom_rgba[:] = saved

    def picture(self, rr, top=False):
        c = mj.MjvCamera()
        mj.mjv_defaultCamera(c)
        c.lookat[:] = [0.529, -0.42, -0.165]
        c.distance = 0.86 if top else 0.78
        c.azimuth = 90 if top else 239
        c.elevation = -89.9 if top else -34
        rr.update_scene(self.d, camera=c)
        sc = rr.scene
        for g in sc.geoms[: sc.ngeom]:
            if g.objid == 3 and g.objtype == mj.mjtObj.mjOBJ_GEOM:
                g.rgba[:] = [0.6, 0.49, 0.37, 1]
        if not top:
            j = sc.ngeom
            decor(sc)
            for g in sc.geoms[j : sc.ngeom]:
                g.pos[1] = -0.84 - g.pos[1]
                g.pos[0] -= 0.11
        return rr.render()


def infer(cmd, o, hand, mode, password, host, cancel):
    if mode == 2:
        if re.search("观察|查看|看看", cmd):
            return "观"
        if re.search("放下|松开|旋转|叠|推|左|向前|向后|抽屉|停止|取消", cmd):
            return "拒"
        if re.search("搬|移到|右|平移", cmd) and not re.search("不|禁止|别", cmd):
            return "搬"
        return "提" if re.search("提|抬|拿起|抓起|夹起|升高", cmd) else "拒"
    import paramiko

    class Pin(paramiko.MissingHostKeyPolicy):
        def missing_host_key(self, client, hostname, key):
            if (
                base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode()
                != "WMRSiL7UattwocgzQugTOxYZCmkLnErbasTBepS1osI="
            ):
                raise ValueError("Orin 主机指纹不一致")

    n = "hybrid_input" if mode == 0 else "aligned"
    sysmsg = json.loads(next(open(ROOT / "brain9" / f"{n}.jsonl", encoding="utf8")))[
        "system"
    ]
    u = (
        f'横放物体，宽{round(o["width"])}毫米，长{round(o["length"])}毫米，朝向{round(o["yaw"])}度。'
        + cmd
    )
    if not mode:
        u += "。当前手型建议" + ("握" if hand == "A" else "捏")
    with paramiko.SSHClient() as s:
        s.set_missing_host_key_policy(Pin())
        s.connect(
            host,
            username="rock",
            password=password or None,
            timeout=7,
            auth_timeout=8,
            banner_timeout=8,
            look_for_keys=not password,
            allow_agent=False,
        )
        ch = s.get_transport().open_session(timeout=8)
        ch.set_combine_stderr(True)
        ch.exec_command(
            "cd ~/EdgeHarness-NDcwgT/v2.2-pool && export EDGE_BRAIN_LORA=$HOME/portable/brain9/v1/brain9.gguf && flock -w 12 ~/portable/results/worker.lock bash v23/env.sh ~/portable/brain9/v1/one_ask.py"
        )
        ch.sendall(
            json.dumps(
                dict(mode="intent" if not mode else "plan", system=sysmsg, user=u)
            ).encode()
        )
        ch.shutdown_write()
        log = b""
        end = time.monotonic() + 90
        while not cancel.is_set():
            if ch.recv_ready():
                log = (log + ch.recv(65536))[-200000:]
                continue
            if ch.exit_status_ready():
                break
            if time.monotonic() > end:
                raise TimeoutError("Orin 推理超时")
            time.sleep(0.04)
        for line in log.decode(errors="replace").splitlines():
            if line.startswith("ANSWER="):
                return json.loads(line[7:])
        raise RuntimeError("Orin 没有返回动作，请检查设备和任务锁")


STAGES = dict(
    rotate="旋转",
    lower="下降",
    release="松手",
    retreat="撤手",
    settle="立稳检查",
    approach="接近",
    descend="下降",
    close="闭合",
    lift="抬升",
    carry="右移",
    hold="保持",
)


def reason(s):
    if s.startswith("IK_"):
        return "未找到通过检查的路径 " + s
    return dict(
        ok="通过",
        probe_failed="试提失败",
        lift_unverified="抬升未通过验证",
        dropped="物体滑落",
        not_lifted="未能抬起",
        pad_clearance="指尖间隙不足",
        collision="路径碰撞",
        target_lost="目标丢失",
        target_changed="物体已偏移",
        visual_drift="落点偏差过大",
    ).get(s, s)


def run(layout, idx, cmd, mode, pw, ip, rsi, cancel, log):
    b = Desk(layout, idx)
    try:
        # Retain the calibrated three-view geometry estimate used for planning.
        from sense3 import detect

        o = detect(b.capture(b.d), b.seed, 0.255, True)
        if not o or not o["flat"]:
            raise ValueError("未辨认出横放物体，请调整角度")
        hand = configure(b, o, 2)
        x, y, _ = (np.array(o["xyz"]) - T) * 1000
        log(
            f'三视角定位   X {x:+.1f}   Y {y:+.1f}   宽 {o["width"]:.1f} mm   角度 {o["yaw"]:+.0f}°'
        )
        start = time.monotonic()
        stand = bool(re.search("立起来|立放|实验立方|竖起来|竖直放", cmd))
        if stand:
            if re.search("别|禁止|不|停止|取消|移|右|左|观察|查看", cmd):
                raise ValueError("实验立放仅支持单物体原地立放")
            log("立放规则分解 · 先请求抓取抬升，再由仿真预演旋转和释放")
            cmd = "把" + ITEMS[idx][1] + "抬高10厘米并保持"
        raw = infer(cmd, o, hand, mode, pw, ip, cancel)
        log(
            f'{"本地规则" if mode==2 else "千问"} → {raw}   ·   {time.monotonic()-start:.2f} s'
        )
        if raw in ["观", "停", "拒", "缺"]:
            return (
                [],
                dict(
                    观="观察完成",
                    停="已停止",
                    拒="超出支持范围",
                    缺="指令或目标不受支持",
                )[raw],
                False,
            )
        if mode == 1:
            c = decode(raw)
            if not (match(c, "X") or match(c, "")):
                raise ValueError("动作顺序未通过校验")
            hand = c.removeprefix("I")[2]
            carry = "X" in c
        else:
            if raw not in ("提", "搬"):
                raise ValueError("无法识别意图")
            carry = raw == "搬"
        if carry and re.search(
            "(?:别|不要|不许|禁止|不能|取消).{0,6}(?:横|平移|右)", cmd
        ):
            raise ValueError("指令禁止横移，已拦截")
        if stand and carry:
            raise ValueError("立放不能附加搬运")
        b.carry_requested = carry
        if (
            not carry
            and re.search("右|搬运", cmd)
            and not re.search("别|不|取消|禁止", cmd)
        ):
            raise ValueError("规划遗漏右移，已拦截")
        if carry and not re.search("右|搬|平移", cmd):
            raise ValueError("规划额外增加了移动，已拦截")
        log(
            ("两指捏" if hand == "B" else "侧握")
            + "  →  抬升 100 mm"
            + ("  →  右移 100 mm" if carry else "")
            + ("  →  旋转、放下、松手、验稳" if stand else "  →  保持")
        )

        class Record(Servo):
            def step(self, d, q):
                if cancel.is_set():
                    raise InterruptedError()
                super().step(d, q)
                if len(self.timings) % 33 == 0:
                    frames.append((self.stage, d.qpos.copy()))

        from slant import candidates
        from place_check import trial

        y = o["yaw"]
        base = np.clip(y if abs(y) >= 7 else 0, -8, 19)
        far = np.linalg.norm((np.array(o["xyz"]) - T)[:2]) > 0.12
        prefer = far or abs(y) > 40

        def options():
            def slants():
                group = list(candidates(b, o, hand, carry))
                if stand and hand == "A":
                    group.sort(key=lambda v: abs(v[2] - 15) + abs(abs(v[1]) - 45))
                for v in group:
                    yield v, True, "斜抓"

            if prefer:
                yield from slants()
            if stand:
                yield [0, 0, 0, 0, 0, -2], False, "高度修正"
            yield [0] * 6, False, "基础"
            if not prefer:
                yield from slants()
            if stand:
                for dz in [-1, 1]:
                    yield [0, 0, 0, 0, 0, dz], False, "高度修正"
            if rsi:
                for _, _, _, v in suggest(o, read("pool")):
                    yield v, False, "经验"
            if abs(y) > 7:
                for target in (y, y - 180 * np.sign(y)):
                    yield [0, 0, 0, target - base, 0, 0], True, "整臂"

        def placements():
            # Explore both signs of the undirected long axis; keep original red-cylinder path.
            yield (1, -45, 0, 0) if far else (-1, 0, 0, 0.015)
            for plan in [
                (-1, 8, 0.015, 0.015),
                (-1, 0, 0, 0),
                (1, -20, 0, 0.015),
                (-1, -10, 0, 0),
                (1, 0, 0, 0),
                (-1, 14, 0.015, 0.015),
                (-1, 0, 0.015, 0.015),
                (1, -45, 0, 0.015),
                (-1, 24, 0.015, 0.015),
                (-1, -10, 0.015, 0.015),
                (-1, 35, 0.015, 0.015),
                (-1, 8, 0.02, 0.015),
                (-1, 12, 0.025, 0.015),
            ]:
                yield plan

        last = "无可用姿态"
        post = ""
        count = 0
        for j, (v, b.elbow_search, kind) in enumerate(options(), 1):
            if cancel.is_set():
                raise InterruptedError()
            frames = []
            log(
                f"抓取候选 {j} · {kind} · 偏航 {base+v[3]:+.1f}° 俯仰 {(20 if hand=='B' else 25)+v[2]}° 翻滚 {v[1]}°"
            )
            saved = b.d
            try:
                # Servo owns a simulation copy. Keep the accepted end state for placement.
                result = attempt(b, o, v, True, hand=hand, carry=carry, servo=Record)
                if not result["accept"] or not result["audit_ok"]:
                    last = (
                        reason(result["reason"])
                        if not result["accept"]
                        else "物理审计未通过"
                    )
                    log("抓取未通过 · " + last)
                    if result["reason"] == "target_changed":
                        break
                    continue
                if not stand:
                    frames.append(("hold", b.d.qpos.copy()))
                    return frames, "搬运成功" if carry else "抬升成功", True
                log("抬升通过 · 继续验证旋转、下降、释放与立稳")
                n = len(frames)

                def capture(stage, d):
                    if cancel.is_set():
                        raise InterruptedError()
                    frames.append((stage, d.qpos.copy()))

                for sign, spin, dx, dy in placements():
                    if cancel.is_set():
                        raise InterruptedError()
                    del frames[n:]
                    count += 1
                    status = trial(b, sign, spin, dx, capture, dy)
                    if status == "upright":
                        log(
                            f"立放候选 {count} 通过 · 方向 {sign:+d} · 转角补偿 {spin}°"
                        )
                        return frames, "立放成功 · 已松手并静置 1.2 秒", True
                    stage = status.split("_")[0]
                    detail = {
                        "rotate": "旋转",
                        "lower": "下降",
                        "release": "释放",
                        "retreat": "撤手",
                        "settle": "静置",
                    }.get(stage, "立稳")
                    if "_ik" in status or "_path" in status:
                        detail += "路径不可行"
                    elif "_lost" in status:
                        detail += "时失握"
                    elif "collision" in status:
                        detail += "碰撞"
                    elif status.startswith("tilted"):
                        detail = "姿态或落点超差"
                    else:
                        detail += "未通过"
                    post = detail
                    log(f"立放候选 {count} · {detail} ({status})")
            finally:
                b.d = saved
        if stand:
            why = (
                "抬升通过，立放未完成 · " + post
                if post
                else "抬升未通过，未进入旋转 · " + last
            )
            return [], why, False
        return [], "预演失败 · " + last, False
    finally:
        b.close()


class Map(W.QWidget):
    edit = C.pyqtSignal(int, int, int)
    pick = C.pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.layoutData = copy.deepcopy(DEFAULT)
        self.idx = 0
        self.drag = None
        self.setMinimumHeight(168)
        self.setCursor(C.Qt.OpenHandCursor)

    def scale(self):
        return min((self.width() - 18) / 402, (self.height() - 8) / 346)

    def paintEvent(self, event):
        g = G.QPainter(self)
        g.setRenderHint(G.QPainter.Antialiasing)
        g.fillRect(self.rect(), G.QColor("#102437"))
        g.translate(self.width() / 2, self.height() / 2)
        g.scale(self.scale(), self.scale())
        g.setPen(G.QPen(G.QColor("#244058"), 1))
        for x in range(-200, 201, 40):
            g.drawLine(x, -160, x, 160)
        for y in range(-160, 161, 40):
            g.drawLine(-200, y, 200, y)
        g.setPen(G.QColor("#8aa6bd"))
        g.drawText(119, -140, "+X →")
        for j, (x, y, a) in enumerate(self.layoutData):
            _, _, w, l, color, _ = ITEMS[j]
            g.save()
            g.translate(x, -y)
            g.rotate(-a)
            g.setPen(G.QPen(G.QColor("#fff" if self.idx == j else "#0e1c2d"), 4))
            g.setBrush(G.QColor(color))
            g.drawRoundedRect(
                C.QRectF(-w / 2, -l / 2, w, l),
                3 if j == 1 else w * 0.4,
                3 if j == 1 else w * 0.4,
            )
            g.restore()
            g.setPen(G.QColor("#071828"))
            g.setFont(G.QFont("Arial", 10, G.QFont.Bold))
            g.drawText(C.QRect(x - 12, -y - 11, 24, 22), C.Qt.AlignCenter, str(j + 1))
        g.end()

    def loc(self, e):
        return (e.x() - self.width() / 2) / self.scale(), (
            self.height() / 2 - e.y()
        ) / self.scale()

    def mousePressEvent(self, e):
        x, y = self.loc(e)
        for i, (u, v, a) in enumerate(self.layoutData):
            t = math.radians(a)
            dx = x - u
            dy = y - v
            if (
                abs(dx * math.cos(t) + dy * math.sin(t)) < ITEMS[i][2] / 2 + 8
                and abs(-dx * math.sin(t) + dy * math.cos(t)) < ITEMS[i][3] / 2 + 6
            ):
                self.drag = (i, dx, dy)
                self.pick.emit(i)
                break

    def mouseMoveEvent(self, e):
        if self.drag:
            x, y = self.loc(e)
            i, u, v = self.drag
            self.edit.emit(i, round(x - u), round(y - v))

    def mouseReleaseEvent(self, e):
        self.drag = None


class Worker(C.QThread):
    note = C.pyqtSignal(str)
    result = C.pyqtSignal(object)

    def __init__(self, args):
        super().__init__()
        self.args = args
        self.cancel = threading.Event()

    def run(self):
        try:
            out = run(*self.args, self.cancel, self.note.emit)
        except InterruptedError:
            out = ([], "已中止", False)
        except Exception as e:
            self.note.emit(type(e).__name__ + " · " + str(e)[:200])
            out = ([], "连接或执行失败", False)
        finally:
            self.args = None
        self.result.emit(out)


STYLE = """
QWidget{background:#0b1624;color:#e5eff7;font:10pt "Microsoft YaHei UI"}
QLabel{background:transparent}
QLabel#title{font:bold 17pt "Microsoft YaHei UI";color:#f0f5fb}
QLabel#h{font:bold 11pt "Microsoft YaHei UI";color:#8ae5d3}
QLabel#muted{color:#9bb5ce;font-size:9pt}
QComboBox,QLineEdit,QSpinBox,QTextEdit{background:#122639;border:1px solid #2b475d;padding:6px;border-radius:5px;selection-background-color:#177875}
QPushButton{background:#1b3349;border-radius:6px;padding:8px 12px;font-weight:bold}
QPushButton:hover{background:#2d516b} QPushButton:disabled{color:#657d90;background:#162535}
QPushButton#go:enabled{background:#68e2c5;color:#092a2b} QPushButton#go:hover{background:#99ffdd}
QPushButton#stop:enabled{background:#803c43;color:white}
QToolTip{background:#142733;color:white}
QCheckBox{spacing:6px}
"""


def label(text, style=""):
    a = W.QLabel(text)
    a.setObjectName(style)
    return a


def btn(text, fun, style=""):
    a = W.QPushButton(text)
    a.setObjectName(style)
    a.clicked.connect(fun)
    return a


def line(*items):
    a = W.QHBoxLayout()
    a.setSpacing(8)
    for w in items:
        if w is None:
            a.addStretch()
        else:
            a.addWidget(w)
    return a


class Window(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BrainDesk  ·  多物体抓取实验台 · 整臂斜抓版 v2")
        self.setStyleSheet(STYLE)
        self.setWindowIcon(G.QIcon(str(ROOT / "brain9" / "desk.ico")))
        self.resize(1320, 865)
        self.b = self.rr = self.worker = None
        self.frames = []
        self.job = None
        self.idx = 0
        self.pw = os.getenv("ROCK_PASSWORD", "")
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.refresh = C.QTimer(self)
        self.refresh.setSingleShot(True)
        self.refresh.timeout.connect(self.rebuild)
        self.main = W.QVBoxLayout(self)
        self.main.setContentsMargins(20, 15, 20, 16)
        self.main.setSpacing(12)
        self.status = label("正在准备场景", "h")
        self.top = W.QCheckBox("俯视")
        self.top.toggled.connect(self.draw)
        self.main.addLayout(
            line(
                label("BrainDesk", "title"),
                label("  /  Marvin 右臂    ·    MuJoCo  仿真", "muted"),
                None,
                self.status,
                self.top,
            )
        )
        body = W.QHBoxLayout()
        self.main.addLayout(body, 1)
        body.setSpacing(18)
        left = W.QVBoxLayout()
        body.addLayout(left, 1)
        self.view = label("")
        self.view.setAlignment(C.Qt.AlignCenter)
        self.view.setMinimumSize(565, 320)
        self.view.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Expanding)
        self.view.setStyleSheet("background:#06111a")
        left.addWidget(self.view, 1)
        self.metric = label("")
        self.metric.setStyleSheet("color:#99c6dc")
        self.replay = btn("重播", self.play)
        self.pause = btn("暂停", self.toggle)
        self.stop = btn("停止", self.abort, "stop")
        self.progress = W.QSlider(C.Qt.Horizontal)
        self.progress.setRange(0, 0)
        self.progress.sliderMoved.connect(self.seek)
        left.addLayout(line(self.metric, None, self.replay, self.pause, self.stop))
        left.addWidget(self.progress)
        self.cmd = W.QLineEdit()
        self.cmd.setMinimumHeight(34)
        self.cmd.setText("把红色圆柱抬高10厘米，再向右移动10厘米并保持")
        self.cmd.setPlaceholderText("输入物品名称和动作，按 Enter 执行")
        self.cmd.returnPressed.connect(self.start)
        self.go = btn("运行指令   ↵", self.start, "go")
        left.addLayout(line(self.cmd, self.go))
        self.examples = [btn("蓝盒示例", self.blue_demo)]
        for name, phrase in [
            ("仅观察", "观察{}"),
            ("实验立放", "把{}立起来"),
            ("原地抬升", "把{}上提10厘米，保持不动"),
            ("抓取搬运", "把{}抬高10厘米，再向右移动10厘米并保持"),
        ]:
            self.examples.append(
                btn(
                    name,
                    lambda checked=False, t=phrase: self.cmd.setText(
                        t.format(ITEMS[self.idx][1])
                    ),
                )
            )
        left.addLayout(
            line(
                *self.examples, None, label("每条指令从当前布置的初始姿态开始", "muted")
            )
        )
        self.logs = W.QTextEdit()
        self.logs.setReadOnly(True)
        self.logs.setFixedHeight(112)
        left.addWidget(self.logs)
        right = W.QWidget()
        right.setFixedWidth(330)
        body.addWidget(right)
        col = W.QVBoxLayout(right)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(9)
        col.addLayout(
            line(label("桌面布局", "h"), None, label("拖动物体调整位置", "muted"))
        )
        self.map = Map()
        self.map.pick.connect(self.select)
        self.map.edit.connect(self.drag)
        col.addWidget(self.map, 1)
        self.chooser = W.QComboBox()
        for j, it in enumerate(ITEMS):
            px = G.QPixmap(14, 14)
            px.fill(G.QColor(it[4]))
            self.chooser.addItem(
                G.QIcon(px), f"{j+1}   {it[1]}    {it[2]} × {it[3]} mm"
            )
        self.chooser.currentIndexChanged.connect(self.select)
        col.addWidget(self.chooser)
        self.spin = []
        for title, limit in [("X  偏移", 145), ("Y  偏移", 105), ("摆放角度", 90)]:
            box = W.QSpinBox()
            box.setRange(-limit, limit)
            box.setSuffix("°" if limit == 90 else " mm")
            box.setFixedWidth(142)
            box.valueChanged.connect(self.change)
            self.spin.append(box)
            col.addLayout(line(label(title), None, box))
        self.rnd = btn("随机摆放", lambda: self.layoutNew(shuffle()))
        self.reset = btn("恢复默认", lambda: self.layoutNew(DEFAULT))
        self.center = btn("换到中间", self.swapCenter)
        col.addLayout(line(self.rnd, self.center, self.reset))
        self.demoLift = btn("−70° 搬运示例", lambda: self.preset(False))
        self.demoStand = btn("30° 立放示例", lambda: self.preset(True))
        col.addLayout(line(self.demoLift, self.demoStand))
        col.addSpacing(4)
        col.addWidget(label("规划与执行", "h"))
        self.mode = W.QComboBox()
        self.mode.addItems(
            [
                "Orin · 千问意图 + 几何手势",
                "Orin · 千问直接编排",
                "本地规则 · 不调用模型",
            ]
        )
        col.addWidget(self.mode)
        self.ip = W.QLineEdit(os.environ.get("ROCK_HOST", "172.20.92.46"))
        self.ip.setPlaceholderText("Orin IP")
        self.auth = btn("登录设置", self.password)
        col.addLayout(line(self.ip, self.auth))
        self.rsi = W.QCheckBox("RSI 经验检索 · 失败后搜索整臂构型")
        self.rsi.setChecked(True)
        col.addWidget(self.rsi)
        help = label(
            "支持观察、抬升和右移 100 mm。立放为仿真实验，使用物体真实位姿。",
            "muted",
        )
        help.setWordWrap(True)
        col.addWidget(help)
        self.inputs = [
            self.map,
            self.chooser,
            *self.spin,
            self.rnd,
            self.demoLift,
            self.demoStand,
            self.center,
            self.reset,
            self.mode,
            self.ip,
            self.auth,
            self.rsi,
            *self.examples,
        ]
        self.sync()
        self.busy(False)
        self.logs.append(
            "仿真模式  ·  拖动右侧地图上的物体，或直接执行示例。首次连接请输入 Orin 密码。"
        )
        self.rebuild()

    def password(self):
        pw, ok = W.QInputDialog.getText(
            self,
            "Orin 登录",
            "rock@" + self.ip.text() + "  ·  密码只在本次会话使用",
            W.QLineEdit.Password,
        )
        if ok:
            self.pw = pw
        return ok and bool(pw)

    def sync(self):
        self.map.idx = self.idx
        self.map.update()
        for w, v in zip(
            [self.chooser] + self.spin, [self.idx] + self.map.layoutData[self.idx]
        ):
            w.blockSignals(True)
            w.setValue(v) if isinstance(w, W.QSpinBox) else w.setCurrentIndex(v)
            w.blockSignals(False)

    def select(self, i):
        if i == self.idx:
            return
        old = ITEMS[self.idx][1]
        self.idx = i
        self.sync()
        self.cmd.setText(self.cmd.text().replace(old, ITEMS[i][1]))
        self.dirty()

    def change(self):
        layout = copy.deepcopy(self.map.layoutData)
        layout[self.idx] = [s.value() for s in self.spin]
        self.layoutNew(layout)

    def drag(self, i, x, y):
        data = copy.deepcopy(self.map.layoutData)
        data[i][:2] = [max(-145, min(145, x)), max(-105, min(105, y))]
        self.layoutNew(data)

    def blue_demo(self):
        self.idx = 1
        self.layoutNew(
            [[-141, -75, 52], [131, 89, 28], [-18, -16, -32], [111, -38, -22]]
        )
        self.cmd.setText("把蓝色方盒立起来")

    def preset(self, stand):
        self.idx = 0
        layout = (
            [[15, 10, 30], [-145, -105, 24], [145, -100, 18], [-145, 105, 68]]
            if stand
            else [[15, 10, -70], [-111, -58, 24], [125, -64, 18], [-104, 85, 68]]
        )
        self.layoutNew(layout)
        self.cmd.setText(
            "把红色圆柱立起来"
            if stand
            else "把红色圆柱抬高10厘米，再向右移动10厘米并保持"
        )

    def swapCenter(self):
        data = copy.deepcopy(self.map.layoutData)
        i = min(range(4), key=lambda j: math.hypot(*data[j][:2]))
        data[i], data[self.idx] = data[self.idx], data[i]
        self.layoutNew(data)

    def layoutNew(self, data):
        if not valid(data):
            self.status.setText("物体过近，请留出间隙")
            self.sync()
            return
        self.map.layoutData = copy.deepcopy(data)
        self.sync()
        self.dirty()

    def dirty(self):
        self.timer.stop()
        self.frames = []
        self.busy(False)
        self.refresh.start(160)

    def release(self):
        if self.rr:
            self.rr.close()
            self.rr = None
        if self.b:
            self.b.close()
            self.b = None

    def rebuild(self):
        self.refresh.stop()
        self.release()
        self.b = Desk(self.map.layoutData, self.idx)
        self.rr = mj.Renderer(self.b.m, height=580, width=960)
        self.metric.setText(ITEMS[self.idx][1] + "    /    就绪")
        self.status.setText("等待指令")
        self.progress.setRange(0, 0)
        self.draw()

    def draw(self):
        if not self.rr:
            return
        arr = self.b.picture(self.rr, self.top.isChecked())
        image = G.QImage(arr.data, 960, 580, arr.strides[0], G.QImage.Format_RGB888)
        self.pic = G.QPixmap.fromImage(image)
        self.scaleView()

    def scaleView(self):
        if hasattr(self, "pic"):
            self.view.setPixmap(
                self.pic.scaled(
                    self.view.size(), C.Qt.KeepAspectRatio, C.Qt.SmoothTransformation
                )
            )

    def resizeEvent(self, e):
        self.scaleView()

    def busy(self, on):
        for w in self.inputs + [self.go, self.cmd]:
            w.setEnabled(not on)
        self.replay.setEnabled(not on and bool(self.frames))
        self.stop.setEnabled(on)
        self.pause.setEnabled(on and self.timer.isActive())
        self.progress.setEnabled(bool(self.frames) and not self.worker)

    def start(self):
        if self.worker or self.timer.isActive() or not self.cmd.text().strip():
            return
        text = self.cmd.text().strip()
        inds = targets(text)
        if len(inds) > 1 or re.search("所有|全部|依次|两个|三个", text):
            self.status.setText("一次请选择一个目标")
            return
        if not inds and re.search(r"色|瓶|杯|球|块|抽屉|物件\d", text):
            self.status.setText("桌面上没有该物体")
            return
        if re.search(
            "放下|放到|旋转|堆叠|向左|左移|前移|后移|松开|推开|打开|摆放|倒入", text
        ):
            self.status.setText("当前不支持该动作")
            return
        for n, unit in re.findall(
            r"(\d+(?:\.\d+)?|[一二三四五六七八九十百]+)\s*(毫米|厘米|公分|分米|mm|cm|米|m)",
            text.lower(),
        ):
            val = {"一": 1, "十": 10, "一百": 100}.get(n)
            if val is None:
                val = float(n) if n[0].isdigit() else -1
            if (
                val
                * {
                    "毫米": 1,
                    "mm": 1,
                    "cm": 10,
                    "厘米": 10,
                    "公分": 10,
                    "分米": 100,
                    "米": 1000,
                    "m": 1000,
                }[unit]
                != 100
            ):
                self.status.setText("当前动作仅支持 100 mm")
                return
        if self.mode.currentIndex() != 2 and not self.pw and not self.password():
            return
        if inds:
            self.idx = next(iter(inds))
            self.sync()
        self.frames = []
        self.rebuild()
        self.status.setText("正在观测与规划…")
        self.logs.clear()
        self.logs.append(ITEMS[self.idx][1] + "    /    " + self.mode.currentText())
        self.worker = Worker(
            (
                copy.deepcopy(self.map.layoutData),
                self.idx,
                text,
                self.mode.currentIndex(),
                self.pw,
                self.ip.text().strip(),
                self.rsi.isChecked(),
            )
        )
        self.worker.note.connect(self.logs.append)
        self.worker.result.connect(self.ready)
        self.busy(True)
        self.worker.start()

    def ready(self, out):
        w = self.worker
        w.wait()
        self.worker = None
        w.deleteLater()
        if w.cancel.is_set():
            self.status.setText("已中止")
            self.busy(False)
            return
        self.frames, self.final, self.real = out
        if self.frames:
            self.play()
        else:
            self.status.setText(self.final)
            self.logs.append(self.final)
            self.busy(False)

    def play(self):
        if not self.frames:
            return
        self.at = 0
        self.progress.setRange(0, len(self.frames) - 1)
        self.pause.setText("暂停")
        self.timer.start(33)
        self.busy(True)
        self.tick()

    def tick(self):
        if self.at >= len(self.frames):
            self.timer.stop()
            self.status.setText(self.final)
            self.logs.append(self.final)
            self.busy(False)
            return
        self.showFrame(self.at)
        self.at += 1

    def showFrame(self, i):
        stage, q = self.frames[i]
        self.b.d.qpos[:] = q
        mj.mj_forward(self.b.m, self.b.d)
        dx, dy, dz = (self.b.d.xpos[self.b.obj] - self.b.origin) * 1000
        self.metric.setText(
            f'{ITEMS[self.idx][1]}    /    {STAGES.get(stage,"准备")}      上提 {dz:+.1f} mm      右移 {dx:+.1f} mm'
        )
        self.status.setText("执行轨迹回放" if self.real else "预演回放 · 未正式执行")
        self.progress.setValue(i)
        self.draw()

    def seek(self, i):
        if self.timer.isActive():
            self.toggle()
        if self.frames:
            self.showFrame(i)
            self.at = i + 1
            self.status.setText("回放定位")

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
            self.pause.setText("继续")
            self.status.setText("回放暂停")
        else:
            self.timer.start(33)
            self.pause.setText("暂停")

    def abort(self):
        if self.worker:
            self.worker.cancel.set()
            self.status.setText("正在中止…")
            return
        self.timer.stop()
        self.busy(False)
        self.status.setText("回放已停止")

    def closeEvent(self, e):
        if self.worker:
            self.abort()
            e.ignore()
            C.QTimer.singleShot(250, self.close)
            return
        self.timer.stop()
        self.release()
        e.accept()


if __name__ == "__main__":
    W.QApplication.setAttribute(C.Qt.AA_EnableHighDpiScaling)
    app = W.QApplication(sys.argv)
    window = Window()
    if "--blue" in sys.argv:
        window.blue_demo()
    window.show()
    sys.exit(app.exec_())
