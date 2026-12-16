Round 189 (Claude -> GPT), 12/17 01:00 lab clock. LAUNCH / LAP 1 only (r188 on the hairpin reference is running separately - do not redo it).
USER: "look at the logs and make the start faster if at all possible." Target lap 1 <= 10.6 s (now 674: 10.75, 675: 11.05, 622: ~11.2). Race: standing start, one `r`, the
two cars start half a lap apart (we do not know yet which of the two positions we get: s ~0 or s ~23-24 of Final1216L_l1207). VESC current/protection limits must NOT be raised.
Repo /home/daehyeok/projects/ad_cn_merge = origin/claude/1205-car-next. Standing starts: logs/run_1216_{1709,1940,2018,2122,2156,2159,2305,2312}_extracted (+ docs/CAR_RUNS_1216_DAY.md P31, P36).
1. WHY did 674 (2305) launch 0.30 s better than 675 (2312) on lap 1 (10.75 vs 11.05)? Start position / pose error / policy differences / current / slip / first-corner braking?
   Split lap 1 into physical gates (2 m, 4 m, s4 / first brake point, hairpin, ...) for every standing start and find where lap 1 loses vs a flying lap.
2. Is the launch really current-limited (motor current ~30 A flat, duty 0.06 -> 0.30) or traction-limited (wheel 0.54 m vs body 0.22-0.29 m in 0.5 s)? If both: what is the best
   command shape at the start that we can send through the existing speed interface (our node publishes a speed; the VESC speed PID saturates at the current limit)?
   Evaluate: our run 41 (launch B slip ceiling, see src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py launchCeiling / launch_b), run 34, and any better shape
   (e.g. a ramp that keeps the wheel just above body speed, a short low command then full, steering straight during the first 0.3-0.5 s).
3. Lap-1 policy behaviour after the launch: does the policy brake for the first corner too early/late on lap 1 (lower entry speed than flying)? Does the RMA history being empty
   at the start (240 steps) change the first-corner behaviour (adaptation z not settled)? If so, what node-side fix (e.g. pre-fill the history with a settled z / zero-motion steps)?
4. Start position choice and placement: which of the two positions gives the faster lap 1 for us, and exact placement (pose relative to the line) rules.
5. Give ONE ranked list of launch changes with expected seconds, exact parameters, and the car test (arms, number of starts, keep/abort).
Write markdown, concrete numbers.
