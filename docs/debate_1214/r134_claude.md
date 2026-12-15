# Round 134 — USER: "corners and hairpins are still far too slow — that is the most urgent problem (qualifying was lost there too). Maybe
# our model of the car's physical limits is too conservative and we are not driving at the hardware maximum. Hard-coding / hard
# fine-tuning? A minimum speed? Or is our corner-exit acceleration the bad part?" Decide with evidence; plan car tests for Wed.
CAR TONIGHT: 407_vg best flying 11.51 s (161_vg same session 11.81, S-complex 4.27 vs 4.55 s). No-guard 161: 11.77 vs 11.81, 0 faults.
Throttle floor: no lap gain (straights already at the 8 m/s cap). CB1 sim reproduces the car (156 11.62 vs 11.61).
PER-CORNER (path-curvature a_lat from smoothed loc, 3 runs 2345/2348/2140; s along Final1215L_l1207):
 S1 left s7-9.5:  full lock 80-84 %, wide 0.0 m, a_lat p50 4.4-5.2 / p90 6.7-7.3, v_min 1.45-1.53 (plan apex 2.46)
 S2 right s10-12.5: full lock 75-80 %, wide +0.26-0.38 m, a_lat p50 5.4-5.9 / p90 7.6-8.3, v_min 1.53-1.91 (plan 2.58)
 S3 left s13-15.5 (right->left reversal): full lock ~80 %, WIDE +0.74-0.98 m, a_lat p50 3.9-4.5, v_min 1.22-1.43 (plan 2.45)
 loop left s30-38: NO full lock, wide 0.1 m, a_lat p50 5.6-5.7 / p90 7.7-8.5, v_min p5 2.5-2.7 (plan min 4.19)
 last left s38-44: no full lock, wide 0.2-0.3, a_lat p50 4.4-4.9 / p90 8.0-8.5, v_min 2.8-3.4 (plan 4.21)
 Sector loss vs MLTS plan (a_lat 7): S-complex +0.7, loop +0.26, last +0.17 s/lap. Car-grip MLTS laps: a_lat 4.4 12.22 s, 5.5 11.23 s.
 Earlier: full-lock speed floor >= 2.2 m/s in sim -> 0/32 (outer wall); 1.8 helped (qualifier). Steering = servo, delay 0.145 s.
HYPOTHESES: (H1) hairpins (S1/S2/S3) are STEERING-LOCK limited (full lock, radius grows with speed) -> faster only via a wider line
(k95 car run crashed by a VESC USB drop, no data), faster/earlier steering reversal S2->S3, or rotation (trail-braking yaw; the senior's
13.65 s qualifier laps showed it; sim rear friction circle fc_b 0.4). (H2) loop + last corner (no lock, a_lat p90 ~8 demonstrated)
have GRIP MARGIN -> the policy/sim is conservative there (CB1 csf 0.75 is lap-time fitted, maybe pessimistic at moderate steer).
PROPOSED (debate, amend, rank): (a) car A/B "section speed floor" in the loop + last corner only (cmd >= plan x 0.85-0.9 while
|steer| < 0.6, braking-aware; the throttle-floor code with push_sectors '30:44' and push_scale 0.85-0.95); (b) fine-tune 407 in a
HIGHER-GRIP sim (csf 0.85-0.95 at moderate steer, keep the full-lock behaviour) and car-test it; (c) k95 line re-run; (d) S2->S3
reversal: earlier steering transition (hard-code a steering-rate feedforward at the reversal?) or train with exact servo rate;
(e) rotation (trail braking) — realistic by Thursday? Which give the most lap time for the least risk? Max 300 words.
