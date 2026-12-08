VIS-NIR Spectrometer Owner’s Manual
===================================

Use this manual to connect the instrument, acquire and record a spectrum, and choose the references that give its axes meaning.

The :download:`illustrated PDF edition <VIS-NIR-Spectrometer-Owners-Manual.pdf>` predates the setup and plot controls described here.

.. figure:: /_static/images/optics/test-build-assembled.webp
   :width: 520px
   :alt: The project’s assembled optical bench with a front entrance slit and red detector board.

   The black housing contains the optical bench. The entrance slit is on the front face. The red board at the detector port carries the CCD interface.

Screens were captured in the production desktop app. The saved-session example uses an archived measurement. Other walkthroughs use illustrative detector frames.

.. contents:: In this manual
   :local:
   :depth: 1

Connect and take a first reading
--------------------------------

The spectrometer measures light delivered through its SMA fiber input. Have the instrument, its fiber, a light source, a USB data cable and the Windows host ready.

1. Connect the source fiber to the optical input. Keep the bench lid closed and the detector port sealed during measurements. Connect the STM32 board to the PC by USB.

2. For the Windows x64 setup EXE, choose **Install Spectrometer** and open **VIS-NIR Spectrometer** from the Start menu. For the portable ZIP, choose **Extract All**. In the extracted folder, open **VIS-NIR Spectrometer.exe** and choose **Open Spectrometer**. Keep the extracted folder together. For a source checkout, install Python 3.12 or newer, run ``production/PythonGUI/install_dependencies.bat`` once, then open **Open VIS-NIR Spectrometer.bat**.

3. In **Connection**, select **Refresh Ports**, choose the instrument’s COM port and select **Connect**. Look for **Status: connected** and an advancing frame number in **Frame Data**.

4. In **Integration and Recording**, enter an exposure, select its unit and choose **Apply**. Wait for **Applied**. In **Tools → Display & Layout**, choose **Line Spectrum** and **Processed spectrum**, then **Return To Live Display**.

5. Introduce the sample light and watch the trace respond. For a permanent measurement, choose **Start Binary Recording**, collect the frames you need, then **Stop Binary Recording** and **Export Session**.

.. figure:: figures/workspace.png
   :alt: The live workspace. Connection and recording controls are in the side panel. The trace and Frame Data show what the app is receiving.
   :align: center

   The live workspace. Connection and recording controls are in the side panel. The trace and Frame Data show what the app is receiving.

.. note::

   Select **Show Side Panel** if the controls are hidden. **Stop Display** holds the current graph for inspection. Incoming frames and an active recording continue. **Start Display** returns to the live stream.

Understand a detector frame
---------------------------

The fiber illuminates the entrance slit. The grating spreads the light across a linear CCD, so a single exposure samples many wavelengths at once. The B&W Tek prototype bench is intended for approximately 400–800 nm. A wavelength calibration assigns a wavelength to each active pixel for your instrument.

Read the horizontal axis
~~~~~~~~~~~~~~~~~~~~~~~~

A complete frame contains 3,694 samples numbered from zero. Samples **0–31** are leading dummy samples, **32–3679** are the 3,648 nominal light-sensitive pixels, and **3680–3693** are trailing dummy samples. The shielded reference comes from indices 16–28. The processed trace normally displays just the active region.

In pixel mode the axis shows detector indices. With **Apply wavelength fit** enabled and a valid map, the axis shows nanometers. Marker readouts give the detector index and the mapped wavelength to two decimal places. **Reverse Horizontal Axis** changes which end is drawn on the left.

.. figure:: figures/raw-adc.png
   :alt: Raw ADC shows the original full frame. In this readout, brighter light drives the detector trace downward.
   :align: center

   Raw ADC shows the original full frame. In this readout, brighter light drives the detector trace downward.

Read the vertical axis
~~~~~~~~~~~~~~~~~~~~~~

**Raw ADC - full frame** shows 12-bit readings from 0 to 4095 counts. Choose it under **Tools → Display & Layout → Data view** with **Line Spectrum** selected to see shielded samples, end samples and clipping.

**Processed spectrum** accounts for detector polarity, applies enabled corrections and displays normalized intensity. A larger value means more signal on the selected scale. A reading of 0.5 is a fraction of that scale. An optical power in watts would require a separate radiometric calibration.

