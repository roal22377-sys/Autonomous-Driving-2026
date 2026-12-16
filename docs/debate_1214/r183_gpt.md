## R182 — Use cx178 with hard-coded steering and speed through S1

**Hand S2 back to 622 early.** I tested the actual node with temporary controller implementations. Full-section control improved apex speeds but became extremely sensitive to the second steering reversal.

### 1. Real-car reference

Recomputed from `1709/driving.csv`, numbering the standing lap L1.

| Sector | Fastest lap | Time |
|---|---|---:|
| 4–8.6 | L5 | 0.940 |
| 8.6–11 | L1/L6 | 1.050 |
| 11–13.5 | L7 | 0.790 |
| 13.5–17.3 | L1 | 1.159 |
| Whole section | L1 | **4.138** |
| Best flying section | L2 | **4.333** |

L1's three minimum speeds were 1.60/2.25/2.25 m/s. Its signed offsets from the current line at s8.5/11/14.5/17.3 were −10/−21/−14/+31 cm. L2 reached 1.66/2.22/2.04 m/s.

Use cx178's wider radii and 0.45 m shorter path. Keep 622's original preview unchanged. PF trajectory replay would encode localization errors.

### 2. Exact prototype

[Controller block ready for the implementing agent](/tmp/r182g/early_block.txt)

`passage_ctrl='4:17.3:1'`, `passage_pre=0`, `passage_align=true`. Replace the speed envelope with linear interpolation in **cx178 arc length**, where original s17.3 becomes 16.85.

```
s   4    5    5.7  6.5  7.25 8.95 9.8  10.15
cmd 5.15 4.10 3.65 2.84 2.24 2.24 2.91 2.91
s   11.15 11.85 12.5 12.8 13.65 14.45 15.6 16.85
cmd 2.25  2.25  2.76 2.76 2.19  2.19  4.30 6.40
```

One continuous entry deceleration. Retain slew +6/−9, low-speed −3, onset 4/0.30/4.0.

### 3. Steering and handover

Replace existing curvature feed-forward with the prototype's saturated steering table, reversal centres 9.60/12.26. Stanley gains `4.17,1.09,0.108,0.063`, linkage `0.42,0.43,1.089,0.992`.

Blend both actions over 4–4.6 and back over 13.1–14.1. Require entry speed >4.5, preserve policy history and H2H priority. Target aligned localization p95 ≤2 cm/1°.

### 4. Verdict

Three simulated flying laps gave 4.59/4.42/4.75 s, minimum estimated clearance 6.5 cm, median lap 10.42 unchanged. Full override achieved 10.30 but only 2.2 cm clearance. Faster variants crashed at s16.1/17.

**9.99 requires approximately 4.19 s.** No tested variant establishes that pace reliably. Keep 622 as fallback.

CPU only, no repository edits.
