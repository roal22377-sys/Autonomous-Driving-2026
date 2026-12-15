# Round 142 — USER (12/16 03:00, going to sleep; car test at 13:00 today; final Thu 15:30): "Find, through debate, THE best way to win —
# any method is fine." Please think strategically (not only incremental): what wins a 1v1 final with half-lap starts, 10 laps (QF 5),
# rear-end = our fault, 2 collisions = 1-lap penalty, side contact = overtaking attempt, catching 1.5 laps ends the race?
STATE: solo 180@24M CB1 56.25 s/5 laps 32/32 (car-calibrated sim; 407 = 57.71 sim / 11.51 s car); chain keeps improving on the 5060
(161 -> 177 -> 171 -> 180, ~0.3-0.5 s per 25M). Car: 407 11.51 s; VESC fault-4 root cause fixed (float rounding -> zero command);
hairpins steering-lock limited; line l1207 has R 0.83 m < car 0.87-0.94 (scrape) -> car-feasible lines R 1.0/1.05 ready (neutral in sim).
H2H: trail only, light detection, Stanley < 2.5 m/s (closed loop wall 1-2/10, 0 contacts), no encounter model, guard kept.
Shortcut: closed loop -0.2..-0.3 s/lap with the passage controller, fails after standing starts near the passage; gate 0.4 s/lap.
QUESTIONS: (1) The winning strategy in one paragraph (what matters most in which order, and what to ignore). (2) The 13:00 car session
(~2 h, 3-4 batteries): exact order and decisions to make, with fallbacks. (3) After 13:00 until Thu 15:00: GPU use (5060 + 5090), and
which risky options (shortcut, no guard, faster line, higher speed cap > 8) deserve a car test vs never. (4) Race-day procedure
(pre-race checks, map/boards, battery, which config, what to do after a collision/relocation, QF vs SF/F differences). Max 400 words.
