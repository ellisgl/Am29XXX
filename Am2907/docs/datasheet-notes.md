# Am2907: datasheet readings

Source: `Am2907-2908_1985-databook.pdf` (BIP85), with a text layer.

- The Am2907 and Am2908 share a sheet and the same logic; they differ only
  in receiver threshold (2.0 V, and 1.5 V for the DEC Q-bus Am2908).
- **Parity.** "Odd parity is generated based on the A field data input"
  with BE LOW, and from the receiver latches with BE HIGH. The polarity
  reading is the Am2906's (HIGH for an even number of 1s); the table prints
  ODD = A0 ⊕ A1 ⊕ A2 ⊕ A3. Listed in
  [../../docs/open-issues.md](../../docs/open-issues.md).

The receiver latches are level sensitive, so there is a
[Am2907_CLK](../../Am2907_CLK/docs/am2907_clk.md) with them as flip-flops on DRCP.

## Test results

- `make`: lint, the family model's selftest (two transceivers sharing a bus),
  then 50000 random settled lines against the model: 0 mismatches.
- `make synth` (ECP5): 18 LUT4, 4 flip-flops and 4 latch bits.
- `make logisim`: 3000 lines (12002 vector rows), 0 failures.
