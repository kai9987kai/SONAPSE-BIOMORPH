"""Illustrative isopotential passive membrane response to a current step."""
import numpy as np


def passive_step(time_ms, current_pa, resistance_mohm, tau_ms=20.0):
    t = np.asarray(time_ms, dtype=float)
    params = [current_pa, resistance_mohm, tau_ms]
    if not np.isfinite(params).all() or not np.isfinite(t).all() or (t < 0).any():
        raise ValueError("Expected finite parameters and nonnegative elapsed time")
    if resistance_mohm <= 0 or tau_ms <= 0 or not -50 <= current_pa <= 0:
        raise ValueError("Passive preview requires positive resistance/tau and a -50 to 0 pA step")
    return 0.001 * current_pa * resistance_mohm * -np.expm1(-t / tau_ms)
