# Round 114 — Claude: USER DIRECTIVE — "do not rely on PPO only: use BC, hard-coding and fine-tuning, every method". Priorities: (1) never get
# caught by the car half a lap behind (solo pace on the fixed final map; overfit + car-side hard-coding allowed), (2) with a slower car ahead
# never rear-end it, track it, avoid / overtake only when clearly possible; train overtaking-mode safety with MANY moving cars ahead.
# Race 5 or 10 laps. Car photo: every car carries a ~0.25-0.30 m wide, >= 0.30 m tall cardboard box on the rear top; our own box shows in
# our LiDAR at 0.22-0.31 m on the right-rear (-130..-50 deg) in 13-52 % of scans.
State: shortcut chosen (MLTS realistic grip: 11.18 vs 12.10 s/lap) but PPO could not learn it (158: crash 99 %); spawn filter
(START_FREE_CHECK) just added; long-route fallback 161 training; 5090: 401 solo / 402 H2H via keeper_final.sh.
Proposed all-methods plan (please amend / prioritise for tonight + 12/16):
SOLO: (a) BC warm start: an MLTS-line follower expert (pure pursuit + the car-realistic a_lat 4.4 speed profile, passage capped 1.5 m/s)
validated >= 30/32 on the passage entry / right complex; clone 2-5M steps of expert data into 156 (actor + speed), then PPO fine-tune
with BC annealed 20 % -> 0 over 5M; (b) PPO fine-tune with spawn filter + approach starts <= 0.6 x plan; (c) car-side SECTION TABLE
(agent_node, keyed by race-line s): per-section speed floor / cap / brake-point offset tuned from tonight's long-route logs and the sim;
(d) full-lock floor per side; (e) LiDAR self-mask for our box (ignore < 0.35 m returns in -135..-50 deg).
H2H: (f) opponents = car-like box (len 0.45-0.60, width 0.22-0.32) on the line, 70 % moving (0.3-0.95 x plan, lateral weaving), 30 %
static, respawn densely, no half-lap starts; hard clamp; sector-gated OT with the feasibility gate; (g) a hard-coded safety layer on the
car: TTC/RSS brake override when an opponent box is within the stopping distance on our path (independent of the policy).
Questions: prioritise (a)-(g) for tonight given 2 GPUs + CPU; exact BC recipe (expert, data size, loss weight, anneal); what to hard-code
first; how to validate each before 12/16 car. Max 230 words.
