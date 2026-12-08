Verification requirements matrix
================================

This register covers the **138 explicit requirement blocks** in the December 8 working tree. Each row identifies the source, the behavior to verify, the case to execute and a representative existing assertion where one was identified. A block with multiple clauses needs evidence for every clause. Read the linked source for the full wording, conditions and rationale. The eleven instrument targets, operator workflows and release tools are indexed below as well.

The linked case names open the procedures in :doc:`software_verification`. Numbered instrument tests use the existing :doc:`test_plan`. A named test function is a starting point for evidence. Its presence does not close an entire requirement. **Open** means a dedicated assertion, review, instrument record or operator run is still needed. Function names are searchable as written in the source. Use the source UUID when it directly labels the requirement. Where the spec labels only a section or assigns no dedicated UUID, the linked page and row description locate it. The R-numbers below are stable register keys for future runs.

Instrument targets
------------------

Use the dispositions in :doc:`/Requirements And Metrics`. A firmware endurance result and a desktop test result are recorded separately from these instrument targets.

.. list-table::
   :header-rows: 1

   * - Instrument target
     - Evidence and criterion
   * - Wavelength range
     - OPT-2. Record effective-array endpoints against the approved approximately 400–800 nm band.
   * - Wavelength accuracy
     - OPT-3 and CMP-1. Absolute error ≤2 nm for calibration sources and for an independent LED.
   * - Resolution
     - OPT-4. FWHM ≤5 nm on each narrow calibration line.
   * - Signal level
     - EMB-4. Verify peaks remain below ADC full scale under measurement conditions.
   * - Detector geometry
     - EMB-2. Verify 3648 effective pixels in every accepted measurement frame.
   * - CCD timing
     - EMB-1. Attach detector-pin traces and the approved timing interpretation from TIMER.
   * - Frame transfer
     - EMB-2. At least 10 complete frames/s for 60 s, with zero missed IDs.
   * - Dark correction
     - EMB-3. At least 50% reduction in RMS on the same covered frames.
   * - Repeatability
     - OPT-6. Report pixel and wavelength shifts after reconnect and power cycle. Limit ``Not In Docs`` (:ref:`gap-repeat`).
   * - Export
     - SW-1. Replot a completed ZIP. SW-4 additionally checks calibration and timing joins.
   * - Usability
     - SW-3. A non-author completes the manual workflow without code or hardware changes.


Calibration And Characterization
--------------------------------

Source: :doc:`/Calibration And Characterization`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R001
     - Reference-measured fit points
     - OPT-3, CAL-3
     - ``test_changed_reference_points_require_refit_before_saving_wavelength_axis`` — Verify reference wavelengths against the actual calibration-source records.
   * - R002
     - Bias and dark compatibility
     - :ref:`NUM <suite-num>`, :ref:`ARCH <suite-arch>`
     - ``test_legacy_calibration_bypassed_consistently_in_live_and_recorded_data``
   * - R003
     - Full raw trace and shielded statistics
     - :ref:`VIEW <suite-view>`
     - ``test_flat_light_response_does_not_become_verified_dark``
   * - R004
     - Raw counts and per-frame timing identity
     - :ref:`ARCH <suite-arch>`, SW-4
     - ``test_profile_preserved_in_hdf5_and_archive``

Requirements And Metrics
------------------------

Source: :doc:`/Requirements And Metrics`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R005
     - Evidence before claiming a target
     - :ref:`AUDIT <suite-audit>`
     - ``test_bench_disposition_requires_complete_record_matching_conditions_and_documented_limit`` — Review the listed test, raw measurements and approved target before claiming instrument acceptance.

Embedded System Overview
------------------------

Source: :doc:`/subsystems/embedded/overview`.

Implementation or review evidence: ``CCD-Driver-Code/STM32F411_Basic/Core/Src/main.c``.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R006
     - Ordered effective pixels at all exposures (``1c3c578d-65bf-40f8-beac-096c444a4db6``)
     - :ref:`DMA <suite-dma>`, :ref:`WIRE <suite-wire>`
     - ``test_production_packet_preserves_full_active_pixel_order``, ``test_emitted_packet_header_order_crc_and_usb_wait_deadline`` — Simulated sample order. Confirm detector-side alignment on the assembled instrument.
   * - R007
     - Complete packets, IDs, duration and rate (``a1100223-1001-4001-8001-001122334403``)
     - :ref:`WIRE <suite-wire>`, :ref:`STREAM <suite-stream>`
     - ``test_production_packet_preserves_full_active_pixel_order``, ``test_inspector_rate_counts_only_complete_effective_frames`` — Requires a timed physical stream run.

Command Protocol and State Machine
----------------------------------

Source: :doc:`/subsystems/embedded/system_control_and_hardware_interface/command_protocol_and_state_machine`.

Implementation or review evidence: ``CCD-Driver-Code/STM32F411_Basic/Core/Src/main.c``.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R008
     - Short divisors and long exposure bounds (``55b050ce-51de-43f6-8d3b-14c55b84a56c``)
     - :ref:`CTRL <suite-ctrl>`, :ref:`TIMER <suite-timer>`
     - ``test_c_validation_matches_host``
   * - R009
     - Latch after physical frame completion (``df5d194e-c5ac-4de3-9d86-009e7d1a4864``)
     - :ref:`DMA <suite-dma>`, :ref:`CTRL <suite-ctrl>`
     - ``test_idle_deadline_and_completed_frame_gate_reconfiguration`` — Verify the physical boundary on the board.
   * - R010
     - Discard first physical frame on change or restart (``3d8bc45f-d537-43b1-baaa-da4b2cb81839``)
     - :ref:`DMA <suite-dma>`
     - ``test_dma_transfer_and_first_frame_discard_then_publish``, ``test_idle_deadline_and_completed_frame_gate_reconfiguration``

Driver Board and Sensor Interface
---------------------------------

Source: :doc:`/subsystems/embedded/system_control_and_hardware_interface/driver_board_and_sensor_interface`.

