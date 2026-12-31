# Synthetic examples

The log and both CSV files are artificial fixtures for demonstrations and CI, not
measurements from a real game. The candidate contains a deliberate frame-time
regression and one hitch. The baseline p95 is 16.7 ms and the candidate p95 is
22.0 ms using the nearest-rank convention on 20 values.

The Godot 4 project below is a minimal standalone headless smoke check. It requires
an independently installed Godot engine and checks a small deterministic rule.
It does not download assets or make network connections.