Set the exposure
----------------

Integration time is how long the detector collects light for each exposure. A longer exposure can reveal a weak line. A shorter exposure can bring a clipped peak back into range.

.. figure:: figures/integration-recording.png
   :alt: The entry field holds the requested duration. Read the status under Apply for the device-confirmed exposure and corresponding frame rate.
   :align: center

   The entry field holds the requested duration. Read the status under Apply for the device-confirmed exposure and corresponding frame rate.

1. Under **Integration and Recording**, enter a duration and choose **µs**, **ms** or **s**. The allowed range is **10 µs to 5 s**.

2. At or below 8 ms, enter a whole number of microseconds that divides 8,000 evenly. Above 8 ms, any whole microsecond through 5 s is valid. Use **−** or **+** to select an adjacent supported value. The notice lists the nearest choices for an unsupported entry.

3. Select **Apply** and wait for **Applied**. The app waits for a device acknowledgment and a frame at the new setting. If the status times out, check the stream and reported exposure before repeating the request.

4. Check the peak shape and the warnings above the plot. If the active pixels clip, shorten the exposure or reduce input light. After a change, check that any exposure-specific dark reference still matches.

Exposure and refresh rate
~~~~~~~~~~~~~~~~~~~~~~~~~

At 1 ms integration the nominal frame interval is 8 ms, or 125 frames/s. At 20 ms integration the nominal interval is 20 ms, or 50 frames/s. **Graph Refresh** reports how often the screen redraws. Display averaging and PC load can lower this rate while the device continues acquiring.

Compare linear and log spectra
------------------------------

Open **Tools → Display & Layout → Live Graph**. Choose a graph and spectrum scaling, then **Return To Live Display**. The same spectrum can look different when you change its vertical scale.

Line Spectrum
~~~~~~~~~~~~~

Use **Absolute Saturation** for comparisons made with the same exposure and calibration. It scales against a saturation reference. With a compatible white-light plot reference and **Use calibrated limit for plot scaling** enabled, the measured plateau maps to 1.0. Use **Auto Range** to see spectral shape. It rescales each frame to its own peak, so weak and bright sources can both reach 1.0.

Log Spectrum
~~~~~~~~~~~~

Use a logarithmic scale to separate weak positive signals that lie close to the baseline on a linear plot. Under **Log range**, select 1–6 **Decades in full range**. The default three decades with **Equal decades** run from 0.001 to 1. Choose a **Zoom to** band to expand one decade.

.. figure:: figures/log.png
   :alt: The vertical labels show intensity fractions. Equal distances represent equal ratios. For example, 0.01 to 0.1 spans the same height as 0.1 to 1.
   :align: center

   The vertical labels show intensity fractions. Equal distances represent equal ratios. For example, 0.01 to 0.1 spans the same height as 0.1 to 1.

Zero produces a break in the log trace. A signal outside the chosen band falls outside the drawing area. Expand the range or switch back to **Line Spectrum** to find it. Markers report the original intensity fraction in either view. Choosing raw ADC from a log plot switches the graph to **Line Spectrum**.

Watch change over time
----------------------

Choose **Rolling Spectrogram** to see when a feature appeared, faded or moved. Read across a row for detector position or wavelength. Read down a column to follow the signal at one position. **Now** is at the top.

.. figure:: figures/spectrogram.png
   :alt: The most recent signal is at the top. Brighter colors identify stronger signal. The time labels span the history currently available.
   :align: center

   The most recent signal is at the top. Brighter colors identify stronger signal. The time labels span the history currently available.

Select a **Spectrogram time window** of 2, 5, 10 or 20 seconds. The colors use a consistent saturation-based scale, including when the line graph is set to **Auto Range**. To measure the current signal at one pixel, switch back to the line or log plot and place a marker.

Average a steady signal
~~~~~~~~~~~~~~~~~~~~~~~

In **Display & Layout**, set **Live Averaging** to 1×, 2×, 4×, 8× or 16×. The app groups consecutive frames at the same exposure, timing and geometry and averages each pixel before processing the line, log or spectrogram display.

