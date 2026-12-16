# Round 196 — P41 car session was a safety disaster; re-plan for the 15:30 H2H final (configs freeze 13:00)

You are the third partner (Claude lab PC + Claude on the 5090 + you). Repo: /home/daehyeok/projects/ad_cn_merge (branch claude/1205-car-next, now 77dbf1ac).
Car logs: logs/run_1217_0352_extracted (63 = 730@49M), logs/run_1217_0358_extracted (60 = 675 + apex floor 1.6 + rise<=5 at s 8.2-11.2),
logs/run_1217_0403_extracted (61 = 675 + H2H v17a, box tests with a person carrying a box). Earlier good runs: 0236 (53, 50.21 s best), 0130 (53, 50.40).
The car-side summary (P41) is pasted at the end. User verdict: "안전성이 하나도 없음, 하나도 개선되지 않았음". User rules: VESC/grip/H2H guards must not cost lap time
on clean laps; never raise VESC limits; after a crash OUR team member turns the car by hand and it must restart by itself; RWD car; 0.3 m line wall margin.
Race: 5 laps standing start, 2 cars half a lap apart, total time; opponent ~10.6 s laps with the shortcut. 2 collisions = 1-lap penalty.
Previous rounds: docs/debate_1214/r194_gpt.md, r195_gpt.md (yours).

Facts since r195:
- Lab real-node sims (car physics) were clean for all of these: 730 8/8 lap 9.96; 60 = 53 +0.003 s; v17a solo = 53, static = 53, restarts 12/12. The car disagreed on every point.
- 730 on the car: best lap 9.72 (best ever), but lap-1 hairpin crash (cut inside d +0.5..+0.7 at 4.5 m/s, s 6.6-7.8) and a loop inside-wall crash (s 36-38, d +0.35..+0.45).
- 60: lap-1 hairpin at 3.37 m/s at s 8.3 (flying 2.0) -> outer wall; released while "standing with the localization lost". Restarts 5.8-37 s.
- v17a: 6 VESC cuts in TRAIL (v_cap 0 at gap 0.6-1.4 m with the person walking 1.4-2.1 m/s; flicker new<->dynamic); went around a static box on the straight; swerved into the loop-entry wall.
- Every model incl. 53 rides the inside curb/cones (last corner 5 cm body clearance every lap).
- 5090 has 738@49M (lab real node 9.875, 8/8) and 735@49M (safe chain, lab 10.195); a hairpin wall-margin cost (cc_hpw) exists in its trainer; H2H suite (job 5) running on its CPUs.
- Max-radius hairpin line with 0.3 m margin: apex R 0.95 m (l1207 0.84) - little to gain from the line.

Questions (concrete; numbers; ranked; we have ~2 more car sessions before 13:00):
1. Root causes of the lap-1 crashes (730 and 60) from the logs: RMA history / z after a standstill, pose at release, launch profile, or the model. Why does 53 not crash on lap 1? Fix?
2. Is 730/738 salvageable for the race in 8 h (e.g. 5090 fine-tune with body-clearance margin + lap-1 standing-start episodes + loop inside margin), or should the race model stay 675?
   What would you train exactly (costs, margins, scenario mix) and what acceptance test BEFORE any car run (given that our sims missed all of P41)?
3. The H2H cap-to-0 with a walking target and the static-box go-around: what is the minimal safe H2H for the final (a car opponent, half a lap apart, mostly no contact expected)?
   Should we even run H2H logic at all, or a much simpler "follow with a smooth speed cap, never steer" mode? Consider that the opponent is ~0.5 s/lap slower than us -> we WILL catch it.
4. Curb riding: rule risk + fix (training margin vs node virtual boundary vs line shift)?
5. A concrete plan for the next car session (25 min) and for the final config freeze.
Write the answer to the output file in English, max ~1300 words.

## P41 car-side summary
### P41. (04:15) 63 (730) / 60 (apex floor) / 61 (H2H v17a boxes): **lap-1 hairpin crashes in both solo runs, curb/cone riding every lap, 7 VESC cuts (6 in H2H TRAIL), slow restarts** — user: "안전성이 하나도 없음, 하나도 개선되지 않았음"
| run | # | model | pack | laps | VESC | crashes | restarts |
|---|---|---|---|---|---|---|---|
| 1217_0352 | 63 | **730** | 16.6 | 9.72 (best ever) / 9.97 / 10.07 / 10.38 / 9.99 / 10.29 / 10.02 / 10.09 / 10.12 | 0 | **2** (lap-1 hairpin entry, loop) | user re-released |
| 1217_0358 | 60 | 675 + apex floor | 16.4 | 9.82 / 10.02 / 10.42 / 10.40 / 10.47 / 10.44 / 11.24 / 11.20 / 10.97 | 1 | **4** (lap-1 hairpin, S1 after restart, loop) | 5.8 / 16.3 / 6.7 / **37.4 s** |
| 1217_0403 | 61 | 675 + H2H v17a | 16.2 | box laps 11.83 / 23.52 / 24.14 / 10.65 / 20.5 | **6** | 2 (stuck at the box, loop-entry wall) | 8.0 / 5.2 s |

