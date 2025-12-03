# Layout Review Checklist

## Power
- [x] **(A1)** Decoupling capacitors (e.g., VDDP, VDDA, VDDH) are as close as possible to their respective pins.
- [x] **(A2)** For rails to inner balls of the SoC, place the decoupling cap on the opposite side directly under the pin with a via; if a via is needed on the same side, keep the trace as short as possible.
- [x] **(A3)** Solid ground is maintained under SIMO Buck and BLE Buck inductors and their traces.
- [x] **(A4)** SIMO and BLE Buck traces are as thick and as short as possible; prioritize the switch node (e.g., **SIMOBUCK_SW**) for the shortest length if both can’t be minimized.
- [x] **(A5)** If using BLE and/or Audio, route **VDDAUDA** away from high-frequency/noisy signals (e.g., MSPI clocks, Buck outputs) and shield with ground.
- [x] **(A6)** Use planes for power connections; if not possible, use the thickest traces allowed by constraints.

## Oscillators
- [x] **(B1)** Oscillator traces/components are shielded with ground as much as possible.
- [x] **(B2)** A solid ground plane is on the layer adjacent to the oscillator circuitry; avoid routing other signals directly under the crystal and capacitors.

## MSPI 🚫 This function is not used Check for IOM SPI 48Mhz
- [ ] **(C1)** MSPI signals are impedance-matched to **50 Ω ± 20%** with a solid reference plane.
    ‼️ I did not see a way to review this with the viewer please confirm.
- [x] **(C2)** MSPI signals do **not** cross discontinuities in the reference plane.
- [x] **(C3)** All MSPI signals in a group are routed on the same signal layer (ideally).
- [x] **(C4)** MSPI data signals are length-matched to within **± 500 mils** of the clock. **Apollo510 (MSPI0/MSPI3):** match within **± 200 mils**.
- [x] **(C5)** Vias on MSPI signals are minimized.
- [ ] **(C6)** Capacitance loading limits: **Apollo3 Blue Plus ≤ 30 pF** (clock/data); **Apollo4 Family & Apollo510 MSPI1/MSPI2 ≤ 20 pF**.
    ‼️ I did not see a way to review this with the viewer please confirm.
- [x] **(C7)** **Apollo510 (MSPI0/MSPI3):** total routed length per MSPI interface **< 1 inch**.
- [x] **(C8)** **Apollo510 (MSPI0/MSPI3 at 250 MT/s):** only a single device connected.

## IOM SPI
- [x] **(D1)** IOM SPI supports up to **48 MHz**; follow MSPI layout guidelines.
- [ ] **(D2)** **Apollo3 Blue Plus:** capacitance on any IOM SPI signal (clock/MISO/MOSI) **≤ 25 pF**; minimum MISO input data setup time **4 ns**.
    ‼️ I did not see a way to review this with the viewer please confirm.

## MIPI 🚫 This function is not used only going to test points
- [ ] **(E1)** Impedance targets: **50 Ω ± 15%** single-ended, **100 Ω ± 15%** differential.
- [ ] **(E2)** Clock/data differential pairs are length-matched as closely as possible, **< 50 mil** difference.
- [ ] **(E3)** Max length difference **within** a differential pair **< 5 mil**.
- [ ] **(E4)** Maintain continuous ground reference spaces; keep **3× trace-width** separation from other signals.
- [ ] **(E5)** Maintain a solid ground reference; avoid plane discontinuities under MIPI.
- [ ] **(E6)** Minimize vias on high-speed differential pairs.

## USB
- [x] **(F1)** Impedance targets: **50 Ω ± 15%** single-ended, **90 Ω ± 15%** differential.
    🟢  This is specified on the schematic as 90 Ohm
- [x] **(F2)** USB pair is tightly length-matched; difference **≤ 50 mil**.
    🟢  Layout shows within .08mm
- [x] **(F3)** Solid ground reference maintained; avoid plane discontinuities.
- [x] **(F4)** Vias minimized.

## Radio
- [x] **(G1)** **RFIOP** trace to the matching network/antenna is **50 Ω** impedance-controlled.
- [x] **(G2)** Solid ground plane beneath and beside matching components and antenna-leading traces.

## eMMC 🚫 This function is not used N/Cs
- [ ] **(H1)** eMMC signals impedance-matched to **50 Ω ± 15%**.
- [ ] **(H2)** Data and CMD signals length-matched to **± 500 mils** of the clock.
- [ ] **(H3)** eMMC signals reference a solid plane (VDD or GND).
- [ ] **(H4)** No routing over plane discontinuities.
- [ ] **(H5)** **Apollo510 only:** capacitive loading per eMMC signal **≤ 13 pF**.

## AUDADC   🚫 This function is not used pins grounded via 10K
- [ ] **(I1)** Positive/negative signals are routed **differentially** with ground shielding on the adjacent layer.
- [ ] **(I2)** Routing of AUDADC channels is closely matched.
- [ ] **(I3)** Trace width increased to minimize impedance.

## ETM  🚫 This function is not used pins N/C to test pins or other functions
- [ ] **(J1)** ETM connector is placed as close as possible to the Apollo SoC.
- [ ] **(J2)** ETM trace pins are not shared with other GPIO functions.
- [ ] **(J3)** ETM signals impedance-matched to **50 Ω ± 15%**.
- [ ] **(J4)** ETM signals reference a solid plane (VDD or GND).
- [ ] **(J5)** Series resistors (typ. **27–33 Ω**) at Apollo SoC outputs to reduce overshoot/ringing.
- [ ] **(J6)** ETM data signals length-matched within **390 mil** of the clock to minimize calibration effort.
