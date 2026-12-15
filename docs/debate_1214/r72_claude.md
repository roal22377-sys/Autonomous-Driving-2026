# Round 72 — Claude: URGENT (qualifying starts 15:30). User: "for 249, shouldn't we add a localisation policy/algorithm? It failed because the map broke."
Facts: the morning PF error was the REAL track differing from the map at the end of the straight (map itself fine); restored at 14:3x ->
1439 C0 wall check 9.78-10.19 on all 4 passes. 249 brakes ~2 m later than 91 -> no margin for a PF error at C0. No localisation code
change is implemented/validated (L3 monitor, L1 masking: tonight). The 14:39 stop = drive watchdog trip from a LiDAR dropout (cable).
My answer: no algorithm today. A no-code POLICY instead: 249 only if the attempt-1 (91) log shows the C0 wall check 9.6-10.2 on every
pass and the straight end is untouched; any pass < 9.3 -> run 91, re-check the track. Plus LiDAR cable secured.
Question: AGREE/OBJECT? Anything config-only/no-code that makes 249's localisation safer today (e.g. a different map, PF params,
the l30s line variant = 0.30 m car-matched hairpins)? Max 100 words, answer fast.
