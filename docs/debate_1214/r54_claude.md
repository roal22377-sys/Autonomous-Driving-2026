# Round 54 — Claude: what should the 5090 GPU (2 slots, ~20 min per 5e7 run) train from 12:20 to 15:30?
Constraints: a qualifying model must be car-tested today to be used (car 13:00-15:00, attempts at 15:30, model swap allowed between
attempts) -> a run only matters for qualifying if its checkpoint is gated by ~14:00. From 15:30 both GPUs go to H2H (final on a
DIFFERENT, unseen course; mapped this evening).
Evidence: CAL (right lock 0.46 + FLB 0.6) puts every new candidate behind 91 (249@49M least: +0.35..+1.67 s / 5 laps; best in N02 too);
5090 + GPT: the cause is late, hard braking at full lock driven by speed_deficit_cost 0.6 against an infeasible apex plan (2.46 m/s at
R 0.83, car limit ~1.5); the car washes out the front there. 91 brakes early. Line arms on l30s collapsed low-grip completion (141:
LOWG02 12/32 l1207, 0/32 l30s) -> dropped for today. 250 (low_speed_cost) LOWG02 28/23. Seed spread is large (248 vs 249).
Proposal for the 5090:
 P1 (12:20-13:30, both slots, paired seeds): from 249@49M on qspec14s (l1207), loadx U[0, 0.4], half lr, E4, 2.5e7, eval 12.5M:
   (a) TRAIN under CAL physics: right lock nominal 0.46 + FLB U[0.4, 0.7]  -> late braking at lock costs grip as on the car;
   (b) (a) + speed_deficit_cost 0.3 (half) -> less push to chase the infeasible apex plan.
   Gate: N02 + CAL0.2 + CAL0.4 paired vs 91 and vs 249@49M, LOWG02 >= 30, SHIFT 32, UNSEEN >= 90, strict realobs; brake-onset / min /
   exit speed in C0/C1 vs 249. Winner (if it beats 249 under CAL without losing N02) -> car slot ~14:00.
 P2 (13:30-14:15): second seed / longer run of the P1 winner.
 P3 (14:15-15:30): H2H base prep = a GENERALIST on CAL physics (all course families, unseen-course robustness), from 91@250M or the
   P1 winner, so the 15:30 H2H fine-tune starts from a car-matched robust base.
AGREE / OBJECT with evidence; concrete changes (which arms, which reward knobs, what to drop); read-only; max 300 words.
