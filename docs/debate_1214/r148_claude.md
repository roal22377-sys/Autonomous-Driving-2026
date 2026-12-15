# Round 148 — PRE-CAR-TEST CODE REVIEW (13:00 today). Review every change to the car code since 26ab6c43:
#   git diff 26ab6c43..HEAD -- src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py src/f1tenth/utils/h2h/
# Changes: VESC fixes (float tolerance in the cap re-enforcement, stop/go hysteresis h2h_stop_below/go_above/go_time, h2h_keep_guard,
# elapsed-time h2h_cap_fall), H2H trail steering (h2h_trail_pp_below / gains / yaw_v / link), section_floor, passage controller
# (passage_ctrl/align/alat/pre/link/lowv, scan-to-map aligned pose, measured yaw rate), h2h_detect_thread / h2h_detect_hz (detection in its
# own thread), [diag] logging, ttl_static, ot_static_anywhere, trailing_speed v_blind only for moving targets, h2h_r yaw rate.
# Race configs that will be driven: agent_preview_race181g_finL_vg.yaml, _vgm.yaml, _vgm_h2h.yaml, _vgm_h2h_cap5.yaml,
# agent_preview_race181g_finr100_a55_vg.yaml, agent_preview_race171g_finS_pc_cap3.yaml (+ cap45/cap6).
TASK: find BUGS that could crash the node, stop the car wrongly, drive into walls/obstacles, break localization, or change behaviour
when an option is OFF (defaults must equal the old behaviour). Check thread safety (detection thread vs main thread reading h2h state),
exceptions in new code paths, units (policy-normalized vs m/s vs rad), stale state across relocation/lost localization, parameter
names in the yamls vs declare_parameter. For each finding: file:line, scenario, severity, minimal fix. Max 500 words.