At 125 frames/s, 16× takes about 0.128 s of input per group. Use a higher factor for a steady, noisy source and 1× for fast changes. A gap or exposure change starts a fresh group. Changing the factor also restarts the spectrogram history.

.. note::

   **Raw ADC - full frame** shows the last original frame in the displayed group. Binary recording retains the individual incoming frames at every averaging setting.

Measure peaks with markers
--------------------------

1. On a line or log plot with no markers, select **Max** to place M1 at the highest plotted value. In raw ADC mode, a high count usually indicates less light. You can also click a feature or select **Min**. The readout gives the detector pixel, wavelength when mapped, and intensity or raw counts.

2. With M1 selected, open **More... → Set as Reference**. Look for **(ref)** on M1. Select **Add Marker**, then click another peak or use a search button to place M2. **Cancel Add** exits placement.

3. Read **Δ M2 − M1** for the signed difference between the active marker and its reference. For example, M1 at 520.00 nm and M2 at 650.00 nm give +130.00 nm. In pixel mode, use the pixel difference. If Δ is hidden, enable **Show signed difference** under **Display & Layout → Cursor Settings**.

.. figure:: figures/markers.png
   :alt: M1 is the reference at pixel 820. M2 is at pixel 1740. The difference box shows +920 px and +0.2925 intensity.
   :align: center

   M1 is the reference at pixel 820. M2 is at pixel 1740. The difference box shows +920 px and +0.2925 intensity.

4. Click a marker or its readout, or use the numbered **Marker** selector. Click the plot or drag to move the selected marker. Drag its readout box to clear the trace without moving its sampling position.

5. **Prev Peak** and **Next Peak** find local maxima to the left or right on screen. **More...** also contains **Previous Valley** and **Next Valley**. Under **Search Sensitivity**, lower the percentage to find weaker features or raise it to skip fluctuations. Choose **Apply**. **Min** and **Max** always search the full trace.

Double-click a marker or its readout to make it the reference. With swapping enabled, double-click the active marker to exchange it with the reference. **Clear Reference** keeps the markers, **Remove Marker** deletes the selection and **Clear Markers** removes them all.

Zoom and measure a line width
-----------------------------

On a line or log plot, drag across the plot background to zoom horizontally. Double-click the background to restore the full range. Dragging a marker moves the marker. Horizontal zoom changes the viewport and preserves the underlying samples.

Enable **Show signed difference**, set one marker as the reference, and use a second marker to bracket a single peak on a dark-corrected processed spectrum. The difference readout gives the full width at half maximum (FWHM) for the tallest peak between the markers. It interpolates both half-height crossings in detector coordinates. A valid wavelength map adds the width in nm. The calculation uses the underlying linear frame even in log view or when zoomed. If either crossing is missing, widen the bracket. Raw counts and spectra without dark correction show a reason in place of a width.

Record and export a session
---------------------------

1. Confirm that frames are arriving at the desired exposure. Save the calibration you intend to use with **Save Calibration** and select the desired **Spectrum scaling** before starting. Recording begins with the next incoming frames.

2. Select **Start Binary Recording**. Check the session row in **Frame Data** for **recording=on**, the recorded frame count and queue depth. Pausing the graph or changing the averaging factor leaves the capture running.

3. Select **Stop Binary Recording**. Read the notice for the number of frames written and the path to the timestamped ``.h5`` file.

4. Select **Export Session**, choose the destination and ZIP filename, then wait for the completion notice. Export the run before starting a new one or closing the app. The button uses the most recent recording in this app session. That capture must be stopped, successful and contain at least one frame.

5. Open the ZIP and check for **frames.csv** and **calibration.json**. Keep them together. The original HDF5 capture remains in the exports folder. Select **Disconnect** when finished with the instrument.

.. figure:: figures/recording-active.png
   :alt: During a capture, the recording button changes to Stop Binary Recording. Export Session becomes available after a successful stop with frames written.
   :align: center

   During a capture, the recording button changes to Stop Binary Recording. Export Session becomes available after a successful stop with frames written.

Find the files on Windows
~~~~~~~~~~~~~~~~~~~~~~~~~

