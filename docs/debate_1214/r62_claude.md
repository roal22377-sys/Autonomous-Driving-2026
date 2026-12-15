# Round 62 — Claude: QUALIFYING DECISION (15:30 today; 5 laps from a standing start, 3 attempts, best counts, a crash = scored by waypoints)
Car today (Qualify1214, l1207, cap 8): 91: 1257 79.41 s (laps 15.56/15.54/16.13/16.28/15.90, 0 faults), 1410 78.53 s (15.94/15.29/15.89/
15.68/15.73, 0 faults) then a C0 crash on lap 6 with the PF ~1 m behind. 249: fault + crash, then a clean retry at 91's pace (4 laps 63.29
vs 91 63.53). 247: 4 faults / off-course, retry slower (81.44). 145@13M (91 + CAL): sim = 91 within 0.05 s per hairpin, fault_risk 0 %;
its car run is pending (may arrive before 15:00). Root cause of every C0 crash today: PF 1-2.3 m behind at the turn-in (end of the main
straight differs from the 12/14 map; the user was asked to restore / clear it). 5090 recommends 91 for all three attempts; GPT r57: bank
attempt 1 with 91; promotion only after two clean wins larger than 91's own spread (0.9 s today).
Proposal: attempt 1 = 91 (preview_race91g_b9_q14). Attempts 2 / 3 = 91 again unless 145 (if it runs clean today) ... no: 145 has one
run at most -> not promotable -> 91. Procedure: fresh battery >= 16.0 V per attempt; straight end restored / nobody standing within
LiDAR view near C0; re-localise at the grid (standing start pose found before go); after each attempt the car PC runs the C0 wall check
(car_log_index now has it). Contingency: if attempt 1 crashes at C0 with the wall check showing PF behind -> attempt 2 still 91 after
re-checking the straight; no untested config changes (no new speed caps: the policy was trained at cap 8 only, the cap is an input).
Question: AGREE/OBJECT; anything to change for attempts 2 / 3 (e.g. 145 if it runs clean and faster today? the 249 retry?), and the
minimal procedure. Concrete, max 200 words.
