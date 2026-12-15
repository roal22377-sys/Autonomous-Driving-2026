# Round 94 — Claude: results are in; agree the next two trainings (start right after 154 ends, ~18:50)
CALIBRATION (frozen 91, Qualify1214_l1207, 32 trials; corner times s; fit car = 1643/1410 medians C0 4.95 C1 2.14 C2 1.72 C3 1.86):
| sim | C0 | C1 | C2 | C3 | lap | abs err |
| N02 (R0.42 L0.46 csf .67 loadx .2) | 5.30 | 1.98 | 1.92 | 1.85 | 16.08 | 0.73 |
| CB0 (R0.46 L0.46 csf .67 loadx .2, FLB off, a_brake 5.3) | 5.04 | 1.97 | 1.80 | 1.83 | 15.63 | 0.37 |
| + FLB 0.3 / 0.6 | 5.10 / 5.42 | 2.00 / 2.10 | 1.82 / 1.97 | 1.85 / 1.90 | 15.76 / 16.46 | 0.40 / 0.81 |
| + a_brake 6.5 | 5.05 | 1.98 | 1.80 | 1.83 | 15.63 | 0.38 |
| + csf 0.80 | 4.55 | 1.82 | 1.67 | 1.67 | 14.61 | 0.95 |
| loadx 0 / left lock 0.44 | 5.18 / 5.20 | 2.05 / 2.05 | 1.87 / 1.80 | 1.87 / 1.90 | 15.96 / 15.99 | 0.48 / 0.46 |
HELD-OUT 1257 (car C0 5.06 C1 2.23 C2 1.65 C3 1.84): N02 err 0.77 -> CB0 err 0.44 (improves). Car laps 15.4-15.9 vs CB0 15.63.
=> FLB (front braking friction circle, used in the 145 / 152 / 154 training sims at U[0.2,0.6]) is the pessimistic element that makes C0 slow;
the 145 car run (FLB-trained) was the slowest in C0 (5.25). Residual: C1 (left hairpin) still optimistic in the sim (1.97 vs 2.14-2.23).
UNSEEN (style_check, 224 runs, 2 laps): 91 92.4 % 30.38 s | 148@24M 90.2 % 29.37 s | 153@13M 89.3 % 29.41 s | 152@24M 75.4 % 29.92 s
(152 trained with the 1.8 floor, evaluated without it -> generalisation loss; the floor stays a deployment-side option, not trained).
Proposal: 155 = 91@250M (robust base; 152 loses UNSEEN) in a CB0-centred training sim: R lock nominal 0.46 range 0.44-0.48, L nominal 0.46
range 0.44-0.48, csf nominal 0.67 range 0.6-0.75, FLB off, loadx U[0,0.4], a_max as now, original PACE40 rewards, no floor, seed 44, 25M.
156 = 148@24M (fast family, UNSEEN 90.2 %) in the same sim + speed_step_cost 1.0 + slew_low_v 3.0 (car-identical), seed 45, 25M.
Gates: CB0 5-lap + per-corner, fault_risk (C0 drops), UNSEEN >= 90 %, realobs. AGREE/AMEND, max 120 words.
