"""Cutoff-only scoring over normalized observations. No fitting or truth access."""

from statistics import median

ARMS = ("reference", "calibrated", "temporal", "hybrid")


def signals(view, cut):
    values = view["values"]
    if not 0 <= cut < len(values):
        raise ValueError("cut outside observations")
    result = []
    for i in range(6):
        rows = [
            values[t][i]
            for t in range(max(0, cut - 2), cut + 1)
            if t + view["lag"][t][i] <= cut
        ]
        strengths = []
        for channel in range(3):
            seen = [row[channel] for row in rows if row[channel] is not None]
            if len(seen) >= 2:
                strengths.append(abs(median(seen)))
        result.append(max(strengths, default=0))
    return result


def features(view, cut=11):
    history = [signals(view, t) for t in range(cut + 1)]
    first = next((i for i, v in enumerate(history) if max(v) >= 3), None)
    current = history[-1]
    onsets = []
    scores = []
    for i in range(6):
        seq = [row[i] for row in history]
        onset = next(
            (t for t in range(1, len(seq)) if min(seq[t - 1 : t + 1]) >= 2.5), cut + 1
        )
        onsets.append(onset)
        persistence = sum(x >= 2.5 for x in seq[-6:]) / 6
        scores.append(
            0.55 * min(current[i], 7) + 0.45 * median(seq[-5:]) + 1.5 * persistence
        )
    topology = scores.copy()
    for src, dst in view["edges"]:
        if onsets[src] < onsets[dst] <= cut and current[src] >= 2.5:
            topology[src] += 1.4
            topology[dst] -= 1.4
    return first, {
        "reference": current,
        "calibrated": current,
        "temporal": scores,
        "hybrid": topology,
    }


def order(scores):
    ranked = sorted(range(6), key=lambda i: (-scores[i], i))
    strength = scores[ranked[0]]
    margin = strength - scores[ranked[1]]
    bucket = 3 * sum(strength >= t for t in (3, 4.5, 6)) + sum(
        margin >= t for t in (0.65, 1.75)
    )
    return ranked, strength, margin, bucket


def predict(arm, scores, calibration, threshold):
    ranked, strength, margin, bucket = order(scores)
    confidence = None if arm == "reference" else calibration[bucket]
    release = (
        strength >= 3 and margin >= 1
        if confidence is None
        else strength >= 3 and margin > 0 and confidence >= threshold
    )
    return {"ranking": ranked, "released": release, "confidence": confidence}
