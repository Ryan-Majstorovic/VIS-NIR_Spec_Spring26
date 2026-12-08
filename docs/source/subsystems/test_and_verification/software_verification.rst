Software verification plan for final submission
===============================================

Use this plan to decide which claims the team can make about the submitted Windows application, STM32 firmware and measurement chain. The :doc:`requirement_matrix` maps each explicit requirement in the working specification to a test. The :doc:`test_plan` supplies the instrument acceptance IDs, :doc:`procedure` the matched conditions, and :doc:`calculations` the measurement definitions. Keep the current owner's manual and uncommitted features in the candidate baseline.

Standards and their use
-----------------------

* Use `IEEE 1012-2024 <https://standards.ieee.org/ieee/1012/7324/>`_ for verification against specified behavior and validation against intended use across the host, firmware and hardware interfaces. Here that means a reviewer checks the requirement and oracle, a tester exercises the implementation, and an independent operator completes the measurement workflow.
* Use `ISO/IEC/IEEE 29119-2:2021 <https://www.iso.org/standard/79428.html>`_ for test processes. Plan by risk, prepare the environment, execute a baselined case, retain results, investigate incidents and repeat affected tests after a fix.
* Use `ISO/IEC/IEEE 29119-3:2021 <https://www.iso.org/standard/79429.html>`_ for test documentation. The matrix records the test basis, this page specifies procedures, and the execution record ties the actual result and evidence to one build.
* Use `ISO/IEC/IEEE 29119-4:2021 <https://www.iso.org/standard/79430.html>`_ for test design techniques. Apply boundary values to exposures and array dimensions, decision tables to calibration compatibility, state transitions to recording and control, and independent expected values to numerical outputs.

These are project-specific applications of the publishers' public descriptions. Formal clause-level conformity and an IEEE integrity-level assessment have not been established. Instrument performance limits come from the project documents. The suggested execution gates below are team planning choices.

What the existing tests establish
---------------------------------

On December 8, 2026, all **111 existing automated tests passed** on the Windows working tree based on ``6f0b8ba``, including local changes to the marker UI and tests. This is a development baseline. Repeat against the immutable submission revision and packaged binary.

.. list-table::
   :header-rows: 1
   :widths: 24 40 36

   * - Run
     - Evidence obtained
     - Evidence still needed
   * - PythonGUI, 79 tests
     - Host logic, HDF5/ZIP, fake serial transport, numerical display helpers and **seven compiled ARM schedule/startup tests**. Python 3.12.10 with ARM GCC and Unicorn.
     - Production-size replay across the serial-to-file path, independent calibration vectors, rendered controls and real hardware.
   * - Spectrometer-Scope, 24 tests
     - Offline CSCP decoding, corruption handling, timestamp and timing interpretation, including refusal to certify sensor timing from pad data.
     - Independent detector-pin traces and production-stream measurements.
   * - Windows updater, 8 tests
     - Mock programmer checks for checksum, target/size, exclusive use, backup, readback and reset ordering. Run with a Tk-enabled Python.
     - Installation, real backup/readback, reset and streaming on the intended board.

Run from the production repository with project dependencies installed. Run ``python tools/verification/run.py`` to generate the test dashboard at ``.scratch/verification/index.html``. The PR check publishes it in the ``verification-dashboard`` artifact. Use the project's Python 3.12+ environment, Tk for the updater, ARM GCC plus its sibling binutils and Unicorn for the two embedded test classes. Inspect skipped classes explicitly. A release workflow that builds the firmware in a different job may still skip the compiled tests in its Windows job.

.. code-block:: powershell

   Push-Location PythonGUI
   python -m unittest discover -s tests -v
   Pop-Location
   python -m unittest discover -s Spectrometer-Scope -p test_scope.py -v
   python -m unittest discover -s tools/windows_release -p test_firmware_flasher.py -v

Acceptance decisions and reconciliation history
-----------------------------------------------

The table records differences identified during the initial audit. Use :doc:`requirement_matrix` to find the applicable checks and remaining evidence. Keep physical acceptance and test-tool qualification open until reviewed records exist.

