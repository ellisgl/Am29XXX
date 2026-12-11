# Am29818: datasheet readings

Source: `Am29818_1985-databook.pdf` (BIP85 8-13 to 8-22), with a text layer.
The function table was read from a 200 dpi rendering, because its text
layer is scrambled. The block diagram and the shadow register figure
settle the rest:

- **D-port drive.** The table's "Hold shadow register; S7-S0 enabled" row
  is the only one that enables the D port. The block diagram shows why: a D
  flip-flop clocked by DCLK loads MODE AND SDI and drives the D-port
  buffer. The port is therefore driven from a hold clock until the next
  DCLK edge, not combinationally while MODE and SDI are HIGH.
- **Hold** is DCLK gated off ("Although not shown, Hold is implemented by
  gating DCLK internally"). It is written as a clock enable.
- **SDO** comes from a mux: S7 with MODE LOW, SDI with MODE HIGH, as in the
  shadow register figure and the SDO column.
- **The Y port as an input.** The shadow register loads the Y pins. With OEY
  LOW those carry the pipeline register; with OEY HIGH they are whatever
  drives them. The replica uses the pipeline register while Y is enabled,
  and Y_in otherwise. Likewise the pipeline register's D-port input is the
  shadow register while the chip drives D, and D_in otherwise.
- **Simultaneous clocks** are "legal as long as no set-up or hold times are
  violated". Each register then takes the other's old value.

The part has two independent edge clocks and no latches or asynchronous
inputs, so there is no `_CLK` part. In a single-clock FPGA design, drive
DCLK and PCLK from the system clock through enables.

## Test results

- `make`: lint and the selftest (the function table, and a two-chip scan
  ring that scans 0x1234 in, transfers it and scans it back out). Then
  50000 random lines against the model, with DCLK, PCLK or both rising: 0
  mismatches.
- `make synth` (ECP5): 28 LUT4 and 17 flip-flops.
- `make logisim`: 4000 cycles (8000 vector rows), 0 failures.
