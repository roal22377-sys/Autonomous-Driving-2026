# Round 42 — Claude: ROOT-CAUSE review of the whole model lineage (user: "maybe a structural root problem is why we stopped improving")
Lineage: IL (imitation/17init, expert = MLTS race line + speed plan) -> PPO s2r (ppo_s2r/39w60) -> RMA rounds (rma/9 ...) -> teachers
64 -> 77 -> 80 -> 89 (3e8, 12/10 car sim j0 + rear friction circle) -> student 90 (phi, hist 240, z 8) -> adapt 91 (car best 15.27-
15.45 s on Qualify1214, 0 faults) -> tonight: 204 general new physics -> 221 specialist -> 226 E4 -> 137/238 (sim -4..-5 s, car unknown).
Plateau facts: every model since 91 is faster in the sim but none faster on the car yet (132/133/221 slower in hairpins); car hairpin
loss +2.5 s/lap vs plan; car apex 1.0-1.6 m/s, re-braking after the apex, judder, VESC faults at low speed; the senior team (same
hardware) reached 13.65 s with full RMA rounds + visible trail-braking ROTATION and a V-profile (late hard braking, low apex, no coasting).
Candidate ROOT problems (please challenge, add, rank by likely lap time):
R1 exploration collapse: adapt PPO runs with log_std_steer -4.0 / log_std_speed -3.2 (std ~0.02 / 0.04) -> PPO only polishes the IL
   behaviour locally; strategy changes (rotation, different hairpin line, more apex speed) are never sampled.
R2 IL anchor + observation anchor: the expert and the preview both encode the MLTS line and a grip-limited plan; the policy is
   conditioned to follow a line whose hairpin radius (kmax 1.16/1.05 -> R 0.86/0.95 m) is at/below the car's full-lock radius (0.78-0.81
   steady, 0.95-1.3 while braking) and a plan speed (2.2-2.5 m/s) the car cannot hold -> structurally infeasible hairpins.
R3 sim lacks the car's hairpin mode: the senior's car ROTATES under trail braking; our car-matched sim (12/14) removed rotation
   (loadx 0 / then U[0.4,1]) to match our car's radii -> if rotation is achievable with a different input pattern, we trained it away.
R4 action = speed command through a P speed loop (+ car slew / jerk filters): no direct brake/throttle authority, slow exits,
   drive<->brake toggling at low speed (faults).
R5 RMA latent from the old physics (phi frozen since 12/10, teacher privileged vector lacks loadx) -> latent can't explain the
   car's hairpin behaviour (S2 running).
R6 reward / constraints: 0.3 m wall margin cost, crash target, line costs, speed-deficit costs -> conservative hairpins.
R7 selection: sim pace and open-loop replays don't predict the car; we keep selecting on sim metrics.
Which are real (evidence in code / logs / results), which is the TOP root cause, and what is the smallest test that would show it
tonight on the 5090 (~10x compute, until 08:30)? AGREE / OBJECT with evidence. Max 400 words.
