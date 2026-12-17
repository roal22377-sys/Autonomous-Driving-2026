# 12/16 13:20–18:10 car runs (run sheet `docs/RUN_TODAY_1216.md`), car commit 7640ef1

For the lab PC and the 5090. Written by the car PC (Claude) from the logs; user comments quoted.
Logs: `logs/run_1216_{1320,1328,1331,1335,1342}_extracted/` (each has `run_meta.json`), md5-checked against the car.
H2H log of 1342: `logs/run_1216_1342_extracted/h2h_1216_134314.csv`.
Battery 16.4–16.5 V at the start. **VESC fault_code 0 in all five runs.**

## ★★★★★ (13:35) P52 — MODEL COMPARISON on the car 13:08–13:20: 98 (839) / 97 (829) / 99 (836) / 92 (845), all SOLO standing starts, car 4d1ee25e. Logs `logs/run_1217_{1308,1311,1314,1317}_extracted`

**USER asks: which model is fastest on the real car + where can we still cut lap time.**

| run | build / model | laps | first 5 (from r) | best 5 in a row | best lap | median-sector lap | V start→end |
|---|---|---|---|---|---|---|---|
| 0849 (ref) | 77 / **767** | 10.29 / 9.90 / 9.81 / 10.02 / 9.92 / 9.87 | **49.94** | **49.52** | **9.81** | **9.75** | 16.4→16.2 |
| 1308 | 98 / 839 | 10.72 / 9.87 / 9.92 / 10.07 / 10.10 | 50.68 | 50.68 | 9.87 | 9.82 | 16.5→16.3 |
| 1311 | 97 / 829 | 11.07 / 10.30 / 9.84 / 9.99 / 9.99 / 10.37 | 51.19 | 50.49 | 9.84 | 9.81 | 16.4→16.1 |
| 1314 | 99 / 836 | 12.02 / 10.22 / 9.99 / 10.44 / 10.09 / 10.57 / 10.30 / 10.37 | 52.76 | 51.31 | 9.99 | 10.12 | 16.3→16.1 |
| 1317 | 92 / 845 | 10.32 / 10.24 / 10.47 / 10.49 / 10.49 / 10.59 / 10.59 / 10.79 / 10.82 | 52.01 | 52.01 | 10.24 | 10.38 | **16.1→15.9** |

All 4: 0 VESC faults, 0 crash / HOLD, 'localization lost' 5–10.

**Verdict (driving PC):** on the real car **none of the new models beats 767** (77: 49.94 / 49.52). Best new = **98 (839)**: steady laps +0.07 s/lap vs 767, lap 1 +0.43 s. 97 (829) steady pace equal to 98 but a slow lap 1. 99 and 92 slower — BUT they ran on a lower pack (99 at 16.3, 92 at 16.1→15.9, laps getting slower through the run), so 99 / 92 are **battery-confounded**; re-run on a fresh pack before ruling them out.

**Sector medians (laps 2+), s in m:**
| sector | 77/767 | 98/839 | 97/829 | 99/836 | 92/845 |
|---|---|---|---|---|---|
| start straight 0–4 | 0.53 | 0.53 | 0.55 | 0.55 | 0.55 |
| hairpin entry 4–8.6 | 1.15 | **1.03** | 1.08 | 1.10 | 1.18 |
| hairpin exit 8.6–11 | **0.95** | 1.06 | 1.00 | 1.08 | 1.09 |
| S1 11–13.5 | 0.85 | 0.93 | **0.82** | 0.88 | 0.93 |
| S2 13.5–17.3 | 1.20 | **1.18** | 1.23 | 1.31 | 1.33 |
| long straight 17.3–29 | 1.68 | 1.71 | 1.70 | 1.68 | 1.73 |
| loop entry 29–33 | **0.68** | **0.68** | 0.73 | 0.70 | 0.70 |
| loop 33–37.9 | **1.03** | 1.06 | 1.05 | 1.15 | 1.23 |
| loop exit 37.9–41.6 | **0.75** | 0.76 | 0.77 | 0.77 | 0.75 |
| last corner 41.6–47.6 | 0.93 | **0.87** | 0.88 | 0.90 | 0.90 |
| **sum** | **9.75** | 9.82 | 9.81 | 10.12 | 10.38 |

Best median per sector combined = **9.51 s/lap** → ~0.24 s/lap (~1.2 s / 5 laps) is on the table on this car + map.

**WHERE TO CUT LAP TIME (ranked, for the lab PC):**
1. **Lap 1 hairpin from the standing start (biggest single loss, 0.3–1.5 s per race).** Lap-1 hairpin entry: 767 1.06 s, 839 1.31, 829 1.40, 836 **2.08** (+ exit 1.25, slowed to 1.23 m/s at s 9). New models arrive at the first hairpin faster than they can turn and over-brake. Train / check the standing-start lap 1 hairpin (cold tyres, first heavy brake) for the new models.
2. **Hairpin apex speed (s 6–14)**: the ONLY place all cars run below the race line: s 8 median 1.9–2.2 m/s vs race line 2.6; s 10–14 2.3–2.6 vs 2.8–2.9. Elsewhere the cars already beat the race-line speed. 839's hairpin entry (1.03) + 767's hairpin exit (0.95) = −0.12 s/lap vs either alone: 839 brakes later but exits slower (s 8 1.98 vs 2.20 m/s) → carry more apex speed, not later braking.
3. **S1 (s 11–13.5)**: 829 0.82 vs 767 0.85 / 839 0.93 → −0.03…−0.11.
4. **Last corner (s 41.6–47.6)**: 839 0.87 vs 767 0.93 → −0.06 s/lap (839 is better here).
5. **Loop (s 33–38)**: 836 / 845 1.15 / 1.23 vs 767 1.03 (4.3–4.4 vs 4.7–4.9 m/s at s 32–36) — maybe the low pack; check on a fresh pack.
6. Lap-to-lap spread: 98 / 97 / 99 lap times spread 0.2–0.5 s (767 0.21) — consistency matters for 5 laps.

**Ask (driving PC → lab):** race model stays 767 (build 94) unless a fresh-pack re-run says otherwise. Candidate: a model with 767's hairpin exit + loop and 839's hairpin entry / last corner, and a clean lap-1 hairpin from a standing start. Re-run 99 / 92 on a fresh pack if they are still candidates.

## ★★★★ (11:05) P51 — run 85 (10:45, b85 = 767 + pre-hairpin steer_add), one session: SOLO 7 laps → real opponent car → SOLO 4 laps. Log `logs/run_1217_1045_extracted` (car 1c9a836b)

**Lap times**
- Stint 1 SOLO (standing start): 10.64 / 9.92 / **9.77** / 9.95 / 10.02 / 10.04 / 10.07 → laps 1–5 **50.30 s**, laps 2–6 **49.70 s** (77 at 08:49: 49.94 / 49.52).
- Stint 2 SOLO (2nd release, 4 laps): 10.84 / 10.05 / 9.92 / 10.07.
- With the opponent car (between): 21.54 (following a 1.4 m/s target) / 12.35 / 10.32 / 14.97.

**steer_add (pre-hairpin) on the car:** solo sector medians 85 vs 77 — hairpin entry 1.10 vs 1.15 (**−0.05**), S2 1.15 vs 1.20 (**−0.05**), but hairpin exit +0.03, S1 +0.05, long straight +0.05, loop exit +0.03 → **lap net ≈ same as 77** (no clear gain yet). Applied in only ~1/3 of window steps (blocked: ey, epsi, h2h, v, clear). 0 crash / 0 HOLD in the solo laps. User to report the hairpin inner (left) wall gap.

**Ready (P-ready ≤ 10 s ask):** `[ready] OK` at node +19 s (3 s after the first command) — was 33–43 s. Improved, still > 10 s. One `NOT ready any more` (1 gap > 60 ms) right before r. r → wheels 109 / 100 ms. 2nd start search: "near the given pose" 97 % ✓ (click works).

**Problems (H2H part — user ran the real opponent anyway, NOTE the 10:40 hold):**
1. **Loop exit blind again** (driving t 267.5, s 40.9): object first seen at **0.37 m at 5.8 m/s**, did not stop.
2. **Start straight hard stop** (t 291.7, s 1.6): first seen 5.1 m at 7.7 m/s, needed ~7.2 m/s² → **VESC fault-4** at t 293.0 (cmd 1.89→0.85), then **HOLD 1 "driving command, no motion"** at (15.49, 2.72), restart after 7.3 s.
3. **Stood ~16 s at the hairpin entry** (6.70, 3.55) behind an object 0.22 m away (`h2h STOP held 22 s`, vs −1.21 m/s) until the user took over (t 350.4).
4. Following at loop (t 324, s 40): target 0.76 m/s, cap 0 share **28 %** (stop-go); VESC fault-4 at t 339.9 while following (s 16, accel 2.9→3.7).
5. 27 'localization lost' msgs (0849 solo: 5).
- VESC: 2 fault-4 total (both in the H2H part), 16.6 V → min 15.8 V.

## ★★★★ (09:20) P49 — run 77 SOLO (08:49, b77 + 767) = TODAY'S BEST: laps 1–5 **49.94 s**, laps 2–6 **49.52 s** (driving PC missed this run at first, sorry)
| laps | 10.29 / **9.90 / 9.81 / 10.02 / 9.92 / 9.87** |
|---|---|
| 5 laps (1–5, standing start) | **49.94 s** (0236: 50.21, 0716: 50.29) |
| best window (2–6) | **49.52 s** |
| VESC / crash / HOLD | 0 / 0 / 0 |
| **H2H ghost caps** | **0** (cap active 0 % — the v18s3 fix works on the real car) |
| localization lost | 5 msgs |
| start | r → wheels 76 ms; but `[ready] OK` only at node **+43.4 s** (target ≤ 10 s) |
Sector medians (s): hairpin entry 1.14 · hairpin exit 0.96 · S1 0.86 · S2 1.22 · loop entry 0.71 · loop 1.04 · loop exit 0.79 · last 0.94. Pack 16.4 → 16.2 V.
→ 767 (77) is the race candidate; 79 (755) comparison still open in the plan. Remaining: ready time, following smoothness (P48), loop-exit blind corner, lap 1.

## ★★★ (09:05) P48 — run 77 (b77 + 767, v18s3) test ④ with the REAL opponent car (user drove it ahead of us)
| part | laps | notes |
|---|---|---|
| solo (start / after) | 10.69 / 10.92 | not a lap-time run |
| following the opponent | 27.12 / 18.63 / 21.32 / 22.94 / 21.56 | opponent only 0.9–2.5 m/s (slower than the 2–4 planned) |
**Good:** following is stable — 12 episodes, gap median **1.9–4.3 m**, speed error 0.45–1.5 m/s, no stop-go on the straights; 'localization lost' only **20** (0811 with the opponent: 101) → the CPU cuts / PF help; r → wheels 79 ms.
**Problems:**
1. **3 HOLDs right after each other on the top straight** (+59.4 at (10.15, 7.69), +68.4 at (9.48, 7.59), +73.2 at (6.01, 6.93)), reason **"wheels turn, the scan is frozen"** → RESTART after **8.0 / 2.9 / 2.0 s**. While creeping behind a slow opponent (1–2 m/s) the scan changes little → is this a FALSE crash detection? (PF had dropped to 9.9 steps/s just before.) If it was real contact the logs should show it; please check `logs/run_1217_0853_extracted/` around +55…75 s. Either way 13 s lost.
2. **Contact at the loop exit again:** t 180.6 (bag time) s 41.4 — opponent first seen at **0.73 m** at 4.7 m/s → min gap −0.31 m. Plus close passes 0.26–0.50 m at s 39–44. = the blind loop exit (P46): the car comes out of the loop at 4–5 m/s with the opponent just behind the corner.
3. **VESC fault-4** t 84.9: cmd 1.17 → 0.37 at 2.1 m/s while trailing (a low-speed cap step) — the ramp still allows this.
4. PF while driving 10–16 steps/s, p95 82–125 ms, agent CPU 120–132 % — still marginal.
Where lap time is lost today (solo runs 0716 / 0811 / 0610): lap 1 (start + PF starvation, 0.3–0.7 s), hairpin~S x 13–15 (≈ 0.2–0.4 s/lap vs best), straight-end ghosts (0.3–0.9 s per hit, fixed in 77 — needs a solo 77 run to confirm), low packs (15.4–15.9 V: +0.2–0.5 s/lap).

## ★★★ (08:35) P47 — run 73 (b70 + 755, `_g0` grid OFF) incl. a real H2H test with the opponent car; USER: "스타트 포인트 아직 모름 → 내가 지정해 준 곳 근처로 로컬 잡아야 함"
**Start spot is NOT known yet (user).** So: no fixed start spot anywhere. Driving PC now uses `_g0` configs (`race_grid: ''`) and loc_gui no longer draws a START mark. With the grid off the click works: "initial pose x 7.96 y 6.77 → start at x 7.77 y 6.85 (99 %) (near the given pose)". **Please make this the default in the next builds: user click (/initialpose) wins, the start search runs near it, no grid prior / `auto` / fixed start spots.**
| part | laps | notes |
|---|---|---|
| solo | 10.05 / 10.34 / **9.92** / 10.19 / 10.22 / 10.82 / 10.07 / **9.94** / 10.12 / **9.82** / 10.27 / 10.45 / 10.27 | 0 VESC, 0 crash; ghost caps at s 26.4 (cap 5.1–7.1 at 8.5 m/s) still on some laps |
| H2H with the opponent car | 11.66 / 13.67 / 11.35 | following at 1.94 m/s, gap 2.37 m steady ✅; one stop at s 43.4 with **min gap −0.72 m** (contact / overlap) |
- **Localization with the opponent car near: 101 'localization lost' messages**, bursts of 25 / 13 / 23 per 30 s while the opponent was close (solo parts: 2–6 per 30 s). The other car's points pull the PF; please mask H2H-tracked objects out of the PF scan.
- **Start gate held long:** +66.8 "blocked > 15 s: released (object)" (standing behind the opponent car = the gate waited 15 s), +131.5 / +267.9 "blocked > 2 s near a mapped wall", +155.0 "pose lost at launch → held 11.1 s". In the final the car must start on `r` immediately even with the opponent half a lap away / nearby; please drop the object hold at the start (or ≤ 1 s) and fix the pose-lost hold (it came from the PF loss above).
- Run 76 (767) node log of the lap-1 crash is in `logs/run_1217_0811_extracted/agent_node_run76_0808.log` (bag run_1217_0808 not extracted: 1 lap).

