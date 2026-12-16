# Am2906: datasheet readings

Source: `Am2906_1985-databook.pdf` (BIP85), with a text layer.

- **Parity source with BE LOW.** The function table lists "PD = parity of D
  flip-flops". The parity output table and the description say "odd parity
  is generated based on the A or B field data input to the driver register"
  ("Ii = selected input Ai or Bi"), and the switching table times "A or B
  Data to Odd Parity Output". The block diagram settles it: each parity tap
  leaves the A/B mux output, before the D flip-flop. The replica uses the
  selected inputs; "PD" is a misprint.
- **Parity polarity: XOR.** The parity output table prints
  ODD = I0 ⊕ I1 ⊕ I2 ⊕ I3, with no bar, in both the 1983 and 1985 books. The
  block diagram's tree agrees: XNOR pairs, an XNOR of those (the XNOR of all
  four), an AND-OR select on BE, and a NOR into ODD, giving the XOR. "Odd
  parity output" names the output as the 74280's ΣODD does (HIGH for an odd
  number of 1s). The function table's ODD column (H on single-bit rows) does
  not determine it. Until 2026-12-15 the replica used XNOR.
- The receiver outputs have no enable (pin 12 is ODD).

The receiver latches are level sensitive, so there is a
[Am2906_CLK](../../Am2906_CLK/docs/am2906_clk.md) with them as flip-flops on DRCP.

## Test results

- `make`: lint, the family model's selftest (two transceivers sharing a bus),
  then 50000 random settled lines against the model: 0 mismatches.
- `make synth` (ECP5): 21 LUT4, 4 flip-flops and 4 latch bits.
- `make logisim`: 3000 lines (12002 vector rows), 0 failures.
