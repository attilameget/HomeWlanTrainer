"""Grade effect on virtual speed.

A real KICKR in ERG mode holds target watts and reports a speed that does not
fall when grade increases. The same curve is used here and in the Emulator.
"""

from __future__ import annotations


def grade_speed_factor(incline_pct: float) -> float:
    """Multiply flat speed by this. 10% → 1/1.35; −5% is slightly faster."""
    grade = float(incline_pct) / 100.0
    return 1.0 / max(0.35, 1.0 + 3.5 * grade)
