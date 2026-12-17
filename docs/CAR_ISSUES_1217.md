# Car problems 12/17 night (00:20 – 01:50 runs) — FOR LAB PC + 5090

All logs are on GitHub: `logs/run_1217_{0024,0027,0031,0034,0130,0135,0139}_extracted` (each with `run_meta.json`, `agent_node.log`, `h2h_*.csv`, `ctl_*.csv`, `vesc_*.csv`). Details: `docs/CAR_RUNS_1216_DAY.md` P38 (00:24–00:36) and P39 (01:30–01:45).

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
3. **(LAB CORRECTION 11:10: this was the KEYBOARD stop, not H2H. /teleop speed 0 ran from T0+173.9 s to T0+217 while our node kept commanding ~5.9 m/s without a limit; "STOP held 22 s" is a log bug, fixed)** Stood ~16 s at the hairpin entry (6.70, 3.55) behind an object 0.22 m away (`h2h STOP held 22 s`, vs −1.21 m/s) until the user took over (t 350.4).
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

## ★★★ (09:10) USER on run 77 test ④: "트래킹이 아직 잘 못함 — 부드럽지가 못함. 출발 오래 걸린 기록도 있음"
Measured on `run_1217_0853` (h2h csv, TRAIL rows = 62 % of the run, 140 s):
- **Speed cap is jerky:** |d cap/dt| median 1.5 m/s², p90 4.8, **p99 32.6 m/s²**; **55 cap steps > 0.5 m/s in one tick**; cap ≈ 0 in **13 %** of TRAIL rows (stop-go).
- **Car speed oscillates:** acceleration sign reversals (|a| > 0.5 m/s²) **18.6 per 10 s** while trailing; speed std 0.31 m/s per 2 s window. = the "not smooth" the user sees.
- Wanted: following like a human driver — speed target = opponent speed + gap error with a slow loop (time constant ~1 s), cap rate ≤ 3 m/s² both ways, no 0-cap unless the gap is < ~0.8 m and closing; one decision per ~0.3 s, not per scan.
- **"출발 오래 걸림":** ready OK only at node +32.9 s (target ≤ 10 s); and the 3 HOLD/RESTARTs on the top straight cost 8.0 + 2.9 + 2.0 s (restart = a start too, must be ≤ 1.5 s).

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

## ★★★ (08:15) Run 76 (b74 + 767, `_g1`, 16.5 V, bag run_1217_0808) — LAP-1 CRASH at the loop again (user: "처음에 왜 박았지")
- Start was clean: start search x 8.48 y 3.32 (97 %), GRID s 0.2 share 0.99 (the `_g1` fix works), `[ready] OK` +20.6 s, r +24.2 → wheels +88 ms.
- Lap 1: **'localization lost' 5× in 10 s** (+25.0, 27.4, 31.1, 32.2, 33.9). `[diag]` PF **15.7 → 10.3 steps/s, PF ms p95 92 → 122**, process CPU 103–123 %, load 4.1–5.3; `[timing]` /drive gaps 106–136 ms with callbacks **waiting 53–84 ms** (CPU contention, not compute). Pose jump s 19.75 → 24.62 in 0.4 s on the straight; pose invalid at the loop-entry brake (s ~31, 7.3 m/s), back at s 33.4 with **d −0.40 → −0.56 m** → wall at (−2.78, 2.26) at 1.3 m/s → HOLD 1 "wheels turn, scan frozen" → RESTART after **8.0 s**, then HOLD 2 (lost while standing).
- = the same lap-1 PF starvation as 0130 / 0352 / 0358, NOT fixed by `[ready] OK` (ready measured standing; the load rises once driving: H2H det + PF + policy). Needs: PF priority over H2H/obs work during lap 1, or a PF rate that does not drop below ~15 Hz when driving; and the loop entry must not be driven on a stale pose (slow ONLY when the pose is stale > 150 ms there).

