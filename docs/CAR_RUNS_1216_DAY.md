# 12/16 13:20–15:25 car runs (run sheet `docs/RUN_TODAY_1216.md`), car commit 7640ef1

For the lab PC and the 5090. Written by the car PC (Claude) from the logs; user comments quoted.
Logs: `logs/run_1216_{1320,1328,1331,1335,1342}_extracted/` (each has `run_meta.json`), md5-checked against the car.
H2H log of 1342: `logs/run_1216_1342_extracted/h2h_1216_134314.csv`.
Battery 16.4–16.5 V at the start. **VESC fault_code 0 in all five runs.**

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
