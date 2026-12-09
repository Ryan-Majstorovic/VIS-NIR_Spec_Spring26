from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal, TypeAlias

import numpy as np
from pydantic import BaseModel, Field


def utc_now() -> datetime:
    """Purpose: return the current UTC time. Rationale: timestamp helpers should stay consistent across models."""
    return datetime.now(timezone.utc)


class BannerPacket(BaseModel):
    """Purpose: store a firmware banner line. Rationale: startup messages are useful but different from frame data."""
    kind: Literal["banner"] = "banner"
    text: str
    timestamp: datetime = Field(default_factory=utc_now)


class TextLinePacket(BaseModel):
    """Purpose: store a generic text line from the device. Rationale: not every incoming line is a structured banner or frame."""
    kind: Literal["text"] = "text"
    text: str
    timestamp: datetime = Field(default_factory=utc_now)


class FramePacket(BaseModel):
    """Purpose: represent one parsed incoming device frame. Rationale: packet parsing should produce a clean structured object."""
    kind: Literal["frame"] = "frame"
    frame_counter: int
    sample_count: int
    effective_start: int
    effective_count: int
    flags: int
    integration_us: int | None = None
    timing_profile_id: int | None = None
    adc_counts: list[int]
    timestamp: datetime = Field(default_factory=utc_now)


@dataclass(slots=True)
class BinaryFramePacket:
    """Purpose: carry one parsed binary CCD frame without per-pixel Python objects. Rationale: full-rate recording should consume NumPy arrays directly."""
    frame_counter: int
    sample_count: int
    effective_start: int
    effective_count: int
    flags: int
    adc_counts: np.ndarray
    timestamp_ns: int
    integration_us: int | None = None
    timing_profile_id: int | None = None
    kind: Literal["frame"] = "frame"
    timestamp: datetime = field(default_factory=utc_now)


DevicePacket: TypeAlias = BannerPacket | TextLinePacket | FramePacket | BinaryFramePacket


class SpectrumFrame(BaseModel, frozen=True):
    """Purpose: represent a frame inside the app. Rationale: the UI and exporters need a stable higher-level frame model."""
    frame_id: int
    timestamp: datetime = Field(default_factory=utc_now)
    timestamp_ns: int | None = None
    source: str = "usb_binary_frame"
    expected_sample_count: int = 3694
    effective_start_index: int = 32
    effective_sample_count: int = 3648
    frame_flags: int = 0
    integration_us: int | None = None
    timing_profile_id: int | None = None
    reference_status: str = "Reference not assessed"
    reference_shifted: bool = False
    near_saturation: bool = False
    adc_clipped: bool = False
    dark_calibration_applied: bool = False
    sample_indices: tuple[int, ...] = ()
    adc_counts: tuple[int, ...] = ()
    averaging: int = 1
    mean_adc_counts: tuple[float, ...] | None = None
    live_display_counts: tuple[float, ...] = ()
    spectrogram_row: tuple[float, ...] = ()
    dark_reference_count: float | None = None
    volts: tuple[float, ...] = ()
    wavelengths_nm: tuple[float, ...] = ()
    processed_intensity: tuple[float, ...] = ()
    notes: str | None = None


class SpectrogramHistoryFrame(BaseModel, frozen=True):
    """Purpose: represent one compact spectrogram-history row. Rationale: the rolling heatmap needs longer time coverage than the full export buffer can hold affordably."""
    frame_id: int
    timestamp: datetime = Field(default_factory=utc_now)
    spectrogram_row: tuple[float, ...] = ()