Implementation or review evidence: board schematic/layout and detector measurements.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R011
     - Clock rise and fall below 20 ns (``d91c13ac-3dac-42fd-86c1-b4718036bdfa``)
     - :ref:`BOARD <suite-board>`
     - Open — Measure on the board with calibrated electrical instruments.
   * - R012
     - Analog bandwidth and output impedance (``fdcdfc53-48da-4902-86cf-647843e7531a``)
     - :ref:`BOARD <suite-board>`
     - Open — Measure on the board with calibrated electrical instruments.
   * - R013
     - Supply domains and rail noise (``b1cd887c-fc7e-4b00-a531-704d86be2a52``)
     - :ref:`BOARD <suite-board>`
     - Open — Measure on the board with calibrated electrical instruments.

Microcontroller and Firmware Architecture
-----------------------------------------

Source: :doc:`/subsystems/embedded/system_control_and_hardware_interface/microcontroller_and_firmware_architecture`.

Implementation or review evidence: ``CCD-Driver-Code/STM32F411_Basic/Core/Src/main.c``.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R014
     - 25 MHz crystal, PLL and APB clocks (``25a8523c-d3df-4cb0-8b88-fa340ac5105a``)
     - :ref:`TIMER <suite-timer>`
     - ``test_hse_pll_and_bus_clock_configuration`` — Measure oscillator stability.
   * - R015
     - Acquisition interrupt priorities (``cca27ba8-11cc-4a99-9d5b-1580d5d3b0a3``)
     - :ref:`DMA <suite-dma>`
     - ``test_acquisition_interrupts_preempt_usb``
   * - R016
     - Stop all timers and ADC DMA on timing fault (``fe67059f-543c-411c-94be-bc1d01edd4b2``)
     - :ref:`DMA <suite-dma>`
     - ``test_timing_fault_shutdown_stops_four_timers_and_adc_dma``

ADC and DMA Acquisition
-----------------------

Source: :doc:`/subsystems/embedded/timing_and_data_acquisition/adc_and_dma_acquisition`.

Implementation or review evidence: ``CCD-Driver-Code/STM32F411_Basic/Core/Src/main.c``.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R017
     - ADC1 triggered from TIM2 TRGO (``d305ba7d-3dc7-44a5-8ad4-225d17863e93``)
     - :ref:`TIMER <suite-timer>`, :ref:`DMA <suite-dma>`
     - ``test_real_startup_polarity_phase_and_independent_trigger_routing``
   * - R018
     - 3694 transfers into SRAM via DMA2 stream 0 (``eb1bc617-2400-4e98-ae6f-28a2470fd8c3``)
     - :ref:`DMA <suite-dma>`
     - ``test_dma_transfer_and_first_frame_discard_then_publish``, ``test_adc_aperture_and_dma_stream_configuration`` — Physical DMA writes require board evidence.
   * - R019
     - Indices 32 through 3679 remain ordered (``b6ca76bf-8875-4ff8-8077-315e8fc1a1be``)
     - :ref:`DMA <suite-dma>`, :ref:`WIRE <suite-wire>`
     - ``test_production_packet_preserves_full_active_pixel_order``, ``test_emitted_packet_header_order_crc_and_usb_wait_deadline`` — Confirm the physical detector sequence.
   * - R020
     - ADC phase, rate and sample aperture
     - :ref:`DMA <suite-dma>`, :ref:`TIMER <suite-timer>`
     - ``test_adc_aperture_and_dma_stream_configuration``, ``test_real_startup_polarity_phase_and_independent_trigger_routing`` — Measure physical ADC phase and rate on the board.
   * - R021
     - IRQ stops triggers and rejects overrun/error
     - :ref:`DMA <suite-dma>`
     - ``test_dma_irq_rejects_adc_overrun_and_dma_transfer_error``
   * - R022
     - Pre-arm or skip on unavailable slot/deadline
     - :ref:`DMA <suite-dma>`
     - ``test_frame_slots_preserve_inflight_data_and_count_skipped_capture``, ``test_idle_deadline_and_completed_frame_gate_reconfiguration``
   * - R023
     - First capture discarded after reconfiguration
     - :ref:`DMA <suite-dma>`
     - ``test_dma_transfer_and_first_frame_discard_then_publish``, ``test_idle_deadline_and_completed_frame_gate_reconfiguration``

CCD Timing and Waveform Generation
----------------------------------

Source: :doc:`/subsystems/embedded/timing_and_data_acquisition/ccd_timing_and_waveform_generation`.

Implementation or review evidence: ``CCD-Driver-Code/STM32F411_Basic/Core/Inc/ccd_timing.h``.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R024
     - Continuous 2 MHz master at 50 percent duty (``2e8241fc-5a5c-4f81-a134-93128e88703e``)
     - :ref:`TIMER <suite-timer>`, EMB-1
     - ``test_master_clock_is_high_at_ccd_icg_rising``
   * - R025
     - 6 µs detector SH at every valid setting (``b2c3014d-f0cc-4941-81e7-09fb6163d08a``)
     - :ref:`TIMER <suite-timer>`, EMB-1
     - ``test_sh_phase_and_width_at_detector_for_every_short_setting``
   * - R026
     - 8 µs ICG low, including long segments (``74a5107f-b5cb-4448-9b43-b93dadbeacfc``)
     - :ref:`TIMER <suite-timer>`, EMB-1
     - ``test_icg_preserves_high_time_after_driver_inversion``
   * - R027
     - First SH phase and pulse width
     - :ref:`TIMER <suite-timer>`, EMB-1
     - ``test_sh_phase_and_width_at_detector_for_every_short_setting``
   * - R028
     - 100 µs startup integration
     - :ref:`TIMER <suite-timer>`
     - ``test_dma_transfer_and_first_frame_discard_then_publish`` — Confirm the first streamed exposure on the assembled board.
   * - R029
     - Full exposure domain and short divisibility (``f805db53-c28c-4f0f-ba98-548d34a9c887``)
     - :ref:`CTRL <suite-ctrl>`, :ref:`TIMER <suite-timer>`
     - ``test_c_validation_matches_host``
   * - R030
     - MCU versus sensor measurements and optical attribution
     - :ref:`TIMER <suite-timer>`, :ref:`BOARD <suite-board>`
     - ``test_sensor_timing_is_never_certified_from_mcu_pads``

