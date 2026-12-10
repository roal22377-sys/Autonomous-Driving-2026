'''
Head-to-head overtaking on the car (docs/H2H_PORT_DESIGN_1210.md section A, docs/H2H_CAR_1210.md): numpy port of
the ForzaETH race_stack opponent detection, tracking, Spliner and state machine (github.com/ForzaETH/race_stack,
branch ros2-humble, MIT License, Copyright (c) 2024 ForzaETH, full text in
src/f1tenth/third_party/ForzaETH_race_stack_LICENSE):

    detect.py         <- perception/perception/detect.py
    tracking.py       <- perception/perception/tracking.py
    spliner.py        <- planner/spliner/spliner/spline_planner.py (+ planner/local_planner local_planner.py)
    state_machine.py  <- state_machine/state_machine/{state_machine,transitions}.py, controller/map.py
                         (trailing_controller: replaced by the simulator's RSS cap, design B2.7)
    planner.py        glue for agent_node (H2H) + per-scan CSV log
'''
from utils.h2h.planner import H2H, H2H_DEFAULT, load_cfg, LOG_FIELDS  # noqa: F401
from utils.h2h.state_machine import trailing_speed, GB, TRAIL, OT  # noqa: F401
