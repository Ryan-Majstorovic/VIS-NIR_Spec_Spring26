Command Protocol and State Machine
===================================

The Command Protocol and State Machine subsystem governs host-command ingestion, parameter validation, and acquisition operational states on the embedded microcontroller. It guarantees that acquisition state transitions occur synchronously at physical frame boundaries without generating truncated frames or corrupted sensor timing.

.. _uuid-27aaae0d-d4cd-4ad2-afa9-bda4cf5169ae:

Subsystem Role & Boundary
-------------------------

UUID: :ref:`27AAAE0D-D4CD-4AD2-AFA9-BDA4CF5169AE <uuid-27aaae0d-d4cd-4ad2-afa9-bda4cf5169ae>`

This subsystem resides at the boundary between the USB CDC receiver callback and the real-time acquisition engine. It parses ASCII-encoded command lines received from the Host PC, validates numeric parameters against hardware timing capabilities, drives the internal state machine, and returns deterministic textual status responses.

Inputs and Outputs
------------------

.. list-table::
   :header-rows: 1

   * - Flow
     - Name
     - Type / Format
     - Description
   * - **Input**
     - Command Byte Stream
     - ASCII string over USB CDC
     - Line-delimited command strings (e.g., ``INTEG 1000\n``).
   * - **Input**
     - Frame Boundary Signal
     - Internal interrupt flag
     - Hardware notification from TIM4 indicating completion of an optical frame.
   * - **Output**
     - Status Line Response
     - ASCII string over USB CDC
     - Deterministic transaction outcomes (e.g., ``PENDING INTEG 1000``, ``ERR INTEG INVALID``).
   * - **Output**
     - Active Acquisition State
     - State variable enum
     - Internal operational state driving timer gating and DMA arming.

Normative Requirements
----------------------

.. _uuid-55b050ce-51de-43f6-8d3b-14c55b84a56c:

**Requirement:** The Embedded command processing system shall validate incoming integration time requests against the allowable range of 10 us to 5,000,000 us and verify that requests at or below 8,000 us are exact integer divisors of 8,000 us under all configuration requests to reject unsynchronized exposure parameters.

   **Rationale:** Integration times below 8 ms that are not exact divisors of 8,000 us would cause shift-gate (SH) pulses to drift across subsequent frame cycles, destroying the stable 125 Hz frame cadence and introducing variable readout artifacts.

.. _uuid-df5d194e-c5ac-4de3-9d86-009e7d1a4864:

**Requirement:** The Embedded command processing system shall apply accepted integration time changes only at the physical completion of the active frame boundary under continuous acquisition to prevent truncated exposure frames or distorted pixel charge transfers.

   **Rationale:** Altering timer registers mid-readout would corrupt the ongoing ADC DMA sequence, scramble pixel ordering, and risk driving the detector control pins with illegal pulse widths.

.. _uuid-3d8bc45f-d537-43b1-baaa-da4b2cb81839:

**Requirement:** The Embedded command processing system shall discard the first acquired physical frame following any integration time reconfiguration or acquisition restart under normal operation before releasing frames to the USB transfer queue.

   **Rationale:** The initial frame following an exposure change contains integrated charge accumulated under the previous timing regime, rendering its optical content non-representative of the newly requested integration time.

Command Protocol Reference
--------------------------

The production image starts streaming after reset at 100 µs. The desktop's
Stop Display and Stop Binary Recording act on the host while acquisition continues.

* Send ``INTEG <whole_microseconds>`` followed by newline. The parser ignores
  carriage returns. On acceptance it returns ``PENDING INTEG <us>``. After
  reconfiguration the firmware reports ``OK INTEG <us> <frame_id>``.
* Malformed or out-of-range settings return ``ERR INTEG INVALID``. Other
  outcomes include ``ERR INTEG BUSY``, ``ERR INTEG TIMING`` and receive
  overflow. An unrecognized command returns ``ERR COMMAND UNKNOWN``.
* ``SCOPE PRODUCTION`` and ``SCOPE PRODUCTIONOVERVIEW`` request diagnostic
  captures from the production image. These captures temporarily interrupt
  normal frame delivery.

Firmware sequence
-----------------

``StartTiming`` starts the default schedule at boot. ``PollTimingCommands``
queues a valid request. A boundary flag allows the foreground loop to restart
timing. The first transitional capture is discarded. A timing fault stops the
timers, clears queued ready frames and reports the fault. For host confirmation
and timeout rules see :doc:`../../host_pc/device_control_and_acquisition_coordination/integration_time_control`.