For the packaged app, enter ``%LOCALAPPDATA%\VIS-NIR Spectrometer`` in File Explorer. The **exports** folder holds HDF5 captures, **configs** holds user settings and calibration, and **logs** holds the application log. An older portable build with an active configuration beside the executable uses that location. A source checkout uses these folders under ``production/PythonGUI``.

.. note::

   The recent frames kept for the graph and calibration are a rolling buffer. Start the binary recording before the event you want to save. A later export cannot recover an event observed only in live history.

Read a saved measurement
------------------------

Each complete frame contributes 3,694 CSV data rows, including the dummy samples. Group rows by **frame_index** and use **sample_index** for the full-frame position. **frame_id** is the device counter and **timestamp_ns** is the host timestamp when the frame was decoded, in nanoseconds since the Unix epoch.

**raw_adc_count** is the original detector reading. **processed_adc_count**, **volts** and **processed_intensity** are derived values. To look up a wavelength, find the calibration range containing the frame index in the JSON file, select that calibration revision, and read its wavelength array at the sample index. Use wavelength values only when a valid map was enabled. Range starts are inclusive and ends are exclusive.

.. note::

   A recording fixes spectrum scaling at its start and records later saved calibration revisions. An averaged live trace or a calibrated white-light plot can therefore differ from an individual exported frame. Markers and log zoom are display tools.

An example from a saved session
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. figure:: figures/archived-detail.png
   :alt: Detail of the lower part of the live plot when the app replays the first frame of the archived run. The signal sits near the bottom of the 0–1 intensity scale.
   :align: center

   Detail of the lower part of the live plot when the app replays the first frame of the archived run. The signal sits near the bottom of the 0–1 intensity scale.

These are the first three active samples of frame index 0 in the November 10, 2026 archive. The device frame ID is 1100582. The JSON timing range covers frame indices 0 through 961 at 100 µs, with calibration revision 0 throughout. Intensities below are rounded to six decimals.

.. list-table::
   :header-rows: 1

   * - Sample index
     - Raw ADC count
     - Processed ADC count
     - Processed intensity
   * - 32
     - 3534
     - 126.125
     - 0.034459
   * - 33
     - 3532
     - 129.750
     - 0.035434
   * - 34
     - 3532
     - 128.625
     - 0.035137

Capture a covered bias
----------------------

In **Tools → Calibration Manager**, scroll to **Bias And Dark Terms**. A covered exposure records the baseline at each detector sample. Set the intended measurement exposure, wait for **Applied** and keep frames streaming.

1. Set the number of covered frames to average. The initial value is 8 and the limit is the size of the recent frame buffer, normally 500.

2. Choose **Start Bias Calibration**. Block all light at the detector and wait until at least that many new frames have arrived. The capture reads the newest frames already in the buffer, which may include illuminated frames if you capture too soon.

3. Select **Capture Covered Frames**. Review the averaged raw trace and counts. If the app reports that timing, exposure or pixel count changed, keep the detector covered at a fixed exposure and retry after fresh frames arrive.

.. figure:: figures/bias-review.png
   :alt: Review the covered-frame average. Complete saves this reference, its frame count, timing profile and exposure.
   :align: center

   Review the covered-frame average. Complete saves this reference, its frame count, timing profile and exposure.

4. Select **Complete** to store the bias, or **Cancel Calibration** to discard it. Check the manager’s stored count and exposure, then uncover the input.

Bias and dark subtraction
~~~~~~~~~~~~~~~~~~~~~~~~~

A stored master bias is applied when the timing profile matches. **Apply dark subtraction** uses shielded indices 16–28 to estimate each frame’s dark level. It also applies any stored dark offsets whose exposure and timing profile both match the frame. The bias and the offsets serve different purposes.

.. note::

   If **Bias reference exposure mismatch** appears, return to the bias exposure or capture another covered bias at the working exposure. Editing bias counts by hand clears their timing and exposure tags.

Set the white light reference
-----------------------------

Use **Saturation Calibration** to set the dark and bright endpoints of the spectrogram and the 1.0 level of a calibrated **Absolute Saturation** line plot. This routine changes the integration time temporarily. Finish any active recording or export first.

1. Keep the device connected and wait for confirmed exposure and timing. In **Calibration Manager → Saturation Calibration**, choose **Start Saturation Calibration**. If prompted, block the SMA input and choose **Confirm Covered**. Hold the cover until the app advances. A compatible stored bias lets it skip this step.

