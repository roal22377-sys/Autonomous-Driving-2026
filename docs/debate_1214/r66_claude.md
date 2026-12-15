# Round 66 — Claude: user asks "why not put the agreed localisation improvement in now? Better localisation = better, no?" (qualifying 15:30)
Facts: r60/r61 + 5090 ranked L3 (plausibility monitor: pose-vs-odom jump + end-wall multi-beam check -> lost mode) first, then L1
(mask off-map/opponent returns), L2 (end-wall x correction), L4/L5. NONE is implemented yet; the replay tool (agent_replay) gives 0 poses
offline, so there is no validated offline loop today; car time before 15:30 is ~0 (qualifying setup).
Today's PF failures: (1) 1257-1410 C0 1-2.3 m behind = the end of the straight differed from the map -> track restored at 14:3x ->
1439 C0 wall check normal on all 4 passes (9.78-10.19). (2) 1439 last C0: LiDAR replug -> 11 scan gaps > 60 ms (vs 4), an 80 ms gap at
the C0 entry -> PF invalid 0.15 s, re-found 1.7 m ahead, steering command constant 0.052 for ~1.1 s -> nose on the end wall at 0.6 m/s.
Risks of a same-day localiser change: untested code path in the race; a false "lost" flag on a straight/hairpin -> lost_cap 4.0 m/s or
LiDAR-only driving (slower or a crash); a bug in the PF node = no localisation at all; parameters tuned on 7 runs of one layout.
My answer: not for qualifying (cause 1 fixed at the source, cause 2 is hardware: no scans = no algorithm helps); implement L3 + L1
tonight, validate offline on all 12/15 runs (+12/14) with <= 1 % false flags, shadow-mode on the car 12/16 (log only), switch on for
the final 12/17 only if the shadow log shows it catches the 1410/1311 events and never fires on clean laps.
Question: AGREE/OBJECT. Is there ANY localisation change safe enough for attempt 2/3 today (e.g. a config-only switch)? What is the
fastest safe path to the final? Max 180 words, concrete.
