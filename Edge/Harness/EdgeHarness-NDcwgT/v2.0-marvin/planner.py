from pathlib import Path
import os, sys, json, secrets, time, threading, socket, urllib.request, subprocess, ctypes as ct

SHARED = Path(__file__).resolve().parent


class Brain:
    def __init__(self):
        self.proc = None
        self.ready = False
        self.stopped = threading.Event()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.api = "http://127.0.0.1:" + str(self.port)
        self.secret = secrets.token_hex(24)
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(self, path, data=None, timeout=50):
        r = urllib.request.Request(
            self.api + path,
            data=json.dumps(data).encode() if data else None,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self.secret,
            },
        )
        with self.http.open(r, timeout=timeout) as f:
            return json.load(f)

    def start(self):
        h = Path.home()
        exe = h / "llama.cpp/build/bin/llama-server"
        model = h / "models/qwen3.5-9b-q4_k_m.gguf"
        args = [
            str(exe),
            "-m",
            str(model),
            "--host",
            "127.0.0.1",
            "--port",
            str(self.port),
            "-ngl",
            "99",
            "-np",
            "1",
            "-c",
            "2048",
            "-b",
            "256",
            "-ub",
            "128",
            "--no-webui",
            "--reasoning",
            "off",
            "--cache-ram",
            "0",
            "--log-disable",
            "--api-key",
            self.secret,
        ]
        if self.stopped.is_set():
            return
        self.proc = subprocess.Popen(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(480):
            if self.stopped.wait(0.25):
                self.stop()
                return
            if self.proc.poll() != None:
                raise RuntimeError("模型进程退出，请检查模型和内存")
            try:
                self.request("/health", timeout=0.6)
                self.ready = True
                return
            except Exception:
                pass
        self.stop()
        raise RuntimeError("模型启动超时，请重新打开")

    def plan(self, text):
        if not self.ready:
            raise RuntimeError("模型尚未就绪")
        actions = [
            "cycle",
            "open_left",
            "open_right",
            "open_both",
            "close_left",
            "close_right",
            "close_both",
            "reset",
            "clarify",
        ]
        schema = {
            "type": "object",
            "properties": {"action": {"type": "string", "enum": actions}},
            "required": ["action"],
            "additionalProperties": False,
        }
        prompt = "你控制Marvin双臂仿真，选一个动作。桌上只有一块红色方块。双手夹住、抬起并放回方块的完整演示用cycle。单独张开或合拢手指用open或close系列。复位用reset。其他任务、指定位置、单手抓取、空泛指令或不确定就用clarify。"
        out = self.request(
            "/v1/chat/completions",
            {
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": text},
                ],
                "temperature": 0,
                "max_tokens": 50,
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": "marvin", "strict": True, "schema": schema},
                },
            },
        )
        action = json.loads(out["choices"][0]["message"]["content"])["action"]
        if action not in actions or action == "clarify":
            raise ValueError("请指定抬起并放回红块、张手、握拳或复位")
        return action

    def stop(self):
        self.stopped.set()
        self.ready = False
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()


class Voice:
    def __init__(self):
        self.lib = l = ct.CDLL(str(SHARED / "vosk/libvosk.so"))
        for name, res, args in [
            ("model_new", "p", "s"),
            ("model_free", "v", "p"),
            ("recognizer_new", "p", "pf"),
            ("recognizer_free", "v", "p"),
            ("recognizer_accept_waveform", "i", "psi"),
            ("recognizer_final_result", "s", "p"),
            ("set_log_level", "v", "i"),
        ]:
            fn = getattr(l, "vosk_" + name)
            ty = {
                "s": ct.c_char_p,
                "i": ct.c_int,
                "p": ct.c_void_p,
                "f": ct.c_float,
                "v": None,
            }
            fn.argtypes = [ty[k] for k in args]
            fn.restype = ty[res]
        l.vosk_set_log_level(-1)
        self.model = l.vosk_model_new(os.fsencode(SHARED / "vosk-model-small-cn-0.22"))
        if not self.model:
            raise RuntimeError("未找到中文语音识别模型")

    def recognize(self, pcm):
        l = self.lib
        rec = l.vosk_recognizer_new(self.model, 16000.0)
        if not rec:
            raise RuntimeError("识别器创建失败")
        try:
            l.vosk_recognizer_accept_waveform(rec, pcm, len(pcm))
            return json.loads(l.vosk_recognizer_final_result(rec))["text"].replace(
                " ", ""
            )
        finally:
            l.vosk_recognizer_free(rec)

    def __del__(self):
        if getattr(self, "model", None):
            self.lib.vosk_model_free(self.model)
