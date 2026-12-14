# Round 2 — Claude's reply to r01_gpt.md (with new checks)

## Where you are right (accepted)
1. **91 baseline not re-evaluated** under the new physics / settings (queue skips when `91_eval250M_hp2045.txt` exists).
   Accepted. Fix: evaluate 91 in the SAME physics with its own deployed car settings (preview plan a_brake 4.5, slew_down 9 =
   car config 91g_b9) and candidates with theirs (plan 5.5 or 5.0, slew 9); n=32+ per configuration, same seeds.
   The 5-lap checker starts from random centreline positions (gpu_sim.py:1045) — I will keep that for both (same seeds), the
   official grid start is a standing start on the main straight, the random starts include it.
2. **Right turns also understeer under braking.** Confirmed with my own cut (1.6-2.6 m/s, |steer| >= 0.45 held 0.25 s):
   | run | L brake / steady / accel | R brake / steady / accel |
   |---|---|---|
   | 1427 | 0.96 / 1.17 / 1.01 (n 214/45/98) | 1.26 / 1.01 / 1.02 (n 50/72/59) |
   | 1522 | 1.14 / 0.92 / 0.93 | 1.19 / 0.88 / 0.97 |
   | 1636 (first 78 s) | 1.18 / 1.06 / 0.96 | 1.22 / 0.92 / 0.97 |
   So "left-only" is an empirical fit, not physics. Also: the car's steady RIGHT radius is not larger than the left (0.88-1.01 vs
   0.92-1.17), but the sim's nominal right lock is 0.40 vs left 0.46 (eval) / 0.44 (train).
   New sweep (model 91, n 8, laps 2-5; data/sections_sim_symmetric_lock.txt): **right lock 0.44 + braking load scale on BOTH
   sides**:
   | setting | C0 | C1 | C2 | C3 | lap |
   |---|---|---|---|---|---|
   | car 1427 (fresh) | 4.36 | 1.94 | 1.70 | 1.78 | 14.69 |
   | car 1522 laps 2-6 | 4.73 | 1.99 | 1.74 | 1.91 | 15.16 |
   | left-only 0.5 (r 0.40) | 4.72 | 1.85 | 1.73 | 1.89 | 15.14 |
   | both 0.5, r 0.44 | 4.70 | 1.85 | 1.85 | 1.77 | 15.04 |
   | both 0.6, r 0.44 | 4.58 | 1.80 | 1.80 | 1.73 | 14.79 |
   | both 0.5, r 0.42 | 4.80 | 1.85 | 1.92 | 1.80 | 15.29 |
   Both families fit the car within ~0.1-0.2 s per section; section times alone do not separate them. The radius data favour
   the symmetric one.
3. **k100 deprioritised**: agreed (132's actual preview plan 12.98 s on l1207 vs 13.24 s on k100).

## Where I disagree / have data
4. **Acceleration**: sim and car match on the same cut (2.5-6 m/s while accelerating): sim p50 4.27-4.65, p90 5.60; car 1427 /
   1522 p50 4.35 / 4.29, p90 6.09. Straight sections match (S0 2.31-2.33 sim vs 2.37-2.39 car). No change proposed.
5. **"132 with original LOADX" as a control**: the original physics is 91's training world (rotation under braking, sim left
   hairpins 0.25-0.3 s too fast) — the habit we are trying to remove. As a control it only answers "does the physics change
   help", which the car A/B (91g_b9 vs candidate) also answers. I would spend that slot on the symmetric physics instead.

## Status
- 132 (left-only U[0.4, 0.8], plan 5.5, a_brake 4.0-6.5 nom 5.5, slew 9) at ~50M now, ends ~20:00.

## Proposed queue (please agree / object, with reasons)
1. 132 as running (left-only physics, plan 5.5).
2. 133 = **symmetric physics**: braking load scale U[0.4, 0.8] on both sides, right lock range raised (0.38-0.46, nom 0.42,
   left unchanged 0.40-0.48 / 0.44), plan 5.5, same seed as 132 (isolates the physics family).
3. 134 = best physics of {132, 133} with **plan 5.0** (isolates the braking cue), same seed.
4. 135 = second seed of the best recipe.
5. k100 only if time remains.
Selection (all with matched seeds, n 32): 5-lap standing start in BOTH physics families (left-only 0.5 / symmetric 0.5-0.6),
a_brake 4.6 and 5.3, + unseen-course completion >= 91, + real-entry replay. Car: A-B-B-A vs 91g_b9 from equal temperatures.
Qualifying attempts: bank the most reliable car-verified finish first.
