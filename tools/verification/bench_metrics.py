"""Evaluate C2, C4, C5 and C6 from a JSON observation record (see the software verification plan)."""
import argparse
from datetime import date
import json
from pathlib import Path
from zipfile import is_zipfile

import numpy as np


def vector(values, minimum=1):
    data = np.asarray(values, dtype=float)
    if data.ndim != 1 or len(data) < minimum or not np.isfinite(data).all():
        raise ValueError("Expected a finite, nonempty data vector of sufficient length.")
    return data


def wavelength_error(prototype_nm, reference_nm):
    measured, reference = vector([prototype_nm, reference_nm])
    error = float(measured - reference)
    return {"error_nm": error, "passed": abs(error) <= 2}


def dark_improvement(raw_counts, corrected_counts):
    # Each call scores the aligned effective pixels from one covered exposure.
    raw, corrected = vector(raw_counts), vector(corrected_counts)
    if raw.shape != corrected.shape:
        raise ValueError("Raw and corrected counts must have matching effective pixels.")
    raw_rms, corrected_rms = (float(np.sqrt(np.mean(x ** 2))) for x in (raw, corrected))
    if raw_rms == 0:
        raise ValueError("A zero raw RMS gives an undefined improvement.")
    improvement = 1 - corrected_rms / raw_rms
    return {"raw_rms": raw_rms, "corrected_rms": corrected_rms, "improvement": improvement,
            "passed": improvement >= 0.5}


def normalized_spectrum(wavelengths, counts):
    x, y = vector(wavelengths, 2), vector(counts, 2)
    if x.shape != y.shape or max(y) <= 0:
        raise ValueError("Each spectrum needs aligned samples and a positive peak.")
    if np.all(np.diff(x) < 0):
        x, y = x[::-1], y[::-1]
    if not np.all(np.diff(x) > 0):
        raise ValueError("Wavelength samples must be strictly monotonic.")
    return x, y / max(y)


def compare_spectra(prototype_nm, prototype_counts, reference_nm, reference_counts, minimum_reference):
    if not np.isfinite(minimum_reference) or minimum_reference < 0:
        raise ValueError("Specify a finite, nonnegative reference threshold.")
    px, py = normalized_spectrum(prototype_nm, prototype_counts)
    rx, ry = normalized_spectrum(reference_nm, reference_counts)
    valid = (ry > minimum_reference) & (rx >= px[0]) & (rx <= px[-1])
    if not valid.any():
        raise ValueError("No overlapping reference samples exceed the supplied threshold.")
    interpolated = np.interp(rx[valid], px, py)
    return {"wavelength_nm": rx[valid].tolist(), "ratio": (interpolated / ry[valid]).tolist(),
            "max_abs_deviation": float(max(abs(interpolated - ry[valid])))}


def peak_repeatability(pixel_positions, wavelengths_nm):
    px, nm = vector(pixel_positions, 2), vector(wavelengths_nm, 2)
    if px.shape != nm.shape:
        raise ValueError("Each capture must supply both a pixel position and a wavelength.")
    return {unit: {"sample_sd": float(np.std(values, ddof=1)),
                   "largest_adjacent_shift": float(max(abs(np.diff(values))))}
            for unit, values in (("pixel", px), ("nm", nm))}


def check_record(record, directory):
    """Check a submitted disposition and artifact references; a reviewer confirms the observations."""
    missing = [field for field in ("test_id", "date", "operator", "calibration_map_version", "bench_configuration")
               if not isinstance(record.get(field), str) or not record[field].strip()]
    if missing:
        raise ValueError("Missing record fields: " + ", ".join(missing))
    date.fromisoformat(record["date"])
    if type(record.get("integration_us")) is not int or record["integration_us"] <= 0:
        raise ValueError("Specify a positive whole integration_us.")
    if not isinstance(record.get("sources_on"), list) or not all(
            isinstance(source, str) and source.strip() for source in record["sources_on"]):
        raise ValueError("List the sources switched on; use an empty list for a dark capture.")
    if not isinstance(record.get("reference_wavelengths_nm"), list):
        raise ValueError("List the measured reference wavelengths in nm.")
    for flag in ("uses_both_instruments", "matched_conditions"):
        if not isinstance(record.get(flag), bool):
            raise ValueError("Specify true or false for " + flag)
    if record["uses_both_instruments"]:
        vector(record["reference_wavelengths_nm"])
        for field in ("reference_csv", "prototype_session_zip"):
            path = directory / record.get(field, "")
            if not path.is_file() or path.stat().st_size == 0:
                raise ValueError("Missing or empty artifact: " + field)
        if not is_zipfile(directory / record["prototype_session_zip"]):
            raise ValueError("The prototype session artifact must be a ZIP archive.")
    disposition = record.get("disposition")
    if disposition not in ("Pass", "Fail", "Inconclusive"):
        raise ValueError("Unknown or missing disposition.")
    limit = str(record.get("documented_limit") or "").strip().casefold()
    if (not limit or limit == "not in docs" or not record["matched_conditions"]) and disposition != "Inconclusive":
        raise ValueError("Missing limit or unmatched conditions require Inconclusive.")
    return {"test_id": record["test_id"], "disposition": disposition}


if __name__ == "__main__":
    checks = {"C2": wavelength_error, "C4": dark_improvement,
              "C5": compare_spectra, "C6": peak_repeatability}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=[*checks, "record"])
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.observations.read_text(encoding="utf-8"))
        if args.check == "record":
            result = check_record(data, args.observations.parent)
        else:
            result = checks[args.check](**data)
    except (ValueError, TypeError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, allow_nan=False))
    raise SystemExit(1 if result.get("passed") is False else 0)
