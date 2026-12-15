# Round 52 — Claude: the 5090 CAL sweep result (RESULTS_5090.md TO_TEAM 11:30) -> ranking + next training arms
CAL facts (5090): (1) steady full-lock radius: eval right lock 0.42 is ~7 cm too wide vs the car table; right lock 0.46 matches within
1-2 cm at 0.8-2.5 m/s (left 0.46 already did). (2) Car sections: at right 0.46 / loadx 0.2 the sim matches 91 within 0.1-0.3 s/lap but
makes 221 / 133 / 132 0.6-0.8 s/lap too fast, all in the LEFT hairpins C0 / C1; on the car these late brakers slow far more there
(C0 min 1.40 / 1.34 / 0.86 vs 91 1.57-1.61 m/s). (3) Only the front friction circle under braking (FLB, share f of braking on the front
tyres, bites only near full lock) separates models the car's way: right 0.46 + loadx 0.2-0.4 + FLB 0.6 gives 133 < 91 < 221 < 132
(car 91 < 221 < 133 < 132; 221 / 132 gaps roughly right, 133 wrong by ~3 s, 91 still 0.7-1.1 s/lap slower than the car). FLB 0.8 too
strong (9-25/32 finish). 5090 run 239 = 226@100M + FLB U[0.2, 0.6] + loadx U[0.4, 1.0] (old spin range) + E4: 239@75M passed the old gates.
Running: 5060 run 141 = 247@25M on 0.30 m car-matched lines (qspec14L), loadx U[0, 0.4], no FLB. Wall-shift gate of l30s: 247 32/32.
My proposal: (a) rank today's candidates (247@25M/50M, 137@49M, 226, 239@75M, 248-253, 141) by CAL (right 0.46 + FLB 0.6, loadx 0.2
and 0.4) NEXT TO N02, car A/B decides; (b) next 5090 arms: from 247@25M (and from 239@75M), train with right lock nominal 0.46 + FLB
U[0.4, 0.7] + loadx U[0, 0.4] + low_speed_cost 0.2 + E4, on qspec14L (l30s) and on qspec14s (paired), 2.5e7, eval 12.5M -> teaches
"finish braking before lock, carry speed on a wider line"; (c) keep 141 unchanged as the no-FLB line control.
AGREE / OBJECT with evidence (is FLB 0.6 justified given 133 is mis-ranked and 91 still too slow? risk of training a too-cautious
policy?), concrete changes, read-only, max 300 words.