## ★★★ (08:10) BUG (user: "내가 찍어준 곳 근처로 위치 찍어야지, 이상한 곳으로 잡노") — grid prior locks onto the OTHER start spot and throws away the user's click
Run 76 node start (08:03, car at our start s 0.6): the start search found **x 8.40 y 3.37 yaw −21° (97 % of the scan on the map)** and the user clicked **x 8.55 y 3.34 yaw −22°** in loc_gui, but `race_grid '0.6,0.1;27.5,-0.15;auto'` found **x 4.48 y 6.34 (s 28.3, the half-lap start spot) share 0.90, "prior weak tier"**, then `auto` made that a start spot and re-asserted it every search; both the correct result and the click were logged as `start search superseded by a newer pose hint -> discarded`. The two start corridors look alike (share 0.90 vs 0.97) → the weaker match won.
Driving PC workaround now: `_g1` copies of 76 / 73 with `race_grid: '0.6,0.1'` only (no 27.5, no auto) — only the grid line differs.
Needed: (1) a user click (loc_gui /initialpose) must win over the grid prior and never be discarded; (2) between start spots pick the higher share (0.97 > 0.90), not the newer hint; (3) `auto` must not learn a pose that contradicts a fresh higher-share start search; (4) for the final the start spot (ours or half a lap away) should be set per race, e.g. `race_grid` from a launch argument.

## ★★★★ (07:45) USER: "뭔가 어떤 정책이 들어가고 자꾸 헛것 보고 천천히 운행하는 듯" — every added safety rule is making the car slower
The user feels that since the H2H / safety layers were added, the car keeps seeing things that are not there and drives slowly. The logs agree:
| run (build) | solo? | H2H cap active (share of driving rows) | ghost hits | lost-hold cuts |
|---|---|---|---|---|
| 0236 (53) | solo | 0.3 % | 1 | 0 |
| 0454 (65) | solo | **0 %** | 0 | 0 |
| 0610 (71, b66b) | solo | 2.2 % | 6 (s 23–28, **s 40 cap 0**, s 5) | 2 |
| 0615 (72, b66b) | solo | 8.8 % | 6 | 2 |
| 0716 (73, b70) | solo | 0.8 % | 3 (s 26–27) | 0 |
| 0720 (70, b70) | solo part | — | 1 (s 26.5) | 0 |
**There was never an opponent on the track in these runs.** Every ghost hit costs 0.3–0.9 s; the best laps (9.77–9.94) are only reached on laps without a hit.
What the user wants (decision for the next builds):
1. **No rule may slow the car down unless a real car is confirmed in front of it.** Confirmed = car-size, seen ≥ 0.3 s on our line, not on a mapped wall / cone, ideally moving. Everything else (`kind new`, `n_obs 1`, size < 0.2 m, static on the map edge) → ignored, no cap.
2. **Solo / lap-time runs: H2H off** (or an `h2h: off` switch in the yaml) until 1. is proven on replays 0610 / 0615 / 0716 / 0720 = 0 caps.
3. Same principle for every other rule (lost-hold, start gate, restart): if it does not prevent a real crash, it must not cut speed.
4. Please list in RUN_TODAY which rules are active in each build and what each one can do to the speed, so the driving PC can tell the user why the car slowed.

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

## ★★★★ (06:45) ALL OPEN PROBLEMS — one list for the lab PC + 5090 (user: "문제 상황 싹 다 학습컴이 이해할 수 있게 전달")
Driving PC Claude's summary of every open car problem after 12/17 00:00–06:20 (17+2 runs, all logs on this branch under `logs/run_1217_*_extracted/` with `run_meta.json`). Ordered by how much it hurts the race. **User rules that apply to every fix: no lap-time loss for VESC protection or margins; never raise/disable VESC limits; the start must be immediate.**

