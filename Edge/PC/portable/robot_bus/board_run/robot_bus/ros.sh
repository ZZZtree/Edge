source /opt/ros/humble/setup.bash
set -eo pipefail
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=87 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
build=$(mktemp -d)
cmake -S . -B "$build" >/dev/null
cmake --build "$build"
for m in 0 1 2 2 1 0;do timeout 15 "$build"/bus $m;done | tee ros.log
export LD_LIBRARY_PATH="$build:$LD_LIBRARY_PATH"
timeout 20 "$build"/play LXALH PDALXH PDALXH |tee action.log
