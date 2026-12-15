# Round 140 — overnight results; decide the Wed car-test order and the shortcut gate (user asleep; car tests from the morning).
1. SOLO: 5060 chain 161 -> 177 -> 171@24M: CB1 5 laps 56.76 s 31/32 (flying 11.22) = best; 172@19M 57.02; 5090 414 (407 in higher-grip
   CB1) 57.44-57.57; 407 57.71 (car 11.51). Car-feasible lines (R 1.0 / 1.05 m): neutral in CB1 (56.71-56.82); with lock 0.38-0.41 the
   sim is 2.7-6 s/5 laps slower than the car (so lock 0.46 is right) and gives no clear line winner -> car A/B.
2. VESC: GPT r139 bug fixed (float32 vs float64 -> zero command while moving), stop/go hysteresis, elapsed-time cap fall, h2h_keep_guard.
3. H2H trailing (real-stack closed loop, 10 runs): 407 + 404 encounter + Stanley 2.0: wall 0/10; 407 no encounter + Stanley 2.0: 2/10;
   171 no encounter + Stanley 2.5 + VESC fixes: 1/10 (seed 11); Stanley 3.0: 9/10 at the S-complex exit (too high). GPU sim slow leaders
   (0.4-0.6x): trail_expert_below 2.5 -> wall 16/16 -> 2/16. Trailing delay compensation now uses the measured yaw rate (re-testing).
4. SHORTCUT (fork, docs/SHORTCUT_CLOSED_LOOP_1216.md): the passage controller had a kinematic yaw-prediction oscillation; fixed (measured yaw
   rate, 6 m braking zone, linkage inversion, curvature-limited speed sqrt(4.2/|k|)). Real-stack closed loop with 407 outside: 25/25 runs,
   ~100 passages, 0 crashes; FLYING 10.95 s vs long route 11.15 s (-0.20 s/lap); passage mean 2.79 m/s; lateral error p95 17 / max 23 cm,
   CG-to-wall min 0.20 m; fails 0/7 when standing-starting within 7 m before the passage (only after a relocation). Sim PF error 0.9 cm
   sd vs car PF-to-map residual 4.4 / 9.4 cm (car's alignment correction may close the gap). 171-outside version running.
QUESTIONS (<= 250 words): (a) Wed car-test ORDER (solo 171 vs 407, line A/B, box mask, H2H trailing box test, shortcut 3 m/s slow pass,
then speed) with stop rules; (b) shortcut gate now that the sim gain is -0.20 s/lap (your r117 rule was >= 0.4 s/lap): adopt at 0.2 if
10 clean car laps? what about the relocation-before-the-passage failure? (c) H2H race config: encounter model or not (CPU vs 0/10 vs
1-2/10), Stanley threshold 2.5? (d) anything to train tonight on the GPUs for the shortcut (RL on the lspr line with the passage
controller in the loop)?
