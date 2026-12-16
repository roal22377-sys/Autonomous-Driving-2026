# Round 196 — P41 and the 15:30 final

**Keep 675@50M with #53 fast release, race mode, grip shadow and unchanged VESC limits. Retire #60. Give neither 730 nor 738 race-car time.** Qualify one combined build for release, recovery, clearance and following. #53 remains the pace benchmark.

The race arithmetic matters. Half a lap is approximately 5.3 s. Gaining 0.5 s/lap closes 2.5 s in five laps. **Catching takes 10.6 laps at steady pace.** Even 50.21 versus 53.0 leaves approximately 2.5 s separation. An opponent mistake, shortcut merge or crash changes that. A single 5.8 s recovery exceeds our projected winning margin.

## 1. Why lap one failed — ranked

I aligned control, localization, raw scans and post-mux commands against 77dbf1ac. The first 2.30 s by scan timestamp after keyboard release reveal the strongest common difference.

| Run | First valid s / d (m) | Commands/s | Stale previews | Gaps >60 ms | Longest gap |
|---|---:|---:|---:|---:|---:|
| #53 0130 | 0.96 / −0.29 | 39.1 | 0/90 | 0 | 49 ms |
| #53 0236 | 0.83 / −0.34 | 39.1 | 0/90 | 0 | 44 ms |
| #63 0352 | 0.29 / −0.16 | 34.8 | 4/80 | 3 | 86 ms |
| #60 0358 | 0.16 / −0.23 | 14.8 | 15/34 | 22 | 104 ms |

1. **#60 — stale control and late braking.** Its first two post-mux commands were **7.18 and 6.88 m/s on `map_lost`**, wheels stationary. The warning failed to enforce zero. PF age reached 630 ms. Sent speed rebounded 2.82→4.09 before the apex rule. At +2.812 s the policy requested 1.84, the node requested 2.27 and brake shaping sent 3.15. At s8.2 the floor raised a 0.63 policy request to 1.60 upstream of shaping. Overspeed preceded the floor. Full left then ran wide.

2. **#63 — excessive sustained left steering, compounded by timing and placement.** On its 12 recorded inputs from +1.80 to +2.30 s, mean requested steering in radians was **675 0.286, 730 0.383, 735 0.386, 738 0.406**. Deployed-model replay matched within 0.001 rad. #63 peaked at 5.24 m/s wheel speed before the hairpin, below both #53 peaks (5.46/5.57). Heading error already reached +17° before the late invalid preview. Open-loop replay establishes command differences. It cannot establish alternative trajectories.

3. **RMA and launch rank lower.** `agent_node.py` resets both histories every teleop scan. Substituting the empty-history latent changed #63 mean steering by +0.011 rad and #60 mean speed request by −0.033 m/s. Launch shaping was off. All four drew approximately 30 A median at +0.3–1.3 s. #53 started farther forward and right with uninterrupted feedback. Two successes cannot isolate placement.

**Fix before the grid.** Mark the legal #53 starting pose. Warm for ≥30 s from first drive, require five consecutive seconds at PF ≥12 Hz, commands ≥35 Hz, zero invalid previews and gaps ≤60 ms. Reset `readyTick` on teleop interruption and monitor until explicit acknowledgement. Gate actual mux handover, reject queued commands, enable `race_lost_inhibit` and verify final zero through slew and kick until valid pose and clear path. Apply the long warm-up only before the race.

## 2. Minimal H2H

**Keep detection, stationary-obstacle stopping and speed-only following. Never request a lateral pass.**

#61 already logged zero evasion paths. At 60.67 s it was exiting S2 at s16.01. Full left preceded detection response, then steering reversed. At 82.47–82.75 s TRAIL dropped to GB with a visible target, returning at 1.02 m. Raw LiDAR still affects PPO steering. Maintain validated lane tracking through encounters, with zero target-derived offset. Hand back after eight clear samples within 0.15 m and 0.15 rad.

