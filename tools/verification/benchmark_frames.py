"""Measure full-frame processing and verify a paced 125 Hz synthetic recording."""
from pathlib import Path
import json
import struct
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter, sleep
import zlib

import h5py
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "PythonGUI"))
from backend.core.command_service import CommandService
from backend.core.session_manager import SessionManager
from backend.core.state_manager import StateManager
from backend.device.protocol import FRAME_V3_HEADER_STRUCT
from backend.device.serial_transport import SerialTransport
from backend.models.config import CalibrationConfig, UserConfig
from backend.models.frames import BinaryFramePacket
from backend.processing.calibration_manager import CalibrationManager
from backend.processing.spectrum_builder import SpectrumBuilder


def latency_ms(operation):
    for _ in range(20):
        operation()
    samples = []
    for _ in range(500):
        start = perf_counter()
        operation()
        samples.append((perf_counter() - start) * 1000)
    return dict(zip(("median", "p95"), np.percentile(samples, [50, 95]).round(4).tolist()))


def benchmark():
    user = UserConfig(ui={"live_averaging": 1})
    device = user.device
    calibration = CalibrationConfig()
    manager = CalibrationManager(calibration)
    builder = SpectrumBuilder(manager, device)
    state = StateManager(user, calibration)
    # A nonuniform active signal makes both display modes meaningful.
    counts = np.full(device.sample_count, 3650, dtype="<u2")
    start = device.effective_start_index
    active = device.effective_sample_count
    counts[start:start + active] -= np.arange(active, dtype="<u2") % 1000
    packet = BinaryFramePacket(0, counts.size, start, active, 1, counts, 0,
                               integration_us=100, timing_profile_id=0x10002)
    frame = builder.build_from_frame(packet)
    state.set_last_spectrum(frame)
    metrics = {
        "build_ms": latency_ms(lambda: builder.build_from_frame(packet)),
        "rebuild_ms": latency_ms(lambda: builder.rebuild_live_frame(frame)),
        "snapshot_ms": latency_ms(state.snapshot),
    }
    frame_count = 1250
    publications = []
    published_last = Event()

    def on_display():
        latest = state.latest_spectrum()
        publications.append(perf_counter())
        if latest.frame_id == frame_count:
            published_last.set()

    with TemporaryDirectory() as temp:
        path = Path(temp) / "capture.h5"
        service = CommandService(state_manager=state, session_manager=SessionManager(),
                                 transport=SerialTransport(), calibration_manager=manager,
                                 spectrum_builder=builder, binary_export_dir=path.parent)
        service.set_display_listener(on_display)
        started = service.start_binary_recording(path)
        try:
            if not started.ok:
                raise RuntimeError(started.message)
            initial = perf_counter()
            for frame_id in range(1, frame_count + 1):
                counts[0] = frame_id
                header = FRAME_V3_HEADER_STRUCT.pack(b"CCD1", 3, 1, 0, frame_id, counts.size,
                                                     start, active, 1, 7388, 100, 0x10002)
                body = header + counts.tobytes()
                sleep(max(0, initial + (frame_id - 1) / 125 - perf_counter()))
                service._handle_bytes(body + struct.pack("<I", zlib.crc32(body)))
            if not published_last.wait(5):
                raise RuntimeError("Timed out waiting for publication of the last recorded frame")
        finally:
            stopped = service.stop_binary_recording()
            service._incoming_bytes.put_nowait(None)
            service._processor_thread.join(timeout=5)
        if not stopped.ok:
            raise RuntimeError(stopped.message)
        with h5py.File(path, "r") as capture:
            ids = np.arange(1, frame_count + 1)
            np.testing.assert_array_equal(capture["frame/frame_id"][:], ids)
            raw = capture["raw/adc_count"]
            for index in range(0, frame_count, 64):
                batch = raw[index:index + 64]
                np.testing.assert_array_equal(batch[:, 0], ids[index:index + len(batch)])
                np.testing.assert_array_equal(batch[:, 1:], np.broadcast_to(counts[1:], batch[:, 1:].shape))
    metrics["recorded_frames_verified"] = frame_count
    metrics["display_publications_per_s"] = round((len(publications) - 1) / (publications[-1] - publications[0]), 2)
    metrics["display_interval_p95_ms"] = round(float(np.percentile(np.diff(publications) * 1000, 95)), 2)
    return metrics


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
