Spectral Corrections
====================

The Spectral Corrections stage applies multiplicative correction factors to light counts to compensate for non-uniform detector response (flat-field correction) and wavelength-dependent instrument throughput (quantum efficiency and optical response).

.. _uuid-c3d4e5f6-a7b8-49c0-d1e2-334455667788:

Subsystem Role & Scope
----------------------

UUID: :ref:`C3D4E5F6-A7B8-49C0-D1E2-334455667788 <uuid-c3d4e5f6-a7b8-49c0-d1e2-334455667788>`

After additive electronic and thermal baselines are removed, true photon flux estimation requires multiplicative scaling. This stage supports:
* **Flat-Field Intensity Correction:** Adjusts for pixel-to-pixel gain variations and grating illumination gradients.
* **Quantum Efficiency (QE) & System Response:** Corrects for detector silicon absorption efficiency and optical component transmission curves across the VIS-NIR wavelength band.

Inputs and Outputs
------------------

.. list-table::
   :header-rows: 1

   * - Flow
     - Name
     - Structure / Type
     - Description
   * - **Input**
     - Light Counts (:math:`S_{\text{light}}`)
     - 1D Array (float)
     - Non-negative optical counts from bias and dark correction.
   * - **Input**
     - Wavelengths (:math:`\mathbf{\lambda}`)
     - 1D Array (float)
     - Sample-aligned wavelength values in nanometers.
   * - **Input**
     - Intensity Factors (:math:`I_{\text{corr}}`)
     - 1D Array (optional)
     - Pixel-indexed multiplicative correction factors.
   * - **Input**
     - QE Reference Points
     - Array of :math:`(\lambda_k, R_k)`
     - Wavelength-to-relative-response reference curve.
   * - **Output**
     - Corrected Intensity (:math:`S_{\text{corr}}`)
     - 1D Array (float)
     - Multiplicatively corrected optical intensity values.

Normative Requirements
----------------------

.. _uuid-d4e5f6a7-b8c9-40d1-e2f3-445566778899:

**Requirement:** The Host PC Spectral Corrections system shall multiply light counts by the pixel-aligned flat-field intensity vector :math:`I_{\text{corr}}[p]` when intensity correction is enabled (:math:`S_{\text{int\_corr}}[p] = S_{\text{light}}[p] \cdot I_{\text{corr}}[p]`).

   **Rationale:** Pixel-to-pixel gain variations in the linear CCD array cause systematic sensitivity discrepancies that must be equalized using flat-field calibration data.

.. _uuid-e5f6a7b8-c9d0-41e2-f3a4-556677889900:
.. _uuid-f6a7b8c9-d0e1-42f3-a4b5-667788990011:

**Requirement:** The Host PC Spectral Corrections system shall interpolate the response curve at each active sample wavelength when QE correction is enabled and apply a finite gain derived from the reciprocal of the normalized response in live spectra and dense recordings, including at wavelengths with zero response.

   **Rationale:** Wavelength-dependent gain compensates for variation in sensitivity across the detector. Handling zero response keeps the corrected sample finite in both outputs.

**Implementation:** The software floors the normalized divisor at 0.001 to limit QE amplification to 1,000× before applying the independent flat-field gain.

Mathematical Formulation
------------------------

1. **Composite Correction Factor:**
   With a component list, each enabled absolute efficiency curve contributes a fraction
   :math:`\eta_i` and each explicitly relative curve contributes a ratio to its reference response:

   .. math::

      R_{\text{combined}}[p] =
      \prod_{i \in \mathrm{absolute}} \eta_i(\lambda[p])
      \prod_{j \in \mathrm{relative}} \frac{R_j(\lambda[p])}{R_j(\lambda_{\mathrm{ref},j})}

   .. math::

      C_{\text{mult}}[p] = I_{\text{corr}}[p] \cdot \left(\frac{1}{\max\left(R_{\text{combined}}[p],\, 0.001\right)}\right)

2. **Final Corrected Counts:**

   .. math::

      S_{\text{corr}}[p] = \max\left(S_{\text{light}}[p] \cdot C_{\text{mult}}[p],\, 0.0\right)

Diagnostics & Error Handling
----------------------------

* **Curve Dimension Mismatch:** Factors are indexed in full-frame acquisition order. A short vector applies to its supplied indices and uses unity for the remainder.
* **Legacy manual curve:** Sample wavelengths beyond a manual curve use the nearest endpoint response.

**Requirement:** The Host PC Spectral Corrections system shall interpolate each enabled optical component with PCHIP (linear for two points) on the fitted, enabled wavelength map and multiply their responses to produce the per-pixel QE divisor, using absolute efficiency fractions for percentage or fractional efficiency inputs and reference-normalized values for relative inputs.

   **Rationale:** Gratings, detector response and interchangeable probes may have independent, irregularly spaced measurement wavelengths.

**Requirement:** The Host PC Spectral Corrections system shall apply unity QE gain when a component-based correction lacks a mapped wavelength, shared coverage or a positive reference response on an enabled relative curve.

   **Rationale:** An unsupported correction cannot be inferred from endpoint values; unity preserves the otherwise processed signal.

Verification & Testing
----------------------

* **Unity Flat-Field Check:** Verify that configuring an array of :math:`1.0` produces identical input and output counts.
* **Response Scaling Check:** Verify that applying a :math:`0.5` response factor at a given wavelength exactly doubles the output light intensity for that pixel.
* **Zero Response Check:** With relative responses of 0 at 500 nm and 0.8 at the 502 nm reference, verify QE gains of 1,000×, 2× and 1× at 500, 501 and 502 nm in live processing and recording.
