Owner's Manual
==============

Use :doc:`operation` for the current release. The :download:`earlier illustrated manual (PDF) <VIS-NIR-Spectrometer-Owners-Manual.pdf>` covers the portable workflow and predates the setup and plot controls.

.. toctree::
   :maxdepth: 1

   operation

Open the spectrometer on Windows
--------------------------------

#. For the setup EXE, choose **Install Spectrometer** and launch from the Start menu. For portable use, download the Windows x64 ZIP from `GitHub Releases
   <https://github.com/Ryan-Majstorovic/VIS-NIR_Spec_Spring26/releases>`_ and
   extract the entire ZIP.
#. Open ``VIS-NIR Spectrometer.exe`` in the extracted folder and choose
   **Open Spectrometer**.
#. Connect the instrument by USB. Click **Refresh Ports** if needed, select
   the instrument's COM port, and click **Connect**.

Use **Start Binary Recording** and **Stop Binary Recording** to capture a
session. Choose **Export Session** to save the readings and calibration
history as a ZIP. The app stores settings, calibration, HDF5 recordings, and
logs under ``%LOCALAPPDATA%\VIS-NIR Spectrometer``.

Update the firmware
-------------------

Close the measurement app and connect the powered instrument through an
ST-LINK probe with SWD and NRST connected. Install STM32CubeProgrammer and
its ST-LINK driver if needed. Open the launcher and choose **Update STM32
Firmware**. Select the probe for the instrument, then choose **Back Up and
Flash**. Keep power and cables connected until the updater reports that the
firmware was verified and the board was reset.

See ``Quick Start.txt`` in the release ZIP for the backup and log locations.
See :doc:`../subsystems/host_pc/operator_application/index` for details on the
desktop controls and recording workflow.
