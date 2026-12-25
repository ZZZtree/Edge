cd ~/portable
base="$HOME/EdgeHarness-NDcwgT/v2.2-pool"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONPATH="$PWD:$base:$base/perf:$base/sensors:$base/deps"
export LD_LIBRARY_PATH="$base/deps/mujoco:$base/vosk:/usr/local/cuda/lib64:$HOME/llama.cpp/build/bin:${LD_LIBRARY_PATH:-}"