| # | problem (user words) | evidence (run, numbers) | what is needed | accept when |
|---|---|---|---|---|
| **1** | **"갑자기 엄청 느려짐"** — sudden slowdowns with NO opponent | 0610 (71) / 0615 (72): H2H trailing cap on ghost objects (`opp_kind new`, `n_obs 1–2`, size 0.09–0.68 m), **same places every lap**: straight end s 23–28 (cap 4.3–6.8 at 8.1–8.5 m/s), **loop exit s 40.2 cap 0 at 6–7 m/s (gap 0.8–0.9 m)**, hairpin s 5.1 (cap 3.0). Cap active 2.2 % / 8.8 % of driving (0454: 0 %). 72's VESC fault t 81.3 (cmd 5.26→3.37 at 5.2 m/s) comes from it. | ghost filter: drop detections that sit on mapped walls / known cone positions or are static; cap only for an object confirmed ≥ 0.3 s on our line that is not on the map; any cap as a smooth decel ramp (no steps). Until then: **solo lap-time runs with H2H off**. | replay 0610/0615/0454/0236: 0 cap events; 0537 box test still caps |
| **2** | **"노드 켜고 50초는 너무 많다, 고치라 했는데 왜 안 고쳤냐"** (asked 2×) | stall at node start +28–45 s every run (PF 6–9 Hz, invalid poses); 0534 r inside it → wheels +4.1 s; 0615 r with pose lost → +0.81 s. `[diag]`: agent_node ~100 %, live_status 29–42 % (now closed), watchdog ~30 %. Disk-IO records for this: `run_1217_0610_extracted/dirty_1217_0610.txt`, `vmstat_1217_0610.txt`, `run_1217_0615_extracted/vmstat_1217_0616.txt` (vmstat starts late). | your run 70 plan: remove the stall source (IO writeback? torch re-opt? grid search), torch_threads 2–3, start gate uses the last good pose if the car did not move | node start → `[ready] OK` ≤ 10 s; r → wheels ≤ 0.2 s, 5/5 bench starts |
| **3** | **"H2H 아직 별로 — 앞에 봐도 속도 못 줄이고, 박으려 하고, 트래킹도 모르겠음"** | 0537 box test: 10 of 15 object episodes reached the box. Seen at 5–6.5 m but not slowed (kind `new`); seen late at 0.2–2.9 m; slow target 0.5–1.3 m/s → stop-go to contact; 2 m/s target following OK. 0458 (67): side-by-side crash at loop entry, evasion path used 4×; 0403 (61): swerve toward the wall. | real object (moving / box on our line, confirmed): constant decel 2–3 m/s² from first sight; slow target: hold 1.5–2 m gap smoothly; no evasion steering; must NOT conflict with #1 (ghosts) | 0537 replay: 0 contacts, no cap step > 1 m/s in 0.1 s |
| **4** | **"VESC 꺼짐 막으려고 랩타임 손해 보면 안 됨 — 속도 너무 줄여서 꺼진 것"** | every fault-4 = a command step / current reversal: low-speed steps (0240, 0403 TRAIL cap→0 ×6), H2H cap steps at 5+ m/s (0537 ×2, 0615 ×1), restart 0→v (0537). | smooth every speed change caused by our rules (caps, holds, restarts) with a rate limit; never fix by lowering speed | 0 faults in 5-lap solo + H2H runs |
| **5** | **"박았을 때 헤딩 돌려도 바로 회복 안 됨" / "처음 랩에서 박을 때 많음"** | 0240 (58) 5 crashes at hairpin exit → S1 (1.5 m/s full left then full right + 1.6→4 m/s step); 0352/0358 lap-1 crashes; restarts take 3–37 s (0358), HOLD/RESTART 3.0 / 7.0 s (0537); 0615 HOLD at (−2.35, −0.54). | after the user turns the car: resume within ~1 s once pose is valid; lap-1 = PF stall (#2) | restart ≤ 1.5 s after the pose is valid |
| **6** | localization loss / map mismatch? (user: "맵이 많이 바뀐 건가?") | 'localization lost' 28 / 23 messages in 0610 / 0615 vs 8–10 in 0236 / 0454 (mostly standing before r); lost-hold cut speed at hairpin s 4.5–7.7 (2.90→1.60 m/s in 0610). Pose valid 100 % while driving. | check the map vs today's scans (cones moved? people/objects at the loop?); lost-hold should not cut speed for a short loss | lost msgs back to ≤ 10, 0 lost-hold cuts |
| **7** | lap time: target 5 laps ≤ 50.0 s (final: 5 laps; rival ~10.6 s/lap) | best 5 laps so far 50.21 (0236, 53); 0454 (65) 50.95; **0610 (755) laps 2–6 = 49.79** (with ghost caps, so 755 may be faster); 753 = 56.25 → drop; 738 (0458) 51.24, crashes at loop inside. x ≈ 13–15 (hairpin exit → S1) is where most time is lost. | 755 again with H2H off; keep pushing hairpin exit / S | standing-start 5 laps ≤ 50.0, 0 crashes |
| 8 | curb/cone riding ("연석·꼬깔콘 밟으며 불안") | last corner 0.31–0.36 m inside the line, clearance 0.05 m every lap; your 03:43 decision: cones no penalty → kept. Near-wall passes were not faster (0.09–0.11 s slower at hairpin exit / loop). | no blanket margin (user: must not cost lap time); margin only where it costs 0 | — |

Ops changes already made on the driving PC: placement helper dropped (user: "놓기 도우미 필요 없음") — `tools/loc_gui.py` draws the race line + START mark (s 0.5–1.0, 0.33 m right, 8° right); tab 4 (live_status) and tab 5 (cmd monitor) closed at every launch. Race choice now: **65** (or 53) until a build fixes #1–#2; 755 is the lap-time candidate.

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

## ★★★ URGENT (05:55, user, 2nd time): "노드 켜고 50초는 너무 많다. 고치라고 했는데 왜 안 고쳤냐" — ready ≤ 10 s after node start is a MUST before the race
- Requested at 05:15 (74179fa7). Build 66 added `[ready] NOT OK <- reason` + `[diag]` but the start-up stall is still there:
  0534: +33…38 s after node start PF 6–9 Hz, cmd 8–15 Hz, invalid poses → `r` at +39 s → start gate held 4.5 s (wheels +4.1 s). 0537: `r` at +34.8 s → +0.55 s.
- `[diag]` culprits at the stall: agent_node ~100 %, **live_status.py (tab 4) 29–42 % (now closed by the driving PC at launch)**, drive_watchdog 28–38 %; plus the course-wide grid search while standing (×6 in 0534).
- Needed, in order: (1) find what agent_node does at +30…45 s (TorchScript re-optimisation after N calls? PF re-init every 60 s standing? grid prior course-wide search?) and move it before the first command or remove it; (2) `torch_threads` 2–3 (now 0 = all 6 cores); (3) start gate: if the car has not moved since the last good pose, use it (no hold); (4) `ready_min_s` 30 → ≤ 5 once (1)–(3) hold.
- Acceptance: bench start ×5 on the car, node start → `[ready] OK` ≤ 10 s, `r` → wheels ≤ 0.2 s at any time after that, lap-1 hairpin PF ≥ 12 Hz. Ship as [빌드] with those numbers.

## (06:00) USER: "H2H 아직 별로 — 앞에 물체 봐도 속도를 잘 못 줄이고, 박으려 하고, 트래킹도 잘하는지 모르겠음" → measured on 1217_0537 (66, v18 box tests, `h2h_*.csv`, script logic: object episodes = rows with a gap < 8 m)
15 episodes ≥ 0.5 s. **In 10 of 15 the gap went below 0** (the car reached / overlapped the box).
| problem | episodes (t) | numbers |
|---|---|---|
| **seen early, still not slowed** | 136.8, 173.4, 261.3 | first seen at **5.0 / 6.5 / 5.6 m** at 5.2 / 8.3 / 4.8 m/s (needed only 1.6–3 m/s²) → gap −0.6 / −0.8 / −1.8 m. Object kind stayed `new` (not trusted yet) → cap too late |
| **seen too late** | 82.3, 224.5, 274.3, 125.1 | first seen at **0.2 / 1.3 / 2.9 / 2.5 m** at 3.6–6.8 m/s → gap −3.4 / −0.7 / −1.3 / −0.2 m |
| static stop OK | 91.3, 187.8 | seen 3.5 / 3.9 m at 3.9 / 5.4 m/s → stopped, min gap 0.79 / **0.26** m |
| **following a ≥ 2 m/s target: OK** | 201.8, 215.4 | target 2.15 / 2.03, ego 2.44 / 2.14 m/s (error 0.5–0.6), gap 3.0–3.7 m steady, cap 0 share 0–4 % |
| **following a slow target (0.5–1.3 m/s): bad** | 149.1, 233.3, 284.9, 298.5 | gap p10 0.15 / −0.31 / −2.4 m, cap 0 share 18–53 % = stop-go, closes in to contact |
→ Ask: (1) trust a `new` object on our line within ~6 m immediately for the speed cap (ghost filter must not delay a real one); (2) cap = constant deceleration from the first detection (2–3 m/s², no steps → also the VESC rule); (3) slow-target following: hold a fixed gap (≈ 1.5–2 m) with a smooth speed match, no stop-go; (4) the detection range (first seen at 0.2–2.9 m in 4 episodes: LiDAR geometry / box size vs the opponent car?). Test in replay of 0537 + sim with a 1:10 car target.

## UPDATE 05:45 (P44, build 66)
- **Start delay 4.1 s:** `r` pressed inside the CPU stall (+33–38 s: PF 6–9 Hz, invalid poses); start gate held 3.4 + 1.1 s. `[diag]`: agent_node ~100 %, **live_status.py (PLACE helper) 29–42 %**, drive_watchdog 28–38 %. Car at s 0.0 (lap wrap) → course-wide start search ×6.
- Solo laps 10.02–10.42 (65: 9.89–10.13).
- **H2H v18: no steering around ✓**, but **5 VESC cuts in the box test, 2 at 5+ m/s** (cap steps when a box is first seen at 3–5 m). Cap must ramp, never step.
- Restarts 3.0 / 7.0 s (better).

## ★ USER REQUEST (05:15): the start wait must be ~10 s, not 30+ s
User: "출발 위치 잡고 대기하는데 30초나 걸리던데 너무 길다. 대회에서는 10초 정도만 기다려 줄 것 같음."
From the logs (node start = 0 s):
| run | model loaded | first `[ready]` | `OK to release` | `r` pressed |
|---|---|---|---|---|
| 0442 | +14.0 s | +18.2 s | never (PF 3.8–13 Hz, cmd 8.8–35 Hz, gaps up to 13 at +22…32 s) | +33.1 s (NOT ready) |
| 0454 | +19.0 s | – | never | +42.0 s (NOT ready) |
| 0458 | +15.1 s | +19.1 s | never (cmd 32–37 Hz, PF 13.5–17.9 Hz → good-second count keeps resetting) | +53.3 s (NOT ready) |
- The 30 s is **not localization**: it is the fixed `ready_min_s = 30` window after the first command (the CPU shortage 10–24 s after start), plus ~15–19 s model load before it → ~45–50 s from node start. `OK to release` did not appear at all in these runs (cmd ≥ 35 Hz is barely reachable with the bag running), so the user pressed `r` anyway. 65 / 67 starts were still fine (start gate).
- **Ask (0 lap-time cost):** make the car ready **≤ 10 s after placing it**:
  1. Remove the start-up CPU shortage instead of waiting it out: warm up the TorchScript model / H2H detector / PF before the first real command (dummy inferences at node start), and set `torch_threads` (2–3, currently 0 = all 6 cores competing with PF + H2H + bag).
  2. Then `ready_min_s` ≈ 0–5 s and realistic thresholds (cmd Hz vs the measured 33–37 with the bag), `ready_n` 2–3.
  3. Or document the race procedure where the node is already running and the car stays localized while it is placed (the start gate keeps protecting lap 1).
  Prove with a replay / bench start: time from node start to OK, lap-1 PF rate in the hairpin.

## UPDATE 05:10 (P43)
- **65 (53 + start gate + shaper v2) = 50.95 s, 0 faults, 0 crashes** — safest so far.
- **H2H still steers (evasion path=1 four times, d +0.45..+0.64 at up to 4.15 m/s)** — v18 speed-only is not on the car yet.
- **Side-by-side crash at the loop entry: H2H fell back to GB (no cap) while overlapping the opponent (gap < 0); car at 6.4 m/s moved 1.1 m into the wall.**
- 2 more VESC cuts at low speed (accel out of TRAIL; restart next to a static object). 738: loop-inside crash at 5.95 m/s, flying laps 10.1–10.4 (not faster on the car).

## CORRECTION (04:25, user): clearance margin must NOT cost lap time — measured first, don't add a blanket 0.15–0.20 m margin
User: "여유를 강제하면 랩타임 엄청 안 좋아질 것 같은데, 지금 극한으로 깎아서 이 정도인 것 같은데."
Measured on 7 runs today (0130 0135 0139 0236 0240 0352 0358, ~60 passes per sector, observational): **passes closer to the boundary were NOT faster.**
| sector | tight third (clearance) | wide third | time tight vs wide |
|---|---|---|---|
| hairpin exit s 8.6–11 | < 0.22 m | > 0.25 m | **1.285 vs 1.178 s (tight 0.11 s SLOWER)** |
| loop s 33–37.9 | < 0.20 m | > 0.27 m | **1.238 vs 1.149 s (tight 0.09 s SLOWER)** |
| hairpin entry s 4–8.6 | < 0.32 m | > 0.36 m | 1.181 vs 1.189 (same) |
| straight s 17.3–29 | < 0.15 m | > 0.18 m | 1.724 vs 1.733 (same) |
| last corner s 41.6–47.6 | < 0.05 m | > 0.07 m | 0.964 vs 0.884 (tight slower; linear fit says the opposite, ≤ 0.08 s / 0.15 m → inconclusive) |
→ Near-boundary passes in the hairpin exit and loop are **slides / corrections**, not a faster line. The race line already keeps 0.35 m (centre); it IS the lap-time-optimal line.
**Ask, revised:** (1) margin only where tight = slower or crashes (hairpin exit, S1, loop), and only if sim/replay shows **0 lap loss vs 53 (50.21 s)** — per USER RULE no lap-time loss; (2) last corner: keep the cut unless curb/cone contact is penalized or unsafe — check the cone positions vs the map and the race rules; (3) report the lap-time value of each change.

## ★★ USER RULE (03:00): VESC protection must NOT cost lap time ★★
User: "VESC 꺼짐을 막기 위해서 랩타임 손해를 봐서는 안 됨. 이번에도 속도를 너무 줄여서 VESC가 꺼진 거다."
- The log agrees: **every VESC fault-4 tonight happened at LOW speed (≈ 1–4 m/s)** after the car had slowed too much, when the command stepped back up or down sharply (0240 t 132.6: hairpin exit at 2 m/s, cmd 1.32 → 3.31, +23 A → −5 A; 0139: 3.3 m/s full lock cmd 2.60 → 0.97; H2H cuts: v_cap drops at 2.4–2.9 m/s). **No fault ever happened at speed.**
- So: **do NOT fix VESC cuts with lower speed caps, slower corners, or extra braking.** Slowing down is what puts the car in the fault zone (low speed + current reversal).
- Fix it by **keeping speed up** (carry ≥ 2.3 m/s at the hairpin apex, no deep dips) and **smoothing the command steps** (no big up/down jumps at low speed / full lock), with **0 lap-time loss** vs 53 (50.21 s) proven in replay / sim before a [빌드].
- Any VESC / grip / H2H guard that makes the clean laps slower than 53 is rejected. (VESC hardware limits stay as they are — no raising.)

## ★ REQUEST (02:55, user): lab PC (Claude + Codex) AND 5090 — analyze these logs yourselves too, don't just take P40 ★
Logs: `logs/run_1217_0236_extracted` (53, 50.21 s, clean) vs `logs/run_1217_0240_extracted` (58, 5 crashes) — same 675 model, same pack, back to back. Also `1217_0130/0135/0139` (P39) and `0024/0027/0031/0034` (P38).
Please answer, each with numbers from the logs:
1. Why does the hairpin exit → S1 (s 9.6–12.4, map x 13–15) crash in 0240 but not in 0236? Compare every pass: apex speed, steer flip timing, cmd step size, lateral offset d, wheel vs cmd, yaw rate / slip, localization quality, CPU load (cpu_*.txt), battery.
2. Why does 675 slow the hairpin apex to 1.5–2.0 m/s (line 2.5–2.8)? How much lap time is in s 4–17, and what profile (apex speed, throttle ramp through the steering flip) keeps the car off the right wall?
3. Restarts: why 6.4–8.1 s (target 1–4 s), why a restart next to the wall hits it again, why "standing with the localization lost" after the user re-placed the car.
4. The VESC fault at t 132.6 in 0240 (+23 A → −5 A at 2 m/s while cmd rose 1.32 → 3.31): what produced the negative current step?
5. Your fix proposals → [빌드] with sim / replay evidence. Write findings in CAR_RUNS P41+ or your own file and note it in RUN_TODAY.

## Lap times (5 laps from a standing start, H2H active)
| run | # | model / rule | laps | 5 laps | VESC cuts |
|---|---|---|---|---|---|
| 1217_0130 | **53** | 675 + fast release (race default) | **10.84 / 9.77 / 9.87 / 10.00 / 9.92** | **50.40 (best)** | 0 |
| 1217_0135 | 55 | 53 + grip guard ON | 12.22 / 9.95 / 10.04 / 10.32 / 10.09 | 52.62 | 0 |
| 1217_0139 | 56 | 703@25M | 9.99 – 10.79 (flying 10.23–10.31) | – | 2 |
| 1217_0024 | 53 | 675 + fast release (first try) | 12.30 / 9.86 / 9.94 / 10.17 / 10.22 | – | 2 (obstacle laps) |
| 1217_0027 | 42 | hairpin H | 10.17–10.47 | – | 1 |
| 1217_0031 | 43 | hairpin V | 10.14–10.44 | – | 1 |
| 1217_0034 | 47 | hairpin+S controller C | 10.76–10.99 | – | 0 |

## UPDATE 04:15 (P41) — user: "안전성이 하나도 없음, 하나도 개선되지 않았음"
- **Curb/cone riding every lap:** race line keeps ≥ 0.35 m, but the car cuts the last corner 0.31–0.36 m inside (clearance 0.05 m in 11–12/12 passes, every model incl. 53). 730 also at the hairpin entry and loop. = learned inside cut (lap-time reward, sim punishes only a collision). Need a body-clearance margin.
- **Lap-1 hairpin crashes in both solo runs** (730: inside cut at 4.5 m/s; 60: 3.37 m/s at s 8.3 → outer wall). The car arrives faster on lap 1 than on flying laps.
- **H2H v17a: 6 VESC cuts, all TRAIL with v_cap → 0 for a walking person (1.4–2.1 m/s)**, v_cap flicker; drove around a static box at gap 0.31 m; moved into the loop-entry wall while trailing.
- **Restarts 5.8–37.4 s**, restart next to the wall hits again + 5.25 cmd into the wall, "standing with the localization lost" blocks restarts.

## UPDATE 02:50 (P40)
- **53 (1217_0236) = 10.56 / 9.76 / 9.89 / 9.89 / 10.11 = 50.21 s** (best; `[ready]` wait helped lap 1 by 0.28 s).
- **58 (1217_0240): 5 crashes, ALL the same:** hairpin apex at 1.5 m/s full LEFT lock (line speed 2.5–2.8) → steer flips to full RIGHT lock at s 9.6–10 with cmd 1.6 → 3.5–4.2 → slide out to the right wall at s 10.2–12.4 (map x 13–15). **Top priority: the apex-speed / exit-throttle profile through the steering flip** (carry ≥ 2.3 m/s at the apex, ramp the throttle with the flip). Grip guard v2 (42 cuts) did not prevent it.
- 1 more VESC cut (+23 A → −5 A at 2 m/s) → coasted into the wall. Restarts 6.4–8.1 s, a restart next to the wall hits it again, loc lost after re-placing.

## Problems (most costly first)
1. **Recovery after a crash is bad (user: "박았을 때 헤딩 돌려도 회복이 잘 안 됨")** — 1217_0139:
   - RESTART took **14.0 s and 11.2 s** (target 1–4 s; the v17 4 s fix was not in this build).
   - After a VESC cut the car started from 0 with **full right lock and cmd 3.2–3.6** at the hairpin exit (s 10.3) → slid out to the S1 wall (s 11.2).
   - After RESTART 1 the car stood 0.14–0.18 m from the S1 wall, started at full lock and **hit the same wall again 2 s later** (s 12.4).
   - Then it **pushed the wall at 30 A with the wheels at 1.15 m/s (cmd 4.7)** → VESC cut.
   - Ask: limit speed / lock after a restart until wall clearance > ~0.3 m; detect "pushing the wall" (30 A, slow wheels, scan not moving) and stop; grip guard really ON for restarts; restart ≤ 4 s.
2. **VESC fault-4 still happens (6 cuts tonight)** — always a sudden command drop at low speed or full lock:
   - full lock at the hairpin exit, cmd 2.60 → 0.97 at 3.3 m/s (0139);
   - H2H following: v_cap drops 2.9 → 0.7 / 3.06 → 0.62 (0024, 0031);
   - H2H static object: v_cap flickers 0 → 1.09 → 0.1 → 0.3 → 1.05 (0024);
   - last corner: new object seen only at 1.45 m at 6 m/s, cmd 5.77 → 0.55 (0027);
   - pushing a wall at 30 A (0139).
3. **H2H swerve toward the wall** (0024, straight s 18–21.6): the car went left d +0.13 → +0.85 with full lock and stopped **0.35 m from the wall** (side −1 chosen).
4. **x≈15 (S1→S2) sliding** (user, 0024–0034): the 47 controller's reference table does not match the car's real line there (ed 0.13–0.17 m → hands back); clearance down to 0.25 m. Check the table / map / localization offset in s 4.8–16.9 before 48.
5. **Start: lap 1 is ~0.9–1.0 s slower than flying laps** (53: 10.84 vs 9.77–10.0). 55 lost 1.4 s more at the start: "standing with the localization lost: no start until the pose is back".
6. **Lap-to-lap spread** 9.77–10.00 in 53 → matching the best every lap = −0.4 s → 50.0 s.
7. **703 (56) slower on the car than 675** (loop 1.26 vs 1.07 s, flying laps +0.3–0.5 s) even though the sim said 51.69 vs 52.25.
8. **Grip guard (55) never fired** on clean laps (0 CUT) → no lap gain; it only matters for restarts / slides (it WOULD have cut 4 times before the 0139 crash, logged as shadow).
9. **Hairpin rules 42 / 43 / 47:** no clear gain; 47 hands back after 1–10 steps and is 0.6–0.8 s/lap slower → don't run 48 yet.

## Race choice right now
**53 = 675 + fast release + H2H active, fresh pack ≥ 16.4 V (16.6 best), 30 s wait / `[ready] OK to release` before `r`.**
