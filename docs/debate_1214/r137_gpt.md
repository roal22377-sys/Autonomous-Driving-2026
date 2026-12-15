**Round 137 — Recommended edits**

- **Keep `_ng` for 1–3**, per user preference. First VESC fault → abort immediately, switch all remaining runs to guarded equivalents. The 161 result doesn’t establish 407 reliability.
- **Order:** 1 → 2 → 1 → 2 → 4 → 5 → 3a → 3b. Put the highest-risk experiment last.
- **3a:** Use existing `_ngm_f09.yaml` (0.90), three laps. Verify clean loop exits and floor activation.
- **3b:** `_ngm_f095.yaml` (0.95), one exploratory lap, then four more only if clean. Abort on outward drift or contact. Skip 1.00 entirely.
- **4:** Add a same-session `finL_vg` baseline before `finL95_vg` to isolate line effects.
- **5:** Keep shadow only. Require ~30 Hz and zero false detections. Defer active H2H until sub-2.5 m/s steering is resolved.

Compare median clean laps and section times.