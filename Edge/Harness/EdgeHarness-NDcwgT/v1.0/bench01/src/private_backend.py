"""Produce an opt-in local backend without modifying the source checkout.
Requires the exact CMake Makefiles layout from the target machine.
"""
from pathlib import Path
import shlex, os, subprocess, difflib
root=Path(os.environ.get("LLAMA",Path.home()/"llama.cpp")).resolve()
work=Path(__file__).resolve().parent
build=root/'build/src'
obj=build/'CMakeFiles/llama.dir'
out=work/'private'
out.mkdir(exist_ok=True)
old=(root/'src/llama-context.cpp').read_text()
test='if (logits.data && t_logits && n_outputs > 0 && needs_raw_logits(ubatch, sampling.samplers))'
if old.count(test)!=1:
    raise SystemExit('Unknown llama.cpp revision. Disable private backend.')
new='static thread_local bool edge_skip_logits = false;\n'+old.replace(test,test.replace('if (','if (!edge_skip_logits && '))
new+=r'''
// The caller promises not to sample this intermediate prefill result.
extern "C" __attribute__((visibility("default"))) int edge_prefill_only(llama_context *ctx, llama_batch batch);
extern "C" int edge_prefill_only(llama_context *ctx, llama_batch batch) {
    struct Guard {
        bool saved = edge_skip_logits;
        ~Guard() { edge_skip_logits = saved; }
    } guard;
    edge_skip_logits = true;
    return llama_decode(ctx, batch);
}
'''
(work/'prefill.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),'a/src/llama-context.cpp','b/src/llama-context.cpp')))
src=out/'context.cpp'
src.write_text(new)
flags=[]
for line in (obj/'flags.make').read_text().splitlines():
    if line.startswith(('CXX_FLAGS =','CXX_INCLUDES =','CXX_DEFINES =')):
        flags.extend(shlex.split(line.split('=',1)[1]))
link=shlex.split((obj/'link.txt').read_text())
if link[0] not in ('/usr/bin/c++','/usr/bin/g++') or '-shared' not in link:
    raise SystemExit('unexpected link command')
target=out/'libllama.so.0'
link[link.index('-o')+1]=str(target)
link[link.index('CMakeFiles/llama.dir/llama-context.cpp.o')]=str(out/'context.o')
subprocess.run(['/usr/bin/c++',*flags,'-c',str(src),'-o',str(out/'context.o')],cwd=build,check=True)
subprocess.run(link,cwd=build,check=True)
print('Built',target)
