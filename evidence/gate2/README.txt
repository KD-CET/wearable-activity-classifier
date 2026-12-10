Gate 2 PoC runs on the prototype, Dec 10, 2026 (one wearer: K. Dialogo)
Watch + thigh unit (battery), firmware tag gate1, phone hotspot for Wi-Fi.
Script per run: sit 2 min, walk 2 min, run 2 min (forward), indoors. Files copied from the watch SD card /fusion/.
  run 1  S0016  16:55-17:01  walking interrupted ~10 s to re-tighten the strap
  run 2  S0002  17:18-17:25
  (attempt 17:33-17:39: no file; SD card had been removed while the watch was on)
  run 3  S0005  17:51-17:57
Scored with training/score_gate2_runs.py (aligned at the stand-up seen in the thigh tilt;
10 s after / 5 s before each change not scored). Output: gate2_prototype_runs_*.
Threshold (REQ-AC-02, REQ-AC-09): fused error <= 15 % every run; mean fused < mean wrist.
