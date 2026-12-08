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

## Pull request verification

GitHub runs headless tests. Desktop form and plot tests that start Kivy are
listed as **Local only** in the PR dashboard. The default local command below
includes those tests for pre-push verification.

Open **Verify software and documentation** in the PR checks. Download the
**verification-dashboard** artifact and open `index.html` to inspect individual
tests, their assertions, failures and requirement mappings. To generate it locally, run
`python tools/verification/run.py`. The [software verification plan](docs/source/subsystems/test_and_verification/software_verification.rst) lists dependencies and bench checks.

## Quick Start

Download the Windows x64 setup EXE from [GitHub Releases](https://github.com/Ryan-Majstorovic/VIS-NIR_Spec_Spring26/releases). Open it and choose **Install Spectrometer** or **Flash STM32 Firmware**. After installing, open **VIS-NIR Spectrometer** from the Start menu. The update option can run before installation and uses an ST-LINK probe and STM32CubeProgrammer.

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

Run **Windows release package** from the GitHub Actions tab to build a preview. The `windows-x64-release` artifact contains the setup EXE, portable ZIP, and their SHA-256 files. The build compiles the production firmware from source and tests the setup menu, installed app, and bundled updater. The desktop check opens the Kivy app and writes and reads an HDF5 file.

The release uses the PR headless verification suite before packaging. A separate Windows display job downloads the candidate artifacts, verifies both hashes, opens the portable launcher, and installs, starts and uninstalls the setup package. Only that job produces the verified release artifact. Set the repository variable `WINDOWS_DISPLAY_RUNNER` to the label of an interactive Windows x64 runner to override the hosted Windows runner. To rebuild a tag with corrected packaging, dispatch the workflow with `rebuild_tag` set to the existing tag. The workflow checks that the source matches the tag apart from the release tooling, workflows and README.

Push a version tag such as `v1.0.0` on the commit you want to release. After the build succeeds, the workflow attaches the installer, portable ZIP, and checksums to a draft release. Open the installer and confirm the instrument connects and streams after installation. With a test STM32F411 board and ST-LINK, update the board from the setup menu, confirm that the recovery backup exists, and reconnect to check streaming. Publish the draft once those checks pass.

To add an installer to an existing release, run **Windows release package** with the release tag in **installer_for_tag**. The workflow checks the attached ZIP against its SHA-256 file and runs the same installer tests. Download the `windows-x64-release` artifact from the run and attach the setup EXE and its SHA-256 file to that release.

To build the same layout locally, run the following from the repository root in a Windows x64 Python 3.12 environment with an ARM GCC toolchain available. The EXEs are unsigned.

```powershell
python -m pip install -r tools/windows_release/requirements.txt
python tools/build_ccd_firmware.py --output .scratch/release-firmware
python tools/windows_release/build.py --version preview-local --firmware .scratch/release-firmware --output .scratch/release-assets
```

With Inno Setup installed, build the setup EXE from that ZIP.

```powershell
python tools/windows_release/build_setup.py --package .scratch/release-assets/VIS-NIR-Spectrometer-preview-local-windows-x64.zip --iscc 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe' --output .scratch/release-assets
```
