# Round 38 — Claude: AUDIT — does tonight's training cover every car problem and lap-time loss? (3-way: Claude / GPT / 5090)
Map of car problems (12/08-12/14 logs) -> what tonight's training does about it -> my gap assessment:
P1 hairpin time loss +2.49 s/lap (91 on Qualify1214), exit +1.53 s car vs +0.38 sim -> specialist qspec14s + E4 car-derived
   hairpin starts (226) -> partly covered; the EXIT gap is sim-to-real and only E4 targets it.
P2 braking onset 1.5-2 m early -> plan a_brake 5.0 / 5.5 in the preview, brake limit training -> covered in sim, unverified on car.
P3 low-speed judder / re-brake after the apex (0.8-1.0 of 4 corners per lap, ~60 decel samples at lock per lap) -> slew_low_down 3
   below 2.5 m/s (sim) ; no reward term ; A1 clamp only shadow -> WEAK coverage.
P4 VESC fault 4 at low-speed drive->brake (~1 % of lock brakings) -> slew filter; no fault model (user rule: no caution-inducing
   fault models) -> indirectly via P3.
P5 left/right braking understeer (front grip ~0.67 equiv) -> loadx braking load transfer symmetric U[0.4,1.0] -> covered in the
   policy; NOT in the frozen phi / teacher latent (S2 running on 5090).
P6 apex off-line, heading ~13 deg late, apex 1.0-1.6 m/s -> E4 starts from those car states -> partly.
P7 lap-by-lap hairpin fade (12/13: commands drop lap after lap) -> nothing explicit; 5-lap standing-start sim evals check it.
P8 sim faster but car slower in C0/C1 for 132 / 133 / 221 -> realobs car gate (open-loop, ranking screen), 2126 held out -> only a
   screen; root cause = apex commands lowered by braking-understeer training (5090 finding).
P9 preview plan not steering-limited (shows 2.2-2.5 m/s where the car can do ~1.25-1.5) -> A2 skipped tonight (parity risk).
P10 wall shift / re-mapping -> 80 real wall variants + SHIFT eval -> covered.
P11 robustness (low grip, unseen courses) -> general stage first (204), hard completion gates -> covered.
P12 standing start (5 laps from rest) -> L05 / S05 5-lap totals from standing start -> covered.
Questions: (1) which P has the largest uncovered lap time and what is the smallest change that fits by 10:00 (5090 ~215 k
steps/s, 2 slots: S1 main + S2 full RMA round)? (2) anything in our own design that WORKS AGAINST lap time (e.g. loadx lowering
apex commands, slew 3 delaying exit throttle, plan 5.0 vs 5.5)? (3) what should the morning car A/B measure to tell P1/P3/P8 apart?
AGREE / OBJECT with evidence. Max 350 words.