Frame Synchronization and Buffer Management
-------------------------------------------

Source: :doc:`/subsystems/embedded/timing_and_data_acquisition/frame_synchronization_and_buffer_management`.

Implementation or review evidence: ``CCD-Driver-Code/STM32F411_Basic/Core/Src/main.c``.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R031
     - At least four independent frame slots (``bf57f934-133b-4e83-a1c8-ec0e87f2998c``)
     - :ref:`DMA <suite-dma>`
     - ``test_frame_slots_preserve_inflight_data_and_count_skipped_capture``
   * - R032
     - 32-bit hardware frame identity (``e95ad698-a600-402e-b969-a615ca2c1e98``)
     - :ref:`DMA <suite-dma>`, :ref:`STREAM <suite-stream>`
     - ``test_physical_frame_counter_wraps_at_32_bits``
   * - R033
     - No free slot increments drop count and skips acquisition (``61aabab6-c64e-45b6-a3f9-817e67eb0975``)
     - :ref:`DMA <suite-dma>`
     - ``test_frame_slots_preserve_inflight_data_and_count_skipped_capture``
   * - R034
     - Keep timed-out USB payload owned until completion
     - :ref:`DMA <suite-dma>`
     - ``test_frame_slots_preserve_inflight_data_and_count_skipped_capture``, ``test_emitted_packet_header_order_crc_and_usb_wait_deadline`` — Verify delayed endpoint completion in the board main loop.
   * - R035
     - Send oldest complete frame under backpressure
     - :ref:`DMA <suite-dma>`
     - ``test_real_startup_polarity_phase_and_independent_trigger_routing`` — The zero and one cases exercise oldest-ready selection, including across a counter wrap.

Firmware Validation and Traceability
------------------------------------

Source: :doc:`/subsystems/embedded/usb_transport_and_verification/firmware_validation_and_traceability`.

Implementation or review evidence: ``CCD-Driver-Code/STM32F411_Basic/Core/Inc/ccd_timing.h`` and ``CCD-Driver-Code/STM32F411_Basic/Core/Src/main.c``.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R036
     - Compiled schedule regression before deployment (``08045c78-d973-4c2f-a247-f58f22e80f6f``)
     - :ref:`TIMER <suite-timer>`, :ref:`RELEASE <suite-release>`
     - ``test_preload_rotation_and_physical_edges``
   * - R037
     - Ten-minute zero-loss nominal run (``13631f48-c35c-4201-8a5d-57212e603bb4``)
     - :ref:`STREAM <suite-stream>`
     - ``test_inspector_detects_missing_frame_across_32_bit_counter_wrap`` — Retain the independent ten-minute nominal-rate hardware run.
   * - R038
     - Bidirectional firmware requirement, code and test register (``e7b83cd7-cc78-4db0-a21f-fe31ed8cce03``)
     - :ref:`AUDIT <suite-audit>`
     - ``test_embedded_matrix_links_resolve_to_specifications_code_and_planned_cases`` — Review the meaning and sufficiency of each linked procedure.

Timing and Frame Calibration
----------------------------

Source: :doc:`/subsystems/embedded/usb_transport_and_verification/timing_and_frame_calibration`.

Implementation or review evidence: ``CCD-Driver-Code/STM32F411_Basic/Core/Inc/ccd_timing.h`` and ``CCD-Driver-Code/STM32F411_Basic/Core/Src/main.c``.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R039
     - Calibrated 1.998–2.002 MHz measurement (``0c19e046-af76-4b46-a595-ec5987fc0243``)
     - :ref:`TIMER <suite-timer>`, EMB-1
     - ``test_short_resolved_fragment_does_not_certify_master_frequency`` — Qualifies the analyzer. Measure the clock with a calibrated instrument.
   * - R040
     - Dark baseline and physical effective-pixel sequence (``8f6e3d36-b24c-42b8-8466-d5e00c683c7d``)
     - :ref:`DMA <suite-dma>`, EMB-3
     - ``test_flat_trace_does_not_identify_optical_pixel_boundary`` — Qualifies the analyzer. Collect dark and illuminated signals.
   * - R041
     - Serial, revision, calibration IDs and readings (``35904598-12ed-4eec-b319-c40361031432``)
     - :ref:`AUDIT <suite-audit>`
     - Open — Inspect the identifiers, settings and original artifacts from the actual run.
   * - R042
     - ICG high contains 7388 µs readout
     - :ref:`TIMER <suite-timer>`, EMB-1
     - ``test_icg_preserves_high_time_after_driver_inversion`` — Checks the compiled schedule. Measure the high interval at the detector.
   * - R043
     - Detector-side t1, t2 and t3 limits
     - :ref:`TIMER <suite-timer>`, EMB-1
     - ``test_sh_high_at_icg_rise_is_a_failure``

USB CDC Stream and Packetization
--------------------------------

Source: :doc:`/subsystems/embedded/usb_transport_and_verification/usb_cdc_stream_and_packetization`.

