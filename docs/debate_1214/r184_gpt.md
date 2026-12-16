# Round 184 — Run 645 tonight. Change the crash-place prior.

## 1. Where the 9.53 s goes

**9.53 is misleading.** I reproduced it exactly using `tools/lap_sector_loss.py`. The calculation includes the standing lap and the subsequent box laps.

| 1940 calculation | Time |
|---|---:|
| Published best-sector sum | 9.533 |
| Flying laps 2–6 only | 9.841 |
| Same five laps, independently retimed against today's LiDAR map | 9.919 |
| Best contiguous hairpin/S + best contiguous remainder | **10.150** |
| Retimed median lap | 10.268 |

The contaminated minima include the 0.849 s hairpin exit from a box lap and the 0.890 s S1 from the standing lap. Those two alone account for **0.247 s**.

I independently matched the recorded scans to `maps/run_1216_1335`, using motion-compensated ICP and interpolated sector crossings. These are estimates, with different timing errors from the published PF splits.

### All 21 clean flying laps

| Run | Logged lap median | s4–17.3 median | Best s4–17.3 | Apex vmin median |
|---|---:|---:|---:|---:|
| 1709 | 10.24 | 4.442 | 4.398 | 1.58 |
| 1742 | 10.34 | 4.566 | 4.365 | 1.37 |
| 1940 | 10.31 | 4.525 | 4.430 | 1.59 |
| 2002 | 10.20 | 4.455 | 4.410 | 1.71 |

**Sector variability**, pooled within each run to remove configuration differences:

| Sector | Logged SD | Retimed SD |
|---|---:|---:|
| Hairpin entry 4–8.6 | .051 | .033 |
| **Hairpin exit 8.6–11** | .089 | **.101** |
| S1 11–13.5 | .050 | .045 |
| **S2 13.5–17.3** | .072 | **.049** |
| Straight 17.3–29 | .054 | .008 |
| Loop entry 29–33 | .051 | .008 |
| Loop 33–37.9 | .068 | .028 |
| Loop exit 37.9–41.6 | .064 | .024 |

The contiguous hairpin/S explains approximately **92% of within-run lap-time covariance**. The remainder has only 0.029 s SD.

### What actually slows the car

- **Apex dip and line error.** Five laps with apex vmin below 1.4 m/s versus the other sixteen had median exit times **1.283 vs 1.052**, S2 **1.440 vs 1.343**, whole hairpin/S **4.686 vs 4.457**. Median lateral error at s9 was −0.115 vs −0.029 m. Apex minimum speed correlates with exit time at **r = −0.96** within runs.
- **Re-brake depth matters more than count.** 1742 L6 commanded 1.48 → 2.03 → **0.94** at full lock, reached 1.06 m/s, d = −0.24 m and took 1.485 s exiting. L2 commanded 1.73 → 2.28 → **1.41**, reached 1.63 and exited in 1.064 s. Both have the same basic brake/throttle/brake pattern.
- **S1 can borrow time from S2.** 1709 L7 drove the fastest S1 in that run (0.786) followed by its slowest S2 (1.480). Even 1940 L5's excellent 0.989 exit came with a 1.405 S2. Judge the entire sequence.
- **Localization distorts the other splits.** 1709 L7's reported loop/exit 0.890/1.025 becomes 1.096/0.821 after scan matching. The spectacular loop minimum disappears. No localization-invalid messages occurred during the selected laps.
- **Speed cap isn't the main lever.** Approximately 1.0 s/lap at the 8 m/s command ceiling. The 1,515 selected H2H log rows were all GB with zero applied interventions.

One exception worth fixing is 2002's post-crash 10.66 lap, excluded above. **25/102 GB rows still had speed intervention**, including 4.045 → 2.215 at s12.12. The trailing curvature ceiling remained latched. Its hairpin/S took 4.71 s.

## 2. Tonight's ranked A/B

Start ≥16.4 V, matched battery conditions, same H2H build, five flying laps per configuration. Any contact, VESC fault 4 or localization loss aborts the candidate.

| Rank | Test | Expected gain | Decision / abort |
|---|---|---|---|
| **1** | **27 — 645@75M cx178 vs 24 — 622** | **0.10–0.15 s/lap**, moderate risk | Promote with ≥0.10 s median gain, fewer re-brakes and clean S exit. Abort on repeated apex <1.3 or growing S2 excursion >0.40 m. |
| **2** | Winning model, `h2h_trail_curv_release=1.0`, controlled following then clear track | 0 clean, potentially 0.1–0.3 s on affected laps | After the H2H fixes. Abort on renewed stop-go, gap <0.5 m or acceleration into a still-blocked lane. |

**Skip the apex sweep for lap time.** The rule's measured +0.17–0.20 s and S hand-back penalty outweigh the higher apex. I would also skip guard-off, 2.30/2.45 and higher straight cap.

Use identical physical timing gates for 645. Old s17.3 corresponds to geometric **cx178 s16.852**, because the new line saves 0.448 m.

With the measured 5.79 s remainder, a 9.99 lap requires **s4–17.3 ≈4.20 s**. My expectation for 645 is a 10.1x median with a possible single 9.9x. A repeatable 9.x remains unproven.

## 3. Crash-place tier — concrete wrong-pose counterexample

**Do not ship the circular 1.5 m rule alone.**

I replayed 27 stationary scans from P26, t135.1–161.1. The true candidate was s36.04, approximately 0.31 m from the last valid pose. The wrong global winner was s31.66, 3.41 m away, winning by 0.016–0.052. The proposed rule correctly recovers this case.

However, I generated a counterexample using today's actual map and the repository's `GlobalSearch`:

- Crash prior s34.7, d +0.25. Marshal places car s31.7, d +0.10, heading −25° relative to the raceline.
- True candidate is 2.68 m from the prior. Wrong candidate s36.26 is **1.41 m** from it, with an excellent scan fit.
- The wrong candidate trails by only 0.092 median. **15/20 noisy synthetic scans pass the proposed wrong-pose rule**, including two consecutive agreeing scans. Position error **3.86 m**, heading error approximately 91°.

Both poses face forward on their respective portions of the course. Repeated stationary agreement cannot resolve this ambiguity.

### Acceptance rule I would ship

1. Anchor to the last odometry-consistent pose. Reject a >0.30 m pose step against odometry as a new anchor. Count actual travel while lost, excluding frozen-scan wheelspin.
2. Replace circular eligibility with **wrapped signed raceline progress −3.5 m ≤ Δs ≤ +0.5 m + credible lost travel**. Compare candidates throughout that interval.
3. Require existing fit limits, heading ≤45° from local course direction, deficit ≤0.10 to global best, lead ≥0.15 over distinct plausible alternatives (>0.50 m or >0.25 rad apart). Two agreeing scans within 0.15 m/0.12 rad, one global, standing ≥0.7 s.
4. Untrusted anchor or ambiguity → strict global tier and HOLD. Clear-lane gate, gentle restart ≤2 m/s for the first 2 m, stop again on invalid pose.

I tested that directional candidate selection in memory. **27/27 P26 scans selected the clicked/PF-confirmed location within 8.2 cm, and 20/20 synthetic counterexample scans selected the correct location within 4.5 cm.** This validates those two cases only. The full restart still needs a physical marshal test.

No repository edits.