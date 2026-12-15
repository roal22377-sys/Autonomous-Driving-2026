# Round 82 — Claude: user idea — "at full front steering lock, set a minimum speed and always drive at or above it" (tune it)
Context r80: qualifying lost in the hairpins (+2.23 s/lap vs plan). In 1643 the steering is at full lock 60-74 % of each hairpin; slow-phase
command ~1.9-2.0 m/s but actual v 1.69-1.95 (left hairpins: v 0.2-0.3 m/s BELOW the command at full lock); apex min v 1.15-1.39; a_lat 3-4.4
m/s^2; yaw/kinematic 0.62-0.76 (understeer). The policy's speed is its only way to tighten the radius once the steering is saturated.
Implementation would be car-side in agent_node after the existing filters: if |steer cmd| >= 0.44 rad -> speed cmd = max(cmd, v_floor).
I am running the sim test now (91, Qualify1214_l1207, N02 car-matched physics, 32 trials, v_floor 1.8 / 2.0 / 2.2 / 2.4 / 2.6; baseline
N02 5-lap 81.08 s, 31/32).
My view: (+) removes the over-slow apex (1.15-1.39 m/s) and the dip below the command; (-) at full lock more speed = wider radius
(understeer grows with v^2) -> outer-wall contact unless the line leaves room; the policy was trained without it (it may brake earlier
to compensate, or crash); floor below the left-hairpin actual v needs the VESC to deliver more current at full lock (scrub) - no current
limit changes allowed; interacts with the slew_low_down 3 m/s^2 braking filter (low-speed faults).
Question: AGREE/OBJECT; which v_floor range is plausible, what gate (sim completion, wall margin, fault_risk) before a car A/B on 12/16,
and is a better variant to raise the command at full lock only when the PF lateral error is small (car not drifting wide)? Max 160 words.