Implementation or review evidence: ``CCD-Driver-Code/STM32F411_Basic/Core/Src/main.c`` and ``CCD-Driver-Code/STM32F411_Basic/USB_DEVICE/App/usbd_cdc_if.c``.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R044
     - Production CCD1 v3 header (``80007f60-67aa-4f64-9922-9bf326fd33cb``)
     - :ref:`WIRE <suite-wire>`
     - ``test_emitted_packet_header_order_crc_and_usb_wait_deadline``
   * - R045
     - 7424 bytes at nominal short-exposure rate (``194d547e-2f1f-4d23-bf4e-f2526126af9f``)
     - :ref:`STREAM <suite-stream>`
     - ``test_emitted_packet_header_order_crc_and_usb_wait_deadline`` — Packet size is exercised. Physical throughput requires the nominal-rate run.
   * - R046
     - USB transmit wait bounded at 20 ms (``e232dd13-4771-4353-b59d-3d07255ff15a``)
     - :ref:`DMA <suite-dma>`
     - ``test_emitted_packet_header_order_crc_and_usb_wait_deadline``
   * - R047
     - Header, payload and CRC serialization
     - :ref:`WIRE <suite-wire>`
     - ``test_fragmentation_crc_rejection_and_recovery``
   * - R048
     - Reject v3 CRC, geometry, exposure and ADC violations
     - :ref:`WIRE <suite-wire>`
     - ``test_valid_crc_does_not_accept_out_of_range_adc``
   * - R049
     - Legacy v1/v2 with unknown profile
     - :ref:`WIRE <suite-wire>`
     - ``test_fragmented_mixed_versions_and_responses``

Host PC System Overview
-----------------------

Source: :doc:`/subsystems/host_pc/overview`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R050
     - 125 Hz ingestion with independent live redraw (``a1100223-1001-4001-8001-001122334401``)
     - :ref:`STREAM <suite-stream>`, :ref:`VIEW <suite-view>`
     - ``test_independent_deadline_hits_nominal_rates``
   * - R051
     - Preserve ordered raw counts through all processing (``a1100223-1001-4001-8001-001122334402``)
     - :ref:`NUM <suite-num>`, :ref:`ARCH <suite-arch>`
     - ``test_mean_keeps_fractional_counts_and_original_packet``

Acquisition Session Control
---------------------------

Source: :doc:`/subsystems/host_pc/device_control_and_acquisition_coordination/acquisition_session_control`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R052
     - Counter continuity and missed events (``c2d3e4f5-a6b7-48c9-d0e1-223344556602``)
     - :ref:`STREAM <suite-stream>`
     - ``test_frame_counter_wrap_and_forward_gap_report_only_missing_frames``
   * - R053
     - Rolling rate from received timestamps (``c2d3e4f5-a6b7-48c9-d0e1-223344556603``)
     - :ref:`STREAM <suite-stream>`
     - ``test_stream_rate_uses_arrival_times_when_the_worker_drains_a_backlog``
   * - R054
     - Full-rate background recording independent of display (``c2d3e4f5-a6b7-48c9-d0e1-223344556604``)
     - :ref:`STREAM <suite-stream>`, :ref:`ARCH <suite-arch>`
     - ``test_full_rate_recording_preserves_frames_without_display_publication``

Command Status Handling
-----------------------

Source: :doc:`/subsystems/host_pc/device_control_and_acquisition_coordination/command_status_handling`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R055
     - Separate text lines from frame payload (``e4f5a6b7-c8d9-40e1-f2a3-445566778802``)
     - :ref:`WIRE <suite-wire>`
     - ``test_fragmented_mixed_versions_and_responses``
   * - R056
     - Classify firmware banners and show diagnostics (``e4f5a6b7-c8d9-40e1-f2a3-445566778803``)
     - :ref:`WIRE <suite-wire>`, :ref:`VIEW <suite-view>`
     - ``test_connect_discards_partial_packet_and_resets_counter_baseline`` — Checks banner classification and diagnostic state. Inspect the diagnostic display during the operator run.
   * - R057
     - Synchronized ASCII line command (``e4f5a6b7-c8d9-40e1-f2a3-445566778804``)
     - :ref:`CTRL <suite-ctrl>`, :ref:`PORT <suite-port>`
     - ``test_frame_before_ack_and_busy``

Connection Management
---------------------

Source: :doc:`/subsystems/host_pc/device_control_and_acquisition_coordination/connection_management`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R058
     - Connection states and action gating (``b1c2d3e4-f5a6-47b8-c9d0-112233445502``)
     - :ref:`PORT <suite-port>`
     - ``test_open_error_leaves_transport_ready_to_retry``
   * - R059
     - Background reads and FIFO delivery (``b1c2d3e4-f5a6-47b8-c9d0-112233445503``)
     - :ref:`PORT <suite-port>`
     - ``test_worker_commands_and_stream_survive_a_blocked_receiver``
   * - R060
     - Reset parser and counter tracking on reconnect (``b1c2d3e4-f5a6-47b8-c9d0-112233445504``)
     - :ref:`PORT <suite-port>`, :ref:`WIRE <suite-wire>`
     - ``test_connect_discards_partial_packet_and_resets_counter_baseline``

Integration Time Control
------------------------

Source: :doc:`/subsystems/host_pc/device_control_and_acquisition_coordination/integration_time_control`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R061
     - Host exposure limits and short-setting divisibility (``d3e4f5a6-b7c8-49d0-e1f2-334455667702``)
     - :ref:`CTRL <suite-ctrl>`
     - ``test_long_settings_and_bounds``
   * - R062
     - Wire command formatting (``d3e4f5a6-b7c8-49d0-e1f2-334455667703``)
     - :ref:`CTRL <suite-ctrl>`
     - ``test_frame_before_ack_and_busy``
   * - R063
     - TIM4 boundary for register changes (``d3e4f5a6-b7c8-49d0-e1f2-334455667704``)
     - :ref:`CTRL <suite-ctrl>`, :ref:`DMA <suite-dma>`
     - ``test_idle_deadline_and_completed_frame_gate_reconfiguration`` — Verify measured timing on the board.
   * - R064
     - Pending and Applied confirmation (``d3e4f5a6-b7c8-49d0-e1f2-334455667705``)
     - :ref:`CTRL <suite-ctrl>`
     - ``test_confirmation_requires_ack_and_matching_frame``

Calibration and User Settings
-----------------------------

