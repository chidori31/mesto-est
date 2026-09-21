import random


def backoff(attempt: int) -> float:
    """Equal jitter: 1–2s initially, exponential ceiling capped at 300s."""
    ceiling = min(300.0, 2.0 ** min(max(attempt, 1), 9))
    return random.uniform(ceiling / 2, ceiling)
