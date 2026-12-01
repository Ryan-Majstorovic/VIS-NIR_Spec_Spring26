"""Project normalized intensities onto a logarithmic plot without changing marker values."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from math import isfinite, log10

import numpy as np


def intensity_label(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


@dataclass(frozen=True, slots=True)
class LogSpectrumScale:
    low: int
    high: int

    @classmethod
    def from_preferences(cls, decades: int, focus: int | None):
        if focus is None:
            return cls(-decades, 0)
        focus = min(focus, decades - 1)
        return cls(-focus - 1, -focus)

    def ticks(self) -> tuple[tuple[float, str], ...]:
        span = self.high - self.low
        if span == 1:
            return tuple((log10(multiplier), intensity_label(multiplier * 10.0**self.low))
                         for multiplier in (1, 2, 5, 10))
        return tuple(((exponent - self.low) / span, intensity_label(10.0**exponent))
                     for exponent in range(self.low, self.high + 1))

    def marker_fraction(self, value: float) -> float | None:
        if not isfinite(value) or not 10.0**self.low <= value <= 10.0**self.high:
            return None
        return (log10(value) - self.low) / (self.high - self.low)

    def visible_segments(
        self, pixels: Sequence[int], values: Sequence[float],
    ) -> Iterator[list[tuple[float, float]]]:
        with np.errstate(divide="ignore", invalid="ignore"):
            fractions = (np.log10(values) - self.low) / (self.high - self.low)

        previous = None
        points: list[tuple[float, float]] = []
        for pixel, fraction in zip(pixels, fractions.tolist(), strict=True):
            if not isfinite(fraction):
                if points:
                    yield points
                    points = []
                previous = None
                continue
            if previous is not None:
                prev_x, prev_y = previous
                if max(prev_y, fraction) >= 0 and min(prev_y, fraction) <= 1:
                    start = min(max(prev_y, 0.0), 1.0)
                    end = min(max(fraction, 0.0), 1.0)
                    if not points:
                        start_x = prev_x if start == prev_y else (
                            prev_x + (pixel - prev_x) * (start - prev_y) / (fraction - prev_y)
                        )
                        points.append((start_x, start))
                    end_x = pixel if end == fraction else (
                        prev_x + (pixel - prev_x) * (end - prev_y) / (fraction - prev_y)
                    )
                    points.append((end_x, end))
                    if end != fraction:
                        yield points
                        points = []
            previous = (pixel, fraction)
        if points:
            yield points
