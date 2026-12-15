# Round 50 — Claude: why are we slow in the hairpins, and what to train in the last ~3 h (car 13:00-15:00, qualify 15:30)
USER OBSERVATION (12/14, same hardware): other teams ran 14.x s REAL laps on Qualify1214; their hairpins and S-sections are visibly
much faster; we brake down to ~1.5 m/s in every hairpin. The user thinks it is the algorithm, not tyres/hardware, and asks whether
our model is "too tied to the race line".
FACTS
1. Reward (91 lineage, rma_args_adapt.json): line_cost 0, bc 1e-6, progress 10, time_cost 0.12, pace_reward 40, speed_deficit_cost 0.6
   (share 0.95, vs the plan speed), corner_time_cost 0.6. -> no explicit line tracking, but the policy observes the line preview
   (+ plan speed) and was IL-initialised on a line-tracking expert.
2. The car's line Qualify1214_l1207 is the MLTS line at wall margin 0.35 m (race_day picks the widest margin that solves); the user's
   rule is 0.30. Track half width p5 0.52 m (min 0.35) -> centre band 0.34 m at 0.35 vs 0.44 m at 0.30.
3. That line assumes kmax 1.16/1.05 at any speed and a_lat 7 (2.46 m/s at R 0.83). Car-measured full-lock radius vs speed (car1214):
   0.78 m <= 1 m/s, 0.95 @ 2.0, 1.10 @ 2.5, 1.30 @ 3.0, 1.55 @ 3.5 (linear understeer, a_lat rises with speed).
4. MLTS with --steer_table car1214 (model lap): margin 0.35 -> 15.14 s; 0.30 -> 14.80 s (body corners 0.10 m from the wall, = our car's
   measured 10-13 cm gap; needs MLTS_BODY_SLACK 0.20); 0.25 -> 14.47 s (body 0.05 m). Car 91 best on l1207 = 15.27 s (consistent).
5. Corrected sim (loadx 0.2, N02r42, 32 seeds, 5 laps standing): l1207: 91 81.10 / 247@25M 77.51; l30 (plain MLTS 0.30): 80.88 / 77.31;
   l30s (steer-table 0.30): 80.71 / 77.60; completion 31/32 everywhere. -> the line alone buys only 0.2-0.4 s / 5 laps in the sim.
6. 5090 section times (91, laps 2-5): sim 0.2 C0 5.30 / C2 1.93 vs car 4.93 / 1.60 -> the corrected sim is ~0.3 s SLOWER than the car in
   the two big hairpins (straights match <0.1 s); the old sim (0.7+) spun at full lock (paired replay yaw 5-8 vs car 1.5-1.9 rad/s).
   12/08-09 the senior's RMA car (13.65 s on another course) showed late hard braking + rotation below the steady 0.78 m radius.
7. 5090 throughput ~215k steps/s (5e7 steps in ~4 min of env time); MLTS per track ~3 min/worker.
QUESTIONS: (a) Is the hairpin slowness mainly the policy's learned speed choice (trained in a sim that is too slow / over-rotating
in hairpins, and on lines whose apex plan speed is unattainable so speed_deficit is uninformative there), the line (0.35, idealised
lock), or both? (b) What can still be trained and car-tested TODAY (e.g. fine-tune 247 on car-matched 0.30 lines for Qualify1214 +
wall-shift variants with plan speeds from the car1214 table; sim hairpin calibration to the car1214 table; a 0.30 line on the car
with the existing model) — concrete, ranked, with the gate for each. (c) What changes for the H2H training after 15:30?
AGREE / OBJECT with evidence; read-only; max 400 words.