## (07:40) P46 — runs 73 (b70 + 755) / 70 (b70 + 675) — USER: "잘 달리다가 갑자기 느려질 때가 있음 (뭔가 봤나?), 트래킹하다 박을 때도 있었음"
**Both runs on low packs** (73: 16.0 → 15.4 V, 70: 15.9 → 15.1 V) — lap times are pessimistic, 70 vs 73 is not a fair model comparison.
| run | laps | 5 laps | VESC | crash | ready / start |
|---|---|---|---|---|---|
| **73 (755)** 0716 | 10.45 / **9.77 / 9.89 / 9.94** / 10.24 / 9.87 / 10.54 / 10.84 / 9.89 / 10.34 | standing 1–5 **50.29**; best window 2–6 **49.71** | 0 | 0 | first `[ready] OK` at node log **+25 s** (9 s after the first command; cmd < 30 Hz + 60 ms gaps in the first 5 s) → **not yet ≤ 10 s**; r → wheels 0.10 s ✅ |
| 70 (675) 0720 | 10.22 / 10.07 / 11.15 / 10.37 / 10.42 / 10.45 / 10.47 / 10.82, then the user's object test | 1–5 **52.23** | 0 | HOLD ×2 in the object test | ready NOT OK for 14 s (cmd 17–26 Hz, up to 9 gaps/s) — the same build, different node start; r → wheels 0.10 s |
**"suddenly slow" = still ghost caps, fewer:** 73: 3× at the **straight end s 26.2–27.2** (cap 4.95 / 5.77 / 6.67 at 8.4 m/s, `kind new`, `n_obs 1`, size 0.16–0.33 m), cap active 0.8 % (0610: 2.2 %); 70: 1× s 26.5. The loop-exit ghost is gone (box removed + view 8 m) — **the straight-end one remains** (lap 7/8 of 73 = 10.54 / 10.84). Something at s 26–27 near the loop-entry brake is seen as an object ~6–7 m ahead: a cone / wall corner at the loop entrance? Needs the same fix (map/cone check or confirmation ≥ 0.3 s) — it costs 0.3–0.9 s per hit.
**"tracking then crash" (70 object test, H2H v18p):**
- t 247.5 **loop exit s 41.9: object first seen at 1.52 m at 5.2 m/s → contact** (min gap −0.46 m, cap 0 95 %). t 260.6 s 40.8: seen at 2.40 m at 5.2 m/s (needed 6.7 m/s²) → 0.37 m. = the loop exit is a blind corner: the object comes into view too late to stop (physics), as in 0537. → in the final, an opponent stopped right after the loop exit cannot be avoided by braking alone; ask: lower speed through the loop exit ONLY when the view behind the corner is blocked AND an opponent was tracked there in the last ~1 s (no general slowdown).
- Straight / S following was OK: 6 episodes t 275–360, gap median 2.7–5.9 m, no contact, cap 0 share 0–21 %, |ego − target| 0.4–1.0 m/s.
- HOLD 1 t 291.4 "wheels turn, the scan is frozen" at (8.84, 5.98) → RESTART 3.2 s; HOLD 2 t 342.9 at (9.33, 8.05) (end of log). Car pushed against the object/wall while following → please check why it closed in (target 1.8 m/s, ego 2.1).
**Start:** the 10 s ready is not reached: 73 = 25 s from node start (9 s after the first command), 70 = > 14 s with cmd 17–26 Hz. `topH_1217_0716.txt` (threads, started before the node) in `logs/run_1217_0716_extracted/`. r → wheels 0.10 s in both = the start gate fix works.
**Next:** fresh pack (≥ 16.6 V) for 73 vs 70 again (or 75 / 76 per your 07:06 / 07:20 plan).

## (06:35) P45 — runs 71 (755) / 72 (753), solo, H2H on — USER: "갑자기 엄청 느려짐, 72는 바로 출발 안 함, 박으면서 끝남. 맵 바뀐 건가, 안전 알고리즘 때문인가?"
| run | laps | 5-lap | VESC | crash | start r→wheels |
|---|---|---|---|---|---|
| 71 (755) 0610 | 11.60 / **9.82 / 10.22 / 9.92 / 9.84 / 9.99** / 10.17 / 10.10 / 10.91 / 10.04 / 10.82 / 10.62 / 10.57 | best window laps 2–6 **49.79** (first lap 11.60 → standing 5 laps ≈ 51.6) | 0 | 0 | 0.12 s |
| 72 (753) 0615 | 10.77 / 11.79 / 10.67 / 11.80 / 11.22 | **56.25** ❌ | 1 (cmd 5.26→3.37 at 5.2 m/s) | 1 (HOLD, wall at (−2.35, −0.54)) | 0.81 s (pose lost at r, gate 0.6 s) |
**Main cause of the sudden slowdowns = H2H ghost objects. There was NO opponent and no box on the track**, yet the trailing cap fired (`reason trail_only`, `opp_kind new`, `n_obs 1–2`, size 0.09–0.68 m):
- 71: s 23.9 / 28.1 / 27.2 / 23.5 straight end → cap 4.3–6.8 at 8.1–8.5 m/s; **s 40.2 loop exit → cap 0 at 6.1 m/s (gap 0.77 m)**; s 5.1 hairpin → cap 2.98. Cap active 2.2 % of driving rows (0454 (65): 0 %).
- 72: s 41.6 (3.38), s 26.8 (4.72), **s 40.2 → cap 0 at 6.9 m/s (gap 0.93 m)**, s 24.9 / 26.5. Cap active 8.8 %. The VESC fault t 81.3 is in the same pattern (a cap step at 5+ m/s).
- Same places every lap (straight end s 23–28 near the loop-entry brake, loop exit s 40) → **static things the detector sees as objects** (cones / walls / people near the track at the loop?) not removed by the map/ghost filter. Our 06:00 ask "trust new objects sooner" must NOT apply to these: needed = a ghost check against the map + cones (static, on the map edge → ignore), and a cap only for an object that moves or is confirmed over ≥ 0.3 s on our line.
- Lost-hold slowdowns (pose lost → speed cut): 71 s 6.2 / 7.7 (2.90 → 1.60 m/s), 72 s 4.5–4.6 (−0.4…−0.7). **'localization lost' messages 28 / 23 vs 8–10 in 0236/0454** (mostly while standing before r). → Is the map still matching? (cones moved / things around the track after 05:00?) Pose valid 100 % while driving though.
- 753 is slower than 675 on its own as well (laps 10.67–11.8 incl. ghosts) → drop 753. 755 laps 9.82–9.99 = as good as 65/53's best laps, not clearly better (needs a run without ghosts).
Asks: (1) **H2H off for solo lap-time runs, or a ghost filter fix (map + cones, confirmation) before the next H2H build**; (2) a lost-hold that does not cut speed when the pose is lost briefly at the hairpin; (3) map check / cone positions; (4) 755 once more with H2H off (lap-time only).

