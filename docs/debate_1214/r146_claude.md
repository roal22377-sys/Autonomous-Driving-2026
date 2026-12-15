# Round 146 — H2H TRAILING crashes at moderate speed (real-stack closed loop, tools/agent_sim_h2h.py --scenario dyn, 10 runs each).
Race config = agent_preview_race180g/181g_finL_vgm_h2h.yaml (trail only, light detection, detection thread, Stanley < 2.5 kinematic,
keep_guard, stop/go hysteresis, cap fall 3.5, no encounter). Results (wall / 10, contacts always 0):
 seed 11: 407+404enc+Stanley2.0 0; 407 noenc 2; 171 noenc Stanley2.5 1.      seed 12: 171 Stanley2.5 (kinematic) 2; measured-yaw 6; +404enc 8.
 seed 13: 171 race config 1.      seed 14 (hard): 171 4; 180 threaded 8; 180 inline 5; 180+404enc 6; 180+413enc 7;
 180 + Stanley in ALL TRAIL states (measured yaw > 2.5 + linkage inversion): 10 (cap 8) / 9 (cap 4).   Stanley < 3.0 (seed 12): 9.
Crash spots: s 16.2-17.4 (S-complex exit, left), s 31.8-32.1 (left loop entry), s 7.9-8.2 (S1 left), all while TRAILING a slow leader
(dyn: leader 0.6-0.85 x plan, half the runs start half a lap apart). Solo the same models never crash there. GPU sim: the H2H-trained
policies (404/411/413) pass the 0.6-0.9x probe (wall 0-2/32) but the SLOW probe (0.4-0.6x) needs the expert rule (16/16 -> 2/16 at 2.5).
Hypotheses: (a) the hard cap makes the car slower than the policy 'expects' in a corner -> its steering is tuned for a faster car ->
cuts inside (inner wall) or the cap drops mid-corner -> braking in the corner -> understeer at exit (S-exit outer wall); (b) tracking noise
-> cap oscillation in corners; (c) Stanley at > 2.5 m/s from noisy PF yaw rate is unusable (seen).
ASK (<= 250 words): the most reliable fix for tomorrow given ~1 day: e.g. cornering-aware cap (never reduce the cap inside high-curvature
sections unless the RSS gap is violated: hold the corner entry speed and brake on the straights), larger trailing gap (safe_gap 2.0) so
the cap is smoother, feed the cap into the policy's preview speeds (does the car do this?), let the 5090 train the race policy itself
with the hard cap + trail_expert_below so it learns capped cornering, or simply accept (trailing is rare in a half-lap-start race)?
