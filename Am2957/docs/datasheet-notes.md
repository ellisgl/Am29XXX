# Am2957: datasheet readings

Source: `Am2956-2957_1985-databook.pdf` (BIP85), with a text layer. The function tables define
the part completely.

## Test results

- `make`: lint, the selftest, then 50000 random settled lines against the
  model: 0 mismatches.
- `make synth` (ECP5): 17 LUT4 (the 8 latches as LUT feedback).
- `make logisim`: 3000 lines (9002 vector rows), 0 failures.