.. list-table::
   :header-rows: 1
   :widths: 20 50 30

   * - Affected cases
     - Difference in the test basis
     - Decision or evidence needed
   * - TIMER, DMA, EMB-1
     - :doc:`/Requirements And Metrics` calls out a 7.388 ms ICG pulse and 10 µs SH. EMB-1 and the waveform page describe an 8 µs ICG-low pulse, 7.388 ms readout and 6 µs SH width, with 100 µs startup integration. The architecture pin table names PB0 for SH and the waveform page names PA6.
     - Identify probe points from the actual board and approve the detector-polarity timing diagram, exposure versus pulse width, and pin assignments before scoring.
   * - CTRL, DMA
     - The host integration page caps the range at 8000 µs and includes a 10000 µs rejection example. The embedded requirements and owner's manual allow whole microseconds above 8000 through 5 s. The embedded command table lists ``SET_INT``, START/STOP, PING and STATUS. The host documents ``INTEG``, and its controller tests require an acknowledgment plus a matching frame.
     - Approve a versioned command/state table covering startup, restart, command spelling, range, latch event, ACK contents and first released frame. Exercise every listed command against that table.
   * - WIRE, STREAM
     - Host ingress prescribes version 1. Production transport specifies v3 with v1/v2 compatibility. The transport page and ``tools/live_integration_check.py`` use profile ``0x00010001``, while ``ccd_timing.h`` and the production scope guide identify ``0x00010002``.
     - Identify production and legacy fixtures by firmware revision. Qualify the checker against known-good and known-bad packets for that profile before using its result.
   * - NUM, CALUI
     - The spectral corrections page describes bypass on flat-field length mismatch. The manual describes unity gain beyond a short vector. The pipeline overview describes multiplication by response while the detailed equation divides by normalized response. Bias capture is described as collecting the next frames and also as using the newest buffered frames. Shielded indices 16–28 are specified as inclusive alongside slice-like notation.
     - Approve the reference indexing, direction of correction, vector sizing and capture window. Use nonuniform vectors and different pre/post-trigger data to distinguish the outcomes.
   * - BENCH, MAP, METRIC
     - CAL-2 drift/warm-up, OPT-6 repeatability, CMP-2/3 tolerances, CMP-4 signal cutoff and the peak-center estimator lack decisions. Three reference lines cannot uniquely determine a cubic fit. The 405 and 650 nm lines alone do not demonstrate the upper end of the approximately 400–800 nm band.
     - Record reference instrument/source identities and settings, agree on fit and estimator before capture, and document endpoint evidence and acceptable interpretation of “approximately.” Leave missing limits as ``Not In Docs`` (:ref:`gap-record`).
   * - STREAM, VIEW
     - EMB-2 requires at least 10 complete frames/s for 60 s. Firmware validation also specifies zero loss over 10 minutes at nominal 125 Hz. The inspector's optional 125 fps switch uses its own 124 fps threshold. The acquisition page's 500 ms stall warning can overlap a valid 5 s exposure.
     - Keep separate results for both acquisition runs and the UI cadence. Agree on stall behavior during valid long exposures.

Cases to implement or execute
-----------------------------

Each case below specifies inputs and observations for the corresponding matrix rows. Record each obligation and variant separately. A passing helper test is evidence only for its asserted behavior. Existing test file names below resolve under ``PythonGUI/tests/`` unless another directory is given.

.. _suite-port:

PORT — opening, losing and recovering the connection
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Use an enumerated fake serial port, then a real COM port. Start with no ports, refresh, open a busy port, retry, connect, unplug during streaming and reconnect with the previous packet half-received. Inspect the state, permitted commands, thread/handle cleanup, FIFO order, sequence reset and first complete frame. Check the documented 500 ms disconnect limit at 125 Hz. Try writes while disconnected and simultaneous writes while connected. ``test_serial_transport.py`` covers blocked receivers, retry and worker shutdown. Add action gating and reconnection through the app entry point.

.. _suite-wire:

WIRE — byte stream to accepted frame
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Construct independent little-endian byte fixtures for v1, v2 and production v3. For v3 use a 32-byte header, 3694 index-coded 12-bit values, a CRC32 and 7424 bytes total. Mark indices 0, 31, 32, 3679, 3680 and 3693 distinctly. Split at every header and footer boundary, split within samples, concatenate frames and interleave 50 frames with five text lines. Include clock banners and an ADC payload containing newline and magic bytes. Compare IDs, flags, raw order, host nanosecond timestamps, profile and exposure in the parser, inspector and recording. Legacy unknown fields stay unknown. Check invalid magic/type/version, truncated packet, lengths 0/8192/8193 against the relevant version and geometry, inconsistent effective ranges, invalid exposure, ADC 4096 and bad CRC. Follow each bad input with a valid frame; only valid frames reach the downstream consumer. ``test_production_profile.py`` and ``test_integration_timing.py`` cover subsets of these partitions.

