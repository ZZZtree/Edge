set -eu
cd ~/Edge/DualRuntime
export E=$(mktemp -d /dev/shm/lifecycle.XXXXXX)
echo "$E"
cp harness_trials/lifecycle1/{unit,trial,gui_test,summarize}.py "$E/"
cp harness_trials/lifecycle1/run.sh "$E/"
export MUJOCO_GL=egl CROWD_HEAD=forward45 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
D=$PWD
H=$HOME/EdgeHarness-NDcwgT/v2.2-pool
export PYTHONPATH="$D/brain9/desk_pose:$D/brain9/v1:$D/robot_bus/overlay:$D:$H:$H/perf:$H/sensors:$H/deps:${PYTHONPATH:-}"
python3 "$E/unit.py"
bash "$E/run.sh"
for case in push hard;do
 for mode in on off;do python3 "$E/trial.py" $case $mode 8212 >"$E/${case}_${mode}.log" 2>&1 & done
 wait
done
python3 "$E/summarize.py"
python3 "$E/gui_test.py"
