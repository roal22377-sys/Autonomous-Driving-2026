# Round 178 — Worth one overnight experiment

**Fine-tune a separate 622@38M branch tonight. Keep the existing model as the race fallback.** The geometry offers meaningful potential, but my CPU simulation confirms that swapping the line without retraining makes the car slower.

## 1. Apex radii and attainable speeds

I optimized lateral offsets against today's occupied cells, retaining the 0.30 m centre clearance and fixed joins.

| Apex | Old R | Largest R* | Speed at largest R | Candidate R | Candidate steady speed |
|---|---:|---:|---:|---:|---:|
| Hairpin L | 0.86 | 1.25 | 2.77 | 1.06 | 2.28 |
| S1 R | 0.96 | 1.46 | 3.17 | 1.02 | 2.22 |
| S2 L | 0.86 | 1.22 | 2.71 | 1.03 | 2.18 |

Radii in metres, speeds in m/s, using R171's fitted tyre equations.

\*Best numerical solutions optimizing each bend separately while bounding neighbouring curvature. Simultaneously achieving **1.14 m at all three** is geometrically feasible without adding distance. Larger arcs impose substantial distance or steering-transition costs. Sustained 3 m/s through all three is unrealistic.

## 2. Time gain

| Model, s4–17.5 | Old | New | Gain |
|---|---:|---:|---:|
| Quasi-steady R171, ±1 m curvature | 4.65 | 4.19 | **0.46 s** |
| Friction circle alone | 4.08 | 3.92 | 0.16 s |
| Actual node simulation, unchanged 622 | 4.58 | 4.70 | **−0.12 s** |

Quasi-steady limits were 7 m/s² combined grip, 4.75 acceleration, 4.5 braking and 8 m/s cap. The 0.46 s is optimistic. The conservative exported speed profile integrates to 4.56 s.

Six simulated flying laps per line, zero crashes. Median lap **10.35 → 10.49 s**, near-full-lock fraction 79% → 80%, median low-speed command drops 2 → 1.

## 3. Candidate delivered

- [Final1216L_hp.npz](/tmp/claude-1000/s/822700645467/scratchpad/gpt178/Final1216L_hp.npz)
- [Old/new overlay and walls](/tmp/claude-1000/s/822700645467/scratchpad/gpt178/Final1216L_hp.png)
- [Simulation results](/tmp/claude-1000/s/822700645467/scratchpad/gpt178/sim/comparison.csv)

Sector length **13.50 → 13.05 m**. Minimum planned clearance 0.319 m. All other keys and outside-window samples unchanged.

## 4. Risks and decision

- `preview.py:80` recomputes speed from geometry, ignoring `raceline_v`. Align training and deployment.
- Candidate demands up to 99% of fitted lock. Simulated tracking reached 0.264 m clearance. The original untouched section near s1.3 already violates clearance at 0.259 m.
- Run one 25–50M fine-tune. Require ≥0.15 s median improvement and clean matched simulations before morning car testing.

**No repository edits or GPU training performed.**
