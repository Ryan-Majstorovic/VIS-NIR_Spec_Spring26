Final documentation review and test evidence
============================================

The local Windows run executed 157 tests. All six checks mapped to R102 and R104 passed. Three checks failed: the R053 backlog rate, R037 counter wrap, and R007/R114 effective frame count. The remaining 154 tests passed.

The PR verification dashboard records each test result, its assertions and the revision tested. Physical acceptance requires the bench and operator records in :doc:`test_plan`.

What changed in the documentation
---------------------------------

.. list-table::
   :header-rows: 1
   :widths: 21 48 31

   * - Updated pages
     - Release behavior or correction
     - Validation and remaining work
   * - :doc:`/owners_manual/operation` and :doc:`/owners_manual/index`
     - The Windows setup offers installation or firmware flashing before installation. Portable launch remains available. The live plot adds horizontal drag zoom, background double-click reset and a two-marker FWHM readout. The bracket selects the tallest enclosed peak on the full linear frame. Crossing positions interpolate in pixels before conversion to nm.
     - Setup menu and Inno recipe reviewed. The prior local installer build log records an EXE build. Marker tests exercise interpolation and invalid brackets. Run RELEASE and MARK on the packaged candidate for installed launch, pointer gestures and rendered readouts. The linked illustrated PDF is identified as the earlier edition.
   * - :doc:`/Requirements And Metrics` and :doc:`../embedded/timing_and_data_acquisition/ccd_timing_and_waveform_generation`
     - At 100 µs startup exposure the schedule has an 8 ms period, 8 µs detector ICG low, first SH rise at +0.5 µs and 6 µs SH high. The 7388 µs number describes line readout. The master is nominally 2 MHz at 50% duty.
     - ``ccd_timing.h`` and compiled schedule/register tests support the configuration. Close EMB-1 with calibrated detector-pin traces.
   * - :doc:`../embedded/system_control_and_hardware_interface/driver_board_and_sensor_interface`, MCU architecture and timing calibration
     - SH uses MCU PA6. The detector has ICG at pin 3, master clock at 4, SH at 5, OS video at 21 and ground at 22. The former detector table assigned OS to a clock pin.
     - Toshiba's package pin table and the firmware pin allocation establish the two reference points. Confirm board routing on the actual board. `Toshiba TCD1304DG datasheet, printed page 2 <https://toshiba.semicon-storage.com/info/docget.jsp?did=13709&prodName=TCD1304DG>`_.
   * - :doc:`../host_pc/device_control_and_acquisition_coordination/integration_time_control` and :doc:`../embedded/system_control_and_hardware_interface/command_protocol_and_state_machine`
     - Short settings divide 8000 µs exactly. Any whole microsecond above 8000 through 5,000,000 is supported. The production command is ``INTEG <us>``. Firmware automatically begins streaming. A pending request becomes applied after a matching ACK and qualifying frame. The former START/STOP, SET_INT, PING and STATUS table described unavailable commands.
     - ``PollTimingCommands``, ``IntegrationControl``, host boundary/state tests and compiled C validation. Board timing, first-frame discard and USB delivery remain DMA/CTRL checks.
   * - :doc:`../host_pc/primary_data_pipeline/ingress_and_adc_reconstruction` and :doc:`../embedded/usb_transport_and_verification/usb_cdc_stream_and_packetization`
     - CCD1 v1/v2/v3 have 24/28/32-byte headers. V3 production packets include CRC32, exposure and profile, and total 7424 bytes. The production profile is 0x00010002. Preserve the identity received in older captures.
     - Parser, firmware header, fragmentation, metadata and CRC tests reviewed. Existing v3 test fixtures often use 0x00010001. For a current board sweep use ``Spectrometer-Scope/production_check.py``. The separate ``tools/live_integration_check.py`` hardcodes the earlier identity and requires requalification before use on this candidate.
   * - :doc:`../host_pc/device_control_and_acquisition_coordination/connection_management`
     - A spawned COM worker owns the port. A reader thread fills a bounded FIFO and separate pipes serve commands and streamed bytes.
     - ``test_serial_transport.py`` exercises a blocked receiver, ordered writes, error/retry and process shutdown using a fake serial port. Physical reconnect remains PORT.
   * - :doc:`../host_pc/primary_data_pipeline/spectral_corrections`, bias/dark and calibration settings
     - Flat-field gains use full-frame indices with unity beyond a short input vector. The shielded median uses 13 samples (Python slice 16:29). Covered capture takes recent buffered frames. QE division uses interpolated normalized response.
     - The shielded-median and short-vector checks have independent expected values. The R104 tests verify zero response, midpoint interpolation, and the 1,000× implementation cap in live processing and dense recordings.
   * - :doc:`software_verification` and :doc:`requirement_matrix`
     - The matrix links a requirement to its observed test evidence. The dashboard also lists tests without a direct matrix link and requirements awaiting dedicated evidence.
     - The runner checks unique row IDs, row counts per defining page and named test references before assigning an overall passing result.