Source: :doc:`/subsystems/host_pc/operator_application/calibration_and_user_settings`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R137
     - Import component CSVs with mapped columns and units, and list sample gaps strictly greater than 5 nm
     - :ref:`NUM <suite-num>`
     - ``test_component_import_preview_pixel_table_jump_and_persist``, ``test_vendor_preamble_reordered_columns_units_and_quoted_separator``, ``test_headerless_tab_file_and_strict_gap_boundary_across_full_curve``
   * - R065
     - Average configured covered frames (``c5d6e7f8-a9b0-41c2-d3e4-556677889902``)
     - :ref:`CALUI <suite-calui>`, :ref:`NUM <suite-num>`
     - ``test_bias_reference_is_the_per_pixel_mean_of_covered_frames``, ``test_guided_bias_capture_saves_only_the_configured_recent_frames`` — Confirm the physical detector is covered during CAL.
   * - R066
     - Immediately rebuild latest live spectrum on calibration changes (``c5d6e7f8-a9b0-41c2-d3e4-556677889903``)
     - :ref:`CALUI <suite-calui>`
     - ``test_calibrated_scale_uses_shared_fifth_percentile_floor_only_in_absolute_mode``
   * - R067
     - Correction toggles beside reference data (``3f2d98b8-acfe-4a49-8f4b-5a1477de2946``)
     - :ref:`CALUI <suite-calui>`
     - ``test_each_calibration_switch_shares_a_card_with_its_reference``
   * - R068
     - Validated save of manual corrections (``a3485999-8f38-4e22-889c-c16980c4768d``)
     - :ref:`CALUI <suite-calui>`
     - ``test_save_rejects_nonfinite_input_then_persists_valid_manual_corrections``
   * - R069
     - Order, fit status and refit before save (``7bf9d32a-b2e6-4cc8-8b0e-c0280c4d1e72``)
     - :ref:`MAP <suite-map>`, :ref:`CALUI <suite-calui>`
     - ``test_changed_reference_points_require_refit_before_saving_wavelength_axis``
   * - R070
     - Persistent user/calibration files and defaults (``c5d6e7f8-a9b0-41c2-d3e4-556677889904``)
     - :ref:`CALUI <suite-calui>`
     - ``test_older_config_loads_cursor_defaults_and_saves_only_cursor_changes``

Export Initiation and Session Retention
---------------------------------------

Source: :doc:`/subsystems/host_pc/operator_application/export_initiation_and_session_retention`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R071
     - Threaded, bounded HDF5 capture and complete data (``d6e7f8a9-b0c1-42d3-e4f5-556677889903``)
     - :ref:`ARCH <suite-arch>`, :ref:`STREAM <suite-stream>`
     - ``test_csv_export_reads_hdf5_arrays_and_preserves_raw_counts``
   * - R072
     - Saved revisions apply to subsequent frames only (``d6e7f8a9-b0c1-42d3-e4f5-556677889904``)
     - :ref:`ARCH <suite-arch>`
     - ``test_saved_calibration_and_timing_ranges_join_to_frame_data``
   * - R073
     - Freeze recording normalization at start (``7c634068-8e1e-40f6-b145-0952c4e11a8b``)
     - :ref:`ARCH <suite-arch>`
     - ``test_recording_keeps_starting_spectrum_scaling_across_calibration_saves``
   * - R074
     - Exact ordered CSV columns and one row per sample (``d6e7f8a9-b0c1-42d3-e4f5-556677889902``)
     - :ref:`ARCH <suite-arch>`
     - ``test_csv_export_reads_hdf5_arrays_and_preserves_raw_counts``
   * - R075
     - JSON schema, half-open revision/timing ranges and null values (``d6e7f8a9-b0c1-42d3-e4f5-556677889906``)
     - :ref:`ARCH <suite-arch>`
     - ``test_saved_calibration_and_timing_ranges_join_to_frame_data``
   * - R076
     - Confirmed ZIP path, worker, single export and atomic publication (``d6e7f8a9-b0c1-42d3-e4f5-556677889905``)
     - :ref:`ARCH <suite-arch>`, :ref:`FILEUI <suite-fileui>`
     - ``test_failed_export_keeps_existing_archive_and_removes_temporary_file``
   * - R077
     - Read HDF5 v1–v3 and same CSV from CLI (``d6e7f8a9-b0c1-42d3-e4f5-556677889907``)
     - :ref:`LEGACY <suite-legacy>`
     - ``test_recording_archive_and_legacy_unknown_duration``
   * - R078
     - Integer export progress until published (``d6e7f8a9-b0c1-42d3-e4f5-556677889908``)
     - :ref:`ARCH <suite-arch>`, :ref:`FILEUI <suite-fileui>`
     - ``test_export_reports_frames_written_and_reserves_completion_until_publish``

Session Control
---------------

Source: :doc:`/subsystems/host_pc/operator_application/session_control`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R079
     - Bounded recent frames and compact waterfall history (``a3b4c5d6-e7f8-49a0-b1c2-334455667702``)
     - :ref:`STREAM <suite-stream>`, :ref:`VIEW <suite-view>`
     - ``test_recent_raw_frames_and_compact_history_evict_independently``
   * - R080
     - Recording card visibility, labels and busy gating (``a3b4c5d6-e7f8-49a0-b1c2-334455667705``)
     - :ref:`FILEUI <suite-fileui>`
     - ``test_recording_card_visibility_labels_and_export_interlock``
   * - R081
     - Stop drains HDF5 and gates export on success/nonempty (``a3b4c5d6-e7f8-49a0-b1c2-334455667706``)
     - :ref:`ARCH <suite-arch>`, :ref:`FILEUI <suite-fileui>`
     - ``test_export_requires_a_stopped_recording_with_frames``

Visualization
-------------