2. Wait for the app to confirm a 1 s exposure and request white light. Shine steady white light through the SMA port and select **Confirm White Light**. Increase or reposition the light if the app reports insufficient signal or an uneven waveform.

3. Hold the light steady through eight capture frames. The app discards the highest and lowest 5% of active-pixel readings for its plateau check. The remaining spread must be at most 204 ADC counts on this detector. Uneven light can restart collection.

.. figure:: figures/saturation-covered.png
   :alt: When the app needs a covered baseline, the dialog asks you to cover the SMA port. The trace shows raw counts from the active pixels.
   :align: center

   When the app needs a covered baseline, the dialog asks you to cover the SMA port. The trace shows raw counts from the active pixels.

4. Wait for the previous exposure to be restored. Review the averaged counts and choose **Complete** to save the plot reference, or **Cancel Calibration** to discard it. If the connection or restore fails, reconnect and verify the original exposure before continuing.

5. In **Calibration Manager**, enable **Use calibrated limit for plot scaling** and choose **Save Calibration**. In **Display & Layout**, select **Absolute Saturation** and choose **Save Display Settings**.

**Show potential saturation warning** uses a separate compatible warning reference if available. It compares raw ADC readings with each pixel’s calibrated dark-to-saturation span and triggers when three adjacent active pixels reach at least 87.5% of that span. This white-light routine saves the plot reference. **Detector saturated** independently reports actual ADC clipping.

Map pixels to wavelengths
-------------------------

Use known spectral lines to assign wavelengths to detector positions. Choose references that you can identify separately. Two distinct peaks support a straight-line fit. A cubic fit requires at least four distinct reference pixels.

1. In **Calibration Manager → Wavelength Mapping**, choose **Wavelength fit order** (1 for linear or 3 for cubic). Select **Start Guided Mapping**. Enter unique positive reference wavelengths in nm in the order you will present them. Use **Add Wavelength** and **Remove** to edit the list.

2. Choose **Continue to Capture** and illuminate the input with the reference named in the dialog. Click its peak or use **Prev Peak** and **Next Peak**. With the plot focused, use the left or right arrow key for a one-pixel adjustment. Check the selected pixel, then choose **Capture … nm Peak**. Repeat for each reference.

.. figure:: figures/wavelength-peak.png
   :alt: The dialog asks for 532 nm and shows a peak selected at pixel 1680. Verify this pairing before accepting each reference.
   :align: center

   The dialog asks for 532 nm and shows a peak selected at pixel 1680. Verify this pairing before accepting each reference.

3. Choose **Complete** to fit and save. Recapturing a wavelength replaces its old point. The fit must increase or decrease consistently across the active array. If fitting fails, choose **Cancel Calibration**, correct the reference list or lower the fit order in **Wavelength Mapping**, then restart the guided capture. The degree is limited to one less than the number of points.

4. Enable **Apply wavelength fit**. Check the fit summary, then verify a known line on the processed spectrum. Turning the switch off returns to pixel coordinates and retains the map. **Save Calibration** retains a changed switch.

**Manual entry.** Enter one **pixel,wavelength_nm** pair per line, using full-frame pixel indices. Select **Fit Wavelength Map**, then **Save Calibration**. Refit after editing points. **Clear Wavelength Map** clears the working points immediately, and **Save Calibration** makes the removal persistent.

Correct the relative response
-----------------------------

The calibration supplied with the app starts with empty reference tables. Enable a correction after entering the measured data for your instrument. These corrections change processed intensity. The recording keeps the original ADC counts.

Flat field and pixel response
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Under **Calibration Manager → Flat-Field / PRNU**, enter one gain multiplier per detector sample, in acquisition order starting at full-frame sample 0. Commas, spaces, tabs and line breaks separate entries. The app multiplies each sample by its factor. Samples beyond a short vector use a factor of 1.

Turn on **Apply intensity correction**, select **Save Calibration**, and check **Stored flat-field factors** against the number you supplied.

