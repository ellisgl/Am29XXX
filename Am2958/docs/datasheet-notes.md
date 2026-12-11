# Am2958: datasheet readings

Source: `Am2958-2959_1983-databook.pdf` (BIP83 pp. 508-511), with a text
layer. The function table defines the part completely. The sheet also covers
the Am2959, which has the same logic with true outputs. It is not built
separately.

## Test results

- `make`: lint, the selftest, then 50000 random lines against the model:
  0 mismatches.
- `make synth` (ECP5): 10 LUT4.
- `make logisim`: 3000 lines (3000 vector rows), 0 failures.
