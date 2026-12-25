"""Orin-only benchmark. Uses a dedicated, fixed-view RGB stream."""

import sys, mmap, os, struct, fcntl, tempfile, json, time, re
from PyQt5.QtCore import QProcess, QTimer, Qt
from PyQt5.QtGui import QImage
from marvin import *
from adaptive import Lift, NAMES


def quantile(vals, n=0.99):
    return round(float(np.quantile(vals, n)), 2) if vals else None


def mean(vals):
    return round(float(np.mean(vals)), 1) if vals else None


class RGBPool:
    bytes = 800 * 540 * 3
    size = ((bytes + 4 + 4095) // 4096) * 4096

    def __init__(self, root):
        self.slots = []
        for i in range(3):
            f = open(root / f"slot{i}", "w+b", buffering=0)
            f.truncate(self.size)
            self.slots.append((f, mmap.mmap(f.fileno(), self.size)))

    def render(self, seq, camera, stamp):
        # Publish only after the renderer (including flip) finishes. The GUI
        # thread is the sole producer and finishes reading before the next draw.
        for i in range(3):
            file, buff = self.slots[(seq + i) % 3]
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            try:
                struct.pack_into("i", buff, self.bytes, 0)
                arr = np.ndarray((540, 800, 3), np.uint8, buffer=buff)
                camera.render(out=arr)
                struct.pack_into("q", buff, self.bytes + 8, stamp)
                struct.pack_into("i", buff, self.bytes, seq)
                return arr
            finally:
                fcntl.flock(file, fcntl.LOCK_UN)
        return None

    def write(self, seq, image, stamp=0):
        if image.shape != (540, 800, 3) or image.dtype != np.uint8:
            raise ValueError("invalid sensor")
        data = memoryview(np.ascontiguousarray(image)).cast("B")
        for i in range(3):
            file, buff = self.slots[(seq + i) % 3]
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            try:
                buff[: self.bytes] = data
                struct.pack_into("q", buff, self.bytes + 8, stamp)
                struct.pack_into("i", buff, self.bytes, seq)
                return True
            finally:
                fcntl.flock(file, fcntl.LOCK_UN)
        return False

    def close(self):
        for f, b in self.slots:
            b.close()
            f.close()


class Benchmark:
    def __init__(self, w):
        self.w = w
        self.folder = ROOT / "runs" / time.strftime("%Y%m%d-%H%M%S")
        self.folder.mkdir(parents=True, exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir="/dev/shm")
        self.root = Path(self.tmp.name)
        self.readers = getattr(w, "readers", 0)
        if self.readers and os.environ.get("EDGE_RUN_LOG"):
            Path(os.environ["EDGE_RUN_LOG"]).write_text(f"runs/{self.folder.name}\n")
        self.stress = getattr(w, "stress", False)
        if self.stress:
            mj.mj_saveModel(w.robot.m, str(self.root / "scene.mjb"))
        self.file = open(self.root / "pixels", "w+b", buffering=0)
        self.rgb = RGBPool(self.root)
        self.out = open(self.folder / "events.txt", "w")
        self.results = {}
        self.drops = 0
        self.seq = 0
        self.trials = []
        for scene, text, plan in w.plans:
            order = ("rio", "ior", "ori")[scene % 3]
            if self.stress:
                if "--core" in sys.argv:
                    pass
                elif "--extra" in sys.argv:
                    order = ("be", "eb", "be")[scene % 3]
                else:
                    order = ("riobe", "ioreb", "oribe")[scene % 3]
            if self.readers:
                order = "em" if scene % 2 == 0 else "me"
            if self.stress and "--reverse-order" in sys.argv:
                order = order[::-1]
            for kind in (
                order
                if w.compare_all
                else ("m" if self.readers else ("e" if self.stress else "o"))
            ):
                self.trials.append((scene, text, plan, kind))
        self.index = 0
        self.kind = self.trials[0][-1]
        self.publish_ms = []
        (self.folder / "plans.json").write_text(
            json.dumps(w.plans, ensure_ascii=False, indent=2)
        )
        self.active = False
        self.alive = True
        self.stats = s = QProcess(w)
        s.readyReadStandardOutput.connect(self.monitor)
        s.start("tegrastats", ["--interval", "250" if self.stress else "500"])
        self.proc = p = QProcess(w)
        p.setStandardErrorFile(str(self.folder / "runtime.log"))
        p.readyReadStandardOutput.connect(self.read)
        p.finished.connect(self.failed)
        p.errorOccurred.connect(self.failed)
        p.start(
            str(ROOT / ("load/stress_worker" if self.stress else "load/worker")),
            [str(Path.home() / "models/qwen3.5-9b-q4_k_m.gguf"), str(self.root)],
        )
        self.timer = QTimer(w)
        self.timer.timeout.connect(self.failed)
        self.timer.start(400000)

    def failed(self, *args):
        if self.alive:
            self.w.abort("后端退出或超时，请检查 " + str(self.folder / "runtime.log"))

    def monitor(self):
        while self.alive and self.stats.canReadLine():
            line = bytes(self.stats.readLine()).decode(errors="replace")
            if self.active:
                self.out.write(self.kind + " " + line)
                if self.stress:
                    try:
                        self.samples.append(self.process_sample())
                    except (OSError, ValueError, IndexError):
                        pass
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

    def process_sample(self):
        ticks, rss = 0, 0
        for pid in (os.getpid(), self.proc.processId()):
            v = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
            ticks += int(v[11]) + int(v[12])
            rss += int(v[21])
        return (
            time.monotonic(),
            ticks / os.sysconf("SC_CLK_TCK"),
            rss * os.sysconf("SC_PAGE_SIZE") / 1048576,
        )

    def publish(self, img, raw, stamp=0, direct=False):
        r = self.w.robot
        if self.stress:
            np.concatenate([r.d.qpos, r.d.qvel, r.d.ctrl]).tofile(
                self.root / "next.bin"
            )
            os.replace(self.root / "next.bin", self.root / "snapshot")
        self.seq += 1
        start = time.monotonic()
        if self.kind in ("o", "e", "m"):
            if not direct and not self.rgb.write(self.seq, raw, stamp):
                self.drops += 1
        else:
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
        if self.active:
            self.publish_ms.append(1000 * (time.monotonic() - start))
            if self.readers:
                self.direct_frames += int(direct)
                self.camera_ms.append((time.monotonic_ns() - stamp) / 1e6)
        f = r.forces()
        (self.root / "state.tmp").write_text(
            f'Marvin lift red box. height_mm={r.height()*1000:.1f} normal_N={f["l"]:.1f},{f["r"]:.1f} active_taxels={np.count_nonzero(r.d.sensordata)}'
        )
        os.replace(self.root / "state.tmp", self.root / "state")

    def issue(self):
        scene, self.text, self.plan, self.kind = self.trials[self.index]
        self.w.scene.setCurrentIndex(scene)
        self.w.robot.scene_id = scene
        self.w.prompt.setText(self.text)
        self.w.plan = self.plan
        self.tag = f"{scene}-{self.kind}"
        self.out.write("TRIAL " + self.tag + "\n")
        try:
            if self.stress:
                from pressure import Carry

                self.prepared = Carry(self.w.robot, self.w.camera, self.plan)
                if self.kind == "m":
                    from bandwidth import marker

                    self.prepared.marker_fn = marker
            else:
                self.prepared = Lift(self.w.robot, self.w.camera, self.plan)
        except Exception as e:
            self.w.abort(str(e))
            return
        self.drops = 0
        self.publish_ms = []
        self.direct_frames = 0
        self.camera_ms = []
        self.large = []
        self.control = []
        self.kv = []
        self.pool = {}
        self.w.draw()
        self.rows = []
        self.gaps = []
        self.samples = []
        self.cpu = []
        self.gpu = []
        self.ram = []
        (self.root / "stop").unlink(missing_ok=True)
        self.proc.write((self.kind + "\n").encode())

    def begin(self):
        if self.alive:
            self.active = True
            self.t0 = time.monotonic()
            self.last_step = self.t0
            self.w.start_cycle(self.prepared)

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
            elif a and a[0] == "P":
                self.large.append(int(a[1]))
            elif a and a[0] == "POOL":
                self.pool = dict(
                    zip(
                        (
                            "leases",
                            "returned",
                            "workers_peak",
                            "gpu_peak",
                            "scratch_peak",
                            "waited",
                        ),
                        map(int, a[1:]),
                    )
                )
            elif line.startswith("DONE "):
                self.finish()
                self.index += 1
                if self.index < len(self.trials):
                    self.issue()
                else:
                    self.w.report(self.results)
            elif len(a) == 6 and a[0] == "K":
                self.kv.append(list(map(float, a[1:])))
            elif len(a) == 6 and a[0] in (
                "V",
                "S",
                "Q",
                "F",
                "Dforecast",
                "Dqwen",
                "Dyolox",
                "Dvosk",
            ):
                self.rows.append((a[0], *map(float, a[1:])))

    def finish(self):
        d = dict(
            self.score,
            pool=self.pool,
            action=self.plan,
            publish_p99_ms=quantile(self.publish_ms),
            publish_mean_ms=mean(self.publish_ms),
            frame_drops=self.drops,
            chunks64=self.large,
            mode=self.kind,
            order=self.index,
            chunk_counts=[int(v[0]) for v in self.kv],
            ctrl_gap_p99_ms=quantile(self.control),
            ctrl_gap_max_ms=quantile(self.control, 1),
            ctrl_gaps_over_20ms=sum(v > 20 for v in self.control),
            ctrl_steps=len(self.control),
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
        if self.stress:
            for name in ["F", "Dforecast", "Dqwen", "Dyolox", "Dvosk"]:
                jobs = [r for r in self.rows if r[0] == name]
                d[name] = {
                    "n": len(jobs),
                    "mean_ms": mean([r[2] - r[1] for r in jobs]),
                    "aux": [r[4] for r in jobs],
                }
            samples = self.samples
            if len(samples) > 1:
                dt = samples[-1][0] - samples[0][0]
                d["process_cpu_cores"] = round((samples[-1][1] - samples[0][1]) / dt, 3)
                d["process_rss_sum_peak_mib"] = round(max(s[2] for s in samples), 1)
                np.savetxt(
                    self.folder / (self.tag + "-process.csv"),
                    samples,
                    delimiter=",",
                    header="monotonic,cpu_seconds,rss_sum_mib",
                )
            d["over1500"] = sum(r[2] - r[1] > 1500 for r in self.rows if r[0] == "F")
        if self.readers:
            d.update(
                readers=self.readers,
                warp_rgb=self.kind == "m" and "EDGE_BASIC_PACK" not in os.environ,
                direct_frames=self.direct_frames,
                camera_frames=len(self.camera_ms),
                camera_p99_ms=quantile(self.camera_ms),
                camera_avg_ms=mean(self.camera_ms),
                start_mono=self.t0,
                end_mono=self.t0 + self.elapsed,
            )
            np.savetxt(self.folder / (self.tag + "-camera.csv"), self.camera_ms)
        self.results[self.tag] = d
        (self.folder / (self.tag + "-gaps.csv")).write_text(
            "step,wall_interval_ms\n"
            + "".join(f"{i},{v:.5f}\n" for i, v in enumerate(self.control))
        )
        self.w.show_result(self.results)
        (self.folder / "summary.json").write_text(json.dumps(self.results, indent=2))
        (self.folder / (self.tag + "-publish.csv")).write_text(
            "publish_ms\n" + "".join(f"{v:.6f}\n" for v in self.publish_ms)
        )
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
        self.rgb.close()
        self.file.close()
        self.out.close()
        self.tmp.cleanup()