.. _suite-ctrl:

CTRL — exposure transaction
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Exercise µs, ms and s without rounding, adjacent settings and invalid entries. Cover 9, 10, an invalid short nondivisor, every legal short divisor, 8000, 8001, 10000, 32000, 32001, 5000000 and 5000001 µs. Check wire bytes, previous active metadata, pending state, ACK before/after frame, stale/mismatched ACK or frame, concurrent requests, long-exposure timeout, device error, disconnect and retry. Only the confirmed setting enters recorded timing. Compare host, compiled C and board behavior. ``test_integration_timing.py`` and ``test_ccd_timer_schedule.py`` exercise the model and range boundaries. Run the agreed command table and capture replies on the production image.

.. _suite-timer:

TIMER — compiled schedule and measured waveforms
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Run ``test_ccd_timer_schedule.py`` and ``test_ccd_startup_registers.py`` on the compiled production code. Inspect PLL/APB, timer divisors, GPIO routing, trigger source, initial counter, polarity, phase and ARR/CCR bounds at all short divisors and long-segment boundaries through 5 s. Confirm startup reports 100 µs. Perform EMB-1 at the detector with a calibrated scope, recording polarity, t1/t2/t3, fM, duty, SH, ICG and complete readout. Repeat representative short and multi-segment exposures. Record MCU-pad observations and actual detector measurements separately. The scope software's own 24 tests qualify parts of the measurement tool. Apply the agreed EMB-1 criterion before disposition.

.. _suite-dma:

DMA — acquisition, backpressure and fault recovery
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Instrument the compiled capture/USB callbacks or a hardware test build and cross-check on production hardware. Trace ICG edge, trigger, DMA start/completion, slot ID, hardware frame ID, USB submit/completion, counters and payload digest. Verify register priorities and one ordered 3694-sample DMA transfer, one sample per 2 µs, 0.5 µs initial trigger delay and the 15-cycle aperture setting at 24 MHz. Check trigger stop at IRQ entry. Verify physical sample alignment with a known optical transition and covered baseline. An inferred ADC aperture requires separate bench confirmation.

Force ADC overrun, DMA error, missed arm deadline, all slots busy, a delayed USB completion beyond 20 ms, timing fault and restart in the harness. Observe at least four independent slots, skip/drop accounting, bounded TX wait, immutable in-flight payload until completion, ordered remaining frames and correct wraparound. On a timing fault inspect all four timer enables and ADC DMA disable. Change exposure mid-frame: compare physical edge counts with published IDs to demonstrate first-frame discard after restart and reconfiguration. Keep fault-injection traces and the nominal board capture. A host ACK or successful parser run alone cannot establish these behaviors.

.. _suite-stream:

STREAM — throughput, retention and independent counts
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Replay 1000 frames spaced 8 ms apart and check the documented estimator at 125 ±1 frames/s. Replay IDs 1, 2, 3, 6, 7 (two missed), then wrap, duplicates, reordered IDs and a reconnect. Overfill the rolling buffer and check that only the newest configured number remain. While recording, slow the renderer, change averaging, pause display and load the writer. Reconcile transmitted, accepted, written, displaced-from-memory, missed and rendered totals independently. Verify every accepted frame is finalized or a capture error prevents a successful export. Capture the queue high-water mark and failure details.

Run the independent COM Inspector alone for EMB-2 (60 s, at least 10 complete frames/s and zero missing IDs), then separately run the 600 s nominal 125 Hz no-loss firmware check. On the same hardware configuration repeat with the GUI as sole COM owner and record to HDF5. Qualify both tools with known gaps and corrupted frames first. Keep per-frame IDs, geometry, CRC/flags, elapsed acquisition time and parse errors; check every frame and wrap modulo 2^32. The inspector's final sample count/flags and increasing-ID gap count alone cannot exclude a bad intermediate frame, duplicate or reorder. Use a per-frame capture or instrumented independent reader for that evidence.

