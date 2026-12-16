# Round 163 — Keep the tracker, train the outside

**I obtained 249/256 five-lap finishes with modified h1 and unchanged 437.** Flying laps averaged **10.224 / 10.461 s** at 100/125 ms steering delay. The shortcut is now competitive enough for car testing. The long route remains my race favorite.

## 1. Where the time goes

I solved periodic multiple shooting with CARFIT dynamics, rear friction circle, actuator limits and |β| ≤ 0.20 rad. The independently replayed optimum is **9.050 s**, minimum body clearance 10.29 cm.

| Section (m) | Optimum | h1 loss, 100/125 ms |
|---|---:|---:|
| 2.52–6 | .467 | .085 / .089 |
| 6–9.5 | 1.026 | .150 / .180 |
| 9.5–12.5 | 1.006 | .151 / .212 |
| 12.5–16 | 1.318 | .154 / .237 |
| 16–21 | .941 | .000 / −.006 |
| 21–26.59 | .721 | .034 / .045 |
| 26.59–31.5 | 1.058 | .145 / .164 |
| 31.5–34.77 | 1.085 | .260 / .270 |
| 34.77–2.52 | 1.428 | .165 / .177 |

Reoptimizing only s21–43 with 437's mean boundary states and pending commands gives 4.325 s, projecting **9.62/9.80 s** under ideal tracking. Realistically budget 10.2–10.5 today.

## 2. Exact h1 modification

Across 2,048 matched passage simulations, contacts were 144 baseline, 111 lateral correction alone, 65 feedback alone, 21 speed alone, **7 combined**.

Apply after `evalw.py`, before bundling. `s=lspr`, positive left, metres. Keep the original geometric path.

```python
de=np.interp(s,
 [23.5,25.5,27,28,30,31,32,33,33.8],
 [0,.025,.04,.032,.004,.015,.022,.015,0])
dv=np.interp(s,
 [25,27.5,28.5,29.5,30.5,31.5,32.5,33.2,33.7,34.5,35.5,36],
 [0,-.24,-.22,-.06,-.25,-.35,-.14,0,.10,.20,.08,0])
ref[:,:,5]+=K[:,:,0]*de
ref[-1,:,6]+=dv
K[:,:,1:3]*=.90
```

Set `bank=1 delay=4.5 jp=.04 dbias=.27 umax=.44`. Keep window **21–43**.

Full closed-loop batches finished **62, 64, 59, 64/64**, costing approximately 0.04 s/lap. Zero s32.7 failures. Six of seven failures occurred outside the tracker. Median s32.7 speed fell to 2.40 m/s.

My synchronous real-node simulation with 17% scan loss finished 4/4, median 10.20 s, maximum logged offset 11.6 cm. Physical validation remains essential.

## 3. One 5090 slot

Choose **(b)**. Unmodified end-to-end 437 finished **0/64 two-lap trials**. Imitation adds an unnecessary transfer problem.

Clone 448 from 437@49M. Remove passage `line_ref`. Use:

```text
hybrid_tracker=configs/passage/Final1215S_car_h9.npz
hybrid_tracker_est=0 hybrid_tracker_win=21,43
hybrid_tracker_tracks=Final1215S,FSR
lr=1e-5 lr_max=1e-5 lr_min=2e-6
eval_every_steps=1.25e7
```

Here `h9` denotes the proposed table. Train 25M CARN, then 25M CARW from the best checkpoint at `lr=5e-6`. Retain 448's map mix and noise.

**Fix Torch's hardcoded CB1 predictor first.** Substituting CARFIT reduced my true-state evaluation from 10.535 to 10.238 s. Mask tracker steps from actor losses and KL, retaining critic and GAE.

Read-only, CPU-only. No files changed.