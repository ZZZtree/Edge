"""Orin-only benchmark. Uses a dedicated, fixed-view RGB stream."""

import os, struct, fcntl, tempfile, json, time, re
from PyQt5.QtCore import QProcess, QTimer, Qt
from PyQt5.QtGui import QImage
from marvin import *


def quantile(vals, n=0.99):
    return round(float(np.quantile(vals, n)), 2) if vals else None


def mean(vals):
    return round(float(np.mean(vals)), 1) if vals else None


class Benchmark:
    def __init__(self, w):
        self.w = w
        self.folder = ROOT / "runs" / time.strftime("%Y%m%d-%H%M%S")
        self.folder.mkdir(parents=True, exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir="/dev/shm")
        self.root = Path(self.tmp.name)
        self.file = open(self.root / "pixels", "w+b", buffering=0)
        self.out = open(self.folder / "events.txt", "w")
        self.results = {}
        self.seq = 0
        self.kind = "b"
        self.active = False
        self.alive = True
        self.stats = s = QProcess(w)
        s.readyReadStandardOutput.connect(self.monitor)
        s.start("tegrastats", ["--interval", "500"])
        self.proc = p = QProcess(w)
        p.setStandardErrorFile(str(self.folder / "runtime.log"))
        p.readyReadStandardOutput.connect(self.read)
        p.finished.connect(self.failed)
        p.errorOccurred.connect(self.failed)
        p.start(
            str(ROOT / "load/worker"),
            [str(Path.home() / "models/qwen3.5-9b-q4_k_m.gguf"), str(self.root)],
        )
        self.timer = QTimer(w)
        self.timer.timeout.connect(self.failed)
        self.timer.start(180000)

    def failed(self, *args):
        if self.alive:
            self.w.abort("后端退出或超时，请检查 " + str(self.folder / "runtime.log"))

    def monitor(self):
        while self.alive and self.stats.canReadLine():
            line = bytes(self.stats.readLine()).decode(errors="replace")
            if self.active:
                self.out.write(self.kind + " " + line)
                ram = re.search(r"RAM (\d+)/", line)
                gpu = re.search(r"GR3D_FREQ (\d+)%", line)
                cpu = re.search(r"CPU \[(.*?)\]", line)
                if ram:
                    self.ram.append(int(ram[1]))
                if gpu:
                    self.gpu.append(int(gpu[1]))
                if cpu:
                    load = re.findall(r"(\d+)%", cpu[1])
                    if load:
                        self.cpu.append(np.mean([int(k) for k in load]))

    def publish(self, img):
        r = self.w.robot
        self.seq += 1
        frame = (
            img.scaled(640, 640, Qt.IgnoreAspectRatio, Qt.FastTransformation)
            .rgbSwapped()
            .convertToFormat(QImage.Format_RGB888)
        )
        data = frame.constBits().asstring(frame.byteCount())
        fd = self.file.fileno()
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            os.pwrite(fd, data, 0)
            os.pwrite(fd, struct.pack("i", self.seq), len(data))
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
        f = r.forces()
        (self.root / "state.tmp").write_text(
            f'Marvin lift red box. height_mm={r.height()*1000:.1f} normal_N={f["l"]:.1f},{f["r"]:.1f} active_taxels={np.count_nonzero(r.d.sensordata)}'
        )
        os.replace(self.root / "state.tmp", self.root / "state")

    def issue(self):
        self.w.robot.reset()
        self.w.draw()
        self.rows = []
        self.gaps = []
        self.cpu = []
        self.gpu = []
        self.ram = []
        (self.root / "stop").unlink(missing_ok=True)
        self.proc.write((self.kind + "\n").encode())

    def begin(self):
        if self.alive:
            self.active = True
            self.t0 = time.monotonic()
            self.w.start_cycle()

    def stop_trial(self, score):
        self.active = False
        self.score = score
        self.elapsed = time.monotonic() - self.t0
        (self.root / "stop").touch()

    def read(self):
        while self.alive and self.proc.canReadLine():
            line = bytes(self.proc.readLine()).decode().strip()
            self.out.write(self.kind + " " + line + "\n")
            a = line.split()
            if line == "READY":
                self.issue()
            elif line.startswith("START "):
                QTimer.singleShot(120, self.begin)
            elif line.startswith("DONE "):
                self.finish()
                if self.kind == "b":
                    self.kind = "r"
                    self.issue()
                else:
                    self.w.report(self.results)
            elif len(a) == 6 and a[0] in ("V", "S", "Q"):
                self.rows.append((a[0], *map(float, a[1:])))

    def finish(self):
        d = dict(
            self.score,
            wall_s=round(self.elapsed, 3),
            ui_tick_p99_ms=quantile(self.gaps),
            cpu_avg_pct=mean(self.cpu),
            gpu_avg_pct=mean(self.gpu),
            ram_peak_mb=max(self.ram, default=None),
        )
        for lane in ("V", "S", "Q"):
            rows = [r for r in self.rows if r[0] == lane]
            times = [r[2] - r[1] for r in rows]
            d[lane] = dict(
                n=len(times),
                p99_ms=quantile(times),
                avg_ms=mean(times),
                skipped=int(sum(r[3] for r in rows)),
            )
            if lane == "V":
                d[lane]["unique_frames"] = len({r[5] for r in rows})
                d[lane]["late_33ms"] = sum(t > 33 for t in times)
            if lane == "Q":
                d[lane]["ttft_ms"] = [round(r[4], 1) for r in rows]
                d[lane]["cached_tokens"] = [int(r[5]) for r in rows]
        self.results[self.kind] = d
        (self.folder / "summary.json").write_text(json.dumps(self.results, indent=2))
        self.out.flush()
        print(self.kind, d)

    def close(self):
        self.alive = False
        self.timer.stop()
        self.timer.deleteLater()
        for p in (self.proc, self.stats):
            if p.state() != QProcess.NotRunning:
                p.terminate()
                if not p.waitForFinished(500):
                    p.kill()
                    p.waitForFinished(900)
            p.deleteLater()
        self.file.close()
        self.out.close()
        self.tmp.cleanup()
