Spectrometer COM Inspector
==========================

Standalone CLI for watching the spectrometer USB CDC stream.

This folder is independent from `CCD-Driver-Code` and `PythonGUI`. It does not
import either project. It only opens the selected COM port and counts complete
`CCD1` frame packets seen on that serial stream.

Setup
-----

```powershell
python -m pip install -r Spectrometer-COM-Inspector/requirements.txt
```

Usage
-----

List visible serial ports:

```powershell
python Spectrometer-COM-Inspector/spectrometer_com_inspector.py --list
```

Inspect the spectrometer stream:

```powershell
python Spectrometer-COM-Inspector/spectrometer_com_inspector.py --port COM3
```

Run the 125 fps acceptance check:

```powershell
python Spectrometer-COM-Inspector/spectrometer_com_inspector.py --port COM3 --duration 60 --require-125fps
```

The report prints once per second:

- frames seen during the last interval
- estimated frames per second
- total qualifying measurement frames and the number of decoded frames rejected for geometry or flags
- last firmware `frame_id`
- missed frame IDs detected from forward gaps, including across 32-bit rollover, and duplicate or backward sequence errors
- last frame flags and sample count
- parser resync error bytes

Both interval and overall FPS count complete 3,694-sample frames with 3,648 effective
samples starting at index 32 and `flags=0x0001`. Sequence tracking includes every
decoded frame. The `--require-125fps` check requires at least 124 qualifying
frames/s over the run, zero rejected frames, zero missing IDs or sequence errors,
and zero bad sync bytes.

Only one program can usually own a COM port at a time. Close the GUI before
running this inspector on the same spectrometer port.