Quantum efficiency and system response
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Under **QE / Response Curve**, enable the fitted wavelength map and select **Add component**.
Choose a CSV or paste its contents. Review the delimiter, header line (0 for headerless data),
wavelength and response columns, wavelength unit, and response scale. For efficiency values
such as 65 for 65%, choose **Percent**. The preview lists consecutive wavelength gaps greater
than 5 nm across the entire file. **Use curve** retains all samples, including those outside
the current detector map. **Import CSV** on an existing row replaces that component.

Enable each optic in the light path. Mark interchangeable probes as **Probe** during import
so enabling one switches the other probes off. **Percent** and **Fraction** both represent
absolute efficiencies. For example, 50% grating efficiency and 80% probe transmission yield
a combined response of 0.40 and a correction factor of 2.5×. Only **Relative** curves use a
reference wavelength, selected in the component importer. Components saved before the scale
was recorded retain their relative behavior. Reimport a percentage CSV to apply its absolute efficiency.

Turn on **Apply QE / response correction**. Scroll the pixel table or enter a full-frame
detector index and select **Go**. The app interpolates each component with PCHIP (linear for
two samples), multiplies their responses, and applies the reciprocal. The gain is
capped at 1,000×, including at a measured zero. Pixels outside any enabled curve use unity
gain. An unavailable reference on an enabled relative curve also leaves the signal unchanged.
**Save Calibration** persists the settings and applies them to subsequent recorded frames.

Previously saved manual curves retain their linear interpolation and endpoint behavior when the
component list is empty. Adding components selects the component list as the response source.
Removing all components restores the stored manual curve.

.. note::

   Preserve the units and sample order of your references. A gain for detector sample 32 belongs at index 32 of a full-frame flat-field vector. A point in the QE table is located by wavelength in nm.

Configure the workspace
-----------------------

Open **Tools → Display & Layout**. Scroll inside the settings area to move between **Live Graph**, **Cursor Settings**, **Side Panels** and **Frame Data**. Changes to graph and panel controls take effect as you select them. Choose **Return To Live Display** to see the workspace.

.. figure:: figures/display-pins.png
   :alt: The Live Graph section groups the graph mode, data view, scaling and averaging settings. Each pin checkbox belongs to the adjacent setting.
   :align: center

   The Live Graph section groups the graph mode, data view, scaling and averaging settings. Each pin checkbox belongs to the adjacent setting.

**Cursor Settings.** Choose marker line thickness (1–4 in half steps), line style, point size, inactive opacity (25–90%), palette, readout text size and visibility. **Selected and reference** limits readouts to those markers. Enable **Show signed difference** to see the active-minus-reference readout. The double-click option enables swapping the active marker and reference.

**Peak search sensitivity (%)** sets minimum prominence as a percentage of the plot range. Its range is 0–100%, initially 1%. Lower it to find weaker features. Raise it to skip small fluctuations.

**Live Graph.** Enable **Reverse Horizontal Axis** to mirror the live and wavelength-capture plots. The orientation saves immediately.

**Side Panels.** Show or hide **Integration and Recording**, **Diagnostics** or **Performance**. Turning off Performance also pauses its sampling.

**Frame Data.** Choose frame summary, layout summary, edge samples, graph refresh and session status individually. Turning off every row hides the card. To see a missing row or panel, return here and enable it.

Pin controls in Quick Settings
------------------------------

Use **Quick Settings** for controls you change during a run. For example, pin graph mode and averaging to move between a live trace and a steadier view of a weak feature without leaving the plot.

1. Under **Tools → Display & Layout**, find **Graph mode** and check **Show in Quick Settings**. Repeat for **Live Averaging**, then select **Return To Live Display**.

2. In the side panel, find **Quick Settings** and choose a new graph mode or averaging factor. The shortcut and the original control change together. The card appears when the first control is pinned.

.. figure:: figures/quick-settings.png
   :alt: Two pinned shortcuts in the side panel. Their order matches the order in which you pinned them.
   :align: center

   Two pinned shortcuts in the side panel. Their order matches the order in which you pinned them.

3. You can also pin the log range, cursor settings, frame-data visibility and calibration switches such as **Apply wavelength fit** or **Apply dark subtraction**. To remove a shortcut, clear its checkbox beside the original control. Removing the last pin hides the card. Remove and re-pin a shortcut to move it to the end.

