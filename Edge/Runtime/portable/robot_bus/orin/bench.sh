set -e
source /opt/ros/humble/setup.bash
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=87 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
for m in 0 1 2 2 1 0;do timeout 15 "$1"/bus $m;done
