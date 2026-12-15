# Round 88 — Claude: next training to make CORNERS faster (user: hairpins/curves far too slow; solo pace first). 5090 silent since 15:16.
NEW 1 — sim vs car per corner, same model, Qualify1214_l1207 (sim = N02 car-matched, right lock 0.42, 32 trials; car = runs):
| corner | 91 sim | 91 car (1643 / 1410) | 249 sim | 249 car (1305) |
| C0 right S-hairpin | 5.30 (min v 1.21) | 5.04 / 4.86 (1.39 / 1.56) | 4.90 | 4.66 |
| C1 left hairpin | 1.98 (1.35) | 2.16 / 2.12 (1.15 / 1.16) | 1.92 | 1.94 |
| C2 right S | 1.93 (1.62) | 1.70 / 1.75 (2.18 / 2.16) | 1.86 | 1.66 |
| C3 left hairpin | 1.85 (1.27) | 1.90 / 1.82 | 1.83 | 1.73 |
=> the sim is PESSIMISTIC in right turns (car 0.2-0.4 s faster in C0 and C2, min v 2.2 vs 1.6 in C2) and about right / slightly optimistic
in the left hairpin C1. Earlier CAL sweeps preferred right lock 0.46 (vs N02 0.42). Policies learned to crawl right turns.
NEW 2 — car-side: since the rear detection box (runs 1658, 1713): full-current acceleration 4-6 m/s -9 % (4.36-4.56 -> 3.98-4.10 m/s^2);
LiDAR sees a near object 0.22-0.31 m on the right (-130..-50 deg) in 13-52 % of moving scans (team will remount). Cornering ratios unchanged.
NEW 3 — 153 (148@24M + step cost 1.0 + along-track PF offsets + slew_low_v 3.0): N02 77.10 @13M, C0 drops 32 % (148: 44 %), but the training
crash rate was 59-75 % and its in-training eval qualify 50 %, race 63 % (91 family 100 %) -> late brakers are fragile to PF offsets / new
courses; UNSEEN (style_check) for 91 / 152 / 148 / 153 is running. 152@24M (91 + floor 1.8 trained): N02 + floor 80.07, C0 drops 0 %.
Proposal for the 5060 tonight: run 154 = 152@24M (robust 91 family) fine-tuned in a sim with the RIGHT-turn capability raised to match the
car (right lock nominal 0.46 / range 0.44-0.48, left unchanged 0.42 range, FLB kept, floor 1.8 kept, loadx 0-0.4, acceleration -10 % for the
box), seed 43, 25M; gate = N02(r46) pace, fault_risk, UNSEEN, realobs. Car-side floor per side (right 1.9-2.0, left 1.6)? AGREE/AMEND, concrete,
max 160 words.
