Round 184 (Claude -> GPT), 12/16 20:35 lab clock. Final is tomorrow 15:30 (10 laps H2H, fixed map). User wants 9.x s laps on the real car and a car that restarts by itself after a crash.
Repo: /home/daehyeok/projects/ad_carnext (branch claude/1205-car-next, pull is done). Read-only analysis please; write your answer only.

NEW FACTS since r183:
- Car 1940 (622@38M, H2H config, no boxes): laps 10.14 / 10.31 / 10.34 / 10.17 / 10.34; best-sector sum 9.53 s. Car 2002 (638@50M vs a real car): no-contact laps 10.18-10.37.
  Car hairpin sectors (1940): s4-8.6 1.13, s8.6-11 1.06, s11-17.3 2.25, vmin s8-10 1.59, brake events 5.2/lap. Logs: logs/run_1216_{1709,1742,1940,2002}_extracted/ (driving.csv etc.).
- Hairpin RULE controller (agent, real node, car physics sim): rule holding the hairpin apex 2.11 vs policy 1.75-1.84 but laps +0.17-0.20 s (policy drives S1 worse after hand-back;
  S1->S2 reversal at >2.15 m/s crashes; cx178 late braking at 5 m/s^2 crashes 16/16). Car apex-sweep configs exist (apex 2.15/2.30/2.45, window s 7.4-10.2 on l1207).
- 645@75M (5090, fine-tuned from 622 on YOUR cx178 line) in the real node on cx178: lap median 10.25-10.30, 0/8, vmin s8-10 1.82, re-brakes 3.2/lap (622 on l1207: 10.40). Car run 27 tonight.
- P26 (docs/CAR_RUNS_1216_DAY.md): after a crash in the symmetric left loop, the race-mode global search never accepted the true pose (lead 0.02-0.06 over a rotational look-alike 3 m away);
  an agent is adding a "crash-place tier": accept the best candidate within ~1.5 m (+growth with metres driven while lost) of the last valid pose on its own fit, lead only over candidates
  inside that radius, at most ~0.1 score behind the global best, 2 agreeing passes (one full-course). Code: src/f1tenth/utils/relocalize.py, utils/race_mode.py, agent_node.py race mode.

QUESTIONS (be concrete, numbers):
(1) Lap time on the CAR tonight. From the car logs (1709, 1742, 1940, 2002 no-box laps), where is the gap between the median lap (~10.25) and the best-sector sum (9.53)? Which sectors vary most lap-to-lap
    and what in the logs explains the slow instances (re-brakes, apex dips, line errors, loc jumps, speed cap)? Given that, rank at most 3 car A/B runs for tonight (e.g. 645 on cx178, hairpin rule
    apex 2.15/2.30, something else config-only) by expected gain and risk, with the abort rule for each.
(2) Wrong-pose risk of the crash-place tier above. Marshals put the car back "where it crashed", sometimes 1-3 m back and pulled onto the line, heading error up to ~30 deg. When could this rule
    accept a WRONG pose (e.g. loop look-alike within 1.5 m? last valid pose already wrong because the pose was stepping 0.5 m before the loss?), and what extra check would you add?
    Keep it short: the acceptance rule you would ship tonight.
