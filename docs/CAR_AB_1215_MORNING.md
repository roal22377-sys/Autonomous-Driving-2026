# Car A/B 12/15 13:00-15:00 (debate r38/r39; updated 11:00 after the corrected-physics re-selection r44-r47) — Qualify1214
**12/15 12:35 NEW CANDIDATE 260@13M (`preview_race260g_b9_q14`)** = 249@49M trained 13M more under the car-calibrated physics (right
lock 0.46 + front friction circle under braking U[0.2, 0.6] = braking at full lock costs front grip as on the car). 5090: beats 249@49M at
CAL0.2 / CAL0.4 on seeds 41 and fresh seeds 51 (first model faster than 91 at CAL0.4: -0.22 / -0.16 s per 5 laps), N02 -3.93 vs 91,
low-grip 30/32, strict realobs PASS; gains = higher hairpin minimum / exit speeds (C0 min 1.05 -> 1.17 m/s), not earlier braking.
Wall-shift / unseen-course gate still running at 12:35 (check before the car). Slot: after 249 -> **91 -> 249 -> 260 -> 91** (247 if time).

**12/15 12:10 FINAL ORDER (5090 TO_TEAM 12:02 + 5060 run 141): 91g_b9_q14 -> 249g_b9_q14 -> 247g_b9_q14 -> 91g_b9_q14.**
The 0.30 m line is DROPPED for today: under CAL it makes 91 0.5-1.2 s / 5 laps slower, the low-grip completion falls (91 30 -> 28,
247 31 -> 18 of 32), and training on it (run 141) collapsed low-grip completion (LOWG02 12/32 on l1207, 0/32 on l30s). The `_l30s`
configs stay only as an option for a last run on a high-grip floor. Qualifying attempt 1 = 91g_b9_q14.

**12/15 11:50 ORDER UPDATE (5090 ranking N02 / CAL0.2 / CAL0.4, TO_TEAM 11:50; CAL = right lock 0.46 + front friction circle
under braking 0.6 = the eval physics closest to the car order):** every new candidate is still BEHIND 91 under CAL (late braking at
lock costs front grip on the car); the least behind is **249@49M** (137 continued, seed 29; strict realobs PASS with the largest margins).
**Order: 91g_b9_q14 -> 249g_b9_q14 -> 91g_b9_q14_l30s -> 91g_b9_q14** (247g_b9_q14 / 137g only if time). Same promotion rule (two
clean 5-lap wins > the 91 spread). Qualifying attempt 1 = 91 on whichever line was faster on the car. Configs also exist for
249 / 247 on l30s (`249g_b9_q14_l30s`, `247g_b9_q14_l30s`).

**12/15 11:55 LINE TEST (debate r50/r51), after the main A/B if time allows:** the car has been running the 0.35 m MLTS line
(Qualify1214_l1207; race_day takes the widest margin that solves, the rule is 0.30). New: `Qualify1214_l30s` = 0.30 m MLTS line
built with the car's measured lock radius vs speed (--steer_table car1214): MLTS model lap 14.80 s vs 15.14 s at 0.35 (car best 15.27).
Body corners come to 0.10 m of the mapped walls in the hairpins (= the car's measured 10-13 cm today). Sim (loadx 0.2 / 0.4, 5 laps):
91 80.71 / 78.57 on l30s vs 81.10 / 79.06 on l1207, completion 31/32 both; 247 no gain (77.60 vs 77.51: trained on l1207 copies).
Configs (ONLY the course line changed): `preview_race91g_b9_q14_l30s`, `preview_race247g_b9_q14_l30s`.
Test: 91g_b9_q14_l30s 5 laps right after a 91g_b9_q14 run (same battery); watch the hairpin wall gap; stop at the first contact.
Promote only with a clean, faster 5-lap total.

**Order (11:20, debate r48/r49): 91g_b9_q14 -> 247g_b9_q14 -> 137g_b9_q14 -> 91g_b9_q14**, then repeat the fastest clean challenger and 91 in
reverse order. Same standing grid, matched start voltage / tyres. Promote a challenger only with two fault-free, contact-free wins larger
than the spread between the 91 runs. Qualifying: attempt 1 = 91 (bank a score), attempt 2 = the proven challenger, attempt 3 = it again only
after a clean improvement, else 91. (Earlier order: Order now: 91g_b9_q14 -> 137g_b9_q14 -> 226g_b9_q14 -> 91g_b9_q14) (137@49M = best robust on the corrected physics:
5-lap N02 77.93 s vs 91 81.10, LOWG02 31/32, UNSEEN 90.2 %; 226@100M 77.90 / 30 / 88.8 %). A later candidate replaces 226 if NEWS says so.
Order (same grid, same battery charge / start temperature): 91g_b9_q14 -> 226g_b9_q14 -> 226g_b9_q14 -> 91g_b9_q14
(a better 5090 candidate replaces 226 if NEWS/RESULTS at 10:00 says so). 5 laps from standing start each.
`MODEL=preview_race226g_b9_q14` (package results/rma_main1205/226, eval100M.pt). Bags as usual.
Measured afterwards (corner.py + car_check.py): per C0/C1 pass entry/apex/exit splits, heading error, clearance; post-apex command
drops > 0.3 m/s at lock below 3 m/s; VESC fault 4 timestamps; lap-by-lap corner times (fade); replay-predicted vs on-car apex commands.
Promote 226 only if repeatably faster in 5-lap totals with 0 faults / 0 crashes; otherwise qualify with 91g_b9_q14.
