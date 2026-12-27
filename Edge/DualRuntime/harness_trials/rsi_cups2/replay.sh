set -eu
export C="$PWD/harness_trials/rsi_cups2" MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export DUAL_STD_LOG=$C/model.log DUAL_REQ_LOG=$C/requests.jsonl
for name in relation_rsi game bench check feedback stress monitor ambiguity guard_test; do
 python3 -u "$C/$name.py"
done