.. _suite-num:

NUM — independent numerical reference vectors
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Build full-frame arrays with hand-computed expected results. Keep a byte-for-byte copy of the raw input and compare outputs of live processing, the HDF5 writer and exported CSV. Start with eight identical covered frames at 100 counts and repeat with eight distinct known frames. Put outliers at 15, 16, 28 and 29 to detect wrong shielded slices. Shift the baseline ±50. Exercise matching/mismatching profile, exposure, missing identity and vector lengths with each correction enabled and disabled. For bias-corrected shielded median 300, active sample 260 and applicable dark offset 5, expect 35 light counts. Check the zero floor and polarity.

With a gain of 2 and normalized response 0.5, 35 light counts gives 140 corrected counts. For R104, supply normalized responses of 0.0002, 0.001, 0.002 and 1. Verify QE gains of 1,000×, 1,000×, 500× and 1× respectively in live processing and dense recording. In the exact-zero case, set response to zero at 500 nm and 0.8 at the 502 nm reference. Check for finite gain of 1,000× at 500 nm, interpolated gain of 2× at 501 nm, and unity at 502 nm in both paths.

Check endpoint holds, normalization at a chosen wavelength and at peak response, and absent/invalid references. Verify full-scale 4095 counts gives 3.300 ±0.001 V at 12 bits and 3.3 V. Exercise a second configured reference, all-zero and clipped inputs, both normalization modes, 256 contiguous effective-pixel bins with 0.85 RMS + 0.15 peak, and co-registered immutable frame data and timestamps. Compare integers exactly and document floating-point tolerances from output precision before running. ``test_production_profile.py``, ``test_documented_corrections.py``, ``test_signal_overload.py`` and capture tests supply selected checks. Add independent pipeline arithmetic and stage-order fixtures.

.. _suite-map:

MAP — wavelength fit and physical indexing
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Generate exact linear and cubic reference pairs at full-frame indices, including both active ends. Cross-check evaluated wavelengths with direct polynomial arithmetic. Test the minimum degree+1 distinct references, extra points, noise, duplicates, too few points, decreasing dispersion, flat or turning maps inside the active region, and turns outside it. Verify fallback to pixel coordinates, map disable/re-enable, saved coefficients, overlay and reconstruction from the archive. ``test_wavelength_orientation.py`` covers monotonicity. In OPT-3 use the CAL-3 measured centers and a degree supported by the available points. Reserve the secondary LED for CMP-1.

.. _suite-calui:

CALUI — guided routines and saved settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Use a temporary profile and a known frame sequence. Test missing user/calibration files and restart from defaults. Capture covered bias with eight fresh frames, insufficient history, changed timing/layout, complete and cancel. Compare the saved per-index average and capture window to the reference sequence. For saturation calibration, verify matching-bias shortcut, covered prompt, temporary 1 s exposure, eight accepted white-light frames, 5% tails trimmed, 204-count spread boundary, retry, timeout, disconnect and restoration of the prior exposure. Exercise busy recording/export states. Check potential-saturation detection on either side of the three-adjacent-pixel 87.5% rule separately from real clipping, overload and the plot reference.

Walk through add/remove/recapture guided wavelengths, arrow-key one-pixel adjustment and 1× averaging override/restoration. Test fit, save, clear, cancel, invalid edits, shorter flat-field input and QE entry. For each correction verify adjacent toggle, immediate rebuild of the last trace without a new frame, preview versus saved state, Ctrl+S, and persistence after restart. ``test_saturation_capture.py`` covers capture and restoration paths. Test the actual controls and saved files as well.

.. _gap-threshold:
.. _suite-view:

VIEW — live plots, warnings and diagnostics
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Feed a paced 125 Hz stream with a known peak through the running app. Compare line/log redraws at 1×, 2×, 4× (30 FPS), 8× (15.625) and 16× (7.8125) and the waterfall cap of 10 FPS. Capture timestamps and host load. Use a deterministic clock for exact schedule assertions. Record actual GUI cadence separately; tolerance for real desktop jitter is ``Not In Docs`` (:ref:`gap-threshold`). Verify nonoverlapping arithmetic means, partial group discard on loss or metadata change, raw view and recording independence, and display pause/resume.

