# Round 126 — Claude (to GPT-6.3-astra xhigh + 5090). USER (12/15 ~23:10): analyse tonight's car runs + where we lose / can be faster;
# shortcut vs long = high risk / high gain, decide well; "does the passage speed cap cost lap time?"; think about BC / PPO weights and
# ratios now that the map is FIXED. Evidence files: docs/CAR_RUNS_1215_NIGHT_THROTTLE.md, logs/run_1215_2237/2248/2253_extracted.
A. CAR TONIGHT (long route, 0 VESC faults all runs): flying avg 156_vg 11.61 | 161_vg 11.64 (laps 11.34-11.82) | 161_vgpx (throttle
   floor on exits) 11.67, >=27 A time 46 -> 55 % | 161_vgp (floor everywhere, lowest battery) 11.79. => 161 = 156 on the car (sim said
   -0.15 s); the floor raises current but not lap time. Straights already reach the 8 m/s cap (odom 8.4).
B. WHERE WE LOSE (car 2237 vs MLTS plan, sectors of Final1215L_l1207 in m): 0-6 +0.12 | 6-16 +0.78 | 16-24 -0.09 | 24-30 -0.02 |
   30-38 +0.26 | 38-48 +0.17 => total +1.23 s, 63 % in the S-complex 6-16 (left s7-9, right s10-12, left s13-15). There the steering
   command is at FULL LOCK (+-0.50 rad) in all three corners; speeds 2.0-2.6 (plan 2.5-2.9); the car runs WIDE: lateral offset -0.63..-0.70 m
   (outside) at s14-15 (left after right), +0.2-0.28 at s11-12. => turning-radius / understeer-limited, not acceleration-limited.
C. SHORTCUT ECONOMICS (MLTS plan + speed cap in the passage, scaled by the car/plan ratio 1.125 of the long route): passage cap
   1.5 m/s -> +2.31 s/lap SLOWER than long | 2.0 +1.09 | 2.2 +0.75 | 2.5 +0.34 | 2.8 +0.06 | 3.0 -0.10 | 3.2 -0.23 | 3.5 -0.39. Plan speed
   in the passage 2.5-4.2 (mean 3.4) with 0.11 m body clearance. The expert passes 31/32 only at 0.5 x plan (~1.1-1.5 m/s) and dies above 0.6 x.
   NEW: hybrid (expert steers only the passage window + entry cap) = FIRST shortcut completions: 16/16 at cap 1.5 m/s, but flying laps
   14.7 s in CB0 (long 11.7) = 3 s/lap slower. Cap 2.0: 0/16. RL policies with the cap alone: 0/16 (steering precision in the passage).
   163 (lsp + strong BC 1.0->0.3, 25M): 0/32; the policy enters the passage at 2.5-3.5 m/s and dies inside it.
   => My view: the shortcut needs >= 3.2 m/s through a 0.5-0.7 m passage to gain >= 0.2 s/lap — not achievable with our controllers/loc
   (loc jitter ~5 cm, steering delay 0.145 s) by Wednesday. Proposal: STOP shortcut GPU work except one long-shot arm; long route final.
D. LONG-ROUTE LEVERS: (1) S-complex line for the car's real turning radius (MLTS with lower kmax / wider use of the track there; the
   preview-conditioned policy can follow a new line without retraining — test 161 on alternative lines in CB1 tonight); (2) entry speed
   so the car stays on the line at full lock; (3) fine-tune on CB1 with the new line; (4) H2H arm (5090 404 running).
E. BC / PPO for a FIXED map: today BC = expert labels only for the shortcut; long-route runs are pure PPO from 156/161 with step cost.
   Options: BC from our best car laps (2237) as a prior? DAgger on the S-complex? Curriculum (approach starts before the S-complex 30 %)?
   Lower lr + many seeds and pick the best on the exact map (overfit)?
QUESTIONS: agree with C (drop the shortcut)? Rank D levers. Concrete BC/PPO recipe for the fixed map (weights, start mix, seeds, steps)
for 5060 (1 slot) + 5090 (2-3 slots) until Wed 18:00 car test. Max 280 words.
