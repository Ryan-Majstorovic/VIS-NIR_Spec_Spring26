Driver Board and Sensor Interface
=================================

The Driver Board and Sensor Interface subsystem connects the digital outputs and analog input of the STM32F411 microcontroller to the Toshiba TCD1304DG linear CCD sensor. It provides clock buffering, analog signal conditioning, power filtering, and grounding isolation required to capture high-resolution optical measurements.

.. _uuid-bb09e6f0-6aae-43da-ac43-33d1f9cb9662:

Subsystem Role & Boundary
-------------------------

UUID: :ref:`BB09E6F0-6AAE-43DA-AC43-33D1F9CB9662 <uuid-bb09e6f0-6aae-43da-ac43-33d1f9cb9662>`

The driver board is a dedicated printed circuit board (PCB) holding the TCD1304DG linear image sensor, level translators, analog buffer amplifiers, and low-dropout (LDO) voltage regulators. It terminates the high-speed digital timing lines from the MCU and converts the raw CCD output signal (OS) into a low-impedance voltage suitable for direct sampling by the STM32 internal ADC.

Inputs and Outputs
------------------

.. list-table::
   :header-rows: 1

   * - Flow
     - Name
     - Type / Electrical Range
     - Description
   * - **Input**
     - Raw DC Power
     - +5.0 V DC (USB or external)
     - Primary power supply input for sensor and analog regulators.
   * - **Input**
     - Digital Driving Pulses
     - 3.3 V CMOS (fM, SH, ICG)
     - High-speed timing signals delivered from STM32 GPIOs.
   * - **Input**
     - Sensor Video Signal (OS)
     - ~1.5 V to 3.5 V analog
     - High-impedance raw video output from pin 21 of the TCD1304DG.
   * - **Output**
     - Conditioned Video Signal
     - 0.0 V to 3.0 V analog to PA0
     - Buffered, low-impedance analog voltage delivered to the MCU ADC.
   * - **Output**
     - Buffered Sensor Clocks
     - 4.0 V to 5.0 V logic
     - Level-shifted, fast-rise driving clocks delivered to sensor pins.

Normative Requirements
----------------------

.. _uuid-d91c13ac-3dac-42fd-86c1-b4718036bdfa:

**Requirement:** The Embedded driver board system shall buffer the 2.0 MHz master clock (fM), shift gate (SH), and integration clear gate (ICG) signals using high-speed logic drivers under full operating temperature to maintain clock edge rise and fall times under 20 ns at the TCD1304DG pins.

   **Rationale:** Slow clock transitions or excessive capacitive loading on the detector control pins causes phase delay and erratic charge transfer along the internal CCD analog shift register, inducing spatial distortion.

.. _uuid-fdcdfc53-48da-4902-86cf-647843e7531a:

**Requirement:** The Embedded driver board system shall condition the high-impedance detector video output signal (OS) with an analog buffer amplifier featuring a bandwidth of at least 10 MHz and an output impedance below 50 ohms under continuous readout to drive the microcontroller ADC sampling capacitor without charge-sharing attenuation.

   **Rationale:** The internal sampling capacitor of the STM32 ADC requires rapid settling within the microsecond conversion window; inadequate drive capability causes ghosting between adjacent pixel voltages and reduces dynamic range.

.. _uuid-b1cd887c-fc7e-4b00-a531-704d86be2a52:

**Requirement:** The Embedded driver board system shall provide independent low-noise linear regulation and star-ground isolation for the analog and digital supply domains under powered operation to maintain peak-to-peak power rail noise below 10 mV.

   **Rationale:** High-frequency digital switching transients from the microcontroller and clock buffers couple into the sensitive analog output signal of the CCD if grounds or power rails are shared, degrading system signal-to-noise ratio (SNR).

Detector Architecture & Pinout
------------------------------

The TCD1304DG has 3648 sensing elements and 3694 output periods per line.
Use the manufacturer's package top view to identify detector pins. The board
connector and MCU pad have their own numbering.

.. list-table:: TCD1304DG detector pins on the project driver board (package top view)
   :header-rows: 1

   * - Pin
     - Symbol
     - Type
     - Function or board connection
   * - 1
     - VDD
     - Power
     - Digital supply
   * - 2
     - VAD
     - Power
     - Analog supply
   * - 3
     - ICG
     - Digital input
     - Integration clear gate
   * - 4
     - φM
     - Digital input
     - Master clock (fM in the firmware documentation)
   * - 5
     - SH
     - Digital input
     - Shift gate
   * - 6
     - NC
     - No internal connection
     - Grounded on driver board
   * - 7
     - NC
     - No internal connection
     - Grounded on driver board
   * - 8
     - NC
     - No internal connection
     - Grounded on driver board
   * - 9
     - NC
     - No internal connection
     - Grounded on driver board
   * - 10
     - NC
     - No internal connection
     - Grounded on driver board
   * - 11
     - NC
     - No internal connection
     - Grounded on driver board
   * - 12
     - NC
     - No internal connection
     - Grounded on driver board
   * - 13
     - NC
     - No internal connection
     - Grounded on driver board
   * - 14
     - NC
     - No internal connection
     - Grounded on driver board
   * - 15
     - NC
     - No internal connection
     - Grounded on driver board
   * - 16
     - NC
     - No internal connection
     - Grounded on driver board
   * - 17
     - NC
     - No internal connection
     - Grounded on driver board
   * - 18
     - NC
     - No internal connection
     - Grounded on driver board
   * - 19
     - NC
     - No internal connection
     - Grounded on driver board
   * - 20
     - NC
     - No internal connection
     - Grounded on driver board
   * - 21
     - OS
     - Analog output
     - CCD video signal
   * - 22
     - SS
     - Ground
     - Supply return

Toshiba designates pins 6 through 20 as NC inside the sensor package. On the
assembled project board, each of those pads is tied to ground.

Package pin names: `Toshiba TCD1304DG Rev. 1.5, printed page 2 <https://toshiba.semicon-storage.com/info/docget.jsp?did=13709&prodName=TCD1304DG>`_.

Analog Front-End Conditioning
-----------------------------

The raw CCD output signal operates with negative optical polarity: an unexposed dark pixel presents a high resting voltage (typically ~2.5 V to 3.0 V), while light exposure causes the voltage to drop downward toward ground.

1. **Impedance Transformation:** A high-speed emitter-follower transistor or operational amplifier (such as the AD8021 or OPA350) transforms the high-impedance output of the sensor into a low-impedance source.
2. **Dynamic Range Matching:** The conditioning circuitry references the signal against the STM32 ADC reference voltage (3.3 V), ensuring the full optical swing spans the linear digitization range of the 12-bit ADC.
3. **Pre-Power Verification:** Prior to initial powered testing, bench verification procedures mandate multimeter resistance and continuity checks between power rails, ground, and signal lines to prevent catastrophic sensor damage from reversed polarity or shorted rails.