Check linear auto and absolute scales, immediate selector changes, six log decades, decade zoom, trace gaps at zero and the raw-to-line switch. With a 5% peak and waterfall ceiling 0.05 check full colormap intensity, fixed scaling during line auto-range, newest row at top, mirror orientation, 2/5/10/20 s history, GPU texture reuse and history reset. Check the unmodified full raw frame, both ADC rails, shielded median/delta, overload recovery, warning dismissal/reopening, last 12 diagnostics and longer disk log. ``test_live_display.py``, ``test_signal_overload.py``, ``test_production_profile.py`` and ``test_runtime_logging.py`` cover the underlying logic. Capture rendered evidence and a paused-display recording.

.. _suite-mark:

MARK — markers, zoom and FWHM
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Place, select, move, add/cancel, delete, reference/swap and clear markers on linear, log and raw traces. Use asymmetric peaks and valleys, plateaus, edge peaks and NaNs. Verify global extrema, directional search at 0/1/100% prominence, signed active-minus-reference delta, detector identity under axis reversal and mapped nm with two decimals. Drag a readout independently of its marker. In the current working tree exercise horizontal drag zoom and reset, with reversed axes and live updates. Use a triangular peak with half-height crossings between samples, compare pixel and wavelength widths independently, and withhold a width for incomplete crossings, raw or unsuitable data. ``test_spectrum_markers.py`` covers marker math and interpolation. Run the rendered interactions and cross-check a real OPT-4 line.

.. _suite-pref:

PREF — operator layout and persistence
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

At narrow and wide windows, pin settings from graph, cursor, sidebar, frame data and calibration. Change from both controls, remove/re-pin to reorder and remove the last pin. Check location, synchronization and restart persistence. Test cursor style/size/opacity, readout visibility and text size, hide/show side panel and individual frame rows, hide all rows, stop performance sampling while hidden, and distinguish immediate saves, Save Cursor Settings, Save Display Settings and Save Calibration. Verify settings survive restart at the documented Windows location and that a legacy profile loads defaults. ``test_live_display.py`` and ``test_spectrum_markers.py`` exercise stored values.

.. _suite-arch:

ARCH — full-rate recording to reproducible ZIP (SW-1, SW-4)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Supply full production packets from a deterministic outside producer, record, preview a calibration, save another, change exposure on a different frame, change display scaling, stop and export. Start a second recording and check its new scaling. Include frame-ID wrap and a gap. Inspect HDF5 independently with h5py and ZIP with standard CSV/JSON readers. Compare every sample and timestamp to the input and every stored processed array to its CSV counterpart. Verify exactly two ZIP members, the eight columns in their specified order, 3694 rows per frame, original index order, every used calibration revision and separate contiguous half-open ranges. Replot from each frame's mapped wavelength, check unknown timing as JSON null, and distinguish previewed from saved corrections. Recording uses its starting scaling throughout.

Check empty, active, failed, stopped and successful sessions, a bounded writer with a slow disk, concurrent requests, disk-full during recording and during export, temporary-file cleanup, safe retry and preservation of the source and any existing archive. Compare progress against rows grouped by frame and require completion only after atomic publication. ``test_binary_capture.py``, ``test_session_archive.py`` and timing/profile tests already cover parts of this path, including the calibration/timing join on four-sample service fixtures.

.. _suite-legacy:

LEGACY — historical capture compatibility
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The existing ``test_recording_archive_and_legacy_unknown_duration`` exercises v1, v2 and v3 by adapting a generated recording. Supplement it with an independently authored or historical fixture per schema, plus a current v4 control. Record fixture provenance and expected fields before the run. From ``PythonGUI``, invoke ``python -m backend.storage.binary_capture_cli convert <capture.h5> --csv <output.csv>`` and export the same capture as a ZIP. Compare ordered fields and values against expected data, require one stored revision for older formats and null for missing timing metadata. Exercise missing/corrupt input, a path with spaces and an unwritable destination. Keep the source checksum and the output for each schema.

.. _suite-fileui:

FILEUI — record button and Windows Save As
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Using the packaged GUI, verify Start/Stop Binary Recording text and enablement, card visibility after restart, and Export Session before, during and after recording. Cancel Save As, choose a different folder and name, export again while one is running, and test write failure then retry. Check responsiveness, whole-number status percentage, final notice and path, HDF5 preservation and absence of partial archives. Cross-check the final file against ARCH. Record screen evidence for dialog and status transitions.

