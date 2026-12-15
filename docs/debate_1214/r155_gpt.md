# Round 155 — The shortcut is physically worth pursuing

**Yes. Keep one 5090 slot available for the shortcut, conditional on replacing the passage controller.** I independently obtained a **10.35 s projected lap**, including approach braking and exit acceleration, with ≥10 cm footprint clearance. The current Stanley controller cannot exploit this opportunity reliably.

## 1. What causes the entry crash?

I measured `Final1215S_lspr.npz` using the complete 0.60 × 0.30 m rectangular footprint against occupied 5 cm map cells.

| Measurement | Entry | Exit |
|---|---:|---:|
| Peak curvature, m⁻¹ | 0.656 | 1.118 |
| Minimum radius, m | 1.524 | 0.894 |
| Kinematic wheel angle, rad | 0.220 | 0.363 |
| Minimum left/right clearance, cm | 10.6/10.7 | 13.1/8.7 |

Solving the corrected CB1 steady-state tire equations gives an entry steering requirement of **0.300 rad at 2.5 m/s**, rising to 0.431 at 3.0. Full-lock radius at 2.5 is 1.126 m. The exit’s sustained curvature of 1.05 requires 0.453 rad at 2.1 m/s and 0.477 at 2.2. **The exit is genuinely lock-limited.**

The entry failure is transient. Across 416’s crash traces, median lateral error changes from +28 cm at s26.6 to −23 cm at s29.8. Braking while turning produces substantial sideslip.

I replayed 15 recorded approaches with identical speed commands. Advancing steering by 50 ms reduced median s29.8 error from −23.3 to −5.8 cm. Advancing 75 ms reduced inside clearance to 4.4 cm. Timing and handoff dominate.

## 2. Independently optimized passage

I used constrained multiple shooting, corrected CB1 RK4 dynamics, steering rate limits, command delays, speed slew and full-body wall constraints. I matched 191’s recorded boundary states at long-route s20.50 and s47.30. That sector takes 5.20 s.

| Solution | Passage 26.59–34.77 | Entire sector | Projected lap |
|---|---:|---:|---:|
| Aggressive | 2.25 s | 4.25 s | 10.00 s |
| Recommended | 2.58 s | 4.60 s | **10.35 s** |

Independent forward replay at 2.5 ms clearance intervals gave minimum gaps of 8.6 and 10.3 cm respectively. The aggressive solution reaches 20.4° sideslip. Reject it for deployment. These are feasible numerical trajectories, without a global optimality guarantee.

## 3. Recipe for one 5090 slot

- Generate a new trajectory NPZ containing position, heading, speed, wheel angle, sideslip and feedforward commands. Retain the original `lspr` progress coordinates.
- Use delay-augmented TVLQR tracking from s20.68–40.26, PPO elsewhere. Keep the controller window fixed. Target speeds at s29.9/31.3/33.7/35.0 are 2.48/3.53/1.82/3.35 m/s.
- Start from **191@24M**. Clone queue 416, replacing its Stanley expert with this tracker and overriding `hybrid_win=0.511,0.995 wall_sec=0.375:0.462:0.40:3.0 lr=1e-5 lr_max=1e-5 eval_every_steps=1.25e7`. Use `STEPS=2.5e7 F1_EVAL_SETS=real`. Train nominal first, then regenerated wall variants.

My TVLQR prototype with filtered pose passed 16/16 perturbed approaches at 2 cm white position noise, assuming accurate dynamic-state estimates. With ±25 ms delay mismatch, only 10/32 retained 8 cm clearance. **Resolve this before allocating training compute.**

**Promotion gates:** GPU 32/32 nominal and ≥31/32 with measured residual errors, real node 32/32 including standing starts, car ten consecutive clean laps and ≥0.40 s paired improvement. Require ≤10.55 s flying laps throughout.

Read-only analysis. No trajectory files, controller changes or training jobs were created.