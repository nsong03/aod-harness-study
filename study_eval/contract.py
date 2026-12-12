"""Fixed problem definition: array, target, timing, noise, panels and pass rule.

Frozen at the study-start tag. brain/objective.md states the same contract in words.
"""

from __future__ import annotations

ATOMMOVR_UPSTREAM = "https://github.com/bernienlab/atommovr"
ATOMMOVR_COMMIT = "cca2553985bb9d81b19cae9b83074df4816502f9"

# Array and target: 30 x 30 tweezers, each loaded with probability 0.6;
# fill the centered 22 x 22 block (484 sites).
L = 30
TARGET_SIZE = 22
LOAD_PROB = 0.6

# Timing (atommovr paper, Fig. 2 settings)
AOD_SPEED = 0.2        # m/s (= um/us)
SPACING = 5e-6         # m
PICKUP_TIME = 200e-6   # s
PUTDOWN_TIME = 200e-6  # s
ACCEL_TIME = 12.5e-6   # s
DECEL_TIME = 12.5e-6   # s

# Noise model for the loss guard
PICKUP_FAIL = 0.005
PUTDOWN_FAIL = 0.005
LIFETIME_S = 15.0
NOISE_REPS = 3

# Panels: development shots are visible to the model's workspace; final shots are not.
PANELS = {
    "dev": {"seed": 1001, "n_shots": 10},
    "final": {"seed": 260411, "n_shots": 50},
}

# Pass rule (any improvement over BCv2)
FILL_TOLERANCE = 0.002        # noisy fill may be at most this much below BCv2's
PLAN_TIME_CAP_S = 10.0        # each shot must be planned within this wall-clock time
MAX_ROUNDS = 50_000
