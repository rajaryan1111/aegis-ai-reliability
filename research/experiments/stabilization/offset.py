"""Estimate historical common offsets without modifying input or imputation."""

from statistics import median


def adjust(view):
    offsets = []
    for k in range(3):
        bases = []
        for i in range(6):
            observed = [
                view["values"][t][i][k]
                for t in range(4)
                if t + view["lag"][t][i] <= 11 and view["values"][t][i][k] is not None
            ]
            if len(observed) >= 3:
                bases.append(median(observed))
        center = median(bases) if len(bases) >= 5 else 0.0
        agreed = sum(x * center > 0 for x in bases) >= 4
        offsets.append(center if abs(center) >= 0.75 and agreed else 0.0)
    values = [
        [
            [None if x is None else x - offsets[k] for k, x in enumerate(service)]
            for service in row
        ]
        for row in view["values"]
    ]
    return {**view, "values": values}