Source: :doc:`/subsystems/host_pc/operator_application/visualization`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R082
     - Cadence by averaging factor and waterfall cap (``b4c5d6e7-f8a9-40b1-c2d3-445566778802``)
     - :ref:`VIEW <suite-view>`, :ref:`STREAM <suite-stream>`
     - ``test_independent_deadline_hits_nominal_rates``
   * - R083
     - Non-overlapping mean, compatibility and group resets (``c129ba19-a1bc-49f3-8023-03083d3787a5``)
     - :ref:`VIEW <suite-view>`
     - ``test_continuity_and_metadata_boundaries``
   * - R084
     - Raw checks/capture and guided 1× override (``1b35affd-8c3a-49b7-9ba0-d9da65fc2a49``)
     - :ref:`VIEW <suite-view>`, :ref:`CALUI <suite-calui>`
     - ``test_burst_coalesces_and_wavelength_preview_restores_factor``
   * - R085
     - Cursor snap, index, wavelength and intensity (``b4c5d6e7-f8a9-40b1-c2d3-445566778803``)
     - :ref:`MARK <suite-mark>`
     - ``test_snaps_to_real_pixel_and_keeps_pixel_when_domain_changes``
   * - R086
     - Waterfall ceiling and clipping (``c62d9012-5f89-4490-ab32-aa9922ee3312``)
     - :ref:`VIEW <suite-view>`, :ref:`NUM <suite-num>`
     - Open
   * - R087
     - Reuse GPU texture for rolling time window (``b4c5d6e7-f8a9-40b1-c2d3-445566778805``)
     - :ref:`VIEW <suite-view>`
     - ``test_incremental_waterfall_reuses_texture_and_shifts_retained_row`` — Covers the incremental history update.
   * - R088
     - Immediate line scaling selector (``ab706fb5-82ee-49ce-b695-055a5281ad54``)
     - :ref:`VIEW <suite-view>`
     - ``test_calibrated_scale_uses_shared_fifth_percentile_floor_only_in_absolute_mode``
   * - R089
     - Log decades, gaps and marker readout units (``7ef2425b-6ba0-45a8-ab9d-2c9ce6b73abc``)
     - :ref:`VIEW <suite-view>`, :ref:`MARK <suite-mark>`
     - ``test_zoom_ticks_use_normalized_values_and_zero_breaks_the_trace``
   * - R090
     - Quick Settings placement, two-way edits and retained pins (``ff9d2602-546c-4b34-969f-a66ba0712a27``)
     - :ref:`PREF <suite-pref>`
     - ``test_legacy_profile_and_pin_persistence``
   * - R091
     - Mirrored plots, ticks and detector-anchored markers (``b4119d29-48ed-4885-a611-d47e2c980b53``)
     - :ref:`MARK <suite-mark>`, :ref:`VIEW <suite-view>`
     - ``test_reverse_axis_mirrors_spectrum_and_waterfall_and_persists``, ``test_snaps_to_real_pixel_and_keeps_pixel_when_domain_changes`` — Inspect rendered tick and marker positions.

Bias and Dark Correction
------------------------

Source: :doc:`/subsystems/host_pc/primary_data_pipeline/bias_dark_correction`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R092
     - Subtract stored master bias (``f09b1834-8f12-4217-91ac-7319ad0419e5``)
     - :ref:`NUM <suite-num>`
     - ``test_legacy_calibration_bypassed_consistently_in_live_and_recorded_data``
   * - R093
     - Median of shielded indices 16 through 28 (``a1b2c3d4-e5f6-47a8-b9c0-112233445566``)
     - :ref:`NUM <suite-num>`
     - ``test_shielded_median_includes_index_28_and_excludes_both_neighbors``
   * - R094
     - Positive light counts, dark offsets and zero floor (``b2c3d4e5-f6a7-48b9-c0d1-223344556677``)
     - :ref:`NUM <suite-num>`
     - ``test_matching_dark_offsets_and_zero_floor_in_live_and_recording``

Ingress and ADC Reconstruction
------------------------------

Source: :doc:`/subsystems/host_pc/primary_data_pipeline/ingress_and_adc_reconstruction`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R095
     - CCD1 magic, version and packet type (``8a67f948-8087-42d0-a37d-1aa34db6d15b``)
     - :ref:`WIRE <suite-wire>`
     - ``test_fragmented_mixed_versions_and_responses``
   * - R096
     - Exact payload byte length and 8192-sample bound (``24659d9a-0778-4e53-9580-c80921452d60``)
     - :ref:`WIRE <suite-wire>`
     - ``test_payload_length_and_sample_count_boundaries``
   * - R097
     - Unsigned little-endian reconstruction and order (``782b5cbe-1220-4f95-add4-4ed377911e35``)
     - :ref:`WIRE <suite-wire>`
     - ``test_csv_export_reads_hdf5_arrays_and_preserves_raw_counts``
   * - R098
     - Nanosecond timestamp, hardware counter and flags (``56aa8564-f48c-49db-b2f2-a98be7bcd7cf``)
     - :ref:`WIRE <suite-wire>`, :ref:`ARCH <suite-arch>`
     - ``test_saved_calibration_and_timing_ranges_join_to_frame_data``

Processed Spectrum Output and Retention
---------------------------------------

Source: :doc:`/subsystems/host_pc/primary_data_pipeline/processed_spectrum_output_and_retention`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R099
     - Voltage scaling with configurable reference and ADC bits (``a2b3c4d5-e6f7-48a9-b0c1-223344556677``)
     - :ref:`NUM <suite-num>`
     - ``test_recorded_voltage_uses_configured_adc_bits_and_reference``
   * - R100
     - Both normalization modes and clipping (``b3c4d5e6-f7a8-49b0-c1d2-334455667788``)
     - :ref:`NUM <suite-num>`, :ref:`VIEW <suite-view>`
     - ``test_calibrated_scale_uses_shared_fifth_percentile_floor_only_in_absolute_mode``
   * - R101
     - 256 contiguous bins with 85% RMS / 15% peak (``c4d5e6f7-a8b9-40c1-d2e3-445566778899``)
     - :ref:`NUM <suite-num>`
     - ``test_spectrogram_all_256_bins_use_only_contiguous_active_samples``
   * - R102
     - Immutable frame with co-registered data and metadata (``d5e6f7a8-b9c0-41d2-e3f4-556677889900``)
     - :ref:`NUM <suite-num>`
     - ``test_retained_frame_preserves_identity_and_sample_data_against_mutation``, ``test_recalibrating_display_preserves_original_published_frame``, ``test_processed_and_raw_plot_views_read_the_same_immutable_frame``

