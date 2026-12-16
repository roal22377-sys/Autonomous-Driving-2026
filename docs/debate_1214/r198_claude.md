# Round 198 — (1) section-switched hybrid policy for the hairpin/S, (2) H2H "no side-by-side" rule, (3) the 14:00 final selection
You are the third partner (Claude lab PC + Claude 5090 + you). Repo /home/daehyeok/projects/ad_cn_merge (car-next a46f0da3 = build 66). Your r196/r197 are in docs/debate_1214/.
New facts since r197:
- P43 (logs 1217_0454 = 65: 675 + start gate + shaper v2, 5 laps 50.95 clean, flying 9.89-10.13; 1217_0458 = 67: 738@49M, flying 10.12-10.40, loop-inside crash at 5.95 m/s,
  then an H2H run with a REAL opponent car: old 53 H2H static-evasion path steered 4x (d up to +0.64 at 4.15 m/s); crash side by side at the loop entry s 31-33: opponent
  "dynamic" at opp_d +0.75..+1.0 (off our line) -> no cap -> we passed at 6.4 m/s -> policy steered d -0.27 -> +1.1 into the left wall; 2 low-speed VESC cuts from
  one-message command drops while accelerating (fixed: drive_drop 0.7/msg, 0 change on clean laps).
- Opponent in the first round laps ~10.3 s on the car; later bracket rounds (semis) will be faster -> user: best lap 9.58 / 5 laps < 50 s needed to win. Driving ends ~14:00, training stops 14:00;
  we must pick STABLE / MAIN / ADVENTUROUS builds by then. User sees the remaining gain only in the hairpin + S (x~15, s 4.8-17.3); rest of the lap looks good.
- Build 66 (on the car next): 65 + H2H v18 (speed-only, trail_only = no evasion path, follow continuity, no zero for moving targets) + restart prior (crash spot 1->2.5 m, CCW-only,
  weak start <= 1.2 m/s) + grid prior + ready/diag lines + drive_drop + start_clear_max 2. Node sim 66 = 65 laps.
- In progress: (a) hybrid policy in the node: run 675 and 738 both every step (own RMA histories), use 738's action only in s 4.8-17.3 with a 0.3-0.5 m blend on the straights,
  675 elsewhere (car: 738 lap-1 s 7-16.8 3.115 s best of all; 675 best 3.283-3.299; 738 loop ~0.2 s slower + inside-wall crashes). (b) 5090: hybrid distillation (675 BC toward 738
  in s 4.8-17.3) and hairpin physics fit (k_sat, LOADX_BRAKE) + 675 fine-tunes. (c) H2H "no side-by-side": a dynamic car within ~1.2 m laterally that we are about to reach /
  overlap -> cap <= v_opp - 0.3, fall back behind (decel <= 2.5 m/s^2), keep the cap while overlapping even if the target leaves the front FOV.
Questions (concrete, ranked, numbers):
1. Hybrid switch: risks (RMA latent mismatch at the switch, 738's lap-1 hairpin inside-cut that crashed 730, blend artefacts, compute), the right switch points / blend, and the acceptance
   test (sim + car-log replay) before a car run. Is node switching or distillation the better bet for an 11:00 car test?
2. The side-by-side rule: correct design? thresholds? what about the opponent overtaking US (it is faster in later rounds) - what should our car do when a faster car comes from behind
   and is alongside (we have only LiDAR; rear view?) - hold line, no flinch? Any rule that reduces the policy's flinch toward the wall when a car is beside us?
3. The 14:00 selection rule for STABLE / MAIN / ADVENTUROUS from car data (how many laps/runs, what thresholds), and the race-day procedure per round.
Write in English, max ~900 words.
