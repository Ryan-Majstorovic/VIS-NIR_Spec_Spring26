"""Assemble compatible detector frames for the live display."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from backend.models.frames import BinaryFramePacket


@dataclass(slots=True)
class DisplayGroup:
    last_packet: BinaryFramePacket
    count: int
    sums: np.ndarray | None
    adc_clipped: bool

    def mean(self) -> np.ndarray | None:
        return None if self.sums is None else self.sums / self.count


class LiveAverager:
    def __init__(self, factor: int, adc_bits: int) -> None:
        self.factor = factor
        self.adc_max = (1 << adc_bits) - 1
        self.ready: DisplayGroup | None = None
        self._sum = np.empty(0, dtype=np.uint32)
        self._ready_sum = np.empty(0, dtype=np.uint32)
        self._previous_id: int | None = None
        self._geometry: tuple[int, int, int, int | None, int | None] | None = None
        self._count = 0
        self._clipped = False

    def reset(self) -> None:
        self.ready = None
        self._previous_id = None
        self._geometry = None
        self._count = 0
        self._clipped = False

    def accept(self, packet: BinaryFramePacket) -> None:
        start = packet.effective_start
        end = start + packet.effective_count
        if packet.flags & 2 or not 0 <= start < end <= len(packet.adc_counts) == packet.sample_count:
            self.reset()
            return

        geometry = (packet.sample_count, start, end, packet.integration_us, packet.timing_profile_id)
        consecutive = self._previous_id is not None and ((packet.frame_counter - self._previous_id) & 0xFFFFFFFF) == 1
        if not consecutive or geometry != self._geometry:
            self.reset()
        self._previous_id = packet.frame_counter
        self._geometry = geometry

        active = packet.adc_counts[start:end]
        clipped = bool(active.min() == 0 or active.max() == self.adc_max)
        if self.factor == 1:
            self._complete(packet, None, clipped)
            return

        if self._sum.size != packet.sample_count:
            self._sum = np.empty(packet.sample_count, dtype=np.uint32)
            self._ready_sum = np.empty_like(self._sum)
        if self._count == 0:
            self._sum[:] = packet.adc_counts
            self._clipped = clipped
        else:
            np.add(self._sum, packet.adc_counts, out=self._sum)
            self._clipped |= clipped
        self._count += 1

        if self._count == self.factor:
            self._sum, self._ready_sum = self._ready_sum, self._sum
            self._complete(packet, self._ready_sum, self._clipped)
            self._count = 0
            self._clipped = False

    def _complete(self, packet: BinaryFramePacket, sums: np.ndarray | None, clipped: bool) -> None:
        # Keep a real clipping event visible even when its display group is superseded.
        clipped = clipped or (self.ready is not None and self.ready.adc_clipped)
        self.ready = DisplayGroup(packet, self.factor, sums, clipped)
