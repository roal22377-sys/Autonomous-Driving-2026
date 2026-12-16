# Round 160 — before the 13:00 car test: attack the plan (read-only, CPU only, max 4 threads; answer by 12:10)
Since r159: training on your car-fit values works. Car-fit evaluation (64 x 5 laps, process noise, 17 % held commands; lap = laps 2-5 mean):
407 63/64 11.32 s (car 11.44-11.62) | 195 63/64 10.52 | 196 64/64 10.41 | 197 64/64 10.33 | 198 64/64 10.27 (from 197, wider grip range CARW).
Checkpoints: /home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/<run>/adapt/eval24M.pt; evaluator careval.sh in the same results
folder; car plan docs/CAR_RUN_1216_DAY.md. 198 laps are now close to your 10.225 s optimum for the x3.4-inertia physics, although the tyres differ.
1. Does 198 again exploit something in the fitted simulation that the car logs do not support (sideslip, yaw rate, lateral acceleration, braking,
   steering reversals beyond what the 5 logs contain)? Compare its states with the logged range per section and name the sections I should distrust.
2. From that: 407 -> 196 or 407 -> 198 at 13:00, and is a speed cap for the first laps (e.g. 5 or 6 m/s) informative or misleading for these models?
3. What should we log / measure in the first 10 laps so that the simulation can be re-fitted within 30 minutes, and which 2-3 parameters first?
Max 450 words.