R104 decision and verification
------------------------------

On December 8, 2026, the project folded R105 into R104. R104 requires finite
QE correction even at zero response. The implementation uses a minimum
normalized divisor of 0.001, giving a maximum QE gain of 1,000×. The
dashboard maps the live and dense-recording boundary checks and the exact-zero
test to R104. The zero-response test also checks the interpolated midpoint and
the reference wavelength, with expected gains of 1,000×, 2× and 1× across
the three samples.

R102 frame retention and performance
------------------------------------

The host publishes a read-only spectrum for each display update. Changing
calibration publishes a replacement. The R102 regression test retains the
original frame and a state snapshot while switching a two-frame average
from absolute to peak scaling. It checks both display curves against the
expected values and verifies the original record, raw counts and timestamp.
The model also isolates its samples from subsequent edits to an input list.

The table reports one before-and-after benchmark on the same Windows host
with Python 3.12.14. Each operation used a full 3,694-sample frame, 20 warm-up
calls and 500 timed calls. Times are milliseconds at the 95th percentile.

.. list-table::
   :header-rows: 1

   * - Operation
     - Before
     - After
   * - Build a live spectrum
     - 2.61
     - 2.32
   * - Rebuild a spectrum for display
     - 5.16
     - 2.42
   * - Read an application snapshot including the spectrum
     - 2.47
     - 0.03

In a separate 10-second run, a synthetic source sent 1,250 CRC-protected
packets at 125 Hz through the acquisition worker with HDF5 recording active.
Every recorded frame ID and raw sample matched the input in both runs.
Backend display publication averaged 29.95 Hz before and 29.97 Hz after.
The 95th-percentile publication interval was 41.13 ms before and 41.67 ms
after. Repeat with ``python tools/verification/benchmark_frames.py`` from
the production repository. Physical USB delivery and on-screen redraw timing
require the STREAM and VIEW checks on the instrument.

Release discrepancies still requiring disposition
--------------------------------------------------

**R020 · ADC sampling phase.** The acquisition specification calls for a
0.5 µs initial trigger delay after ICG rise. Profile 0x00010002 advances the
internal TIM2 trigger relative to the previous profile, uses initial counter
173, and leaves PA5 in analog mode. The timing header gives an estimated
hold position of 187.5 ns into the associated master-clock high pulse.
These quantities use different reference edges. The firmware owner must
identify the test points, capture detector-side video and clocks, and review
the trigger/hold relationship before reporting physical phase accuracy.

**STREAM · rate, loss and stall.** The 60 s ≥10 complete frames/s acceptance
test and the 600 s nominal 125 Hz zero-loss transport test have different
purposes. The inspector checks geometry and flags for each decoded frame and
reports rejected frames separately from its measured rate. Preserve IDs, flags, geometry and CRC per
frame. Validate stall reporting at the maximum legal exposure. Record
thermal, electrical and optical evidence against the corresponding hardware
revision. Validation of a register setting cannot qualify the assembled board.

The dashboard reports the R053 backlog check and the R007/R114 and R037 COM inspector checks individually. The performance benchmark independently compares the recorded frame IDs and raw samples with its synthetic input.

Disposition of missing documentation
------------------------------------

Each tagged source entry below has an owner and a closure artifact. The owner
is a project role. Until the artifact is reviewed, the value remains open.
For observation-only items report the measured value and conditions. Use the
existing Inconclusive disposition when the required limit is unavailable.

.. _gap-geometry:

