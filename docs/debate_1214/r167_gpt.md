# Round 167 — Test 601 first, race 615 if it earns it

**615’s advantage looks physically plausible.** My biggest concern for tomorrow is unattended recovery. The current 615 H2H configuration actually omits race mode.

## 1. Where 615 gains

I reprojected both trajectory dumps onto the raceline, using 144 complete flying laps per model. I also reconstructed ground motion from deskewed LiDAR scan pairs in 1518 and 1449.

| Measurement | 1518 | 1449 | 601 | 615 |
|---|---:|---:|---:|---:|
| Ground speed s6 | 5.48 | 5.17 | 5.29 | 5.19 |
| Ground speed s8 | 2.71 | 2.24 | 2.21 | 2.09 |
| Ground speed s14 | 3.07 | 3.06 | 2.28 | 2.24 |
| Path length s8–9.5, m | 1.87 | 1.79 | 1.76 | 1.60 |
| Path length s14–16, m | 2.53 | 2.50 | 1.96 | 1.83 |
| Time s6–16, s | 4.26 | 4.09 | 4.08 | 3.89 |

**615 brakes earlier.** Its speed peaks at s1.94 versus 2.27 for 601. Steering reaches +0.38 rad at s6.41 versus 6.75. Both use the same physical lock.

The hairpin is left. Median simulated turning radius there is 0.97 versus 0.94 m. Most of the gain comes from shortening the path. The remaining transfer risk is the S exit, where both real runs went approximately 30 cm wide while 615 predicts 11 cm inside.

The completed real-node tests support 615. With the 0.30 s guard, I measured 10.47 versus 10.74 s and s6–16 in 3.93 versus 4.16 s. Both completed 8/8. These were solo simulations using `h2h_final_L.yaml`.

**Morning decision:** Run 601 then 615, five laps each at comparable voltage. Promote 615 if its median s6–16 improves by ≥0.15 s with clean exits, zero contact and zero faults. Require a clean ten-lap race-configuration rehearsal. Budget 0.10–0.20 s/lap transferred.

## 2. Is the car really faster?

Partly. Reconstructing 1518 against three afternoon maps gives:

| Sector | Logged | Scan reconstruction | 502 sim |
|---|---:|---:|---:|
| 0–3 | .39 | .43 | .42 |
| 3–6 | .43 | .44–.45 | .46 |
| 6–8 | .46 | .51–.52 | .58 |
| 28–30 | .21 | .27 | .27 |

Localization exaggerates the advantage. The remaining difference at s6–8 includes a shorter physical path and higher exit speed.

At s18–22, measured acceleration is **3.84/3.79 m/s²** in 1518/1449 versus **3.82 simulated**. Wheel/ground ratio is approximately 1.01. At s24–27 the car genuinely reaches approximately 8.35 versus 7.93 m/s, with wheel and ground speeds agreeing.

**Freeze `a_max` and `slip_drive` tonight.** Investigate high-speed controller tracking separately. Keep all VESC protections.

## 3. Winning H2H

At 10.6 s/lap, approximate catch lap is `0.5 × T_opponent / (T_opponent − 10.6)`.

- **11.5 s opponent:** catch around lap 6.4.
- **12.0 s opponent:** catch around lap 4.3.
- **Equal:** normally never meet.
- **10.0 s opponent:** they catch us around their lap 8.8. Maintain a predictable line.

Actual timing depends on grid position. The two physical half-laps take 6.12 and 4.32 s in 615.

**Keep TRAIL.** `ot_sectors: []` disables planned passes completely. Catching a slower opponent already establishes a race lead. Neither slower example ordinarily yields the 1.5-lap early victory.

I tested Spliner geometry with a centered 30 cm opponent at 6 m/s. The useful overlapping window on both maps is approximately **s18.6–20.8, passing left**. Geometry alone is insufficient. Even traveling at 8 against 6 m/s throughout s16.9–26 gains only 2.28 m, insufficient to clear a normal following gap and merge.

No learned overtaking tonight. Use the 5090 slot for robustness to trailing, release and disturbed starts. One penalty costs roughly 11 seconds. Solo pace gains 1–2 seconds over ten laps.

## 4. Unattended restart

**P0:** `agent_preview_race615g_finL_vgm_h2h.yaml` lacks 601’s `race_mode: true`, `race_lost_hold: 1.0` and `start_clear_go: 0.3`. Restore them and verify both agent and watchdog startup messages.

The original P9 stall detector missed every tested crash because wheels kept spinning. The new frozen-scan detector caught them.

Next risk is indefinite HOLD. My replay accepted 167/240 simulated standing scans, only 1/17 at s19–24. A secondary 1335-map search restricted to nearby poses with share ≥0.90 and lead ≥0.20 recovered 29 additional cases and 32/240 additional cases on a fresh sample, zero additional wrong acceptances. Validate this fallback before deployment. Retain stationary agreement and forward-clearance checks. Never launch solely because a timeout elapsed.

Read-only, CPU-only analysis.