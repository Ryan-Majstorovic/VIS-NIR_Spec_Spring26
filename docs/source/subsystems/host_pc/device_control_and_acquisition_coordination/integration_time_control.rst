Integration Time Control
========================

The Integration Time Control system manages the optical integration time of the linear CCD sensor. The host validates exposure, sends a request and waits for matching device evidence before updating active timing.

.. _uuid-d3e4f5a6-b7c8-49d0-e1f2-334455667701:

Startup and runtime control
------------------------------------------------

UUID: :ref:`D3E4F5A6-B7C8-49D0-E1F2-334455667701 <uuid-d3e4f5a6-b7c8-49d0-e1f2-334455667701>`

After reset the device streams at 100 µs exposure. Short exposures repeat within an 8 ms frame. Above 8 ms the frame period follows the exposure.

Inputs and Outputs
------------------

.. list-table::
   :header-rows: 1

   * - Flow
     - Name
     - Structure / Type
     - Description
   * - **Input**
     - Requested Integration Time
     - Integer (:math:`\mu\text{s}`)
     - Operator-selected exposure duration in microseconds.
   * - **Output**
     - Command String
     - ASCII string
     - Formatted wire command (e.g., ``"INTEG 2000\n"``).
   * - **Output**
     - Active Integration State
     - Enum / Status
     - Pending, Applied, Timeout, Error or Fault, depending on device evidence.

Normative Requirements
----------------------------------------------

.. _uuid-d3e4f5a6-b7c8-49d0-e1f2-334455667702:

**Requirement:** The Host PC Integration Time Control system shall validate whole-microsecond requests from 10 to 5,000,000 µs inclusive and require requests through 8,000 µs to divide 8,000 exactly before transmission.

   **Rationale:** These limits preserve alignment in the short schedule and allow the hardware to complete a longer exposure over one or more timer segments.

.. _uuid-d3e4f5a6-b7c8-49d0-e1f2-334455667703:

**Requirement:** The Host PC Integration Time Control system shall format integration time requests as ASCII line commands adhering to the wire syntax ``INTEG <duration_microseconds>\n``.

   **Rationale:** Plain ASCII line-terminated commands maintain protocol consistency with the USB CDC virtual COM port text interface and facilitate independent verification.

.. _uuid-d3e4f5a6-b7c8-49d0-e1f2-334455667704:

**Requirement:** The integration-time control architecture shall require the microcontroller firmware to apply shift gate timer register updates at a completed physical frame boundary.

   **Rationale:** Reprogramming shift gate timer registers during an active analog readout corrupts the pixel shift register transfer; latching timer updates at the ICG boundary guarantees that new exposure periods begin cleanly on the subsequent frame.

.. _uuid-d3e4f5a6-b7c8-49d0-e1f2-334455667705:

**Requirement:** The Host PC Integration Time Control system shall mark a requested integration time as ``Pending`` upon transmission and transition to ``Applied`` only when it receives a matching firmware acknowledgment and qualifying frame for the new exposure.

   **Rationale:** Acknowledgment-driven state gating prevents the Host PC and export records from reporting an integration time that was rejected or dropped by the microcontroller.

Runtime checks
--------------

* Submit 9, 3000 and 5,000,001 µs and verify rejection. Submit 10, 8000, 8001, 10000 and 5,000,000 µs and verify the command and returned frame metadata.
* Deliver ``OK INTEG <us> <frame_id>`` and a qualifying frame in both orders. Check that the pending request survives the first event and applies only after both match. A rejection, disconnect, timing fault or timeout leaves no new confirmed exposure.
* The timeout allows one old frame interval, two requested intervals and one additional second. Inspect detector-pin waveforms independently for a physical timing claim.