Bench geometry and optical throughput
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* **Optics lead, as-built inspection.** Annotate the interior photo with identified elements, photograph the fiber-to-slit mount, measure slit width and both mirror focal lengths, and record grating mounting angle, detector position/tolerance and caliper dimensions. Tie each result to the installed bench and configuration. The rough 7 cm photographic estimate and the candidate grating's vendor curve remain reference data.
* **Optics lead, derived acceptance angle.** Use measured clear aperture and focal length to evaluate acceptance versus the 0.22 NA fiber. Record applicable mirror coating, filter transmission and grating efficiency provenance. For coverage keep the fixed configuration, calibrated effective-pixel endpoints and long-wavelength evidence with OPT-2. The source labels 405 and 650 nm alone leave the upper endpoint undemonstrated.

.. _gap-repeat:

Repeatability and warm-up
~~~~~~~~~~~~~~~~~~~~~~~~~

* **Bench lead and client reviewer, CAL-2/OPT-6.** Record time series after switch-on and repeated peak positions after reconnect and power-cycle. Agree on the allowed warm-up drift, stabilization interval and repeatability limit before scoring. Store sample SD and largest shift for each source in pixels and nm. The software's estimator cannot set the customer's limit.

.. _gap-comparison:

Reference setup and comparison criteria
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* **Measurement lead, CAL-3/OPT-3/CMP-1.** Identify the reference spectrometer, settings and averaging, the individual calibration sources, secondary LED and white LED. Save the reference CSVs and matched prototype captures. Record the estimator used for peak center and the selected fit order with its reference pairs. The app supports polynomial fitting, but a specific run needs its actual fit revision. Three independent pairs support degree at most two.
* **Measurement lead and reviewer, CMP-2/3/4.** Predeclare any acceptable LED width difference, normalized deviation and minimum reference signal used for ratios. Keep the two comparison grids, interpolation, signal mask and outputs. Broadband response remains characterization until a limit is approved.

.. _gap-threshold:

Detector warning and display performance
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* **Electronics and software leads.** Characterize shielded-reference shifts against covered and illuminated frames at the actual timing profile. Existing warning heuristics have regression tests. An absolute sensor-specific overload acceptance limit needs bench evidence. Keep that limit separate from ADC clipping and the calibrated near-saturation rule.
* **Host lead, VIEW.** Record cadence and jitter by averaging factor, graph mode and PC workload. Obtain a real-desktop tolerance if a physical redraw-rate pass is required. Deterministic scheduler tests provide software evidence.

.. _gap-record:

Evidence retention and scoring
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* **Submission owner.** Record the authoritative location, naming convention, retention period and reviewer for bench originals and derived files. An Actions artifact is a per-run software record. It cannot substitute for a team retention decision covering original CSV, HDF5, scope and optical data. The generic missing-limit references in the plan and procedure describe the scoring rule.

.. _gap-board:

Replacement-board design
~~~~~~~~~~~~~~~~~~~~~~~~~

* **Hardware lead, DB-1/DB-2.** Record the replacement board's selected MCU in the reviewed schematic and costed BOM, or explicitly retain it as an undecided design option. Attach ERC/DRC and any optional analog simulation. STM32F411 identifies the installed production design.

Using the PR dashboard
----------------------

Open the PR's **Checks → Verify software and documentation**. The job summary
lists counts and failed test IDs. Open the workflow's **verification-dashboard**
artifact, extract it and open **index.html**. The report is self-contained.
Use **Test results** to filter by suite or status and expand any test for its
body, source location, elapsed time, reached assertion lines and failure
details. Under **Requirements**, search a matrix ID such as **R104** to see
the linked tests or the outstanding planned case. A reached assertion line
shows where execution got to. Review the inputs and expected values to judge
the strength of the check. The count excludes assertions inside helpers.
The artifact also contains machine-readable results and the Sphinx site.

To reproduce from the production repository on Windows with Python 3.12+,
install the desktop dependencies, Tk, Unicorn and ARM GCC/binutils. Set
``ARM_GCC`` to the compiler executable if CubeIDE is outside its normal
location. Run ``python tools/verification/run.py`` and open
``.scratch/verification/index.html``. The runner returns a failing exit code
on failed, skipped or unexecuted tests, broken test references or an empty suite.
Sphinx warnings also fail the GitHub job.

The workflow runs on pull requests, merge queue updates and manual dispatch.
After its first hosted run, the repository administrator can select
**Verify software and documentation** as a required status check in the
target branch's ruleset. The workflow file supplies the check. GitHub branch
settings enforce it. `GitHub protected branches <https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches>`_.
