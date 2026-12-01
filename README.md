# VIS-NIR_Spec_Spring26

Working repository for the Spring 2026 VIS-NIR spectrometer senior design project.

The repo has two active software areas:

- `PythonGUI/`: the Python/Kivy desktop app for connecting to the spectrometer, plotting and calibrating live CCD data, and exporting recorded sessions as ZIP files.
- `CCD-Driver-Code/STM32F411_Basic/`: the STM32F411 CubeIDE firmware project that clocks the CCD, captures ADC samples with DMA, and streams binary frames over USB CDC.

`Spectrometer-Scope/` provides separate diagnostic firmware and a desktop scope
for raw ADC/GPIO captures and datasheet timing checks. See
[`Spectrometer-Scope/README.md`](Spectrometer-Scope/README.md) for build,
flash backup/recovery, and acquisition instructions.

Other top-level files include the STM32Cube project metadata, a PuTTY helper batch file, and project measurement/reference material.

## Quick Start

For Windows users, download the Windows x64 ZIP from [GitHub Releases](https://github.com/Ryan-Majstorovic/VIS-NIR_Spec_Spring26/releases). Extract the full ZIP and open **VIS-NIR Spectrometer.exe**. Choose **Open Spectrometer** for measurements or **Update STM32 Firmware** for the optional STM32F411 update. The archive includes `Quick Start.txt` with the ST-LINK setup and backup location.

To run the desktop app from source, use the commands below.

```bat
cd PythonGUI
install_dependencies.bat
run_app.bat
```

For the current Python app guide, read:

```text
PythonGUI/README.md
PythonGUI/CODE_TOUR.md
```

For the current firmware timing and stream notes, read:

```text
CCD-Driver-Code/STM32F411_Basic/readme.txt
```

## Current System Shape

The STM32 firmware emits `CCD1` binary frame packets over USB CDC. Each normal frame contains `3694` 12-bit ADC samples: `32` leading dummy samples, `3648` effective pixels, and `14` trailing dummy samples.

The desktop app reads the stream from a COM port, reconstructs mixed text and binary packets, applies calibration for live display, and retains recent frames for bias capture and the spectrogram. It records full-rate measurements to HDF5 and exports completed recordings as ZIP files containing frame measurements and calibration and timing history.

The main app now includes:

- line-spectrum and rolling-spectrogram live views
- a full-screen calibration manager
- guided pixel-to-wavelength mapping from selected plot peaks
- bias, dark, flat-field, and QE/response calibration inputs
- display/layout controls for side-panel cards and frame-data rows
- optional performance diagnostics for backend and UI timing

## Building a Windows release

Once the workflow is on the default branch, run **Windows release package** from the GitHub Actions tab to build a preview. Download the `windows-x64-release` artifact to get the inner ZIP and its SHA-256 file. The build compiles the production STM32 firmware from source, runs the desktop and flasher tests, and checks that the extracted launcher can start both executables. The desktop check opens the Kivy app and writes and reads an HDF5 file.

Push a version tag such as `v1.0.0` on the commit you want to release. After the build succeeds, the workflow attaches the ZIP and checksum to a draft GitHub Release. Extract the draft ZIP on Windows, open the app, and confirm the instrument connects and streams. With a test STM32F411 board and ST-LINK, update the board, confirm that the recovery backup exists, and reconnect to check streaming. Publish the draft once those checks pass.

To build the same layout locally, run the following from the repository root in a Windows x64 Python 3.12 environment with an ARM GCC toolchain available. The EXEs are unsigned.

```powershell
python -m pip install -r tools/windows_release/requirements.txt
python tools/build_ccd_firmware.py --output .scratch/release-firmware
python tools/windows_release/build.py --version preview-local --firmware .scratch/release-firmware --output .scratch/release-assets
```
