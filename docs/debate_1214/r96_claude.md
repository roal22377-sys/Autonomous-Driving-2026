# Round 96 — Claude: two user questions. (A) does 156 (148 + speed_step_cost 1.0 + slew_low_v 3.0, CB0 sim) cost lap time? (B) the final
# course is MAPPED TONIGHT -> it is NOT unseen: switch to a final-course SPECIALIST (like 91 / 249 / qspec14s for Qualify1214)?
(A) Evidence (N02, 32 trials, Qualify1214): 249 77.31 / C0 drops 71 % -> 148 (step cost 1.0) 76.96 / 44 % (faster); 149 (cost 3.0 rate 4)
77.06 / 48 %; 148 + slew 3.0 untrained 77.13 (+0.17); 153 (cost + along PF offsets + slew 3.0 trained) 77.10 @13M / 32 %; 91 + slew 3.0 81.08
(0). Slew 3.5 untrained: 148 27/32 78.73, 91 10/32. Car: every cut-out costs ~2 s + a crash/stop risk (1305, 1624, 1658). So far the
fault-safety package costs <= 0.2 s / 5 laps in sim. Keep 156 as is? Or drop slew 3.0 from training and keep it car-side only?
(B) Yesterday's specialist recipe (qspec14s): course 35 % of the training maps = 67 copies (Q14F) + 40 wall-shift variants with their own
MLTS line (Q14V) + 40 with the original line (Q14O) (tools/real_variants.py, shift 0.05-0.15 m, width +-0.05), rest = Q1210/Q1211/Q13/
Practice; selection on the course from the grid pose + SHIFT on 8 held-out variants. Plan tonight when the map arrives: race_day.py ->
variants -> qspecFIN set -> fine-tune the best bases (155 = 91 in CB0, 156 = 148 in CB0; 260/249 as references) ~25M each on the 5060
(+ the 5090 if confirmed), selection = CB0 sim on the final line + fault_risk + SHIFT (held-out variants) instead of UNSEEN as the gate.
Questions: (A) verdict with numbers; (B) AGREE/AMEND the specialist recipe (course share, variant shifts, lines, bases, steps, gates,
how much generality to keep given the map may differ on race day). Max 200 words.
