# Am2906: datasheet readings

Source: `Am2906_1985-databook.pdf` (BIP85), with a text layer.

- **Parity source with BE LOW.** The function table lists "PD = parity of D
  flip-flops". The parity output table and the description say "odd parity
  is generated based on the A or B field data input to the driver register"
  ("Ii = selected input Ai or Bi"), and the switching table times "A or B
  Data to Odd Parity Output". The replica uses the selected inputs.
- **Parity polarity.** The parity output table prints ODD = I0 ⊕ I1 ⊕ I2 ⊕ I3
  (no bar). The function table gives ODD HIGH both with all four bits LOW
  and with all four HIGH, and the part is an "odd parity generator". The
  replica's ODD is HIGH for an even number of 1s, so the five bits are odd.
  Listed in [../../docs/open-issues.md](../../docs/open-issues.md).
- The receiver outputs have no enable (pin 12 is ODD).

The receiver latches are level sensitive, so there is a
[Am2906_CLK](../../Am2906_CLK/docs/am2906_clk.md) with them as flip-flops on DRCP.

## Test results

- `make`: lint, the family model's selftest (two transceivers sharing a bus),
  then 50000 random settled lines against the model: 0 mismatches.
- `make synth` (ECP5): 21 LUT4, 4 flip-flops and 4 latch bits.
- `make logisim`: 3000 lines (12002 vector rows), 0 failures.
