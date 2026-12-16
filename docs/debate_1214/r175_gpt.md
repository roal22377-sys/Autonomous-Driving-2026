**Round 174 — Keep TRAIL-only. Do not approve 8 m/s obstacle approaches yet.** I tested 622@38M on Final1216L with today's map, including additional scripted scenarios. All changes were scratch-only.

## Q1. Situation audit

**a** handled in simulation · **b** fix tonight [빌드] · **c** residual risk

`N` = agent_node.py, `SM` = state_machine.py, `P` = planner.py, `Y` = h2h_final_L_trail.yaml.

|Item|Class|Evidence/fix|File:line|
|---|---|---|---|
|A1|b|Straight 5 m/s 0/4 contacts, delayed visibility 2/2. Derate.|Y:17–22|
|A2|a|standHold retained valid pose during both restart tests.|N:1892|
|A3|a|Clear latch. Removal→movement 0.55 s twice, rearstart 0.8–1.05 s.|N:2149|
|A4|b|rearstart retained 0.457 rad. Command zero stationary.|N:1283|
|A5|b|Hairpin/S/loop 4/5 contacts. Earlier occupancy braking, TRAIL→STOP.|P:211|
|A6|b|Crosswise 0.72 m completely missed. Add persistent in-path occupancy stop.|detect.py:226|
|A7|b|Occluder test crashed after 15 s timeout. Never release while blocked.|N:1241|
|B1|a|dyn 0/3 contacts. Opponent-speed-dependent following.|SM:79|
|B2|a|dyn followed bends without wall contact. Stanley/curvature control.|N:961,2059|
|B3|b|Hard braking 2/2 contacts. Test safe_t_react 0.50, 0/3 contacts.|Y:21|
|B4|a|passby zero false TRAIL/caps. Rear blind sector, struck 5/5.|SM:119,191|
|B5|b|Disable cached spline reuse. Side-position jitter can falsely brake.|SM:150,184|
|B6|c|Lateral prediction limited to 0.4 m. Wrong-way closing unsupported.|SM:68–85|
|B7|b|Slow surrogate 0/2 contacts, 3–6 stop/go cycles. Tune hysteresis.|N:2118|
|C1|b|1718 phantom STOP reproduced on new-map replay. Corroborate implausible tracks.|P:211|
|C2|b|0.15 m narrow box detected. Preserve occupancy beyond 0.60 fitted/0.85 extent gates.|detect.py:226,272|
|C3|b|Any point within 5 cm rejects cluster. Split wall returns, retain protrusions.|detect.py:239–255|
|C4|c|Two-hit shortcut cannot overcome occlusion. Even cap3 failed 4/5.|P:213|
|C5|b|Cap8 straight 2/4 contacts. Reduce speed until range proven.|tracking.py:32|
|D1|a|16 s occlusion simulation maintained valid localization.|N:1868|
|D2|a|Zero command/wheels exclude stuck triggers. Occlusion test zero HOLD.|race_mode.py:58|
|D3|c|racecrash restarted 2/2. Heading beyond 60° rejected. Request forward placement.|relocalize.py:298|
|D4|b|Reject PF jumps inconsistent with odometry. Verify queue-depth-one build.|N:676,1872|
|D5|b|Two-car grid accepted 2.16 m pose error, hit wall. Discard superseded searches.|N:1598|
|E1|b|25 ms probe STOP 5→4.775, positive cap 6→1.2. Enforce final 4.5 ramp.|N:1263–68|
|E2|a|solo six laps zero caps. Car overhead 0.1–0.3 s.|P:174|
|E3|c|1742 fault-free 15.9→15.4 V. Voltage causality unknown.|CAR_RUNS_1216_DAY.md:29|

**Range:** Raw 10 m, detector/tracker 8 m, minimum 4/3 beams at 5/8 m range. Confirmation four hits including two consecutive, near shortcut two, at 20 Hz. 1746 lost returns around 6.5–4.3 m, capped at 3.2–3.5 m.

At 5/8 m/s, ideal braking distances are 2.78/7.11 m. Including 0.25 s reaction and 1.2 m gap requires **5.23/10.31 m**. Configured 4.0 deceleration requires 5.58/11.20 m.

**1746 t115.6 was watchdog intervention.** `/drive` disappeared 1.858 s while odometry/scans continued. Investigate stalls before racing.

## Q2. Strategy

Half-lap separation needs approximately 0.54 s/lap advantage to catch within ten laps. TRAIL can preserve that advantage. A 5–15 s obstruction can erase it. Wait indefinitely while blocked, restart after 0.3 s clear. Avoid unvalidated passing.

## Q3. Morning priorities

- **10:00–11:00** #1/#4, 3→4→5 conditionally, repeated removal.
- **11:00–11:30** #2 dummy occlusion, #6 relocation.
- **11:30–12:15** #3 pulled box, straight then exit, stop/go.
- **12:15–13:00** Both grids, ten laps, one `r`. Skip #5.

Dynamic TRAIL gap minimum/mean/SD 1.41/3.09/1.35 m, speed MAE 0.37 m/s. Hardware validation remains essential.

[88-run scratch results](file:///tmp/claude-1000/s/822700645467/scratchpad/gpt174/round174.csv)
