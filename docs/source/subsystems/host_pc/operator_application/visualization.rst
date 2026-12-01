Visualization
=============

The Visualization system provides line and logarithmic spectrum plots with cursor inspection, plus a rolling waterfall spectrogram. Live averaging trades display update rate for reduced temporal noise.

.. _uuid-b4c5d6e7-f8a9-40b1-c2d3-445566778801:

Subsystem Role & Architecture
-----------------------------

UUID: :ref:`B4C5D6E7-F8A9-40B1-C2D3-445566778801 <uuid-b4c5d6e7-f8a9-40b1-c2d3-445566778801>`

Visualization decouples real-time user inspection from background data acquisition:
* **Decoupled Cadence:** A nominal 125 Hz detector stream feeds spectrum updates at up to 30 FPS and waterfall redraws at up to 10 FPS.
* **Line Spectrum:** Displays the processed 3648-pixel curve with interactive cursor inspection and peak markers.
* **Waterfall Spectrogram:** Displays a continuous rolling time-history heatmap across 256 compressed spectral bins.
* **Configurable Display Ceiling:** Provides adjustable dynamic range scaling so low-amplitude signals (:math:`\le 5\%` of saturation) are vividly visible without per-frame noise flashing.

Inputs and Outputs
------------------

.. list-table::
   :header-rows: 1

   * - Flow
     - Name
     - Structure / Type
     - Description
   * - **Input**
     - Latest Spectrum Frame
     - ``SpectrumFrame``
     - Most recent frame delivered by the decoupled cadence filter.
   * - **Input**
     - Spectrogram History
     - Sequence of 256-float rows
     - History buffer of recent spectrogram rows.
   * - **Input**
     - Display Ceiling (:math:`\alpha_{\text{ceiling}}`)
     - Float :math:`[0.01, 1.00]`
     - Operator-configured dynamic range scaling ceiling.
   * - **Output**
     - Line Plot Canvas
     - Kivy graphics instructions
     - Rendered 2D spectral line with grid lines and cursor readout.
   * - **Output**
     - Spectrogram Texture
     - Kivy 2D Texture
     - Rendered rolling heatmap texture.

Normative Requirements
----------------------

.. _uuid-b4c5d6e7-f8a9-40b1-c2d3-445566778802:

**Requirement:** The Host PC Visualization system shall target a live line and logarithmic plot cadence of 30 FPS at 1×, 2×, and 4× averaging, 15.625 FPS at 8×, and 7.8125 FPS at 16× when valid frames arrive at 125 Hz. The system shall cap waterfall redraws at 10 FPS and lower the actual update rate when complete groups arrive more slowly.

   **Rationale:** Display deadlines keep the GUI responsive, including at 4× where completed groups arrive every 32 ms and would otherwise be undersampled by a minimum-spacing check at each arrival.

.. _uuid-c129ba19-a1bc-49f3-8023-03083d3787a5:

**Requirement:** The Host PC Visualization system shall average 1, 2, 4, 8, or 16 consecutive compatible full detector frames using a non-overlapping arithmetic mean before display calibration and normalization. It shall default to 1× for profiles without a saved factor, publish only complete groups, and reset the grouping after stream interruptions or changes to the averaging factor, exposure, timing profile, or detector layout.

   **Rationale:** Grouping before calibration retains fractional ADC information while bounding display processing to one calibrated result per published group.

.. _uuid-1b35affd-8c3a-49b7-9ba0-d9da65fc2a49:

**Requirement:** The Host PC Visualization system shall use original detector data for the Raw ADC view, clipping and overload checks, scientific recording, and calibration capture. It shall use 1× averaging during guided wavelength calibration and restore the operator's configured factor afterward.

   **Rationale:** Full-rate scientific data and calibration inputs must retain individual detector measurements and their timing, even when the operator chooses a slower live display.

.. _uuid-b4c5d6e7-f8a9-40b1-c2d3-445566778803:

**Requirement:** The Host PC Visualization system shall provide an interactive cursor overlay that tracks mouse or touch position, displays the nearest sample index, optical wavelength in nanometers, and calibrated intensity value, and snaps to the active peak.

   **Rationale:** Interactive cursor inspection enables laboratory operators to immediately identify spectral line positions and monitor peak intensity without exporting data to external spreadsheet tools.

