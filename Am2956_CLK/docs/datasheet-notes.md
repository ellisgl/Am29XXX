# Am2956_CLK: notes

Not an AMD part: the Am2956 for FPGAs, with no latches.

## Test results

- `make`: lint, the selftest, then 50000 random lines (one CLK edge each)
  against the family model, clocked: 0 mismatches.
- `make synth` (ECP5): 1 LUT4, 8 flip-flops, no latches.
- `make logisim`: 3000 lines (6000 vector rows), 0 failures.
