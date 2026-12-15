# Round 116 — Claude: DECIDE the final plan from tonight's FIRST FINAL-MAP CAR RUNS (user: route decision, where to optimise, box effects,
# acceleration headroom, how to train; solo pace with no car ahead must be optimal so we are never caught; race Thu 15:30, 5 or 10 laps).
CAR (long route Final1215L_l1207, all 0 faults, loc 100 %): 156+_vg 11.54-11.72 s laps (5 laps 58.12), 260+_vg 58.9, 91 11.74-12.5. The car is
~4 % FASTER than the CB0 sim here (156 sim 60.47). Only loss vs plan: the right complex (s 6-16 m) +0.76-1.14 s/lap, exit pull-away 0.31-0.42 s.
H2H shadow false triggers only while parked. Accel: motor current pinned at the 30 A VESC limit at every speed (input 2-8 A, duty 0.1-0.3):
no electrical headroom except the current limit (not changed: motor burn on 11/26); oddly low accel at 1.5-2.5 m/s (1.4-2.5 m/s^2 vs 4.4 at
5-8 m/s, same 30 A). Box: full-current accel -9 %; LiDAR sees our box at 0.22-0.31 m right-rear (self_mask param added, default off).
ROUTE: MLTS car-realistic (kmax L 1.05 / R 1.0, 0.30 m): shortcut 11.18 / 10.32 s vs long 12.10 / 11.12 s (a_lat 4.4 / 5.5); the car's long lap
11.6 ~ a_lat 5.5 x 1.04 -> shortcut estimate ~10.8 s (-0.8 s/lap) if the passage goes ~2.2 m/s. Pure-pursuit expert at 0.5 x plan: long 29/32
laps, shortcut 17-18/32 laps, lap times shortcut <= long by 0-5 % even that slow. PPO alone never learned the passage (crash 99 %); expert-BC
runs queued (5060 162 after the long-route run 161; 5090 403). Body clearance 0.11 m in the passage (0.27 m centre).
Questions: (1) decision rule + deadline for shortcut vs long (sim + car tests tomorrow); (2) top 3 software/hard-coding gains on the long
route now (right complex, exits, low-speed accel); (3) box in sim (a_max x0.91 only? CG / yaw inertia?); (4) training plan tonight for both
GPUs (solo first, H2H second) incl. BC / fine-tune / hard-coding. Concrete, max 250 words.
