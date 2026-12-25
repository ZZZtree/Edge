"""Export a fixed Marvin state for deterministic CPU load replays."""

from pathlib import Path
import sys
from adaptive import TableRobot
from marvin import mj, np

out = Path(sys.argv[1])
robot = TableRobot()
robot.scene_id = 1
robot.reset()
mj.mj_saveModel(robot.m, str(out / "scene.mjb"))
np.concatenate((robot.d.qpos, robot.d.qvel, robot.d.ctrl)).astype("float64").tofile(
    out / "robot.bin"
)
