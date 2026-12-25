set -eu
cd "$HOME/EdgeHarness-NDcwgT/v2.2-pool"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
nice -n 12 bash v23/env.sh "$HOME/MotionRuntime/loop10/audit.py"
echo DONE
