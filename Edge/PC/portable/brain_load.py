"""Three fixed RGB captures, six slots. One owner per lane, immutable until YOLOX returns."""

from pathlib import Path
import os, sys, time, json, wave, threading
from concurrent.futures import ThreadPoolExecutor
import numpy as np

p = Path.home() / "portable/results/brain3load"
os.environ["REQUEST_LOG"] = "brain3load/native.jsonl"
from edgeharness import backend as e
from adapter import Lane, Side, wait, ns
from contextlib import contextmanager


class Slots:
    def __init__(self, x):
        self.lib = x.lib
        self.lease = x.lease
        self.x = x
        self.curr = [None] * 3
        self.seq = [0] * 3

    def publish(self, c, fill):
        assert 0 <= c < 3
        with self.x.slotlock:
            i = 2 * c + self.seq[c] % 2
            if self.x.refs[i]:
                return False
            self.x.refs[i] = -1
        try:
            fill(self.x.buffers[i])
        finally:
            with self.x.slotlock:
                self.x.refs[i] = 0
        self.seq[c] += 1
        self.curr[c] = (i, self.seq[c], ns())
        return True

    @contextmanager
    def read(self, c):
        i, s, t = self.curr[c]
        with self.x.slotlock:
            self.x.refs[i] += 1
        try:
            v = self.x.buffers[i].view()
            v.flags.writeable = False
            yield i, v, (s, t)
        finally:
            with self.x.slotlock:
                self.x.refs[i] -= 1


frames = np.load(p / "rgb.npy")
v = Lane(Side(Slots(e.x), "yolox", frames), [])
a = Lane(Side(e.x, "vosk", None), [])


def audio(i, t=0):
    with wave.open(str(p / f"s{i}.wav"), "rb") as w:
        assert w.getframerate() == 16000 and w.getnchannels() == 1
        data = w.readframes(w.getnframes()) + bytes(16000)
    a.x.packets = [data[j : j + 1280] for j in range(0, len(data), 1280)] + [b""]
    a.x.reset_voice()
    results = []
    for j in range(len(a.x.packets)):
        due = t + j * 40000000 if t else ns()
        wait(due)
        z = a.result(a.issue(j, due, ()))
        if z:
            results.append(z)
    return "".join(results).replace(" ", "")


def vision(t, mode):
    frames = []
    skips = 0
    for j in range(60):
        due = t + j * 33333333
        wait(due)
        if ns() - due >= 33333333:
            skips += 3
            continue
        for cam in range(3):
            r = v.result(v.issue(j, due, (cam, mode, 3)))
            assert len(set(r)) == 1
            frames.append([cam, j, (ns() - due) / 1e6, r[0][0]])
    return frames, skips


try:
    for cam in range(3):
        v.result(v.issue(0, ns(), (cam, "M", 3)))
    commands = [audio(i) for i in range(6)]
    print(commands, flush=True)
    (p / "asr.json").write_text(json.dumps(commands))
    samples = json.loads((p / "prompt.json").read_text())
    sample = samples[0]

    def ask(i):
        return e.ask(22, i, sample["system"], sample["user"], sample["grammar"], None)

    ask(0)
    with (p / "load.jsonl").open("w") as f, ThreadPoolExecutor(2) as pool:
        modes = (
            [("M", 16), ("M", 64), ("M", 256), ("I", 64)]
            if len(samples) == 1
            else [("M", 64), ("M", 64), ("M", 256), ("M", 256)]
        )
        for i, (mode, cap) in enumerate(modes + modes[::-1] + modes[1:] + modes[:1]):
            compact = int(len(samples) > 1 and i in (1, 3, 4, 6, 8, 10))
            sample = samples[compact]
            e.x.lib.select44(1 + (cap << 8))
            t = ns() + 100000000
            visual = pool.submit(vision, t, mode)
            voice = pool.submit(audio, 0, t)
            wait(t)
            o = ask(i + 1)
            ms = (ns() - t) / 1e6
            ff, skip = visual.result()
            assert len(ff) + skip == 180
            r = dict(
                idx=i,
                compact=compact,
                mode=mode,
                cap=cap,
                ms=ms,
                raw=o,
                frames=ff,
                skipped=skip,
                speech=voice.result(),
                rss_kib=int(
                    Path("/proc/self/status").read_text().split("VmRSS:")[1].split()[0]
                ),
            )
            print(json.dumps(r), file=f, flush=True)
            print(i, mode, cap, ms, skip, flush=True)
finally:
    a.close()
    v.close()
    e.x.lib.init_speech(0)
    e.f.close()
    e.s.close()
    e.x.close()
