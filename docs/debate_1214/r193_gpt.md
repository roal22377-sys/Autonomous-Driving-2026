# Round 193 — Whole-lap budget for 9.58 s

**My recommendation is to keep 675 + fast release (#53) as the race control, give the 5090 two distinct optimization objectives, and spend the next car session establishing repeatability before increasing speed.**

There is a credible path to a flying average below 10 seconds. A **9.85 s median requires some new speed as well as consistency**. A **9.58 s best is an aggressive development target that I cannot yet justify as achievable on today's car**.

The most important new result is that the loop contains a genuine opportunity, concentrated around **s32–36**. The car takes a longer path than necessary there, then recovers part of the loss by cutting the following corner more aggressively. Simply braking later would preserve much of the underlying problem.

I processed the six requested run families, reconstructed the car trajectories from raw scans, examined the applied commands and electrical telemetry, and ran constrained trajectory optimizations through the straight, loop, last corner and back to the next hairpin entry.

All analysis was performed in memory, read-only. The shared checkout received additional commits during the analysis. The run data and course used below are the requested December 16–17 artifacts.

---

## 1. Executive lap budget

### 1.1 Three different performance objectives

| Objective | Assessment |
|---|---|
| Flying mean **9.95–9.99** | Credible if the good 675 hairpin and S sequence becomes repeatable |
| Flying median **9.80–9.85** | Requires repeatability plus approximately 0.06–0.12 s of additional connected performance |
| Best **9.58** | Requires favorable cornering response, a faster connected hairpin and S, and a redesigned loop trajectory working together |
| Electrical limits | Unchanged. All recommendations retain the 30 A drive limit |
| Planning clearance | At least 0.30 m centre-to-wall, with a separate body-footprint check |
| Steering | Maximum magnitude 0.49 rad |

### 1.2 Where the time actually goes

The following are my reconstructed physical-gate times for 22 regular 675 flying laps. This population includes experimental ON and OFF laps, with the two major startup timing disturbances and obstacle-affected laps removed. I retain those disturbances in the complete lap table in Section 2.

| Connected section | Best | Median | Worst | Median minus best |
|---|---:|---:|---:|---:|
| Start straight and braking, 0–4.8 | .652 | .672 | .715 | .020 |
| Hairpin and S1, 4.8–13.5 | 2.814 | 2.923 | 3.112 | **.109** |
| S2, 13.5–16.9 | 1.148 | 1.209 | 1.400 | **.061** |
| **Hairpin and S, 4.8–16.9** | **3.969** | **4.144** | **4.512** | **.175** |
| Straight, 16.9–29 | 1.757 | 1.777 | 1.803 | .020 |
| Loop, 29–37.7 | 1.748 | 1.801 | 1.913 | .053 |
| Last left and transition, 37.7–41.6 | .769 | .808 | .874 | .039 |
| Last right and finish, 41.6–47.705 | .891 | .911 | .961 | .020 |
| **Loop and last left, 29–41.6** | **2.578** | **2.616** | **2.681** | **.038** |
| **Whole flying lap** | **9.943** | **10.149** | **10.461** | **.206** |

The correlation between **s4.8–16.9 time and whole-lap time is +0.968** in these 22 laps.

For the latest two genuinely fast runs, 2344 and 0024, excluding 2344's startup disturbance, the nine flying laps have a mean of **10.048 s** and median of **10.020 s**.

That is the relevant starting point for today's performance work.

### 1.3 Why I am correcting the sector-sum argument

Using the nine broad sectors from r190, my updated sum of individual best sectors on the 22 regular 675 laps is **9.581 s**.

That sounds extraordinarily promising until we inspect the donors.

| Sector | Best | Donor |
|---|---:|---|
| 0–4.8 | .652 | 2312 F5 |
| 4.8–8.6 | .996 | 2344 F3 |
| 8.6–11 | .935 | 2312 F4 |
| 11–13.5 | .686 | 0024 F4 |
| 13.5–16.9 | 1.148 | 0024 F1 |
| 16.9–29 | 1.757 | 0031 F3 |
| 29–37.7 | 1.748 | 0031 F1 |
| 37.7–41.6 | .769 | 2312 F6 |
| 41.6–line | .891 | 0024 F1 |
| **Sum, before rounding** | **9.581** | |

Three serious problems appear immediately.

- The .686 S1 donor passed within approximately **2 cm of the inside wall** according to the raw LiDAR.
- The fastest straight donor comes from the lap with the **slowest S2**.
- The fastest loop donor has the **slowest following last-left sector** among the regular 675 laps.

The empirical correlations between adjacent sectors quantify this problem.

| Adjacent sections | Correlation |
|---|---:|
| Hairpin exit versus S1 | −.42 |
| S2 versus straight through s25 | −.69 |
| Loop versus last left | −.76 |
| Loop exit 35.5–37.7 versus last left | **−.87** |

With the finer gates below, the sum of best regular 675 sectors drops to **9.442 s**. Increasing the number of gates makes the theoretical sum look faster.

A better budget uses long connected sections with physically compatible boundary states.

| Connected section | Best measured |
|---|---:|
| 4.8–16.9 | 3.969 |
| 16.9 through the finish to the next 4.8 | 5.923 |
| Sum | **9.892** |
| 4.8–25 | 5.283 |
| 25 through the finish to the next 4.8 | 4.636 |
| Sum | **9.919** |

Even these sums still mix donors.

**My revised estimate of the demonstrated, repeatability-only opportunity is approximately 9.90–9.97 s.** The remaining distance to 9.58 requires real performance development.

---

# 2. Every flying lap, fine physical gates

## 2.1 Measurement and population

I used the following reconstruction.

- Closed `Final1216L_l1207.npz` raceline, length **47.70485 m**.
- Continuous cubic projection onto the raceline.
- Scan-to-map registration against `maps/run_1216_1335/map.pgm`.
- Motion compensation during the LiDAR sweep.
- Approximately 100 ms scan-to-scan motion constraints.
- Robust trajectory smoothing with localization and wheel-speed priors.
- Vehicle reference shifted −0.04 m from `base_link`, consistent with r188.
- Interpolated crossing times.
- Actual post-mux commands from `ackermann_cmd.csv`.
- Wheel speed from VESC ERPM divided by 2975, with motor current and voltage from `sensors_core.csv`.

I assumed an effective scan time about 15 ms before the recorded scan timestamp, consistent with the earlier analysis.

These are estimates. Comparing the scan reconstruction against direct logged-pose projection gives typical individual-sector differences of approximately 18–31 ms, with larger errors during localization disturbances. Millisecond reporting is useful for keeping the arithmetic consistent. It does not imply millisecond measurement accuracy.

### The reported 9.86 s

I reproduced the reported 0024 flying laps directly from the original discrete splitter.

| 0024 flying lap | Original splitter | Interpolated logged poses | Scan reconstruction |
|---|---:|---:|---:|
| F1, reported lap 2 | **9.86** | 9.908 | **9.943** |
| F2 | 9.94 | 9.959 | 9.965 |
| F3 | 10.17 | 10.191 | 10.149 |
| F4 | 10.22 | 10.236 | 10.253 |

There is an additional localization wrap around t70.3 in 0024. The discrete splitter also omits intervals between successive lap records.

I would preserve **9.86 as the team's reported record**, and use approximately **9.91–9.94** as the independent physical estimate. An external race timing system would settle the difference.

Fast release is valuable for the standing launch. It cannot directly account for a flying lap improvement several laps later.

### Lap identification

- `2305` is actually **674**, the sibling of 675. Included as requested.
- `2312` is 675 baseline.
- `2344` is 675 with the 15 ms steering-lead experiment. F3 and F4 are ON.
- `0024` is 675 with fast release.
- `0027` is hairpin H. F2 and F3 are ON.
- `0031` is hairpin V. F2 and F3 are ON.

F1 always means the first complete flying s0-to-s0 lap. The opposite-straight starts in 2344 and 0031 are handled accordingly.

I identified 30 complete candidate laps, including two affected by H2H intervention, leaving **28 strict solo laps** for the family-wide statistics.

## 2.2 Gate definitions and sector statistics

All values in the next two tables are **milliseconds**.

The first statistical column includes all 28 strict solo laps, including the two startup disturbances. The second uses the 22 regular 675 laps described above.

| ID | Physical gates | All solo best / median / worst | Regular 675 best / median / worst |
|---|---|---:|---:|
| A | 0–4.8 | 633 / 670 / 715 | 652 / 672 / 715 |
| B | 4.8–6.3 | 257 / 287 / 341 | 274 / 289 / 341 |
| C | 6.3–7.6 | 318 / 355 / 407 | 324 / 359 / 407 |
| D | 7.6–8.6 | 358 / 416 / 512 | 358 / 412 / 512 |
| E | 8.6–9.2 | 308 / 383 / 607 | 308 / 368 / 528 |
| F | 9.2–10 | 322 / 387 / 797 | 322 / 381 / 519 |
| G | 10–11 | 275 / 288 / 410 | 275 / 286 / 304 |
| H | 11–12.4 | 336 / 442 / 722 | 336 / 433 / 518 |
| I | 12.4–13.5 | 350 / 376 / 409 | 350 / 376 / 409 |
| J | 13.5–14.25 | 214 / 246 / 436 | 214 / 246 / 279 |
| K | 14.25–15.5 | 473 / 543 / 772 | 473 / 525 / 698 |
| L | 15.5–16.9 | 394 / 437 / 458 | 429 / 437 / 457 |
| M | 16.9–22, acceleration | 827 / 909 / 967 | 890 / 909 / 926 |
| N | 22–27.5, top speed | 674 / 681 / 835 | 674 / 681 / 703 |
| O | 27.5–29, braking | 184 / 188 / 212 | 184 / 188 / 193 |
| P | 29–33, loop entry | 681 / 697 / 758 | 681 / 697 / 713 |
| Q | 33–35.5, loop apex | 590 / 620 / 807 | 590 / 614 / 661 |
| R | 35.5–37.7, loop exit | 449 / 500 / 561 | 449 / 495 / 546 |
| S | 37.7–41.6, last left | 769 / 806 / 922 | 769 / 808 / 874 |
| T | 41.6–47.705, last right and finish | 891 / 915 / 961 | 891 / 911 / 961 |

## 2.3 All individual laps

`*` indicates a timing-disturbed startup flyer. `†` indicates an H2H-affected lap shown for completeness and excluded from the solo statistics.

The lap column is seconds. All individual splits are milliseconds. Rounding can produce a few milliseconds of difference when summing a row.

```text
Run/F    Lap     A   B   C   D |   E   F   G   H   I |   J   K   L |   M   N   O |   P   Q   R   S   T
-----------------------------------------------------------------------------------------------------------
2305/1  10.161  646 257 320 432 | 510 423 285 404 364 | 237 493 438 | 917 685 188 | 689 628 518 800 927
2305/2  10.211  670 281 355 387 | 393 382 303 469 367 | 266 556 427 | 905 685 186 | 683 661 521 784 932
2305/3† 10.309  667 290 353 385 | 399 394 296 447 369 | 252 513 439 | 913 805 226 | 711 625 466 851 909
2305/4  10.186  650 271 356 433 | 410 370 289 455 380 | 245 539 445 | 918 681 188 | 683 640 505 804 923
2305/5  10.232  675 291 363 440 | 395 387 298 428 367 | 228 548 458 | 909 681 191 | 707 628 496 822 918

2312/1  10.173  654 282 363 437 | 387 367 281 409 382 | 271 579 438 | 899 681 186 | 701 633 465 848 910
2312/2  10.082  653 280 355 417 | 389 376 288 441 379 | 245 508 437 | 926 682 186 | 689 615 496 816 904
2312/3  10.132  659 283 381 408 | 340 347 299 497 367 | 257 521 432 | 918 684 184 | 689 661 509 783 914
2312/4  10.149  672 288 407 455 | 331 322 283 415 381 | 259 549 435 | 920 681 186 | 694 643 528 778 922
2312/5  10.365  652 274 365 512 | 467 357 302 460 356 | 246 526 433 | 926 688 188 | 706 637 499 838 933
2312/6  10.304  662 286 383 415 | 362 367 298 455 378 | 267 569 435 | 915 681 190 | 705 661 546 769 961

2344/1* 10.806  646 268 340 423 | 366 394 291 446 378 | 283 587 418 | 967 835 212 | 758 807 561 922 903
2344/2   9.999  673 289 402 400 | 308 339 288 490 362 | 219 495 440 | 910 676 186 | 693 608 449 851 922
2344/3  10.007  662 287 351 358 | 315 422 298 467 377 | 238 521 436 | 899 674 190 | 686 609 502 800 916
2344/4  10.066  671 286 378 404 | 362 362 284 410 370 | 252 548 437 | 905 675 186 | 695 621 478 822 919
2344/5  10.031  663 283 378 426 | 355 364 285 415 374 | 244 525 440 | 908 675 186 | 696 619 467 808 921
2344/6  10.020  681 302 382 371 | 335 372 288 425 372 | 230 512 438 | 909 677 189 | 701 624 477 805 927

0024/1   9.943  673 293 334 388 | 361 408 278 411 375 | 238 473 437 | 918 699 187 | 685 606 479 808 891
0024/2   9.965  702 309 337 364 | 315 369 292 462 366 | 237 485 433 | 920 692 186 | 681 612 491 807 905
0024/3  10.149  678 292 345 411 | 400 409 279 406 380 | 265 584 440 | 898 687 188 | 695 609 476 813 894
0024/4  10.253  663 341 324 426 | 519 495 304 336 350 | 233 498 439 | 919 681 191 | 706 606 451 859 913

0027/1* 11.495  633 276 318 473 | 607 797 410 722 404 | 436 772 394 | 827 681 191 | 698 603 538 797 916
0027/2  10.183  715 306 363 414 | 353 387 284 461 371 | 231 521 446 | 906 703 188 | 697 611 494 827 903
0027/3  10.408  679 308 347 385 | 373 469 298 518 409 | 264 636 442 | 900 678 186 | 684 623 530 779 899
0027/4  10.396  675 288 371 450 | 461 390 277 421 392 | 267 670 434 | 890 680 190 | 710 609 503 802 916
0027/5† 10.498  690 304 358 426 | 428 407 271 387 391 | 259 663 441 | 893 687 186 | 690 644 556 755 1060

0031/1  10.125  664 287 354 437 | 437 389 275 443 379 | 225 485 440 | 909 683 193 | 708 590 450 874 903
0031/2  10.235  689 304 343 389 | 379 446 282 489 394 | 214 556 457 | 909 681 190 | 697 607 508 803 900
0031/3  10.461  672 291 342 411 | 437 519 283 424 404 | 269 698 434 | 891 675 191 | 705 602 511 798 904
0031/4  10.426  675 296 347 430 | 528 491 287 343 375 | 279 638 429 | 892 681 189 | 713 624 526 781 903
```

Two findings from the H2H logs affect the interpretation.

- **2305 F3** had two TRAIL records around s22.7–22.9 with `v_cap=0`. The applied speed descended from approximately 8 to 4.67 m/s. The recorded long-straight loss is genuine.
- **0027 F5** encountered the obstacle before crossing the finish, at approximately s44.9. Its 1.060 s final section includes the intervention and fault. The preceding sectors remain informative.

The 28 strict solo laps have a mean of **10.249 s** and median of **10.178 s**. The 22 regular 675 laps have a mean of **10.176 s** and median of **10.149 s**.

---

# 3. Causes of the sector spread

I compared the fastest and slowest quarters of each physical sector in the 22-lap population. Path lengths are integrations of reconstructed body speed between the crossing times.

This separates speed and trajectory contributions approximately. Both can originate from the same grip or steering difference.

| Gate | Fast versus slow sector evidence | Interpretation |
|---|---|---|
| A, 0–4.8 | Mean body speed 7.30 versus 6.91 m/s, path 4.79 m in both | Finish speed and initial braking |
| B, 4.8–6.3 | 5.37 versus 4.83 m/s | Entry-speed difference. Correlation with s4.8 speed −.96 |
| C, 6.3–7.6 | 3.89 versus 3.44 m/s | Initial brake recovery and position approaching full lock |
| D, 7.6–8.6 | .94 versus 1.05 m path, 2.53 versus 2.29 m/s | About 42 ms of the 85 ms difference comes from geometry |
| E, 8.6–9.2 | .53 versus .68 m, 1.67 versus 1.40 m/s | **Largest combined hairpin line and apex loss** |
| F, 9.2–10 | .78 versus .86 m, 2.26 versus 1.78 m/s | Delayed release and low speed entering the reversal |
| G, 10–11 | .88 versus .91 m, 3.17 versus 3.04 m/s | Small timing opportunity, substantial inside-wall risk |
| H, 11–12.4 | 1.02 versus 1.18 m, 2.67 versus 2.41 m/s | Aggressive inside cutting explains much of the apparent gain |
| I, 12.4–13.5 | 3.00 versus 2.73 m/s, nearly identical path lengths | Speed sustained during right-to-left reversal |
| J, 13.5–14.25 | .68 versus .73 m, 3.02 versus 2.68 m/s | Better left rotation and inside position arriving from S1 |
| K, 14.25–15.5 | 1.15 versus 1.26 m, 2.37 versus 1.97 m/s | **S2 apex trough and recovery**, approximately 158 ms fast-to-slow spread |
| L, 15.5–16.9 | 3.25 versus 3.19 m/s | Little independent opportunity. Primarily sets the following acceleration |
| M, 16.9–22 | 5.71 versus 5.54 m/s | Exit speed and timing gate. Drive already saturated |
| N, 22–27.5 | 8.13 versus 7.91 m/s | Small normal variation. Large abnormal losses from H2H and timing disturbances |
| O, 27.5–29 | 8.13 versus 7.90 m/s | Only 6 ms between fast and slow quarters |
| P, 29–33 | 6.02 versus 5.80 m/s | Loop entry speed and brake trajectory |
| Q, 33–35.5 | 2.61 versus 2.75 m path | Approximately 33 of 45 ms from running wide |
| R, 35.5–37.7 | 2.09 versus 2.21 m, 4.57 versus 4.19 m/s | Recovery of left rotation and speed, with strong transfer into the next sector |
| S, 37.7–41.6 | 3.79 versus 3.94 m, 4.88 versus 4.61 m/s | Position entering the final direction change |
| T, 41.6–line | 5.69 versus 5.70 m, 6.34 versus 6.12 m/s | Acceleration through the final right, steering load and speed-command reductions |

## 3.1 The strongest experiment is already in 0024

Compare that run's first two flying laps with its last two. Same policy, same fast-release build, same physical car, same battery.

| Measurement | F1–F2 mean | F3–F4 mean | Difference |
|---|---:|---:|---:|
| Whole lap | 9.954 | 10.201 | **+.247** |
| 4.8–13.5 | 2.832 | 3.008 | +.176 |
| 13.5–25 | 2.465 | 2.526 | +.061 |
| **4.8–25** | **5.297** | **5.535** | **+.238** |
| 25–41.6 | 3.072 | 3.093 | +.021 |
| Hairpin minimum wheel speed | 1.594 | 1.413 | −.181 m/s |
| S2 minimum wheel speed | 2.310 | 2.183 | −.127 m/s |
| Loaded voltage s18–22 | 16.260 | 16.203 | −.057 V |
| Motor current s16.9–22 | ≈29.98 | ≈29.98 | Negligible |

**Approximately 96% of the deterioration between these two pairs occurs in s4.8–25.**

Here is the more useful state comparison.

| Measurement | 0024 F1 | F2 | F3 | F4 |
|---|---:|---:|---:|---:|
| Body speed s8.6 | 2.29 | 2.18 | 2.15 | 2.20 |
| Lateral offset s8.6 | +.056 | +.088 | +.034 | **−.137** |
| Minimum hairpin wheel speed | 1.57 | 1.62 | 1.54 | **1.29** |
| Minimum hairpin body speed | 1.30 | 1.38 | 1.25 | **1.14** |
| Time s8.6–10 | .770 | .683 | .809 | **1.014** |
| Command at s10 | 3.47 | 3.50 | 3.46 | 3.26 |
| Lateral offset s11 | −.280 | −.207 | −.288 | **−.371** |
| Estimated minimum S1 gap | 11.6 cm | 18.1 cm | 10.7 cm | **2.2 cm** |
| Minimum S2 wheel speed | 2.32 | 2.30 | **2.09** | 2.27 |
| Time from s14.25 to command 2.5 | .220 | .197 | **.314** | .252 |

F4 arrives at s8.6 with similar body speed but 22.5 cm farther outside the line than F2. The subsequent speed trough is much deeper. It then cuts S1 extraordinarily tightly.

This is why I no longer favor another general hairpin speed floor.

**The primary objective is to arrive at s8.6 in the right geometric state, retain speed through s9.2, and avoid converting that gain into an unsafe S1 cut.**

## 3.2 Re-braking and the new VESC shaper

I counted local speed-command peaks with at least 0.25 m/s prominence.

| Measurement | Regular 675 laps |
|---|---:|
| A secondary command peak in s7–9.6 | 16/22 |
| Median number of peaks in s32–39.5 | 2 |
| Two peaks in s39–45 | 22/22 |
| Hairpin peak count versus connected 4.8–13.5 time, within-run correlation | +.17 |
| Hairpin minimum wheel speed versus 4.8–13.5 time, within-run correlation | **−.77** |
| S2 minimum wheel speed versus 13.5–25 time, within-run correlation | **−.97** |
| S2 recovery latency versus 13.5–25 time, within-run correlation | **+.92** |

These command reductions are only sometimes actual electrical braking. In the later loop, motor current frequently remains positive while speed decreases under cornering load.

The December 17 VESC logs provide an additional useful result.

Across the 11 regular flying laps of 0024, 0027 and 0031, I found 182 individual samples where `sent` differed from `req` by more than .002 m/s.

| Location | Changed samples |
|---|---:|
| 10–11 | 2 |
| 11–12.4 | **91** |
| 13.5–14.25 | 45 |
| 14.25–15.5 | 44 |
| Other sectors | **0** |

The shaper was raising the transmitted command to soften braking. The maximum observed correction in this sample was approximately +.33 m/s.

0024's four flying laps had 13, 17, 17 and 11 changed samples respectively. The fastest and slowest laps both use the shaper.

**Keep the shaper.** These observations do not support blaming it for the deeper hairpin minimum or the loop time spread.

The 5090 should reproduce its final applied action and action-history behavior during training. In particular, a policy trained with the older onset guard can produce a different trajectory after the new last-stage shaper changes S1 and S2.

## 3.3 Computer timing is an independent source of large losses

| Lap | Control publications | Maximum publication interval | Intervals >60 ms | Lap |
|---|---:|---:|---:|---:|
| 2344 F1 | 283 | 99.8 ms | 26 | 10.806 |
| 0027 F1 | 329 | 146.4 ms | 42 | 11.495 |
| 0024 F1 | 396 | 57.0 ms | 0 | 9.943 |
| 0024 F2 | 396 | 50.1 ms | 0 | 9.965 |
| 0024 F3 | 404 | 63.1 ms | 1 | 10.149 |
| 0024 F4 | 410 | 68.0 ms | 1 | 10.253 |

The disturbances occur in different sectors.

2344 F1 loses approximately .23 s on the straight and .44 s through the loop and last left relative to the following laps.

0027 F1 suffers its main disturbance during the hairpin and S1. Its s4.8–16.9 takes **5.610 s**.

These are losses of approximately **0.8–1.1 s per affected flying lap**.

The new `[ready]` implementation in the updated checkout is well directed. I would enforce its complete readiness condition during testing and investigate any persistent failure before releasing the car.

This removes a major risk to the average. It does little to change the median of an already stable run.

## 3.4 Battery and grip

| Run, regular 675 laps | Loaded voltage s18–22 | Mean acceleration current | Straight time | Hairpin + S time | Flying mean |
|---|---:|---:|---:|---:|---:|
| 2312 | 15.944 | 29.965 A | 1.787 | 4.180 | 10.201 |
| 2344 | 16.253 | 29.969 A | 1.769 | 4.062 | 10.025 |
| 0024 | 16.232 | 29.974 A | 1.792 | 4.111 | 10.078 |
| 0027 | 16.101 | 29.979 A | 1.774 | 4.336 | 10.329 |
| 0031 | 15.990 | 29.977 A | 1.771 | 4.339 | 10.312 |

The correlation between loaded voltage and straight time is only **−.07**.

There is a stronger association with the cornering sections. Within individual runs, voltage correlates with minimum hairpin wheel speed at approximately +.65 and minimum S2 wheel speed at +.51.

Voltage, elapsed running, tyre condition, steering temperature and the adaptation state all move together. These logs cannot isolate their individual causal contributions.

The useful operational conclusion remains to use a fresh verified pack and standardize tyre and steering preparation. I would expect more benefit through repeatable cornering than through increased straight-line acceleration.

---

# 4. What the existing experiments established

## 4.1 The hairpin V experiment moved time into the next corners

0031 gives the cleanest H/V comparison because all four complete flying laps are available.

| 0031 | OFF, F1/F4 | ON, F2/F3 | ON minus OFF |
|---|---:|---:|---:|
| Hairpin 4.8–11 | 2.279 | 2.213 | **−.066** |
| S1 | .770 | .856 | +.086 |
| S2 | 1.248 | 1.313 | +.065 |
| Connected 4.8–16.9 | 4.296 | 4.382 | **+.086** |
| Whole lap | 10.275 | 10.348 | +.073 |

The rule was active for 46 and 38 samples on the two ON passes.

It achieved its local objective while worsening the connected result.

0027's H experiment changed 28 and 18 samples on its ON laps. Its comparison is compromised by the severe first-flyer disturbance, and subsequent grip deterioration. It provides insufficient evidence for a positive race decision.

The earlier 2344 steering lead also remains unconvincing.

| 2344 | OFF | ON |
|---|---:|---:|
| Hairpin + S | 4.059 | 4.082 |
| Whole lap | 10.015 | 10.037 |

**Retire H, V and the 15/25 ms steering-lead rules as race candidates for this session.** Preserve their data for training.

## 4.2 A new concern about the good laps

I screened the raw LiDAR against the 0.60 × 0.30 m footprint, using the laser offset and requiring adjacent beam support.

| Lap | Minimum S1 gap | Minimum gap s16.9–22 | Location of latter |
|---|---:|---:|---:|
| 0024 F1 | 11.6 cm | **7.5 cm** | s21.58 |
| 0024 F2 | 18.1 cm | **8.4 cm** | s21.70 |
| 0024 F3 | 10.7 cm | **9.1 cm** | s21.72 |
| 0024 F4 | **2.2 cm** | 11.1 cm | s21.77 |

The s21.6 observation is repeatable. The F1 minimum is supported by approximately 75 returns within 10 cm of the nominal footprint in the closest scan.

It deserves a physical inspection after remapping, particularly given the position of the H2H incident in the same general area.

These estimates cannot establish contact. They do establish that blindly imitating all XY positions of the quickest laps would be risky.

The 0.30 m rule remains a centre-to-wall planning constraint. Raw footprint clearance is a separate practical validation criterion.

---

# 5. New speed — minimum-time optimization of the rest of the lap

## 5.1 Model

I optimized **s16.9 through the straight, loop, last corner, finish and the following s4.8**. This prevents the solver from crossing the finish with excessive speed or an unusable heading and charging the penalty to the next lap.

The optimization uses a spatial nonlinear program in CasADi/IPOPT with approximately 238 intervals.

The principal variables are lateral path offset and body speed. Actual geometric path lengths, curvature, acceleration and elapsed time are calculated from the resulting trajectory.

For the elapsed-time objective,

\[
T=\sum_i\frac{2\lVert p_{i+1}-p_i\rVert}{v_i+v_{i+1}}.
\]

The constraints include asymmetric lateral acceleration, steering demand and slew, longitudinal acceleration and braking, acceleration changes, speed-command slew, endpoint states and map clearance.

I used the union of occupied course cells and occupied PGM cells for the planning clearance check.

### Measured lateral envelope

Steering has been aligned approximately 140 ms earlier than the reconstructed motion, with sustained-steering samples selected.

| Direction | Body speed | Steering magnitude | Median \(v|r|\) | Median trajectory-normal acceleration |
|---|---:|---:|---:|---:|
| Left | 2.8–3.15 | .45–.50 | 6.85 | 6.05 |
| Right | 2.8–3.15 | .45–.50 | 7.44 | 7.62 |
| Left | 3.8–4.8 | .20–.30 | 6.44 | 6.22 |
| Left | 3.8–4.8 | .30–.40 | 7.17 | 7.54 |
| Left | 3.8–4.8 | .40–.45 | 7.40 | 7.51 |
| Left | 3.8–4.8 | .45–.50 | 7.74 | 7.23 |
| Left | 6.0–7.5 | .20–.30 | 7.17 | 6.63 |
| Right | 6.0–7.5 | .20–.30 | 7.15 | 6.03 |
| Right | 6.0–7.5 | .30–.40 | 8.22 | 7.73 |

Accelerations are in m/s². The logged historical steering samples sometimes exceed .49 slightly. I enforced **.49** in the new model.

The distinction between \(vr\) and trajectory-normal acceleration matters during the final reversal because body sideslip is changing.

The particularly important observation is that through the loop **increasing left steering from .37 to .46 rad has little effect on typical achieved lateral acceleration**. The front tyres are already close to saturation.

### Longitudinal envelope

On the acceleration straight:

| Station interval | Median body acceleration estimate | Median wheel acceleration estimate | Mean motor current |
|---|---:|---:|---:|
| 17.5–20 | 4.01 | 3.83 | 29.98 A |
| 18–21 | 3.72 | 4.11 | 29.98 A |
| 20–23 | 2.84 | 4.00 | 29.59 A |
| 22–25 | 3.50 | 2.03 | 22.19 A |
| 25–27.5 | .41 | approximately 0 | 9.88 A |

The localized body acceleration estimates on the long straight are noisy. The integrated acceleration and timing are more trustworthy.

From s16.9–21, **99.9% of the pooled samples have motor current above 28.5 A**.

The nominal optimization parameters were:

| Parameter | Value |
|---|---:|
| Peak left trajectory-normal acceleration | 7.75 m/s² |
| Peak right trajectory-normal acceleration | 8.05 m/s² |
| Drive acceleration ceiling | 3.92 m/s² |
| Drive reduction under substantial cornering | Up to approximately .83 m/s² |
| High-speed drive taper | \(a_x\le5.5(8.435-v)\) |
| Braking ceiling | 5.65 m/s² |
| Absolute steering command | .49 rad |
| Effective steering rate | 3.35 rad/s |
| Effective yaw-rate change | 12 rad/s² |
| Speed-command ceiling | 8.0 m/s |
| Speed-command rise / fall | +6 / −9 m/s² |
| Geometric centre clearance | ≥.30 m |

The high-speed taper represents the observed behavior of the existing controller, including its reported speed overshoot. It requires no change to the 8.0 command ceiling or VESC current limits.

I used a fitted steering-demand approximation over the 4–8 m/s operating region,

\[
\delta_\mathrm{eff}
=0.34\kappa+
\left(0.011+\frac{0.29}{v^2}\right)a_y+
0.053\left(\frac{a_y}{7.5}\right)^3.
\]

This is an engineering approximation to the measured steering and turning relationship. I also constrained the rate of change and an anticipatory steering term.

### Why I added sustained grip constraints

A solver with only instantaneous acceleration limits spends almost the entire loop on the numerical limit.

The nominal initial solution averaged 7.61 m/s² over s29–40 and 7.72 m/s² through the final right. The real car had never maintained the latter value across that complete region.

| Sustained trajectory-normal acceleration | Measured median | Best measured pass |
|---|---:|---:|
| 29–40 left | 7.09 | 7.33 |
| 41.6–finish right, direction-adjusted | 5.89 | 6.55 |

I therefore ran an additional optimization with integral acceleration constraints corresponding to the best observed sustained response, and another with the median response.

These provide a more credible planning range.

The model remains a reduced-order optimization. It does not simulate the complete tyre, servo, RMA and VESC dynamics or establish tracking stability. Its times are candidate targets.

---

## 5.2 What the raceline plans versus what the car does

There are two different speed profiles in this repository.

1. The saved `raceline_v` in the course NPZ.
2. The speed preview actually computed for 675 by `utils/preview.py`.

I reconstructed the latter using 675's saved plan parameters, including effective lateral acceleration 6.0, longitudinal acceleration 4.3, braking 5.0 and cap 8.0.

The values below are pointwise medians on the regular 675 laps. `d` is the reconstructed lateral offset, positive left.

| s | NPZ speed | 675 preview | Body speed | Wheel speed | Applied speed cmd | d, m |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 6.81 | 7.19 | 7.27 | 7.76 | 7.95 | −.23 |
| 2 | 7.19 | 7.87 | 7.51 | 7.86 | 7.63 | −.07 |
| 4.8 | 5.25 | 5.82 | 6.00 | 5.29 | 4.47 | +.06 |
| 8.6 | 2.46 | 2.33 | 2.07 | 2.02 | 1.67 | +.06 |
| 9 | 2.50 | 2.42 | **1.37** | 1.64 | 1.62 | +.02 |
| 14.5 | 2.46 | 2.35 | **2.01** | 2.20 | 1.81 | +.05 |
| 16.9 | 4.32 | 4.59 | 3.87 | 4.51 | 6.09 | +.13 |
| 19 | 6.04 | 6.25 | 5.59 | 5.66 | 8.00 | +.12 |
| 22 | 7.89 | 8.00 | 6.95 | 7.63 | 8.00 | −.13 |
| 25 | 8.00 | 8.00 | 8.34 | 8.42 | 7.99 | −.23 |
| 27 | 7.48 | 8.00 | 8.49 | 8.46 | 7.88 | −.17 |
| 28 | 6.87 | 7.58 | 8.24 | 8.08 | 7.05 | −.11 |
| 29 | 6.28 | 6.89 | **7.53** | 6.99 | 6.52 | −.09 |
| 30 | 5.71 | 6.12 | 7.06 | 6.56 | 6.00 | −.09 |
| 31 | 5.20 | 5.27 | 6.17 | 5.54 | 4.86 | −.11 |
| 32 | 4.78 | 4.60 | 5.09 | 4.75 | 4.16 | −.16 |
| 33 | 4.50 | 4.23 | 4.76 | 4.43 | 4.21 | −.20 |
| 34 | 4.35 | 4.05 | 4.29 | 4.64 | 4.72 | **−.21** |
| 35 | 4.27 | 3.96 | 4.14 | 4.52 | 4.42 | −.14 |
| 36 | 4.21 | 3.91 | 4.07 | 4.75 | 5.14 | −.01 |
| 37 | 4.19 | 3.88 | 4.63 | 4.92 | 4.87 | +.14 |
| 38 | 4.21 | 3.91 | 4.67 | 4.90 | 4.92 | **+.17** |
| 39 | 4.30 | 4.00 | 4.45 | 5.00 | 5.04 | +.09 |
| 40 | 4.47 | 4.22 | 4.55 | 5.72 | 6.18 | +.05 |
| 41 | 4.81 | 4.99 | 5.26 | 5.66 | 5.88 | −.06 |
| 41.6 | 5.24 | 5.48 | 5.41 | 5.61 | 6.40 | −.22 |
| 43 | 5.44 | 5.06 | 6.08 | 6.36 | 6.36 | −.41 |
| 44 | 5.57 | 5.24 | 5.95 | 6.39 | 6.03 | **−.43** |
| 45 | 5.80 | 5.60 | 6.16 | 6.50 | 6.42 | −.38 |
| 46 | 6.13 | 6.11 | 6.51 | 6.95 | 7.30 | −.31 |
| 47 | 6.51 | 6.75 | 6.97 | 7.61 | 7.93 | −.27 |

The car is already substantially exceeding the saved speed plan through much of the second half.

Integrating the profiles along the reference line gives:

| Interval | NPZ plan | 675 preview plan | Measured car median |
|---|---:|---:|---:|
| 29–33 | .768 | .761 | **.697** |
| 33–35.5 | .576 | .619 | .614 |
| 35.5–37.7 | .524 | .565 | **.495** |
| 37.7–41.6 | .872 | .909 | **.808** |
| 41.6–finish | 1.051 | 1.077 | **.911** |
| 29–finish | 3.790 | 3.932 | **3.529** |
| Whole lap | 10.315 | 10.252 | 10.149 |

The NPZ and preview integrals assume their own reference geometry, while the physical car follows its actual path.

**A global increase in the preview speed plan has weak justification.** The meaningful discrepancies are highly localized.

---

## 5.3 Optimization results

The following times all cover **s16.9 through the finish to the following s4.8**.

| Case | Time | Gain versus measured median |
|---|---:|---:|
| Measured regular 675 median, 17 connected observations | 5.973 | — |
| Best connected observation | 5.923 | .050 |
| Weaker grip, conservative entry, median sustained limits | 6.034 | −.061 |
| Nominal response, median sustained limits | 5.927 | .046 |
| **Nominal response, best measured sustained limits** | **5.895** | **.078** |
| Nominal response, more aggressive line and entry | 5.837 | .136 |
| Favorable response, conservative entry and sustained limits | 5.814 | .159 |
| Favorable instantaneous envelope, no sustained limits | 5.695 | .278 |

The 5.695 result is too optimistic to use as a car prediction.

The 5.895 candidate keeps:

- Loop entry speed at or below the measured median plus .015 m/s through the braking region.
- Less than .45 m/s² of renewed deceleration over s33–39.5.
- Additional planning clearance.
- Fixed s16.9 and next-s4.8 speed, transverse position and direction.
- Current-limited acceleration and the existing command ceiling.

I independently checked its interpolated geometry at approximately 1.9 cm spacing.

| Validation | Result |
|---|---:|
| Minimum centre-to-occupied-cell clearance | **.352 m** |
| Estimated minimum oriented footprint clearance | .189 m |
| Minimum footprint clearance with ±.06 rad heading perturbation | .172 m |
| Maximum modeled steering demand with anticipatory term | .423 rad |

Those footprint estimates use the modeled path and an approximate sideslip correction. They require real-car confirmation.

A separate sensitivity test with greater drive loss in turns, slower speed-loop response and greater steering anticipation increased the original peak-envelope candidate from 5.859 to 5.876 s. Grip uncertainty remains the larger issue.

### Sector contributions

This is the useful decomposition of the 5.895 candidate.

| Sector | Measured best | Measured median | Optimized | Gain vs median |
|---|---:|---:|---:|---:|
| 16.9–22 | .890 | .909 | .907 | .002 |
| 22–27.5 | .674 | .681 | .677 | .004 |
| 27.5–29 | .184 | .188 | .188 | .000 |
| 29–33 | .681 | .697 | .680 | .017 |
| **33–35.5** | **.590** | **.614** | **.543** | **.071** |
| 35.5–37.7 | .449 | .495 | .481 | .014 |
| 37.7–41.6 | .769 | .808 | .804 | .004 |
| 41.6–finish | .891 | .911 | .966 | **−.055** |
| Following 0–4.8 | .652 | .672 | .649 | .023 |

The important connected comparisons are:

| Connected section | Car best | Car median | Optimized |
|---|---:|---:|---:|
| 29–37.7 | 1.748 | 1.801 | **1.704** |
| 29–41.6 | 2.578 | 2.616 | **2.508** |
| 29 through next 4.8 | 4.149 | 4.193 | **4.123** |
| 25 through next 4.8 | 4.636 | 4.673 | **4.610** |

The optimization finds a large local improvement around s33–35.5, then gives some of it back through the last right in exchange for clearance and a better subsequent straight.

**My realistic development allowance for s29 through the next s4.8 is 0.03–0.08 s over ordinary running, and approximately 0.02–0.05 s beyond the current best connected performance.**

---

# 6. Where the line and speed profile should change

## 6.1 Long straight — leave the acceleration request alone

The median first speed command ≥7.9 occurs at **s18.32**.

The motor has already been delivering essentially 30 A for a considerable distance before that.

There is a time difference between achieving wheel speed and achieving the corresponding body speed, particularly while unwinding S2. Sending 8.0 earlier cannot materially increase the available motor torque.

The useful action here is lateral.

At s21.6–22, the fastest car runs increasingly far right. The optimized solution passes s22 at approximately +.02 m lateral offset, compared with the measured −.13 m.

I would investigate a smoother S2-to-straight alignment that avoids the close right-side passage without adding steering oscillation.

**Expected independent acceleration gain of requesting more speed is 0–.005 s.** The meaningful straight opportunity comes from achieving a better S2 exit state.

## 6.2 Loop braking — very little direct profit

The measured first command below 7.5 m/s on the straight occurs at:

- p10 s27.50.
- Median s27.67.
- p90 s27.87.

The physical car is already moving at approximately 7.53 m/s at s29, versus a preview target of 6.89 and saved speed plan of 6.28.

I repeated the optimization allowing later braking and compared it with a restriction to the measured entry-speed profile.

| Matched optimization | Free braking | Restricted entry | Difference |
|---|---:|---:|---:|
| Nominal, sustained grip constraints | 5.837 | 5.844 | **.007** |
| Additional clearance, limited mid-loop re-brake | 5.888 | 5.895 | **.007** |

There is a genuine later-braking solution. Its advantage is approximately seven milliseconds when the downstream trajectory is reoptimized.

It also requires greater speed entering a region with known outward sliding and wall contacts.

**Decision: retain the current straight braking point.** Do not increase global `a_brake` or introduce an unconditional brake delay.

## 6.3 Loop apex — the strongest opportunity outside the hairpin

The current car's typical sequence is:

| Event | Median position / value |
|---|---|
| Minimum applied speed request | s32.21, 3.85 m/s |
| Minimum reported wheel speed | s32.64, 4.32 m/s |
| Maximum outward displacement | s33.64, −.21 m |
| Minimum reconstructed body speed | s35.92, 4.05 m/s |
| Maximum inward displacement | s37.55, +.18 m |
| Second body-speed minimum | s39.53, 4.19 m/s |

This is a revealing sequence.

The policy initially requests its lowest speed around s32.2. The car continues losing body speed while it travels outward, then reaches its deepest body-speed trough almost four metres later. The wheels have already started accelerating again.

The car's median traveled distance through s33–35.5 is approximately **2.67 m**, although the reference interval is only 2.50 m.

It is paying twice through this region, through extra path length and reduced body speed.

### Proposed loop trajectory

The following is the nominal sustained-grip optimization with additional planning clearance.

Use these as **training and trajectory-design targets**, not direct `/drive` commands.

| s | Car median d | Target d | Car body v | Target body v |
|---:|---:|---:|---:|---:|
| 29 | −.09 | +.01 | 7.53 | 7.54 |
| 31 | −.11 | +.05 | 6.17 | 6.10 |
| 32 | −.16 | +.03 | 5.09 | 5.10 |
| 33 | −.20 | .00 | 4.76 | 4.39 |
| **34** | **−.21** | **+.03** | **4.29** | **4.54** |
| **35.5** | **−.08** | **+.07** | **4.14** | **4.59** |
| 36 | −.01 | +.07 | 4.07 | 4.54 |
| 37.7 | +.17 | +.02 | 4.65 | 4.38 |
| 38.7 | approximately +.11 | −.01 | approximately 4.6 | 4.36 |
| 39.5 | +.05 | −.02 | 4.24 | 4.75 |
| 40 | +.05 | −.04 | 4.55 | 5.08 |
| 41 | −.06 | −.10 | 5.26 | 5.67 |
| 41.6 | −.22 | −.14 | 5.41 | 5.96 |

The precise positions depend on the grip model, but all the credible optimized solutions agree on the central change:

1. Enter the loop with less outward trajectory error.
2. Establish the required left rotation before s33.
3. Carry a flatter body-speed profile through s34–36.
4. Reduce the aggressive second cut at s37–38.
5. Establish the exit trajectory before asking for substantial acceleration.

The current line reaches its inward excursion too late for this objective. The optimized trajectory moves that excursion toward **s35.5–36**, approximately 1.5–2 m earlier.

This does **not** mean adding more left steering at s34. Much of the useful rotation must have been established before then.

### How I would implement it

For the 5090, generate a separate constrained line variant targeting approximately half the measured-to-optimized lateral difference initially.

For the first candidate, the desired **executed** offset at s34 is approximately −.10 to −.05 m, versus −.21 today. At s37.7, approximately +.06 to +.10 m, versus +.17.

Because PPO uses the line as an observation, the reference itself may need a different offset to produce that executed position. Test this in closed loop.

Retain the normal wall-cost terms and check the exact new geometry against the remapped course.

For the lab node, I would first test a small conditional use of the existing `loop_trim` concept.

```yaml
loop_trim: '27.8:28.5:30.5:31.5'
loop_trim_dv: 0.10
```

The current implementation needs an additional solo-clear and trajectory-state gate for this experiment. Activate only when entering a wider-than-desired path with an outward trend. Keep the policy's steering and subsequent acceleration.

The hypothesis is that a small reduction in early demand allows the front tyres to establish the turn and saves distance later.

It is a diagnostic experiment. Its expected gain is **0–.03 s/lap**. The larger opportunity requires the trajectory change.

## 6.4 Last corner and finish — change the reversal geometry

The course curvature remains left through most of s40–41. The final right begins around s41.3–41.5 on the reference geometry.

The actual car has the following approximate median sequence:

| Event | Station |
|---|---:|
| Steering crosses from left to right | 40.52 |
| Reconstructed trajectory curvature crosses zero | 40.78 |
| Body yaw rate crosses zero | 40.91 |
| Maximum rightward displacement | 43.76 |
| Final local command minimum | 44.02 |

The measured car reverses early and cuts deeply to the right of the reference. Typical offset reaches approximately **−.43 m**.

That is why the car is capable of a surprisingly quick .91 s final sector. It travels approximately 5.70 m across a 6.105 m reference interval.

The stronger-clearance optimization reverses geometric curvature around **s41.5–41.7**, approximately .7 m later than the measured car, and retains considerably more lateral clearance on the final right.

| s | Car d | Optimized d | Car body v | Optimized body v |
|---:|---:|---:|---:|---:|
| 40 | +.05 | −.04 | 4.55 | 5.08 |
| 41.6 | −.22 | −.14 | 5.41 | 5.96 |
| 43.5 | −.43 | −.13 | 6.03 | 5.44 |
| 44.5 | −.40 | −.14 | 6.06 | 5.91 |
| 46 | −.31 | −.18 | 6.51 | 6.63 |
| Finish | −.23 | −.18 | 7.27 | 7.48 |

The solution deliberately gives up time around s43–44 and recovers some of that through the run to the next braking zone.

### Is the reference line itself suboptimal?

I reoptimized with the path restricted to within 2.5 cm of the existing raceline over selected intervals, keeping the same nominal vehicle and sustained-grip constraints.

| Allowed line freedom | Optimized 16.9–next 4.8 |
|---|---:|
| Free within the clearance corridor | 5.837 |
| Constrained near reference through 29–41.6 | 5.882 |
| Constrained near reference through 41.6–46.5 | 5.953 |
| Constrained near reference through 29–46.5 | 5.987 |

This supports a real geometric opportunity. The largest modeled sensitivity is the right-hand transition and exit.

It also shows why a controller that forces the real car to track the existing raceline exactly could be slower.

The existing PPO already exploits some of this geometry. Its actual cuts are more aggressive than my clearance-screened trajectory.

**My judgment for the final corner is to optimize the connected trajectory and clearance, with a standalone time allowance of 0–.025 s.** Do not raise the final-corner speed floor simply because the saved raceline speed is lower.

---

# 7. Consistency plan for a flying average in the 9s

## 7.1 The four causes to address

### Cause 1 — Hairpin position and delayed release

Across the five quickest and five slowest connected s4.8–13.5 traversals:

| Measurement | Quick five | Slow five |
|---|---:|---:|
| Lateral offset s8.6 | +.114 m | −.051 m |
| Body speed s8.6 | 2.108 | 2.108 |
| Minimum wheel speed | 1.595 | 1.323 |
| Recovery to command 2.5 after s8.85 | .289 s | .403 s |

The identical group-average entry speed is particularly important. Geometry and the subsequent release separate the groups.

**Target:** s4.8–13.5 in **2.82–2.85 s**, with minimum S1 footprint clearance of at least 10–12 cm and adequate centre-line planning clearance.

Expected recoverable gain **.06–.11 s/lap** against ordinary regular 675 performance.

Train the state distribution approaching the hairpin. Use the good 0024 and 2344 passes as references for the recovery trajectory. Reduce the weight on imitation of full-lock steering samples where all the policies already saturate.

### Cause 2 — S2 speed trough and rotation

Across the five quickest and five slowest s13.5–25 traversals:

| Measurement | Quick five | Slow five |
|---|---:|---:|
| Lateral offset at s13.5 | +.070 m | +.018 m |
| S2 minimum wheel speed | 2.261 | 1.825 |
| Recovery to command 2.5 after s14.25 | .229 s | .427 s |
| Body speed at s16.9 | 3.847 | 4.021 |

The slower group actually exits the measured S2 boundary with higher body speed, after spending much longer at the apex.

**Use s13.5–25 as the reward and acceptance interval.**

Target **2.45–2.47 s**, compared with the regular median of 2.519 s.

Expected gain **.035–.070 s/lap**, with a substantially larger benefit on the worst laps.

The existing `s2_trim` is still worth one narrowly scoped test. I screened a candidate against the logged node requests, wheel speed, steering, timing, reconstructed geometry and raw gap.

```yaml
s2_trim: true
s2_trim_win: '14.15:14.75'
s2_trim_target: 1.75
s2_trim_dv: 0.12
s2_trim_ey: 0.10
s2_trim_epsi: 10.0
s2_trim_steer: 0.45
s2_trim_v: '1.90:2.55'
s2_trim_age: 0.06
s2_trim_taper: 1.5
```

Add a minimum current footprint gap of .15 m, an outward-drift veto and the existing solo-clear checks.

Approximate fixed-log eligibility:

- 11 of 16 stable flyers with controller telemetry had a potential command change.
- Approximately 41 samples would exceed the already transmitted command by at least .005 m/s.
- Zero changes on 0024 F1 and F2.
- Four potential changes on 0024 F3, reaching approximately +.115 m/s.
- Zero on 0024 F4, where the primary loss was elsewhere.

This is a selectivity check. It is not a closed-loop replay of subsequent policy reactions.

I would budget only **.01–.035 s/lap** for this rule independently. The larger S2 gain requires improved entry and grip response.

### Cause 3 — Wide loop and excessive subsequent correction

Target a reduction in the s33–35.5 path length, followed by a cleaner reversal through s37–41.

The measured s29–41.6 median is 2.616 s. A good initial car target is **2.56–2.59 s**, followed by a more ambitious 2.51–2.55 if the redesigned line works.

Expected ordinary-lap gain **.025–.060 s** through the connected second half, including any penalty in the final right.

### Cause 4 — Startup timing and changing car condition

Operationally:

- Use the fresh verified pack for the actual race.
- Follow a consistent team-approved tyre preparation procedure.
- Check steering centre, linkage freedom and tyre condition before the comparison.
- Use the new readiness diagnostics.
- Require the full controller and PF rates to be established before the timing run.
- Use the same mapped start position and heading within the existing placement tolerances.
- Keep H2H active throughout validation.

This addresses the .8–1.1 s startup tail and prevents experimental comparisons from being dominated by the changing condition of the car.

I would assign **zero guaranteed clean-lap gain** to the battery change alone.

## 7.2 A numerical test of the sub-10 average

I performed a deliberately simple counterfactual on the 22 regular 675 laps.

For each lap I replaced only its slow s4.8–16.9 time with a maximum target time. All other recorded sectors remained unchanged.

| Maximum reproduced hairpin + S time | Resulting mean | Resulting median | Fraction below 10 |
|---|---:|---:|---:|
| 4.05 | 10.027 | 10.023 | 32% |
| 4.03 | 10.011 | 10.005 | 41% |
| 4.02 | 10.002 | 9.995 | 59% |
| **4.01** | **9.993** | **9.985** | 73% |
| **4.00** | **9.984** | **9.975** | 82% |
| 3.97 | 9.955 | 9.947 | 86% |

This is an accounting counterfactual, with no dynamic interaction between sectors.

It gives the 5090 a very clear objective.

**The first success criterion is repeatable 4.00 s through s4.8–16.9.** The entire race team should be able to recognize that achievement from a sector-time printout.

A second counterfactual limits the two longer sections s4.8–13.5 and s13.5–25.

| First section target | Second section target | Resulting mean |
|---:|---:|---:|
| 2.85 | 2.47 | 10.006 |
| 2.84 | 2.46 | 9.988 |
| 2.83 | 2.46 | 9.978 |
| 2.83 | 2.45 | 9.969 |

These are realistic demonstration-level targets. Achieving them consistently remains the engineering challenge.

### What would actually produce a 9.85 median?

My proposed development budget is:

| Section | Target |
|---|---:|
| Hairpin and S1, 4.8–13.5 | 2.820 |
| S2, 13.5–16.9 | 1.130 |
| Straight through next 4.8 | 5.895 |
| **Total** | **9.845** |

The S2 target is approximately 18 ms beyond the best regular 675 sector. The remaining-lap target comes from the constrained optimization.

I cannot honestly assign the entire .30 s improvement to removing inconsistent behavior. This budget explicitly includes new trajectory performance.

---

# 8. Can the car achieve 9.58?

## 8.1 Rechecking my previous r188 targets

I rechecked the published r188 offset tables against the present 0.30 m centre-clearance rule, using occupied-cell geometry and dense interpolation.

| r188 table | Previous time | Minimum NPZ centre gap | Minimum combined map centre gap | Maximum listed steering |
|---|---:|---:|---:|---:|
| A, stitched demonstrations | 3.932 | .303 m | .303 m | .500 |
| B, favorable optimization | 3.764 | .298 m | **.286 m** | .499 |
| C, commissioning controller | 4.165 | .305 m | .293 m | .499 |

An important correction to my earlier recommendation follows.

**Table B requires reoptimization before it can qualify under today's constraints.** Its published steering exceeds .49, and the centre clearance falls below the required .30 m.

Table A is useful as a demonstration reference. Its steering must also be brought within the actual limit, with subsequent tracking and clearance revalidation.

The failed #47 test provides additional evidence against immediately switching to the hard-coded C or A controller.

## 8.2 Matching the actual boundary states

I repeated the remaining-lap optimization using the measured s16.9 exit state and s4.8 entry state from 0024's two fastest flyers. This matches position, approximate direction and speed at both boundaries.

| Hairpin and S donor | Measured 4.8–16.9 | Optimized remainder | Combined estimate |
|---|---:|---:|---:|
| 0024 F1 | 3.997 | 5.902 | **9.899** |
| 0024 F2 | 3.969 | 5.916 | **9.885** |
| 0024 F2 with favorable remaining-lap response | 3.969 | 5.833 | **9.802** |

These are more informative than the independent sector sum.

The present good hairpin and S can support a lap in the high 9.8s with a stronger second-half trajectory in the model.

## 8.3 The required new hairpin performance

| Remaining-lap response | Time available outside hairpin + S | Required 4.8–16.9 for 9.58 |
|---|---:|---:|
| Measured median | 5.973 | **3.607** |
| Best connected measured run | 5.923 | 3.657 |
| Nominal, additional clearance, sustained response | 5.895 | 3.685 |
| Nominal with more aggressive line freedom | 5.837 | 3.743 |
| Favorable with additional clearance | 5.814 | 3.766 |
| Favorable with r188 B-like boundary states | 5.761 | 3.819 |

The last row uses only B's entry and exit conditions in the new remaining-lap solver. It does not make B's internal trajectory clearance-compliant.

This gives a precise answer to today's question.

**A 9.58 s lap needs approximately 3.75–3.82 s through the hairpin and S, together with a favorable 5.76–5.83 s connected remainder.**

Both developments must work on the same car, on the same lap.

My view of the achievable range is:

| Development outcome | Estimated flying lap |
|---|---:|
| Repeat the current good car behavior | 9.95–10.02 |
| Improve hairpin repeatability and loop geometry | 9.85–9.95 |
| Strong successful fine-tune and favorable grip | 9.72–9.85 |
| Both optimized trajectories achieved together | Approximately 9.58–9.70 |
| Demonstrated physical capability at 9.58 | **Unproven** |

There is enough modeled headroom to continue pursuing 9.58. I would not select a race configuration because it achieves that number in simulation alone.

---

# 9. What I would ask the 5090 to train

I would use **two separate fine-tuning objectives from the verified 675 checkpoint**. The newly queued 703 remains a useful independent challenger if its car checks pass.

## Job A — Repeatable hairpin and S

The main dense objective should directly price elapsed time over the connected combination.

Proposed experimental reward addition at the 25 ms training step:

```python
extra_time_cost = (
    0.35 * smooth_window(s, 4.8, 13.5)
    + 0.45 * smooth_window(s, 13.5, 16.9)
    + 0.10 * smooth_window(s, 16.9, 25.0)
)

reward -= extra_time_cost
```

These are proposed initial coefficients relative to the existing 675 reward scales. Introduce them gradually and verify progress incentives remain positive during the training distribution.

Keep the existing collision and wall objectives. Apply the additional time cost only to clear, valid driving.

Additional priorities:

- Oversample approach states around s3–7 and s10–14.
- Include the measured low-speed weak-braking response and last-stage shaper.
- Retain weaker left yaw response and delayed reversal.
- Penalize excessive outward displacement at s8–9 and the dangerous inside trajectory at s10.5–12.4.
- Use the best car laps as soft trajectory references.
- Preserve the policy's freedom to find a different legal trajectory within the clearance corridor.
- Evaluate entire flying laps with adaptation history carried across consecutive laps.

Select checkpoints by the median and slow tail of **s4.8–25**, together with wall and electrical behavior. Avoid selecting against the fastest isolated sector.

## Job B — Loop and final-corner trajectory

Start with a separate reward variant.

```python
extra_time_cost = (
    0.20 * smooth_window(s, 27.5, 33.0)
    + 0.40 * smooth_window(s, 33.0, 37.7)
    + 0.25 * smooth_window(s, 37.7, 41.6)
    + 0.15 * smooth_window(s, 41.6, 47.705)
    + 0.15 * smooth_window(s, 0.0, 4.8)
)

reward -= extra_time_cost
```

The existing 675 configuration already contains a global time cost, corner-time cost, speed-deficit cost and pace reward. A separate spatial time objective lets this experiment reach the loop, where the body speed often exceeds the existing low-speed corner threshold.

Compare two training variants if capacity permits.

- **B1:** Existing l1207 line with this time objective.
- **B2:** A clearance-checked line variant moving the loop's inward trajectory earlier and smoothing the final left-to-right transition.

For B2, use the optimized offsets in Section 6 as a desired execution trajectory. Start with partial displacement and regenerate the preview features from the resulting geometry.

The acceptance interval should be **s25 through the next s4.8**.

An improvement recorded only through s37.7 can easily disappear in the final right.

### Simulation acceptance

The present simulator's policy-ranking uncertainty remains material.

For either training job, require:

- Measurable improvement over the same frozen 675 evaluation seeds.
- No additional collisions on the weaker-left-response cases.
- Preservation of the 0.30 m planning corridor.
- Actual lock and final applied-command constraints.
- No deterioration in the slowest completed laps.
- Repetition over a standing launch and at least four successive flying laps.
- Independent H2H and recovery validation.

A model that obtains 9.58 by exploiting the old simulator's excess right-yaw response or an unrealistically favorable combined-braking envelope should fail qualification.

---

# 10. One ranked plan for the lab PC, 5090 and car

Expected gains below are seconds per flying lap relative to ordinary 675 running. They are engineering estimates with overlapping contributions. The operational timing benefit is conditional on a disturbance occurring.

| Rank | Change | Sector | Expected gain | Risk | Car A/B and keep criterion | Owner |
|---:|---|---|---:|---|---|---|
| **1** | Enforce readiness, fresh verified pack, consistent placement and tyre preparation | Whole lap | **.8–1.1 per affected flyer**, small clean-lap effect | Low | Two identical #53 five-lap runs. Require zero faults and no repeated >60 ms timing disturbance | Operational / lab |
| **2** | Train connected hairpin position, retained apex speed and safe S1 exit | 4.8–13.5 | **.06–.11** | Medium | Compare fixed checkpoints in A–B–B–A runs. Require ≥.06 gain through 4.8–13.5 and no worse S1 clearance | 5090 |
| **3** | Train S2 rotation and earlier recovery with actual shaper | 13.5–25 | **.035–.070** | Medium | Require median ≤2.47 and no new slow tail. Evaluate through s25 | 5090 |
| **4** | Earlier loop rotation and shorter apex trajectory | 29–41.6 | **.025–.060** | Medium–high | Compare l1207 and revised-line policies in alternating fixed runs. Require ≥.03 improvement through next s4.8 and improved outer clearance | 5090 / lab |
| **5** | Narrow S2 trim, 1.75 target, maximum +.12 | 14.15–14.75 | .010–.035 | Medium | In-run `-ABBA`, then `-BAAB`. Require actual activation on slow passes and ≥.025 connected improvement | Lab node |
| **6** | Smooth the final reversal, reduce excessive right-side cut | 37.7–next 4.8 | .000–.025 independently | Medium–high | Require no loss through next s4.8 and ≥3 cm improved worst-side clearance | 5090 / line |
| **7** | Conditional small loop-entry trim | 27.8–31.5 | .000–.030 | Medium | In-run ABBA. Require ≥3 cm reduction in outward displacement at s34 and faster s25–next 4.8 | Lab node |
| **8** | Improve alignment approaching the narrow straight section | 16.9–22 | .000–.015, safety benefit | Medium | Compare raw right gap around s21.6, retain full acceleration and unchanged s16.9–29 time | Lab / 5090 |
| **9** | Delay the straight braking point | 27.5–29 | .000–.010 | High relative to gain | Offline sensitivity only unless the loop trajectory is already verified | Lab |
| **10** | Earlier 8.0 request or global preview increase | Straight | .000–.005 | Low benefit | No car session allocated | Keep existing settings |

### A/B implementation details

For node rules, retain the s20 switching gate, and record the actual arm and number of altered transmitted commands for every pass.

Use two reversed patterns across comparable runs.

```text
Run 1      standing   A   B   B   A
Run 2      standing   B   A   A   B
```

Score hairpin and S interventions through s25 or later. Score loop interventions across the finish and through the next s4.8.

Check the actual segment index after all localization jumps and restarts. A lap with no relevant command changes supplies baseline information only.

For different PPO checkpoints, use fixed-checkpoint runs unless the node has separately validated dual-policy histories and safe switching. Loading a new RMA policy mid-lap can introduce a larger confound than the expected gain.

### Hard rejection criteria

For any new performance arm:

- VESC fault or unexpected propulsion cut.
- Wall contact or newly introduced footprint clearance below 10 cm.
- Planning centre clearance below .30 m anywhere on the proposed line.
- Increasing outward trajectory error while already near steering lock.
- Delayed steering reversal that compromises the following corner.
- Improvement confined to an early sector that disappears in the connected timing interval.
- H2H, recovery or watchdog regression.

Keep all electrical protections unchanged. The four subsequent H2H faults from P38 mean solo-speed qualification alone cannot establish race reliability.

---

# 11. My decision for today's final

I would send the following priorities to the other two PCs.

**Lab PC**

1. Establish a clean #53 baseline with the newly updated diagnostics and shadow grip guard.
2. Verify #55's actual interventions, including the close S1 and straight passages identified above.
3. Run the new trained challenger if ready.
4. Spend the remaining speed-rule opportunity on the small S2 test.
5. Test the loop-entry trim only if the wide s34 excursion recurs.
6. Finish with the exact race configuration over five uninterrupted laps and its recovery checks.

**5090**

1. Prioritize a consistent **4.00 s hairpin + S**.
2. Give the second optimization effort to the connected loop and final reversal.
3. Aim for **5.90 s from s16.9 to the next s4.8** under the measured sustained grip limits.
4. Treat approximately **3.78 + 5.80 = 9.58** as the aggressive research target, subject to the actual wall, steering and braking constraints.

My qualification numbers would be:

| Level | Hairpin + S | Connected remainder | Flying lap |
|---|---:|---:|---:|
| First useful milestone | 4.00 | 5.97 | **9.97** |
| Consistency target | 3.95 | 5.895 | **9.845** |
| Strong challenger | 3.90 | 5.85 | **9.75** |
| Aggressive best-lap target | 3.78 | 5.80 | **9.58** |

**The best immediate opportunity is to prevent the 0024 F3/F4 deterioration. The strongest genuinely new speed opportunity outside the hairpin is to shorten the loop apex trajectory at s33–36.**

If the team achieves both without sacrificing reliability, a flying average in the 9s becomes credible. The next car data should determine whether the more aggressive 9.58 target remains worth pursuing before the configuration freeze.