**1. Curb / cone riding (user: "연석 ㅈㄴ 밟고 꼬깔콘 밟으면서 감 — 그게 목적이라 그렇게 가는 거냐?")**
- The race line itself keeps ≥ 0.35 m (car centre → boundary) in every sector.
- The car does not: **last corner s 41.6–47.6: 0.31–0.36 m inside the line, clearance 0.05 m in 11–12 of 12 passes (every lap, every model incl. 53 0236: 5/6 passes < 0.15)**; straight s 17–29 ~0.15 m every lap (d −0.10). With a ~0.14 m half-width this is the wheels on the curb/cones every lap.
- 730 also: hairpin entry 4/13 passes < 0.20 m (2 contacts), loop 3/12 < 0.15 m.
- = **the policy learned to cut the inside because the training objective is lap time and the sim only punishes an actual collision** (or the cones/curb are not in the sim boundary). → Ask: body-clearance margin in training / reward (≥ 0.15–0.20 m from the real boundary incl. cones), check the cone positions vs the map (Final1215L), and report how much lap time the cut is worth.

**2. Lap-1 crashes (user: "처음 랩에서 박을 때도 많았음")** — both solo runs crashed in the first hairpin, 3.7–4.5 s after `r`:
- 63 (730): s 6.6 at 4.5 m/s (flying median s 6 4.2, s 7 2.7), **cut to the inside d +0.5 → +0.7** → inner boundary at s 7.8. One loc_valid 0 at s 6.6.
- 60: s 8.3 at **3.37 m/s (line 2.47, flying 2.0)** with full left lock → understeer → **outer wall d −0.74** at s 9.3–9.7. Released while "standing with the localization lost".
- On lap 1 the car arrives at the hairpin **faster / later on the brakes than on flying laps.** Hypotheses to check: RMA history (240 steps) still holds the standstill + launch on lap 1 → wrong z; pose not settled at release; launch profile. (53 0130/0236 lap 1 did not crash.)

**3. Restarts still slow / restart next to the wall hits again** (60): 5.8 / 16.3 / 6.7 / **37.4 s ("last resort tier", 32 searches)**; RESTART 1 at s 9.9 with wall 0.30 and full right lock → wall again at s 12.4 and then **cmd 5.25 into the wall** (no push-wall stop). 61: "standing with the localization lost" 6×, RESTART "moved 0".

**4. H2H v17a did not fix VESC cuts (6 / 6 in TRAIL)** — v_cap → **0** at gap 0.6–1.4 m **even with the person walking 1.4–2.1 m/s**; v_cap flickers 0 ↔ 1.1–1.7 as the object flips "new" ↔ "dynamic"; the car is at 2–3.5 m/s → hard brake → fault-4. Per USER RULE: the trailing cap must not step to 0 for a moving target; match its speed smoothly.

**5. H2H steering toward the wall (user: "장애물 보고 피하려고 조향 꺾다가 벽에 박을 뻔")**:
- static box on the straight (t 60.9): went around at **d +0.62 with gap 0.31 m at 1.8 m/s** (no straight stop), stopped next to it, stuck (HOLD 1, RESTART 8.0 s "moved 0");
- loop entry trailing a person (gap 1.0, t 82.8): moved **d +0.05 → +0.54 into the left wall at s 32.3** (HOLD 2).

**6. Loop inside wall** (63 and 60): s 36–38, d +0.35..+0.45 at 3.3–5.5 m/s → inside wall.

**7. 60 (apex floor) is not faster:** laps 9.82–11.24, worse each lap; hairpin exit 1.16 vs 53 1.06. **730 is the fastest when it stays on the track (9.72)** but has the least clearance.

### P40. (02:50) 53 again = **5 laps 50.21 s (new best)**; 58 (grip guard v2) = **5 crashes all at the hairpin exit → S1 (map x 13–15)**, 1 VESC cut, restarts still 6–8 s
| run | # | pack | laps | 5 laps | faults | crashes / holds |
|---|---|---|---|---|---|---|
| 1217_0236 | **53** | 16.6 | **10.56 / 9.76 / 9.89 / 9.89 / 10.11** | **50.21** | 0 | 0 |
| 1217_0240 | 58 | 16.5 | 11.02 / 11.02 / 10.02 / 10.03 / 10.27 / 10.04 / 10.11 / 10.14 | 52.38 (first 5) | **1** | **5 crashes, 7 holds** |
- 53: `r` after `[ready] OK` → lap 1 10.56 (was 10.84). 0.21 s to 50.0.

**USER (02:50): "벽에 계속 박고, 박고 헤딩 돌려도 잘 안 가고, 헤어핀은 아직도 거의 멈췄다 가고, x = 15 구간에서 속도·랩타임 손해 심하고 거기서 충돌 많음, VESC 한 번 꺼짐."** Findings (58, 1217_0240):
1. **All 5 crashes are the same pattern at the hairpin exit → S1 (s 9.6–12.4, map x 13–15):** apex at **1.5 m/s with full LEFT lock** (s 8.6–9.3, cmd 1.4–1.8) → steer flips to **full RIGHT lock at s 9.6–10 while cmd jumps to 3.5–4.2** → the car slides out d −0.1 → −0.3 → −0.48 → right (outer) wall at s 10.2–12.4. In 53 the same transition did not slide (car 3.08 m/s at s 10, no crash) — it is on the edge every lap.
2. **Hairpin "almost stops":** car speed s 8–9 = **1.7–2.0 m/s vs race line 2.47–2.77** (cmd 1.64 at s 8), both 53 and 58. Then a hard re-acceleration at full opposite lock = the slide in (1). → Ask: carry more apex speed (≥ 2.3) and **ramp the throttle with the steering flip** (no 1.6 → 4.0 step at full lock).
3. **x ≈ 15 loss:** 58 s 11–12 car 1.7–1.8 (line 2.6–2.9), s 14 2.0 (line 2.47); hairpin exit sector 1.16 vs 53 1.06, S2 1.36 vs 1.20.