Spectral Corrections
--------------------

Source: :doc:`/subsystems/host_pc/primary_data_pipeline/spectral_corrections`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R103
     - Per-pixel flat-field multiplier (``d4e5f6a7-b8c9-40d1-e2f3-445566778899``)
     - :ref:`NUM <suite-num>`
     - ``test_saved_calibration_and_timing_ranges_join_to_frame_data``, ``test_short_flat_field_leaves_trailing_pixels_at_unity``
   * - R104
     - Interpolate and normalize QE response and apply finite gain, including at zero response, in live spectra and dense recordings (``e5f6a7b8-c9d0-41e2-f3a4-556677889900``)
     - :ref:`NUM <suite-num>`
     - ``test_live_response_divisor_respects_documented_minimum``, ``test_recording_response_gain_respects_documented_maximum``, ``test_zero_qe_response_and_interpolated_neighbor_in_live_and_recorded_spectra``

   * - R135
     - Combine independent optical components at mapped wavelengths using shape-preserving interpolation
     - :ref:`NUM <suite-num>`
     - ``test_preview_live_and_recording_use_same_joint_response_at_actual_pixels``, ``test_shape_preserving_turning_point_knots_linear_fallback_and_endpoints``
   * - R136
     - Bypass component correction on unavailable wavelengths or invalid normalization
     - :ref:`NUM <suite-num>`
     - ``test_disabled_component_master_map_and_missing_fit``, ``test_preview_live_and_recording_use_same_joint_response_at_actual_pixels``

Wavelength Mapping
------------------

Source: :doc:`/subsystems/host_pc/primary_data_pipeline/wavelength_mapping`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R106
     - Evaluate polynomial at detector indices (``b8c9d0e1-f2a3-44b5-c6d7-889900112233``)
     - :ref:`MAP <suite-map>`
     - ``test_quadratic_map_uses_detector_indices_and_least_squares``
   * - R107
     - Least-squares order and minimum point count (``c9d0e1f2-a3b4-45c6-d7e8-990011223344``)
     - :ref:`MAP <suite-map>`
     - ``test_quadratic_map_uses_detector_indices_and_least_squares``
   * - R108
     - Strict monotonicity in either direction (``d0e1f2a3-b4c5-46d7-e8f9-001122334455``)
     - :ref:`MAP <suite-map>`
     - ``test_rejects_a_reversal_or_flat_wavelengths``
   * - R109
     - Fallback to pixel coordinates without valid mapping (``e1f2a3b4-c5d6-47e8-f9a0-112233445566``)
     - :ref:`MAP <suite-map>`, :ref:`MARK <suite-mark>`
     - ``test_changed_reference_points_require_refit_before_saving_wavelength_axis``

Optics System Overview
----------------------

Source: :doc:`/subsystems/optics/overview`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - OPT-R1
     - First-order band at fixed grating angle
     - OPT-2, :ref:`BENCH <suite-bench>`
     - Open — Inspect or measure the installed optics using the planned case.
   * - OPT-R2
     - Narrow-line FWHM at each calibration wavelength
     - OPT-4, :ref:`METRIC <suite-metric>`
     - Open — Inspect or measure the installed optics using the planned case.
   * - OPT-R3
     - SMA-terminated fiber input
     - FIB-1
     - Open — Couple the source through an SMA-terminated fiber and record the detector peak.
   * - OPT-R4
     - Ordered and repeatable peak positions
     - OPT-1, OPT-3, OPT-6, CMP-1
     - Open — Inspect or measure the installed optics using the planned case.
   * - OPT-R5
     - Measure second-order peak height
     - OPT-5
     - Open — Inspect or measure the installed optics using the planned case.
   * - OPT-R6
     - Closed lid and sealed detector port
     - EMB-3, :ref:`BENCH <suite-bench>`
     - Open — Inspect or measure the installed optics using the planned case.

Optics Architecture
-------------------

Source: :doc:`/subsystems/optics/optical_path/czerny_turner/Optics Architecture`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R112
     - Efficiency, mirror, slit and filter data for response workflow
     - :ref:`BOARD <suite-board>`, CMP-4
     - Open — Inspect or measure the installed optics using the planned case.

Calculations
------------

Source: :doc:`/subsystems/test_and_verification/calculations`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R114
     - C1 counts only complete effective frames
     - :ref:`METRIC <suite-metric>`, :ref:`STREAM <suite-stream>`
     - ``test_inspector_rate_counts_only_complete_effective_frames``
   * - R115
     - C2 signed wavelength error and inclusive 2 nm limit
     - :ref:`METRIC <suite-metric>`, OPT-3, CMP-1
     - ``test_signed_wavelength_errors_and_inclusive_two_nm_limit``
   * - R116
     - C3 interpolated half-maximum crossings
     - :ref:`METRIC <suite-metric>`, :ref:`MARK <suite-mark>`, OPT-4, CMP-2
     - ``test_half_maximum_interpolates_in_detector_coordinates_inside_the_marker_pair``
   * - R117
     - C4 RMS improvement on paired covered frames
     - :ref:`METRIC <suite-metric>`, EMB-3
     - ``test_paired_dark_rms_improvement_and_half_threshold``
   * - R118
     - C5 resampling and reference signal mask
     - :ref:`METRIC <suite-metric>`, CMP-3, CMP-4
     - ``test_spectrum_comparison_normalizes_interpolates_and_masks_reference``
   * - R119
     - C6 sample deviation and largest shift in pixels and nm
     - :ref:`METRIC <suite-metric>`, OPT-6
     - ``test_repeatability_reports_sample_sd_and_largest_adjacent_shift_in_both_units`` — Largest shift is measured between consecutive captures in the recorded sequence.

Verification governance
-----------------------

Source: :doc:`/subsystems/test_and_verification/index`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R120
     - Documented limits and unknown thresholds
     - :ref:`AUDIT <suite-audit>`
     - ``test_bench_disposition_requires_complete_record_matching_conditions_and_documented_limit`` — Checks missing-limit handling. The reviewer checks the actual limit against the approved specification.

