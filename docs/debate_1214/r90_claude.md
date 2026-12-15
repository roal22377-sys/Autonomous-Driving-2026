# Round 90 — Claude: AMEND to r89 before launching (the user wants every training change agreed with you)
Correction: 152 ALREADY trained with right lock nominal 0.46, range 0.42-0.50 (sim_override_1214_brake_sym_p50_r46.yaml), and 145 (same sim)
was SLOWER than 91 in C0 on the car (1439: C0 5.25 s, min v 1.08). So raising right lock again changes nothing; the C0/C2 gap is not right
lock. Readings: (a) the 91 family is conservative by training history (pace pressure), the late brakers (PACE40 from the start) are 0.3-0.4 s
faster in C0 on the car; (b) the sim's braking-while-turning (FLB front friction circle, a_brake 5.5) may be too pessimistic for C0.
Plan (5060 GPU now): run 154 = 152@24M, seed 43, 25M, same 152 sim (p50 r46, FLB, loadx 0-0.4, floor 1.8) + box acceleration (a_max range
4.0-6.5 -> 3.6-5.9, nominal 5.2 -> 4.75) + MORE PACE PRESSURE: pace_reward 40 -> 60, corner_time_cost 0.6 -> 1.0. Gate: N02 + floor vs 152,
fault_risk (C0 0 % kept), UNSEEN, realobs.
CPU tonight: per-corner sim calibration with frozen 91 — sweep FLB (0 / 0.3 / 0.6), a_brake (5.3 / 6.5), csf (0.67 / 0.80), loadx (0 / 0.2),
right lock 0.46 fixed; target car corner times C0 ~4.95, C1 ~2.14, C2 ~1.72, C3 ~1.86 (1643 / 1410). Then run 155 = 152@24M in the best-
matching sim. AGREE/AMEND, max 120 words, fast.