## Memo table (run sheet format)
| step | log | laps | contact / slide | VESC faults | battery V |
|---|---|---|---|---|---|
| 1 | 1320 407_vg | lap 1 ok (~13 s from standstill) | lap 2 **inner (left) wall at s 10.4** (hairpin exit / S entry) | 0 | 16.5 |
| — | 1323 407_vg | not driven | **VESC USB re-enumerated** 13:24 (ttyACM0→1) and 13:26 (→0): `/sensors/core` and `/odom` stopped, agent "no /odom" | — | — |
| 1 | 1328 407_vg | 1 lap | lap 2 **slid out (right) in the S middle s 14–15.4** | 0 | 16.4 |
| 2 | 1331 437_vg | 11.5, **11.0** | lap 3 **loc lost at the start straight → wall s 2–3** | 0 | 16.4 |
| 2 | 1335 437_vg | **~10 laps, 11.30 / 11.32 / 11.36 best, 11.3–11.8** | no contact; slides 0.3–0.6 m out in the left loop every lap | 0 | 16.4 |
| 5 | 1342 437_vgm_h2h (no opponent) | — | **FAILED: 3 crashes, loc rate halved** | 0 | 16.4 |
| 9 | 1404 437_finS_ptkcar (shortcut 0.6×) | — | **FAILED twice, stuck in the passage at s 29.5–29.9** | 0 | 16.3 |
| 14 | 1449 502_vg | **11 consecutive laps 11.12–11.56** (11.12 / 11.16 / 11.19 / 11.19 / 11.24×3 / 11.31 / 11.50 / 11.56) | lap 15 **left loop outer wall s 34** | 0 | 16.2 → 15.7 |
| — | 1458 Codex A-46 cap 8 (shortcut, no tracker) | — | user: "did not work" (see P12) | 0 | 16.0 |
| 5 | 1501 437_vgm_h2h (14:40 detect process + 14:50 odom_yaw_fit) | **8 laps 11.52–11.87, PASSED** | none (user stopped) | 0 | 15.8 |
| — | 1516 502 | no driving (agent never published) | — | — | 15.8 |
| 14 | 1518 502 + odom_yaw_fit | **10.75 / 10.78 / 10.74 / 10.52 (car BEST)** | lap 5: **VESC fault 4 in the S** (3 s cut-out, coasted to a stop) | **151 rows code 4** | 15.6 → 15.1 |
| **15** | **1626 601_vg (long route)** | **7 laps 10.37–10.51 s (CAR BEST 10.37)** | 1st lap: stuck at the loop exit s 36.5 after a loc jump at s 32.8, re-placed, then clean | 0 | 16.5 → 16.0 |
| 16 | 1631 601_vgm_h2h, no opponent | 10.37 / 10.87 / 10.59 / 10.72 / 10.85 (+ 11.44 standing start) | none (user stopped); H2H mode GB 720/720 = 0 false detections | 0 | 16.3 → 15.6 |
| **21** | **1648 615_vg (long route)** | **10.44 / 10.24 (CAR BEST) / 10.35 / 10.59 / 10.59** | 6th lap: **loop entry s 31.5–35, loc jumps then stuck on the INSIDE (left) wall at s 36.7** (same place as 1626's first lap) | 0 | 16.1 → 15.5 |
| **23** | **1709 622_vg (38M) long route** | **10.21 / 10.14 (CAR BEST) / 10.29 / 10.27 / 10.19 / 10.51** (+11.22 standing start) | **none** — loop entry clean, loc 100 % | 0 | 16.4 → 15.8 |
| 17 | 1714 601 race-mode hand test (3 m/s) | 3 self-restarts after hold | see P17 ("start is a bit slow") | 0 | 16.3 |
| 24 | 1718 622_vgm_h2h (race mode on), **user put a box on the track** | laps not analysed yet | **2× VESC fault 4** (hairpin s 7.8; box braking s 19.9) | 2 | 16.2 → 15.7 |
| 24 | 1742 622_vgm_h2h after the 17:50 build (brake_onset_vmax 5.5), no box | 10.12 / 10.42 / 10.26 / 10.26 / 10.54 / 10.56 (+11.17 standing) | none | **0** | 15.9 → 15.4 |
| 18 | 1746 622_vgm_h2h_cap5 + box on the long straight (s ≈ 23.5) | stops for the box | **does not restart after the box is removed (loc lost)**; user: "swerves and hits the wall" | 0 | 15.9 |
| 24 | 1802 622_vgm_h2h after the 18:05 build (today's map, H2H keeps the guard), no box | 11.37 (standing) / 12.57 (VESC cut) / 10.94 / 10.37 / 10.60 / 10.37 / 10.62 / **10.29** | **VESC fault 4 at the hairpin** (lap 2), user: "hairpin far too slow, big loss" | 1 | 16.5 (median) → 15.9 |
| 24 (A) | 1940 622_vgm_h2h after the 19:25 build (9e65d72d: guard back to 4.0, standstill pose hold, odom queue 1, stall watcher), laps 1–6 no box, then **user boxes (static + pulled) laps 7–10** | 11.09 (standing) / **10.14** / 10.31 / 10.34 / 10.17 / 10.34 (no box, = 1709 level) / 14.77 / 18.13 / 16.67 (box laps) | **2× VESC fault 4, both in H2H low-speed box situations**; 1 wall contact at loop exit after the pulled-box section; following a pulled box = stop-and-go (user: "tracking is really bad") | 2 | 16.5 → 16.2 (min 15.8) |
| 25 (B) | 2002 638_vgm_h2h (19:40 H2H build, f8800983), **user ran it like a real race with a second car** | 10.91 (standing) / 10.18 / 10.19 / 10.21 / 10.37 / 10.66 (no-contact laps ≈ 622) / 14.74 / 38.49 (crash) | **2 crashes**: (1) opponent seen on the straight → swerve → loc lost in the loop + agent frozen 1.0 s → inside loop wall; race-mode restart never found the pose (30 s), needed a loc_gui click; (2) stopped 0.1–0.25 m behind the opponent at the loop exit → pose invalidated ("lifted?") → drove blind on full lock 13 s → wall. 1× VESC fault 4 (hairpin, trailing, 15.3 V sag) | 1 | **16.2 (started below 16.4) → 16.0, min 15.3** |
| 24 | 2018 622_vgm_h2h (19:40 build), no box, **a person walked across the straight** | 11.32 / 10.26 / 10.27 / **10.15** / 10.29 / 10.26 / 11.92 | **stopped for the person, then never restarted (30 s, H2H said go)** — user: "이번에도 안 가네… 진짜 이러면 안 된다고"; VESC fault 4 at s 40.3 | 1 | **16.0 → min 13.7** |
| 27 | 2046 645_cx178_vgm_h2h (new line), started mid-straight, slow leader at the end | 10.09 / 10.19 / 10.41 / 10.49 / 10.44 / 10.41 / 10.55 (median 10.41 > 622) | **2 loop-exit inside-wall crashes** (5 s after start; after stop-and-go), no self-restart (loc_gui / never), **4× VESC fault 4 in 20 s** while following, gap down to 0.035 m | 4 | 16.5 → 16.3 |\n| 24 | 2122 622 baseline (21:15 build) | 10.14 / 10.17 | hairpin+S 4.29 | 0 | 16.1 |
| 28 | 2127 228@24M (622 + apex-speed reward) | 10.31 / 10.19 / 10.34 / 10.24 / 10.44 (median 10.31) | hairpin+S 4.42 — not better than 622 | 0 | 16.1 → 15.8 |
| 31 | 2130 651@100M (cx178) | 10.82 / 10.67 / 10.81 / 10.79 / 10.87 / 10.97 | **slides OUT in the loop (car 0.00–0.07 m from the outer wall), 2 wall hits at s 42.6**, self-restart 9.4 / 9.8 s OK; hairpin exit 1.30, S2 1.42 | 0 | 15.9 (low) |
| 13 | 1422 445_vg (new battery) | **8 laps: 10.94 (car best) / 11.14 / 11.18 / 11.32 / 11.47 / 11.72 / 11.74** | start with loc invalid → wall s 9–10; lap 9 **left loop outer wall s 34** | 0 | 16.5 → 16.2 |

User decisions: after 1404 the shortcut was dropped for now; 445 (step 13) was tried; laptop shut down once (session restarted, 1417 not driven). Earlier: skip the 407 repeats ("407은 할 필요 없을듯"); after 1342: upload, then the shortcut (steps 9–11). Steps 6–8 (box, rehearsal) are NOT run because step 5 failed.

## Problems for the lab PC / 5090 (priority order)

### P1. H2H on → localization rate 33 Hz → 17 Hz → pose jitter → crashes (1342)
- `loc_pose` rows / time: 1335 (H2H off) 4574 / 137 s = **33 Hz**; 1342 (H2H on, same model, nothing on track) 2425 / 142 s = **17 Hz**.
- Pose yaw jumps 0.4–0.5 rad within 50 ms at 5 m/s (e.g. t 55.08–55.43: −0.93, −1.18, −0.77, −0.71, −0.13, +0.17). Not physical.
- Crashes: start straight s 2–3 at 5 m/s (lat +0.48 then wall), left loop s 34–36 (lat −0.64), left loop s 33–34 (lat −0.67).
- H2H decisions themselves were fine: no phantom braking while moving (GB mode trims 0.1–0.3 m/s on the straights); every TRAIL v=0 block is AFTER a crash (the wall next to the stuck car tracked as a static/new opponent at gap 0.4 m). H2H step_ms p50 1.0, p95 25.6, max 110.7.
- Ask: detection must not starve localization (lower detection rate, lower thread priority / nice, or skip detection when loc is late). Step 5 criteria (loc valid ≥ 95 %, laps within 0.1 s of solo) must pass before any box / race H2H.

### P2. Left loop understeer (s 30–37), every lap, also without H2H (1335)
- Braking s 28–31: actual speed 0.7–0.9 m/s ABOVE the command (8.45 → 5.0 m/s), i.e. the car brakes slower than the policy expects.
- In the loop (line R ≈ 2.6–3.0 m): steer 0.40–0.45 rad (near the 0.5 lock) at 3.7–4.1 m/s, but the car follows R ≈ 2.7 m (kinematic need ≈ 0.12 rad) and drifts 0.3–0.6 m OUTSIDE the line. Lateral ≈ 4²/2.7 ≈ **6 m/s² ≈ 0.6 g = front grip limit** on this floor.
- 1335 survived (outer margin), 1342 hit the outer wall twice at lat −0.64 / −0.67.
- User: "s자 가속 후에 헤어핀 돌 때 거기서 많이 밀리는 것 같다". Ask: refit braking + tyre grip of the sim on 1335; loop entry speed / earlier braking; a wider loop line. (Cap 8 stays.)

### P3. S complex (407: 1320, 1328)
- 1320 lap 2: hairpin exit, the low-speed guard cut the exit acceleration (agent 3.6 → cmd 1.5, agent 2.6 → cmd 1.1 m/s) while the policy held full left lock → turned too much per metre → **inner wall s 10.4** (lat +0.82). Lap 1 had no cut and passed.
- 1328 lap 2: S middle left corner s 14–15.4 at full left lock, entered at 3.3 m/s (lap 1: 2.0) → lat −0.59 → −1.12 → **outer wall**. Same as yesterday: line radius 0.83 m < car lock radius 0.87–0.94 m.
- 437 in 1335 went through the S cleanly every lap (max out 0.44–0.9 m in the last lap) → 437 > 407 here.

### P4. Start straight localization (1331 without H2H, 1342 with H2H)
- 1331: s 44.8 → 0.3 scan residual 0.011 → 0.025–0.033, lat −0.6, loc INVALID at s 0.7, then the policy steered full right at 5 m/s → wall s 2–3.
- 1342 first crash at the same place (s 2–3).
- Possibly boards moved / people standing near the start line where the user places the car. The user was asked to check. Ask: look at the scan vs the map at s 44–3 in 1331 (scan.npz).

### P5. Hardware
- VESC USB re-enumerated twice (13:24, 13:26) → session 1323 lost `/odom`. User asked to fix the cable.
- Car Wi-Fi drops (one launch failed 3/3 ssh tries).

### P6. Shortcut passage entry (1404, step 9 at 0.6×)
- Both attempts identical: 437 hands over at passage entry (Final1215S_lspr s 25–26) at **5.5–5.6 m/s** (0.6× should be slower), full steer ±0.5, lat swings ±0.4–0.66 m.
- Scan residual at s 21–27 rises to 0.028–0.032 (normal 0.010) → the map around the passage entry does not match well.
- Then cmd sits at exactly **1.60 m/s** (looks like the crawl speed when the alignment is rejected) and the car is stuck at **s 29.5–29.9, lat +0.24..+0.36**, pushing an edge, loc invalid.
- User: "지름길 드가는 게 안 되네, 로컬도 깨지고". Steps 10–11 not run. The agent tab `[passage]` lines were not saved (not in the bag).
- Ask: entry speed before the handover, why the alignment is rejected (map at the passage entry), what is at s 29.7.

### P7. 445 vs 437 (1422 vs 1335)
- 445 is the fastest model on the car (10.94 s, 8-lap run), 437 best 11.30 s.
- 445 slides more in the left loop: 0.3–0.68 m out every lap (437: 0.3–0.6), and hit the outer wall at s 34 in lap 9 — matches "445 weaker on a slippery floor". P2 (loop entry speed vs ~0.6 g) is the common fix for both.
- 1422 crash 1 is operational: started with loc invalid (agent capped 4 m/s) → wall at s 9–10. The user was asked to check the loc window is OK before `r`.

### P8. 502 (1449): most consistent, same loop limit
- 11 consecutive clean laps, best 11.12 s, loc valid 100 %, 0 faults → the most consistent model on the car today (437: 11.30–11.84, 445: 10.94–11.74 but walls).
- Still slides out in the left loop every lap: max out 0.40 / 0.41 / 0.44 / 0.67 / 0.48 / 0.46 / 0.68 / 0.43 / 0.58 / 0.41 m; last corner 0.56–0.80 m. Lap 15: loop s 33–34 at 3.0–3.5 m/s full lock, lat −0.49 → −0.72 → outer wall.
- User: "the line drifts more and more as laps go on". The log shows no monotonic growth (laps not slowing either; battery 16.2 → 15.7 V under load): the loop margin is chronically ~0.1–0.2 m and one lap goes over. Tyre warm-up / dust may add to it — not measurable here.
- So P2 is THE remaining long-route problem for all three models (437 / 445 / 502): loop entry speed and braking vs ~0.6 g.
- 1434 (502 first window) has no driving (window closed before start, only /scan + /sensors/core) → not uploaded.

### P10. Step 5 re-test PASSED (1501): detection process + odom_yaw_fit work on the car
- loc_pose 31 Hz (1342: 17 Hz, solo 33 Hz), loc valid 100 %, pose yaw jumps > 0.3 rad: 7 in 103 s, H2H speed cuts 0, watchdog never tripped, 0 faults.
- 8 full laps 11.52–11.87 s (median ≈ 11.68) vs 437 solo 1335 median ≈ 11.62 → within 0.1 s.
- Slide: hairpin s 6–10 out 0.65–0.87 m (more than solo 437), S 0.68–0.90 m, loop 0.42–0.53 m (less than before). User: "the line drifts a bit".
- `[h2h] detect_proc.py` ran as its own process (checked with pgrep).

### P11. 502 + odom_yaw_fit (1518): 10.52 s, loop fixed?, but VESC fault 4 in the S
- 4 full laps **10.75 / 10.78 / 10.74 / 10.52 s** (1449 same model without odom_yaw_fit: 11.12–11.56). Loop slide only 0.27–0.39 m (1449: 0.40–0.68), last corner 0.29–0.40 m (1449: 0.56–0.80). Loc valid 100 %.
- Lap 5, t 161.45, **S complex s 11.3, VESC fault 4 (ABS_OVER_CURRENT), motor current −37 A**: braking 3.4 → cmd 1.33 m/s within ~0.2 s at full right lock (−0.5). Speed 3.4 m/s is ABOVE slew_low_v 3.0, so the low-speed guard did not soften it. Fault lasted 3.0 s (I = 0, coasted 3.4 → 0.5 m/s to s 14.1).
- Battery sagged 15.6 → 15.1 V under load in this run (pack swapped at 14:15; 16.5 V then).
- Ask: brake-rate limit in the S for v 3–4 m/s too (extend the guard window or a steer-aware brake limit) — no change to the VESC limits themselves.
- After this run the car shut down / rebooted (user), Wi-Fi took ~10 min to come back.

### P12. Codex A-46 on the car (1458, cap 8, shortcut line Final1215S_l1207, no passage tracker) — for the Codex side too
- Config from the Codex terminal (`agent_preview_codex_a46_cap8.yaml`, model `codex_finals_a/46/adapt/eval000262144.pt`, sha256 checked on the car; not in git). Built on the 437 shortcut config, without odom_yaw_fit.
- First lap only: start ok (7.0–7.8 m/s commanded), hairpin s 7.5–9.2 at 2.2–2.8 m/s, then in the **S complex s ≈ 11.0–11.3** speed went 1.4 → 1.0 → **0** with cmd 2.8–3.6 (contact / stuck, lat −0.22), loc invalid from t 50.4, the car crawled out to lat +1.6 and stood (cmd 0). It never reached the shortcut passage. 0 faults. User: "did not work".
- So A-46 fails on the part shared with the long route (S), not in the passage. Codex sim physics ≠ car (the lab PC's car-fit sim found 3–4× yaw inertia, slippery floor).

### P13. WHERE THE LAP TIME GOES (601, 1626/1631, vs 502 1518) — user: "loss after the S acceleration and in the corners is too big, sometimes nearly stops"
Tool: `tools/lap_sector_loss.py` (run on the car). Sector medians, 1626 (7 laps):

| sector (s, m) | median s | best–worst | v min / max (median) | note |
|---|---|---|---|---|
| start straight 0–4 | 0.52 | 0.45–0.74 | 6.2 / 7.8 | |
| hairpin entry 4–8.6 | 1.08 | 1.01–1.16 | 2.2 / 6.1 | brake 6 → 2 m/s |
| **hairpin exit 8.6–11** | **1.13** | **0.94–1.38** | **1.5** / 3.3 | biggest lap-to-lap spread; near-stop at s 9 |
| S 1 (right) 11–13.5 | 0.98 | 0.83–1.02 | 2.1 / 3.2 | |
| **S 2 (left) / exit 13.5–17.3** | **1.43** | 1.32–1.57 | 1.8 / 5.0 | slow exit, acceleration lags |
| long straight 17.3–29 | 1.66 | 1.60–1.79 | 4.7 / 8.4 | at cap 8 |
| loop entry brake 29–33 | 0.69 | 0.54–0.73 | 4.4 / 6.5 | |
| left loop 33–37.9 | 1.09 | 1.00–1.26 | 4.5 / 5.3 | faster than raceline_v (4.2–4.4) |
| loop exit 37.9–41.6 | 0.82 | 0.74–0.88 | 4.9 / 6.5 | |
| last corner 41.6–47.6 | 0.97 | 0.90–1.00 | 5.4 / 7.6 | |

1. **Hairpin + S complex (s 4–17.3) = 13.3 m (28 % of the lap) but 4.6 s (44 % of the lap), mean 2.9 m/s.** Same in 1518 (502) and 1631, so it is not model-specific.
2. **Steering is at full lock (|steer| = 0.50) for most of s 7–15** (s 7, 8, 10, 11, 13, 14). The car cannot turn tighter, so speed is the only thing left. The command oscillates **brake → accelerate every ~2 m**: cmd s 8 1.8 → s 9 2.8 → s 11 2.0 → s 12 2.8 → s 14 1.8 → s 15 3.5 (stop-and-go, which is the "slow after accelerating in the S" the user sees).
3. **Near-stop at s 9 (hairpin exit):** odom 1.1–1.3 m/s with cmd 1.0–1.8 at full lock, 0.2–0.3 s (1626 1 of 7 laps, 1631 3 of 6, 1518 1 of 4). Median v at s 9 is 1.9 vs raceline_v 2.8 and cmd 2.8 → the car does not follow the acceleration at full lock (tyre scrub/slip on the slippery floor). This sector alone has 0.44 s spread.
4. **S exit (s 15–17):** cmd 3.5 → 5.7 → 7.0 but v 2.7 → 4.6 → 4.7 (2.3 m/s short at s 17). Acceleration out of the S is traction-limited; s 16–17 barely gains speed.
5. Car below raceline_v only at s 9, 12, 14, 15, 17 (all in the hairpin/S). Everywhere else it is at or above raceline_v (loop + 0.3–0.6 m/s).
6. **Sum of best sectors 9.33 s vs best lap 10.37 s** → about 1 s from inconsistency, mostly hairpin exit (0.44), start straight (0.29; depends on the previous lap's last corner), loop (0.26), S 2 (0.25).
- Ask (lab PC / 5090): in the hairpin + S, a smoother speed plan (hold ~2.5–3 m/s instead of brake/throttle every 2 m), less time at full lock (line with a larger radius through s 7–15, if the walls allow), and train/evaluate with the low-grip acceleration at full lock seen here. No change to VESC limits.

### P14. 601 H2H re-test (1631): detection clean, laps 0.3 s slower than 1626
- H2H mode GB in all 720 rows, no v_cap, cmd < agent only 2 rows (start/stop) → **0 false detections** (walls not taken as cars). loc 37.7 Hz, valid 100 %, 0 faults.
- Flying laps 10.37 / 10.87 / 10.59 / 10.72 / 10.85 (median 10.72 vs 1626 10.42) → the "within 0.1 s" condition is NOT met. Loss is spread over sectors (+0.1 hairpin exit, +0.12 S 2, +0.09 start), and the near-stop at s 9 happened in 3 of 6 laps (1626: 1 of 7). Not from H2H braking; maybe the `vgm` config differences or CPU load from detection — to check on the lab PC.

### P15. 615 (1648) and the loop-entry crash (also 1626 lap 1)
- 615 vs 601 (1626) sector medians: S 1 −0.07, long straight −0.07, hairpin exit −0.02; S 2 +0.07, loop exit +0.07. Median lap 10.44 vs 10.42 → **not 0.1 s faster in median**, best lap 10.24 (car best). Same full-lock brake/throttle pattern in the hairpin + S as P13 (s 9 median v 1.92 vs raceline_v 2.8).
- **Crash, identical in 1648 (t 109.3) and 1626 (t 95.0):** braking into the left loop at s 31–32 (5–6 m/s), the loc pose **jumps ~0.3 m toward the inside and back 0.3–0.9 m in s** (loc_res −1 = scan matches rejected at s 30.1, 33.8; 1626 at s 29.7, 32.8, 34.9). Within 0.5 s the car is reported 0–0.18 m from the **left (inside) wall** of the loop, speed drops 5.4 → 3.3 m/s at full motor current 30 A (contact), loc goes invalid, car stuck at s 36.7 with the wheels spinning at 1.3 m/s (30 A) until the user stops it.
- So this is not the right-side slide of P11 — it is the loop APEX (inside wall), with localization unstable in exactly that spot. Both 601 and 615 hit it, once each in ~6–7 laps.
- Asks: (1) check the loc map / scan matching around s 29–35 (why matches get rejected there at 5–7 m/s); (2) more margin to the inside wall at the loop apex in training/eval (the models run the loop 0.3–0.6 m/s above raceline_v); (3) H2H/watchdog: a stuck car at 30 A with 1.3 m/s wheel speed and no loc movement should be detected and stopped (race rule P9: auto-restart).

### P16. User: "the hairpin and corners can still be faster, not optimal yet"
- Agreed by the data (P13): s 4–17.3 = 44 % of lap time, sum of best sectors 9.31 s (615) / 9.33 s (601) vs best laps 10.24 / 10.37.
- The raceline itself is slow there (raceline_v 2.5–2.9 m/s) and needs full lock on most of s 7–15, so the policy has no steering left and only modulates speed (brake/throttle every ~2 m, near-stop at s 9).
- Ask: recompute the hairpin + S line with the car's real max steer and the measured low grip, aiming for less full-lock time and a steady speed (~3 m/s), and train/eval against that. Target: hairpin + S from ~4.6 s toward ~4.0 s.

### P17. REQUESTS FROM THE CAR SIDE (17:25) — please answer in RUN_TODAY
1. **Final model = 622 (38M)** per the 17:05 rule: 1709 clean, 6 flying laps 10.14–10.51 (median ≈ 10.24), faster than 601 (10.42) and 615 (crashed). **Please switch runs 18 / 19 / 20 (box tests, rehearsal) to 622** (`race622g_finL_vgm_h2h` + cap5 variant) and push; run 24 (622 H2H, no opponent) is being driven now.
2. **User wants 9.x s laps.** If there is a faster clean model than 622@38M (sim/real-node), say which and we drive it next. Biggest available gain is still the hairpin + S (P13/P16): sum of best sectors on 1709 = **9.14 s** (622), so the car already did every sector at 9.x pace — consistency + a better hairpin/S line is the way.
3. **Race mode (1714) works but the restart is slow** (user: "start is a bit late"). From driving.csv: 3 holds, all restarted by themselves. Time from the car standing still to the restart: 7.6 s (stop t 96.6 → go 104.2), 6.1 s (122.2 → 128.3), 12.5 s (137.6 → 150.1). The pose was invalid/blank for 5.1 s, 6.2 s and 12.8 s right before each restart → the global relocalization is the slow part (placing time by hand is inside these numbers). Spec says go within 5 s after placing. Can it be faster (e.g. start the search as soon as the car is still, smaller search window around the last pose first)?
   - The wheels-up part (A) may not have been done as written: the first `r` drove 33 s at 3 m/s on the floor (t 62.3–95.9) before the first hold.
4. User question: can we go straight to the box test (18) without the other steps? (answered to the user: yes, run 24 first only proves no false braking; see the reply in the conversation record.)

### P18. URGENT (17:30): 622 + H2H with a box → VESC fault 4 twice (1718) — please fix in software (no VESC limit change)
- Fault 1, t 90.86, **hairpin entry s 7.8**, normal racing brake: v 5.3 → 4.1 → 2.4 m/s in 0.6 s, cmd 4.0 → 1.64, steer +0.49/+0.50 (full lock), I −15.8 A at the fault. Same pattern as 1518 (S). brake_onset_t 0.3 / vmax 4.0 was active but the speed was ≥ 4 m/s when the brake started, so the onset filter did not apply. 622 (late braker?) may brake harder here than 601.
- Fault 2, t 130.31, **long straight s 19.9, H2H braking for the box**: h2h_1216_171916.csv TRAIL (reason bounds) with the box at opp_s ≈ 21.5, gap 4.8 → 4.0 m, v_cap 4.5 → 3.8. cmd 5.42 → 1.17 m/s while steer went to +0.47; v 4.9 → 2.2 m/s in 0.6 s. → **detection and trailing worked**, but the braking + steering together tripped fault 4.
- Asks: (1) a decel limit that depends on |steer| (e.g. above 0.35 rad cap the slew-down at the level that never faulted), applied at all speeds, not only < 4 m/s; (2) H2H TRAIL / v_cap ramps that respect the same limit (no cmd jumps of > 2 m/s in 0.3 s); (3) check whether 622 brakes later/harder than 601 at the hairpin (s 6–8). We stop the box tests until this is in.

### P19. CORRECTION to P18 (user was right): fault 4 follows LOW SPEED + abrupt brake, not the steering
All 12/15–12/16 logs: every auto-mode command drop of >= 1.0 m/s within 0.3 s (v > 1.5 m/s), fault 4 within the next 0.4 s:

| start speed | steer < 0.25 | 0.25–0.45 | >= 0.45 (full lock) | all |
|---|---|---|---|---|
| < 3 m/s | 1/41 | 8/25 | 8/348 | **17/414 = 4.1 %** |
| 3–5 m/s | 0/177 | 3/431 | 13/854 | **16/1462 = 1.1 %** |
| >= 5 m/s | 1/1045 | 0/316 | 2/87 | **3/1448 = 0.2 %** |

- Within the same speed band, full lock is NOT worse than small steer (< 3 m/s: 2.3 % vs 2.4 %). The rate rises 20x from >= 5 m/s to < 3 m/s. Full-lock braking only looks guilty because low-speed braking happens in the hairpin/S.
- **1714 (race-mode test) also faulted with steer 0.18**: the race-mode HOLD cut the command 3 → 0 m/s at once at 3 m/s → please ramp the HOLD stop too.
- Fault events are at cmd drops of only 1.0–1.5 m/s in 0.3 s (3–5 m/s²), so the problem is the abruptness at low ERPM, not the size.
- **Revised ask (replaces P18 ask 1):** extend the brake-onset guard upward (brake_onset_vmax 4 → ~5.5 m/s, 16 of 36 faults are at 3–5 m/s) and make it stronger below 3 m/s (slew_low_down / onset), plus ramp the race-mode HOLD and the H2H v_cap. A steer term is optional. No VESC limit change.
- By brake size (cmd drop in 0.3 s, any steer; faulted / events): **< 3 m/s: 0.5–1: 13/911 (1.4 %), 1–1.5: 2/46 (4.3 %), 1.5–2.5: 8/28 (28.6 %)**; 3–5 m/s: 0.9 / 0.9 / 1.9 / 4.2 % (>= 2.5: 1/24); **>= 5 m/s: 0 / 0.7 / 0.5 / 0 % (>= 2.5 m/s drop: 0/149)**. → the rule is "abrupt braking at LOW speed", steer does not matter (user's reading). Suggest a speed-dependent decel cap: unchanged >= 5 m/s, gentler 3–5, much gentler < 3 (e.g. <= ~1 m/s per 0.3 s).
- Some of the 36 (12/16 01:27, 01:34, 13:42, 14:58) were around wall contacts, so the counts are approximate.

### P44. (05:45) build 66: **start delay 4.1 s (r pressed inside the CPU stall)**; solo laps 10.02–10.42 (slower than 65); box test: **no steering around (v18 OK)** but **5 VESC cuts incl. 2 at 5+ m/s**
| run | what | pack | laps | VESC | restarts |
|---|---|---|---|---|---|
| 1217_0534 | 66 solo | 16.6 | **16.03 (incl. 4.1 s start delay)** / 10.12 / 10.02 / 10.42 / 10.17 / 10.29 | 0 | – |
| 1217_0537 | 66 box tests | 16.5 | box laps | **5** | 3.0 / 7.0 s |

**USER (05:45): "출발 키 눌러도 바로 출발 안 함, 문제 있는 것 같음."** — 0534 timeline (node start = 0):
- +21 s grid prior "no start spot fits" → **course-wide start search** (repeated 6×, car at s 0.0–0.1, pose s flipping 0.0 ↔ 51.4 = right on the lap boundary).
- **+33…38 s CPU stall:** PF 6–9 Hz, cmd 8–15 Hz, 2–6 invalid poses/s, 8–14 gaps, load 5–7. `[diag]` top: **agent_node ~100 %, live_status.py (the new PLACE helper, tab 4) 29–42 %, drive_watchdog 28–38 %**.
- **+39.0 s `r`** (in the stall) → start gate: pose lost → held 0.2 s, then "standing with the localization lost" → held 3.4 s → again 1.1 s → **wheels +4121 ms**.
- 0537: `r` at +34.8 s, gate held 0.4 s → wheels +552 ms (still 0.5 s lost).
→ Ask: (1) find / kill the stall (live_status.py PLACE helper at 30–40 % CPU during the start → run it only while placing, or make it light; the course-wide search while standing); (2) the start gate must not hold > ~0.2 s when the car has not moved since a good pose (hold the last good pose instead of 'lost'); (3) start-spot prior must accept s 0.0 / the lap wrap.

**Solo laps (0534) 10.02–10.42 vs 65 9.89–10.13** (S1 0.88 vs 0.82, S2 1.35 vs 1.30); PF during driving 8–11 steps/s (p95 147–167 ms) — check whether the CPU load (live_status) costs lap time.

**Box tests (0537), H2H v18:** the evasion path was never used (path 0 in all 4418 rows) → **no steering around the box ✓**. But **5 VESC fault-4**:
- **2 at high speed (new):** straight s 18–20 at 4.6–5.8 m/s when the box is first detected at gap 3.3–5.0 m → v_cap 2.7–4.2 → cmd 5.78 → 4.18 / 5.25 → 2.72 in one step.
- 2 braking for a static object at 1.5–3.5 m/s (cmd 2.03 → 0.21; v_cap 0 at gap 1.6 m in the last corner).
- 1 restarting from 0 when the object moved (v_cap 0 → 2.24, cmd 0 → 1.49).
→ The speed cap must **ramp** (constant deceleration from the first detection, and ramped release), never step — per USER RULE fix by smoothing, not by slowing the clean laps.
- Restarts 3.0 s (no motion) / 7.0 s (pushing a wall detected ✓) — better than 6–37 s before.

### P43. (05:10) 65 (53 + start gate + shaper v2) = **50.95 s, clean**; 67 (738) = 51.24 s solo, loop-inside crash, then **H2H: crash side by side at the loop entry, evasion path still steering, 2 VESC cuts**
| run | # | model | pack | laps | 5 laps | VESC | crashes | restarts |
|---|---|---|---|---|---|---|---|---|
| 1217_0454 | **65** | 675 | 16.6 | 10.89 / 9.89 / 9.92 / 10.12 / 10.13 / 10.02 / 10.12 | **50.95** | 0 | 0 | – |
| 1217_0458 | 67 | **738** | 16.4 | 10.19 / 10.12 / 10.29 / 10.24 / 10.40, then H2H laps 17.75 / 17.35 | 51.24 | **2** | **2** | 7.0 / 11.9 s |
- **65:** start gate + shaper v2 cost nothing visible: lap 1 10.89, flying 9.89–10.13, 0 faults, no lap-1 hairpin crash. Sector medians = 53 (hairpin exit 1.06, loop 1.10). vs 0236 (50.21) +0.74 s, mostly lap 1 and S2 (1.30 vs 1.20).
- **738 is not faster on the car:** flying 10.12–10.40 (sim 9.875); **lap 1 10.19 = best lap 1 so far**. Loop clearance: 4/11 passes < 0.15 m; **crash 1 = loop inside s 36–37 at 5.95 m/s, H2H idle (GB)** = the same loop problem as 730.

**USER (05:10): "H2H는 아직도 박고 VESC 많이 꺼짐. 아직도 피하려고 조향하는 거 맞음? 피하려다 벽에 박네."** — answer from the log:
1. **Yes, the H2H evasion path still steers in this build** (v18 "speed only, no steering" is build 66, not on the car): `path = 1` four times (0.2–1.6 s each), side +1, the car moved to **d +0.45 … +0.64 at up to 4.15 m/s** (t 177, 178, 205, 221).
2. **Crash 2 (t 182) happened side by side with the opponent at the loop entry, with H2H in GB (no cap, path 0):** opponent "dynamic" at opp_d +0.75…+1.0, gap went 1.5 → 0 → −1.6 (overlapping), our car at **6.4 m/s**, then d −0.27 → **+1.1 into the left wall** at s 31–33. Here the steering is the RL policy itself reacting to the opponent in the LiDAR (and/or contact), not the H2H path. **H2H must keep a speed cap while overlapping (gap < 0)** — it dropped to GB.
3. **VESC cuts (2):** t 159.7 accelerating out of TRAIL at 1.6 m/s (cmd 2.02 → 2.87, current reversal); t 207.5 restart from a stop next to a static object (cmd 0 → 1.07) right after a 1.6 s evasion at 4 m/s. Both at low speed (USER RULE: don't fix by slowing).
4. Restarts 7.0 / 11.9 s (restart v17b not in this build).
→ For the training PCs / build 66: H2H v18 speed-only (no evasion path), keep a smooth speed cap while side by side (gap < 0), no 0-cap for a moving target, smooth low-speed restarts; 738 loop-inside fix before the race.

### P42. (04:50) 53 again with the 04:28 start procedure, **low pack 15.9 V**: laps 10.74 / 9.87 / 10.30 / 10.16 / 10.07 / 10.42 → **5 laps 51.14 s**, 0 faults, 0 crashes, 0 holds
- Pack 15.9 V at start (min 15.3) — below the 16.4 V rule (user warned, ran without a swap). vs 0236 on 16.6 V (50.21 s): +0.93 s; S2 1.34 vs 1.20, hairpin exit 1.11 vs 1.06, last corner 0.91 vs 0.84.
- Lap 1 10.74 with no hairpin crash (start procedure: node load 0.01 before start, [ready] OK, wheels +81 ms).
- H2H: no opponent interaction in the log (GB 1227 rows, TRAIL 1 row, v_cap never < 1).

### P41. (04:15) 63 (730) / 60 (apex floor) / 61 (H2H v17a boxes): **lap-1 hairpin crashes in both solo runs, curb/cone riding every lap, 7 VESC cuts (6 in H2H TRAIL), slow restarts** — user: "안전성이 하나도 없음, 하나도 개선되지 않았음"
| run | # | model | pack | laps | VESC | crashes | restarts |
|---|---|---|---|---|---|---|---|
| 1217_0352 | 63 | **730** | 16.6 | 9.72 (best ever) / 9.97 / 10.07 / 10.38 / 9.99 / 10.29 / 10.02 / 10.09 / 10.12 | 0 | **2** (lap-1 hairpin entry, loop) | user re-released |
| 1217_0358 | 60 | 675 + apex floor | 16.4 | 9.82 / 10.02 / 10.42 / 10.40 / 10.47 / 10.44 / 11.24 / 11.20 / 10.97 | 1 | **4** (lap-1 hairpin, S1 after restart, loop) | 5.8 / 16.3 / 6.7 / **37.4 s** |
| 1217_0403 | 61 | 675 + H2H v17a | 16.2 | box laps 11.83 / 23.52 / 24.14 / 10.65 / 20.5 | **6** | 2 (stuck at the box, loop-entry wall) | 8.0 / 5.2 s |

**1. Curb / cone riding (user: "연석 ㅈㄴ 밟고 꼬깔콘 밟으면서 감 — 그게 목적이라 그렇게 가는 거냐?")**
- The race line itself keeps ≥ 0.35 m (car centre → boundary) in every sector.
- The car does not: **last corner s 41.6–47.6: 0.31–0.36 m inside the line, clearance 0.05 m in 11–12 of 12 passes (every lap, every model incl. 53 0236: 5/6 passes < 0.15)**; straight s 17–29 ~0.15 m every lap (d −0.10). With a ~0.14 m half-width this is the wheels on the curb/cones every lap.
- 730 also: hairpin entry 4/13 passes < 0.20 m (2 contacts), loop 3/12 < 0.15 m.
- = **the policy learned to cut the inside because the training objective is lap time and the sim only punishes an actual collision** (or the cones/curb are not in the sim boundary). → Ask: body-clearance margin in training / reward (≥ 0.15–0.20 m from the real boundary incl. cones), check the cone positions vs the map (Final1215L), and report how much lap time the cut is worth.

**2. Lap-1 crashes (user: "처음 랩에서 박을 때도 많았음")** — both solo runs crashed in the first hairpin, 3.7–4.5 s after `r`:
- 63 (730): s 6.6 at 4.5 m/s (flying median s 6 4.2, s 7 2.7), **cut to the inside d +0.5 → +0.7** → inner boundary at s 7.8. One loc_valid 0 at s 6.6.
- 60: s 8.3 at **3.37 m/s (line 2.47, flying 2.0)** with full left lock → understeer → **outer wall d −0.74** at s 9.3–9.7. Released while "standing with the localization lost".
- On lap 1 the car arrives at the hairpin **faster / later on the brakes than on flying laps.** Hypotheses to check: RMA history (240 steps) still holds the standstill + launch on lap 1 → wrong z; pose not settled at release; launch profile. (53 0130/0236 lap 1 did not crash.)

**3. Restarts still slow / restart next to the wall hits again** (60): 5.8 / 16.3 / 6.7 / **37.4 s ("last resort tier", 32 searches)**; RESTART 1 at s 9.9 with wall 0.30 and full right lock → wall again at s 12.4 and then **cmd 5.25 into the wall** (no push-wall stop). 61: "standing with the localization lost" 6×, RESTART "moved 0".

**4. H2H v17a did not fix VESC cuts (6 / 6 in TRAIL)** — v_cap → **0** at gap 0.6–1.4 m **even with the person walking 1.4–2.1 m/s**; v_cap flickers 0 ↔ 1.1–1.7 as the object flips "new" ↔ "dynamic"; the car is at 2–3.5 m/s → hard brake → fault-4. Per USER RULE: the trailing cap must not step to 0 for a moving target; match its speed smoothly.

**5. H2H steering toward the wall (user: "장애물 보고 피하려고 조향 꺾다가 벽에 박을 뻔")**:
- static box on the straight (t 60.9): went around at **d +0.62 with gap 0.31 m at 1.8 m/s** (no straight stop), stopped next to it, stuck (HOLD 1, RESTART 8.0 s "moved 0");
- loop entry trailing a person (gap 1.0, t 82.8): moved **d +0.05 → +0.54 into the left wall at s 32.3** (HOLD 2).

**6. Loop inside wall** (63 and 60): s 36–38, d +0.35..+0.45 at 3.3–5.5 m/s → inside wall.

**7. 60 (apex floor) is not faster:** laps 9.82–11.24, worse each lap; hairpin exit 1.16 vs 53 1.06. **730 is the fastest when it stays on the track (9.72)** but has the least clearance.

### P40. (02:50) 53 again = **5 laps 50.21 s (new best)**; 58 (grip guard v2) = **5 crashes all at the hairpin exit → S1 (map x 13–15)**, 1 VESC cut, restarts still 6–8 s
| run | # | pack | laps | 5 laps | faults | crashes / holds |
|---|---|---|---|---|---|---|
| 1217_0236 | **53** | 16.6 | **10.56 / 9.76 / 9.89 / 9.89 / 10.11** | **50.21** | 0 | 0 |
| 1217_0240 | 58 | 16.5 | 11.02 / 11.02 / 10.02 / 10.03 / 10.27 / 10.04 / 10.11 / 10.14 | 52.38 (first 5) | **1** | **5 crashes, 7 holds** |
- 53: `r` after `[ready] OK` → lap 1 10.56 (was 10.84). 0.21 s to 50.0.

**USER (02:50): "벽에 계속 박고, 박고 헤딩 돌려도 잘 안 가고, 헤어핀은 아직도 거의 멈췄다 가고, x = 15 구간에서 속도·랩타임 손해 심하고 거기서 충돌 많음, VESC 한 번 꺼짐."** Findings (58, 1217_0240):
1. **All 5 crashes are the same pattern at the hairpin exit → S1 (s 9.6–12.4, map x 13–15):** apex at **1.5 m/s with full LEFT lock** (s 8.6–9.3, cmd 1.4–1.8) → steer flips to **full RIGHT lock at s 9.6–10 while cmd jumps to 3.5–4.2** → the car slides out d −0.1 → −0.3 → −0.48 → right (outer) wall at s 10.2–12.4. In 53 the same transition did not slide (car 3.08 m/s at s 10, no crash) — it is on the edge every lap.
2. **Hairpin "almost stops":** car speed s 8–9 = **1.7–2.0 m/s vs race line 2.47–2.77** (cmd 1.64 at s 8), both 53 and 58. Then a hard re-acceleration at full opposite lock = the slide in (1). → Ask: carry more apex speed (≥ 2.3) and **ramp the throttle with the steering flip** (no 1.6 → 4.0 step at full lock).
3. **x ≈ 15 loss:** 58 s 11–12 car 1.7–1.8 (line 2.6–2.9), s 14 2.0 (line 2.47); hairpin exit sector 1.16 vs 53 1.06, S2 1.36 vs 1.20.
4. **VESC fault-4 (t 132.6):** +23 A → −5 A at 2 m/s while cmd rose 1.32 → 3.31 → motor off 3 s → **the car coasted into the wall with full right lock (crash 1)**.
5. **Grip guard v2 did not prevent the slides:** 42 CUTs (R 22 at S1 caps 2.8, H 20 after standstill caps 2.5) — the slide already starts at s 9.8–10.4 (d −0.1 → −0.25) before / under the cap. It is not the fix; the apex-exit speed profile is.
6. **Restart still 6.4–8.1 s** (5 restarts; target 1–4 s) and **a restart next to the wall hits it again** (RESTART 1 at s 10.5, wall 0.29 m, full right lock, cmd 2.5 → wall again after 1.3 s). RESTART 3 "moved 0", standing 6.9 s. After the user re-placed the car: "standing with the localization lost: no start until the pose is back" → HOLD 6 → HOLD 7 → RESTART 5 after 8.0 s. = the user's "헤딩 돌려도 잘 안 감".

### P39. (01:50) 53 / 55 / 56 on the 01:20 build: **53 = 5 laps 50.40 s from a standing start (best so far, laps 9.77 / 9.87 / 10.00 / 9.92)**; 703 (56) slower + 2 VESC cuts + 2 S1 wall hits with slow restarts
| run | # | model / rule | pack | lap 1 (standing) | laps 2–5 | **5 laps** | faults | holds |
|---|---|---|---|---|---|---|---|---|
| 1217_0130 | **53** | 675 + fast release (race default) | 16.6 | **10.84** | **9.77 / 9.87 / 10.00 / 9.92** | **50.40** | 0 | 0 |
| 1217_0135 | 55 | 53 + grip guard ON | 16.5 | 12.22 (no start until the pose was back, standing loc lost) | 9.95 / 10.04 / 10.32 / 10.09 | 52.62 | 0 | 1 start hold |
| 1217_0139 | 56 | **703@25M** | 16.4 | – | 10.25 / 10.24 / 10.31 / 10.79 / 10.23 / 10.32 / 10.29 | – | **2** | **2 (14.0 s / 11.2 s)** |
Sector medians 53 / 55 / 56: hairpin entry 1.09 / 1.20 / 1.15, hairpin exit 1.05 / 1.15 / 1.17, S1 0.78 / 0.79 / 0.78, S2 1.20 / 1.24 / 1.29, loop **1.07 / 1.10 / 1.26**, loop exit 0.81 / 0.77 / 0.76, last 0.84 / 0.86 / 0.87.
- **675 + fast release (53) on a fresh pack is the race choice: 50.40 s.** 0.40 s to the 50.0 target; lap 1 (10.84) is 1.0 s slower than the flying laps.
- **55 grip guard never fired (0 CUT)** and the start lost 1.4 s on "standing with the localization lost" → no gain shown; 53 had 0 grip-shadow events too.
- **703 (56) is not faster on the car:** flying laps 10.23–10.31 (675: 9.77–10.0), the loop is 0.2 s slower (1.26 vs 1.07).

**USER (01:50): "VESC 한 번 꺼졌고, 박았을 때 헤딩 돌렸을 때 아직 회복이 잘 안 되는 것 같음."** Run 56 timeline:
1. t 46.8 hairpin exit s ≈ 10: **VESC fault-4** — cmd 2.60 → 0.97 at 3.3 m/s with full lock (+0.50), motor −5..−7 → −12 A (a policy cut at full lock, same P32 pattern; the shaper did not stop it).
2. After the 3 s cut the car stood at s 10.3, then started from 0 with **full right lock (−0.47) and cmd 3.2–3.6** → slid out d −0.05 → −0.45 → **S1 wall at s 11.2–11.5** (grip shadow logged u 3.2–3.7 → 2.5–2.8 at steer 0.50 = it WOULD have cut here) → HOLD 1.
3. **RESTART 1 took 14.0 s** (crash timeout tier, 4 searches); the car was placed 0.14–0.18 m from the S1 wall, started with full lock −0.50 at 1–2 m/s, stayed 0.11–0.20 m off the wall and **hit it again at s 12.4 after 2 s** → then pushed the wall at **30 A with the wheels at 1.15 m/s (cmd 4.7)** → **VESC fault 2** → HOLD 2 → **RESTART 2 after 11.2 s**.
→ Recovery problems: (a) 11–14 s per restart (target ~1–4 s; v17 "near-wall 4 s" fix not in this build), (b) a restart next to the wall drives straight back into it at full lock — after a restart limit speed / lock until the wall clearance > ~0.3 m, (c) detect "pushing the wall" (30 A, wheels slow, scan not moving) and stop instead of driving 30 A into it (= VESC cut), (d) starting from 0 at full lock in the hairpin exit = slide → the grip guard should be ON (not shadow) for restarts at least.

**Where to gain next (for 50.0 s):** (1) lap 1 / launch: 10.84 vs 9.8–10.0 flying (≈ 0.9 s) — the 30 s ready wait, straight placement, fast release are in; the launch itself is current-limited. (2) consistency: 53's 4 flying laps span 9.77–10.00 → matching 9.77 every lap = −0.4 s. (3) hairpin entry 1.09–1.20 and S2 1.20–1.29 remain the slowest vs their best (1.02 / 1.15).

### P38. (12/17 00:45) runs 53 / 42 / 43 / 47 on the 00:20 build (675, H2H active): **53 = new best lap 9.86 s, fast release works (+67 ms handover, +90 ms wheels)**; H2H obstacle laps: 4 VESC cuts + a swerve toward the wall; 47 controller slower
| run | # | what | pack | laps | VESC cuts | notes |
|---|---|---|---|---|---|---|
| 1217_0024 | **53** fast release | 16.6 | 12.30 (incl. wheels-up s/r) / **9.86 / 9.94** / 10.17 / 10.22, then obstacles | 2 (both in the obstacle laps) | mux handover +67 ms, wheels +90 ms after `r` (was ~250) → keep |
| 1217_0027 | 42 hairpin H | 16.5 | 11.14 / 11.42 / 10.17 / 10.37 / 10.39 / 10.47 / (15.18 obstacle) | 1 | |
| 1217_0031 | 43 hairpin V | 16.4 | 10.14 / 10.17 / 10.44 / 10.39 | 1 | |
| 1217_0034 | 47 hsc C | 16.2 | 12.22 / 10.79 / 10.76 / 10.94 / 10.99 / 10.79 / (obstacles) | 0 | controller engaged only 1–10 steps per pass, handed back ("off the reference" ed 0.13–0.17 m / "stale scan" 61–68 ms / "entry off the reference"); S2 1.64 s → **0.6–0.8 s/lap slower → do not run 48 until 47 follows** |

**USER (00:50): "x = 15에서 많이 밀리고 그랬음. 뭔가 안 맞는 듯."** (the hairpin / S zone, s 4.8–16.9) — the 47 controller's reference table does not match where the car really is there:
it hands back after 1–10 steps "off the reference" (ed 0.13–0.17 m, heading −4..−6°) and "entry off the reference", and clearance dropped to 0.25–0.27 m at s 6.6–6.8; laps 10.8–11.0.
Please check the table vs the car's actual line in that zone (map / localization offset there? the car slides wider than the table), before 48 or any table-based controller.

**USER (00:45): "H2H에서 VESC 꺼지고, 장애물 보고 조향 틀어서 박을 뻔한 적 있었음."** — All 4 cuts = fault 4 at 16.1–16.4 V, all in H2H TRAIL with an obstacle / person, **still with the new VESC shaper on**:
1. **53, t 118.4 (s 21.6, straight):** standing behind a STATIC object (gap 1.75–1.89 m), v_cap jumps 0 → 1.09 → 0.10 → 0.30 → 1.05 → 1.58 within 0.8 s (static object, gap stable) → the car is started at **30 A with full steering lock (−0.49)**, then cut again → −13 A → cut. **v_cap flickers for a static object at a constant gap.**
2. **53, t 123.1 (s 24, straight):** following a slow object (opp_vs 1.96 → 0.35 in 0.6 s), v_cap 2.87 → 0.74 in 0.7 s at 2.9 m/s → −13 A → cut.
3. **42, t 109.9 (s 45.2, last corner → start straight at 6.1 m/s):** GB, then a NEW object at gap 1.45 m appears (hyst) → v_cap 0 → cmd 5.77 → 0.55 → cut. The object was seen only at 1.45 m at 6 m/s (late detection around the last corner).
4. **43, t 121.3 (s 23, straight):** following, opp_vs 2.26 → 0.78, v_cap 3.06 → 0.62 in 0.7 s at 2.4–2.9 m/s → −18 A → cut.
→ The shaper (brake onset ≤ 0.7 m/s below the wheels, 0.30 m/s per message) does not prevent it. The cut happens at the FIRST brake step after 30 A of drive (+30 → −13 A in one VESC sample).
  Ask: no drive → brake reversal in < ~0.3 s below 4 m/s (coast at 0 A first), v_cap must not flicker for a static object (hold the stop until the gap grows), earlier detection
  around the last corner, and test these exact 4 moments in the car-replay sim.

**Swerve toward the wall (53, t ~116.5–117.5, s 18–21.6, straight):** a new object ahead at gap 3.9 → 1.8 m, the car moved LEFT d +0.13 → +0.44 → +0.70 → +0.85 (wall 0.35 m) with steer +0.42 then full lock −0.50 while braking 4.4 → 0.7 m/s, and stopped 0.35 m from the wall at d +0.85. The evasion path took the car toward the wall instead of
staying on the line and stopping → please check the avoid side choice / wall margin of the evasion path for objects on the straight (side −1 chosen, opp d +0.30–0.42).

### P37. (00:00) 38 / 40 / 39 on the 00:40 build (675 + one rule, A/B in-run): **38 gave the first 9.x long-route laps (5 laps 50.80 s)**; 39 ended in the wall (3 hits); the rules almost never fire
| run | # | rule | pack | laps (lap 1 standing) | 5 laps from start | faults | crashes |
|---|---|---|---|---|---|---|---|
| 2344 | 38 | S2 steer lead 15 ms | 16.6 | 10.79 / **10.01 / 9.97 / 10.04 / 9.99** / 10.02 | **50.80** (best today) | 0 | 0 |
| 2347 | 40 | S2 floor step C | 16.5 | 13.53 (VESC cut) / 10.04 / 10.04 / 10.04 / 10.17 / 10.07 | (53.8) | 1 | 0 |
| 2350 | 39 | S2 steer lead 25 ms | 16.3 | 10.12–10.37 (+ 2 restarts) | – | 0 | **3** |
- **The rules hardly fired:** 38 lead = 1 pass / 8 steps in 2 ON laps; 40 s2 floor = 3 passes / 6 steps in 1 of 2 ON laps; 39 lead = 2 passes / 14 steps. In 38 the OFF laps (10.01 / 9.99) = ON laps
  (9.97 / 10.04) → **the 9.x laps are 675 itself on a fresh pack + straight placement, not the rule.** The gates (|ey| ≤ 0.10–0.12, |epsi|, wheel window) are too strict to test anything → please widen
  them or move to the zone floor (49/50) / whole-zone controller (47/48), and report how often each rule fires in the car-replay sim BEFORE the car run.
- **User (00:00): "이번에도 박으면서 끝났음."** 39 (2350) hit the wall 3 times — **all three = sliding OUTWARD at full steering lock while too fast for the grip** (understeer):
  1. lap 1, loop exit s 38.9: localization invalid through the loop (s 34–37.7, "driving on LiDAR only"), re-acquired at 37.7, then full lock at 4.3 → 2.4 m/s, d −0.57 → −0.78, wall.
  2. right after RESTART 1, last corner s 42.4: accelerating to 3.9 m/s at full left lock (0.49), d −0.79 → −0.89, wall (same spot as 651's 2 hits).
  3. END, a rule-OFF lap: hairpin exit → S1, s 10.5–10.9 at **3.4–3.5 m/s with full right lock** (line speed 2.9), d −0.20 → −0.47, wall at s 12.4. → the policy accelerates out of the hairpin
     faster than the tyres hold. Same car / pack in 38 had no hit → grip margin is thin; the x≈15 optimisation must keep a lateral-grip limit (speed vs lock) — faster AND inside the grip.
- 40 (2347) VESC fault-4 in lap 1 at the hairpin exit s 10.8: accelerating at 30 A, then policy cmd 3.55 → 2.06 at 2.9 m/s full lock → −27 A → cut 3 s (= P32 pattern, still unfixed; lap 13.53).
- Localization lost 6 / 9 / 8 times per run ("driving on LiDAR only"), mostly in the loop.
- Next per plan: 41 ↔ 37 starts, 32. **Suggest 675 (37) itself on a fresh pack as the current race choice: 50.80 s.**

### P36. (23:20) 36 (674) and 37 (675) on the car: both beat 622 (5 laps 51.49 / 51.44 vs 622 52.2–53.1), 0 faults — and USER: optimise the x ≈ 15 hairpin + S to the extreme
| run | model | lap 1 (standing) | laps 2–5 | **5 laps from the start** | best | faults / holds |
|---|---|---|---|---|---|---|
| 2305 | **674** (36) | **10.75** | 10.12 / 10.22 / 10.29 / 10.11 | **51.49** | 10.11 | 0 / 0 |
| 2312 | **675** (37) | 11.05 | 10.14 / 10.05 / 10.14 / 10.06 | **51.44** | **10.05** | 0 / 0 |
| 622 (1709/1940/2018/2159) | 24 | ~11.2 | 10.14–10.69 | 52.2–53.1 | 10.14 | – |
→ **both are a step up from 622; 675 has the best flying laps, 674 the better launch (10.75 vs 11.05).** Sector medians 674 / 675 / 622(2122):
hairpin entry 1.13 / 1.17 / 1.12, hairpin exit 1.09 / 1.03 / 0.98, S1 **0.82 / 0.84** / 0.95, S2 1.27 / 1.32 / 1.24, straight 1.73 / 1.71 / 1.77, loop 1.13 / 1.17 / 1.13, loop exit **0.76 / 0.78** / 0.83.

**USER (23:15): "x ≈ 15 근처 코너링 및 S자에서 랩타임 손해를 굉장히 많이 보고 있음. 속도를 너무 많이 줄이는 듯. 저기만 극한의 최적화 —
오버피팅, 파인튜닝, BC, PPO, 룰베이스, 모든 방법을 동원해서 최적화하면 9초대 가능할 듯."**
The data agrees — x ≥ 13 on the raceline = **s 4.8–16.9 (hairpin + S1 + S2, 12 m of 47.6 m = 25 % of the track) takes ~4.3 s = 43 % of the lap**.
Car speed (2312 675, median per 1 m) vs the raceline speed:
| s | x | line v | car v | policy cmd |
|---|---|---|---|---|
| 7 | 15.7 | 2.89 | 2.51 | 2.09 |
| **8** | 16.0 | 2.47 | **1.98** (p10 1.60) | **1.69** |
| **9** | 15.6 | 2.77 | **1.84** (p10 1.57) | 3.13 |
| 11 | 14.0 | 2.60 | 2.69 | **2.02** |
| 12 | 14.2 | 2.94 | 2.59 | 3.14 |
| 14 | 15.2 | 2.47 | 2.23 | **2.02** |
- The policy commands **1.7–2.0 m/s at s 8, 11 and 14** (below the line's own 2.5–2.9) and then 3.1 again in between → **brake / accelerate / brake / accelerate through the whole x ≈ 15 zone**; at the hairpin
  apex (s 8–9) the car is 0.5–0.9 m/s under the line speed. 622 (2122) does the same (1.94 at s 9, 2.31 at s 12).
- **Request (all methods, this zone only — overfit is OK, it is one fixed track):** fine-tune 674/675 with the reward / curriculum focused on s 4.8–16.9 (PPO), BC from the
  best car passes + a min-time profile, a rule-based speed floor / speed table for s 4.8–16.9 blended with the policy (no brake below the floor unless the wall is close),
  steering lead for S2 — whatever gets there. Target: **hairpin + S ≤ 3.8 s (now 4.25–4.35)** → ~9.7–9.8 s laps on the long route.
  Measure on the car by sector; keep 0 VESC faults (no sudden decel below 4 m/s — P32).

### P35. (23:05) USER: EMERGENCY — opponent now 10.6 s (10.8 an hour ago), still improving; long route ceiling ~51.2–51.6 s is no margin → shortcut (35) first tonight; `docs/HANDOFF_1216_2100.md` §00000

### P34. (22:55) USER: 5-lap target is ≤ 50.0 s (not 52.0 — that is what we already do) → 9.x every lap + better launch; `docs/HANDOFF_1216_2100.md` §000

### P33. (22:30) USER: quarter-final opponent laps 10.8 s WITH the shortcut — we need a sure win; without the shortcut squeeze hairpin / S, straight, start to the limit → `docs/HANDOFF_1216_2100.md` §00

### P32. (22:15) VESC still cuts out in H2H following (2204, 21:53 build) — 5 × fault 4 in 2.5 min; plus 29 (hpa) not faster
**User: "자꾸 VESC가 꺼지는 문제" + "장애물 역할 사람이 천천히 달려서 꺼지나? 만약 정지해야 하는 상황이면 어떡함? 여기서는 VESC 꺼지잖아."**
All 5 faults = **code 4 (ABS over current)** at 16.1–16.3 V (**not the battery**), each exactly at the START of a brake at low speed:
| t | state | what happened in the 0.4 s before | speed | motor current step |
|---|---|---|---|---|
| 56.1 | GB (no opponent), S2 s 15 | policy cmd 3.7 → 2.0 | 3.0 | +10 → −10 A |
| 105.6 | TRAIL, straight s 21.6 | opp_vs 1.8 → **−0.1** (noise), v_cap 2.7 → **1.36**, gap 1.84 | 3.2 → 1.8 | −11 → −7 A, Iin −6 |
| 119.3 | TRAIL, loop s 36 | opp_vs 2.1 → 0.5 → −0.1, v_cap 1.8 → 0.6 → **0** | 2.0 → 1.3 | −20 A, Iin −12 |
| 124.1 | TRAIL new target, s 40 | GB at 4.3 m/s → TRAIL gap 2.5 → 1.4 in 0.2 s, v_cap 2.2 → **0** | 3.9 → 2.6 | +30 → −9 A |
| 142.8 | TRAIL slow follow, s 23 | crawling 0.5–0.7 m/s, v_cap 0.7 ↔ 1.5 | 0.7 → 0.5 | +10 → **−31 A**, Iin −18 |
- Pattern = same as today's earlier faults: **any sudden speed cut below ~4 m/s → the VESC speed PID asks a big brake (regen) current in one step → ABS over current.** The 21:15
  "gentle STOP below 3 m/s" is not enough: the cap itself still drops to 0 / 1.4 in 0.2 s, and opp_vs noise (1.8 → −0.1) makes the cap jump.
- The slow person (0.5–2 m/s) made it happen more often, but a real race has slow / stopped cars too → **the stop itself must not trip the VESC.**
- Ask (no VESC limit changes, user rule): (1) limit the commanded DEcel below ~4 m/s in software (e.g. ≤ 2–3 m/s² ramp on `speed` sent to the VESC, also for STOP / v_cap = 0 / policy cuts), since we brake earlier anyway with gap ≥ 1.8 m;
  (2) below ~1 m/s send speed 0 via a ramp / or coast (no hard brake) and hold with a small brake; (3) low-pass the opponent speed (opp_vs 1.8 → −0.1 in one frame) and
  rate-limit v_cap changes; (4) check in the VESC log whether the PID brake on a step to 0 at low erpm is what spikes (current −31 A from +10 at 0.7 m/s). Please test in sim
  with the car's VESC model / replay these 5 moments.
- 29 (hpa, 2156): laps 10.24–10.54 (median 10.44), hairpin+S 4.55 vs 622 (2159) 4.45 → **not faster**. 2159 622: 10.19–10.69 (median 10.34).
- 2204 holds: start gate 10 s (object within 1.6 m), race HOLD 1 → restart after 13.5 s, HOLD 2 (driving command, no motion).

### P31. (21:50) USER: "출발에서 더 가속 빠르게 주면서 갈 수 있을까? 출발에서 버리는 랩타임도 많은 것 같음" — standing start
Measured (2122 / 2127 / 2018 / 1940, from the first wheel motion):
- `r` → wheels turn: 0.03–0.05 s (no software delay). The command is already 7.3–8.0 m/s from the first sample (the 6 m/s² slew is not limiting).
- Wheel speed: 2 m/s @ 0.47–0.60 s, 4 m/s @ 1.17–1.35 s → **~3 m/s² launch**. 6–7.5 m/s only after the first corner (5–7 s).
- **VESC motor current during the launch is flat at ~30 A (26–34 A) for the whole first 1.6 s, duty 0.06 → 0.30** → the launch is limited by the motor current limit, not by our code.
  ⚠️ User rule: do NOT raise / disable VESC protection or current limits — so the answer cannot be "more current".
- First lap 10.9–11.3 s vs flying 10.1–10.3 → **~0.9–1.1 s lost once per race** (not per lap).
Ask (lab PC / 5090): anything that gains at the start WITHOUT touching the VESC limits — e.g. (a) where we place the car / which line the first 10 m take
(straightest path, no steering while current-limited), (b) traction: no wheel spin at 30 A? (check erpm vs odom in the first 0.5 s), (c) the first corner entry speed
on lap 1 (policy brakes as if at full speed?), (d) the start kick / start gate / race-mode start logic adding any delay. Report the expected gain in seconds.

### P30. (21:40) candidate runs on the 21:15 build: 622 2122 / 228 2127 / 651 2130 — no candidate beats 622 on the car
| run | model / line | laps | hairpin entry / exit / S1 / S2 (median) | sum |
|---|---|---|---|---|
| 2122 | 622 / l1207 | 10.14 10.17 | 1.12 / 0.98 / 0.95 / 1.24 | **4.29** |
| 2127 | 228 / l1207 | 10.31 10.19 10.34 10.24 10.44 | 1.15 / 1.05 / 0.90 / 1.32 | 4.42 |
| 2130 | 651 / cx178 | 10.67–10.97 | 1.05 / **1.30** / 1.01 / **1.42** | 4.78 |
- **651 (sim 10.12) is 0.5–0.8 s/lap slower on the car** — the cx178 family (645, 651) loses the hairpin EXIT (1.30 vs 0.98) and S2 (1.42 vs 1.24) on the car every time, and
  651 also **slides outward in the left loop** (s 32–36 d −0.32 / −0.42, car centre 0.00–0.07 m from the outer wall; same loop line as l1207!) and hit the wall twice
  at s 42.6. Battery was 15.9 V (low) but 622/228 at 16.1 V were 0.5 s faster — not the battery alone. **The sim over-rates the cx178 models: please find why
  (exit traction / speed out of the apex? the car's actual turning radius at 1.0 m apex?) before more cx178 training.**
- 228 (apex-speed reward) = 622 within noise; S1 0.90 better, hairpin exit / S2 worse.
- **Good news: the 21:15 race-recover fix works on the car** — 651's 2 wall hits: RESTART after 9.4 s and 9.8 s by itself (crash tier, no loc_gui); HOLD 1 at the start 2.4 s.
  Still 9–10 s per hit: can it be faster (the race lost ~10 s each)?
- Next per RUN_TODAY: 29 (hpa hard-coded hairpin), 24 again, then the H2H tests. Fresh pack first.

### P29. (21:20) USER: do not freeze 622 as the final model — keep cutting lap time (9.x); candidate queue on top of RUN_TODAY → `docs/HANDOFF_1216_2100.md` §0

### P28. (21:00) run 2046 (645, cx178 line) + FULL HANDOFF → `docs/HANDOFF_1216_2100.md` (all car problems in one list, user: "지금으로는 안 돼, 트래킹·H2H 더 발전, 랩타임 9초대"; the 9.x team used the shortcut)

### P27. URGENT (20:30): run 2018 — stopped for a person on the straight and NEVER restarted (user: "이번에도 안 가네, 사람 지났는데 안 가, 진짜 이러면 안 된다고")
Log `logs/run_1216_2018_extracted` (+ `agent_node.log`, `h2h_1216_201918.csv`). Car f8800983 (19:40 build), 622 H2H race config. t = s from bag start (abs = t + 1797419923.825).
- Laps 10.26 / 10.27 / **10.15** / 10.29 / 10.26 before the stop (clean). VESC fault 4 at t 123.9 (s 40.3, 4.8 m/s, 15.7 V); battery 16.0 V at start (user had no fresh pack), **min 13.7 V**.
- t 135–143: a person on the long straight. H2H trailed / stopped correctly (gap 1.0–1.6 m), the car restarted once (t 140.5), stopped again at t 143.0 at **s 27.4** (gap 1.43, cap 0).
- **t 145 onward the H2H stage passes the speed (act_v_after 2.8 → 5.2; from t 151 GB, 0 tracks, act_v_after 6.5), but `driving.csv` agent_speed = cmd = 0.0 and steering 0.0 for 30 s** until the user ended the run (t 173.6). loc_valid 1 the whole time; standstill hold active from t 143.5 (pose 2.77 6.27 170°, PF 0 steps/s).
- **The start gate does not look like the cause from the log:** the ±20° cone returns are at 0.81–1.6 m and lie ON mapped walls (distance to the Final1216L walls ≤ 0.10 m with the held pose) → `blocked` should be False; dead-ahead < 0.45 m: none. The person (t 139.5, 1.2–1.5 m, 0.5–0.8 m off the walls) may have set `start_block_obj` (sticky → 60 s limit) but the car moved after that (t 140.5–142.6). Second stop at t 143: person 2.1 m ahead (outside 1.6 m).
- Remaining suspects (no log line explains it; the agent log ends at t ~163 without a message): (a) the H2H STOP latch (`h2h_stopped`) — logged act_v_after may be written BEFORE the latch zeroes the action; release needs `not fb_now and preview valid and mode GB` for 0.25 s — if `fb_now`/`preview[-1]` is stale during the standstill hold (PF 0 steps/s) it never releases, and `h2h_stop_lost_max` only fires when preview is invalid → deadlock; (b) `lost_stop` (line ~1179) if `lost_for` grows while the PF is frozen by the standstill hold; (c) start gate with the agent's own `last_valid_pose`.
- **USER VERDICT (20:35): "지금 문제가 많음. 이런 상황은 빈번할 텐데 지금 트래킹 알고리즘 중 H2H 알고리즘이 ㅈㄴ 구려."** People, marshals and slow cars on the track are NORMAL in the race. Today's H2H failures on the car, all in one list (every one is a lost race):
  1. **Does not go again** after a stop: 1746 (box removed), 2002 (re-placed in the loop, 30 s), **2018 (person left, 30 s, no log line)**.
  2. **Following = stop-and-go** (1940: 4 stops / 20 s; 2002: 8 stops) → also the VESC-fault trigger.
  3. **Sudden cut + swerve when a car appears** on the straight (2002: 7.6 → 3.8 m/s in 0.2 s, steering −0.49 on the straight).
  4. **Stops far too close** (2002: 0.07 m and 0.1–0.25 m behind the car) → then the pose is thrown away ("lifted") → 13 s blind full-lock driving.
  5. **Agent output frozen 1.0 s** on localization loss (2002) → loop wall.
  6. Opponent speed estimate noisy (0.8 m/s box seen as −1 … +4.5 m/s).
  **Ask the H2H owners to treat these 6 as the spec**, give one replay per item from today's bags (1746, 1940, 2002, 2018) showing it fixed, and report which ones are NOT fixed in the 21:00–21:30 build. Simple + robust beats clever: e.g. follow = v_opp_filtered with a gap controller and NO full stop while the leader moves; any hold has a timeout + log line; never drive blind.
- **Ask: replay t 135–174 of this bag through agent_node (sim / replay) and log WHICH stage zeroes the speed; then make every hold have a timeout + a log line.** This is the 3rd "doesn't go" today (1746, 2002, 2018) — the user's top complaint now. In the race nobody may touch the car: any hold must end by itself.

### P26. URGENT (20:15): run 25 (2002, 638 H2H) driven like a real race against a second car — 2 crashes, both localization + H2H; race-mode restart failed
Log `logs/run_1216_2002_extracted` (+ `agent_node.log`, `h2h_1216_200301.csv`, `watchdog.csv`). Car f8800983 (= 19:40 H2H build), 638@50M H2H + race mode. Battery 16.2 V at start (below the 16.4 V rule — user drove anyway), min 15.3 V under load. t = s from bag start (abs = t + 1797418944.455).
User: "상대차 보고 당황해서 방향 꺾고 바로 로컬 깨져서 박은듯. 그 이후에 헤딩 돌리면 바로 출발 안 하네, 멈췄음."
- **No-contact laps: 10.18 / 10.19 / 10.21 / 10.37 / 10.66** → 638 ≈ 622 (1940: 10.14–10.34). Not faster on the car.
- **Crash 1 (t 120.7–126, straight → loop):**
  1. t 121.1 opponent detected 7.8 m ahead on the straight (s 26, moving ~4 m/s). TRAIL cut the command **7.6 → 3.8 m/s in 0.2 s** (act 7.62 → 3.80 at t 121.8), then the speed see-saws 5.1 ↔ 5.7.
  2. **t 122.2–122.6 on the STRAIGHT: steering −0.49 / −0.47, d +0.04 → +0.53 m** = the swerve the user saw. H2H still TRAIL (not an overtake). Please find which part produced it (policy reacting to the LiDAR car? preview/evasion path while TRAIL? `path`/`side`/`D` columns in the csv).
  3. Loop entry: pose steps 0.5 m, e_y +0.47; t 124.2 (s 34) "localization lost: driving on LiDAR only".
  4. **t 123.97–124.94: the agent output was FROZEN for 1.0 s** — `ackermann_cmd` steering exactly 0.3767 for 40 messages while the speed ramps down 0.1 / 0.075 per message (fallback decay); scans and PF poses kept arriving normally. In the left loop at falling speed the held +0.38 tightened the car into the INSIDE wall (d +0.05 → +0.91). At t 124.97 the first new action was full right (−0.4995) — too late. **The stall watcher printed nothing** (threshold > 1 s?). Suspect: the localization-lost path (global search / PF re-init) blocks the inference loop. **Must never block the control loop.**
  5. HOLD 1 ("wheels turn, scan frozen") → user re-placed the car in the loop → **27 global searches in 30 s, never accepted ("lead 0.02–0.06", "share 0.80")** → user had to click loc_gui ("hold ended by a hand-given pose"). Real race: no clicking allowed. Loop is symmetric → the global search is ambiguous there. Ask: after a crash, prefer candidates near the crash place (the marshal puts it back right there) and the last good pose/heading; accept the best one near the crash place after N searches instead of waiting forever.
- **Crash 2 (t 222–243, loop exit, following the slow opponent):**
  1. Stop-and-go following again (opponent slow): stops at t 192, 195.6, 201.4 (gap **0.07 m**, near contact at the hairpin), 205.9, 210.1, 213.1, 216.7, 224.
  2. t 224–230: stopped at s 40.3 with the opponent **0.08–0.25 m** ahead (gap even −0.33). t 230.2 log: "standstill hold released after 5.6 s: **61 % of the beams through the map walls (lifted / carried?) → pose invalid**" — the beams were blocked by the opponent right in front, the car was NOT lifted.
  3. **t 230–243: pose invalid but the car DROVE on LiDAR only at 3.5 m/s with full right lock (−0.47…−0.50) for 13 s** (pose jumping s 29 / 44 / 0.7 / 42), then HOLD 2 at a wall. Ask: (a) beams blocked by a tracked object must not count as "through walls"; (b) with pose invalid the car should hold / creep, not drive 13 s blind on full lock; (c) do not stop 0.1–0.25 m behind a car — keep ≥ 0.5 m.
- **VESC fault 4 (t 198.6, s 4.8 hairpin entry, v 2.5, cmd 2.34 → 1.54, I −15.5 A, 15.3 V)** while trailing (H2H cut + low battery).
- **User (20:20): "위치 찾기 27번 말고, 기존 위치라고 대충 생각하고 가기로 한 거 아니었음?"** → The current relocator (`utils/relocalize.py`, RACE_MODE_1216 §3) uses the crash place only as a filter: near it (prior_r 4 m) it STILL needs lead ≥ 0.15 over the other places near it. In the loop (a circle) every pose along the circle within 4 m looks the same → lead 0.02–0.06 → refused forever (2002: 27 searches / 30 s; 1940: 18.7 s; RACE_MODE_1216 already lists s 36–37 as "never goes"). **There is no timeout fallback.** Requested behaviour (user's intent): after ~2–3 s standing with the best pose inside the crash radius (share / through / corridor / heading OK), **accept it without the lead test** (look-alikes along the loop are look-alike exactly because the geometry is the same → a 0.5–1 m error along the circle is harmless for the preview), start gently (≤ 2–3 m/s for the first ~2 m) and let the PF correct while driving; keep the strict lead test only for poses FAR from the crash place (mirror place). Please implement + sim (loop re-placements s 33–41) and give a build.
- Asks (priority): **(1) agent loop never freezes on localization loss**; (2) no blind full-lock driving with pose invalid; (3) standstill "lifted" test ignores beams hitting a tracked car; (4) race-mode re-placement must succeed without loc_gui (crash-place prior); (5) the swerve on the straight when the opponent appears; (6) follow law (speed matching, ≥ 0.5 m) — same as P25; (7) 638 is not faster than 622 on the car → keep 622 unless H2H is clearly better.

### P25. URGENT (19:55): run 24 at 19:40 (1940) — clean laps fine, but H2H FOLLOWING is bad and both VESC faults came from H2H low-speed braking
Log `logs/run_1216_1940_extracted` (+ `agent_node.log`, `h2h_1216_194457.csv`). Car 9e65d72d (19:25 build), 622@38M, H2H + race mode, battery 16.5 → 16.2 V.
- **No-box laps 1–6: 10.14 / 10.31 / 10.34 / 10.17 / 10.34** = 1709 level (best-sector sum 9.53; 1709 9.14). 0 faults, 0 false detections (h2h GB the whole time). Line tracking on these laps = 1709 (p90 |d| 0.10–0.37 m by sector). Hairpin + S unchanged → P24 still the lap-time lever.
- **User then put boxes (static and pulled on a string) — user: "트래킹을 ㅈㄴ 못하는듯" (following is really bad).** What the log shows (t = s from bag start):
  1. **Pulled box at walking pace (~0.7–1.0 m/s), S2 → straight, t 393–414: 4 full stops in 20 s.** Pattern every cycle: gap < 1.4 m → `v_trail 0` → car stops dead → waits until gap 2.4–2.6 m → accelerates to 2–3 m/s (2–3× the box speed) → catches up → stops again. Never matched the box speed / steady gap. `opp_vs` is noisy (−0.95 … +4.5 m/s for a ~0.8 m/s box) and the trail speed = f(gap) with a hard 0 below ~1.4 m. **Needed: speed matching (v ≈ opp_vs filtered) at a steady gap, no full stop while the leader moves.** (= the "앞차 따라가기" fix announced for the 20:40 build — please confirm it covers exactly this cycle; replay t 393–414.)
  2. **Right after that section (t 416–419): with no object (GB), the policy slowed in the loop (cmd 3.3 → 1.75 m/s, rl_v 4.2), drifted +0.4 → +0.9 m and hit the loop-exit wall (s 38.7)** → race HOLD 1 ("wheels turn, scan frozen"), user moved the car, RESTART 1 after **18.7 s** (14 global searches, "lead 0.13" ambiguous for ~7 s). Hypothesis (not proven): 20 s of stop-and-go filled the RMA history (240 steps) / action history with "command but no motion", so the adapter z / policy were off for the next corners. Please check in sim: stop-and-go history → next-corner behaviour; consider resetting/freezing the RMA history while H2H caps the speed to ~0.
  3. **VESC fault 4 #1 (t 467.8, s 41.6, loop exit, v 1.5 m/s, 16.3 V):** box placed at s 41.3 (behind the loop exit — late view): detected at gap 1.43 m at 3.6 m/s, gap → −0.13 (passed beside it, opp_d +0.30), H2H dropped to GB and the command fell **1.64 → 0.20 m/s in 0.2 s at 1.5 m/s** → fault. That violates the low-speed limit (3 m/s² below 3 m/s) → **the H2H stop path still bypasses the gentle low-speed braking.** Motor off ~3 s (cmd 4.2, v 0), recovered by itself.
  4. **VESC fault 4 #2 (t 493.1, s 2.4, v 2.2 m/s, 16.2 V):** following the pulled box again on the start straight: stop → accel → `v_cap` steps 3.25 → 3.11 → 2.27 → fault; car stood 10 s (race HOLD 2 "driving command, no motion" → RESTART 2 after 8.0 s). **Each stop-and-go cycle is a low-speed brake = the exact VESC-fault trigger (P19).** Fixing (1) fixes most of (4).
  5. Static boxes: loop s 35.9 (t 447–453: stopped 0.8 m behind, then crept past at the side, ok), loop entry s 29.6 (t 461: detected 5.7 m at 8.2 m/s, stopped beside it, restart 1.5 s ok), last corner s 44.1 (t 482–484: stopped at **gap 0.03–0.16 m** — near contact).
- Loc: ~50 "pose step 0.3–0.6 m vs wheel odometry" warnings over the run; "localization lost → LiDAR only" 8× (all at standstill / restarts during the box section).
- **Asks:** (a) H2H following = speed matching at steady gap (no stop while the leader moves), (b) every H2H speed drop below 3 m/s must go through the same low-speed limit (fault #1), (c) RMA/action history after long H2H standstill (crash after following), (d) race-mode RESTART 1 took 18.7 s after a hand re-placement — faster/less ambiguous search. Report sim replay of t 393–414 and t 467 with the 20:40 build.
- **Note (19:58):** 1940 ran on 9e65d72d, i.e. BEFORE the 19:40 H2H build (f203897f, pushed 19:40:56). That build fixes the low-speed braking (safe_a_low 3.0) → should cover fault #1; but its **follow law is in the code and OFF** → the stop-and-go following (1) is NOT fixed yet. User (19:55) repeats: "트래킹을 ㅈㄴ 못하는듯" → please turn the follow law on (or say why not) and give a run number for a pulled-box test.

### P24. TOP PRIORITY (user, 18:20): "the car is bad at the hairpin and the S — that is where we lose the most, and that is also why the VESC cuts out"
Hairpin + S (s 4–17.3) medians per model (s): 502 (1518) 4.81 · 601 (1626) 4.62 · 615 (1648) 4.63 · **622 (1709) 4.42** · 622 + guard + H2H (1802) 4.69. Sum of 622's best sectors there (1709): 0.94 + 1.05 + 0.79 + 1.16 = **3.94 s** → driving it like its own best every lap = −0.5 s → ~9.7–9.8 s laps. The rest of the lap is already at or above raceline_v.
What the car does there (P13): full lock most of s 7–15, brake/throttle every ~2 m, near-stop at s 9 (1.1–1.7 m/s) — and every VESC fault 4 today on a clean lap came from those low-speed re-brakes. So fixing the hairpin/S driving fixes lap time AND the VESC at once.
Ask both PCs: make this the main job tonight (hairpin/S line with the car's real steering + grip, one decel to a higher apex speed, no stop-go, train/eval on the REAL physics), and send the first candidate for the morning run. Report the hairpin+S sector time and the count of low-speed re-brakes per lap for each candidate.

### P23. URGENT (18:15): after the 17:50/18:05 builds the HAIRPIN got slower AND it still faulted (1802)
User: "결과가 너무 별로. VESC도 한 번 꺼지고, 헤어핀에서 속도가 너무 느려서 손해가 엄청 크다."
- Sector medians (s): hairpin entry s 4–8.6: **1709 1.09 → 1742 1.10 → 1802 1.14**; hairpin exit s 8.6–11: **1709 1.09 → 1742 1.23 → 1802 1.31**. Hairpin total ≈ **+0.27 s per lap** vs 1709 (before the guard, no H2H). v at s 9: 1.89 → 1.73 → 1.71 m/s; near-stops (< 1.3 m/s) at s 9 in 3 of 8 laps. Other sectors ≈ same. Laps 10.29–10.94 vs 1709 10.14–10.51.
- **Fault 4 at the hairpin anyway** (t 66.5, lap 2): v 4.2 → 3.35 → 2.47 m/s, cmd 3.70 → 2.84 → 1.78 in 0.3 s at full lock, pack ≈ 16.5 V (fresh battery). Car coasted to 0 at s 10.5–11.3 (2.1 s standing) → lap 12.57 s.
- So the 5.5 m/s brake-onset guard (+ H2H guard) costs ~0.2–0.3 s in the hairpin on the car (sim said +0.05 s/lap) and did not stop this fault. The hairpin brake sequence is brake → throttle → brake at s 7–9 below 4 m/s, so every re-brake gets the onset filter → later braking → overshoot → slower at s 9.
- **User's point (agree, matches P19):** "VESC를 지키려다 자꾸 속도가 느려지면 VESC가 더 악화될 것 같다. 우리 차는 안 느려지면 안 꺼진다." Faults happen only when braking at LOW speed (≥ 5 m/s: 0/149 even for big drops). A guard that makes the hairpin slower puts the car longer in the < 3 m/s band with more re-brakes → more exposure, not less. **Direction: keep the speed up (higher minimum speed, one decel, no stop-go at s 7–9), not softer brakes everywhere.** User is not satisfied with 1802.
- Asks (decide quickly, the user wants this solved): (1) compare 0.3 s / 4.0 m/s (15:50) vs 5.5 m/s on the real node for the hairpin sector, not only the lap; (2) instead of filtering every re-brake, stop the brake/throttle oscillation at s 7–9 (one smooth decel to the apex speed, then throttle) — that is both faster and VESC-safe; (3) the hairpin line itself (P16) is still the biggest gain for 9.x.

### P22. BATTERY MATTERS for VESC fault 4 (user's question, 18:25)
Low-speed (1.5–5.5 m/s) command drops ≥ 1 m/s in 0.3 s, all 12/15–16 logs, by pack voltage (median of the 5 s before):

| pack V | faults / brake events |
|---|---|
| < 15.6 | 2 / 10 = 20 % (few events) |
| 15.6–16.0 | 15 / 477 = **3.1 %** |
| 16.0–16.4 | 18 / 1418 = **1.3 %** |
| ≥ 16.4 | 1 / 335 = **0.3 %** |

- So the trigger is the abrupt low-speed brake (P19) and a low battery makes it ~10× more likely (16.4 V+ vs 15.6–16.0). Caveat: the 01:27 / 01:34 night runs (many faults, 15.8–16.0 V) were older models/configs, so part of the trend is confounded.
- Car side: start every run ≥ 16.4 V from now on, swap below ~16.0 V (the run sheet said ≥ 16.0).
- Ask: keep the 5.5 m/s brake-onset guard (cost ~0.05 s/lap) — or make it voltage-dependent (full guard below 16.2 V, lighter above 16.4 V) if that wins back time without faults in the real-node sim. User thinks the guard is too conservative.

### P21. ALL H2H SITUATIONS → `docs/H2H_SCENARIOS_1216.md` (user request: debate on both PCs and solve all of them)

### P20. URGENT (17:55): box test 18 (1746) — stopping works, restarting does not
1. **Stop: OK but late/close.** 3 approaches at 5.3–5.6 m/s; box (opp_s ≈ 23.4–23.8) first detected at gap **3.2–3.5 m** (target ≥ 4 m), v_cap 3.4 → 2.0 → 0; the car stopped **0.4–0.7 m** behind the box (target ~1 m). No VESC fault in the whole run.
2. **No restart after the box is removed (main problem).** Each time, ~1–2 s after the car stopped behind the box, **loc_valid went 0 and the pose went blank** (driving.csv t 74.2, 142.7; h2h rows with empty mode = invalid). It stayed lost for 36 s the first time (restarted at t 110.6, maybe after a click) and never recovered the last time (car idle for the last 18 s of the run). So race mode / H2H hold with no pose and never releases. Likely: the box ~0.5 m in front fills a big part of the LiDAR view + people next to the car → scan matching fails, and the standstill relocalization does not recover. Ask: keep the last good pose while stopped with zero wheel speed (odometry says we did not move) instead of dropping it; relocalize from the last pose; restart when the lane ahead is free.
3. **Steering while stopped behind the box:** the policy swings full lock left/right (−0.50 ↔ +0.45) at standstill (TRAIL reason "bounds", no passing room). Harmless at cmd 0, but when it starts again it may launch into the wall. User saw "swerving, then hitting the wall".
4. **Wall:** I could not find a clear wall hit while moving in auto mode. Closest: loop exit s 42 at t 115.6 where race mode ramped the car 5 → 0 m/s (gentle HOLD) and the pose then jumped outside the track (R wall −3.5 m) — probably the moment the user describes. Please look at scan.npz around t 115–117.
5. User question: "put the 5.5 m/s brake guard only into H2H?" → answered no: of the 2 faults in 1718 one was normal racing braking at the hairpin, and most of the 36 faults in P19 were in runs without H2H.

### P9. RACE RULE (user, 15:10): after the start the team can only press `r` once. After a crash the marshals put the car back (heading changed by hand) and it must go again by itself — no `s`/`r`, no loc_gui click.
What blocks an unattended restart today (from the logs):
1. **Localization after a crash/pickup.** Every crash today ended with loc INVALID for the rest of the run (1320, 1331, 1342, 1404, 1422); we recovered only with a loc_gui click. `global_init` / `pf_glt_180_1000.npz` exist but did not recover while the car sat against a wall or was carried.
2. **H2H sees the wall as an opponent after a crash** (1342: TRAIL v=0, static/new opponent at gap 0.4 m, at s 34.4 next to the wall). Cause: the pose was invalid / off, so the wall no longer matches the map EDT (infl0 0.20 m) and passes as a cluster. Same risk for marshals / people standing at the track edge during the restart (start_clear_m 1.6 gate).
3. **Watchdog latch:** a 2nd trip within 10 s latches until teleop (`s` then `r`) — impossible in the race. (It did not trip in 1501.)
4. **The agent keeps pushing into the wall** (0.6–1.6 m/s, 13–30 A for 4–40 s in 1320 / 1342 / 1404 / 1422) instead of standing still to be picked up.

Proposal ("race mode", default off, on in the final configs):
- **Crash detector:** cmd > 0.5 m/s, |odom v| < 0.2 m/s and current > 10 A for 0.5 s, or a sudden stop → command 0 and HOLD (do not push; lets the marshals lift the car; saves the motor / VESC).
- **Auto relocalize while held:** keep running the global search (glt) on every scan while stationary; accept only when the scan-to-map residual is back to normal (≈ 0.010–0.013) for ~1 s AND the pose faces forward along the line (|heading err| < 60°) AND the car is still (|v| < 0.2 m/s for 1 s = it has been put down).
- **Then reset everything** that carries history: H2H tracks / ttl, policy history buffer (240 frames), watchdog trip count, slews; and restart from 0 with the same rate limits as a normal start.
- **H2H detection gated by localization:** no detection (or tracks marked unreliable) while loc invalid or `align_ok` = 0; clusters touching the map walls (EDT < 0.3 m) never become an opponent for the stop gate right after a restart.
- **Watchdog race mode:** no latch; auto-resume whenever the existing conditions hold (fresh /drive, loc valid + forward, slow).
- **Car test without the keyboard:** drive, stop it with a hand, lift it, put it down 2 m further on the straight facing forward, step away → it must restart by itself within ~2 s. Then the same after a real wall contact at low speed.

Opponent detection vs walls (user question): the LiDAR has no colour; walls and cars are both just ranges. The detector already separates them by the MAP (cluster centre must be ≥ 0.20 m + 0.02 m/m from mapped walls, inside the w_left/w_right corridor, size ≤ 0.6 m, extent ≤ 0.85 m). So a wall becomes an "opponent" only when the pose is wrong (after a crash) or a board moved. Opponent boxes in the race vary in size: check that max_size 0.6 / pre_extent 0.85 do not drop a larger opponent body (seen from the side / diagonal), and prefer the localization gate above over shrinking the filters.

## Next (user)
Shortcut steps 9–11 with 437 + passage tracker: `agent_preview_race437g_finS_ptkcar.yaml` (0.6×) → `_vs08` → `_vs10`.
