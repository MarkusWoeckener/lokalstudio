"""Move the fitted eyelid rims onto a shared seam while retaining the depth of each lid."""
import numpy as np


def _smooth(weight):
    weight = np.clip(weight, 0, 1)
    return weight * weight * (3 - 2 * weight)


def blink_field(neutral):
    lids = []
    for name in ("Eye L - rim", "Eye R - rim"):
        ring = neutral["points"][neutral["rings"][name]]
        split = int(ring[:, 0].argmax())
        upper = ring[:split+1]
        lower = np.concatenate((ring[:1], ring[:split-1:-1]))
        left, right = ring[0], ring[split]
        width = right[0] - left[0]
        if width <= 0 or min(len(upper), len(lower)) < 3:
            raise ValueError(f"{name} needs distinct upper and lower lid arcs.")
        chord = (right - left) / width
        residual = ring - (left + (ring[:, :1] - left[0]) * chord)
        height = np.ptp(residual[:, 2])
        bow = np.array([0, 1.5 * residual[:, 1].mean(), residual[:, 2].min() + .35 * height])
        lids.append((upper[np.argsort(upper[:, 0])], lower[np.argsort(lower[:, 0])],
                     left, right, width, chord, bow))

    def close(points):
        x, y, z = points.T
        posed = points.copy()
        for upper, lower, left, right, width, chord, bow in lids:
            station = np.clip((x - left[0]) / width, 0, 1)
            arc = 4 * station * (1 - station)
            seam = left + (width * station[:, None]) * chord + arc[:, None] * bow
            upper_z = np.interp(x, upper[:, 0], upper[:, 2])
            lower_z = np.interp(x, lower[:, 0], lower[:, 2])
            fraction = np.clip((z - lower_z) / np.maximum(upper_z - lower_z, width * .0001), 0, 1)
            upper_y = np.interp(x, upper[:, 0], upper[:, 1])
            lower_y = np.interp(x, lower[:, 0], lower[:, 1])
            rim_depth = lower_y + fraction * (upper_y - lower_y)
            outside = np.maximum(0, np.maximum(lower_z - z, z - upper_z))
            weight = _smooth(1 - outside / (.34 * width)) * _smooth((.92 - abs(y - seam[:, 1]) / width) / .4)
            # Move the skin above and below the rim with its lid. Shear the
            # individual depths onto the seam so the corrected folds retain volume.
            travel = np.clip(z - seam[:, 2], lower_z - seam[:, 2], upper_z - seam[:, 2])
            posed[:, 2] -= .99 * weight * travel
            roll = np.clip((z - upper_z - .04 * width) / (.25 * width), 0, 1)
            bulge = width * .045 * arc * (4 * roll * (1 - roll)) ** 2
            posed[:, 1] += weight * (seam[:, 1] - rim_depth - bulge)
        return posed

    return close