.. _suite-release:

RELEASE — distributed software and service tools
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

On a clean Windows x64 user profile, build the source revision through the Windows release workflow and verify the published candidate's installer, portable ZIP, firmware manifest and SHA-256 files. Exercise both setup menu choices (including update before install), extracted launcher, Start menu, source launcher, first launch, writable data paths, existing portable configs, restart and uninstall. Perform the Kivy/HDF5 smoke check and an actual record/export from the installed app. Record release identifiers and logs.

Run ``tools/windows_release/test_firmware_flasher.py`` with its fake programmer before using a designated test board. Exercise probe discovery/selection and missing programmer. With the selected STM32F411 and ST-LINK, retain the full 512 KiB backup and digest, verify image readback and reset, then reconnect and stream. Exercise recovery on a designated recoverable board. For the scope tool replay a saved CSCP capture, inspect timing findings, export ADC CSV/plot and check failures remain visible. For the HIL generator use fixed seeds for dark, peaks, sweep, saturation and scheduled drops; verify generated truth values before using replay as an oracle. Record diagnostic versus production firmware identities.

.. _suite-metric:

METRIC — verify the acceptance calculations
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

From the production repository, run ``python tools/verification/bench_metrics.py C2 observations.json``
to score one measured source. Select the calculation and provide a JSON object with these fields:

.. list-table::
   :header-rows: 1

   * - Check
     - Observation fields
     - Result
   * - C2
     - ``prototype_nm``, ``reference_nm``
     - Signed error and the inclusive ±2 nm decision.
   * - C4
     - ``raw_counts``, ``corrected_counts`` for the same effective pixels in the same covered frame
     - Both RMS values, fractional improvement and the 50% decision. A zero raw RMS is unscorable.
   * - C5
     - ``prototype_nm``, ``prototype_counts``, ``reference_nm``, ``reference_counts``, ``minimum_reference``
     - Ratios and maximum absolute deviation on the overlapping reference grid. Supply the agreed minimum on the normalized reference scale.
   * - C6
     - ``pixel_positions``, ``wavelengths_nm`` for one source in capture order
     - Sample standard deviation and largest absolute change between consecutive captures, in both units.

Use ``record`` in place of the calculation ID to check the fields of a submitted result.
Supply the test ID, ISO date, operator, sources, reference wavelengths, exposure, calibration-map version,
bench configuration, and the declared limit, matching conditions and disposition. The executable example in
``test_bench_calculations.py`` gives the JSON field names. For a comparison, the checker resolves the reference
CSV and prototype ZIP relative to the record. A reviewer confirms that these are the right captures and that
the stated limit and decision agree with the approved specification. The PR fixtures exercise these calculations
and record checks independently of instrument acceptance.

Independently recompute C1–C6 from small auditable arrays before analyzing bench files. Examples: 600 complete frames in 60 s gives 10 FPS; additional partial frames do not count. Signed errors of −2 and +2 nm pass, ±2.01 nm fail. Interpolate both half-height crossings; 5.00 nm passes and 5.01 nm fails for narrow lines. Paired raw/corrected RMS of 10/5 gives 50%; 10/5.1 gives 49%. Flag zero raw RMS or missing crossings as unscorable. Resample offset wavelength grids, normalize each spectrum independently and mask low reference signals before division. Report ratio and largest absolute deviation. For repeatability verify sample SD (n−1), largest shift and units on repeated captures; record the reference used for “shift.” No agreed mask/limit means the affected comparison remains inconclusive.

.. _gap-board:
.. _gap-geometry:
.. _suite-board:

BOARD — physical interfaces and design review
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Separate the installed board from the proposed replacement. For the installed configuration record schematic revision, detector mount, ground/reference points and environmental conditions. Check driver polarity and detector edge times (<20 ns over the specified operating temperature), analog bandwidth (≥10 MHz), output impedance (<50 ohms), supply topology and peak-to-peak rail noise (<10 mV). Attach traces and test conditions; operating-temperature bounds absent from the basis remain open. Record slit width, grating efficiency, mirror coating and filter transmission for response characterization. Preserve enclosure geometry until OPT-2 and OPT-4 have passed. For the proposed upgrade use DB-1 schematic/layout review, ERC, DRC and costed BOM, with optional DB-2 simulation. Identify which hardware revision each claim concerns.

