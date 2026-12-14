# Round 30 — Claude: consolidated problem list + overnight plan for the best qualifier (user: hairpin loss is large, low-speed
stability is poor, judder; plan training to fix it, hand to the 5090). Qualifying Tue 15:30; 5090 until 13:00; car tests morning.
## Problems (car, new map Qualify1214, 12/14 night)
1. Hairpin loss: 91 run 2103 per lap +2.49 s in hairpin cores vs plan; split at the min point: entry +0.50, EXIT +1.53 s (same
   model in the sim: exit +0.38) -> ~1.15 s/lap sim-to-real exit gap. Car apex state: off-line up to 0.2 m, heading ~13 deg late,
   1.0-1.6 m/s, full lock held (C0 3.7 s/lap at lock), slow command ramp (policy, r19: wheel speed follows commands).
2. Low-speed instability: VESC ABS over-current ~1 % of low-speed full-lock decelerations (8+ faults tonight, -130..-190 A,
   duty -0.95); models that brake harder / deeper in hairpins fault more (221, 133: 2 each; 91 on the new map: 0 in 2 runs).
   Judder = low-speed creep with small command changes at full lock. Penalty on braking-at-lock rejected (r29: not
   discriminative).
3. Braking not learned: braking from top speed sim 2.4-2.8, car 3.4-3.7 m/s^2 (capability 5.3-5.7); onset 1.5-2 m early at C0/C1.
   221 (plan 5.0) asked 4.1 on the car (partial transfer).
4. Selection: the sim 5-lap pace did NOT predict the car (132 "2 s faster" -> slower; 221 "-3.7 s" -> not better over 5 laps).
   The real-observation car gate (realobs14 on runs 2103 / 2110) predicted the direction (132, 133, 221 worse in C0/C1).
## Candidates now
- 91g_b9_q14: car 15.27-15.45 s, 0 faults (qualifier #1).
- **135@50M** (Qualify1214 specialist from 91, real wall variants, left-only loadx U[0.4,1.0], plan 5.5): FIRST to pass the strict
  gate on both runs (2103 C0/C1/C3 1.47/1.10/0.70 vs 91 1.29/0.98/0.67; 2110 0.67/0.93/0.63 vs 0.65/0.87/0.59); 75M fails C1.
  Completion gates running. Not yet on the car.
- 5090: 221@100M (specialist from 204, plan 5.0) car: first lap 15.13, then slower, 2 faults, C0/C1 worse than 91.
## Running / queued
- ours: 135 (ends ~23:45), then 136 = 135 + E4 car-derived hairpin starts (5 %, run 2103 apex states).
- 5090: 230 (135 with loadx 1.0), 231 (E1: speed exploration -2.6 -> -3.2), E4 on its specialist, 222/223 (221 line).
## Question
Rank the overnight plan for the 5090 (2-3 GPU slots, ~13 h) and ours (1 slot) to maximise the chance of a qualifier that beats 91
on the car in the morning: which recipes / starting checkpoints / checkpoint ages, what to stop, what to add (e.g. 135 seeds,
135 + E4, 135 + E1, shorter runs with 25M checkpoints since 75M degraded), and the morning protocol (gate -> 2-3 car A/B slots).
AGREE / OBJECT with my implied direction "specialists from 91 + E4 + E1, judge by the car gate at 25-50M". Max 350 words.
