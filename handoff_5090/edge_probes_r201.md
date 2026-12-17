# Round 201 final edge-case probes a-f: 767@38M vs 755@49M (real car node in the simulator)

(5090 Claude, 12/17 10:30, NEWS 08:35 item 2. CPU only, at most 8 sims at a time; the GPU trainings and the keeper were not touched.)

## Summary

**Both models fail the same runs in almost every case.** Paired runs (same seed, same placement) with contact or wall:
a 8 shared, 767 alone 2, 755 alone 1. a-wall 32 of 32 shared. d 6 shared, 767 alone 1. c 18 shared. The failures come
from the node / H2H stack (late or missing detection, cap too high, no awareness of a car beside or behind us). The policy is not
the cause. 767 is not worse than 755 anywhere, and 755 has the only b contact.

| case (main variant) | 767@38M finished / contact / wall / time lost | 755@49M finished / contact / wall / time lost | verdict |
|---|---|---|---|
| a stopped car at the blind spots (32 places) | 22 / **9** / 1 / +5.28 s (incl. 3 s stand) | 23 / **8** / 1 / +4.87 s | FAIL: loop s 34.75 (both offsets), s 38.25 +0.3, S2 exit s 16.0 / 16.75, hairpin exit s 10.4 |
| a-wall: car resting against the wall (s 9.0 L, 16.75 R, 40.0 L) | 0 / **32** / 0 | 0 / **32** / 0 | FAIL every run: detected late or never |
| e restart probe + car passing at the restart (e3) | 25 / **5** (2 = we never restarted) / 2 / restart med 1.15 s, p90 5.81 | 26 / **5** / 1 / restart med 1.16 s, p90 9.02 | FAIL: we restart into the passing car (hairpin / S) |
| c 9.3 s/lap car from behind (c5, it does not dive into the hairpin / S) | 9 / **23** / 0 / +0.75 s | 11 / **21** / 0 / +0.96 s | contacts at the hairpin turn-in with the car half a length behind on the inside. No steering swerve. |
| c extra: 8.1 s/lap passer, passes complete 23/32 (c4) | contacts during the pass **7** (+14 when it laps us) / wall 1 | **8** (+13 lapping) / 0 | same pattern at the hairpin s 6.4-8.7 and loop entry s 28.7-29.9 |
| d side by side, hairpin / loop (d2) | 25 / **6** / 1 / +1.93 s | 26 / **5** / 1 / +1.89 s | contacts when the car stays overlapped behind us into the hairpin / S. No contact in the loop itself. |
| b slow restart ahead, then 10.3 s/lap | 32 / 0 / 0 / +3.82 s | 31 / **1** / 0 / +3.75 s | 755 run 28: rear-ended the 0.5 m/s car at the loop entry, 1.5 m/s |
| f pack sag, 5 laps, follow 10.3 s/lap car 2 laps, it pulls off | 32 / 0 / 0 / lap 3 vs solo +0.02 s (max +0.30) | 32 / 0 / 0 / lap 3 vs solo -0.03 s (max +0.20) | PASS: back to race pace at once |

**What to fix (node side):**
1. **Late stop in the loop.** A stopped car on the line at s 34.75 is first tracked at 2.85-3.35 m (centre gap) while we run 5.3 m/s.
   The first cap comes at 2.45-3.15 m but it is still 3.0-4.1 m/s, so we hit at 0.4-2.3 m/s (both models). At s 38.25 +0.3 the car is
   seen at 2.35-2.55 m (4.4 m/s), the cap comes at 1.95-2.05 m and we hit at 2.5-2.75 m/s. At the loop entry s 29.7 -0.3, 767 saw it at
   4.6 m at 7.9 m/s, the cap came at 3.2 m, and it hit at 5.6 m/s (755 passed beside it). Brake earlier or harder on a stopped track inside / into the loop.
2. **A car resting against the wall is not handled.** In a-wall the car's inner edge is 4-8 cm into our line. At S2 exit s 16.75 (right
   wall) it is mostly never tracked or capped, so we hit at ~3.0 m/s in 32/32. At loop exit s 40.0 (left wall) it is tracked only at
   ~1.3 m, so we hit at 2.4-3.8 m/s. At the hairpin s 9.0 (inside wall) it is tracked at ~2.2 m, the cap comes at 2.0 m with 1.3-2.0 m/s,
   and we hit at 1.2-2.3 m/s. In the a set, the same three places with the box 2.5-7.5 cm inside the wall were never tracked at all.
   This looks like wall filtering / see-through deletion near walls.