.. _uuid-c62d9012-5f89-4490-ab32-aa9922ee3312:

**Requirement:** The Host PC Visualization system shall normalize rolling spectrogram rows using a configurable dynamic range ceiling :math:`\alpha_{\text{ceiling}} \in [0.01, 1.00]` relative to saturation (:math:`s_{\text{norm}}[p] = \text{clip}(S_{\text{proc}}[p] / \max(\alpha_{\text{ceiling}} \cdot S_{\text{sat}}[p],\, 10^{-9}),\, 0.0,\, 1.0)`).

   **Rationale:** When optical signals are weak (such as measurements peaking at :math:`\le 5\%` of saturation), rigid 100% saturation normalization compresses all spectral features into the dark background floor; providing a configurable ceiling expands low-amplitude signals across the full visible colormap while maintaining temporal color stability.

.. _uuid-b4c5d6e7-f8a9-40b1-c2d3-445566778805:

**Requirement:** The Host PC Visualization system shall render the rolling spectrogram using an in-place pre-allocated 2D GPU texture buffer corresponding to the configured time window (default 10.0 seconds).

   **Rationale:** Reusing an existing texture buffer and updating newly arrived rows incrementally eliminates memory reallocation stutter during continuous rendering.

Interactive Controls & Display Modes
------------------------------------

.. _uuid-ab706fb5-82ee-49ce-b695-055a5281ad54:

**Requirement:** The Host PC Visualization system shall provide the Spectrum scaling selector in Display & Layout under Live Graph and apply the selected mode immediately to the processed line spectrum.

**Rationale:** The operator can switch between feature contrast and saturation headroom in the same menu as the graph and data-view controls.

.. _uuid-7ef2425b-6ba0-45a8-ab9d-2c9ce6b73abc:

**Requirement:** The Host PC Visualization system shall present Log Spectrum as a base-10 view of normalized processed intensity with up to six decades ending at 1 and an optional single-decade zoom. It shall omit nonpositive samples and preserve marker readouts in normalized intensity units.

   **Rationale:** The logarithmic view lets operators inspect low signals while retaining the intensity units used by the linear plot.

.. _uuid-ff9d2602-546c-4b34-969f-a66ba0712a27:

**Requirement:** The Host PC Visualization system shall allow the operator to pin eligible display, cursor, sidebar, frame-data, and calibration toggle settings to the Quick Settings card above Integration and Recording. It shall synchronize edits with the originating settings and retain the pins in the user profile.

   **Rationale:** The operator can adjust frequently used controls during measurement without duplicating settings or opening calibration workflows.

.. _uuid-b4119d29-48ed-4885-a611-d47e2c980b53:

**Requirement:** The Host PC Visualization system shall mirror the live spectrum and rolling spectrogram horizontally when the operator enables Reverse Horizontal Axis, with horizontal tick labels following their samples and markers following their detector pixels.

**Rationale:** Reversing the view lets an operator place shorter wavelengths on the left when the detector is mounted in the opposite orientation. Keeping markers attached to their samples preserves measurements as the display changes.

1. **Line Plot Normalization Modes:**
   * **Auto-Peak Mode:** Scales the y-axis dynamically to the peak value of the active frame, maximizing feature contrast.
   * **Absolute Saturation Mode:** Scales the y-axis against the full-scale ADC saturation ceiling, allowing operators to monitor headroom.
2. **Spectrogram Dynamic Range Ceiling:**
   * Configurable slider or setting from 1% to 100% full-scale deflection.
   * Allows high-contrast waterfall tracking for low-reflectance samples and weak light sources.

Verification & Testing
----------------------

* **Render Frame Rate Check:** Replay a paced 125 Hz input and use the Performance card to verify the display build and redraw cadences at every averaging factor. Compare queue pressure and frame loss with recording enabled.
* **Spectrogram Contrast Check:** Inject a synthetic 5% amplitude Gaussian peak; verify that setting :math:`\alpha_{\text{ceiling}} = 0.05` scales the peak to full colormap intensity (:math:`1.0`).
