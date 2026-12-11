# Am2921: datasheet readings

Source: `Am2921_1985-databook.pdf` (BIP85), with a text layer. The function
table defines the part completely. Its labels "Active-HIGH Output" and
"Active-LOW Output" are misplaced in the scan: the rows themselves give
POL LOW as active HIGH, as the pin description says.

## Test results

- `make`: lint, the selftest, then 50000 random lines against the model:
  0 mismatches.
- `make synth` (ECP5): 69 LUT4.
- `make logisim`: 3000 lines (3000 vector rows), 0 failures.
