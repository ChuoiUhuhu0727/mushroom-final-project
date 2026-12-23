"""Predict when the next misting starts. find_period/predict_next come from LAB4.

Change from LAB4: the tolerance grows with the interval length. LAB4 timers were
exact, but misting intervals last minutes and move by a few seconds each time.
"""
MIN_EVENTS = 4                # mistings needed before the first prediction


def find_period(intervals, max_lag=10, tolerance=0.05):
    """Return (p, error): the lag p at which the intervals repeat best."""
    best_p, best_err = 1, float("inf")
    for p in range(1, min(max_lag, len(intervals) // 2) + 1):
        diffs = [abs(intervals[i] - intervals[i - p])
                 for i in range(p, len(intervals))]
        err = sum(diffs) / len(diffs)
        if err < best_err - tolerance:   # a longer period must be clearly better
            best_p, best_err = p, err
    return best_p, best_err


def predict_next(timestamps):
    """Return (predicted timestamp of the next event, method used)."""
    intervals = [b - a for a, b in zip(timestamps, timestamps[1:])]
    if not intervals:
        raise ValueError("need at least 2 timestamps")
    mean = sum(intervals) / len(intervals)
    period, err = find_period(intervals, tolerance=max(0.05, 0.02 * mean))
    if err < max(1.0, 0.1 * mean):       # the pattern repeats: use it
        return timestamps[-1] + intervals[-period], f"period of {period} intervals"
    last = intervals[-5:]                # no pattern found: moving average
    return timestamps[-1] + sum(last) / len(last), "moving average"