Comparison Procedure
--------------------

Source: :doc:`/subsystems/test_and_verification/procedure`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R121
     - Matched source/fiber, only instrument end moved
     - :ref:`BENCH <suite-bench>`
     - Open — Requires acquisition or repeat testing on the identified physical setup. Review the matching or change record.
   * - R122
     - Closed lid, dark correction and unsaturated peaks
     - :ref:`BENCH <suite-bench>`, EMB-4
     - ``test_matching_dark_offsets_and_zero_floor_in_live_and_recording`` — Confirm lid closure and absence of saturation in each measured spectrum.
   * - R123
     - Required metadata and source artifacts
     - :ref:`AUDIT <suite-audit>`
     - ``test_bench_disposition_requires_complete_record_matching_conditions_and_documented_limit`` — Checks record fields and artifact availability. Review their provenance.
   * - R124
     - Complete evidence, disposition and inconclusive rule
     - :ref:`AUDIT <suite-audit>`
     - ``test_bench_disposition_requires_complete_record_matching_conditions_and_documented_limit`` — The reviewer verifies the declared conditions and the numerical result.
   * - R125
     - Repeat affected calibration/comparison after changes
     - :ref:`AUDIT <suite-audit>`, :ref:`BENCH <suite-bench>`
     - Open — Requires acquisition or repeat testing on the identified physical setup. Review the matching or change record.

Test Plan
---------

Source: :doc:`/subsystems/test_and_verification/test_plan`.

.. list-table::
   :header-rows: 1
   :widths: 9 36 22 33

   * - Key
     - Source obligation
     - Planned case
     - Existing automation or open evidence
   * - R126
     - Matched reference for accuracy and resolution
     - :ref:`BENCH <suite-bench>`, OPT-3, OPT-4
     - Open — Requires acquisition or repeat testing on the identified physical setup. Review the matching or change record.
   * - R127
     - Bring-up before comparison captures
     - :ref:`BENCH <suite-bench>`
     - Open — Requires acquisition or repeat testing on the identified physical setup. Review the matching or change record.
   * - R128
     - Measured calibration wavelengths and narrow-line resolution
     - :ref:`BENCH <suite-bench>`, CAL-3, OPT-4
     - ``test_signed_wavelength_errors_and_inclusive_two_nm_limit``, ``test_half_maximum_interpolates_in_detector_coordinates_inside_the_marker_pair`` — Calculations only. Supply measurements of each narrow-line source.
   * - R129
     - Independent validation source
     - :ref:`BENCH <suite-bench>`, CMP-1
     - Open — Requires acquisition or repeat testing on the identified physical setup. Review the matching or change record.
   * - R130
     - Retain normalized broadband ratio
     - :ref:`METRIC <suite-metric>`, CMP-4
     - ``test_spectrum_comparison_normalizes_interpolates_and_masks_reference`` — Retain the actual comparison, signal threshold and reference CSV.
   * - R131
     - Track second order and reconnect shifts with result sets
     - :ref:`BENCH <suite-bench>`, OPT-5, OPT-6
     - ``test_repeatability_reports_sample_sd_and_largest_adjacent_shift_in_both_units`` — Record second-order peaks and reconnection trials.
   * - R132
     - Blind identification and independent operator workflow
     - :ref:`DEMO <suite-demo>`, SW-2, SW-3
     - Open — Requires an independent operator performing the blind trial.
   * - R133
     - HDF5, ZIP, calibration and timing join
     - :ref:`ARCH <suite-arch>`, SW-4
     - ``test_saved_calibration_and_timing_ranges_join_to_frame_data``

Owner's manual and release coverage
-----------------------------------

The :doc:`/owners_manual/operation` contains operator promises in narrative form. Run each group on the identified release, retaining a screenshot or output for each significant state or result.

.. list-table::
   :header-rows: 1

   * - Manual walkthrough or distribution surface
     - Cases and required evidence
   * - Connect, first reading, exposure, troubleshooting, counters
     - PORT, CTRL, STREAM, VIEW, DEMO. Keep port and notice logs, timing confirmations, frame IDs, queue and redraw counters.
   * - Understand a frame, linear/log comparison, spectrogram and averaging
     - NUM, VIEW. Capture each rendered mode, raw limits, axes, clipping, group boundaries and unchanged recorded data.
   * - Peak markers, FWHM and zoom
     - MARK. Demonstrate marker/reference actions, directional search on mirrored axes, interpolated crossings and zoom/reset on the submitted UI.
   * - Record/export, find Windows files and read a saved measurement
     - ARCH, FILEUI, LEGACY, RELEASE. Keep the original HDF5, ZIP, independent replot and actual paths for installed, portable and source modes.
   * - Covered bias, dark subtraction and white-light reference
     - NUM, CALUI. Keep covered averages, rejected attempts, before/after exposure and stored profile.
   * - Guided/manual mapping, flat-field and QE/response
     - MAP, NUM, CALUI. Keep known-answer vectors, fit/residuals, saved revision and active-domain readback.
   * - Configure workspace, pin controls, save settings and restore
     - PREF, VIEW, CALUI. Retain restart evidence for pins, cursor, graph, orientation and saved corrections.
   * - Install, launch, update, recover and reconnect
     - RELEASE, PORT, STREAM. Keep packaged smoke results, checksum, ST-LINK identity, backup/readback and a post-reset frame.
   * - Diagnostics supplied with the codebase
     - RELEASE, TIMER, WIRE, STREAM. Exercise the independent COM inspector, diagnostic scope capture/inspect and deterministic HIL fixtures. Keep tooling and production measurements identifiable.

The firmware register's E1000001 through E1000006 correspond respectively to TIMER/DMA, TIMER, DMA/WIRE, WIRE/STREAM, BOARD, and TIMER/AUDIT. Existing source-to-design links are in :doc:`/Traceability`. The archived data-pipeline documentation and standalone display previews are historical or illustrative. Acceptance uses the production executable and current source specification.
