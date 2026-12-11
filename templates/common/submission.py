"""Entry point used by the scorer.

The scorer imports this file from the repository root and calls get_algorithm()
once, then calls .get_moves(atom_array) once per test shot. Only the returned
move set is scored (see TASK.md).

Starting point: the repository's existing Balance & Compact algorithm (BCv2).
"""

from atommovr.algorithms import BCv2


def get_algorithm():
    return BCv2()
