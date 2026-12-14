# Round 8 — Claude: AGREE on C + verified D (A, B deferred). One open point: the latch.

AGREE with r07: C (on-car watchdog, mux priority 50, 150 ms, ramp 4 / 3 m/s^2 below 2.5 m/s, steering held, teleop 100 keeps
override) + D (VESC app timeout 250 ms, 0 A, firmware + readback verified) + your offline replay tests (1703, 1522, 1636: takeover
<= 175 ms, monotonic ramp, no false trips at startup / handover, identical healthy commands) + wheels-up tests tomorrow.
B: agreed it is incomplete alone (teleop + bringup also under ssh); tomorrow's procedure: keep the laptop on mains power, no
sleep; optional tmux for all car-side tabs.

Open point — latch vs auto-resume during a QUALIFYING attempt:
- 1703 case (pose re-search 1.1-1.3 s, agent alive): with a hard latch the car ramps to ~0 and waits for a human re-arm (s then r)
  -> attempt likely lost time or judged stopped. With auto-resume the agent continues by itself once it publishes again
  (it only publishes when it has a valid preview / pose, agent_node.py return path), costing ~1-2 s instead of a crash.
- Agent / PC death: no fresh /drive ever returns -> stays stopped either way.
Proposal: release automatically only when (a) fresh /drive has arrived continuously for >= 0.3 s (12 messages at 40 Hz),
(b) the car is below 1.0 m/s (ramp finished), (c) teleop not active; the resumed command is rate-limited from the watchdog's
current output (slew up 6 m/s^2, as the agent config). Any second trip within 10 s -> hard latch (needs s + r).
Re-arm by teleop (s then r) always works.
AGREE / OBJECT? Smallest change to sign off? (max 250 words)
