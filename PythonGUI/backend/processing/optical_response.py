"""Import independently sampled optical components and evaluate their combined response."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from io import StringIO

import numpy as np

from backend.models.config import CalibrationConfig, ComponentCsv, OpticalComponent, has_saved_wavelength_mapping


def detect_layout(text: str) -> tuple[str, int]:
    """Prefer a wavelength heading over vendor preambles; zero means no header."""
    for i, line in enumerate(text.splitlines(), 1):
        if any(key in line.casefold() for key in ("wave", "lambda", "λ")):
            delimiter = max((",", ";", "\t"), key=line.count)
            if delimiter in line:
                return delimiter, i
    lines = [line for line in text.splitlines() if line.strip()]
    line = lines[0] if lines else ""
    delimiter = max((",", ";", "\t"), key=line.count)
    try:
        float(line.split(delimiter)[0])
    except ValueError:
        return delimiter, 1
    return delimiter, 0


def csv_rows(text: str, delimiter: str, header_row: int):
    if header_row < 0:
        raise ValueError("Header row must be zero or positive.")
    lines = text.lstrip("\ufeff").splitlines(keepends=True)
    reader = csv.reader(StringIO("".join(lines[max(0, header_row - 1):])), delimiter=delimiter, strict=True)
    try:
        rows = [row for row in reader if any(value.strip() for value in row)]
    except csv.Error as exc:
        raise ValueError(f"Invalid CSV: {exc}") from exc
    if not rows:
        raise ValueError("Choose a CSV or paste wavelength and response data.")
    headings = rows.pop(0) if header_row else [""] * len(rows[0])
    return [s.strip() or f"Column {i}" for i, s in enumerate(headings, 1)], rows


def import_component(text: str, *, name: str, source: str, delimiter: str, header_row: int,
                     wavelength_column: int, response_column: int, unit: str, scale: str,
                     probe: bool = False, reference_nm: float | None = None) -> OpticalComponent:
    if not name.strip():
        raise ValueError("Enter a component name.")
    if wavelength_column == response_column or min(wavelength_column, response_column) < 0:
        raise ValueError("Select two different columns.")
    if unit not in ("nm", "µm") or scale not in ("Relative", "Percent", "Fraction"):
        raise ValueError("Choose wavelength and response units.")
    _, rows = csv_rows(text, delimiter, header_row)
    points = []
    for index, row in enumerate(rows, 1):
        try:
            wavelength = Decimal(row[wavelength_column].strip())
            wavelength_nm = float(wavelength * (1000 if unit == "µm" else 1))
            response = row[response_column].strip()
            if scale == "Percent":
                response = response.removesuffix("%").strip()
            value = float(response)
        except (IndexError, ValueError, ArithmeticError) as exc:
            raise ValueError(f"Check the selected columns and units in data row {index}.") from exc
        fraction = value / (100 if scale == "Percent" else 1)
        if scale != "Relative" and fraction > 1:
            raise ValueError(f"Efficiency exceeds 100% in data row {index}. Check the response scale.")
        points.append((wavelength_nm, fraction))
    csv_input = ComponentCsv(text=text, delimiter=delimiter, header_row=header_row, unit=unit,
                             wavelength_column=wavelength_column, response_column=response_column)
    return OpticalComponent(name=name.strip(), source=source, points=points, probe=probe, csv_input=csv_input,
                            scale=scale, reference_nm=reference_nm if scale == "Relative" else None)


@lru_cache(maxsize=32)
def _pchip_coefficients(points):
    x, y = np.asarray(points, dtype=float).T
    h = np.diff(x)
    slopes = np.diff(y) / h
    if len(slopes) == 1:
        return x, y, np.repeat(slopes, 2)
    derivatives = np.zeros_like(y)
    same_direction = (np.sign(slopes[:-1]) == np.sign(slopes[1:])) & (slopes[:-1] != 0)
    w1, w2 = 2*h[1:] + h[:-1], h[1:] + 2*h[:-1]
    idx = np.flatnonzero(same_direction)
    derivatives[idx+1] = (w1[idx]+w2[idx]) / (w1[idx]/slopes[idx] + w2[idx]/slopes[idx+1])

    def endpoint(h0, h1, d0, d1):
        value = ((2*h0 + h1)*d0 - h0*d1) / (h0+h1)
        if np.sign(value) != np.sign(d0):
            return 0.
        if np.sign(d0) != np.sign(d1) and abs(value) > 3*abs(d0):
            return 3*d0
        return value

    derivatives[0] = endpoint(h[0], h[1], slopes[0], slopes[1])
    derivatives[-1] = endpoint(h[-1], h[-2], slopes[-1], slopes[-2])
    return x, y, derivatives


def interpolate(component: OpticalComponent, wavelengths: np.ndarray) -> np.ndarray:
    x, y, m = _pchip_coefficients(component.points)
    # A fitted polynomial can round an endpoint a few ulps beyond the CSV.
    wavelengths = np.where(np.abs(wavelengths-x[0]) <= 4*np.spacing(x[0]), x[0], wavelengths)
    wavelengths = np.where(np.abs(wavelengths-x[-1]) <= 4*np.spacing(x[-1]), x[-1], wavelengths)
    if len(x) == 2:
        return np.interp(wavelengths, x, y, left=np.nan, right=np.nan)
    result = np.full(wavelengths.shape, np.nan)
    inside = (x[0] <= wavelengths) & (wavelengths <= x[-1])
    w = wavelengths[inside]
    i = np.clip(np.searchsorted(x, w) - 1, 0, len(x)-2)
    width = x[i+1] - x[i]
    t = (w-x[i]) / width
    u = 1-t
    result[inside] = u*u*((1+2*t)*y[i]+t*width*m[i]) + t*t*((3-2*t)*y[i+1]-u*width*m[i+1])
    return result


@dataclass
class PixelResponse:
    relative: np.ndarray
    factors: np.ndarray
    covered: np.ndarray
    valid_reference: bool


def pixel_response(config: CalibrationConfig, wavelengths, minimum_response: float) -> PixelResponse:
    """Unity is the applied gain wherever component correction is unavailable."""
    w = np.asarray(wavelengths, dtype=float)
    factors = np.ones_like(w)
    relative = np.ones_like(w)
    covered = np.ones_like(w, dtype=bool)
    if not config.apply_wavelength_mapping or not has_saved_wavelength_mapping(config):
        return PixelResponse(np.full_like(w, np.nan), factors, ~covered, False)
    reference = config.quantum_efficiency_normalization_wavelength_nm
    valid_reference = True
    for component in config.optical_components:
        if not component.enabled:
            continue
        if component.scale != "Relative":
            values = interpolate(component, w)
            covered &= np.isfinite(values)
            relative *= values
            continue
        anchor = component.reference_nm or reference
        values = interpolate(component, np.append(w, anchor if anchor is not None else np.nan))
        covered &= np.isfinite(values[:-1])
        if not np.isfinite(values[-1]) or values[-1] <= 0:
            valid_reference = False
        else:
            relative *= values[:-1] / values[-1]
    if not valid_reference:
        relative.fill(np.nan)
    elif config.apply_quantum_efficiency_correction:
        factors[covered] = 1 / np.maximum(relative[covered], minimum_response)
    return PixelResponse(relative, factors, covered, valid_reference)
