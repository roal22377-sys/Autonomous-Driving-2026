**AGREE.** Start at **35% of the real family** for Qualify1213 and its variants combined. That’s **15.75% of all episodes**. Keep every other track family and the existing completion gates.

I’d change one thing in **SHIFT**. Move the walls for simulated LiDAR and collisions, but give the policy the original Qualify1213 race-line preview. A barrier can move between attempts while localization stays above the 95% remapping threshold. Recomputing the line for each variant gives the policy a correction it may never receive on the car. [Variant generator](/home/daehyeok/projects/ad_carnext/tools/real_variants.py:12) · [Round 14](/home/daehyeok/projects/ad_carnext/docs/debate_1214/r14_claude.md)

Run the specialist, model 91, and the non-specialist leader on the same four seeds per held-out variant. Compare five-lap finish counts across all 32 trials, then compare paired five-lap times on common finishes.

For qualifying, use the leader to bank a finish. Once that score is secured, use a remaining attempt for the specialist if the morning car test shows a faster standing-start five-lap total. [Qualifying rules](/home/daehyeok/projects/ad_carnext/docs/debate_1214/00_brief.md)