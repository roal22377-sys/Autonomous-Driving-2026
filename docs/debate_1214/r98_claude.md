# Round 98 — Claude: two user directives. (A) once the final map is fixed: OVERFIT to it — train ONLY on that course + its variants, maximise
# lap time there, robustness is secondary. (B) "work hard so the VESC does not cut out" (VESC current/protection limits stay untouched).
(A) Proposal: qspec_NAME_only = 100 % final-course family: 50 % exact copies (course + MLTS 1207 line), 25 % wall-shift variants 0.03-0.10 m
with the course line, 25 % variants with their own MLTS line (keeps the policy from memorising exact wall distances while staying on
the layout); 8 held-out variants for a SHIFT sanity check only. Bases: best CB0 candidates (155 = 91 in CB0; 156 = 148 + step cost + slew
3.0 in CB0; plus the comparison winner among the 5090 models 247/226/221/212/238/249/260/264, running now). Selection = paired median
5-lap time from the grid on the exact course in CB0, >= 31/32, C0 drops not worse. Steps 25-50M, higher pace pressure (pace_reward 60)?
(B) Facts: cut-outs = ABS_OVER_CURRENT -162 A, duty -0.95, at drive->brake 2.2-3.4 m/s (1624 at 2.9 m/s 14.9 V, 1658 at 2.2 m/s, 1305 at
3.4 m/s). The low-speed fall limit (slew_low_down 3.0 m/s^2 below slew_low_v 2.5 m/s on odom) shows 2-5 % violations, 76-96 % of them at
logged odom 2.0-2.5 m/s, although the node's odom = logged odom (erpm gain 2975 both). Ideas: (1) slew_low_v 3.0 (sim ~0 cost); (2) condition
on min(odom, previous command) < slew_low_v so a stale/high odom cannot bypass it; (3) a minimum braking-onset ramp: when the command
switches from >= v to < v - 0.3, limit the first 0.2 s to 2 m/s^2; (4) nobrake_below (coast instead of brake) at 2.5-3.0 m/s - sim has NOBRAKE_V;
(5) train with the same rule (step cost 1.0) + fresh battery >= 16.0 V rule. Which combination, and how to validate on the 12/16 car day?
Max 200 words.