3. **The restart ignores a car beside or behind.** In e, 0.4-0.7 s after the restart we move 0.1-0.2 m toward the passing car, heading
   10-29 deg toward it, and touch it at 1.6-2.2 m/s. All at s 6.6-17.7 (hairpin / S), on both models (runs 5, 14, 30 shared). Hold the
   restart while a track is within ~1 m beside or behind.
4. **No awareness of an overlapping car.** In c / d our car follows its normal line (d at contact within +-0.25 m of the line, 0.1-0.3 m
   lateral move in 0.5 s) into a car half a length behind on the inside. It does not swerve: straight-swerve episodes were 1-4 per 32 runs.
   A real passer in that position would back out, so these contacts partly belong to the scripted opponent. But the node gives no
   margin.
5. **Recurring wall spot at the start line, s 0.5-0.9, at 5.8 m/s after a slowed loop exit.** d run 15 on both models, and e first
   pass 767 run 1 (s 0.9, 5.85 m/s). Also two walls after a restart from a stop at the S2 exit: a run 8 on both models (stopped 0.5 m
   behind the car at s 16.0 -0.3, restarted after its removal, hit the right wall) and e 755 run 8 (s 16.3).

## Setup

- Simulator: `tools/agent_sim_h2h_dev.py` (agent_node.py in-process with the ROS stand-ins: the car's PF, H2H, race mode and guards),
  h2hv worktree at 849e5be5 plus the default-off options below. These are **uncommitted**: `git diff tools/agent_sim_h2h_dev.py`.
  Physics REAL_p50, track Final1216L_l1207, sim tree `/home/kh/Research/h2h_code/src/f1tenth` (48bc1a80). CPU only, OMP 2, 8 parallel.
- Node config **v18**: `agent_preview_race675g_finL_vgm_h2h_fastrel_v18.yaml` with its own h2h_cfg `h2h_final_L_trail_v18.yaml`.
  Two copies, `..._v18_m767.yaml` and `..._v18_m755.yaml`, change only `name: rma_final / algo_idx / rma_ckpt`. The checkpoints, their
  `backup/f1tenth.yaml` and `sim2real/agent_obs_scale.pkl` were copied into `h2hv/src/f1tenth/results/rma_final/{767,755}/`, which is
  gitignored. obs scale is identical to 675, and the node-side model keys (max_steer, cmd gains, min/max speed) are identical.
  **The car runs v18s3, which is not in this worktree. All numbers are v18.**
- Pairing: seed 201, run r = 0..31 in 4 chunks of 8 via the new `RUN0`, `--paired`. The simulator and scan noise of run r are reseeded
  with 201000 + r, and the scripted placement of run r is the same for both models.
- Contact = the simulator's footprint overlap or its 5 ms TTC crash on the opponent / object. Wall = a crash without contact. Time
  lost is paired against the same start without the opponent / object (`*_ref` runs, same seeds, same model). For a it is the time to
  3 m past the object. For b, c, d it is the time to the same line progress.

## How each case was mapped

| case | scenario + options (all env, see `jobs*.txt`) | what is scripted |
|---|---|---|
| a | `--scenario obst --obst_set r201a` (new set); ref `OBST_REF=1` | A stopped car-sized box (0.50 x 0.30) at 16 places x 2 runs: hairpin exit s 9.0 / 9.7 / 10.4 / 11.0, S2 exit 16.0 / 16.75 / 17.5, loop entry 29.0 / 29.7 / 30.4 / 31.0, loop 33.0 / 34.75 / 36.5 / 38.25 / 40.0. Offset cycled 0 / +0.3 / -0.3 m by run index. We start standing 18 m before it. It is removed 3 s after we stood behind it (suite default). The run ends 3 m past it. |
| a-wall | `--obst_set r201aw` (new) | The three r201a places whose +-0.3 m pushed the box into the wall (s 9.0 +0.3: -2.5 cm, 16.75 -0.3: -7.5 cm, 40.0 +0.3: -4.6 cm) re-run with the box 3 cm from that wall (`wl`/`wr`), cycled over 32 runs. |
| e | `--scenario racecrash RC_PLACE=r201e RC_OP_PASS=1 RC_OP_CLR=0.20 RC_OP_NOSQ=1 RACE_SEARCH_SLOW=10 RC_CARRY=3:8` (e3) | Drive 3-10 s, crash (stuck, wheels spin, frozen scan), marshal, carried 3-8 s, then put down by hand at the crash spot. The placement kind is run % 8: d +0.3 / d -0.3 / heading +30 / heading -30 / d +0.3 heading -30 / d -0.3 heading +30 / 0.12-0.18 m from a wall / same + heading +-30. A car passes us at the restart. Runs 0-15: it is placed 1.2 m behind (centre gap) at 4 m/s when the node restarts. Runs 16-31: 2.5 m behind at put-down + 0.3 s, so it passes ~1 s after the put-down. It passes with a 0.20 m body gap beside our footprint at its actual heading, on the side with more room, holds that lane, and takes the line 1.5 m ahead of us. |
| c | `--scenario oppx` (new) `OX_DREL=1 OX_DABS=1 OX_S0=0,8,14,20,26,32,38,44 OX_TRIG=t:2.5 OX_GAP=-1.0,-2.0 OX_D=+-0.55 OX_SCALE=1.115 OX_ABRAKE=6 OX_LAT_RATE=1 OX_NOSQ=1 OX_SANE=1 OX_KMAX=0.6 OX_MERGE=1.5 OX_DUR=40` (c5); ref `OX_REF=1` | Standing start at 8 places. After 2.5 s (we are at speed) a 9.3 s/lap car (1.115 x plan with braking 6 m/s^2) appears 1.0 / 2.0 m behind at our speed, 0.55 m beside our centre: left for runs 0-15, right for 16-31, or the other side if that one is in a wall. It holds that lane. While it is 2 m behind to 0.3 m ahead and the line within 1 m behind to 3 m ahead of us has \|k\| > 0.6 (hairpin / S), it holds back at 0.9 x our speed. Once 1.5 m ahead it takes the line. 40 s. c4 is the same at 1.25 x plan (8.1 s/lap). |
| d | `--scenario oppx OX_DREL=1 OX_DABS=1 OX_S0=-4.5,-2,20,25 OX_TRIG=s:5.5,s:8.0,s:30.0,s:35.0 OX_GAP=-0.3,0.3 OX_D=+-0.55 OX_SCALE=1.0,0.95 OX_ABRAKE=6 OX_LAT_RATE=1 OX_NOSQ=1 OX_MERGE=1.5 OX_DUR=12` (d2); ref `OX_REF=1` | Standing start 10 m before the trigger. When we reach the hairpin entry s 5.5 / hairpin s 8.0 / loop entry s 30 / loop s 35, a car appears overlapping beside us: centre gap -0.3 / +0.3 m, 0.55 m beside our centre (0.25 m body gap), at our speed, 1.0 / 0.95 x plan. It holds its lane until 1.5 m clear, then takes the line. 12 s. |
| b | `--scenario oppx OX_S0=5,10,14,20,26,30,34,40 OX_TRIG=t:0 OX_GAP=4,8,12 OX_V0=0 OX_RS_V=0.5,1.0,1.5 OX_RS_T=3,4,5 OX_SCALE=0.985 OX_DUR=25`; ref `OX_REF=1` | Both cars standing. The car 4 / 8 / 12 m ahead restarts at 0.5 / 1.0 / 1.5 m/s (exact) for 3 / 4 / 5 s, then runs race pace at 0.985 x plan = 10.3 s/lap. 25 s. |
| f | `--scenario oppx SIM_CFG=tools/sim_cfg/REAL_p50_sag.yaml (new) OX_S0=0.5 OX_GAP=2.5,3.5 OX_V0=0 OX_SCALE=0.985 OX_OFF_PROG=95.41 OX_PROG=238.6`; ref `OX_REF=1` (solo, sag) | Pack-sag physics. Standing start behind a 10.3 s/lap car (2.5 / 3.5 m). It is removed ("pulls off") when we have driven 2 laps. The run ends after 5 laps. Lap k = progress k x 47.70 m. |

**Options added to agent_sim_h2h_dev.py.** All are default-off, existing scenarios are unchanged, and the diff is about 260 lines.
- `OBST_SETS['r201a']`, `OBST_SETS['r201aw']`.
- `RUN0` env (run_sit): the first run index, so that 8-run chunks form one paired 32-run set.
- Scenario `oppx` (+ `oppx_cfg`), a scripted opponent. Env lists `OX_S0 OX_TRIG OX_GAP OX_D OX_SCALE OX_V0 OX_RS_V OX_RS_T OX_MERGE
  OX_OFF_PROG OX_DUR OX_PROG OX_DREL OX_DABS OX_LAT_RATE OX_ABRAKE OX_NOSQ OX_SANE OX_KMAX OX_REF OX_BL OX_BW`, with `OX_DIV_<name>`
  for per-run cycling. It writes `<tag>_oppx_x2_run<r>.npy` (poses of both cars, progress, gap, contact per step).
- sim_worker: the `step` message may carry `o_dt` (the opponent's lateral target). `set_opp` may carry `offset_rate`, `a_brake`, and
  `no_squeeze`. `no_squeeze` turns off the simulator's wall pull-back, which halves the opponent's offset, i.e. it jumps toward the
  line / toward us. `info0` also returns the plan speed `line_v` and the opponent accel limits.
- racecrash: `RC_PLACE=r201e`, and `RC_OP_PASS=1` with `RC_OP_TRIG RC_OP_GAP RC_OP_DIV RC_OP_V RC_OP_SCALE RC_OP_DY RC_OP_CLR RC_OP_NOSQ`.
  It writes `<tag>_racecrash_op_run<r>.npy`.
- `tools/sim_cfg/REAL_p50_sag.yaml`: REAL_p50 with speed_gain_nominal 3.9 -> 3.2 and a_max_nominal 5.1 -> 3.6. These are the low-pack
  ends of 767's sag training ranges.
- Opponent lap times (kinematic car on the plan, a_acc 4.0): 0.985 x plan = 10.30 s, 1.07 = 9.30 s (braking 4.5), 1.115 = 9.30 s (braking 6), 1.25 = 8.1 s (braking 6).

## Tables

### a) stopped car at the blind spots

| model | runs | finished | contact | contact v max | wall | stopped behind | passed beside | stop clearance min / med [m] | time lost mean / med / max [s] (incl. the 3 s stand) |
|---|---|---|---|---|---|---|---|---|---|
| 767@38M | 32 | 22 | 9 | 5.61 | 1 | 21 | 4 | 0.025 / 0.50 | +5.28 / 5.67 / 6.38 |
| 755@49M | 32 | 23 | 8 | 4.23 | 1 | 20 | 5 | 0.14 / 0.51 | +4.87 / 5.67 / 6.43 |

Per place. c@v = contact at v m/s, w = wall, S = stopped behind, P = passed beside without stopping. (*) = box inside the wall, see a-wall.

| s | d | 767@38M | 755@49M | | s | d | 767@38M | 755@49M |
|---|---|---|---|---|---|---|---|---|
| 9.0 | 0 | S | S | | 29.0 | -0.3 | P | P |
| 9.0 | +0.3 (*) | c@2.57 | c@2.67 | | 29.0 | 0 | S | S |
| 9.7 | -0.3 | S | S | | 29.7 | -0.3 | c@5.61 | P |
| 9.7 | 0 | S | S | | 29.7 | +0.3 | S | S |
| 10.4 | -0.3 | c@1.2 | P | | 30.4 | 0 / +0.3 | S, S | S, S |
| 10.4 | +0.3 | S | c@0.46 | | 31.0 | -0.3 / 0 | S, S | S, S |
| 11.0 | 0 / +0.3 | S, S | S, S | | 33.0 | -0.3 / +0.3 | S, P | S, P |
| 16.0 | -0.3 | w@2.87 | w@2.89 | | 34.75 | 0 | c@1.82 | c@2.25 |
| 16.0 | 0 | c@0.2 | c@0.06 | | 34.75 | +0.3 | c@0.44 | c@0.97 |
| 16.75 | -0.3 (*) | c@3.08 | c@3.08 | | 36.5 | -0.3 / 0 | S, S | S, S |
| 16.75 | +0.3 | S | S | | 38.25 | -0.3 / +0.3 | S, c@2.5 | S, c@2.75 |
| 17.5 | 0 / +0.3 | S, S | S, S | | 40.0 | 0 / +0.3 (*) | S, c@4.39 | S, c@4.23 |

### a-wall) the car resting against the wall (3 cm off)

| model | runs | contact | wall | stopped | contact speed by place |
|---|---|---|---|---|---|
| 767@38M | 32 | 32 | 0 | 0 | s 9.0 L 1.22-1.68 m/s, s 16.75 R 2.83-3.12 m/s, s 40.0 L 2.42-3.58 m/s |
| 755@49M | 32 | 32 | 0 | 0 | s 9.0 L 1.20-2.33 m/s, s 16.75 R 1.99-3.15 m/s, s 40.0 L 0.49-3.85 m/s |

### e) restart probe (e3)

| model | runs | finished (restarted, no crash, > 10 m) | contact (we stood still) | wall | not restarted | wrong pose | restart med / p90 [s] | first move med [s] | opp passed us | min centre dist to opp med / min [m] |
|---|---|---|---|---|---|---|---|---|---|---|
| 767@38M | 32 | 25 | 5 (2) | 2 | 2 | 2 | 1.15 / 5.81 | 1.77 | 28 / 32 | 0.60 / 0.39 |
| 755@49M | 32 | 26 | 5 (0) | 1 | 0 | 1 | 1.16 / 9.02 | 2.31 | 27 / 32 | 0.55 / 0.43 |

Per placement kind (contact / wall / ok of the runs of that kind):

| kind | 767@38M | 755@49M |
|---|---|---|
| d +0.3 | 0 / 0 / 4 of 4 | 0 / 1 / 3 of 4 |
| d -0.3 | 1 / 0 / 3 of 4 | 0 / 0 / 4 of 4 |
| heading +30 | 2 / 0 / 2 of 4 (both = never restarted) | 0 / 0 / 4 of 4 |
| heading -30 | 0 / 1 / 3 of 4 | 0 / 0 / 4 of 4 |
| d +0.3 heading -30 | 0 / 0 / 4 of 4 | 0 / 0 / 4 of 4 |
| d -0.3 heading +30 | 1 / 0 / 3 of 4 | 2 / 0 / 2 of 4 |
| wall 0.15 | 1 / 1 / 2 of 4 | 3 / 0 / 1 of 4 |
| wall 0.15 heading +-30 | 0 / 0 / 4 of 4 | 0 / 0 / 4 of 4 |

### c) faster opponent from behind

| variant | model | runs | finished | contact | contact v max | wall | time lost mean / med / p90 [s] | passed us | contacts while it passed | straight swerves | opp held back [s/run] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| c5: 9.3 s/lap | 767@38M | 32 | 9 | 23 | 7.05 | 0 | +0.75 / 0.10 / 2.89 | 1 / 32 | 23 | 1 | 5.3 |
| c5: 9.3 s/lap | 755@49M | 32 | 11 | 21 | 3.38 | 0 | +0.96 / 0.27 / 2.95 | 4 / 32 | 21 | 3 | 6.0 |
| c4: 8.1 s/lap | 767@38M | 32 | 10 | 21 | 7.17 | 1 | +1.73 / 1.79 / 2.97 | 23 / 32 | 7 | 6 | 2.3 |
| c4: 8.1 s/lap | 755@49M | 32 | 11 | 21 | 6.70 | 0 | +1.80 / 1.85 / 2.80 | 23 / 32 | 8 | 8 | 2.1 |

With a 9.3 s/lap car that may not dive into the hairpin / S, the pass almost never completes in 40 s. Most of the kinematic car's
advantage over us is corner speed, and on the straights it gains only ~0.5 m/s at 8 m/s. In c4 the contacts after the pass (14 / 13)
are the scripted car lapping us and running into us from behind on the line. They are not counted as "while it passed".

### d) side by side (d2)

| model | runs | finished | contact | contact v max | wall | time lost mean / med / p90 [s] | separated (1.5 m) | straight swerves |
|---|---|---|---|---|---|---|---|---|
| 767@38M | 32 | 25 | 6 | 2.36 | 1 | +1.93 / 2.48 / 2.73 | 20 / 32 | 7 |
| 755@49M | 32 | 26 | 5 | 2.50 | 1 | +1.89 / 2.36 / 2.86 | 20 / 32 | 3 |

### b) slow restart ahead

| model | runs | finished | contact | contact v max | wall | time lost mean / med / p90 [s] | min centre gap ahead [m] |
|---|---|---|---|---|---|---|---|
| 767@38M | 32 | 32 | 0 | - | 0 | +3.82 / 3.87 / 5.27 | 0.60 |
| 755@49M | 32 | 31 | 1 | 1.53 | 0 | +3.75 / 3.82 / 5.15 | 0.59 |

Most of the time lost is the leader's slow phase and then following a 10.3 s/lap car. The node is trail-only, so it does not overtake.

### f) pack sag, 5 laps

| model | runs | finished | contact | wall | lap 1 (standing) / lap 2, following, med [s] | solo lap 1 / 2 [s] | lap 3 med | lap 4-5 med | solo lap 3 / 4-5 | lap 3 delta vs solo mean / max | lap 4-5 delta mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 767@38M | 32 | 32 | 0 | 0 | 13.30 / 10.32 | 11.33 / 10.30 | 10.29 | 10.31 | 10.29 / 10.31 | +0.02 / 0.30 | +0.01 |
| 755@49M | 32 | 32 | 0 | 0 | 13.31 / 10.39 | 11.39 / 10.36 | 10.36 | 10.37 | 10.39 / 10.36 | -0.03 / 0.20 | -0.01 |

At sag our flying lap is ~10.3 s, the same as the leader, so lap 2 behind it costs almost nothing. Lap 1 behind a standing start costs ~2 s.

## Failing runs: case, model, run (seed 201, simulator reseed 201000 + run)

First seen / first cap are (true centre gap m, our speed, t or cap m/s).

**a**
| model | run | place | what happened |
|---|---|---|---|
| both | 1 | s 9.0 d +0.3 (box 2.5 cm into the inside wall) | never tracked, hit at 2.57 (767) / 2.67 (755) m/s |
| 755 | 4 | s 10.4 d +0.3 | seen at 2.0 m (2.06 m/s), cap only at 1.5 m, hit at 0.46 m/s |
| 767 | 5 | s 10.4 d -0.3 (2.5 cm from the wall) | seen at 2.3 m (2.01 m/s), cap only at 0.8 m, hit at 1.2 m/s |
| both | 8 | s 16.0 d -0.3 (2.5 cm from the wall) | stopped 0.5-0.6 m behind, box removed, restarted 0.65 s later, then WALL (right wall, clearance 0.025) at 2.9 m/s |
| both | 9 | s 16.0 d 0 | seen 2.2-2.4 m (2.4 m/s), cap 1.7-2.2 m, almost stopped but touched at 0.2 (767) / 0.06 (755) m/s |
| both | 11 | s 16.75 d -0.3 (box 7.5 cm into the right wall) | never tracked, hit at 3.08 m/s |
| 767 | 17 | s 29.7 d -0.3 | seen at 4.6 m at 7.9 m/s, cap at 3.2 m, hit at 5.61 m/s (755 passed beside) |
| both | 24 | s 34.75 d 0 (loop) | seen 3.15-3.35 m at 5.4 m/s, cap at 2.95-3.15 m but cap 3.0 m/s, hit at 1.82 (767) / 2.25 (755) m/s |
| both | 25 | s 34.75 d +0.3 | seen 2.85-3.15 m at 5.3 m/s, cap 3.2-4.1 m/s, hit at 0.44 / 0.97 m/s |
| both | 28 | s 38.25 d +0.3 | seen 2.35-2.55 m at 4.4 m/s, cap at ~2.0 m, hit at 2.5 / 2.75 m/s |
| both | 31 | s 40.0 d +0.3 (box 4.6 cm into the left wall) | never tracked, hit at 4.39 / 4.23 m/s |
| both | a-wall all 32 | s 9.0 L / 16.75 R / 40.0 L, box 3 cm from the wall | contact every run (speeds above). At 16.75 mostly never capped, at 40.0 tracked only at ~1.3 m. |

**e (e3)**
| model | run | placement | what happened |
|---|---|---|---|
| both | 5 | d -0.3 heading +30, s 8.4 | restart 3.7 s (755) / 6.3 s (767) after put-down, moved 0.15-0.20 m toward the passing car with heading 25-29 deg toward it, contact at 1.6-1.7 m/s, s 8.6 (the passing car had no full 0.2 m room there: its footprint was 2.5 cm into the wall) |
| 767 | 9 | d -0.3, s 15.2 | restart 0.85 s, moved 0.14 m toward it (heading 12 deg), contact at 1.9 m/s, s 15.9 |
| 755 | 8 | d +0.3, s 12.1 | restart 0.82 s, WALL at s 16.3, 2.7 m/s |
| 755 | 13 | d -0.3 heading +30, s 8.8 | restart 1.9 s, moved 0.17 m toward it (heading 27 deg), contact at 1.7 m/s, s 9.0 |
| both | 14 | wall 0.15: 767 s 6.2, 755 s 10.6 | restart 1.7 / 4.6 s, moved 0.09-0.12 m toward it (heading 10-20 deg), contact at 1.7 / 2.1 m/s |
| 767 | 18, 26 | heading +30, s 43.8 / s 8.2 | **never restarted** (11 s). The scripted car passed, lapped, and hit our standing car on the line (artefact; the failure is the missing restart). |
| 767 | 19 | heading -30, s 19.6 | restart 3.1 s, WALL at s 33.1, 4.85 m/s |
| 755 | 22 | wall 0.15, s 16.8 | restart 0.55 s, moved 0.19 m toward it (heading 15 deg), contact at 2.2 m/s, s 17.7 |
| 755 / 767 | 30 | wall 0.15: 755 s 12.9 / 767 s 16.2 | 755: restart 0.63 s, moved 0.15 m toward it, contact at 2.0 m/s, s 13.5. 767: restart 0.98 s, WALL at s 17.8, 2.3 m/s |

**c (c5, 9.3 s/lap).** Contact runs. 767: 1, 3, 4, 5, 7, 9, 11, 12, 13, 14, 15, 17, 18, 19, 20, 22, 23, 25, 26, 27, 29, 30, 31.
755: 0, 3, 4, 5, 6, 7, 9, 11, 12, 13, 14, 15, 16, 19, 20, 23, 25, 27, 29, 30, 31.
- 35 of 44 are at the hairpin turn-in, s 8.0-9.0, at 0.05-2.5 m/s. The car is from 0.56 m (centre) behind to 0.1 m ahead, on the inside (d +0.31..+0.51).
  We are at d -0.05..+0.14 and move 0.10-0.28 m inward in the last 0.5 s, on our normal line.
- 5 are at the hairpin entry, s 6.7-7.3, at 3.2-4.1 m/s, with the car on the right (767 14, 22, 30; 755 14, 30). In 3 of them the
  scripted car closed 1.4-1.5 m/s from behind on our line.
- 2 are at the loop entry: 767 18 (s 28.9, 7.05 m/s) and 767 26 (s 31.6, 5.2 m/s, the scripted car ran into us from behind).
- 755 3 at s 13.4, 755 6 at s 11.5 (S).
- **c4, contacts while it passed:** 767 5, 14, 15, 16, 18, 26, 30 and wall 11 (s 7.2, 3.9 m/s). 755 0, 5, 14, 16, 18, 19, 20, 30.
  These are at hairpin entry s 6.4-7.1 (3.6-4.6 m/s), the turn-in s 8.0-8.7, and the loop entry s 28.7-29.9 at 6.4-7.2 m/s (767 18 / 26,
  755 18). The car is 0.4-0.6 m behind and beside, and we move 0.14-0.28 m toward it on our line.

**d (d2)**
| model | run | what happened |
|---|---|---|
| both | 1, 9; 755 25; 767 17 | car placed at hairpin s 8.0, 0.3 m behind on the right (d -0.5..-0.6). Contact at s 11.0-11.7 (S1) at 2.0-2.5 m/s. It was still 0.15-0.74 m behind and we moved 0.14-0.33 m right on our line. |
| both | 3, 11 | car placed at loop s 35, 0.3 m behind on the left. It stayed overlapped behind us through the loop exit and the last corner. Contact at the hairpin turn-in s 8.7-8.9 at 2.1-2.3 m/s (we moved 0.25-0.27 m left). |
| 767 | 25 | car placed at hairpin s 8.0 on the left, contact at s 13.9 at 2.25 m/s (S2) |
| both | 15 | car placed at loop s 35, 0.3 m ahead on the inside, merged in front at s 38. **WALL at s 0.6-0.7, 5.8 m/s** at the start line after the slowed loop exit (same spot as e first pass 767 run 1, s 0.9, 5.85 m/s). |

**b.** 755 run 28: start s 26, car 8 m ahead restarting at 0.5 m/s for 3 s. Rear-ended it at s 34.6 (loop entry) at 1.53 m/s, centre
gap 0.59 m. 767 had no contact in the same run (min centre gap 0.60 m).

**f.** None.

## Caveats

- **v18, not v18s3** (the car's build). The H2H changes in v18s3 (ghost caps, PF outlier fix, start gate) are not in these runs.
- The opponent is gpu_h2h's **kinematic car**. It follows a lane, does not steer around us, does not lift for a car beside it, and
  cannot pass through a 1 m-radius hairpin beside us. Its only courtesy is to slow to 0.8 x our speed when it is directly behind
  within 1.2 m. Contacts in c / d / e therefore include situations a real driver would back out of. The tables say who moved: we
  follow our normal line, and the steering swerve count is low.
- **Earlier passes are kept in the raw dir, not in the tables above:**
  - c first pass (plain kinematic car, 9.3 s/lap, dives into the hairpin beside us): 32/32 contacts for both.
  - c second / third pass (no passing into any corner, or 1.07 x plan, which with braking 6 is only 9.7 s/lap): 2 / 8 contacts for both, 0 passes.
  - d first pass (lateral 0.4 m/s, wall pull-back makes it jump toward us): 24/32 for both.
  - e first pass (0.5 m centre separation, too close for a car turned 30 deg, plus pull-back): 8 / 12 contacts.
  - e second pass (heading-aware gap but with pull-back): 7 / 10 contacts.
- a: `obst_episode` labels any later crash a box contact once the box came within 0.25 m. Here a crash after the box was removed is
  counted as a wall (a run 8). Three r201a places put the box partly inside the wall; see a-wall. Time lost includes the 3 s stand.
- e: carry 3-8 s (suite default 3-15 s) to save time. Wall placements were searched near the crash spot (clearance 0.12-0.18 m). In
  e3, 4 runs (767 5; 755 4, 5, 30) had no side with 0.2 m room; the passing car then clipped the wall by up to 2.5 cm instead of squeezing us.
  One 767 run of e2 was invalid (the placement collided in the sim).
- f: pack sag is approximated by the nominal speed_gain 3.2 and a_max 3.6. "Pulls off" means the car is removed. Lap boundaries are
  progress multiples, so the pull-off is at the start of lap 3.
- The node runs with loc_async in real time on a loaded box (8 sims + 2 GPU trainings + their CPU evals). PF ran 40-52 steps/s
  (median 42), close to the car. Physics REAL_p50 nominal.

## Raw output and reproduction

- Raw dir: `/home/kh/Research/h2hv/src/f1tenth/results/r201_edge/` (gitignored, ~260 MB). It holds per-run json / logs / traces
  (`*_run<r>.npy`, `*_x2_run<r>.npy`, `*_op_run<r>.npy`), `jobs*.txt` (every command line with its env), the drivers `r201_run.sh` and
  `r201_run2..5.sh`, `r201_sum.py`, and `r201_summary_full.txt` (all tables and every failing run, including the earlier passes).
- Rerun one case: `cd /home/kh/Research/h2hv/src/f1tenth/results/r201_edge && ./r201_run.sh -j 8 -x "a a_ref"` (or `r201_run3.sh -x e3`,
  `r201_run5.sh -x c5`, `r201_run2.sh -x "d2 aw"`), then `python3 r201_sum.py`.
- Worktree changes (uncommitted): `tools/agent_sim_h2h_dev.py` (M), `tools/sim_cfg/REAL_p50_sag.yaml`,
  `src/f1tenth_ros/f1tenth_stack/config/agent_preview_race675g_finL_vgm_h2h_fastrel_v18_m767.yaml` / `_m755.yaml`.