Keep your changes
~~~~~~~~~~~~~~~~~

**Show in Quick Settings** saves the pin list immediately. Use **Save Display Settings** for graph and UI choices, including spectrum scaling. **Save Cursor Settings** retains just cursor preferences.

**Save Calibration** (or **Ctrl+S**) validates and saves the calibration form, selected port and current user settings. Use it for calibration switches changed through a shortcut. Refit a changed wavelength table before saving.

**Complete** in a guided routine writes that routine’s reference and related fields. Save other edits separately. **Return To Live Display** navigates back to the graph.

Recover the stream or recording
-------------------------------

**No COM Ports Found or connection error.** Check the USB data cable, close any serial monitor using the port, choose **Refresh Ports**, select the instrument and choose **Connect**. Confirm that the device frame number advances.

**Connected, but the plot is stationary.** If the button reads **Start Display**, select it. Allow enough time for the current exposure and averaging group. Check the frame counter and **Diagnostics**. If only the log view is empty, widen **Log range** or switch to **Line Spectrum**.

**Detector saturated or Potential saturation.** Reduce the input light or shorten the exposure, then recheck the active region in raw ADC. A reading at 0 or 4095 indicates clipping. For **Signal overload detected**, reduce illumination and let the waveform stabilize. **Notifications** reopens dismissed warnings that are still active.

**Dark calibration exposure mismatch.** Match the integration to the stored exposure or use dark offsets measured at the active exposure and timing profile. The app bypasses mismatched offsets. For a bias mismatch, capture a fresh covered bias at the working exposure.

**Reference unverified or shifted.** **Diagnostics** shows the shielded median and its difference from the active median. For an unverified reference, capture a covered baseline. For a shifted reference, check illumination and analog levels. The shift is assessed against the stored covered reference.

**Export Session is unavailable.** Stop the binary recording and check its final notice. Export requires a successful capture containing frames. Wait for an export already in progress. For an empty or failed capture, restore the incoming stream and record a new run.

Read the counters
~~~~~~~~~~~~~~~~~

**missed** counts gaps in device frame IDs. Session **dropped** counts old frames displaced from rolling memory. **Graph Refresh** measures redraws. Use the recording stop notice for the number actually written. Enable **Show Performance card** to inspect throughput, timing and queues.

**Diagnostics** shows up to 12 recent messages. The file ``logs/vis_nir_spec.log`` in the app’s data folder keeps a longer history. See **Record and export a session** for its Windows location. When reporting a problem, include the notice text, confirmed integration time, graph mode and relevant log entries.

Update the STM32 firmware
-------------------------

Use this procedure when the instrument needs the bundled production firmware for the 512 KiB STM32F411. The USB COM connection is for measurements. Firmware updates require a separate ST-LINK probe.

1. Close the measurement app and other software using the probe. Install STMicroelectronics STM32CubeProgrammer and its ST-LINK USB driver if needed. Power the instrument, attach the probe to SWD with NRST connected and plug the probe into the PC.

2. In the release launcher choose **Update STM32 Firmware**. For a custom programmer installation, use **Locate CubeProgrammer…** and select ``STM32_Programmer_CLI.exe``. Choose **Find ST-LINK** and check the selected probe serial number against the instrument.

3. Select **Back Up and Flash** and confirm the serial number. Keep USB, SWD and target power connected. **Recovery backup saved** means the previous 512 KiB image has been saved. The updater then programs the release image, reads the programmed bytes back for comparison and resets the board.

4. Wait for **Firmware verified and the board reset**. Then close the updater, choose **Open Spectrometer**, refresh the COM ports and reconnect. Verify the frame number advances.

If the updater stops
~~~~~~~~~~~~~~~~~~~~

An incomplete backup stops the process before programming. A release-image checksum mismatch calls for a freshly extracted ZIP. If programming, readback verification or reset fails after the backup, keep the recovery image and give the instrument maintainer its path and the updater log. Only the verified-and-reset message confirms completion.

.. note::

   Under ``%LOCALAPPDATA%\VIS-NIR Spectrometer``, **firmware-backups** contains a dated folder with the probe serial number, ``before-update.bin`` and its SHA-256 record in ``before-update.json``. The updater log is ``logs\firmware-flasher.log``.
