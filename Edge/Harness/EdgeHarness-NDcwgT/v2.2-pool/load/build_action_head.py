"""Relink two llama.cpp objects in an isolated experiment directory; never edit the installed tree."""

from pathlib import Path
import shlex, subprocess, os

root = Path(os.environ.get("LLAMA_SRC", Path.home() / "llama.cpp")).resolve()
build = root / "build/src"
out = Path(__file__).resolve().parents[1] / "runs/action_head"
out.mkdir(exist_ok=True, parents=True)
cm = build / "CMakeFiles/llama.dir"
flags = []
for line in (cm / "flags.make").read_text().splitlines():
    if line.startswith(("CXX_DEFINES =", "CXX_INCLUDES =", "CXX_FLAGS =")):
        flags.extend(shlex.split(line.split("=", 1)[1]))
link = shlex.split((cm / "link.txt").read_text())
assert Path(link[0]).name in ("c++", "g++") and "-shared" in link
link[link.index("-o") + 1] = str(out / "libllama.so.0")


def compile_one(name, old, new, header):
    src = (root / "src" / name).read_text()
    if src.count(old) != 1:
        raise RuntimeError("Unsupported llama.cpp source for " + name)
    tmp = out / Path(name).name
    tmp.write_text(header + "\n" + src.replace(old, new))
    obj = str(tmp) + ".o"
    subprocess.run(
        [link[0], *flags, "-I" + str(root / "src/models"), "-c", str(tmp), "-o", obj],
        cwd=build,
        check=True,
    )
    link[link.index("CMakeFiles/llama.dir/" + name + ".o")] = obj


compile_one(
    "models/qwen35.cpp",
    'cur = build_lora_mm(model.output, cur, model.output_s);\n\n    cb(cur, "result_output", -1);',
    """// Only the closed A/B classification batch. All single-step text
    // generation, state-only batches and unrelated graphs keep normal semantics.
    if (edge_ab_active && ubatch.n_tokens == 32 && cur->ne[1] == 1) {
        GGML_ASSERT(model.output->ne[1] == 248320 && model.output_s == nullptr);
        auto * two = ggml_view_2d(ctx0, model.output, model.output->ne[0], 2,
                                   model.output->nb[1], 32 * model.output->nb[1]);
        cur = ggml_mul_mat(ctx0, two, cur);
    } else {
        cur = build_lora_mm(model.output, cur, model.output_s);
    }

    cb(cur, "result_output", -1);""",
    "extern bool edge_ab_active;",
)
compile_one(
    "llama-context.cpp",
    "ggml_backend_tensor_get_async(backend_res, t_logits, logits_out, 0, n_outputs*n_vocab*sizeof(float));",
    """if (t_logits->ne[0] == 2 && n_vocab == 248320) {
                    GGML_ASSERT(edge_ab_active && n_outputs == 1 && ubatch.n_tokens == 32);
                    // All other entries must be treated as illegal by the caller.
                    std::fill_n(logits_out, n_vocab, -std::numeric_limits<float>::infinity());
                    ggml_backend_tensor_get_async(backend_res, t_logits, logits_out+32, 0, 2*sizeof(float));
                    ++edge_ab_calls;
                } else {
                    GGML_ASSERT(t_logits->ne[0] == n_vocab);
                    ggml_backend_tensor_get_async(backend_res, t_logits, logits_out, 0, n_outputs*n_vocab*sizeof(float));
                }""",
    """#include <limits>
#include <algorithm>
bool edge_ab_active = false;
static unsigned edge_ab_calls = 0;
extern "C" unsigned edge_ab_select(int);
extern "C" unsigned edge_ab_select(int mode) {
    if (mode >= 0) edge_ab_active = mode != 0;
    return edge_ab_calls;
}""",
)
subprocess.run(link, cwd=build, check=True)
print("Built", out / "libllama.so.0")