.. _gap-repeat:
.. _gap-comparison:
.. _suite-bench:

BENCH — instrument and optical acceptance
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Follow :doc:`procedure` in order. Bring up EMB-1/2/3, SW-1, CAL-1/2 and FIB-1. Check the SMA fiber connection, lid seal and source coupling. During Phase 1 measure the 405/520/650 nm sources individually on the reference (CAL-3), exclude clipped peaks on both instruments (EMB-4), and record ordering, band endpoints, fit residuals and FWHM (OPT-1 through OPT-4). Record the 980 nm source as an out-of-band observation. For EMB-3 compare raw and corrected RMS on identical covered frames. Keep source, fiber and bench fixed as prescribed.

Use a separate LED for CMP-1/2/3, a white LED for CMP-4, and record OPT-5 second order and OPT-6 repeatability alongside the comparison runs. Attach reference CSVs, prototype HDF5/ZIPs, calibration revisions, exposure, unclipped raw frames, replot and calculation outputs. Record observations with undefined limits as inconclusive. Deferred work includes applied instrument response characterization, SNR/linearity, order sorting/stray light suppression, the above-100-fps instrument design target and uncertainty budgets. The explicit 10-minute firmware transport check remains scheduled separately.

.. _suite-demo:

DEMO — independent operator validation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Give a teammate who did not write the application the release and :doc:`/owners_manual/operation`. For SW-2, a second person records and conceals a combination of sources; compare the operator's identifications from the displayed spectrum with the hidden list. For SW-3 have the operator connect, apply a valid exposure, use stored calibration, record, stop, export, reopen the ZIP and identify a peak using its applicable map. Record actions, assistance, obstacles and artifact paths. Score the documented workflow criterion and keep observations on the supplemental reopen/replot step separate.

.. _gap-record:
.. _suite-audit:

AUDIT — review, execution records and release decision
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Before running, freeze the source/dirty diff or release tag, firmware and package hashes, config and fixture revisions, environment and approved acceptance criteria. The software owner runs the automation, the firmware owner and bench operator collect hardware evidence, and a second reviewer checks the numerical oracle, traceability and disposition. Run discrimination cases and fault paths first where silent corruption could change a measurement.

#. **First implementation batch:** WIRE, NUM, MAP, ARCH and LEGACY. These can run offline on each change. Add a paced byte-stream-to-HDF5-to-ZIP replay with a fixed known answer. Include the compiled firmware tests in a job with ARM GCC and Unicorn and the scope and updater suites in test discovery.
#. **Integration batch:** PORT, CTRL, DMA, STREAM and rendered VIEW/MARK/CALUI/PREF/FILEUI. Use deterministic simulation for faults and scheduling, then repeat the relevant cases on the packaged app and board.
#. **Submission batch:** RELEASE, BOARD, BENCH, METRIC and DEMO on the identified candidate. Re-run relevant earlier cases after fixes. A change to bench optics, detector position, fiber or map also triggers CAL-3, OPT-1 through OPT-4 and CMP-1 per the comparison procedure.

For **each variant** record case and requirement IDs, build/hash, date, operator/reviewer, setup and stimulus, expected result and its source, actual result and units, logs/raw artifact paths, disposition, defect ID and retest link. For bench runs include board serial, calibration IDs, sources, reference wavelengths/settings, timing/profile, map revision, bench geometry and matched-condition checks. A rerun preserves the prior record. Keep test setup errors and skipped cases visible.

For the submission report, count separately (1) requirements assigned a test, (2) requirements with executed evidence for **every** clause and (3) requirements with reviewed passing evidence. List unrun items as Planned and use Pass, Fail or Inconclusive only per :doc:`procedure`. Record missing limits, unmet matched conditions, unresolved conflicts, or missing fixtures explicitly. Proposed release gate: all claimed features have passing evidence on the candidate, no unresolved silent measurement corruption or lost recording, and the reviewer lists remaining failures, missing evidence and deferred work. Report instrument targets individually. A passing automated-test count alone cannot support an optical accuracy claim.
