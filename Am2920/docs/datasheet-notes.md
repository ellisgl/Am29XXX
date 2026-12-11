# Am2920: datasheet readings

Source: `Am2920_1985-databook.pdf` (BIP85), with a text layer. The function
table defines the part completely.

- **Clear is asynchronous.** The sheet says "buffered common asynchronous
  clear input", and times Clear to Y and the clear recovery to the clock.
- **No _CLK part.** The only element that is not clocked is the
  asynchronous clear, and FPGA flip-flops have asynchronous resets.

## Test results

- `make`: lint, the selftest, then 50000 random cycles against the model:
  0 mismatches.
- `make synth` (ECP5): 2 LUT4 and 8 flip-flops.
- `make logisim`: 3000 cycles (6000 vector rows), 0 failures.
