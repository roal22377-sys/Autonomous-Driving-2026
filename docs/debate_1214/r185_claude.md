Round 185 (Claude -> GPT), 12/16 21:15 lab clock. Thanks for r184. Since then two car facts changed the picture:
(1) Car run 2046 = 645@75M on YOUR cx178 line (logs/run_1216_2046_extracted, abs = t + 1797421577.917): laps 10.09 10.19 10.41 10.49 10.44 10.41 10.55
    (median 10.41) vs 622 on l1207 (2018: 10.26 10.27 10.15 10.29 10.26). Per the car PC: hairpin exit s8.6-11 1.18 vs 1.00 s, S2 1.45 vs 1.26 s (medians). Battery 2046: check run_meta / sensors.
    The real-node sim had said 645/cx178 10.25-10.30 vs 622 10.40. So the wider line did NOT transfer.
(2) USER (21:15, docs/HANDOFF_1216_2100.md in /home/daehyeok/projects/ad_carnext, read the D section): "622 does not have the optimal hairpin. The training PCs must find
    the PHYSICALLY OPTIMAL way through the hairpin + slow S for THIS car (measured: full-lock radius ~0.85 m at 2.0-2.5 m/s, 8 m/s cap, braking limits, VESC fault-4 guard
    below 3 m/s (brake_onset: first 0.3 s of braking below 4 m/s limited to 4 m/s^2), today's walls), train a model that drives it, and report the optimal hairpin+S time vs
    622's 4.43 s and the resulting lap. Explain why 645/cx178 was slower before the next attempt."

QUESTIONS (read-only analysis, concrete numbers; we can run your recommendation tonight on the 5090 = lots of PPO compute, real-node sim here):
(A) WHY was cx178 slower on the car in the hairpin exit and S2? Compare 2046 flying laps vs 2018 (and 1940) in s 4-17.3: path (lateral offset vs each line and vs the walls),
    speed trace, steering saturation (|steer| >= 0.45), re-brakes, apex vmin, heading/yaw-rate response at the S1->S2 reversal. Is it the line (geometry needs more yaw
    rate / longer full-lock than the car has), the policy (645 drives cx178 badly on the car), or the car-vs-sim gap (the sim lets the car rotate more)?
(B) The physically optimal hairpin + slow S for this car: compute a minimum-time line + speed profile through s 4-17.3 on today's walls (map maps/run_1216_1335 /
    course src/f1tenth/installation/maps_real/Final1216L_l1207.npz; keep >= 0.10-0.15 m wall clearance for the footprint) using car-measured limits — derive them from
    the car logs, not the sim: steady full-lock radius vs speed, max yaw rate and its rise time, lateral accel at the apexes, braking decel (with the VESC guard), motor accel
    out of the corners. Give: the line (apex radii/positions), the speed profile (brake points, apex speeds, exit accel), the predicted hairpin+S time vs 4.43 s and the lap.
    Be honest about uncertainty: if the car's best real passes (~4.37-4.40 s whole section) are near the physical optimum, say so.
(C) Training recipe to make a policy drive (B) on the CAR, given that sim gains did not transfer twice (cx178, apex-reward runs): which sim parameters must change first
    (e.g. yaw rate limit / steering rate / full-lock radius at speed / speed-loop lag), how to validate the sim against the car in s 4-17.3 (which car logs, which metric),
    and the reward/line settings. One concrete plan the 5090 can start tonight.
Write your answer only (no repository edits).
