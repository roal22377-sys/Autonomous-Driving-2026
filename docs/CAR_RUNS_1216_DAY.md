# 12/16 13:20–13:45 car runs (run sheet `docs/RUN_TODAY_1216.md`), car commit 7640ef1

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

User decisions: skip the 407 repeats ("407은 할 필요 없을듯"); after 1342: upload, then the shortcut (steps 9–11). Steps 6–8 (box, rehearsal) are NOT run because step 5 failed.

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

## Next (user)
Shortcut steps 9–11 with 437 + passage tracker: `agent_preview_race437g_finS_ptkcar.yaml` (0.6×) → `_vs08` → `_vs10`.