My raw-scan planner replay using logged detector timing matched v17a zero/nonzero status on 3,156/3,161 valid post-release rows. **v17f still produced zeros in all six 0.5 s pre-fault windows.** Five windows changed target ID. Strict following resets on ID change, gap <1.1 forces zero, and fallback RSS uses `stop_below=1`. Actual post-mux decreases were ≤0.30 m/s per message. Replay cannot establish electrical fault causality.

- Test `track.near_d=0.35` around S2 exit only. Track 6 at d≈0.33 missed the 0.30 early gate. Replay advanced first cap from 60.670 to 60.137 s, gap 1.19→2.13 m, with no additional caps across either #53 block.
- Start matching earlier. Test center gap `max(2.2, follow_gap(vLead)+0.5)` with reaction ≥0.40 s, enlarged for stale data. Detection-to-publication age alone was 0.275 s p95. At 2 m/s target approximately 2.8 m. Use `vLead + 1.0 × gap error`, +1.5/−3 m/s² slew, bounded by stopping distance.
- Preserve continuity across label flicker for the same verified object. Never transfer speed credit to a new obstacle. Remove classification-only STOP steps. Retain emergency braking, stationary hold and automatic pull-away after 0.3 s verified clear. At 0.6 m, matching may already be unsafe.

## 3. Clearance and training

**Survey first.** The 5090 distance-transform convention gives minimum line clearance 0.351 m on Final1215L but **0.291 m at s1.29 on Final1216L**. This warrants checking against map resolution. A smooth 4 cm right correction centered at s1.2 over ±2 m gave 0.330 m geometrically. Recheck after remapping. Survey cones and curbs physically. Treat contact as unacceptable regardless of uncertain scoring.

Raw fifth-return footprint gaps at the last right were 10–15 cm on #53’s five laps and 2–11 cm on 730’s twelve passes. Low cones may be invisible. Test a smooth 10 cm outward preview shift over s41.6–47.6, peaking s43.2–44.8. Added path ≈0.082 m or **12 ms at 6.8 m/s**, geometry only. Verify actual tracking. Avoid abrupt virtual steering fences.

**5090 experiment only.** Start from 675, then 735 if capacity permits. 738 already used center-margin cost 20 at 0.34 m and still had 0.4 cm minimum simulated body gap. Extend `cc_hpw` to swept oriented body clearance g against surveyed edges. Add `20 × dt × clip((margin−g)/0.05,0,1)`, margin 0.15 m globally, 0.20 at s5–12.5, 35.5–38.5 and 41.6–47.6. Retain collision termination. Mix 40% recorded grid starts, 30% flyers, 20% turned placements, 10% following. Randomize recorded latency bursts, left saturation and coupled RWD slip.

## 4. Qualification and freeze

Before powered tests, require the old build to reproduce P41 failure signatures under recorded timing. Test fixes against both clean traces with unchanged unobstructed guard outputs and no paired time loss. Require 64/64 stressed five-lap finishes, zero contacts, zero unsafe releases and 12/12 clear recoveries. Reject challengers missing these gates.

| Minutes | First session |
|---|---|
| 0–4 | Survey, pack, tires, steering, stop switch, readiness |
| 4–10 | Immobilized launch veto, three legal starts, one five-lap block |
| 10–17 | Team turns car in place, angled and near-wall placements, blocked then clear |
| 17–23 | Remote soft target, static S2 exit, 1.5–2 m/s follow, stop, pull-away, loop |
| 23–25 | Inspect logs and save exact build |

Test v17b local search, `push_gap=1` and 0.5 m swept restart check. Disable timed blocked escape. Require hands clear, no wall push, no second key and motion within four seconds of clear placement. Abort on contact, fault or blind launch. Keep people off the live course.

After 10:00 remap, reproject all zones. Session two repeats encounters, placements and two standing five-lap blocks on one build. At 12:30 select only a passing configuration. Verify loaded checkpoint, map, course, YAML and rollback hashes by 12:50.

**Freeze 13:00. If none passes, report no qualified build.**