# Run from Edge/DualRuntime, in same Orin Python environment
set -eu
export C=$PWD/harness_trials/cups1
export MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 "$C/game.py"
bash "$C/go.sh"
bash "$C/more.sh"
python3 "$C/score.py"
python3 "$C/scoremore.py"
python3 "$C/merge.py"
